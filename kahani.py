# VERSION KAHANI-11 - CHARACTER HAR KAHANI ME WAHI, EK SCENE ME DO CHARACTER
import os, re, io, json, time, math, base64, random, zipfile, subprocess, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageStat

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GOOGLE_DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "").strip()
KAHANI_FOLDER_ID = os.getenv("KAHANI_FOLDER_ID", "").strip()
TELEGRAM_BOT_TOKEN_KAHANI = os.getenv("TELEGRAM_BOT_TOKEN_KAHANI", "").strip()
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
CF_TOKEN = os.getenv("CF_TOKEN", "").strip()

W, H, FPS = 720, 1280, 24
STYLE = (", 2D flat cartoon animation style, vibrant colors, clean bold outlines, "
         "soft cinematic lighting, detailed, high quality, no text, no words, no watermark")
MODELS = ["gemini-2.5-flash-lite", "gemini-3.1-flash-lite",
          "gemini-2.5-flash", "gemini-3.5-flash-lite"]
DEFAULT_TOPICS = [
    "Khargosh aur Kachhua | Kachhue ka pahlu",
    "Ramayana | Ravana ka pahlu",
    "Mahabharata | Karna ka pahlu",
    "Bandar aur topi wala | Bandar ka pahlu",
    "Krishna aur Kaliya Naag | Kaliya ka pahlu",
    "Pyaasa kauwa | Kauwe ka pahlu",
    "Mahabharata | Eklavya ka pahlu",
    "Lomdi aur angur | Lomdi ka pahlu",
]

def log(*a): print(*a, flush=True)

def state_text(state):
    return json.dumps(state, ensure_ascii=False, indent=2)

# ---------- Telegram ----------
def tg_text(msg):
    if not TELEGRAM_BOT_TOKEN_KAHANI or not TG_CHAT_ID:
        log("Telegram set nahi:", msg); return False
    for attempt in range(3):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/sendMessage",
                data={"chat_id": TG_CHAT_ID, "text": msg}, timeout=20)
            if r.status_code == 200: return True
            log("Telegram message fail", r.status_code, r.text[:150])
        except Exception as e:
            log("Telegram fail:", e)
        time.sleep(5)
    return False

def tg_video(path, caption):
    log("Reel ka size MB:", round(os.path.getsize(path) / 1048576, 2))
    for tareeka in ("sendVideo", "sendDocument"):
        for attempt in range(3):
            try:
                with open(path, "rb") as f:
                    r = requests.post(
                        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN_KAHANI}/{tareeka}",
                        data={"chat_id": TG_CHAT_ID, "caption": caption[:1000],
                              "supports_streaming": "true"},
                        files={"video" if tareeka == "sendVideo" else "document": f},
                        timeout=300)
                log("Telegram", tareeka, r.status_code)
                if r.status_code == 200: return True
                log(r.text[:200])
            except Exception as e:
                log("Telegram", tareeka, "fail:", e)
            time.sleep(8)
        log(tareeka, "se nahi gaya, dusra tareeka")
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
        log(name, "file hi nahi mili")
        return ""
    return svc.files().get_media(fileId=found[0]["id"]).execute().decode("utf-8", "ignore")

def d_update(svc, file_id, data, mime):
    from googleapiclient.http import MediaInMemoryUpload
    last = None
    for attempt in range(3):
        try:
            svc.files().update(fileId=file_id,
                media_body=MediaInMemoryUpload(data, mimetype=mime)).execute()
            return
        except Exception as e:
            last = e; time.sleep(5)
    raise last

def d_write(svc, parent, name, text):
    try:
        found = d_list(svc, parent, name)
        if not found:
            log(name, "file hi nahi hai, save nahi hua"); return False
        d_update(svc, found[0]["id"], text.encode("utf-8"), "text/plain")
        return True
    except Exception as e:
        log(name, "save nahi hua:", e); return False

def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_") or "photo"

class Bag:
    def __init__(self, svc, characters_dir):
        self.svc, self.file_id, self.photos = svc, None, {}
        try:
            found = d_list(svc, characters_dir, "characters.txt")
            if not found:
                log("characters.txt nahi mili, photo save nahi hogi"); return
            self.file_id = found[0]["id"]
            data = svc.files().get_media(fileId=self.file_id).execute()
            if data:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for n in z.namelist():
                        self.photos[n] = z.read(n)
            log("Bag me pehle se:", list(self.photos))
        except Exception as e:
            log("Bag khula nahi, khali bag chalega:", e)
            self.photos = {}

    def get_bytes(self, key):
        data = self.photos.get(key)
        if data: log("Bag se mila:", key)
        return data

    def put_bytes(self, key, data):
        self.photos[key] = data
        if not self.file_id: return
        try:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for n, d in self.photos.items():
                    z.writestr(n, d)
            d_update(self.svc, self.file_id, buf.getvalue(), "application/zip")
            log("Bag me save:", key)
        except Exception as e:
            log("Bag save nahi hua, reel fir bhi chalegi:", e)

    def get_img(self, key):
        data = self.get_bytes(key)
        if not data: return None
        try:
            return Image.open(io.BytesIO(data)).convert("RGBA")
        except Exception:
            log("Bag wali photo kharab, nayi banegi:", key)
            self.photos.pop(key, None); return None

    def put_img(self, key, img):
        buf = io.BytesIO(); img.save(buf, "PNG")
        self.put_bytes(key, buf.getvalue())

# ---------- Gemini: kahani sirf yahi banayega ----------
def gemini(prompt):
    for chakkar in range(3):
        for model in MODELS:
            url = ("https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model}:generateContent?key={GEMINI_API_KEY}")
            try:
                r = requests.post(url, json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.85,
                                         "responseMimeType": "application/json"}},
                    timeout=60)
                if r.status_code == 200:
                    log("Script is model se aayi:", model)
                    return r.json()["candidates"][0]["content"]["parts"][0]["text"]
                log(model, "fail", r.status_code, r.text[:150])
            except Exception as e:
                log(model, "fail:", e)
            time.sleep(4)
        log(f"Saare model bheed me hain, chakkar {chakkar+1} ho gaya, ruk ke dobara")
        time.sleep(40)
    raise RuntimeError("Gemini ke saare model bheed me hain")

def saaf_story(data, topic):
    if not isinstance(data, dict): data = {}
    data["title"] = str(data.get("title") or topic.split("|")[0].strip())[:60]
    saaf_parts = []
    for part in (data.get("parts") or [])[:4]:
        scenes = []
        for sc in ((part or {}).get("scenes") or [])[:5]:
            if not isinstance(sc, dict): continue
            if not str(sc.get("line") or "").strip(): continue
            scenes.append({
                "line": str(sc["line"]).strip(),
                "bg_name": str(sc.get("bg_name") or "jungle"),
                "bg": str(sc.get("bg") or "green jungle with tall trees and sunlight"),
                "char_name": str(sc.get("char_name") or "hero"),
                "char_desc": str(sc.get("char_desc") or sc.get("char") or "cute cartoon character"),
                "char": str(sc.get("char") or "standing and looking ahead"),
                "char2_name": str(sc.get("char2_name") or "").strip(),
                "char2_desc": str(sc.get("char2_desc") or "").strip(),
                "char2": str(sc.get("char2") or "standing and looking ahead"),
                "move": sc.get("move") if sc.get("move") in
                        ("walk", "stand", "glow", "sad", "happy") else "stand",
            })
        if scenes: saaf_parts.append({"scenes": scenes})
    if len(saaf_parts) < 2:
        raise RuntimeError("Script aadhi aayi, dobara mang raha hun")
    data["parts"] = saaf_parts
    return data

def make_story(topic):
    prompt = f"""Tum Hindi kahani likhne wale ho. Topic: {topic}
Ye mashhoor kahani usi character ke doosre pahlu se sunani hai, jaise wo khud apni baat bata raha ho.
Asli kahani ki ghatnayen rakho, lekin matlab aur ehsaas us character ki taraf se ho.
Poori kahani ko 4 part me todo. Har part me 5 scene. Har scene ki boli jaane wali line
Hindi Devanagari me ho, 12-18 shabd ki, aasan bhasha me. Number Hindi shabdo me likho.
Har part ke aakhri scene me agle part ka suspense sawal ho. Aakhri part me kahani khatam ho
aur ek seekh ho.
Har scene ke liye English me ye do:
- bg_name: jagah ka ek shabd ka English naam. Ek hi jagah ka naam har baar ek jaisa.
- bg: sirf jagah ka varnan, koi aadmi nahi. Ek hi jagah ka varnan har baar ek jaisa.
- char_name: pehle character ka ek shabd ka English naam. Har baar ek jaisa.
- char_desc: pehle character ki shakal, kapde/rang/size. Har baar bilkul ek jaisa.
- char: pehla character is scene me kya kar raha hai, poora shareer
- char2_name: dusre character ka ek shabd ka English naam, agar is scene me dusra
  character bhi hai. Kahani ke dono mukhya character aksar ek saath dikhao.
  Agar scene me sirf ek hi hai to khali chhodo.
- char2_desc: dusre character ki shakal, kapde/rang/size. Har baar bilkul ek jaisa.
- char2: dusra character is scene me kya kar raha hai, poora shareer
Sirf JSON do, aur kuch nahi. Format:
{{"title":"Hindi title","parts":[{{"scenes":[{{"line":"...","bg_name":"jungle","bg":"...","char_name":"tortoise","char_desc":"...","char":"...","char2_name":"rabbit","char2_desc":"...","char2":"...","move":"walk"}}]}}]}}
move sirf inme se ek ho: walk, stand, glow, sad, happy"""
    last = None
    for attempt in range(2):
        try:
            text = re.sub(r"```json|```", "", gemini(prompt)).strip()
            return saaf_story(json.loads(text[text.find("{"):text.rfind("}") + 1]), topic)
        except Exception as e:
            last = e; log("Script nahi bani:", e)
    raise RuntimeError(f"Kahani nahi bani, topic wahi rahega, agli baar fir try hoga. ({last})")

# ---------- Photo: pehle Cloudflare, na bane to Pollinations ----------
def photo_theek(path, green=False):
    try:
        chhoti = Image.open(path).convert("RGB").resize((72, 128))
        stat = ImageStat.Stat(chhoti)
        roshni, farak = sum(stat.mean) / 3, sum(stat.stddev) / 3
        if roshni < 18 or roshni > 242 or farak < 12:
            log("Photo kharab, roshni", round(roshni), "farak", round(farak))
            return False
        if green:
            px = list(chhoti.getdata())
            hari = sum(1 for r, g, b in px if g > 90 and g > r * 1.35 and g > b * 1.35)
            if not 0.12 < hari / len(px) < 0.92:
                log("Hari screen theek nahi"); return False
        return True
    except Exception as e:
        log("Photo check fail:", e); return False

def cloudflare_photo(prompt, path, green=False):
    if not CF_ACCOUNT_ID or not CF_TOKEN:
        log("CF_ACCOUNT_ID ya CF_TOKEN nahi mila"); return False
    url = (f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
           "/ai/run/@cf/black-forest-labs/flux-1-schnell")
    for attempt in range(2):
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {CF_TOKEN}"},
                              json={"prompt": (prompt + STYLE)[:1900], "steps": 6},
                              timeout=120)
            if r.status_code == 200:
                data = r.json().get("result", {}).get("image", "")
                if data:
                    open(path, "wb").write(base64.b64decode(data))
                    if photo_theek(path, green):
                        log("Photo Cloudflare se bani"); return True
                    log("Cloudflare photo kharab aayi, dobara")
                    continue
            elif r.status_code == 429:
                log("Cloudflare free limit khatam, Pollinations par ja raha hun")
                return False
            else:
                log("Cloudflare photo fail", r.status_code, r.text[:200])
        except Exception as e:
            log("Cloudflare photo fail:", e)
        time.sleep(5)
    return False

def pollinations_photo(prompt, path, seed, green=False):
    from urllib.parse import quote
    base = f"https://image.pollinations.ai/prompt/{quote(prompt + STYLE)}"
    raste = [f"{base}?width=720&height=1280&seed={seed}&nologo=true",
             f"{base}?width=720&height=1280&seed={seed+1000}&nologo=true&model=flux",
             f"{base}?width=720&height=1280&seed={seed+2000}&nologo=true&model=turbo"]
    for i, url in enumerate(raste):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and len(r.content) > 20000:
                open(path, "wb").write(r.content)
                if photo_theek(path, green):
                    log("Photo Pollinations se bani"); return True
            elif r.status_code == 402:
                log("Pollinations paisa mang raha hai"); return False
            else:
                log("Pollinations photo nahi aayi, code", r.status_code)
        except Exception as e:
            log("Pollinations fail:", e)
        time.sleep(5)
    return False

def photo(prompt, path, seed, green=False):
    return (cloudflare_photo(prompt, path, green)
            or pollinations_photo(prompt, path, seed, green))

def rang_wala_bg(path, seed):
    rnd = random.Random(seed)
    upar = (rnd.randint(40, 90), rnd.randint(90, 150), rnd.randint(140, 200))
    neeche = (rnd.randint(30, 70), rnd.randint(90, 140), rnd.randint(40, 80))
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(
            int(upar[i] + (neeche[i] - upar[i]) * t) for i in range(3)))
    d.ellipse([W - 220, 90, W - 60, 250], fill=(255, 220, 120, 220))
    for i in range(7):
        x = rnd.randint(-80, W - 80); h = rnd.randint(260, 520)
        d.polygon([(x, H), (x + 90, H - h), (x + 180, H)], fill=(25, 80, 45, 200))
    img.filter(ImageFilter.GaussianBlur(3)).save(path, "JPEG")
    log("Rang wala background banaya")

def cut_green(path):
    img = Image.open(path).convert("RGBA")
    if img.width > 560:
        img = img.resize((560, int(img.height * 560 / img.width)))
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if g > 90 and g > r * 1.35 and g > b * 1.35:
                px[x, y] = (r, g, b, 0)
            elif g > r and g > b:
                px[x, y] = (r, max(r, b), b, a)
    img.putalpha(img.split()[3].filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1)))
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img

def bg_photo(sc, bag, seed, out_path):
    key = "bg_" + slug(sc.get("bg_name") or sc.get("bg", "jagah")) + ".jpg"
    data = bag.get_bytes(key)
    if data:
        open(out_path, "wb").write(data)
        if photo_theek(out_path): return
        log("Bag wala background kharab, naya banega")
    if photo(sc["bg"] + ", empty scene, no people, no animals, wide view",
             out_path, seed):
        bag.put_bytes(key, open(out_path, "rb").read())
    else:
        rang_wala_bg(out_path, seed)

def character_photo(name, desc, action, bag, seed):
    """Character ek baar banta hai, fir har part aur har kahani me bag se uthta hai."""
    if not name:
        return None
    key = slug(name) + ".png"
    img = bag.get_img(key)
    if img is not None: return img
    if not photo((desc or name) + ", " + (action or "standing") +
                 ", full body, plain solid green background, chroma key green screen",
                 "char_new.jpg", seed, green=True):
        log(name, "nahi bana, bina uske chalega"); return None
    try:
        img = cut_green("char_new.jpg")
    except Exception as e:
        log(name, "kata nahi:", e); return None
    bag.put_img(key, img)
    return img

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
                            "--rate=" + rate, "--text", text,
                            "--write-media", path], check=True, timeout=120)
            if os.path.getsize(path) > 3000:
                return max(2.5, duration(path))
        except Exception as e:
            log("Awaaz fail, dusri try:", e); time.sleep(4)
    secs = max(3.0, len(text.split()) * 0.45)
    log("Awaaz nahi bani, khamoshi wala scene", secs, "second")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", str(secs), "-c:a", "libmp3lame", path], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return secs

def make_music(path="music.wav"):
    try:
        subprocess.run(["ffmpeg", "-y",
            "-f", "lavfi", "-i", "sine=frequency=196:duration=180",
            "-f", "lavfi", "-i", "sine=frequency=247:duration=180",
            "-f", "lavfi", "-i", "sine=frequency=294:duration=180",
            "-filter_complex",
            "[0:a][1:a][2:a]amix=inputs=3:duration=first,tremolo=f=0.2:d=0.6,lowpass=f=800[a]",
            "-map", "[a]", path], check=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return path
    except Exception as e:
        log("Music nahi bana, bina music chalega:", e); return None

# ---------- Frame ----------
def font(size):
    for p in ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except Exception: pass
    return ImageFont.load_default()

def kinare_kaale():
    chhota = Image.new("L", (90, 160), 0)
    ImageDraw.Draw(chhota).ellipse([-25, -45, 115, 205], fill=255)
    mask = chhota.resize((W, H)).filter(ImageFilter.GaussianBlur(60))
    kaala = Image.new("RGBA", (W, H), (0, 0, 0, 110))
    kaala.putalpha(mask.point(lambda a: 110 - int(a * 110 / 255)))
    return kaala

KAALIMA = kinare_kaale()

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

def scene_frames(bg_path, char_imgs, line, title, part_no, seconds, move,
                 out_raw, scene_no=0):
    bg = Image.open(bg_path).convert("RGB")
    bg = ImageEnhance.Sharpness(ImageEnhance.Contrast(
        ImageEnhance.Color(bg).enhance(1.18)).enhance(1.06)).enhance(1.25)
    bg = bg.resize((int(W * 1.4), int(H * 1.4)))
    base_chars = []
    for char_img in char_imgs:
        if char_img is None: continue
        hissa = 0.52 if len([c for c in char_imgs if c]) > 1 else 0.72
        cw = int(W * hissa); ch = int(char_img.height * cw / char_img.width)
        if ch > int(H * 0.58):
            ch = int(H * 0.58); cw = int(char_img.width * ch / char_img.height)
        base_chars.append(char_img.resize((cw, ch)))
    rnd = random.Random(scene_no * 77 + part_no)
    kan = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(2, 5),
            rnd.uniform(8, 26), rnd.uniform(0, 6.28)) for _ in range(42)]
    total = int(seconds * FPS)
    proc = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_raw],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    f_title, f_part, f_sub = font(40), font(34), font(38)
    words, lines, space = subtitle_lines(line, f_sub)
    weights = [len(w) + 1 for w in words]; total_w = sum(weights) or 1
    starts, acc = [], 0
    for wt in weights:
        starts.append(acc / total_w); acc += wt
    zoom_paas = (scene_no % 2 == 0)
    for i in range(total):
        t = i / max(1, total - 1); samay = i / FPS
        bada = 1.22 - 0.22 * t if zoom_paas else 1.0 + 0.22 * t
        cw, ch = int(W * bada), int(H * bada)
        x = int((bg.width - cw) * (t if zoom_paas else 1 - t))
        y = int((bg.height - ch) * 0.45)
        frame = bg.crop((x, y, x + cw, y + ch)).resize((W, H)).convert("RGBA")
        d = ImageDraw.Draw(frame, "RGBA")
        for kx, ky, size, speed, phase in kan:
            py = (ky - samay * speed) % H
            px_ = kx + 18 * math.sin(samay * 0.7 + phase)
            d.ellipse([px_, py, px_ + size, py + size],
                      fill=(255, 240, 190, int(70 + 60 * abs(math.sin(samay + phase)))))
        for n, base_char in enumerate(base_chars):
            saans = 1 + 0.015 * math.sin(samay * 2 * math.pi * 0.8 + n * 1.7)
            c = base_char.resize((int(base_char.width * saans),
                                  int(base_char.height * saans)))
            if move == "walk":
                c = c.rotate(2.5 * math.sin(samay * 2 * math.pi * 2 + n),
                             resample=Image.BILINEAR, expand=True)
            elif move == "sad":
                c = c.rotate(3 * t, resample=Image.BILINEAR, expand=True)
            elif move == "happy":
                c = c.rotate(2 * math.sin(samay * 2 * math.pi * 3 + n),
                             resample=Image.BILINEAR, expand=True)
            if len(base_chars) == 1:
                cx = (W - c.width) // 2
                if move == "walk":
                    cx = int(-c.width * 0.3 + (W * 0.75) * t)
            elif n == 0:
                cx = int(W * 0.02 + (30 * t if move == "walk" else 0))
            else:
                cx = int(W - c.width - W * 0.02 - (30 * t if move == "walk" else 0))
            bob = int(12 * abs(math.sin(samay * 2 * math.pi * 2 + n))) if move == "walk" else 0
            if move == "happy":
                bob = int(16 * abs(math.sin(samay * 2 * math.pi * 3 + n)))
            cy = H - c.height - 215 - bob
            if move == "sad": cy += int(25 * t)
            parchhai = Image.new("RGBA", (c.width, 46), (0, 0, 0, 0))
            ImageDraw.Draw(parchhai).ellipse([10, 6, c.width - 10, 40],
                                             fill=(0, 0, 0, 120))
            parchhai = parchhai.filter(ImageFilter.GaussianBlur(10))
            frame.paste(parchhai, (cx, H - 228), parchhai)
            if move == "glow":
                glow = Image.new("RGBA", c.size, (255, 190, 60, 255))
                glow.putalpha(c.split()[3].filter(ImageFilter.GaussianBlur(18))
                              .point(lambda a: int(a * abs(t - 0.5) * 1.6)))
                frame.paste(glow, (cx, cy), glow)
            frame.paste(c, (cx, cy), c)
        frame.alpha_composite(KAALIMA)
        d = ImageDraw.Draw(frame, "RGBA")
        ty = int(-120 + 120 * min(1, t * 6))
        d.rectangle([0, ty, W, ty + 120], fill=(0, 0, 0, 140))
        d.text((24, ty + 34), title[:34], font=f_title, fill=(255, 215, 90))
        label = f"PART {part_no}"; tw = d.textlength(label, font=f_part)
        d.rounded_rectangle([W - tw - 44, 128, W - 18, 186], 14, fill=(200, 30, 30, 235))
        d.text((W - tw - 31, 138), label, font=f_part, fill=(255, 255, 255))
        abhi = 0
        for idx, s in enumerate(starts):
            if t >= s: abhi = idx
        box_h = 64 + len(lines) * 52
        d.rounded_rectangle([14, H - box_h - 12, W - 14, H - 14], 22, fill=(0, 0, 0, 170))
        for j, ln in enumerate(lines):
            line_w = sum(w for _, _, w in ln) + space * (len(ln) - 1)
            cx = (W - line_w) / 2
            for idx, word, w in ln:
                d.text((cx, H - box_h + 22 + j * 52), word, font=f_sub,
                       fill=(255, 215, 60) if idx == abhi else (255, 255, 255))
                cx += w + space
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("Scene ka video nahi bana")

def photo_wala_scene(bg_path, line, title, part_no, seconds, out_raw):
    log("Photo wala scene bana raha hun")
    img = Image.open(bg_path).convert("RGB").resize((W, H))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, 120], fill=(0, 0, 0, 140))
    d.text((24, 34), title[:34], font=font(40), fill=(255, 215, 90))
    d.rectangle([0, H - 220, W, H], fill=(0, 0, 0, 170))
    shabdon = line.split()
    for j in range(0, len(shabdon), 4):
        d.text((36, H - 190 + (j // 4) * 52), " ".join(shabdon[j:j+4]),
               font=font(38), fill=(255, 255, 255))
    img.save("poster.jpg")
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "poster.jpg",
                    "-t", str(seconds), "-r", str(FPS), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", out_raw], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def jodo(clips, out="reel.mp4"):
    if len(clips) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", clips[0], "-c", "copy", out],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out
    try:
        durations = [duration(c) for c in clips]
        cmd = ["ffmpeg", "-y"]
        for c in clips: cmd += ["-i", c]
        parts, vlabel, alabel = [], "0:v", "0:a"
        for i in range(1, len(clips)):
            offset = sum(durations[:i]) - 0.5 * i
            parts.append(f"[{vlabel}][{i}:v]xfade=transition=fade:duration=0.5:"
                         f"offset={offset:.2f}[v{i}]")
            parts.append(f"[{alabel}][{i}:a]acrossfade=d=0.5[a{i}]")
            vlabel, alabel = f"v{i}", f"a{i}"
        cmd += ["-filter_complex", ";".join(parts), "-map", f"[{vlabel}]",
                "-map", f"[{alabel}]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", out]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out
    except Exception as e:
        log("Fade se nahi juda, seedha jod raha hun:", e)
    open("list.txt", "w").write("\n".join(f"file '{c}'" for c in clips))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", out], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out

def ek_scene(sc, bag, music, i, title, part_no):
    seed = random.randint(1, 99999)
    bg_path = f"bg{i}.jpg"
    bg_photo(sc, bag, seed, bg_path)
    char_imgs = [character_photo(sc.get("char_name"), sc.get("char_desc"),
                                 sc.get("char"), bag, seed + 7)]
    if sc.get("char2_name"):
        log("Is scene me do character:", sc["char_name"], "aur", sc["char2_name"])
        char_imgs.append(character_photo(sc["char2_name"], sc.get("char2_desc"),
                                         sc.get("char2"), bag, seed + 21))
    audio = f"a{i}.mp3"
    secs = voice(sc["line"], audio) + 0.4
    raw = f"s{i}.mp4"
    try:
        scene_frames(bg_path, char_imgs, sc["line"], title, part_no,
                     secs, sc.get("move", "stand"), raw, scene_no=i)
    except Exception as e:
        log("Hilne wala scene fail:", e)
        photo_wala_scene(bg_path, sc["line"], title, part_no, secs, raw)
    clip = f"c{i}.mp4"
    koshish = []
    if music:
        koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio,
            "-stream_loop", "-1", "-i", music, "-filter_complex",
            f"[1:a]loudnorm,volume=1.0[v];[2:a]volume=0.045,atrim=0:{secs:.2f}[m];"
            "[v][m]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
            "-t", f"{secs:.2f}", clip])
    koshish.append(["ffmpeg", "-y", "-i", raw, "-i", audio, "-c:v", "copy",
                    "-c:a", "aac", "-t", f"{secs:.2f}", clip])
    for cmd in koshish:
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            return clip
        except Exception as e:
            log("Scene jodne me fail, dusra tareeka:", e)
    raise RuntimeError("Scene bilkul nahi bana")

def make_reel(story, part_no, bag):
    scenes = story["parts"][part_no - 1]["scenes"]
    music = make_music()
    clips = []
    for i, sc in enumerate(scenes):
        log(f"Scene {i+1}/{len(scenes)}:", sc["line"][:50])
        try:
            clips.append(ek_scene(sc, bag, music, i, story["title"], part_no))
        except Exception as e:
            log(f"Scene {i+1} chhod diya, baki se reel banegi:", e)
    if not clips:
        raise RuntimeError("Ek bhi scene nahi bana")
    return jodo(clips)

# ---------- Main ----------
def main():
    log("VERSION KAHANI-11 chal raha hai")
    secrets = [("GEMINI_API_KEY", GEMINI_API_KEY),
               ("GOOGLE_DRIVE_JSON", GOOGLE_DRIVE_JSON),
               ("KAHANI_FOLDER_ID", KAHANI_FOLDER_ID),
               ("TELEGRAM_BOT_TOKEN_KAHANI", TELEGRAM_BOT_TOKEN_KAHANI),
               ("TG_CHAT_ID", TG_CHAT_ID),
               ("CF_ACCOUNT_ID", CF_ACCOUNT_ID), ("CF_TOKEN", CF_TOKEN)]
    for name, val in secrets:
        log(name, "mila:", bool(val))
    gayab = [name for name, val in secrets if not val]
    if gayab:
        raise RuntimeError("Ye secret nahi mile: " + ", ".join(gayab))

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
        raise RuntimeError(f"Drive nahi khula, isliye ruk gaya. Reel banata to "
                           f"ho gaya mark save nahi hota aur wahi part bar bar "
                           f"banta. Wajah: {e}")

    if not topics_text.strip():
        topics_text = "\n\n".join(DEFAULT_TOPICS)
        d_write(svc, topics_dir, "topics.txt", topics_text)

    state = None
    if series_text.strip():
        try:
            state = json.loads(series_text)
            state["story"] = saaf_story(state["story"], state["topic"])
            state["part"] = int(state.get("part") or 1)
            if not isinstance(state.get("ho_gaye_part"), list):
                state["ho_gaye_part"] = list(range(1, state["part"]))
        except Exception as e:
            log("Purani series kharab hai, nayi shuru:", e)
            state = None

    if not state:
        topics = [t.strip() for t in topics_text.splitlines() if t.strip()]
        done_names = done_text.lower()
        topics = [t for t in topics
                  if t.split("|")[0].strip().lower() not in done_names] or topics
        topic = topics[0]
        log("Naya topic:", topic)
        tg_text(f"Nayi kahani shuru: {topic}\nGemini script bana raha hai...")
        state = {"topic": topic, "ho_gaye_part": [], "part": 1,
                 "story": make_story(topic)}
        if not d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            raise RuntimeError("Script Drive me save nahi hui, ruk gaya")

    story = state["story"]
    total = len(story["parts"])
    part = min(max(1, state["part"]), total)
    log(f"{story['title']} - Part {part}/{total}, ho gaye:", state["ho_gaye_part"])
    reel = make_reel(story, part, bag)
    log("Reel ban gayi, GitHub me kahani-reel naam se save ho jayegi")
    caption = f"{story['title']} | Part {part}/{total}\n{state['topic']}"
    if part < total:
        caption += f"\nAgla part kal. Part {part+1} dekhna hai to comment karo."
    gaya = tg_video(reel, caption)

    if not gaya:
        log("Reel Telegram par nahi gayi, isliye ho gaya mark nahi kiya")
        log("Part wahi rahega, agli baar wahi part fir banega")
        return

    if part not in state["ho_gaye_part"]:
        state["ho_gaye_part"].append(part)
    if part >= total:
        stamp = time.strftime("%Y-%m-%d %H:%M")
        d_write(svc, done_dir, "ho_gaya_topics.txt",
                (done_text + f"\n{state['topic']} | BAN GAYA {stamp}\n").strip() + "\n")
        d_write(svc, ongoing_dir, "series.txt", "")
        rest = [t for t in topics_text.splitlines()
                if t.strip() and t.strip() != state["topic"]]
        d_write(svc, topics_dir, "topics.txt", "\n\n".join(rest))
        tg_text(f"Kahani poori ho gayi: {story['title']}\nAgli baar naya topic chalega.")
    else:
        state["part"] = part + 1
        if d_write(svc, ongoing_dir, "series.txt", state_text(state)):
            log("Part", part, "Telegram par gaya, ho gaya mark kar diya")
            log("Ho gaye part:", state["ho_gaye_part"])
        else:
            tg_text(f"Part {part} Telegram par chala gaya lekin Drive me ho gaya "
                    f"mark save nahi hua. Agli baar wahi part fir aa sakta hai.")
    log("Ho gaya")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("FAIL:", e)
        tg_text(f"Kahani reel is baar nahi bani:\n{e}")
        raise
