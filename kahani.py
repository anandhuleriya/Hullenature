# VERSION KAHANI-18 - SCENE ANALYSIS + NIGRANI SWARM + PROMPT THEEK
# Swarm checker ki pakdi galtiyaan theek ki gayi:
# 1) expression sirf 4 bucket: khush/dara/udass/gussa, free-text nahi
# 2) photo_nigrani poori reel me max 12 baar, 429 aaye to band, photo chhoti karke bheji
# 3) aakhri koshish wali photo kami ke saath bhi accept, reel nahi rukegi
# 4) prop sirf character ke saath, bg me nahi (duplicate nahi hoga)
# 5) action character ke pose me gaya, sirf kagaz par nahi raha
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

W, H, FPS = 720, 1280, 24
STYLE = (", flat vector cartoon for a childrens storybook, big cute eyes, "
         "simple solid colors, thick black outlines, clean shapes, "
         "NOT realistic, NOT a photo, NOT 3D render, no text, no words, no watermark")
MODELS = ["gemini-2.5-flash-lite", "gemini-3.1-flash-lite",
          "gemini-2.5-flash", "gemini-3.5-flash-lite"]
DEFAULT_TOPICS = [
    "Khargosh aur Kachhua | Kachhue ka pahlu", "Ramayana | Ravana ka pahlu",
    "Mahabharata | Karna ka pahlu", "Bandar aur topi wala | Bandar ka pahlu",
    "Krishna aur Kaliya Naag | Kaliya ka pahlu", "Pyaasa kauwa | Kauwe ka pahlu",
    "Mahabharata | Eklavya ka pahlu", "Lomdi aur angur | Lomdi ka pahlu",
]
# Nigrani ki seema (swarm checker ke kehne par)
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
    return EXPRESSION_BUCKET.get(str(e or "").strip().lower(), "khush")

def log(*a): print(*a, flush=True)
def state_text(state): return json.dumps(state, ensure_ascii=False, indent=2)

def kinare_kaale():
    chhota = Image.new("L", (90, 160), 0)
    ImageDraw.Draw(chhota).ellipse([-25, -45, 115, 205], fill=255)
    mask = chhota.resize((W, H)).filter(ImageFilter.GaussianBlur(60))
    kaala = Image.new("RGBA", (W, H), (0, 0, 0, 110))
    kaala.putalpha(mask.point(lambda a: 110 - int(a * 110 / 255)))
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

# ---------- NIGRANI SWARM ----------
def script_nigrani(story):
    kamiya, pehla, dusra = [], set(), set()
    for p, part in enumerate(story["parts"]):
        for i, sc in enumerate(part["scenes"]):
            jagah = f"Part {p+1} Scene {i+1}"
            pehla.add(sc["char_name"].lower())
            if sc.get("char2_name"): dusra.add(sc["char2_name"].lower())
            if len(sc.get("char_desc", "").split()) < 8:
                kamiya.append(f"{jagah}: char_desc chhota hai")
            if len(sc.get("bg", "").split()) < 10:
                kamiya.append(f"{jagah}: bg chhota hai")
            if not sc.get("action"): kamiya.append(f"{jagah}: action nahi hai")
            if not sc.get("expression"): kamiya.append(f"{jagah}: expression nahi hai")
    if len(pehla) > 2: kamiya.append(f"Pehle character ka naam badal raha hai: {pehla}")
    log("NIGRANI script kamiya:", len(kamiya))
    for k in kamiya[:15]: log(" -", k)
    return kamiya

def photo_nigrani(path, ummeed):
    # Seema: max 12 baar, 429 aaye to band, fail ho to photo chalegi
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
        for sc in ((part or {}).get("scenes") or [])[:5]:
            if not isinstance(sc, dict) or not str(sc.get("line") or "").strip(): continue
            scenes.append({
                "line": str(sc["line"]).strip(),
                "line_hinglish": str(sc.get("line_hinglish") or "").strip(),
                "bg_name": str(sc.get("bg_name") or "jungle"),
                "bg": str(sc.get("bg") or "green jungle with tall trees and sunlight in daytime"),
                "char_name": str(sc.get("char_name") or "hero"),
                "char_desc": str(sc.get("char_desc") or "cute cartoon character"),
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

def make_story(topic):
    prompt = f"""Tum Hindi kahani likhne wale ho. Topic: {topic}
Ye mashhoor kahani usi character ke doosre pahlu se sunani hai. Ek sunane wala
poori kahani samjha raha hai, jaise "Usne socha tha ki..." wale andaz me.
Asli kahani ki ghatnayen rakho, lekin matlab aur ehsaas us character ki taraf se ho.
Doosra pahlu matlab wo baat jo koi nahi janta. Aisi chhupi wajah socho jo asli
kahani se judti ho. Kahani jhoothi mat banao, ghatna wahi rakho, wajah nayi rakho.
Har part ki pehli line me hook wala sawal ho. Beech me ek majedar baat ho.
Character ke man ki baat batao. Har part ke aakhir me baat adhoori chhodo,
jawab mat do. Agle part ki pehli line usi ka jawab de. Seekh sabse aakhir me do.
Poori kahani ko 4 part me todo. Har part me 5 scene.
Har scene ke liye:
- line: Hindi Devanagari me, 12-18 shabd. Number Hindi shabdo me.
- line_hinglish: wahi line Roman aksharo me.
- title_hinglish: chhota title Roman me, 5 shabd se zyada nahi.
Har part ke aakhri scene me suspense sawal. Aakhri part me kahani khatam aur seekh.
Har scene ke liye English me ye bhi do, ye photo ke liye hai, soch ke likho:
- bg_name: jagah ka ek shabd ka naam, ek hi jagah ka naam har baar ek jaisa.
- bg: sirf jagah, kam se kam 15 shabd, ped paudhe samay roshni sab. Koi aadmi nahi.
  Ek hi jagah ka varnan har baar bilkul ek jaisa.
- char_name: pehle character ka ek shabd ka naam, har baar ek jaisa.
- char_desc: kam se kam 12 shabd, rang size shakal kapde nishan. Har baar bilkul ek jaisa.
- char2_name: dusre character ka ek shabd ka naam. Dono mukhya character har part
  ke kam se kam 3 scene me ek saath. Sirf akela ho tab khali chhodo.
- char2_desc: kam se kam 12 shabd, har baar bilkul ek jaisa.
- action: pehla character is scene me kar kya raha hai, English 8-12 shabd.
  Jaise "running fast on jungle path looking back"
- expression: sirf inme se ek: happy, sad, scared, angry, clever, surprised, proud, tired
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
            kamiya = script_nigrani(story)
            if len(kamiya) < sabse_kam: sabse_achhi, sabse_kam = story, len(kamiya)
            # Swarm seema: sirf ek baar dobara, aur kam kamiya wali rakho
            if len(kamiya) > 6 and attempt == 0:
                log("NIGRANI: kamiya zyada, ek baar script dobara mang raha hun"); continue
            return sabse_achhi
        except Exception as e:
            last = e; log("Script nahi bani:", e)
    if sabse_achhi: return sabse_achhi
    raise RuntimeError(f"Kahani nahi bani, topic wahi rahega. ({last})")

def youtube_details(story, topic, part_starts):
    chapters = "\n".join(f"{int(s//60):02d}:{int(s%60):02d} Part {i+1}" for i, s in enumerate(part_starts))
    lines = "\n".join(sc["line_hinglish"] for part in story["parts"] for sc in part["scenes"])
    try:
        prompt = f"""YouTube ke liye is Hindi kahani ki details banao. Topic: {topic}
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
             f"TAGS:\n{tags}\n\nSCRIPT:\n" + "\n".join(script_lines).strip())
    open("details.txt", "w", encoding="utf-8").write(poori)
    log("YouTube details ban gayi")
    return poori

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
    for url in [f"{base}?width=720&height=1280&seed={seed}&nologo=true",
                f"{base}?width=720&height=1280&seed={seed+1000}&nologo=true&model=flux",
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
    img = Image.new("RGB", (720, 1280)); d = ImageDraw.Draw(img, "RGBA")
    for y in range(1280):
        t = y / 1280
        d.line([(0, y), (720, y)], fill=tuple(int(upar[i] + (neeche[i] - upar[i]) * t) for i in range(3)))
    d.ellipse([500, 90, 660, 250], fill=(255, 220, 120, 220))
    for i in range(7):
        x = rnd.randint(-80, 640); h = rnd.randint(260, 520)
        d.polygon([(x, 1280), (x + 90, 1280 - h), (x + 180, 1280)], fill=(25, 80, 45, 200))
    img.filter(ImageFilter.GaussianBlur(3)).save(path, "JPEG")
    log("Rang wala background banaya")

def cut_kinare_se(path):
    img = Image.open(path).convert("RGB")
    if img.width > 480: img = img.resize((480, int(img.height * 480 / img.width)))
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
    # Key me samay + bg ka hash, purani galat bg nahi uthegi. Prop bg me NAHI (swarm)
    key = "bg_" + slug(sc.get("bg_name")) + "_" + slug(sc.get("samay") or "din") + "_" + chhota_hash(sc.get("bg")) + "_v18.jpg"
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

def character_photo(name, desc, bag, seed, expression="khush", action="", prop=""):
    if not name: return None
    bucket = expression if expression in EXPRESSION_EN else expression_bucket(expression)
    # Action ka bucket: sirf pose wala shabd, poora action key me nahi
    pose = "pose"
    for shabd in ("running", "walking", "sitting", "sleeping", "jumping", "climbing", "drinking", "eating"):
        if shabd in (action or "").lower(): pose = shabd; break
    key = slug(name) + "_" + chhota_hash(desc) + "_" + bucket + "_" + pose + "_v18.png"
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
    aakhri = None
    for koshish in range(3):
        if not photo(mang, "char_new.jpg", seed + koshish * 131, solid=True):
            continue
        # Nigrani: aakhri koshish par kami ke saath bhi accept (swarm seema)
        if koshish < 2:
            theek, kami = photo_nigrani("char_new.jpg", f"ek akela {name}, {desc}, {action}")
            if not theek:
                log(name, "nigrani ne roka, dobara:", kami); continue
        try: img = cut_kinare_se("char_new.jpg")
        except Exception as e: log(name, "kata nahi:", e); img = None
        if img is not None:
            aakhri = img
            bag.put_img(key, img); return img
        log(name, "saaf nahi kata, dobara bana raha hun")
    if aakhri is not None: return aakhri
    log(name, "saaf nahi bana, bina uske chalega")
    return None

# ---------- Awaaz ----------
def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip())
def voice(text, path):
    for awaaz, pitch, rate in [("hi-IN-SwaraNeural", "-10Hz", "-5%"),
                               ("hi-IN-SwaraNeural", "-5Hz", "-8%"),
                               ("hi-IN-MadhurNeural", "-10Hz", "-5%")]:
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
    for size in range(44, 22, -2):
        f = font(size)
        if naap.textlength(title, font=f) <= W - 48: return f
    return font(24)
def subtitle_lines(line, fnt):
    naap = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    space = naap.textlength(" ", font=fnt)
    lines, cur, width = [], [], 0
    for idx, word in enumerate(line.split()):
        w = naap.textlength(word, font=fnt)
        if cur and width + space + w > W - 80:
            lines.append(cur); cur, width = [], 0
        cur.append((idx, word, w)); width += (space if len(cur) > 1 else 0) + w
    if cur: lines.append(cur)
    return line.split(), lines, space
def cover_bg(path):
    bg = Image.open(path).convert("RGB")
    bg = ImageEnhance.Sharpness(ImageEnhance.Contrast(
        ImageEnhance.Color(bg).enhance(1.08)).enhance(1.03)).enhance(1.12)
    chahiye_w, chahiye_h = int(W * 1.4), int(H * 1.4)
    scale = max(chahiye_w / bg.width, chahiye_h / bg.height)
    bg = bg.resize((int(bg.width * scale), int(bg.height * scale)))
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
        base_chars.append(char_img.resize((cw, ch)))
    rnd = random.Random(scene_no * 77 + part_no)
    kan = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(2, 5),
            rnd.uniform(8, 26), rnd.uniform(0, 6.28)) for _ in range(42)]
    total = int(seconds * FPS)
    proc = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", out_raw],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    f_title, f_part, f_sub = title_font(title), font(34), font(34 if lamba else 37)
    words, lines, space = subtitle_lines(caption, f_sub)
    weights = [len(w) + 1 for w in words]; total_w = sum(weights) or 1
    starts, acc = [], 0
    for wt in weights: starts.append(acc / total_w); acc += wt
    zoom_paas = (scene_no % 2 == 0); zameen = H - (150 if lamba else 215)
    for i in range(total):
        t = i / max(1, total - 1); samay = i / FPS
        bada = 1.22 - 0.22 * t if zoom_paas else 1.0 + 0.22 * t
        cw, ch = int(W * bada), int(H * bada)
        x = int((bg.width - cw) * (t if zoom_paas else 1 - t)); y = int((bg.height - ch) * 0.45)
        frame = bg.crop((x, y, x + cw, y + ch)).resize((W, H)).convert("RGBA")
        d = ImageDraw.Draw(frame, "RGBA")
        for kx, ky, size, speed, phase in kan:
            py = (ky - samay * speed) % H; px_ = kx + 18 * math.sin(samay * 0.7 + phase)
            d.ellipse([px_, py, px_ + size, py + size],
                      fill=(255, 240, 190, int(70 + 60 * abs(math.sin(samay + phase)))))
        for n, base_char in enumerate(base_chars):
            if base_char is None: continue
            saans = 1 + 0.015 * math.sin(samay * 2 * math.pi * 0.8 + n * 1.7)
            c = base_char.resize((int(base_char.width * saans), int(base_char.height * saans)))
            # Dusra character pehle ki taraf dekhe (prop ulta na ho isliye prompt me no text hai)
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
            elif n == 0: cx = int(W * kinara + (30 * t if move == "walk" else 0))
            else: cx = int(W - c.width - W * kinara - (30 * t if move == "walk" else 0))
            bob = int(12 * abs(math.sin(samay * 2 * math.pi * 2 + n))) if move == "walk" else 0
            if move == "happy": bob = int(16 * abs(math.sin(samay * 2 * math.pi * 3 + n)))
            cy = zameen - c.height - bob
            if move == "sad": cy += int(20 * t)
            parchhai = Image.new("RGBA", (c.width, 46), (0, 0, 0, 0))
            ImageDraw.Draw(parchhai).ellipse([10, 6, c.width - 10, 40], fill=(0, 0, 0, 120))
            parchhai = parchhai.filter(ImageFilter.GaussianBlur(10))
            frame.paste(parchhai, (cx, zameen - 13), parchhai)
            if move == "glow":
                glow = Image.new("RGBA", c.size, (255, 190, 60, 255))
                glow.putalpha(c.split()[3].filter(ImageFilter.GaussianBlur(18)).point(lambda a: int(a * abs(t - 0.5) * 1.6)))
                frame.paste(glow, (cx, cy), glow)
            frame.paste(c, (cx, cy), c)
        frame.alpha_composite(KAALIMA); d = ImageDraw.Draw(frame, "RGBA")
        ty = int(-100 + 100 * min(1, t * 6))
        d.rectangle([0, ty, W, ty + 100], fill=(0, 0, 0, 150))
        d.text(((W - d.textlength(title, font=f_title)) / 2, ty + 28), title, font=f_title, fill=(255, 215, 90))
        label = f"PART {part_no}"; tw = d.textlength(label, font=f_part)
        d.rounded_rectangle([W - tw - 44, 110, W - 18, 168], 14, fill=(200, 30, 30, 235))
        d.text((W - tw - 31, 120), label, font=f_part, fill=(255, 255, 255))
        abhi = 0
        for idx, s in enumerate(starts):
            if t >= s: abhi = idx
        box_h = 56 + len(lines) * 48
        d.rounded_rectangle([14, H - box_h - 12, W - 14, H - 14], 22, fill=(0, 0, 0, 170))
        for j, ln in enumerate(lines):
            line_w = sum(w for _, _, w in ln) + space * (len(ln) - 1); cx = (W - line_w) / 2
            for idx, word, w in ln:
                d.text((cx, H - box_h + 20 + j * 48), word, font=f_sub,
                       fill=(255, 215, 60) if idx == abhi else (255, 255, 255)); cx += w + space
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    if proc.returncode != 0: raise RuntimeError("Scene ka video nahi bana")

def photo_wala_scene(bg_path, caption, title, part_no, seconds, out_raw):
    log("Photo wala scene bana raha hun")
    img = cover_bg(bg_path).resize((W, H)); d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, 100], fill=(0, 0, 0, 150)); f = title_font(title)
    d.text(((W - d.textlength(title, font=f)) / 2, 28), title, font=f, fill=(255, 215, 90))
    d.rectangle([0, H - 170, W, H], fill=(0, 0, 0, 170))
    shabdon = caption.split()
    for j in range(0, len(shabdon), 6):
        d.text((36, H - 145 + (j // 6) * 48), " ".join(shabdon[j:j+6]), font=font(34), fill=(255, 255, 255))
    img.save("poster.jpg")
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "poster.jpg", "-t", str(seconds),
                    "-r", str(FPS), "-c:v", "libx264", "-pix_fmt", "yuv420p", out_raw],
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
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", out]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return out
    except Exception as e: log("Fade se nahi juda, seedha jod raha hun:", e)
    open("list.txt", "w").write("\n".join(f"file '{c}'" for c in clips))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", out],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return out

def ek_scene(sc, bag, music, i, title, part_no, pehchan=""):
    seed = random.randint(1, 99999); bg_path = f"bg{pehchan}{i}.jpg"
    bg_photo(sc, bag, seed, bg_path)
    char_imgs = [character_photo(sc.get("char_name"), sc.get("char_desc"), bag, seed + 7,
                                 sc.get("expression", "khush"), sc.get("action", ""), sc.get("prop", ""))]
    if sc.get("char2_name"):
        log("Is scene me do character:", sc["char_name"], "aur", sc["char2_name"])
        char_imgs.append(character_photo(sc["char2_name"], sc.get("char2_desc"), bag, seed + 21,
                                         sc.get("expression", "khush"), "", ""))
    caption = sc.get("line_hinglish") or sc["line"]; audio = f"a{pehchan}{i}.mp3"
    secs = voice(sc["line"], audio) + 0.4; raw = f"s{pehchan}{i}.mp4"
    try:
        scene_frames(bg_path, char_imgs, caption, title, part_no, secs, sc.get("move", "stand"), raw, scene_no=i)
    except Exception as e:
        log("Hilne wala scene fail:", e); photo_wala_scene(bg_path, caption, title, part_no, secs, raw)
    clip = f"c{pehchan}{i}.mp4"; koshish = []
    if music:
        koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio, "-stream_loop", "-1", "-i", music,
            "-filter_complex", f"[1:a]loudnorm,volume=1.0[v];[2:a]volume=0.045,atrim=0:{secs:.2f}[m];[v][m]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-t", f"{secs:.2f}", clip])
    koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio, "-c:v", "copy", "-c:a", "aac", "-t", f"{secs:.2f}", clip])
    for cmd in koshish:
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return clip, secs
        except Exception as e: log("Scene jodne me fail, dusra tareeka:", e)
    raise RuntimeError("Scene bilkul nahi bana")

def make_reel(story, part_no, bag):
    size_badlo(720, 1280); scenes = story["parts"][part_no - 1]["scenes"]; music = make_music(); clips = []
    for i, sc in enumerate(scenes):
        log(f"Scene {i+1}/{len(scenes)}:", sc.get("line_hinglish", "")[:50])
        try:
            clip, secs = ek_scene(sc, bag, music, i, story["title"], part_no); clips.append(clip)
        except Exception as e: log(f"Scene {i+1} chhod diya:", e)
    if not clips: raise RuntimeError("Ek bhi scene nahi bana")
    return jodo(clips, "reel.mp4")

def make_long(story, bag):
    log("LONG VIDEO banana shuru"); size_badlo(1280, 720); music = make_music()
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
        size_badlo(720, 1280); raise RuntimeError("Long video ka ek bhi scene nahi bana")
    out = jodo(clips, "long.mp4"); size_badlo(720, 1280)
    log("Long video ban gayi, lambai:", round(duration(out))); return out, part_starts

def long_bhejo(state, bag):
    story = state["story"]; long_path, part_starts = make_long(story, bag)
    details = youtube_details(story, state["topic"], part_starts)
    gaya = tg_video(long_path, f"{story['title']} | Poori Kahani | YouTube ke liye")
    if gaya: tg_text("Long video upar bhej di hai. YouTube details:\n\n" + details)
    else: tg_text("Long video ban gayi lekin Telegram par nahi gayi, GitHub Actions me kahani-reel naam se long.mp4 milegi.\n\nYouTube details:\n\n" + details)
    return True

# ---------- Main ----------
def main():
    log("VERSION KAHANI-18 chal raha hai")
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
    if series_text.strip():
        try:
            state = json.loads(series_text)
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
        done_names = done_text.lower()
        topics = [t for t in topics if t.split("|")[0].strip().lower() not in done_names] or topics
        topic = topics[0]; log("Naya topic:", topic)
        tg_text(f"Nayi kahani shuru: {topic}\nGemini script bana raha hai, nigrani check karega...")
        state = {"topic": topic, "ho_gaye_part": [], "part": 1, "story": make_story(topic)}
        if not d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            raise RuntimeError("Script Drive me save nahi hui, ruk gaya")
    story = state["story"]; total = len(story["parts"])
    part = min(max(1, state["part"]), total)
    log(f"{story['title']} - Part {part}/{total}, ho gaye:", state["ho_gaye_part"])
    reel = make_reel(story, part, bag)
    log("Reel ban gayi, GitHub me kahani-reel naam se save ho jayegi")
    caption = f"{story['title']} | Part {part}/{total}\n{state['topic']}"
    if part < total: caption += f"\nAgla part kal. Part {part+1} dekhna hai to comment karo."
    gaya = tg_video(reel, caption)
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
