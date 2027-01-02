# VERSION KAHANI-24 - BACHCHON KI KAHANI + 50-60 SEC REEL + AGENT CHECKER
# Badlav V18 se:
# 1) Ramayana/Mahabharata/Krishna topic BAND - sirf janwar/Panchatantra/bachchon ki kahani
# 2) Reel 50-60 sec: har part 6 scene, har line 16-20 shabd, voice slow
# 3) Line ke start ka Ek/Do/Teen/Char/Paanch number code khud saaf karega
# 4) Expression default khush nahi, udass; dukh wali line par hassna band
# 5) Quality: 1080x1920 render, 30 FPS, CRF 18, Lanczos resize, sharpen
# 6) AGENT CHECKER: script + reel check karke kami ki report log + Telegram par
# 7) series.txt khali ho to nayi kahani, purani kharab script nahi chalegi
# 8) Bag key v19 - purana cute/galat character wapas nahi uthega
import os, re, io, json, time, math, base64, random, zipfile, subprocess, requests, hashlib
from collections import deque
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageStat

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GOOGLE_DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "").strip()
KAHANI_FOLDER_ID = os.getenv("KAHANI_FOLDER_ID", "").strip()
TELEGRAM_BOT_TOKEN_KAHANI = os.getenv("TELEGRAM_BOT_TOKEN_KAHANI", "").strip()
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
CF_TOKEN = os.getenv("CF_TOKEN", "").strip()

W, H, FPS = 1080, 1920, 30
STYLE = (", flat vector cartoon for a childrens storybook, big cute eyes, "
         "simple solid colors, thick black outlines, clean shapes, "
         "NOT realistic, NOT a photo, NOT 3D render, no text, no words, no watermark")
MODELS = ["gemini-2.5-flash-lite", "gemini-3.1-flash-lite",
          "gemini-2.5-flash", "gemini-3.5-flash-lite"]
# Sirf bachchon wali kahani - Ramayana/Mahabharata nahi
DEFAULT_TOPICS = [
    "Khargosh aur Kachhua | Kachhue ka pahlu",
    "Bandar aur topi wala | Bandar ka pahlu",
    "Pyaasa kauwa | Kauwe ka pahlu",
    "Lomdi aur angur | Lomdi ka pahlu",
    "Sher aur chuha | Chuhe ka pahlu",
    "Chinti aur tiddi | Tiddi ka pahlu",
    "Kauwa aur lomdi | Kauwe ka pahlu",
    "Hathi aur cheenti | Cheenti ka pahlu",
    "Bakri aur bhediya | Bakri ka pahlu",
    "Machhli aur jaal | Machhli ka pahlu",
]
BAND_TOPIC = ("ramayana", "ramayan", "mahabharata", "mahabharat", "ravana",
              "karna", "krishna", "eklavya", "kaliya", "arjuna", "sita")
NIGRANI = {"gintee": 0, "max": 12, "band": False}
EXPRESSION_BUCKET = {
    "happy": "khush", "joy": "khush", "proud": "khush", "clever": "khush",
    "scared": "dara", "surprised": "dara", "shocked": "dara", "fear": "dara",
    "sad": "udass", "tired": "udass", "crying": "udass",
    "angry": "gussa", "furious": "gussa",
}
EXPRESSION_EN = {"khush": "happy smiling", "dara": "scared surprised wide eyes",
                 "udass": "sad tired droopy eyes", "gussa": "angry frowning"}
def expression_bucket(e):
    return EXPRESSION_BUCKET.get(str(e or "").strip().lower(), "udass")

def log(*a): print(*a, flush=True)
def state_text(state):
    # Upar insaan ke padhne ke liye, neeche code ke liye JSON
    story = state.get("story", {})
    ho_gaye = state.get("ho_gaye_part", [])
    lines = [f"KAHANI: {story.get('title','')}",
             f"TOPIC: {state.get('topic','')}", ""]
    for p, part in enumerate(story.get("parts", []), 1):
        haal = "BAN GAYA" if p in ho_gaye else ("AB YE BANEGA" if p == state.get("part", 1) else "baaki hai")
        lines.append(f"PART {p} [{haal}]")
        for sc in part.get("scenes", []):
            lines.append("  " + (sc.get("line_hinglish") or sc.get("line", "")))
        lines.append("")
    lines.append("--- ISKE NEECHE CODE KE LIYE HAI, HAATH MAT LAGANA ---")
    lines.append(json.dumps(state, ensure_ascii=False))
    return "\n".join(lines)

def state_padho(text):
    # Naya format ho ya purana sirf JSON, dono chalega
    if "--- ISKE NEECHE" in text:
        text = text.split("--- ISKE NEECHE", 1)[1]
        text = text[text.find("{"):]
    return json.loads(text)

# ---------- Line saaf: Ek/Do/Teen number hatao ----------
NUMBER_SHABD = ("ek", "do", "teen", "char", "chaar", "paanch", "panch",
                "एक", "दो", "तीन", "चार", "पाँच", "पांच")
def line_saaf(line):
    line = str(line or "").strip()
    line = re.sub(r"^(scene|part)\s*\d+\s*[:.\-]?\s*", "", line, flags=re.I)
    line = re.sub(r"^\d+\s*[:.\-]\s*", "", line)
    shabd = line.split()
    if shabd and shabd[0].strip(",:.").lower() in NUMBER_SHABD and len(shabd) > 2:
        bacha = " ".join(shabd[1:]).strip()
        if bacha.lower().startswith(("kya ", "main ", "log ", "usne ", "wo ",
                                     "क्या ", "मैं ", "लोग ", "उसने ", "वो ")):
            line = bacha[0].upper() + bacha[1:]
    return line

def kinare_kaale():
    chhota = Image.new("L", (90, 160), 0)
    ImageDraw.Draw(chhota).ellipse([-25, -45, 115, 205], fill=255)
    mask = chhota.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(80))
    kaala = Image.new("RGBA", (W, H), (0, 0, 0, 100))
    kaala.putalpha(mask.point(lambda a: 100 - int(a * 100 / 255)))
    return kaala
KAALIMA = kinare_kaale()
def size_badlo(w, h):
    global W, H, KAALIMA
    W, H = w, h; KAALIMA = kinare_kaale(); log("Video ka size:", W, "x", H)

# ---------- Telegram ----------
def telegram_check():
    try:
        r = requests.get(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/getMe", timeout=20)
        if r.status_code == 200:
            log("Telegram token sahi hai, bot hai:", r.json().get("result", {}).get("username", "")); return True
        log("Telegram token GALAT hai, code", r.status_code, r.text[:150]); return False
    except Exception as e:
        log("Telegram check nahi hua:", e); return False

def tg_text(msg):
    if not TELEGRAM_BOT_TOKEN_KAHANI or not TG_CHAT_ID:
        log("Telegram set nahi:", msg); return False
    ok = True
    for tukda in [msg[i:i+3800] for i in range(0, len(msg), 3800)] or [""]:
        gaya = False
        for attempt in range(3):
            try:
                r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/sendMessage",
                                  data={"chat_id": TG_CHAT_ID, "text": tukda}, timeout=20)
                if r.status_code == 200: gaya = True; break
                log("Telegram message fail", r.status_code, r.text[:150])
                if r.status_code in (403, 404): break
            except Exception as e: log("Telegram fail:", e)
            time.sleep(5)
        ok = ok and gaya
    return ok

def tg_video(path, caption):
    size_mb = os.path.getsize(path) / 1048576
    log(path, "ka size MB:", round(size_mb, 2))
    if size_mb > 49:
        log("50 MB se badi hai, Telegram bot nahi bhej sakta, GitHub se milegi"); return False
    for tareeka in ("sendVideo", "sendDocument"):
        for attempt in range(3):
            try:
                with open(path, "rb") as f:
                    r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/{tareeka}",
                        data={"chat_id": TG_CHAT_ID, "caption": caption[:1000], "supports_streaming": "true"},
                        files={"video" if tareeka == "sendVideo" else "document": f}, timeout=300)
                log("Telegram", tareeka, r.status_code)
                if r.status_code == 200: return True
                log(r.text[:200])
                if r.status_code in (400, 403, 404): return False
            except Exception as e: log("Telegram", tareeka, "fail:", e)
            time.sleep(8)
    return False


def tg_photo(path, caption):
    for attempt in range(3):
        try:
            with open(path, "rb") as f:
                r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/sendPhoto",
                    data={"chat_id": TG_CHAT_ID, "caption": caption[:1000]},
                    files={"photo": f}, timeout=120)
            log("Telegram thumbnail", r.status_code)
            if r.status_code == 200: return True
            if r.status_code in (400, 403, 404): return False
        except Exception as e: log("Telegram thumbnail fail:", e)
        time.sleep(5)
    return False

# ---------- Drive ----------
def drive():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    creds = service_account.Credentials.from_service_account_info(
        json.loads(GOOGLE_DRIVE_JSON), scopes=["https://www.googleapis.com/auth/drive"])
    return build("drive", "v3", credentials=creds)
def d_list(svc, parent, name=None):
    q = f"'{parent}' in parents and trashed=false"
    if name: q += f" and name='{name}'"
    return svc.files().list(q=q, fields="files(id,name,mimeType)").execute().get("files", [])
def d_folder(svc, parent, name):
    found = d_list(svc, parent, name)
    if found: return found[0]["id"]
    return svc.files().create(body={"name": name, "mimeType": "application/vnd.google-apps.folder",
                                    "parents": [parent]}, fields="id").execute()["id"]
def d_read(svc, parent, name):
    found = d_list(svc, parent, name)
    if not found:
        log(name, "file hi nahi mili, banane ki koshish kar raha hun")
        try:
            from googleapiclient.http import MediaInMemoryUpload
            svc.files().create(body={"name": name, "parents": [parent]},
                media_body=MediaInMemoryUpload(b"", mimetype="text/plain"), fields="id").execute()
            log(name, "ban gayi")
        except Exception as e: log(name, "nahi bani, Drive me khali file upload kar do:", e)
        return ""
    return svc.files().get_media(fileId=found[0]["id"]).execute().decode("utf-8", "ignore")
def d_update(svc, file_id, data, mime):
    from googleapiclient.http import MediaInMemoryUpload
    last = None
    for attempt in range(3):
        try:
            svc.files().update(fileId=file_id, media_body=MediaInMemoryUpload(data, mimetype=mime)).execute(); return
        except Exception as e: last = e; time.sleep(5)
    raise last
def d_write(svc, parent, name, text):
    try:
        found = d_list(svc, parent, name)
        if not found: log(name, "file hi nahi hai, save nahi hua"); return False
        d_update(svc, found[0]["id"], text.encode("utf-8"), "text/plain"); return True
    except Exception as e: log(name, "save nahi hua:", e); return False
def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_") or "photo"
def chhota_hash(text):
    return hashlib.md5(str(text or "").encode()).hexdigest()[:8]

class Bag:
    def __init__(self, svc, characters_dir):
        self.svc, self.file_id, self.photos = svc, None, {}
        try:
            found = d_list(svc, characters_dir, "characters.txt")
            if not found: log("characters.txt nahi mili, photo save nahi hogi"); return
            self.file_id = found[0]["id"]
            data = svc.files().get_media(fileId=self.file_id).execute()
            if data:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for n in z.namelist(): self.photos[n] = z.read(n)
            log("Bag me pehle se:", list(self.photos))
        except Exception as e: log("Bag khula nahi, khali bag chalega:", e); self.photos = {}
    def get_bytes(self, key):
        data = self.photos.get(key)
        if data: log("Bag se mila, dobara nahi banaya:", key)
        return data
    def put_bytes(self, key, data):
        self.photos[key] = data
        if not self.file_id: return
        try:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for n, d in self.photos.items(): z.writestr(n, d)
            d_update(self.svc, self.file_id, buf.getvalue(), "application/zip")
            log("Bag me save ho gaya:", key)
        except Exception as e: log("Bag save nahi hua, reel fir bhi chalegi:", e)
    def get_img(self, key):
        data = self.get_bytes(key)
        if not data: return None
        try: return Image.open(io.BytesIO(data)).convert("RGBA")
        except Exception:
            log("Bag wali photo kharab, nayi banegi:", key); self.photos.pop(key, None); return None
    def put_img(self, key, img):
        buf = io.BytesIO(); img.save(buf, "PNG"); self.put_bytes(key, buf.getvalue())

# ---------- Gemini ----------
def gemini(prompt):
    for chakkar in range(3):
        for model in MODELS:
            url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model}:generateContent?key={GEMINI_API_KEY}")
            try:
                r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.85, "responseMimeType": "application/json"}}, timeout=60)
                if r.status_code == 200:
                    log("Script is model se aayi:", model)
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
                log(model, "fail", r.status_code, r.text[:150])
            except Exception as e: log(model, "fail:", e)
            time.sleep(4)
        log(f"Saare model bheed me hain, chakkar {chakkar+1} ho gaya, ruk ke dobara"); time.sleep(40)
    raise RuntimeError("Gemini ke saare model bheed me hain")

# ---------- AGENT CHECKER ----------
# Ye agent reel banne se pehle script aur banne ke baad reel check karta hai.
# Kami mile to log + Telegram report. Reel rokta nahi, sirf batata hai.
DUKH_SHABD = ("dukh", "udass", "rona", "aansu", "vedna", "akela", "dar", "bhool",
              "दुख", "उदास", "रोना", "आँसू", "वेदना", "अकेला", "डर")
def agent_check_script(story, topic):
    kamiya, salah = [], []
    if any(b in topic.lower() for b in BAND_TOPIC):
        kamiya.append("Topic band wala hai (Ramayana/Mahabharata) - bachchon ki kahani nahi")
    for p, part in enumerate(story["parts"]):
        scenes = part["scenes"]
        andaza_sec = sum(len(sc["line"].split()) * 0.42 + 0.4 for sc in scenes)
        if not (48 <= andaza_sec <= 62):
            kamiya.append(f"Part {p+1}: reel andaza {andaza_sec:.0f} sec, 50-60 honi chahiye")
        if len(scenes) != 6:
            kamiya.append(f"Part {p+1}: {len(scenes)} scene, 6 hone chahiye")
        for i, sc in enumerate(scenes):
            jagah = f"Part {p+1} Scene {i+1}"
            shabd = len(sc["line"].split())
            if shabd < 13: kamiya.append(f"{jagah}: line chhoti ({shabd} shabd), reel chhoti padegi")
            if shabd > 23: kamiya.append(f"{jagah}: line lambi ({shabd} shabd), reel 60 sec se upar jayegi")
            pehla = sc["line"].split()[0].strip(",:.").lower() if sc["line"].split() else ""
            if pehla in NUMBER_SHABD and i > 0:
                kamiya.append(f"{jagah}: line number se shuru hai - '{sc['line'][:30]}'")
            english_shabd = ("the", "was", "and", "you", "know", "with", "when", "that")
            if sum(1 for w in sc.get("line_hinglish", "").lower().split() if w.strip(".,?") in english_shabd) >= 3:
                kamiya.append(f"{jagah}: neeche English likha hai, Hinglish hona chahiye - '{sc['line_hinglish'][:35]}'")
            if p == 0 and i == 0 and not any(h in sc["line"] for h in ("!", "?", "रुको", "सुनो", "लेकिन", "सच")):
                kamiya.append("Pehli line me hook nahi hai, bachcha rukega nahi")
            if sc["line"] == sc.get("line_hinglish"):
                kamiya.append(f"{jagah}: line aur line_hinglish ek jaisi, Devanagari nahi aayi")
            if any(d in sc["line"].lower() for d in DUKH_SHABD) and sc["expression"] == "khush":
                kamiya.append(f"{jagah}: dukh wali line par expression khush hai")
            if len(sc.get("char_desc", "").split()) < 8:
                kamiya.append(f"{jagah}: char_desc chhota, character har baar badlega")
            if len(sc.get("bg", "").split()) < 10:
                kamiya.append(f"{jagah}: bg chhota, background bekar banega")
            if not sc.get("action"): kamiya.append(f"{jagah}: action nahi, character khada rahega")
        dono = sum(1 for sc in scenes if sc.get("char2_name"))
        if dono == 0: kamiya.append(f"Part {p+1}: dusra character ek bhi scene me nahi")
        if dono == len(scenes): salah.append(f"Part {p+1}: dusra character har scene me hai, 1-2 scene akela bhi rakho")
    # 2D story better karne ki salah (hamesha report me)
    salah += [
        "Character ka muh bolne par hilana (lip-sync) abhi nahi hai - ye sabse bada fark layega",
        "Ek hi bg poore part me rakho, scene badle to sirf camera angle badlo",
        "Har scene me prop kahani se juda ho, khali haath khada character bekar lagta hai",
    ]
    log("AGENT CHECKER script kamiya:", len(kamiya))
    for k in kamiya[:20]: log(" AGENT KAMI:", k)
    for s in salah: log(" AGENT SALAH:", s)
    return kamiya, salah

def agent_check_reel(path, part_no):
    kamiya = []
    try:
        sec = duration(path)
        log(f"AGENT CHECKER reel Part {part_no} lambai: {sec:.1f} sec")
        if sec < 50: kamiya.append(f"Reel {sec:.0f} sec hai, 50 se kam")
        if sec > 60: kamiya.append(f"Reel {sec:.0f} sec hai, 60 se zyada")
        mb = os.path.getsize(path) / 1048576
        if mb < 3: kamiya.append(f"Reel file sirf {mb:.1f} MB, quality kam lag rahi hai")
    except Exception as e:
        kamiya.append(f"Reel check nahi hua: {e}")
    for k in kamiya: log(" AGENT KAMI:", k)
    return kamiya

def agent_report(kamiya, salah, title):
    if not kamiya:
        tg_text(f"AGENT CHECKER: {title}\nKoi badi kami nahi mili. Reel theek bani hai.")
        return
    msg = f"AGENT CHECKER REPORT: {title}\nKami mili ({len(kamiya)}):\n" + \
          "\n".join(f"- {k}" for k in kamiya[:15])
    if salah:
        msg += "\n\nBetter 2D story ke liye salah:\n" + "\n".join(f"- {s}" for s in salah[:5])
    tg_text(msg)

def photo_nigrani(path, ummeed):
    if NIGRANI["band"] or NIGRANI["gintee"] >= NIGRANI["max"]:
        return True, ""
    try:
        img = Image.open(path).convert("RGB")
        img.thumbnail((512, 512))
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=80)
        data = base64.b64encode(buf.getvalue()).decode()
        prompt = (f"Ye bachchon ki kahani ki cartoon photo hai. Hona ye chahiye tha: {ummeed}. "
                  "Sirf JSON do: {\"theek\": true, \"kami\": \"\"} "
                  "Sirf badi gadbad par theek false karo: extra taang/haath, kata character, "
                  "photo me likhai, galat janwar, chehra gayab. Chhoti kami par true rakho.")
        for model in MODELS:
            NIGRANI["gintee"] += 1
            url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model}:generateContent?key={GEMINI_API_KEY}")
            r = requests.post(url, json={"contents": [{"parts": [{"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}, timeout=30)
            if r.status_code == 429:
                log("NIGRANI: Gemini limit, baaki reel me nigrani band"); NIGRANI["band"] = True
                return True, ""
            if r.status_code == 200:
                text = re.sub(r"```json|```", "", r.json()["candidates"][0]["content"]["parts"][0]["text"]).strip()
                jawab = json.loads(text[text.find("{"):text.rfind("}") + 1])
                if jawab.get("theek") is True:
                    log("NIGRANI: photo theek hai"); return True, ""
                log("NIGRANI: photo me kami:", jawab.get("kami"))
                return False, str(jawab.get("kami") or "")
    except Exception as e:
        log("NIGRANI photo dekh nahi paya, photo chalegi:", e)
    return True, ""

def saaf_story(data, topic):
    if not isinstance(data, dict): data = {}
    data["title"] = str(data.get("title_hinglish") or data.get("title") or topic.split("|")[0].strip())[:60]
    saaf_parts = []
    for part in (data.get("parts") or [])[:4]:
        scenes = []
        for sc in ((part or {}).get("scenes") or [])[:6]:
            if not isinstance(sc, dict) or not str(sc.get("line") or "").strip(): continue
            scenes.append({
                "line": line_saaf(sc["line"]),
                "line_hinglish": line_saaf(sc.get("line_hinglish") or ""),
                "bg_name": str(sc.get("bg_name") or "jungle"),
                "bg": str(sc.get("bg") or "green jungle with tall trees and sunlight in daytime"),
                "char_name": str(sc.get("char_name") or "hero"),
                "char_desc": str(sc.get("char_desc") or "cute cartoon animal character"),
                "char2_name": str(sc.get("char2_name") or "").strip(),
                "char2_desc": str(sc.get("char2_desc") or "").strip(),
                "action": str(sc.get("action") or "").strip(),
                "expression": expression_bucket(sc.get("expression")),
                "prop": str(sc.get("prop") or "").strip(),
                "samay": str(sc.get("samay") or "din").strip().lower(),
                "move": sc.get("move") if sc.get("move") in ("walk", "stand", "glow", "sad", "happy") else "stand",
            })
        if scenes: saaf_parts.append({"scenes": scenes})
    if len(saaf_parts) < 2: raise RuntimeError("Script aadhi aayi, dobara mang raha hun")
    data["parts"] = saaf_parts
    return data

def dono_character_hain(story):
    return any(sc.get("char2_name") for part in story["parts"] for sc in part["scenes"])
def hinglish_hai(story):
    return all(sc.get("line_hinglish") for part in story["parts"] for sc in part["scenes"])


def script_bhasha_theek(story):
    # line Devanagari me honi chahiye, line_hinglish Roman Hindi me, English nahi
    english = ("the","was","and","you","know","with","when","that","his","were","had")
    galat = 0; kul = 0
    for part in story["parts"]:
        for sc in part["scenes"]:
            kul += 1
            dev = sum(1 for ch in sc["line"] if "\u0900" <= ch <= "\u097f")
            if dev < 10:
                galat += 1; log("Bhasha galat, line Devanagari nahi:", sc["line"][:40]); continue
            shabd = [w.strip(".,?").lower() for w in sc.get("line_hinglish","").split()]
            if sum(1 for w in shabd if w in english) >= 3:
                galat += 1; log("Bhasha galat, hinglish English hai:", sc["line_hinglish"][:40])
    log(f"Bhasha check: {kul-galat}/{kul} scene theek")
    return galat == 0

def make_story(topic):
    prompt = f"""Tum bachchon ke liye Hindi kahani likhne wale ho. Topic: {topic}
Ye sirf bachchon ki janwar/Panchatantra kahani hai. Ramayana, Mahabharata,
raja-rani, ladai, marna-kaatna bilkul nahi. Pyari, majedar, seekh wali kahani.
Ye mashhoor kahani usi character ke doosre pahlu se sunani hai.
ANDZ SABSE ZAROORI HAI: aise likho jaise koi baitha bachchon ko kahani
SUNA raha ho, report nahi padh raha. Matlab:
- Baat-cheet wali bhasha: "Ruko ruko...", "Fir kya hua pata hai?", "Aur tabhi...",
  "Suno suno...", "Lekin ek baat thi...", "Hmm, ab socho..."
- Har line pichli line se judi ho. Line khatam ho to agli line usi baat ko aage
  badhaye, nayi baat achanak shuru na ho.
- Beech beech me chhoti line bhi rakho suspense ke liye: "Aur tabhi... khataak!"
  "Sab chup ho gaye." "Fir jo hua, wo kisi ne socha nahi tha."
- Character ki boli bhi dalo: usne kaha, "Arre wah!"
- Awaaz wale shabd dalo: khataak, dhadaam, sarsarahat, chup... bilkul chup.
- Sawal puchho sunne wale se, jawab agli line me do.
Asli kahani ki ghatnayen rakho, lekin matlab aur ehsaas us character ki taraf se ho.
HOOK: Har part ki PEHLI line pehle 3 second me pakad le. Aisi line jo sun ke
bachcha ruk jaye. Jaise: "Ruko! Us din jo hua, wo main aaj tak nahi bhoola..."
ya "Sab kehte hain galti meri thi... lekin sach kuch aur tha!"
Seedhi jaankari wali pehli line bilkul nahi, jaise "Ek bandar ped par baitha tha" - ye hook nahi hai.
Beech me ek majedar baat ho. Har part ke aakhir me baat adhoori chhodo,
jawab mat do, suspense par roko: "Aur tabhi peeche se awaaz aayi..."
Agle part ki pehli line usi ka jawab de. Seekh sabse aakhir me do.
Poori kahani ko 4 part me todo. Har part me 6 scene.
Har part ki reel 50-60 second ki hogi, isliye har line lambi rakho.
Har scene ke liye:
- line: Hindi DEVANAGARI aksharo me, 16-20 shabd. Jaise "रुको! उस दिन जो हुआ..."
  Roman me "Ruko! Us din..." likha to script fenk di jayegi. Number Hindi shabdo me.
- line ke start me Ek, Do, Teen, Char, Paanch ya 1,2,3 kabhi mat likho.
  Scene number line me bilkul nahi hoga.
- line_hinglish: wahi Hindi line Roman aksharo me. English me anuvaad BILKUL nahi.
  Jaise line "रुको! उस दिन जो हुआ..." hai to line_hinglish "Ruko! Us din jo hua..." hogi.
  "Do you know..." jaisi English line galat hai, aisi mat do.
- title_hinglish: chhota title Roman me, 5 shabd se zyada nahi.
Har part ke aakhri scene me suspense sawal. Aakhri part me kahani khatam aur seekh.
Har scene ke liye English me ye bhi do, ye photo ke liye hai, soch ke likho:
- bg_name: jagah ka ek shabd ka naam, ek hi jagah ka naam har baar ek jaisa.
- bg: sirf jagah, kam se kam 15 shabd, ped paudhe samay roshni sab. Koi janwar nahi.
  Ek hi jagah ka varnan har baar bilkul ek jaisa.
- char_name: pehle character ka ek shabd ka naam, har baar ek jaisa.
- char_desc: kam se kam 12 shabd, rang size shakal nishan. Har baar bilkul ek jaisa.
- char2_name: dusre character ka ek shabd ka naam. Dono mukhya character har part
  ke kam se kam 3 scene me ek saath, lekin har scene me nahi. Akela ho tab khali chhodo.
- char2_desc: kam se kam 12 shabd, har baar bilkul ek jaisa.
- action: pehla character is scene me kar kya raha hai, English 8-12 shabd.
- expression: sirf inme se ek: happy, sad, scared, angry, clever, surprised, proud, tired
  Dukh wali line me sad, dar wali me scared. Dukh par happy bilkul nahi.
- prop: kahani ki cheez English me, jaise "clay pot", "bunch of grapes". Nahi hai to khali.
- samay: subah, din, shaam ya raat. Samay aage badhe, achanak din se raat mat karo.
Sirf JSON do. Format:
{{"title_hinglish":"Khargosh Aur Kachhua","parts":[{{"scenes":[{{"line":"...","line_hinglish":"...","bg_name":"jungle","bg":"...","char_name":"tortoise","char_desc":"...","char2_name":"rabbit","char2_desc":"...","action":"walking slowly on path","expression":"proud","prop":"","samay":"din","move":"walk"}}]}}]}}
move sirf inme se ek: walk, stand, glow, sad, happy"""
    last, sabse_achhi, sabse_kam = None, None, 999
    for attempt in range(3):
        try:
            text = re.sub(r"```json|```", "", gemini(prompt)).strip()
            story = saaf_story(json.loads(text[text.find("{"):text.rfind("}") + 1]), topic)
            if not (dono_character_hain(story) and hinglish_hai(story)):
                log("Script me dusra character ya Hinglish nahi aya, dobara")
                last = RuntimeError("dusra character ya Hinglish nahi aya"); continue
            if not script_bhasha_theek(story):
                log("Script ki bhasha galat aayi, Gemini se dobara mang raha hun")
                last = RuntimeError("line Devanagari nahi ya hinglish English hai"); continue
            kamiya, salah = agent_check_script(story, topic)
            if len(kamiya) < sabse_kam: sabse_achhi, sabse_kam = story, len(kamiya)
            if len(kamiya) > 6 and attempt == 0:
                log("AGENT: kamiya zyada, ek baar script dobara mang raha hun"); continue
            return sabse_achhi
        except Exception as e:
            last = e; log("Script nahi bani:", e)
    if sabse_achhi: return sabse_achhi
    raise RuntimeError(f"Kahani nahi bani, topic wahi rahega. ({last})")

def youtube_details(story, topic, part_starts, thumb_text="", thumb_prompt=""):
    chapters = "\n".join(f"{int(s//60):02d}:{int(s%60):02d} Part {i+1}" for i, s in enumerate(part_starts))
    lines = "\n".join(sc["line_hinglish"] for part in story["parts"] for sc in part["scenes"])
    try:
        prompt = f"""YouTube ke liye is bachchon ki Hindi kahani ki details banao. Topic: {topic}
Title abhi hai: {story['title']}
Kahani ki lines:
{lines}
Sirf JSON do:
{{"title":"YouTube title Hinglish me, 70 akshar se kam",
"description":"Lambi description Hinglish me, 8-10 line, hashtag andar mat dalo",
"tags":["15 tag Hindi aur Hinglish dono"]}}"""
        text = re.sub(r"```json|```", "", gemini(prompt)).strip()
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
        title = str(data.get("title") or story["title"])[:100]
        desc = str(data.get("description") or "")
        tags = ", ".join(str(t) for t in (data.get("tags") or [])[:20])
    except Exception as e:
        log("YouTube details Gemini se nahi bani, apni bana raha hun:", e)
        title = story["title"] + " | Hindi Kahani"
        desc = (f"{story['title']} ki kahani, dusre pahlu se.\nPoori kahani ek saath.\n"
                "Subscribe karo aur comment me batao agli kahani kaun si sunni hai.")
        tags = "hindi kahani, kahani, moral story hindi, bachon ki kahani"
    script_lines = []
    for p, part in enumerate(story["parts"]):
        script_lines.append(f"PART {p+1}:")
        script_lines += [sc["line_hinglish"] or sc["line"] for sc in part["scenes"]]
        script_lines.append("")
    poori = (f"TITLE:\n{title}\n\nDESCRIPTION:\n{desc}\n\nCHAPTERS:\n{chapters}\n\n"
             f"TAGS:\n{tags}\n\n"
             f"THUMBNAIL:\nUpar thumbnail.jpg bhej diya hai, wahi YouTube par lagana.\n"
             f"Thumbnail par bada text: {thumb_text}\n"
             f"Size 1280x720, HD quality, bada chehra, chamkile rang, sirf 3-4 shabd.\n\n"
             f"THUMBNAIL PROMPT (Gemini se, agar khud banana ho to):\n{thumb_prompt}\n\n"
             f"SCRIPT:\n" + "\n".join(script_lines).strip())
    open("details.txt", "w", encoding="utf-8").write(poori)
    log("YouTube details ban gayi")
    return poori


def reel_details(story, topic, part_no, total):
    # Har part ke saath Telegram par: title, description, tags, poori script
    scenes = story["parts"][part_no - 1]["scenes"]
    script = "\n".join(f"{i+1}. {sc['line_hinglish'] or sc['line']}" for i, sc in enumerate(scenes))
    try:
        prompt = f"""YouTube Shorts / Instagram Reel ke liye details banao. Bachchon ki Hindi kahani hai.
Topic: {topic}
Kahani ka title: {story['title']}
Ye Part {part_no}/{total} hai. Is part ki script:
{script}
Sirf JSON do:
{{"title":"Title Hinglish me, Part {part_no} andar ho, 70 akshar se kam, hook wala",
"description":"Description Hinglish me 5-6 line, aakhir me comment wala sawal, hashtag andar mat dalo",
"tags":["15 tag Hindi aur Hinglish dono"],
"hashtags":["8 hashtag bina # ke"]}}"""
        text = re.sub(r"```json|```", "", gemini(prompt)).strip()
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
        title = str(data.get("title") or f"{story['title']} | Part {part_no}")[:100]
        desc = str(data.get("description") or "")
        tags = ", ".join(str(t) for t in (data.get("tags") or [])[:20])
        hashtags = " ".join("#" + str(h).lstrip("#").replace(" ", "") for h in (data.get("hashtags") or [])[:10])
    except Exception as e:
        log("Reel details Gemini se nahi bani, apni bana raha hun:", e)
        title = f"{story['title']} | Part {part_no}/{total} | Hindi Kahani"
        desc = (f"{story['title']} ki kahani dusre pahlu se, Part {part_no}.\n"
                "Agla part dekhna hai to comment karo.\n"
                "Roz nayi bachchon ki kahani ke liye follow karo.")
        tags = "hindi kahani, bachon ki kahani, moral story hindi, kahani, panchatantra"
        hashtags = "#hindikahani #bachonkikahani #moralstory #kahani #shorts"
    poori_script = []
    for p, part in enumerate(story["parts"]):
        poori_script.append(f"PART {p+1}:")
        poori_script += [sc["line_hinglish"] or sc["line"] for sc in part["scenes"]]
        poori_script.append("")
    msg = (f"TITLE:\n{title}\n\n"
           f"DESCRIPTION:\n{desc}\n\n{hashtags}\n\n"
           f"TAGS:\n{tags}\n\n"
           f"IS PART KI SCRIPT (Part {part_no}):\n{script}\n\n"
           f"POORI KAHANI KI SCRIPT:\n" + "\n".join(poori_script).strip())
    open("details.txt", "w", encoding="utf-8").write(msg)
    log("Reel details ban gayi, Telegram par bhej raha hun")
    return msg

# ---------- Photo ----------
def kone_ke_rang(img):
    w, h = img.size
    return [ImageStat.Stat(img.crop((x, y, x + 24, y + 24))).mean[:3]
            for x, y in [(0, 0), (w - 24, 0), (0, h - 24), (w - 24, h - 24)]]
def photo_theek(path, solid=False):
    try:
        img = Image.open(path).convert("RGB")
        stat = ImageStat.Stat(img.resize((72, 128)))
        roshni, farak = sum(stat.mean) / 3, sum(stat.stddev) / 3
        if roshni < 18 or roshni > 248 or farak < 10:
            log("Photo kharab, roshni", round(roshni), "farak", round(farak)); return False
        if solid:
            kone = kone_ke_rang(img)
            if sum(abs(kone[0][k] - kone[1][k]) for k in range(3)) > 90:
                log("Character ke peeche saaf rang nahi"); return False
        return True
    except Exception as e:
        log("Photo check fail:", e); return False

def cloudflare_photo(prompt, path, solid=False):
    if not CF_ACCOUNT_ID or not CF_TOKEN:
        log("CF_ACCOUNT_ID ya CF_TOKEN nahi mila"); return False
    url = (f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
           "/ai/run/@cf/black-forest-labs/flux-1-schnell")
    for attempt in range(3):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {CF_TOKEN}"},
                              json={"prompt": (prompt + STYLE)[:1900], "steps": 8}, timeout=120)
            if r.status_code == 200:
                data = r.json().get("result", {}).get("image", "")
                if data:
                    open(path, "wb").write(base64.b64decode(data))
                    if photo_theek(path, solid):
                        log("Photo Cloudflare se bani"); return True
                    continue
            elif r.status_code == 429:
                log("Cloudflare free limit khatam, Pollinations par ja raha hun"); return False
            else: log("Cloudflare photo fail", r.status_code, r.text[:200])
        except Exception as e: log("Cloudflare photo fail:", e)
        time.sleep(5)
    return False

def pollinations_photo(prompt, path, seed, solid=False):
    from urllib.parse import quote
    base = f"https://image.pollinations.ai/prompt/{quote(prompt + STYLE)}"
    for url in [f"{base}?width=1080&height=1920&seed={seed}&nologo=true",
                f"{base}?width=1080&height=1920&seed={seed+1000}&nologo=true&model=flux",
                f"{base}?width=720&height=1280&seed={seed+2000}&nologo=true&model=turbo"]:
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and len(r.content) > 20000:
                open(path, "wb").write(r.content)
                if photo_theek(path, solid):
                    log("Photo Pollinations se bani"); return True
            elif r.status_code == 402:
                log("Pollinations paisa mang raha hai"); return False
            else: log("Pollinations photo nahi aayi, code", r.status_code)
        except Exception as e: log("Pollinations fail:", e)
        time.sleep(5)
    return False

def photo(prompt, path, seed, solid=False):
    log("PHOTO PROMPT:", (prompt + STYLE)[:300])
    return cloudflare_photo(prompt, path, solid) or pollinations_photo(prompt, path, seed, solid)

def rang_wala_bg(path, seed):
    rnd = random.Random(seed)
    upar = (rnd.randint(40, 90), rnd.randint(90, 150), rnd.randint(140, 200))
    neeche = (rnd.randint(30, 70), rnd.randint(90, 140), rnd.randint(40, 80))
    img = Image.new("RGB", (1080, 1920)); d = ImageDraw.Draw(img, "RGBA")
    for y in range(1920):
        t = y / 1920
        d.line([(0, y), (1080, y)], fill=tuple(int(upar[i] + (neeche[i] - upar[i]) * t) for i in range(3)))
    d.ellipse([750, 130, 990, 370], fill=(255, 220, 120, 220))
    for i in range(7):
        x = rnd.randint(-120, 960); h = rnd.randint(390, 780)
        d.polygon([(x, 1920), (x + 135, 1920 - h), (x + 270, 1920)], fill=(25, 80, 45, 200))
    img.filter(ImageFilter.GaussianBlur(3)).save(path, "JPEG", quality=92)
    log("Rang wala background banaya")

def cut_kinare_se(path):
    img = Image.open(path).convert("RGB")
    if img.width > 720: img = img.resize((720, int(img.height * 720 / img.width)), Image.LANCZOS)
    w, h = img.size; px = img.load()
    beej = [px[2, 2], px[w - 3, 2], px[2, h - 3], px[w - 3, h - 3],
            px[w // 2, 2], px[w // 2, h - 3], px[2, h // 2], px[w - 3, h // 2]]
    kata = bytearray(w * h); line = deque()
    for x in range(w): line.append((x, 0)); line.append((x, h - 1))
    for y in range(h): line.append((0, y)); line.append((w - 1, y))
    while line:
        x, y = line.popleft()
        if kata[y * w + x]: continue
        r, g, b = px[x, y]
        if min(abs(r - s[0]) + abs(g - s[1]) + abs(b - s[2]) for s in beej) > 75: continue
        kata[y * w + x] = 1
        if x > 0: line.append((x - 1, y))
        if x < w - 1: line.append((x + 1, y))
        if y > 0: line.append((x, y - 1))
        if y < h - 1: line.append((x, y + 1))
    out = img.convert("RGBA")
    alpha = Image.new("L", (w, h), 0)
    alpha.putdata([0 if kata[i] else 255 for i in range(w * h)])
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1))
    out.putalpha(alpha)
    bacha = sum(1 for a in alpha.getdata() if a > 128) / (w * h)
    log("Katne ke baad character ka hissa:", round(bacha * 100), "%")
    if bacha > 0.72 or bacha < 0.03:
        log("Dabba ban raha hai ya character gayab, photo fenk raha hun"); return None
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else None

def bg_photo(sc, bag, seed, out_path):
    key = "bg_" + slug(sc.get("bg_name")) + "_" + slug(sc.get("samay") or "din") + "_" + chhota_hash(sc.get("bg")) + "_v19.jpg"
    data = bag.get_bytes(key)
    if data:
        open(out_path, "wb").write(data)
        if photo_theek(out_path): return
        log("Bag wala background kharab, naya banega")
    mang = (sc["bg"] + f", {sc.get('samay') or 'din'} time lighting, "
            "empty cartoon landscape, soft colors, no people, no animals, "
            "no text, no letters, wide view, clear flat ground at the bottom "
            "where characters can stand")
    if photo(mang, out_path, seed):
        bag.put_bytes(key, open(out_path, "rb").read())
    else:
        rang_wala_bg(out_path, seed)

def character_photo(name, desc, bag, seed, expression="udass", action="", prop=""):
    if not name: return None
    bucket = expression if expression in EXPRESSION_EN else expression_bucket(expression)
    pose = "pose"
    for shabd in ("running", "walking", "sitting", "sleeping", "jumping", "climbing", "drinking", "eating"):
        if shabd in (action or "").lower(): pose = shabd; break
    key = slug(name) + "_" + chhota_hash(desc) + "_" + bucket + "_" + pose + "_v19.png"
    img = bag.get_img(key)
    if img is not None: return img
    log(name, "bag me nahi hai, bana raha hun:", bucket, pose)
    mang = (f"one single cute cartoon {name} character, {desc or ''}, "
            f"{EXPRESSION_EN[bucket]} expression on face, "
            + (f"pose: {action}, " if action else "standing pose, ")
            + (f"holding {prop}, " if prop else "")
            + "full body in the center, face clearly visible, "
              "plain solid white background everywhere, no ground, no floor, "
              "no shadow, no trees, no scenery, no text, nothing else in the picture")
    for koshish in range(3):
        if not photo(mang, "char_new.jpg", seed + koshish * 131, solid=True):
            continue
        if koshish < 2:
            theek, kami = photo_nigrani("char_new.jpg", f"ek akela {name}, {desc}, {action}")
            if not theek:
                log(name, "nigrani ne roka, dobara:", kami); continue
        try: img = cut_kinare_se("char_new.jpg")
        except Exception as e: log(name, "kata nahi:", e); img = None
        if img is not None:
            bag.put_img(key, img); return img
        log(name, "saaf nahi kata, dobara bana raha hun")
    log(name, "saaf nahi bana, bina uske chalega")
    return None

# ---------- Awaaz ----------
def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip())
def voice(text, path, expression="udass", scene_no=0, total_scene=6):
    # Kahani sunane wali awaaz: mood ke hisaab se speed aur pitch badlegi
    # Pehla scene hook hai - thoda tez aur uncha. Aakhri scene suspense - slow, neecha.
    if scene_no == 0:
        rate, pitch = "-6%", "+4Hz"
    elif scene_no == total_scene - 1:
        rate, pitch = "-22%", "-10Hz"
    elif expression == "khush":
        rate, pitch = "-8%", "+3Hz"
    elif expression == "dara":
        rate, pitch = "-18%", "-6Hz"
    elif expression == "gussa":
        rate, pitch = "-10%", "-4Hz"
    else:
        rate, pitch = "-14%", "-5Hz"
    # Rukne ke nishan: ... par voice rukti hai, ! par zor padta hai
    text = text.replace("...", "… ").replace("..", "… ")
    for awaaz, pitch, rate in [("hi-IN-SwaraNeural", pitch, rate),
                               ("hi-IN-SwaraNeural", "-5Hz", "-12%"),
                               ("hi-IN-MadhurNeural", "-5Hz", "-12%")]:
        try:
            subprocess.run(["edge-tts", "--voice", awaaz, "--pitch=" + pitch,
                            "--rate=" + rate, "--text", text, "--write-media", path],
                           check=True, timeout=120)
            if os.path.getsize(path) > 3000: return max(2.5, duration(path))
        except Exception as e: log("Awaaz fail, dusri try:", e); time.sleep(4)
    secs = max(3.0, len(text.split()) * 0.45)
    log("Awaaz nahi bani, khamoshi wala scene", secs, "second")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", str(secs), "-c:a", "libmp3lame", path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return secs
def make_music(path="music.wav"):
    try:
        subprocess.run(["ffmpeg", "-y",
            "-f", "lavfi", "-i", "sine=frequency=196:duration=300",
            "-f", "lavfi", "-i", "sine=frequency=247:duration=300",
            "-f", "lavfi", "-i", "sine=frequency=294:duration=300",
            "-filter_complex",
            "[0:a][1:a][2:a]amix=inputs=3:duration=first,tremolo=f=0.2:d=0.6,lowpass=f=800[a]",
            "-map", "[a]", path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return path
    except Exception as e:
        log("Music nahi bana, bina music chalega:", e); return None

# ---------- Font / Scene ----------
def font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except Exception: pass
    return ImageFont.load_default()
def title_font(title):
    naap = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    for size in range(66, 34, -2):
        f = font(size)
        if naap.textlength(title, font=f) <= W - 72: return f
    return font(36)
def subtitle_lines(line, fnt):
    naap = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    space = naap.textlength(" ", font=fnt)
    lines, cur, width = [], [], 0
    for idx, word in enumerate(line.split()):
        w = naap.textlength(word, font=fnt)
        if cur and width + space + w > W - 120:
            lines.append(cur); cur, width = [], 0
        cur.append((idx, word, w)); width += (space if len(cur) > 1 else 0) + w
    if cur: lines.append(cur)
    return line.split(), lines, space
def cover_bg(path):
    bg = Image.open(path).convert("RGB")
    bg = ImageEnhance.Sharpness(ImageEnhance.Contrast(
        ImageEnhance.Color(bg).enhance(1.08)).enhance(1.03)).enhance(1.15)
    chahiye_w, chahiye_h = int(W * 1.4), int(H * 1.4)
    scale = max(chahiye_w / bg.width, chahiye_h / bg.height)
    bg = bg.resize((int(bg.width * scale), int(bg.height * scale)), Image.LANCZOS)
    x = (bg.width - chahiye_w) // 2; y = (bg.height - chahiye_h) // 2
    return bg.crop((x, y, x + chahiye_w, y + chahiye_h))

def scene_frames(bg_path, char_imgs, caption, title, part_no, seconds, move, out_raw, scene_no=0):
    bg = cover_bg(bg_path); lamba = W > H
    kitne = len([c for c in char_imgs if c]); base_chars = []
    for char_img in char_imgs:
        if char_img is None: base_chars.append(None); continue
        unchai = int(H * (0.58 if lamba else 0.42)) if kitne > 1 else int(H * (0.64 if lamba else 0.48))
        ch = unchai; cw = int(char_img.width * ch / char_img.height)
        max_w = int(W * (0.34 if lamba else 0.52))
        if cw > max_w: cw = max_w; ch = int(char_img.height * cw / char_img.width)
        base_chars.append(char_img.resize((cw, ch), Image.LANCZOS))
    rnd = random.Random(scene_no * 77 + part_no)
    kan = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(3, 7),
            rnd.uniform(12, 38), rnd.uniform(0, 6.28)) for _ in range(42)]
    total = int(seconds * FPS)
    proc = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", out_raw],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    f_title, f_part, f_sub = title_font(title), font(50), font(50 if lamba else 55)
    words, lines, space = subtitle_lines(caption, f_sub)
    weights = [len(w) + 1 for w in words]; total_w = sum(weights) or 1
    starts, acc = [], 0
    for wt in weights: starts.append(acc / total_w); acc += wt
    zoom_paas = (scene_no % 2 == 0); zameen = H - (225 if lamba else 320)
    for i in range(total):
        t = i / max(1, total - 1); samay = i / FPS
        bada = 1.22 - 0.22 * t if zoom_paas else 1.0 + 0.22 * t
        cw, ch = int(W * bada), int(H * bada)
        x = int((bg.width - cw) * (t if zoom_paas else 1 - t)); y = int((bg.height - ch) * 0.45)
        frame = bg.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS).convert("RGBA")
        d = ImageDraw.Draw(frame, "RGBA")
        for kx, ky, size, speed, phase in kan:
            py = (ky - samay * speed) % H; px_ = kx + 26 * math.sin(samay * 0.7 + phase)
            d.ellipse([px_, py, px_ + size, py + size],
                      fill=(255, 240, 190, int(70 + 60 * abs(math.sin(samay + phase)))))
        for n, base_char in enumerate(base_chars):
            if base_char is None: continue
            saans = 1 + 0.015 * math.sin(samay * 2 * math.pi * 0.8 + n * 1.7)
            c = base_char.resize((int(base_char.width * saans), int(base_char.height * saans)), Image.LANCZOS)
            if kitne > 1 and n == 1:
                try: c = c.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                except Exception: c = c.transpose(Image.FLIP_LEFT_RIGHT)
            if move == "walk": c = c.rotate(2.5 * math.sin(samay * 2 * math.pi * 2 + n), resample=Image.BILINEAR, expand=True)
            elif move == "sad": c = c.rotate(3 * t, resample=Image.BILINEAR, expand=True)
            elif move == "happy": c = c.rotate(2 * math.sin(samay * 2 * math.pi * 3 + n), resample=Image.BILINEAR, expand=True)
            kinara = 0.16 if lamba else 0.04
            if kitne == 1:
                cx = (W - c.width) // 2
                if move == "walk": cx = int(-c.width * 0.3 + (W * 0.75) * t)
            elif n == 0: cx = int(W * kinara + (45 * t if move == "walk" else 0))
            else: cx = int(W - c.width - W * kinara - (45 * t if move == "walk" else 0))
            bob = int(18 * abs(math.sin(samay * 2 * math.pi * 2 + n))) if move == "walk" else 0
            if move == "happy": bob = int(24 * abs(math.sin(samay * 2 * math.pi * 3 + n)))
            cy = zameen - c.height - bob
            if move == "sad": cy += int(30 * t)
            parchhai = Image.new("RGBA", (c.width, 68), (0, 0, 0, 0))
            ImageDraw.Draw(parchhai).ellipse([15, 9, c.width - 15, 60], fill=(0, 0, 0, 120))
            parchhai = parchhai.filter(ImageFilter.GaussianBlur(14))
            frame.paste(parchhai, (cx, zameen - 20), parchhai)
            if move == "glow":
                glow = Image.new("RGBA", c.size, (255, 190, 60, 255))
                glow.putalpha(c.split()[3].filter(ImageFilter.GaussianBlur(26)).point(lambda a: int(a * abs(t - 0.5) * 1.6)))
                frame.paste(glow, (cx, cy), glow)
            frame.paste(c, (cx, cy), c)
        frame.alpha_composite(KAALIMA); d = ImageDraw.Draw(frame, "RGBA")
        ty = int(-150 + 150 * min(1, t * 6))
        d.rectangle([0, ty, W, ty + 150], fill=(0, 0, 0, 150))
        d.text(((W - d.textlength(title, font=f_title)) / 2, ty + 42), title, font=f_title, fill=(255, 215, 90))
        label = f"PART {part_no}"; tw = d.textlength(label, font=f_part)
        d.rounded_rectangle([W - tw - 66, 165, W - 27, 252], 21, fill=(200, 30, 30, 235))
        d.text((W - tw - 46, 180), label, font=f_part, fill=(255, 255, 255))
        abhi = 0
        for idx, s in enumerate(starts):
            if t >= s: abhi = idx
        box_h = 84 + len(lines) * 72
        d.rounded_rectangle([21, H - box_h - 18, W - 21, H - 21], 33, fill=(0, 0, 0, 170))
        for j, ln in enumerate(lines):
            line_w = sum(w for _, _, w in ln) + space * (len(ln) - 1); cx = (W - line_w) / 2
            for idx, word, w in ln:
                d.text((cx, H - box_h + 30 + j * 72), word, font=f_sub,
                       fill=(255, 215, 60) if idx == abhi else (255, 255, 255)); cx += w + space
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    if proc.returncode != 0: raise RuntimeError("Scene ka video nahi bana")

def photo_wala_scene(bg_path, caption, title, part_no, seconds, out_raw):
    log("Photo wala scene bana raha hun")
    img = cover_bg(bg_path).resize((W, H), Image.LANCZOS); d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, 150], fill=(0, 0, 0, 150)); f = title_font(title)
    d.text(((W - d.textlength(title, font=f)) / 2, 42), title, font=f, fill=(255, 215, 90))
    d.rectangle([0, H - 255, W, H], fill=(0, 0, 0, 170))
    shabdon = caption.split()
    for j in range(0, len(shabdon), 6):
        d.text((54, H - 217 + (j // 6) * 72), " ".join(shabdon[j:j+6]), font=font(50), fill=(255, 255, 255))
    img.save("poster.jpg", quality=92)
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "poster.jpg", "-t", str(seconds),
                    "-r", str(FPS), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", out_raw],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def jodo(clips, out="reel.mp4"):
    if len(clips) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", clips[0], "-c", "copy", out], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return out
    try:
        durations = [duration(c) for c in clips]; cmd = ["ffmpeg", "-y"]
        for c in clips: cmd += ["-i", c]
        parts, vlabel, alabel = [], "0:v", "0:a"
        for i in range(1, len(clips)):
            offset = sum(durations[:i]) - 0.5 * i
            parts.append(f"[{vlabel}][{i}:v]xfade=transition=fade:duration=0.5:offset={offset:.2f}[v{i}]")
            parts.append(f"[{alabel}][{i}:a]acrossfade=d=0.5[a{i}]"); vlabel, alabel = f"v{i}", f"a{i}"
        cmd += ["-filter_complex", ";".join(parts), "-map", f"[{vlabel}]", "-map", f"[{alabel}]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", out]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return out
    except Exception as e: log("Fade se nahi juda, seedha jod raha hun:", e)
    open("list.txt", "w").write("\n".join(f"file '{c}'" for c in clips))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", out],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return out

def ek_scene(sc, bag, music, i, title, part_no, pehchan=""):
    seed = random.randint(1, 99999); bg_path = f"bg{pehchan}{i}.jpg"
    bg_photo(sc, bag, seed, bg_path)
    char_imgs = [character_photo(sc.get("char_name"), sc.get("char_desc"), bag, seed + 7,
                                 sc.get("expression", "udass"), sc.get("action", ""), sc.get("prop", ""))]
    if sc.get("char2_name"):
        log("Is scene me do character:", sc["char_name"], "aur", sc["char2_name"])
        char_imgs.append(character_photo(sc["char2_name"], sc.get("char2_desc"), bag, seed + 21,
                                         sc.get("expression", "udass"), "", ""))
    caption = sc.get("line_hinglish") or sc["line"]; audio = f"a{pehchan}{i}.mp3"
    secs = voice(sc["line"], audio, sc.get("expression", "udass"), i, 6) + 0.55; raw = f"s{pehchan}{i}.mp4"
    try:
        scene_frames(bg_path, char_imgs, caption, title, part_no, secs, sc.get("move", "stand"), raw, scene_no=i)
    except Exception as e:
        log("Hilne wala scene fail:", e); photo_wala_scene(bg_path, caption, title, part_no, secs, raw)
    clip = f"c{pehchan}{i}.mp4"; koshish = []
    if music:
        koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio, "-stream_loop", "-1", "-i", music,
            "-filter_complex", f"[1:a]loudnorm,volume=1.0[v];[2:a]volume=0.045,atrim=0:{secs:.2f}[m];[v][m]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{secs:.2f}", clip])
    koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-t", f"{secs:.2f}", clip])
    for cmd in koshish:
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return clip, secs
        except Exception as e: log("Scene jodne me fail, dusra tareeka:", e)
    raise RuntimeError("Scene bilkul nahi bana")

def make_reel(story, part_no, bag):
    size_badlo(1080, 1920); scenes = story["parts"][part_no - 1]["scenes"]; music = make_music(); clips = []
    for i, sc in enumerate(scenes):
        log(f"Scene {i+1}/{len(scenes)}:", sc.get("line_hinglish", "")[:50])
        try:
            clip, secs = ek_scene(sc, bag, music, i, story["title"], part_no); clips.append(clip)
        except Exception as e: log(f"Scene {i+1} chhod diya:", e)
    if not clips: raise RuntimeError("Ek bhi scene nahi bana")
    return jodo(clips, "reel.mp4")

def make_long(story, bag):
    log("LONG VIDEO banana shuru"); size_badlo(1920, 1080); music = make_music()
    clips, part_starts, samay, gin = [], [], 0.0, 0
    for p, part in enumerate(story["parts"]):
        part_starts.append(max(0.0, samay - 0.5 * len(clips)))
        for sc in part["scenes"]:
            log(f"Long Part {p+1} scene:", sc.get("line_hinglish", "")[:50])
            try:
                clip, secs = ek_scene(sc, bag, music, gin, story["title"], p + 1, pehchan="L")
                clips.append(clip); samay += secs; gin += 1
            except Exception as e: log("Long ka scene chhod diya:", e); gin += 1
    if not clips:
        size_badlo(1080, 1920); raise RuntimeError("Long video ka ek bhi scene nahi bana")
    out = jodo(clips, "long.mp4"); size_badlo(1080, 1920)
    log("Long video ban gayi, lambai:", round(duration(out))); return out, part_starts



def user_script_se_story(text):
    # User ne seedhi script likhi hai, direction/expression Gemini bharega
    # User ki line badli nahi jayegi, sirf scene me baanti jayegi
    prompt = f"""Neeche user ne khud kahani ki script likhi hai. Tumhe isko scene me baantna hai.
NIYAM:
- User ki line KA SHABD MAT BADLO. Jaisa likha hai waisa hi rakho.
- Script ko 4 part me baanto, har part me 6 scene. Line kam hon to ek line ko
  do hisse me tod do, zyada hon to jod do, lekin shabd wahi rahen.
- line Devanagari me do. User ne Roman me likha hai to use Devanagari me badal do,
  shabd wahi rahenge. line_hinglish Roman Hindi me, English anuvaad bilkul nahi.
- Har scene ke liye English me ye bharo: bg_name, bg (15 shabd se zyada, koi janwar nahi),
  char_name, char_desc (12 shabd se zyada, har baar ek jaisa), char2_name, char2_desc,
  action (8-12 shabd), expression (happy/sad/scared/angry/clever/surprised/proud/tired),
  prop, samay (subah/din/shaam/raat), move (walk/stand/glow/sad/happy)
- title_hinglish chhota sa, 5 shabd se zyada nahi.
Sirf JSON do, format:
{{"title_hinglish":"...","parts":[{{"scenes":[{{"line":"...","line_hinglish":"...","bg_name":"jungle","bg":"...","char_name":"bandar","char_desc":"...","char2_name":"","char2_desc":"","action":"...","expression":"happy","prop":"","samay":"din","move":"stand"}}]}}]}}

USER KI SCRIPT:
{text[:6000]}"""
    for attempt in range(3):
        try:
            t = re.sub(r"```json|```", "", gemini(prompt)).strip()
            story = saaf_story(json.loads(t[t.find("{"):t.rfind("}") + 1]), "User ki script")
            if script_bhasha_theek(story):
                log("User ki script scene me bant gayi, direction bhar gaya")
                return story
            log("User script ki bhasha theek nahi aayi, dobara")
        except Exception as e:
            log("User script nahi banti:", e)
    raise RuntimeError("Tumhari script scene me nahi bant payi, series.txt waisi hi rakhi hai")

# ---------- YouTube Thumbnail ----------
def thumbnail_gemini(story, topic):
    # Gemini se alag se thumbnail ka prompt + bada text mangta hai
    lines = "\n".join(sc["line_hinglish"] for part in story["parts"] for sc in part["scenes"][:3])
    try:
        prompt = f"""YouTube thumbnail ke liye socho. Bachchon ki Hindi kahani hai.
Topic: {topic}
Title: {story['title']}
Kahani ki shuruaat:
{lines}
Thumbnail ki quality bahut acchi honi chahiye, isliye ye niyam rakho:
- 1280x720, 16:9, HD, saaf aur chamkile rang
- Character ka chehra bada aur saaf, expression zor ka (hairaan/khush/dara hua)
- Background simple, character se alag rang ka, taaki character ubhar ke dikhe
- Sirf 3-4 bade shabd, mobile par chhoti screen me bhi padhe jayen
- Click karne wala sawal ya hairaani ho, kahani ka jawab thumbnail me mat do
Sirf JSON do:
{{"bada_text":"3-4 shabd Hinglish me, jaise KACHHUA JEET GAYA?",
"expression":"happy/sad/scared/surprised me se ek",
"thumbnail_prompt":"English me poora image prompt, 60-80 shabd, upar wale saare niyam ke saath, no text in image likha ho"}}"""
        text = re.sub(r"```json|```", "", gemini(prompt)).strip()
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
        bada = str(data.get("bada_text") or story["title"]).strip()[:40]
        expr = str(data.get("expression") or "surprised").strip().lower()
        tprompt = str(data.get("thumbnail_prompt") or "").strip()
        if tprompt:
            log("Thumbnail prompt Gemini se aaya:", bada)
            return bada, expr, tprompt
    except Exception as e:
        log("Thumbnail prompt Gemini se nahi aaya, apna bana raha hun:", e)
    bada = story["title"].upper()
    tprompt = (f"YouTube thumbnail, 1280x720, 16:9, HD quality, flat vector cartoon, "
               f"big close-up cute animal characters from {story['title']}, surprised expression, "
               "bright saturated colors, simple contrasting background, characters on right side, "
               "empty space on left side for big text, thick outlines, no text, no words, no watermark")
    return bada, "surprised", tprompt

def make_thumbnail(story, topic, bag):
    # Thumbnail code khud banayega: bg + bade character + bada text
    # AI photo me text galat banta hai, isliye text PIL se likha jayega
    bada_text, expr, tprompt = thumbnail_gemini(story, topic)
    pehla = story["parts"][0]["scenes"][0]
    size_badlo(1280, 720)
    bg_photo(pehla, bag, random.randint(1, 99999), "thumb_bg.jpg")
    img = cover_bg("thumb_bg.jpg").resize((1280, 720), Image.LANCZOS).convert("RGBA")
    img = ImageEnhance.Color(img).enhance(1.25)
    img = ImageEnhance.Contrast(img).enhance(1.08)
    # Character right side me bade
    chars = []
    c1 = character_photo(pehla.get("char_name"), pehla.get("char_desc"), bag,
                         random.randint(1, 99999), expression_bucket(expr), "", pehla.get("prop", ""))
    if c1: chars.append(c1)
    # Dusra character kisi scene se dhundho
    for part in story["parts"]:
        for sc in part["scenes"]:
            if sc.get("char2_name"):
                c2 = character_photo(sc["char2_name"], sc.get("char2_desc"), bag,
                                     random.randint(1, 99999), expression_bucket(expr), "", "")
                if c2: chars.append(c2)
                break
        if len(chars) > 1: break
    for n, c in enumerate(chars[:2]):
        unchai = 620 if n == 0 else 500
        cw = int(c.width * unchai / c.height)
        if cw > 560: cw = 560; unchai = int(c.height * cw / c.width)
        c = c.resize((cw, unchai), Image.LANCZOS)
        x = 1280 - cw - 30 - n * 330
        y = 720 - unchai - 10
        # Safed kinara, character ubhar ke dikhe
        kinara = Image.new("RGBA", c.size, (255, 255, 255, 255))
        kinara.putalpha(c.split()[3].filter(ImageFilter.MaxFilter(15)))
        img.paste(kinara, (x, y), kinara)
        img.paste(c, (x, y), c)
    d = ImageDraw.Draw(img, "RGBA")
    # Left side halka kaala, text saaf padhe
    d.rectangle([0, 0, 700, 720], fill=(0, 0, 0, 90))
    # Bada text, shabd tod ke
    shabd = bada_text.upper().split()
    lines, cur = [], ""
    for w in shabd:
        if len(cur + " " + w) > 12 and cur: lines.append(cur); cur = w
        else: cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    f = font(105 if len(lines) <= 3 else 88)
    y = max(60, (720 - len(lines) * 125) // 2)
    for ln in lines:
        for dx, dy in [(4,4),(-4,4),(4,-4),(-4,-4),(0,5),(5,0)]:
            d.text((45 + dx, y + dy), ln, font=f, fill=(0, 0, 0))
        d.text((45, y), ln, font=f, fill=(255, 215, 40))
        y += 125
    # Neeche lal patti
    d.rectangle([0, 655, 1280, 720], fill=(200, 30, 30))
    d.text((45, 668), "POORI KAHANI  |  HINDI KAHANI", font=font(42), fill=(255, 255, 255))
    img.convert("RGB").save("thumbnail.jpg", quality=95)
    size_badlo(1080, 1920)
    log("Thumbnail ban gaya:", bada_text)
    return "thumbnail.jpg", bada_text, tprompt

def long_bhejo(state, bag):
    story = state["story"]; long_path, part_starts = make_long(story, bag)
    thumb_path, thumb_text, thumb_prompt = make_thumbnail(story, state["topic"], bag)
    details = youtube_details(story, state["topic"], part_starts, thumb_text, thumb_prompt)
    tg_photo(thumb_path, f"{story['title']} | YouTube Thumbnail 1280x720\nBada text: {thumb_text}")
    gaya = tg_video(long_path, f"{story['title']} | Poori Kahani | YouTube ke liye")
    if gaya: tg_text("Long video upar bhej di hai. YouTube details:\n\n" + details)
    else: tg_text("Long video ban gayi lekin Telegram par nahi gayi, GitHub Actions me kahani-reel naam se long.mp4 milegi.\n\nYouTube details:\n\n" + details)
    return True

# ---------- Main ----------
def main():
    log("VERSION KAHANI-24 chal raha hai")
    secrets = [("GEMINI_API_KEY", GEMINI_API_KEY), ("GOOGLE_DRIVE_JSON", GOOGLE_DRIVE_JSON),
               ("KAHANI_FOLDER_ID", KAHANI_FOLDER_ID),
               ("TELEGRAM_BOT_TOKEN_KAHANI", TELEGRAM_BOT_TOKEN_KAHANI),
               ("TG_CHAT_ID", TG_CHAT_ID), ("CF_ACCOUNT_ID", CF_ACCOUNT_ID), ("CF_TOKEN", CF_TOKEN)]
    for name, val in secrets: log(name, "mila:", bool(val))
    gayab = [name for name, val in secrets if not val]
    if gayab: raise RuntimeError("Ye secret nahi mile: " + ", ".join(gayab))
    if not telegram_check():
        raise RuntimeError("Telegram token galat hai. BotFather se naya token leke "
                           "TELEGRAM_BOT_TOKEN_KAHANI secret me dalo")
    try:
        svc = drive()
        topics_dir = d_folder(svc, KAHANI_FOLDER_ID, "topics")
        ongoing_dir = d_folder(svc, KAHANI_FOLDER_ID, "ongoing")
        done_dir = d_folder(svc, KAHANI_FOLDER_ID, "ho_gaya")
        bag = Bag(svc, d_folder(svc, KAHANI_FOLDER_ID, "characters"))
        topics_text = d_read(svc, topics_dir, "topics.txt")
        series_text = d_read(svc, ongoing_dir, "series.txt")
        done_text = d_read(svc, done_dir, "ho_gaya_topics.txt")
    except Exception as e:
        raise RuntimeError(f"Drive nahi khula, ruk gaya. Wajah: {e}")
    if not topics_text.strip():
        topics_text = "\n\n".join(DEFAULT_TOPICS)
        d_write(svc, topics_dir, "topics.txt", topics_text)
    def kahani_khatam(state):
        stamp = time.strftime("%Y-%m-%d %H:%M")
        d_write(svc, done_dir, "ho_gaya_topics.txt",
                (done_text + f"\n{state['topic']} | BAN GAYA {stamp}\n").strip() + "\n")
        d_write(svc, ongoing_dir, "series.txt", "")
        rest = [t for t in topics_text.splitlines() if t.strip() and t.strip() != state["topic"]]
        d_write(svc, topics_dir, "topics.txt", "\n\n".join(rest))
        tg_text(f"Kahani poori ho gayi: {state['story']['title']}\nLong video bhi ban gayi. Agli baar naya topic chalega.")
    state = None
    if series_text.strip() and "{" not in series_text:
        # JSON nahi hai matlab user ne khud script likhi hai
        log("series.txt me tumhari likhi script mili, direction bhar raha hun")
        tg_text("Tumhari likhi script mil gayi. Direction, expression, background bhar raha hun, line tumhari waisi hi rahegi...")
        story = user_script_se_story(series_text.strip())
        state = {"topic": story["title"] + " | User ki script", "ho_gaye_part": [],
                 "part": 1, "story": story}
        if not d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            raise RuntimeError("Script Drive me save nahi hui, ruk gaya")
        tg_text(f"Script taiyaar hai: {story['title']}\nAb Part 1 ban raha hai...")
    elif series_text.strip():
        try:
            state = state_padho(series_text)
            if any(b in state.get("topic", "").lower() for b in BAND_TOPIC):
                log("Purani series band topic ki hai, khali karke nayi bachchon ki kahani shuru")
                d_write(svc, ongoing_dir, "series.txt", ""); state = None
            else:
                state["story"] = saaf_story(state["story"], state["topic"])
                state["part"] = int(state.get("part") or 1)
                if not isinstance(state.get("ho_gaye_part"), list):
                    state["ho_gaye_part"] = list(range(1, state["part"]))
                if state.get("long_pending"):
                    log("Pichli baar long video reh gayi thi, pehle wahi bana raha hun")
                    long_bhejo(state, bag); kahani_khatam(state); return
                log("Ban chuki kahani waisi hi chalegi, script dobara nahi banegi")
        except RuntimeError: raise
        except Exception as e:
            log("Purani series kharab hai, nayi shuru:", e); state = None
    if not state:
        topics = [t.strip() for t in topics_text.splitlines() if t.strip()]
        topics = [t for t in topics if not any(b in t.lower() for b in BAND_TOPIC)]
        if not topics:
            topics = list(DEFAULT_TOPICS)
            d_write(svc, topics_dir, "topics.txt", "\n\n".join(topics))
            log("Topics me sirf band wale topic the, bachchon wale topic bhar diye")
        done_names = done_text.lower()
        topics = [t for t in topics if t.split("|")[0].strip().lower() not in done_names] or topics
        topic = topics[0]; log("Naya topic:", topic)
        tg_text(f"Nayi bachchon ki kahani shuru: {topic}\nGemini script bana raha hai, Agent Checker check karega...")
        state = {"topic": topic, "ho_gaye_part": [], "part": 1, "story": make_story(topic)}
        if not d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            raise RuntimeError("Script Drive me save nahi hui, ruk gaya")
    story = state["story"]; total = len(story["parts"])
    part = min(max(1, state["part"]), total)
    log(f"{story['title']} - Part {part}/{total}, ho gaye:", state["ho_gaye_part"])
    # AGENT CHECKER: reel se pehle script report
    kamiya, salah = agent_check_script(story, state["topic"])
    reel = make_reel(story, part, bag)
    kamiya = kamiya + agent_check_reel(reel, part)
    log("Reel ban gayi, GitHub me kahani-reel naam se save ho jayegi")
    caption = f"{story['title']} | Part {part}/{total}\n{state['topic']}"
    if part < total: caption += f"\nAgla part kal. Part {part+1} dekhna hai to comment karo."
    gaya = tg_video(reel, caption)
    # Reel ke saath script + title + tags + description bhi Telegram par
    try:
        tg_text(reel_details(story, state["topic"], part, total))
    except Exception as e:
        log("Reel details nahi gayi, reel fir bhi theek hai:", e)
    agent_report(kamiya, salah, f"{story['title']} Part {part}")
    if not gaya:
        log("Reel Telegram par nahi gayi, ho gaya mark nahi kiya"); return
    if part not in state["ho_gaye_part"]: state["ho_gaye_part"].append(part)
    if part >= total:
        state["long_pending"] = True
        d_write(svc, ongoing_dir, "series.txt", state_text(state))
        tg_text(f"Part {part} ho gaya. Ab long video 16:9 me bana raha hun...")
        long_bhejo(state, bag); kahani_khatam(state)
    else:
        state["part"] = part + 1
        if d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            log("Part", part, "ho gaya mark kar diya, ho gaye:", state["ho_gaye_part"])
        else:
            tg_text(f"Part {part} Telegram par gaya lekin Drive me mark save nahi hua.")
    log("Ho gaya")

if __name__ == "__main__":
    try: main()
    except Exception as e:
        log("FAIL:", e); tg_text(f"Kahani reel is baar nahi bani:\n{e}"); raise
