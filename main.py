# VERSION 80 - EK SCRIPT, 4 PART, SUSPENSE JUDA HUA - Pixabay + Pollinations backup + 48000 audio + IG retry/sleep
import os, re, json, time, random, subprocess, requests
from PIL import Image, ImageDraw

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")

def notify(msg):
    token = os.getenv("TG_TOKEN", "").strip(); chat = os.getenv("TG_CHAT_ID", "").strip()
    print("Telegram token mila:", bool(token), "| chat id mili:", bool(chat))
    if not token or not chat:
        print("Telegram set nahi hai, notification nahi gaya:", msg); return
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": msg}, timeout=15)
        print("Telegram jawab:", r.status_code, r.text[:200])
    except Exception as e:
        print("Telegram notification fail:", e)

CF_ACCOUNT = os.getenv("CF_ACCOUNT_ID", "")
CF_TOKEN = os.getenv("CF_TOKEN", "")
IG_TOKEN = os.getenv("IG_TOKEN", "")
TG_TOKEN = os.getenv("TG_TOKEN", "").strip()
TG_CHAT = os.getenv("TG_CHAT_ID", "").strip()
IG_ID = os.getenv("IG_ID", "")
PIXABAY_KEY = os.getenv("PIXABAY_KEY", "")
DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "")
GOOGLE_DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "")

HEADERS = {"User-Agent": "HulleNatureReel/1.0 (educational reels; contact via GitHub)"}
print("VERSION 80 EK SCRIPT 4 PART + TELEGRAM JAWAB")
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

DONE_PAT = r"BAN\s*GA?YA|HO\s*GA?YA|DONE"
TOTAL_PARTS = 4

def parse_series(text):
    topic_m = re.search(r"TOPIC\s*[:\-]\s*(.+)", text, re.I)
    head_m = re.search(r"^=+\s*\n\s*(.+)\s*\n=+", text, re.M)
    topic = topic_m.group(1).strip() if topic_m else (head_m.group(1).strip().title() if head_m else "")
    heads = list(re.finditer(r"^PART\s*(\d+)\b([^\n]*)", text, re.I | re.M))
    parts, scripts = {}, {}
    for idx, m in enumerate(heads):
        num = int(m.group(1))
        if num in parts: continue
        parts[num] = m.group(2)
        e = heads[idx+1].start() if idx+1 < len(heads) else len(text)
        body = re.sub(r"^-+\s*", "", text[m.end():e].strip())
        scripts[num] = re.split(r"^STATE::", body, flags=re.M)[0].strip()
    return topic, parts, scripts

def series_text(topic, part_scripts, done=None):
    done = done or {}
    out = [f"TOPIC: {topic}", ""]
    for i in sorted(part_scripts):
        mark = done.get(i, "")
        out += [f"PART {i} [{mark}]" if mark else f"PART {i} [ ]",
                "------------------------------------",
                "SCRIPT:: " + part_scripts[i].strip(), "", ""]
    return "\n".join(out)

def next_topic(svc):
    folders = drive_list(svc, f"'{DRIVE_FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false")
    for name in ("topics", "topic"):
        f = [x for x in folders if x["name"].lower() == name]
        if f:
            files = drive_list(svc, f"'{f[0]['id']}' in parents and trashed=false")
            tf = [x for x in files if x["name"] == "topics.txt"]
            if tf:
                lines = [l.strip() for l in drive_read(svc, tf[0]["id"]).splitlines() if l.strip()]
                if lines:
                    print("topics.txt se naya topic:", lines[0])
                    return lines[0]
    return ""

def get_series():
    svc = drive_service()
    folders = drive_list(svc, f"'{DRIVE_FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false")
    ongoing = [f for f in folders if f["name"].lower() == "ongoing"]
    if not ongoing: raise SystemExit("ongoing folder nahi mila")
    files = drive_list(svc, f"'{ongoing[0]['id']}' in parents and trashed=false")
    series_files = [f for f in files if f["name"] == "series.txt"]
    if not series_files:
        notify("RUK GAYA! ongoing folder me series.txt nahi mili. Reel nahi banayi.")
        raise SystemExit("series.txt nahi mili")
    best = None
    for f in series_files:
        t = drive_read(svc, f["id"])
        if best is None or len(t) > len(best[1]): best = (f, t)
    series_file, text = best
    topic, parts, scripts = parse_series(text)
    done = [k for k in sorted(parts) if re.search(DONE_PAT, parts[k], re.I)]
    pending = [k for k in sorted(parts) if k not in done]
    print("series.txt me mile PART:", sorted(parts), "| BAN GAYA:", done, "| bache:", pending)

    # Nayi series: koi Part nahi, ya purani khatam -> ek script likho, 4 Part me todo
    if not parts or not pending:
        if not pending and parts:
            topic = next_topic(svc)
        if not topic:
            topic = next_topic(svc)
        if not topic:
            notify("RUK GAYA! Naya topic nahi mila. topics.txt me topic likho.")
            raise SystemExit("naya topic nahi mila")
        detail = " ".join(scripts.values())[:2000]
        part_scripts = gemini_full_series(topic, detail, list(range(1, TOTAL_PARTS + 1)))
        text = series_text(topic, part_scripts)
        drive_update(svc, series_file["id"], text)
        notify(f"NAYI SERIES TAIYAAR: {topic}, {TOTAL_PARTS} Part ki script ek sath likh di")
        topic, parts, scripts = parse_series(text)
        done, pending = [], sorted(parts)
    # Series shuru hi nahi hui aur script fix nahi hai -> poori ek sath likho
    elif not done and not any(v.upper().startswith("SCRIPT::") for v in scripts.values()):
        detail = " ".join(scripts[k] for k in sorted(scripts))[:3000]
        part_scripts = gemini_full_series(topic, detail, sorted(parts))
        text = series_text(topic, part_scripts)
        drive_update(svc, series_file["id"], text)
        notify(f"SCRIPT TAIYAAR: {topic}, {TOTAL_PARTS} Part ek judi hui script se tode")
        topic, parts, scripts = parse_series(text)
        pending = sorted(parts)
    # Kuch Part ban gaye, bache hue ki script fix nahi -> bache hue ek sath likho, pichla suspense jod ke
    elif done and pending and not any(scripts[k].upper().startswith("SCRIPT::") for k in pending):
        prev = " ".join(scripts[k] for k in done)[-1500:]
        detail = "Pichle Part ki script (suspense yahi se aage badhana hai): " + prev + "\nBache Part ki detail: " + " ".join(scripts[k] for k in pending)[:2000]
        new_scripts = gemini_full_series(topic, detail, pending)
        merged = {}
        for k in sorted(parts):
            merged[k] = scripts[k][len("SCRIPT::"):].strip() if scripts[k].upper().startswith("SCRIPT::") else scripts[k]
        merged.update(new_scripts)
        marks = {k: parts[k].strip().strip("[]") for k in done}
        text = series_text(topic, merged, marks)
        drive_update(svc, series_file["id"], text)
        notify(f"BACHE PART KI SCRIPT TAIYAAR: {topic} Part {pending}, suspense pichle se jod diya")
        topic, parts, scripts = parse_series(text)
        done = [k for k in sorted(parts) if re.search(DONE_PAT, parts[k], re.I)]
        pending = [k for k in sorted(parts) if k not in done]

    for k in sorted(parts):
        print(f"PART {k} BAN GAYA hai:", k in done)
    print("ABHI BANNA HAI wale part:", pending)
    bad = bool(done) and (done != list(range(done[0], done[-1] + 1)) or pending[0] != done[-1] + 1)
    if bad:
        notify(f"RUK GAYA! {topic} ka Part hisaab galat hai. BAN GAYA: {done}, bache: {pending}. Reel nahi banayi.")
        raise SystemExit("Part ka hisaab galat hai, ruk gaya")
    part = pending[0]
    print(f"SERIES chal rahi hai, PART {part} {topic}")
    return svc, series_file["id"], text, topic, part, scripts.get(part, "")

def mark_ban_gaya(svc, file_id, text, part):
    from datetime import datetime, timezone, timedelta
    stamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %b, %I:%M %p")
    new, n = re.subn(rf"^(PART\s*{part}\b)[^\n]*", rf"\1 [BAN GAYA - {stamp}]",
                     text, count=1, flags=re.I | re.M)
    if n == 0:
        new = text + f"\nPART {part} [BAN GAYA - {stamp}]\n"
    drive_update(svc, file_id, new)
    print(f"PART {part} par BAN GAYA likh diya")

# ---------- Gemini script ----------

def salvage_parts(txt, part_nums):
    """Toote JSON me se bhi script kheench lo"""
    out = {}
    hits = list(re.finditer(r'"part"\s*:\s*(\d+)', txt))
    for i, m in enumerate(hits):
        num = int(m.group(1))
        seg = txt[m.end(): hits[i+1].start() if i+1 < len(hits) else len(txt)]
        v = re.search(r'"voice"\s*:\s*"(.*)', seg, re.S)
        if not v: continue
        body = v.group(1).strip()
        body = re.sub(r'[\s"}\],{]+$', '', body).strip()
        body = body.replace('\\"', '"').replace('\\n', ' ')
        if body: out[num] = body
    print("Toote JSON se nikale Part:", sorted(out))
    return out

def gemini_full_series(topic, detail, part_nums):
    """Ek judi hui lambi script likho, phir suspense wali jagah se Part me todo."""
    n = len(part_nums)
    prompt = f"""Topic: {topic}
Detail: {detail}

Pehle man me is topic par ek hi judi hui lambi Hindi voice script socho, kul {n*95}-{n*110} shabd.
Phir use {n} Part me todo. Part number ye hain: {part_nums}
Har Part 90-110 shabd ka ho, matlab 40 second se 1 minute ki reel.
Niyam:
- Har Part wahi se shuru ho jaha pichla Part khatam hua tha. Dobara shuruaat, recap ya 'pichle part me' mat likho.
- Aakhri Part ko chhod ke har Part ke aakhir me suspense chhodo, sawal adhoora rakho, phir aakhri line: Agle part ke liye comment karo
- Agle Part ki pehli line usi suspense ka jawab de.
- Aakhri Part me poora jawab do, comment wali line mat likho.
- Number Hindi shabdo me likho, jaise do sau, pachaas. Ank mat likho.
- Sirf JSON do, aur kuch nahi:
{{"parts":[{{"part":{part_nums[0]},"voice":"Hindi script..."}}]}}"""
    models = ["gemini-flash-lite-latest"] * 3
    for model in models:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=120)
            print("FULL SCRIPT MODEL:", model, "STATUS:", r.status_code)
            if r.status_code != 200: continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"```json|```", "", txt).strip()
            try:
                data = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
                raw_parts = {int(i["part"]): (i.get("voice") or "") for i in data.get("parts", [])}
            except Exception as e:
                print("JSON toota aaya, script kheench raha hu:", e)
                raw_parts = salvage_parts(txt, part_nums)
            out = {}
            for num, v in raw_parts.items():
                v = v.strip()
                v = re.sub(r"\b[Pp]art\s*(\d+|do|teen|char|paanch)\s+ke liye", "Agle part ke liye", v)
                if v: out[num] = v
            if sorted(out) == sorted(part_nums) and all(60 <= len(v.split()) <= 140 for v in out.values()):
                for k in sorted(out): print(f"PART {k} script shabd:", len(out[k].split()))
                return out
            print("Full script sahi nahi aayi, Part mile:", sorted(out),
                  "shabd:", {k: len(v.split()) for k, v in out.items()})
        except Exception as e:
            print("FULL SCRIPT ERROR:", model, e)
    notify(f"RUK GAYA! {topic} ki poori script Gemini se nahi mili. Reel nahi banayi.")
    raise SystemExit("poori script nahi mili")

def gemini_script(topic, part, detail=""):
    detail_line = f"\nIs Part ki detail ye hai, script isi par banao, isse bahar ki baat mat jodo:\n{detail}\n" if detail else ""
    prompt = f"""Topic: {topic}, Part {part}.{detail_line} Hindi voice script banao, 100-110 shabd,
7 scene. Sirf JSON do:
{{"title":"Hinglish title","voice":"Hindi script... Agle part ke liye comment karo",
"scenes":[{{"search":"simple english 2-3 shabd","wiki":"Wikipedia title"}}]}}
Scene search bilkul simple rakho, jaise 'deep ocean', 'sea fish', 'volcano eruption'.
Mushkil shabd jaise mesopelagic mat likho."""
    models = ["gemini-flash-lite-latest"] * 3
    for model in models:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=60)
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
    got_video = pixabay_video(q, raw)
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
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an9\\fs72\\c&H00FFFF&\\bord4}}PART {part}")
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an7\\fs44\\bord3}}@HULLENATURE")
    for i, c in enumerate(chunks):
        lines.append(f"Dialogue: 0,{ts(i*per)},{ts((i+1)*per)},Default,,0,0,0,,{c}")
    open("subs.ass", "w", encoding="utf-8").write("\n".join(lines))

# ---------- Instagram post ----------
def post_instagram(caption):
    global last_err
    last_err = ""
    print("Instagram post shuru, ID ke aakhri 4 ank:", IG_ID[-4:])
    size = os.path.getsize("reel.mp4")
    print("reel MB:", round(size / 1048576, 2))
    for attempt in range(1, 4):
        print("Upload try:", attempt)
        r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media", data={
            "media_type": "REELS", "upload_type": "resumable",
            "caption": caption, "thumb_offset": "1000", "share_to_feed": "true", "access_token": IG_TOKEN}, timeout=60)
        print("Step 1 container jawab:", r.status_code, r.text[:300])
        if r.status_code != 200:
            time.sleep(10); continue
        container_id = r.json()["id"]
        uri = r.json().get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{container_id}"
        with open("reel.mp4", "rb") as f:
            up = requests.post(uri, headers={
                "Authorization": f"OAuth {IG_TOKEN}", "offset": "0",
                "file_size": str(size), "Content-Type": "application/octet-stream"}, data=f, timeout=300)
        print("Step 2 upload jawab:", up.status_code, up.text[:300])
        globals()["last_err"] = up.text[:200]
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


def reel_link_banao():
    """Reel ko kuch der online rakh kar link lao, ek jagah na chale to dusri"""
    # Pehli jagah: litterbox, 72 ghante
    try:
        with open("reel.mp4", "rb") as f:
            r = requests.post("https://litterbox.catbox.moe/resources/internals/api.php",
                data={"reqtype": "fileupload", "time": "72h"},
                files={"fileToUpload": ("reel.mp4", f, "video/mp4")}, timeout=300)
        url = r.text.strip()
        print("Litterbox jawab:", r.status_code, url[:100])
        if url.startswith("http"):
            return url
        globals()["last_err"] = "Litterbox: " + url[:150]
    except Exception as e:
        print("Litterbox fail:", e)
        globals()["last_err"] = "Litterbox fail: " + str(e)[:150]
    # Dusri jagah: tmpfiles
    try:
        with open("reel.mp4", "rb") as f:
            r = requests.post("https://tmpfiles.org/api/v1/upload",
                files={"file": ("reel.mp4", f, "video/mp4")}, timeout=300)
        print("Tmpfiles jawab:", r.status_code, r.text[:200])
        data = r.json()
        url = data.get("data", {}).get("url", "")
        if url:
            return url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
        globals()["last_err"] = "Tmpfiles: " + r.text[:150]
    except Exception as e:
        print("Tmpfiles fail:", e)
        globals()["last_err"] = "Tmpfiles fail: " + str(e)[:150]
    return None

def post_via_url(caption):
    """Pehla darwaza band ho to reel ka link dekar post karo"""
    url = reel_link_banao()
    if not url:
        print("Link hi nahi bana")
        return False
    print("Reel ka link:", url)
    r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media", data={
        "media_type": "REELS", "video_url": url,
        "caption": caption, "thumb_offset": "1000", "share_to_feed": "true", "access_token": IG_TOKEN}, timeout=60)
    print("Link wala container jawab:", r.status_code, r.text[:300])
    if r.status_code != 200:
        globals()["last_err"] = "Link container: " + r.text[:180]; return False
    cid = r.json()["id"]
    for i in range(40):
        s = requests.get(f"https://graph.facebook.com/v21.0/{cid}",
            params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30)
        data = s.json(); print("Link wali taiyaari:", data)
        if data.get("status_code") == "FINISHED":
            break
        if data.get("status_code") in ("ERROR", "EXPIRED"):
            globals()["last_err"] = "Link taiyaari: " + str(data)[:180]; return False
        time.sleep(15)
    else:
        globals()["last_err"] = "Link wali reel samay par taiyaar nahi hui"
        return False
    pub = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
        data={"creation_id": cid, "access_token": IG_TOKEN}, timeout=60)
    print("Link wala publish jawab:", pub.status_code, pub.text[:300])
    if pub.status_code == 200:
        print("POST HO GAYI link se"); return True
    globals()["last_err"] = "Link publish: " + pub.text[:180]
    return False


def telegram_reel_bhejo(caption_text):
    """Post fail ho to reel Telegram par bhej do, haath se post karne ke liye"""
    if not TG_TOKEN or not TG_CHAT:
        print("Telegram ki jaankari nahi hai, reel nahi bheji")
        return False
    try:
        with open("reel.mp4", "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                data={"chat_id": TG_CHAT, "caption": caption_text[:1000],
                      "supports_streaming": "true"},
                files={"video": ("reel.mp4", f, "video/mp4")}, timeout=300)
        print("Telegram reel jawab:", r.status_code, r.text[:200])
        return r.status_code == 200
    except Exception as e:
        print("Telegram reel bhejna fail:", e)
        return False

# ---------- Main ----------
def main():
    notify("Reel banana shuru ho gaya hai")
    svc, file_id, series_text, topic, part, file_script = get_series()
    raw = file_script.strip()
    if raw.upper().startswith("SCRIPT::"):
        voice = raw[len("SCRIPT::"):].strip()
        print("SCRIPT:: mila, final script hai")
        data = gemini_script(topic, part, detail=voice)
    elif raw:
        print("SCRIPT:: nahi mila, ye detail hai, Gemini script likhega")
        data = gemini_script(topic, part, detail=raw); voice = data["voice"]
    else:
        data = gemini_script(topic, part); voice = data["voice"]
    title, scenes = data["title"], data["scenes"][:7]
    voice = re.sub(r"\b[Pp]art\s*(\d+|do|teen|char|paanch|chhah|saat)\s+ke liye", "Agle part ke liye", voice)
    voice = re.sub(r"\b[Pp]art\s*\d+\s*", "", voice)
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
    norm = "".join(f"[{i}:v]fps=30,setsar=1,format=yuv420p[v{i}];" for i in range(n))
    concat = norm + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,ass=subs.ass[v]"
    # AUDIO FIX: 24000 Hz ki jagah 48000 Hz stereo, yahi post fail ki wajah thi
    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", concat,
        "-map", "[v]", "-map", f"{n}:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-crf", "24", "-preset", "medium", "-maxrate", "2500k", "-bufsize", "5000k", "-profile:v", "high", "-level", "4.1", "-g", "60", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-t", str(total), "reel_kachhi.mp4"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FFMPEG FAIL:", r.stderr[-1500:])
        notify(f"RUK GAYA! {topic} PART {part} jodne me fail hua. Log dekho.")
        raise SystemExit("reel jodne me fail")

    # Reel ko ek baar aur saaf karke banao
    cmd2 = ["ffmpeg", "-y", "-i", "reel_kachhi.mp4",
        "-vf", "scale=1080:1920,fps=30,setsar=1,format=yuv420p",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
        "-crf", "23", "-preset", "medium", "-maxrate", "3000k", "-bufsize", "6000k",
        "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-avoid_negative_ts", "make_zero", "-shortest",
        "-movflags", "+faststart", "reel.mp4"]
    r2 = subprocess.run(cmd2, capture_output=True, text=True)
    if r2.returncode != 0:
        print("SAAF KARNA FAIL:", r2.stderr[-1000:])
        os.rename("reel_kachhi.mp4", "reel.mp4")
    else:
        print("Reel saaf ho gayi")
    # Reel ki jaankari log me
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-show_entries", "format=duration,size", "-of", "default=noprint_wrappers=1", "reel.mp4"],
        capture_output=True, text=True)
    print("REEL JAANKARI:\n", pr.stdout)
    print("reel.mp4 ban gaya")
    subprocess.run(["ffmpeg", "-y", "-i", "reel.mp4", "-frames:v", "1", "cover.jpg"],
                   capture_output=True)
    caption = f"{title} | Part {part}\n\nAgle part ke liye comment karo\n\n#nature #facts #hindi #reels #part{part}"
    open("caption.txt", "w", encoding="utf-8").write(caption)
    if post_instagram(caption) or post_via_url(caption):
        mark_ban_gaya(svc, file_id, series_text, part)
        notify(f"POST HO GAYI: {topic} PART {part}")
    else:
        notify(f"POST NAHI HUI: {topic} PART {part}. Instagram jawab: {last_err}")
        if telegram_reel_bhejo(f"{topic} PART {part} post nahi hui, reel ye rahi. Haath se post kar do. Caption:\n\n{caption}"):
            mark_ban_gaya(svc, file_id, series_text, part)
            notify(f"Reel Telegram par bhej di, isliye PART {part} par BAN GAYA likh diya. Haath se post karna mat bhoolna.")
            print(f"Telegram par gayi, PART {part} par BAN GAYA likh diya")
        else:
            print(f"POST NAHI HUI aur Telegram par bhi nahi gayi, isliye PART {part} par BAN GAYA nahi likha")
            print("Series purani hi rahegi, agla run yahi PART dobara banayega")
    print("HO GAYA")

if __name__ == "__main__":
    main()
