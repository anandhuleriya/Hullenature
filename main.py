# VERSION 59 - Pixabay + Pollinations backup + 48000 audio + IG retry/sleep
import os, re, json, time, random, subprocess, requests
from PIL import Image, ImageDraw

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
CF_ACCOUNT = os.getenv("CF_ACCOUNT_ID", "")
CF_TOKEN = os.getenv("CF_TOKEN", "")
IG_TOKEN = os.getenv("IG_TOKEN", "")
IG_ID = os.getenv("IG_ID", "")
PIXABAY_KEY = os.getenv("PIXABAY_KEY", "")
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "")
GOOGLE_DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "")

HEADERS = {"User-Agent": "HulleNatureReel/1.0 (educational reels; contact via GitHub)"}
print("VERSION 59 PIXABAY + POLLINATIONS + 48000 AUDIO")
print("Cloudflare secret mila:", bool(CF_ACCOUNT and CF_TOKEN))
print("Instagram secret mila:", bool(IG_TOKEN and IG_ID))
print("Pixabay key mili:", bool(PIXABAY_KEY))

# ---------- Drive ----------
def drive_service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    info = json.loads(GOOGLE_DRIVE_JSON)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive"])
    return build("drive", "v3", credentials=creds)

def drive_list(svc, q):
    return svc.files().list(q=q, fields="files(id,name,mimeType)").execute().get("files", [])

def drive_read(svc, file_id):
    from googleapiclient.http import MediaIoBaseDownload
    import io
    req = svc.files().get_media(fileId=file_id)
    buf = io.BytesIO()
    dl = MediaIoBaseDownload(buf, req)
    done = False
    while not done:
        _, done = dl.next_chunk()
    return buf.getvalue().decode("utf-8", "ignore")

def drive_update(svc, file_id, text):
    from googleapiclient.http import MediaInMemoryUpload
    svc.files().update(fileId=file_id,
        media_body=MediaInMemoryUpload(text.encode(), mimetype="text/plain")).execute()

def get_series():
    """ongoing/series.txt padho. Format: TOPIC: X / PART 3: ... / PART 4: ... / BAN GAYA mark"""
    svc = drive_service()
    folders = drive_list(svc, f"'{DRIVE_FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false")
    ongoing = [f for f in folders if f["name"].lower() == "ongoing"]
    if not ongoing:
        raise SystemExit("ongoing folder nahi mila")
    files = drive_list(svc, f"'{ongoing[0]['id']}' in parents and trashed=false")
    series_file = [f for f in files if f["name"] == "series.txt"][0]
    text = drive_read(svc, series_file["id"])
    print("ongoing / series.txt akshar:", len(text))
    print("----- series.txt shuru -----")
    print(text[:800])
    print("----- series.txt khatam -----")
    topic_m = re.search(r"TOPIC\s*[:\-]\s*(.+)", text, re.I)
    topic = topic_m.group(1).strip() if topic_m else "Deep Ocean Glow"
    # BAN GAYA usi line par ho ya agli line par, dono chalega
    hits = list(re.finditer(r"PART\s*(\d+)\b", text, re.I))
    parts = {}
    for idx, m in enumerate(hits):
        end = hits[idx+1].start() if idx+1 < len(hits) else len(text)
        parts[int(m.group(1))] = text[m.start():end]
    print("series.txt me mile PART:", sorted(parts))
    done_pat = r"BAN\s*GA?YA|HO\s*GA?YA|DONE|✅|✔"
    for k in sorted(parts):
        print(f"PART {k} BAN GAYA hai:", bool(re.search(done_pat, parts[k], re.I)))
    pending = [p for p in sorted(parts) if not re.search(done_pat, parts[p], re.I)]
    if not pending:
        pending = [max(parts) + 1] if parts else [1]
    part = pending[0]
    print("ABHI BANNA HAI wale part:", pending)
    print(f"SERIES chal rahi hai, PART {part} {topic}")
    return svc, series_file["id"], text, topic, part

def mark_ban_gaya(svc, file_id, text, part):
    new = re.sub(rf"(PART\s*{part}\b[^\n]*)", r"\1 BAN GAYA", text, count=1, flags=re.I)
    if new == text:
        new = text + f"\nPART {part} BAN GAYA\n"
    drive_update(svc, file_id, new)
    print(f"PART {part} par BAN GAYA likh diya")

# ---------- Gemini script ----------
def gemini_script(topic, part):
    prompt = f"""Topic: {topic}, Part {part}. Hindi voice script banao, 100-110 shabd,
7 scene. Sirf JSON do:
{{"title":"Hinglish title","voice":"Hindi script... Part {part+1} ke liye comment karo",
"scenes":[{{"search":"simple english 2-3 shabd","wiki":"Wikipedia title"}}]}}
Scene search bilkul simple rakho, jaise 'deep ocean', 'sea fish', 'volcano eruption'.
Mushkil shabd jaise mesopelagic mat likho."""
    models = ["gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-2.5-flash"]
    for model in models:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}",
                json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
            print("MODEL:", model, "STATUS:", r.status_code)
            if r.status_code != 200:
                continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"```json|```", "", txt).strip()
            data = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
            if data.get("voice") and data.get("scenes"):
                return data
        except Exception as e:
            print("GEMINI ERROR:", model, e)
    raise SystemExit("Gemini se script nahi mili")

# ---------- Voice ----------
def make_voice(text):
    import asyncio, edge_tts
    async def run():
        await edge_tts.Communicate(text, "hi-IN-MadhurNeural", rate="+5%").save("voice.mp3")
    for i in range(3):
        try:
            print("Voice try: hi-IN-MadhurNeural")
            asyncio.run(run())
            if os.path.getsize("voice.mp3") > 5000:
                print("Voice ban gayi")
                return
        except Exception as e:
            print("Voice fail:", e)
            time.sleep(3)
    raise SystemExit("Voice nahi bani")

def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip()
    return float(out)

# ---------- Online video / photo ----------
def download(url, path, timeout=90):
    r = requests.get(url, headers=HEADERS, timeout=timeout, stream=True)
    r.raise_for_status()
    with open(path, "wb") as f:
        for chunk in r.iter_content(1024 * 256):
            f.write(chunk)
    return os.path.getsize(path)

def simple_words(q):
    """Mushkil search fail ho to simple shabd banao"""
    stop = {"mesopelagic","twilight","hadalpelagic","bathypelagic","abyssopelagic",
            "pelagic","oceanic","chemosynthesis","hydrothermal","zone","zones"}
    words = [w for w in re.findall(r"[a-z]+", q.lower()) if w not in stop]
    tries = [q]
    if words:
        tries.append(" ".join(words[:2]))
        tries.append(words[0] + " nature")
    tries += ["deep ocean", "nature"]
    seen, out = set(), []
    for t in tries:
        if t not in seen:
            seen.add(t); out.append(t)
    return out

def pixabay_photo(q, path):
    if not PIXABAY_KEY:
        return False
    for query in simple_words(q):
        try:
            r = requests.get("https://pixabay.com/api/", params={
                "key": PIXABAY_KEY, "q": query, "image_type": "photo",
                "orientation": "vertical", "per_page": 10, "safesearch": "true"},
                headers=HEADERS, timeout=30)
            print("Pixabay:", query, r.status_code)
            hits = r.json().get("hits", []) if r.status_code == 200 else []
            random.shuffle(hits)
            for h in hits:
                try:
                    if download(h["largeImageURL"], path) > 20000:
                        print("Pixabay photo lag gayi:", query)
                        return True
                except Exception as e:
                    print("Pixabay download fail", e)
        except Exception as e:
            print("Pixabay fail", e)
    return False

def pixabay_video(q, path):
    if not PIXABAY_KEY:
        return False
    for query in simple_words(q):
        try:
            r = requests.get("https://pixabay.com/api/videos/", params={
                "key": PIXABAY_KEY, "q": query, "per_page": 10, "safesearch": "true"},
                headers=HEADERS, timeout=30)
            hits = r.json().get("hits", []) if r.status_code == 200 else []
            random.shuffle(hits)
            for h in hits:
                vids = h.get("videos", {})
                v = vids.get("medium") or vids.get("small") or vids.get("large")
                if v and v.get("url"):
                    try:
                        if download(v["url"], path) > 100000:
                            print("Pixabay video lag gayi:", query)
                            return True
                    except Exception as e:
                        print("Pixabay video download fail", e)
        except Exception as e:
            print("Pixabay video fail", e)
    return False

def commons_photo(q, path):
    for query in simple_words(q):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", params={
                "action": "query", "generator": "search", "gsrsearch": query + " filetype:bitmap",
                "gsrnamespace": 6, "gsrlimit": 10, "prop": "imageinfo",
                "iiprop": "url|size", "iiurlwidth": 1080, "format": "json"},
                headers=HEADERS, timeout=30)
            pages = r.json().get("query", {}).get("pages", {})
            for p in pages.values():
                info = (p.get("imageinfo") or [{}])[0]
                url = info.get("thumburl") or info.get("url")
                if url and info.get("width", 0) >= 600:
                    if download(url, path) > 20000:
                        print("asli photo Commons se:", query)
                        return True
        except Exception as e:
            print("commons fail", e)
    return False

def cloudflare_photo(prompt, path):
    if not (CF_ACCOUNT and CF_TOKEN):
        return False
    for i in range(1, 3):
        try:
            r = requests.post(
                f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                headers={"Authorization": f"Bearer {CF_TOKEN}"},
                json={"prompt": prompt + ", vertical photo, realistic", "steps": 4}, timeout=90)
            print(f"Cloudflare photo try {i}", r.status_code)
            if r.status_code == 429:
                print("Cloudflare free khatam, backup par ja raha hu")
                return False
            if r.status_code == 200:
                import base64
                img = r.json()["result"]["image"]
                open(path, "wb").write(base64.b64decode(img))
                return os.path.getsize(path) > 20000
        except Exception as e:
            print("Cloudflare fail", e)
    return False

def pollinations_photo(prompt, path):
    """Free backup, key nahi chahiye"""
    try:
        from urllib.parse import quote
        url = ("https://image.pollinations.ai/prompt/" + quote(prompt + ", realistic vertical photo")
               + f"?width=1080&height=1920&seed={random.randint(1,99999)}&nologo=true")
        print("Pollinations photo bana raha hu...")
        if download(url, path, timeout=120) > 20000:
            print("Pollinations photo lag gayi")
            return True
    except Exception as e:
        print("Pollinations fail", e)
    return False

def archive_video(q, path):
    for query in simple_words(q):
        try:
            r = requests.get("https://archive.org/advancedsearch.php", params={
                "q": f"{query} AND mediatype:movies", "fl[]": "identifier",
                "rows": 8, "output": "json"}, headers=HEADERS, timeout=30)
            docs = r.json().get("response", {}).get("docs", [])
            random.shuffle(docs)
            for d in docs:
                ident = d["identifier"]
                meta = requests.get(f"https://archive.org/metadata/{ident}",
                                    headers=HEADERS, timeout=30).json()
                for f in meta.get("files", []):
                    name = f.get("name", "")
                    if name.lower().endswith(".mp4") and 200000 < int(f.get("size", 0) or 0) < 30000000:
                        try:
                            url = f"https://archive.org/download/{ident}/{requests.utils.quote(name)}"
                            if download(url, path) > 100000:
                                print("Archive video lag gayi:", query)
                                return True
                        except Exception as e:
                            print("download fail", e)
        except Exception as e:
            print("Archive fail", e)
    return False

def color_background(path):
    img = Image.new("RGB", (1080, 1920), (10, 40, 70))
    ImageDraw.Draw(img).rectangle([0, 1200, 1080, 1920], fill=(5, 20, 40))
    img.save(path)
    print("sab fail, rang wali background bana raha hu")

def make_clip(i, scene, seconds):
    raw, clip, frame = f"raw{i}.mp4", f"clip{i}.mp4", f"frame{i}.png"
    q = scene.get("search", "nature")
    print(f"Scene {i+1} ({seconds:.1f} second) video dhund raha hu...")
    got_video = pixabay_video(q, raw)  # Archive band, alag video aa rahi thi
    if got_video:
        print(f"Scene {i+1} ASLI VIDEO lag gayi")
        src = raw
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,format=yuv420p"
        cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", src, "-t", str(seconds),
               "-vf", vf, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip]
    else:
        print(f"Scene {i+1} video nahi mili, photo dhund raha hu")
        got = (pixabay_photo(q, frame) or cloudflare_photo(q, frame)
               or pollinations_photo(q, frame) or commons_photo(q, frame))
        if not got:
            color_background(frame)
        # photo ko sahi size me lao
        try:
            im = Image.open(frame).convert("RGB")
            im.thumbnail((1600, 2400))
            im.save(frame)
        except Exception:
            color_background(frame)
        print(f"Scene {i+1} PHOTO lag gayi")
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", frame, "-t", str(seconds),
               "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,format=yuv420p,zoompan=z='min(zoom+0.0015,1.15)':d=1:s=1080x1920",
               "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip]
    subprocess.run(cmd, check=True, capture_output=True)
    return clip

# ---------- Subtitle ----------
def make_subs(voice_text, total, part=1):
    words = voice_text.split()
    chunks = [" ".join(words[i:i+6]) for i in range(0, len(words), 6)]
    per = total / max(len(chunks), 1)
    def ts(s):
        return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Default,Noto Sans Devanagari,64,&H00FFFFFF,&H00000000,&H80000000,1,4,2,2,60,60,260
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [head]
    # Upar daye taraf PART label aur naam, pure video me rahega
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an9\\fs72\\c&H00FFFF&\\bord4}}PART {part}")
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an7\\fs44\\bord3}}@HULLENATURE")
    for i, c in enumerate(chunks):
        lines.append(f"Dialogue: 0,{ts(i*per)},{ts((i+1)*per)},Default,,0,0,0,,{c}")
    open("subs.ass", "w", encoding="utf-8").write("\n".join(lines))

# ---------- Instagram post ----------
def post_instagram(caption):
    print("Instagram post shuru, ID ke aakhri 4 ank:", IG_ID[-4:])
    size = os.path.getsize("reel.mp4")
    print("reel MB:", round(size / 1048576, 2))
    for attempt in range(1, 4):
        print("Upload try:", attempt)
        r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media", data={
            "media_type": "REELS", "upload_type": "resumable",
            "caption": caption, "access_token": IG_TOKEN}, timeout=60)
        print("Step 1 container jawab:", r.status_code, r.text[:300])
        if r.status_code != 200:
            time.sleep(10); continue
        container_id = r.json()["id"]
        uri = r.json().get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{container_id}"
        with open("reel.mp4", "rb") as f:
            up = requests.post(uri, headers={
                "Authorization": f"OAuth {IG_TOKEN}", "offset": "0",
                "file_size": str(size)}, data=f, timeout=300)
        print("Step 2 upload jawab:", up.status_code, up.text[:300])
        if up.status_code not in (200, 201):
            print("Upload fail, naya container bana ke dobara try karunga")
            time.sleep(15); continue
        # Step 3: taiyaari ka wait, har 10 second me check
        ready = False
        for i in range(30):
            s = requests.get(f"https://graph.facebook.com/v21.0/{container_id}",
                params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30)
            data = s.json()
            print("Step 3 Instagram taiyaari:", data)
            code = data.get("status_code")
            if code == "FINISHED":
                ready = True; break
            if code in ("ERROR", "EXPIRED"):
                break
            time.sleep(10)
        if not ready:
            time.sleep(15); continue
        pub = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
            data={"creation_id": container_id, "access_token": IG_TOKEN}, timeout=60)
        print("Step 4 publish jawab:", pub.status_code, pub.text[:300])
        if pub.status_code == 200:
            print("POST HO GAYI")
            return True
        time.sleep(15)
    print("POST NAHI HUI")
    return False

# ---------- Main ----------
def main():
    svc, file_id, series_text, topic, part = get_series()
    data = gemini_script(topic, part)
    title, voice, scenes = data["title"], data["voice"], data["scenes"][:7]
    print("TITLE:", title, "SCENES:", len(scenes), "PART", part)
    print("VOICE SCRIPT:", voice)
    make_voice(voice)
    total = duration("voice.mp3")
    print("REEL LAMBAI second:", round(total, 2))
    per = total / len(scenes)
    clips = [make_clip(i, s, per) for i, s in enumerate(scenes)]
    make_subs(voice, total, part)
    inputs = []
    for c in clips:
        inputs += ["-i", c]
    inputs += ["-i", "voice.mp3"]
    n = len(clips)
    norm = ";".join(f"[{i}:v]fps=30,scale=1080:1920,setsar=1,format=yuv420p[v{i}]" for i in range(n))
    concat = norm + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,ass=subs.ass[v]"
    concat_nosub = norm + ";" + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]"
    # AUDIO FIX: 24000 Hz ki jagah 48000 Hz stereo, yahi post fail ki wajah thi
    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", concat,
        "-map", "[v]", "-map", f"{n}:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest", "reel.mp4"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FFMPEG ERROR:", r.stderr[-2000:])
        print("Subtitle hata ke dobara bana raha hu")
        cmd[cmd.index(concat)] = concat_nosub
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print("FFMPEG ERROR 2:", r.stderr[-2000:])
            raise SystemExit("Reel nahi bani")
    print("reel.mp4 ban gaya")
    subprocess.run(["ffmpeg", "-y", "-i", "reel.mp4", "-frames:v", "1", "cover.jpg"],
                   capture_output=True)
    caption = f"{title} | Part {part}\n\n{voice}\n\n#nature #facts #hindi #reels #part{part}"
    open("caption.txt", "w", encoding="utf-8").write(caption)
    if post_instagram(caption):
        mark_ban_gaya(svc, file_id, series_text, part)
    else:
        print(f"POST NAHI HUI, isliye PART {part} par BAN GAYA nahi likha")
        print("Series purani hi rahegi, agla run yahi PART dobara banayega")
    print("HO GAYA")

if __name__ == "__main__":
    main()
