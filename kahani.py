# VERSION KAHANI-2 - CHARACTER PHOTO SAVE + REUSE, DOOSRA PAHLU, TELEGRAM PAR REEL
import os, re, io, json, time, random, zipfile, subprocess, textwrap, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "")
FOLDER_ID = os.getenv("KAHANI_FOLDER_ID", "")
TG_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN_KAHANI", "")
TG_CHAT = os.getenv("TELEGRAM_CHAT_ID", "")

W, H, FPS = 720, 1280, 24
STYLE = ", 2D flat cartoon animation style, vibrant colors, clean outlines, no text, no words, no watermark"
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
    try:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                          data={"chat_id": TG_CHAT, "text": msg}, timeout=20)
        log("Telegram text:", r.status_code)
    except Exception as e:
        log("Telegram fail:", e)

def tg_video(path, caption):
    with open(path, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                          data={"chat_id": TG_CHAT, "caption": caption[:1000],
                                "supports_streaming": "true"},
                          files={"video": f}, timeout=300)
    log("Telegram video:", r.status_code, r.text[:200])
    if r.status_code != 200:
        raise RuntimeError("Telegram par video nahi gayi")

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
    data = svc.files().get_media(fileId=found[0]["id"]).execute()
    return found[0]["id"], data.decode("utf-8", "ignore")

def d_read_bytes(svc, parent, name):
    found = d_list(svc, parent, name)
    if not found: return None, b""
    return found[0]["id"], svc.files().get_media(fileId=found[0]["id"]).execute()

def d_write(svc, parent, name, text):
    # Nayi file robot nahi bana sakta (quota), sirf purani edit hogi
    from googleapiclient.http import MediaInMemoryUpload
    found = d_list(svc, parent, name)
    if not found:
        raise RuntimeError(f"{name} file Drive me nahi hai, pehle khali file banao")
    media = MediaInMemoryUpload(text.encode("utf-8"), mimetype="text/plain")
    svc.files().update(fileId=found[0]["id"], media_body=media).execute()

def d_update_bytes(svc, file_id, data):
    from googleapiclient.http import MediaInMemoryUpload
    media = MediaInMemoryUpload(data, mimetype="application/zip")
    svc.files().update(fileId=file_id, media_body=media).execute()

# ---------- Character photo ka bag (characters.txt ke andar zip) ----------
def slug(name):
    s = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
    return s or "character"

class CharCache:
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
                log("Bag me pehle se photo:", list(self.photos))
            except Exception as e:
                log("Bag khula nahi, khali se shuru:", e)

    def get(self, name):
        data = self.photos.get(slug(name) + ".png")
        if not data: return None
        log("Character bag se mila:", name)
        return Image.open(io.BytesIO(data)).convert("RGBA")

    def put(self, name, img):
        buf = io.BytesIO()
        img.save(buf, "PNG")
        self.photos[slug(name) + ".png"] = buf.getvalue()
        self.save()
        log("Character bag me save:", name)

    def save(self):
        if not self.file_id:
            log("characters.txt nahi hai, save chhoda"); return
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for n, data in self.photos.items():
                z.writestr(n, data)
        d_update_bytes(self.svc, self.file_id, buf.getvalue())

# ---------- Gemini ----------
def gemini(prompt):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"gemini-flash-latest:generateContent?key={GEMINI_KEY}")
    for attempt in range(3):
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}],
                                     "generationConfig": {"temperature": 0.8}}, timeout=120)
        if r.status_code == 200:
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        log("Gemini fail", r.status_code, r.text[:200]); time.sleep(10)
    raise RuntimeError("Gemini nahi chala")

def make_story(topic):
    prompt = f"""Tum Hindi kahani likhne wale ho. Topic: {topic}
Ye mashhoor kahani usi character ke doosre pahlu se sunani hai, jaise wo khud apni baat bata raha ho.
Poori kahani ko 4 part me todo. Har part me 5 scene. Har scene ki boli jaane wali line
Hindi Devanagari me ho, 12-18 shabd ki, aasan bhasha me.
Har part ke aakhri scene me agle part ka suspense sawal ho. Aakhri part me kahani khatam ho
aur ek seekh ho.
Har scene ke liye English me ye do:
- bg: sirf jagah/background, koi aadmi nahi
- char_name: character ka ek shabd ka English naam, jaise rabbit, turtle, ravana.
  Ek hi character ka naam har scene aur har part me bilkul ek jaisa likho.
- char_desc: character ki shakal ka varnan, kapde/rang/size ke sath.
  Ek hi character ka varnan har baar bilkul ek jaisa likho, ek shabd bhi mat badlo.
- char: character is scene me kya kar raha hai, peeche se ya side se dikhe, poora shareer
Sirf JSON do, aur kuch nahi. Format:
{{"title":"Hindi title","parts":[{{"scenes":[{{"line":"...","bg":"...","char_name":"rabbit","char_desc":"...","char":"...","move":"walk"}}]}}]}}
move sirf inme se ek ho: walk, stand, glow, sad, happy"""
    text = gemini(prompt)
    text = re.sub(r"```json|```", "", text).strip()
    data = json.loads(text[text.find("{"):text.rfind("}") + 1])
    if len(data.get("parts", [])) < 1:
        raise RuntimeError("Script khali aayi")
    return data

# ---------- Photo (Pollinations, free) ----------
def photo(prompt, path, seed):
    from urllib.parse import quote
    url = (f"https://image.pollinations.ai/prompt/{quote(prompt + STYLE)}"
           f"?width=720&height=1280&seed={seed}&nologo=true")
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=180)
            if r.status_code == 200 and len(r.content) > 20000:
                open(path, "wb").write(r.content)
                Image.open(path).verify()
                return True
        except Exception as e:
            log("Photo fail:", e)
        time.sleep(8)
    return False

def cut_green(path):
    """Hari screen hata ke character transparent karo."""
    img = Image.open(path).convert("RGBA")
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if g > 90 and g > r * 1.35 and g > b * 1.35:
                px[x, y] = (r, g, b, 0)
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img

def character_photo(sc, story, cache, seed):
    """Pehle bag me dhundho, na mile to banao aur bag me save karo."""
    name = sc.get("char_name") or slug(story.get("title", "character"))
    img = cache.get(name)
    if img is not None:
        return img
    desc = sc.get("char_desc") or sc.get("char", "")
    path = "char_new.jpg"
    prompt = (desc + ", " + sc.get("char", "") +
              ", full body, plain solid green background, chroma key green screen")
    if not photo(prompt, path, seed):
        return None
    try:
        img = cut_green(path)
    except Exception as e:
        log("Character kata nahi:", e); return None
    cache.put(name, img)
    return img

# ---------- Voice ----------
def voice(text, path):
    subprocess.run(["edge-tts", "--voice", "hi-IN-SwaraNeural", "--pitch=-10Hz",
                    "--rate=-5%", "--text", text, "--write-media", path],
                   check=True, timeout=180)
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip()
    return max(2.5, float(out))

# ---------- Frame banana ----------
def font(size):
    for p in ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def scene_frames(bg_path, char_img, line, title, part_no, seconds, move, out_raw):
    bg = Image.open(bg_path).convert("RGB")
    bg = bg.resize((int(W * 1.25), int(H * 1.25)))
    if char_img is not None:
        cw = int(W * 0.72)
        char_img = char_img.resize((cw, int(char_img.height * cw / char_img.width)))
    total = int(seconds * FPS)
    proc = subprocess.Popen(["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", out_raw], stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    f_title, f_part, f_sub = font(40), font(34), font(38)
    lines = textwrap.wrap(line, 22)
    for i in range(total):
        t = i / max(1, total - 1)
        x = int((bg.width - W) * t)
        y = int((bg.height - H) * (1 - t) * 0.5)
        frame = bg.crop((x, y, x + W, y + H)).copy()
        if char_img is not None:
            c = char_img
            if move == "glow":
                glow = Image.new("RGBA", c.size, (255, 190, 60, int(120 * abs(t - 0.5) * 2)))
                glow.putalpha(c.split()[3].filter(ImageFilter.GaussianBlur(18)))
                frame.paste(glow, ((W - c.width) // 2, H - c.height - 210), glow)
            cx = (W - c.width) // 2
            if move == "walk":
                cx = int(-c.width * 0.3 + (W * 0.75) * t)
            bob = int(10 * abs((i % 12) - 6) / 6) if move == "walk" else int(4 * ((i % 24) / 24))
            cy = H - c.height - 210 - bob
            if move == "sad": cy += int(25 * t)
            frame.paste(c, (cx, cy), c)
        d = ImageDraw.Draw(frame, "RGBA")
        d.rectangle([0, 0, W, 120], fill=(0, 0, 0, 130))
        d.text((24, 34), title[:34], font=f_title, fill=(255, 215, 90))
        label = f"PART {part_no}"
        tw = d.textlength(label, font=f_part)
        d.rounded_rectangle([W - tw - 44, 128, W - 18, 186], 14, fill=(200, 30, 30, 235))
        d.text((W - tw - 31, 138), label, font=f_part, fill=(255, 255, 255))
        box_h = 64 + len(lines) * 52
        d.rectangle([0, H - box_h, W, H], fill=(0, 0, 0, 165))
        for j, ln in enumerate(lines):
            tw = d.textlength(ln, font=f_sub)
            d.text(((W - tw) / 2, H - box_h + 30 + j * 52), ln, font=f_sub, fill=(255, 255, 255))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close(); proc.wait()

def make_reel(story, part_no, cache):
    scenes = story["parts"][part_no - 1]["scenes"]
    clips = []
    for i, sc in enumerate(scenes):
        log(f"Scene {i+1}/{len(scenes)}:", sc["line"][:50])
        seed = random.randint(1, 99999)
        bg_path = f"bg{i}.jpg"
        if not photo(sc["bg"] + ", empty scene, no people, no animals", bg_path, seed):
            raise RuntimeError("Background photo nahi bani")
        char_img = character_photo(sc, story, cache, seed + 7)
        time.sleep(5)
        audio = f"a{i}.mp3"
        secs = voice(sc["line"], audio) + 0.4
        raw = f"s{i}.mp4"
        scene_frames(bg_path, char_img, sc["line"], story["title"], part_no,
                     secs, sc.get("move", "stand"), raw)
        clip = f"c{i}.mp4"
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-i", audio, "-c:v", "copy",
                        "-c:a", "aac", "-shortest", clip], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(clip)
    open("list.txt", "w").write("\n".join(f"file '{c}'" for c in clips))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt",
                    "-c", "copy", "reel.mp4"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return "reel.mp4"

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
    cache = CharCache(svc, characters_dir)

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
    log(f"{story['title']} - Part {part}/{total}")
    reel = make_reel(story, part, cache)
    caption = f"{story['title']} | Part {part}/{total}\n{state['topic']}"
    if part < total:
        caption += f"\nAgla part kal. Part {part+1} dekhna hai to comment karo."
    tg_video(reel, caption)

    # Reel jaane ke BAAD hi aage badho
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
