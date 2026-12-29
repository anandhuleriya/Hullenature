print("VERSION 5 NAYI FILE")
import os, json, io, re, subprocess, urllib.parse, asyncio, time
import requests
from PIL import Image, ImageDraw, ImageFont

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "").strip()
GOOGLE_DRIVE_JSON = os.environ.get("GOOGLE_DRIVE_JSON", "").strip()

# ---------- Drive ----------
def drive_service():
    if not GOOGLE_DRIVE_JSON or not DRIVE_FOLDER_ID:
        print("Drive secret nahi mila, auto topic chalega")
        return None
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        info = json.loads(GOOGLE_DRIVE_JSON)
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/drive"])
        return build("drive", "v3", credentials=creds)
    except Exception as e:
        print("DRIVE ERROR:", e)
        return None

def drive_read(svc, name):
    if not svc:
        return "", None
    try:
        from googleapiclient.http import MediaIoBaseDownload
        q = f"name='{name}' and '{DRIVE_FOLDER_ID}' in parents and trashed=false"
        files = svc.files().list(q=q, fields="files(id,name)").execute().get("files", [])
        if not files:
            print(name, "Drive me nahi mili")
            return "", None
        fid = files[0]["id"]
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, svc.files().get_media(fileId=fid))
        done = False
        while not done:
            _, done = dl.next_chunk()
        return buf.getvalue().decode("utf-8", "ignore"), fid
    except Exception as e:
        print("DRIVE READ ERROR:", name, e)
        return "", None

def drive_append(svc, name, fid, old, line):
    if not svc or not fid:
        return
    try:
        from googleapiclient.http import MediaIoBaseUpload
        data = (old.rstrip() + "\n" + line + "\n").encode()
        svc.files().update(fileId=fid, media_body=MediaIoBaseUpload(io.BytesIO(data), mimetype="text/plain")).execute()
        print("ho_gaya me likh diya:", line)
    except Exception as e:
        print("DRIVE WRITE ERROR:", e)

svc = drive_service()
topics_text, _ = drive_read(svc, "topics.txt")
done_text, done_id = drive_read(svc, "ho_gaya_topics.txt")
done = {x.strip().lower() for x in done_text.splitlines() if x.strip()}
topics = [x.strip() for x in topics_text.splitlines() if x.strip() and x.strip().lower() not in done]
topic = topics[0] if topics else ""
print("TOPIC:", topic if topic else "AUTO (Drive khali ya sab ho gaya)")

# ---------- Gemini ----------
prompt = f"""Tum ek Hindi mystery facts reel writer ho.
Topic: {topic if topic else "khud ek naya mystery topic chuno, space, samundar, purani jagah, ajeeb janwar ya insaan ke shareer se"}
Sirf JSON do, aur kuch nahi. Format:
{{"topic":"topic ka naam","title":"chhota title max 6 shabd Hinglish Roman me, Devanagari mat likho","fact":"45-60 shabd ka mystery fact asan Hinglish Roman me, Devanagari mat likho, bolne ke liye","image_prompt":"realistic photo description in English, no text in image","caption":"Hindi caption hashtags ke sath"}}
Fact sach par based ho, jhoothi baat mat banao."""

text = ""
last_error = ""
MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash-lite", "gemini-3.8-flash", "gemini-flash-lite-latest"]
for round_no in range(3):
    if text:
        break
    if round_no:
        print("Bheed hai, 20 second ruk ke dubara try...")
        time.sleep(20)
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = requests.post(url, timeout=45, headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}, json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}})
            r = resp.json()
            print("MODEL:", model, "STATUS:", resp.status_code)
            if "candidates" in r:
                text = "".join(x.get("text","") for x in r["candidates"][0]["content"]["parts"])
                if text.strip():
                    break
            last_error = str(r)
            print("GEMINI JAWAB:", r)
        except Exception as e:
            last_error = str(e)
            print("GEMINI ERROR:", model, e)
if not text:
    raise SystemExit("Gemini ne jawab nahi diya. Upar GEMINI JAWAB dekho. " + last_error[:500])

print("GEMINI TEXT:", text[:1000])
clean = re.sub(r"```json|```", "", text).strip()
try:
    data = json.loads(clean[clean.find("{"):clean.rfind("}")+1])
except Exception as e:
    print("JSON parse fail, seedha text use kar raha hu:", e)
    data = {"topic": topic or "Mystery", "title": "Mystery Fact", "fact": clean[:350], "image_prompt": "mysterious realistic place, cinematic light", "caption": clean[:200]}
title = data.get("title", "Mystery Fact")
fact = data.get("fact", "")
img_prompt = data.get("image_prompt", "mysterious realistic place, cinematic light")
final_topic = data.get("topic", topic or title)
print("TITLE:", title)
print("FACT:", fact)

# ---------- Real image (Flux) ----------
img_url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(img_prompt + ", photorealistic, real photo, detailed")
           + "?width=1080&height=1080&model=flux&nologo=true")
print("Photo ban rahi hai...")
ir = requests.get(img_url, timeout=180)
ir.raise_for_status()
photo = Image.open(io.BytesIO(ir.content)).convert("RGB").resize((920, 920))

# ---------- Fixed background ----------
W, H = 1080, 1920
bg = Image.new("RGB", (W, H), (8, 8, 12))
d = ImageDraw.Draw(bg)
d.rectangle([28, 28, W-28, H-28], outline=(212, 175, 55), width=6)
d.rectangle([48, 48, W-48, H-48], outline=(120, 95, 25), width=2)

def font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"]:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def center(y, txt, f, fill):
    box = d.textbbox((0, 0), txt, font=f)
    d.text(((W-(box[2]-box[0]))/2, y), txt, font=f, fill=fill)

def wrap(txt, f, maxw):
    lines, line = [], ""
    for w in txt.split():
        t = (line + " " + w).strip()
        if d.textbbox((0, 0), t, font=f)[2] <= maxw:
            line = t
        else:
            lines.append(line); line = w
    if line:
        lines.append(line)
    return lines

center(95, "MYSTERY FACT", font(72), (212, 175, 55))
y = 210
for line in wrap(title, font(54), 920):
    center(y, line, font(54), (255, 255, 255)); y += 68
bg.paste(photo, (80, 400))
d.rectangle([80, 400, 1000, 1320], outline=(212, 175, 55), width=5)
y = 1370
for line in wrap(fact, font(42), 920)[:7]:
    center(y, line, font(42), (235, 235, 235)); y += 56
bg.save("frame.png")
print("frame.png ban gaya")

# ---------- Voice ----------
async def make_voice():
    import edge_tts
    await edge_tts.Communicate(fact, "hi-IN-SwaraNeural", pitch="-10Hz").save("voice.mp3")
asyncio.run(make_voice())
print("voice ban gayi")

# ---------- Reel ----------
subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", "frame.png", "-i", "voice.mp3",
                "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-b:a", "192k",
                "-pix_fmt", "yuv420p", "-shortest", "reel.mp4"], check=True)
print("reel.mp4 ban gaya")

with open("caption.txt", "w", encoding="utf-8") as f:
    f.write(data.get("caption", title))

drive_append(svc, "ho_gaya_topics.txt", done_id, done_text, final_topic)
print("HO GAYA")
