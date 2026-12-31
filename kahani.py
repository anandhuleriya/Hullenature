# VERSION KAHANI-4 - ACHHI PHOTO CHECK, PARCHHAI, KAN, ZOOM, FAIL PAR BHI REEL
import os, re, io, json, time, math, random, zipfile, subprocess, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageStat

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "")
FOLDER_ID = os.getenv("KAHANI_FOLDER_ID", "")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN_KAHANI", "")
TG_CHAT = os.getenv("TELEGRAM_CHAT_ID", "")

W, H, FPS = 720, 1280, 24
STYLE = (", 2D flat cartoon animation style, vibrant colors, clean bold outlines, "
         "soft cinematic lighting, detailed, high quality, no text, no words, no watermark")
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

# ---------- Telegram ----------
def tg_text(msg):
    if not TG_TOKEN or not TG_CHAT:
        log("Telegram set nahi:", msg); return
    for attempt in range(3):
        try:
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                              data={"chat_id": TG_CHAT, "text": msg}, timeout=20)
            if r.status_code == 200: return
        except Exception as e:
            log("Telegram fail:", e)
        time.sleep(5)

def tg_video(path, caption):
    for attempt in range(3):
        try:
            with open(path, "rb") as f:
                r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                                  data={"chat_id": TG_CHAT, "caption": caption[:1000],
                                        "supports_streaming": "true"},
                                  files={"video": f}, timeout=300)
            log("Telegram video:", r.status_code, r.text[:200])
            if r.status_code == 200: return
        except Exception as e:
            log("Telegram video fail:", e)
        time.sleep(10)
    raise RuntimeError("Telegram par video nahi gayi, 3 baar try kiya")

# ---------- Drive ----------
def drive():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    creds = service_account.Credentials.from_service_account_info(
        json.loads(DRIVE_JSON), scopes=["https://www.googleapis.com/auth/drive"])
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
    if not found: return None, ""
    return found[0]["id"], svc.files().get_media(
        fileId=found[0]["id"]).execute().decode("utf-8", "ignore")

def d_read_bytes(svc, parent, name):
    found = d_list(svc, parent, name)
    if not found: return None, b""
    return found[0]["id"], svc.files().get_media(fileId=found[0]["id"]).execute()

def d_update(svc, file_id, data, mime):
    from googleapiclient.http import MediaInMemoryUpload
    last = None
    for attempt in range(3):
        try:
            media = MediaInMemoryUpload(data, mimetype=mime)
            svc.files().update(fileId=file_id, media_body=media).execute()
            return
        except Exception as e:
            last = e; log("Drive likhne me fail, dobara:", e); time.sleep(5)
    raise last

def d_write(svc, parent, name, text):
    found = d_list(svc, parent, name)
    if not found:
        raise RuntimeError(f"{name} file Drive me nahi hai, pehle khali file banao")
    d_update(svc, found[0]["id"], text.encode("utf-8"), "text/plain")

# ---------- Photo ka bag ----------
def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_") or "photo"

class Bag:
    def __init__(self, svc, characters_dir):
        self.svc = svc
        self.file_id, data = d_read_bytes(svc, characters_dir, "characters.txt")
        self.photos = {}
        if not self.file_id:
            log("characters.txt nahi mili, photo save nahi hogi")
        elif data:
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for n in z.namelist():
                        self.photos[n] = z.read(n)
                log("Bag me pehle se:", list(self.photos))
            except Exception as e:
                log("Bag khula nahi, khali se shuru:", e)

    def get_bytes(self, key):
        data = self.photos.get(key)
        if data: log("Bag se mila:", key)
        return data

    def put_bytes(self, key, data):
        self.photos[key] = data
        if not self.file_id:
            log("characters.txt nahi hai, save chhoda"); return
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for n, d in self.photos.items():
                z.writestr(n, d)
        try:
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
            log("Bag wali photo kharab hai, nayi banegi:", key)
            self.photos.pop(key, None); return None

    def put_img(self, key, img):
        buf = io.BytesIO(); img.save(buf, "PNG")
        self.put_bytes(key, buf.getvalue())

# ---------- Gemini ----------
def gemini(prompt):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"gemini-flash-latest:generateContent?key={GEMINI_KEY}")
    for attempt in range(4):
        try:
            r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}],
                                         "generationConfig": {"temperature": 0.8}}, timeout=120)
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            log("Gemini fail", r.status_code, r.text[:200])
        except Exception as e:
            log("Gemini fail:", e)
        time.sleep(10)
    raise RuntimeError("Gemini nahi chala")

def saaf_story(data, topic):
    """Script aadhi adhuri aaye to khud theek karo, fail mat karo."""
    if not isinstance(data, dict): data = {}
    data["title"] = str(data.get("title") or topic.split("|")[0].strip())[:60]
    parts = data.get("parts") or []
    saaf_parts = []
    for part in parts[:4]:
        scenes = []
        for sc in (part.get("scenes") or [])[:5]:
            if not isinstance(sc, dict): continue
            scenes.append({
                "line": str(sc.get("line") or "Fir kya hua, suno aage ki kahani."),
                "bg_name": str(sc.get("bg_name") or "jungle"),
                "bg": str(sc.get("bg") or "green jungle with tall trees and sunlight"),
                "char_name": str(sc.get("char_name") or "hero"),
                "char_desc": str(sc.get("char_desc") or sc.get("char") or "cute cartoon character"),
                "char": str(sc.get("char") or "standing and looking ahead"),
                "move": sc.get("move") if sc.get("move") in
                        ("walk", "stand", "glow", "sad", "happy") else "stand",
            })
        if scenes: saaf_parts.append({"scenes": scenes})
    if not saaf_parts:
        raise RuntimeError("Script khali aayi")
    data["parts"] = saaf_parts
    return data

def make_story(topic):
    prompt = f"""Tum Hindi kahani likhne wale ho. Topic: {topic}
Ye mashhoor kahani usi character ke doosre pahlu se sunani hai, jaise wo khud apni baat bata raha ho.
Poori kahani ko 4 part me todo. Har part me 5 scene. Har scene ki boli jaane wali line
Hindi Devanagari me ho, 12-18 shabd ki, aasan bhasha me.
Har part ke aakhri scene me agle part ka suspense sawal ho. Aakhri part me kahani khatam ho
aur ek seekh ho.
Har scene ke liye English me ye do:
- bg_name: jagah ka ek shabd ka English naam, jaise jungle, river, palace, village.
  Ek hi jagah ka naam har baar bilkul ek jaisa likho.
- bg: sirf jagah/background ka varnan, koi aadmi nahi. Ek hi jagah ka varnan har baar ek jaisa.
- char_name: character ka ek shabd ka English naam. Ek hi character ka naam har baar ek jaisa.
- char_desc: character ki shakal, kapde/rang/size. Har baar bilkul ek jaisa, shabd mat badlo.
- char: character is scene me kya kar raha hai, peeche se ya side se, poora shareer
Sirf JSON do, aur kuch nahi. Format:
{{"title":"Hindi title","parts":[{{"scenes":[{{"line":"...","bg_name":"jungle","bg":"...","char_name":"rabbit","char_desc":"...","char":"...","move":"walk"}}]}}]}}
move sirf inme se ek ho: walk, stand, glow, sad, happy"""
    last = None
    for attempt in range(3):
        try:
            text = re.sub(r"```json|```", "", gemini(prompt)).strip()
            return saaf_story(json.loads(text[text.find("{"):text.rfind("}") + 1]), topic)
        except Exception as e:
            last = e; log("Script samajh nahi aayi, dobara mang raha hun:", e)
    raise RuntimeError(f"Script nahi bani: {last}")

# ---------- Photo: banao, check karo, kharab ho to dusri ----------
def photo_theek(path, green=False):
    try:
        img = Image.open(path).convert("RGB")
        chhoti = img.resize((72, 128))
        stat = ImageStat.Stat(chhoti)
        roshni = sum(stat.mean) / 3
        farak = sum(stat.stddev) / 3
        if roshni < 18 or roshni > 242 or farak < 12:
            log("Photo kharab aayi, roshni", round(roshni), "farak", round(farak))
            return False
        if green:
            px = list(chhoti.getdata())
            hari = sum(1 for r, g, b in px if g > 90 and g > r * 1.35 and g > b * 1.35)
            hissa = hari / len(px)
            if hissa < 0.12 or hissa > 0.92:
                log("Hari screen theek nahi, hissa", round(hissa, 2))
                return False
        return True
    except Exception as e:
        log("Photo check fail:", e); return False

def photo(prompt, path, seed, green=False):
    from urllib.parse import quote
    base = f"https://image.pollinations.ai/prompt/{quote(prompt + STYLE)}"
    raste = [
        f"{base}?width=720&height=1280&seed={seed}&nologo=true",
        f"{base}?width=720&height=1280&seed={seed+1000}&nologo=true&model=flux",
        f"{base}?width=720&height=1280&seed={seed+2000}&nologo=true&model=turbo",
        f"{base}?width=720&height=1280&seed={seed+3000}&nologo=true",
    ]
    for i, url in enumerate(raste):
        try:
            r = requests.get(url, timeout=180)
            if r.status_code == 200 and len(r.content) > 20000:
                open(path, "wb").write(r.content)
                if photo_theek(path, green):
                    if i: log(f"Photo {i+1}ve raste se bani")
                    return True
            else:
                log("Photo nahi aayi, code", r.status_code)
        except Exception as e:
            log("Photo fail:", e)
        time.sleep(6)
    return False

def rang_wala_bg(path, seed):
    """Photo na bane to bhi reel na ruke, rang wala background khud banao."""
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
            elif g > r and g > b:      # kinare ki hari jhalak saaf karo
                px[x, y] = (r, max(r, b), b, a)
    alpha = img.split()[3].filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(1))
    img.putalpha(alpha)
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

def character_photo(sc, story, bag, seed):
    name = sc.get("char_name") or slug(story.get("title", "character"))
    img = bag.get_img(slug(name) + ".png")
    if img is not None:
        return img
    desc = sc.get("char_desc") or sc.get("char", "")
    prompt = (desc + ", " + sc.get("char", "") +
              ", full body, plain solid green background, chroma key green screen")
    if not photo(prompt, "char_new.jpg", seed, green=True):
        log("Character nahi bana, bina character chalega")
        return None
    try:
        img = cut_green("char_new.jpg")
    except Exception as e:
        log("Character kata nahi:", e); return None
    bag.put_img(slug(name) + ".png", img)
    return img

# ---------- Voice aur music ----------
def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip()
    return float(out)

def voice(text, path):
    koshish = [("hi-IN-SwaraNeural", "-10Hz", "-5%"),
               ("hi-IN-SwaraNeural", "-5Hz", "-8%"),
               ("hi-IN-MadhurNeural", "-10Hz", "-5%")]
    last = None
    for awaaz, pitch, rate in koshish:
        try:
            subprocess.run(["edge-tts", "--voice", awaaz, "--pitch=" + pitch,
                            "--rate=" + rate, "--text", text,
                            "--write-media", path], check=True, timeout=180)
            if os.path.getsize(path) > 3000:
                return max(2.5, duration(path))
        except Exception as e:
            last = e; log("Awaaz fail, dusri try:", e); time.sleep(4)
    raise RuntimeError(f"Awaaz nahi bani: {last}")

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
        log("Music nahi bana, bina music chalega:", e)
        return None

# ---------- Frame ----------
def font(size):
    for p in ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def kinare_kaale():
    """Kinaro par halki kaalima, beech me roshni."""
    chhota = Image.new("L", (90, 160), 0)
    d = ImageDraw.Draw(chhota)
    d.ellipse([-25, -45, 115, 205], fill=255)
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
        cur.append((idx, word, w))
        width += (space if len(cur) > 1 else 0) + w
    if cur: lines.append(cur)
    return line.split(), lines, space

def scene_frames(bg_path, char_img, line, title, part_no, seconds, move,
                 out_raw, scene_no=0):
    bg = Image.open(bg_path).convert("RGB")
    bg = ImageEnhance.Color(bg).enhance(1.18)
    bg = ImageEnhance.Contrast(bg).enhance(1.06)
    bg = ImageEnhance.Sharpness(bg).enhance(1.25)
    bg = bg.resize((int(W * 1.4), int(H * 1.4)))

    base_char = None
    if char_img is not None:
        cw = int(W * 0.72)
        ch = int(char_img.height * cw / char_img.width)
        if ch > int(H * 0.58):
            ch = int(H * 0.58); cw = int(char_img.width * ch / char_img.height)
        base_char = char_img.resize((cw, ch))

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
    weights = [len(w) + 1 for w in words]
    total_w = sum(weights) or 1
    starts, acc = [], 0
    for wt in weights:
        starts.append(acc / total_w); acc += wt
    zoom_paas = (scene_no % 2 == 0)

    for i in range(total):
        t = i / max(1, total - 1)
        samay = i / FPS
        # Camera: kabhi paas, kabhi door, sath me halka side
        bada = 1.22 - 0.22 * t if zoom_paas else 1.0 + 0.22 * t
        cw, ch = int(W * bada), int(H * bada)
        x = int((bg.width - cw) * (t if zoom_paas else 1 - t))
        y = int((bg.height - ch) * 0.45)
        frame = bg.crop((x, y, x + cw, y + ch)).resize((W, H)).convert("RGBA")

        # Hawa me udte kan
        d = ImageDraw.Draw(frame, "RGBA")
        for kx, ky, size, speed, phase in kan:
            py = (ky - samay * speed) % H
            px_ = kx + 18 * math.sin(samay * 0.7 + phase)
            chamak = int(70 + 60 * abs(math.sin(samay + phase)))
            d.ellipse([px_, py, px_ + size, py + size],
                      fill=(255, 240, 190, chamak))

        if base_char is not None:
            saans = 1 + 0.015 * math.sin(samay * 2 * math.pi * 0.8)
            c = base_char.resize((int(base_char.width * saans),
                                  int(base_char.height * saans)))
            if move == "walk":
                c = c.rotate(2.5 * math.sin(samay * 2 * math.pi * 2),
                             resample=Image.BILINEAR, expand=True)
            elif move == "sad":
                c = c.rotate(3 * t, resample=Image.BILINEAR, expand=True)
            elif move == "happy":
                c = c.rotate(2 * math.sin(samay * 2 * math.pi * 3),
                             resample=Image.BILINEAR, expand=True)
            cx = (W - c.width) // 2
            if move == "walk":
                cx = int(-c.width * 0.3 + (W * 0.75) * t)
            bob = int(12 * abs(math.sin(samay * 2 * math.pi * 2))) if move == "walk" else 0
            if move == "happy":
                bob = int(16 * abs(math.sin(samay * 2 * math.pi * 3)))
            cy = H - c.height - 215 - bob
            if move == "sad": cy += int(25 * t)
            # Parchhai, taaki character chipka na lage
            parchhai = Image.new("RGBA", (c.width, 46), (0, 0, 0, 0))
            ImageDraw.Draw(parchhai).ellipse(
                [10, 6, c.width - 10, 40], fill=(0, 0, 0, 120))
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
        # Title upar se sarak ke aye
        ty = int(-120 + 120 * min(1, t * 6))
        d.rectangle([0, ty, W, ty + 120], fill=(0, 0, 0, 140))
        d.text((24, ty + 34), title[:34], font=f_title, fill=(255, 215, 90))
        label = f"PART {part_no}"
        tw = d.textlength(label, font=f_part)
        d.rounded_rectangle([W - tw - 44, 128, W - 18, 186], 14, fill=(200, 30, 30, 235))
        d.text((W - tw - 31, 138), label, font=f_part, fill=(255, 255, 255))

        abhi = 0
        for idx, s in enumerate(starts):
            if t >= s: abhi = idx
        box_h = 64 + len(lines) * 52
        d.rounded_rectangle([14, H - box_h - 12, W - 14, H - 14], 22,
                            fill=(0, 0, 0, 170))
        for j, ln in enumerate(lines):
            line_w = sum(w for _, _, w in ln) + space * (len(ln) - 1)
            cx = (W - line_w) / 2
            for idx, word, w in ln:
                rang = (255, 215, 60) if idx == abhi else (255, 255, 255)
                d.text((cx, H - box_h + 22 + j * 52), word, font=f_sub, fill=rang)
                cx += w + space
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("Scene ka video nahi bana")

def jodo(clips, out="reel.mp4"):
    """Fade se jodo, na ho to seedha jod do. Reel rukni nahi chahiye."""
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
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        return out
    except Exception as e:
        log("Fade se nahi juda, seedha jod raha hun:", e)
        open("list.txt", "w").write("\n".join(f"file '{c}'" for c in clips))
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", out], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return out

def make_reel(story, part_no, bag):
    scenes = story["parts"][part_no - 1]["scenes"]
    music = make_music()
    clips = []
    for i, sc in enumerate(scenes):
        log(f"Scene {i+1}/{len(scenes)}:", sc["line"][:50])
        seed = random.randint(1, 99999)
        bg_path = f"bg{i}.jpg"
        bg_photo(sc, bag, seed, bg_path)
        char_img = character_photo(sc, story, bag, seed + 7)
        audio = f"a{i}.mp3"
        secs = voice(sc["line"], audio) + 0.4
        raw = f"s{i}.mp4"
        scene_frames(bg_path, char_img, sc["line"], story["title"], part_no,
                     secs, sc.get("move", "stand"), raw, scene_no=i)
        clip = f"c{i}.mp4"
        if music:
            subprocess.run(["ffmpeg", "-y", "-i", raw, "-i", audio,
                "-stream_loop", "-1", "-i", music,
                "-filter_complex",
                f"[1:a]loudnorm,volume=1.0[v];[2:a]volume=0.045,atrim=0:{secs:.2f}[m];"
                "[v][m]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
                "-t", f"{secs:.2f}", clip], check=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["ffmpeg", "-y", "-i", raw, "-i", audio,
                "-filter_complex", "[1:a]loudnorm[aout]",
                "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
                "-t", f"{secs:.2f}", clip], check=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(clip)
    return jodo(clips)

# ---------- Main ----------
def main():
    for name, val in [("GEMINI_API_KEY", GEMINI_KEY), ("GOOGLE_DRIVE_JSON", DRIVE_JSON),
                      ("KAHANI_FOLDER_ID", FOLDER_ID),
                      ("TELEGRAM_BOT_TOKEN_KAHANI", TG_TOKEN), ("TELEGRAM_CHAT_ID", TG_CHAT)]:
        log(name, "mila:", bool(val))
        if not val: raise RuntimeError(f"Secret nahi mila: {name}")

    svc = drive()
    topics_dir = d_folder(svc, FOLDER_ID, "topics")
    ongoing_dir = d_folder(svc, FOLDER_ID, "ongoing")
    done_dir = d_folder(svc, FOLDER_ID, "ho_gaya")
    characters_dir = d_folder(svc, FOLDER_ID, "characters")
    bag = Bag(svc, characters_dir)

    _, topics_text = d_read(svc, topics_dir, "topics.txt")
    if not topics_text.strip():
        topics_text = "\n\n".join(DEFAULT_TOPICS)
        d_write(svc, topics_dir, "topics.txt", topics_text)
    _, series_text = d_read(svc, ongoing_dir, "series.txt")
    _, done_text = d_read(svc, done_dir, "ho_gaya_topics.txt")

    state = None
    if series_text.strip():
        try: state = json.loads(series_text)
        except Exception: state = None
    if state:
        state["story"] = saaf_story(state["story"], state["topic"])

    if not state:
        topics = [t.strip() for t in topics_text.splitlines() if t.strip()]
        done_names = done_text.lower()
        topics = [t for t in topics if t.split("|")[0].strip().lower() not in done_names] or topics
        topic = topics[0]
        log("Naya topic:", topic)
        tg_text(f"Nayi kahani shuru: {topic}\nScript ban rahi hai...")
        story = make_story(topic)
        state = {"topic": topic, "part": 1, "story": story}
        d_write(svc, ongoing_dir, "series.txt", json.dumps(state, ensure_ascii=False))

    story, part = state["story"], state["part"]
    total = len(story["parts"])
    part = min(part, total)
    log(f"{story['title']} - Part {part}/{total}")
    reel = make_reel(story, part, bag)
    caption = f"{story['title']} | Part {part}/{total}\n{state['topic']}"
    if part < total:
        caption += f"\nAgla part kal. Part {part+1} dekhna hai to comment karo."
    tg_video(reel, caption)

    if part >= total:
        stamp = time.strftime("%Y-%m-%d %H:%M")
        d_write(svc, done_dir, "ho_gaya_topics.txt",
                (done_text + f"\n{state['topic']} | BAN GAYA {stamp}\n").strip() + "\n")
        d_write(svc, ongoing_dir, "series.txt", "")
        rest = [t for t in topics_text.splitlines() if t.strip() and t.strip() != state["topic"]]
        d_write(svc, topics_dir, "topics.txt", "\n\n".join(rest))
        tg_text(f"Kahani poori ho gayi: {story['title']}\nAgli baar naya topic chalega.")
    else:
        state["part"] = part + 1
        d_write(svc, ongoing_dir, "series.txt", json.dumps(state, ensure_ascii=False))
    log("Ho gaya")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("FAIL:", e)
        tg_text(f"Kahani reel fail ho gayi:\n{e}")
        raise
