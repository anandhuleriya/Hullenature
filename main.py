# VERSION 83 - VERSION 82 WALA HI CODE + HAR PART TELEGRAM PAR BHI
# Niyam nahi badle: 4 Part, ek judi script, suspense, comment line, bag, long video sab waisa hi.
import os, re, io, json, time, random, zipfile, subprocess, requests
from PIL import Image, ImageDraw

GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
CF_ACCOUNT = os.getenv("CF_ACCOUNT_ID", ""); CF_TOKEN = os.getenv("CF_TOKEN", "")
IG_TOKEN = os.getenv("IG_TOKEN", ""); IG_ID = os.getenv("IG_ID", "")
TG_TOKEN = os.getenv("TG_TOKEN", "").strip(); TG_CHAT = os.getenv("TG_CHAT_ID", "").strip()
PIXABAY_KEY = os.getenv("PIXABAY_KEY", ""); DRIVE_FOLDER_ID = os.getenv("DRIVE_FOLDER_ID", "")
GOOGLE_DRIVE_JSON = os.getenv("GOOGLE_DRIVE_JSON", "")
HEADERS = {"User-Agent": "HulleNatureReel/1.0 (educational reels; contact via GitHub)"}
W, H = 1080, 1920
TOTAL_PARTS = 4
DONE_PAT = r"BAN\s*GA?YA|HO\s*GA?YA|DONE"
last_err = ""
print("VERSION 83 = 82 + HAR PART TELEGRAM PAR BHI")
print("Cloudflare secret mila:", bool(CF_ACCOUNT and CF_TOKEN))
print("Instagram secret mila:", bool(IG_TOKEN and IG_ID))
print("Pixabay key mili:", bool(PIXABAY_KEY))

def notify(msg):
    print("Telegram token mila:", bool(TG_TOKEN), "| chat id mili:", bool(TG_CHAT))
    if not TG_TOKEN or not TG_CHAT:
        print("Telegram set nahi hai:", msg); return
    try:
        r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
                          data={"chat_id": TG_CHAT, "text": msg}, timeout=15)
        print("Telegram jawab:", r.status_code, r.text[:200])
    except Exception as e:
        print("Telegram notification fail:", e)

def notify_lamba(msg):
    for i in range(0, len(msg), 3800):
        notify(msg[i:i+3800])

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

def drive_folders(svc):
    return drive_list(svc, f"'{DRIVE_FOLDER_ID}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false")

def folder_mila(svc, naam_list):
    folders = drive_folders(svc)
    for naam in naam_list:
        f = [x for x in folders if x["name"].strip().lower() == naam]
        if f: return f[0]
    return None

def file_mili(svc, folder_id, naam):
    files = drive_list(svc, f"'{folder_id}' in parents and trashed=false")
    f = [x for x in files if x["name"].strip().lower() == naam.lower()]
    return f[0] if f else None

def _download(svc, req):
    from googleapiclient.http import MediaIoBaseDownload
    buf = io.BytesIO(); dl = MediaIoBaseDownload(buf, req); done = False
    while not done:
        _, done = dl.next_chunk()
    return buf.getvalue()

def drive_read(svc, file_id):
    meta = svc.files().get(fileId=file_id, fields="name,mimeType").execute()
    if str(meta.get("mimeType", "")).startswith("application/vnd.google-apps"):
        print("NIGRANI: ye file Google Doc hai, export karke padh raha hu:", meta.get("name"))
        return _download(svc, svc.files().export_media(fileId=file_id, mimeType="text/plain")).decode("utf-8", "ignore")
    return _download(svc, svc.files().get_media(fileId=file_id)).decode("utf-8", "ignore")

def drive_read_bytes(svc, file_id):
    meta = svc.files().get(fileId=file_id, fields="name,mimeType").execute()
    if str(meta.get("mimeType", "")).startswith("application/vnd.google-apps"):
        print("NIGRANI: bag wali file Google Doc hai, khali bag maan raha hu:", meta.get("name"))
        return b""
    return _download(svc, svc.files().get_media(fileId=file_id))

def drive_update(svc, file_id, text):
    from googleapiclient.http import MediaInMemoryUpload
    svc.files().update(fileId=file_id,
        media_body=MediaInMemoryUpload(text.encode(), mimetype="text/plain")).execute()

def drive_update_bytes(svc, file_id, data):
    from googleapiclient.http import MediaInMemoryUpload
    svc.files().update(fileId=file_id,
        media_body=MediaInMemoryUpload(data, mimetype="application/zip")).execute()

# ---------- Photo/Video Bag ----------
BAG = {}; BAG_FILE_ID = None; BAG_SVC = None
def slug(q):
    return re.sub(r"[^a-z0-9]+", "_", str(q).lower()).strip("_")[:60] or "photo"

def load_bag(svc):
    global BAG, BAG_FILE_ID, BAG_SVC
    BAG_SVC = svc
    try:
        photos = folder_mila(svc, ["photos"])
        if not photos:
            print("photos folder nahi mila, bag band rahega"); return
        bag_file = file_mili(svc, photos["id"], "photos.txt")
        if not bag_file:
            print("photos.txt nahi mili, bag band rahega"); return
        BAG_FILE_ID = bag_file["id"]
        data = drive_read_bytes(svc, BAG_FILE_ID)
        if data and len(data.strip()) > 2:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for n in z.namelist():
                    BAG[n] = z.read(n)
        print("Bag me pehle se:", len(BAG), "photo/video")
    except Exception as e:
        print("Bag khula nahi, bina bag chalega:", e); BAG = {}

def bag_se_lo(key, path):
    data = BAG.get(key)
    if data:
        open(path, "wb").write(data)
        print("Bag se mila, dobara nahi dhunda:", key); return True
    return False

def bag_me_dalo(key, path):
    if not BAG_FILE_ID: return
    try:
        data = open(path, "rb").read()
        if len(data) > 15000000:
            print("Bahut badi hai, bag me nahi dali:", key); return
        BAG[key] = data
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for n, d in BAG.items(): z.writestr(n, d)
        drive_update_bytes(BAG_SVC, BAG_FILE_ID, buf.getvalue())
        print("Bag me save ho gayi:", key)
    except Exception as e:
        print("Bag me save nahi hui, reel fir bhi chalegi:", e)

# ---------- Series ----------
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

def ho_gaya_topics(svc):
    try:
        folder = folder_mila(svc, ["ho gya", "ho_gaya", "ho gaya", "ho_gya"])
        if not folder: return []
        f = file_mili(svc, folder["id"], "ho_gaya_topics.txt")
        if not f: return []
        return [l.strip().lower() for l in drive_read(svc, f["id"]).splitlines() if l.strip()]
    except Exception as e:
        print("NIGRANI: ho_gaya padha nahi gaya, bina uske chalega:", e); return []

def ho_gaya_me_dalo(svc, topic):
    try:
        folder = folder_mila(svc, ["ho gya", "ho_gaya", "ho gaya", "ho_gya"])
        if folder:
            f = file_mili(svc, folder["id"], "ho_gaya_topics.txt")
            if f:
                purana = drive_read(svc, f["id"]).strip()
                if topic.lower() not in purana.lower():
                    drive_update(svc, f["id"], (purana + "\n" + topic).strip() + "\n")
                    print("Ho gya me likh diya:", topic)
        tfolder = folder_mila(svc, ["topics", "topic"])
        if tfolder:
            tf = file_mili(svc, tfolder["id"], "topics.txt")
            if tf:
                lines = [l.strip() for l in drive_read(svc, tf["id"]).splitlines() if l.strip()]
                bache = [l for l in lines if l.lower() != topic.lower()]
                if len(bache) != len(lines):
                    drive_update(svc, tf["id"], "\n".join(bache) + ("\n" if bache else ""))
                    print("topics.txt se hata diya:", topic)
    except Exception as e:
        print("NIGRANI: Ho gya me dalna fail, reel par asar nahi:", e)

def next_topic(svc):
    ho_gaye = ho_gaya_topics(svc)
    folder = folder_mila(svc, ["topics", "topic"])
    if folder:
        tf = file_mili(svc, folder["id"], "topics.txt")
        if tf:
            lines = [l.strip() for l in drive_read(svc, tf["id"]).splitlines() if l.strip()]
            for line in lines:
                if line.lower() in ho_gaye:
                    print("NIGRANI: ye topic pehle ho gaya hai, chhod raha hu:", line); continue
                print("topics.txt se naya topic:", line); return line
    return ""

def get_series():
    svc = drive_service()
    ongoing = folder_mila(svc, ["ongoing"])
    if not ongoing: raise SystemExit("ongoing folder nahi mila")
    files = drive_list(svc, f"'{ongoing['id']}' in parents and trashed=false")
    series_files = [f for f in files if f["name"].strip().lower() == "series.txt"]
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
    if parts and not pending and "LONG_PENDING" in text and "LONG_BAN_GAYA" not in text:
        print("Long video reh gayi thi, pehle wahi banegi:", topic)
        return svc, series_file["id"], text, topic, 0, ""
    if not parts or not pending:
        naya = next_topic(svc)
        if not naya:
            notify("RUK GAYA! Naya topic nahi mila. topics.txt me topic likho.")
            raise SystemExit("naya topic nahi mila")
        detail = " ".join(scripts.values())[:2000] if naya == topic else ""
        topic = naya
        part_scripts = gemini_full_series(topic, detail, list(range(1, TOTAL_PARTS + 1)))
        text = series_text(topic, part_scripts)
        drive_update(svc, series_file["id"], text)
        notify(f"NAYI SERIES TAIYAAR: {topic}, {TOTAL_PARTS} Part ki script ek sath likh di")
        topic, parts, scripts = parse_series(text); done, pending = [], sorted(parts)
    elif not done and not any(v.upper().startswith("SCRIPT::") for v in scripts.values()):
        detail = " ".join(scripts[k] for k in sorted(scripts))[:3000]
        part_scripts = gemini_full_series(topic, detail, sorted(parts))
        text = series_text(topic, part_scripts); drive_update(svc, series_file["id"], text)
        notify(f"SCRIPT TAIYAAR: {topic}, {TOTAL_PARTS} Part ek judi hui script se tode")
        topic, parts, scripts = parse_series(text); pending = sorted(parts)
    elif done and pending and not any(scripts[k].upper().startswith("SCRIPT::") for k in pending):
        prev = " ".join(scripts[k] for k in done)[-1500:]
        detail = "Pichle Part ki script (suspense yahi se aage badhana hai): " + prev + "\nBache Part ki detail: " + " ".join(scripts[k] for k in pending)[:2000]
        new_scripts = gemini_full_series(topic, detail, pending)
        merged = {k: (scripts[k][len("SCRIPT::"):].strip() if scripts[k].upper().startswith("SCRIPT::") else scripts[k]) for k in sorted(parts)}
        merged.update(new_scripts)
        marks = {k: parts[k].strip().strip("[]") for k in done}
        text = series_text(topic, merged, marks); drive_update(svc, series_file["id"], text)
        notify(f"BACHE PART KI SCRIPT TAIYAAR: {topic} Part {pending}, suspense pichle se jod diya")
        topic, parts, scripts = parse_series(text)
        done = [k for k in sorted(parts) if re.search(DONE_PAT, parts[k], re.I)]
        pending = [k for k in sorted(parts) if k not in done]
    for k in sorted(parts): print(f"PART {k} BAN GAYA hai:", k in done)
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
    new, n = re.subn(rf"^(PART\s*{part}\b)[^\n]*", rf"\1 [BAN GAYA - {stamp}]", text, count=1, flags=re.I | re.M)
    if n == 0: new = text + f"\nPART {part} [BAN GAYA - {stamp}]\n"
    drive_update(svc, file_id, new); print(f"PART {part} par BAN GAYA likh diya"); return new

def mark_long(svc, file_id, text, line):
    if line in text: return text
    new = text.rstrip() + f"\nSTATE:: {line}\n"
    drive_update(svc, file_id, new); print("series.txt me likh diya:", line); return new

# ---------- Gemini ----------
def gemini_json(prompt, timeout=60):
    for model in ["gemini-flash-lite-latest"] * 3:
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}",
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=timeout)
            print("MODEL:", model, "STATUS:", r.status_code)
            if r.status_code != 200: continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"```json|```", "", txt).strip()
            return txt
        except Exception as e:
            print("GEMINI ERROR:", model, e)
    return ""

def salvage_parts(txt):
    out = {}
    hits = list(re.finditer(r'"part"\s*:\s*(\d+)', txt))
    for i, m in enumerate(hits):
        seg = txt[m.end(): hits[i+1].start() if i+1 < len(hits) else len(txt)]
        v = re.search(r'"voice"\s*:\s*"(.*)', seg, re.S)
        if not v: continue
        body = re.sub(r'[\s"}\],{]+$', '', v.group(1).strip()).replace('\\"', '"').replace('\\n', ' ')
        if body: out[int(m.group(1))] = body
    print("Toote JSON se nikale Part:", sorted(out)); return out

def gemini_full_series(topic, detail, part_nums):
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
    for _ in range(3):
        txt = gemini_json(prompt, 120)
        if not txt: continue
        try:
            data = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
            raw_parts = {int(i["part"]): (i.get("voice") or "") for i in data.get("parts", [])}
        except Exception as e:
            print("JSON toota aaya, script kheench raha hu:", e); raw_parts = salvage_parts(txt)
        out = {}
        for num, v in raw_parts.items():
            v = re.sub(r"\b[Pp]art\s*(\d+|do|teen|char|paanch)\s+ke liye", "Agle part ke liye", v.strip())
            if v: out[num] = v
        if sorted(out) == sorted(part_nums) and all(60 <= len(v.split()) <= 140 for v in out.values()):
            for k in sorted(out): print(f"PART {k} script shabd:", len(out[k].split()))
            return out
        print("NIGRANI: full script sahi nahi aayi, Part mile:", sorted(out), "shabd:", {k: len(v.split()) for k, v in out.items()})
    notify(f"RUK GAYA! {topic} ki poori script Gemini se nahi mili. Reel nahi banayi.")
    raise SystemExit("poori script nahi mili")

GENERIC = {"nature", "deep ocean", "ocean", "sea", "water", "animal", "forest", "earth", "sky"}
def nigrani_scenes(scenes, topic):
    saaf, dekhe = [], set()
    for i, s in enumerate(scenes[:7]):
        if not isinstance(s, dict): s = {"search": str(s)}
        search = " ".join(re.findall(r"[a-z]+", str(s.get("search", "")).lower())[:3]).strip()
        dikhna = str(s.get("dikhna") or s.get("prompt") or "").strip()
        if not search:
            search = " ".join(re.findall(r"[a-z]+", dikhna.lower())[:2]) or slug(topic).replace("_", " ")
            print(f"NIGRANI Scene {i+1}: search khali tha, dikhne se banaya:", search)
        if search in GENERIC and dikhna:
            naya = " ".join([w for w in re.findall(r"[a-z]+", dikhna.lower()) if w not in GENERIC][:2])
            if naya:
                print(f"NIGRANI Scene {i+1}: '{search}' bahut aam hai, badla:", naya); search = naya
        if search in dekhe:
            print(f"NIGRANI Scene {i+1}: ye search pehle aa chuka hai, dohra photo ayega:", search)
            if dikhna:
                alt = " ".join(re.findall(r"[a-z]+", dikhna.lower())[2:4])
                if alt and alt not in dekhe: search = alt
        dekhe.add(search)
        s["search"] = search; s["dikhna"] = dikhna
        print(f"NIGRANI Scene {i+1}: search='{search}' | dikhna='{dikhna[:90]}' | jagah='{s.get('jagah','')}' | samay='{s.get('samay','')}' | harkat='{s.get('harkat','')}'")
        saaf.append(s)
    while len(saaf) < 7:
        print("NIGRANI: scene kam aaye, aakhri wala dohra raha hu")
        saaf.append(dict(saaf[-1]) if saaf else {"search": slug(topic).replace("_", " "), "dikhna": topic})
    return saaf

def gemini_script(topic, part, detail=""):
    detail_line = f"\nIs Part ki script ye hai, scene isi script ke hisso se milne chahiye, isse bahar ki baat mat jodo:\n{detail}\n" if detail else ""
    prompt = f"""Topic: {topic}, Part {part}.{detail_line}
Pehle man me socho: script me kaun ya kya hai, jagah kahan hai, samay kya hai, kya ho raha hai.
Script ko 7 barabar hisso me baanto. Scene 1 pehle hisse se, Scene 2 dusre hisse se, aise hi Scene 7 aakhri hisse se mile.
Har scene ke liye:
- search: photo/video dhundne ke simple english 2-3 shabd, jaise 'deep ocean fish', 'volcano eruption'. Mushkil shabd jaise mesopelagic mat likho. Har scene ka search alag ho, 'nature' ya 'ocean' jaisa aam shabd akela mat likho.
- dikhna: english me 12-20 shabd, photo me asal me kya dikhna chahiye, kaun hai, kahan hai, kya kar raha hai. Ye AI photo banane ke kaam ayega.
- jagah: english 2-4 shabd. samay: day/night/underwater jaisa. harkat: english 3-5 shabd, kya hil raha hai.
Hindi voice script 100-110 shabd ki ho agar detail me script nahi di gayi hai.
Sirf JSON do:
{{"title":"Hinglish title","voice":"Hindi script... Agle part ke liye comment karo",
"scenes":[{{"search":"deep ocean fish","dikhna":"a glowing fish swimming in dark deep ocean water, light on its body","jagah":"deep ocean","samay":"underwater dark","harkat":"fish swimming slowly","wiki":"Wikipedia title"}}]}}"""
    for _ in range(3):
        txt = gemini_json(prompt, 60)
        if not txt: continue
        try:
            data = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
            if data.get("voice") and data.get("scenes"):
                data["scenes"] = nigrani_scenes(data["scenes"], topic)
                return data
            print("NIGRANI: Gemini jawab me voice ya scene nahi, dobara mang raha hu")
        except Exception as e:
            print("NIGRANI: Gemini JSON toota:", e)
    raise SystemExit("Gemini se script nahi mili")

def gemini_details(topic, poori_script):
    prompt = f"""YouTube ke liye is mystery video ki details banao. Topic: {topic}
Script:
{poori_script[:3500]}
Sirf JSON do:
{{"title":"YouTube title Hinglish me, 70 akshar se kam, raaz wala",
"description":"Lambi description Hinglish me 8-10 line. Pehli 2 line me hook, fir video me kya milega, aakhir me subscribe aur comment ki baat. Hashtag mat dalo.",
"tags":["15 tag Hindi aur Hinglish, jaise mystery facts hindi, rahasya"],
"hashtags":["10 hashtag, jaise #MysteryFactsHindi #Rahasya #HindiKahani"]}}"""
    for _ in range(3):
        txt = gemini_json(prompt, 60)
        if not txt: continue
        try:
            data = json.loads(txt[txt.find("{"):txt.rfind("}")+1])
            if data.get("title"): return data
        except Exception as e:
            print("DETAILS ERROR:", e)
    print("Details Gemini se nahi bani, apni bana raha hu")
    return {"title": topic + " | Mystery Facts Hindi",
            "description": f"{topic} ka poora raaz, charon part ek saath.\nAisi mystery video roz dekhne ke liye subscribe karo, comment me batao agli mystery kaun si ho.",
            "tags": ["mystery facts hindi", "rahasya", "nature facts", "hindi facts"],
            "hashtags": ["#MysteryFactsHindi", "#Rahasya", "#HindiKahani"]}

# ---------- Voice / media ----------
def make_voice(text, path="voice.mp3"):
    import asyncio, edge_tts
    async def run():
        await edge_tts.Communicate(text, "hi-IN-MadhurNeural", rate="+5%").save(path)
    for i in range(3):
        try:
            print("Voice try: hi-IN-MadhurNeural"); asyncio.run(run())
            if os.path.getsize(path) > 5000:
                print("Voice ban gayi"); return
        except Exception as e:
            print("Voice fail:", e); time.sleep(3)
    raise SystemExit("Voice nahi bani")

def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", path]).decode().strip()
    return float(out)

def download(url, path, timeout=90):
    r = requests.get(url, headers=HEADERS, timeout=timeout, stream=True); r.raise_for_status()
    with open(path, "wb") as f:
        for chunk in r.iter_content(1024 * 256): f.write(chunk)
    return os.path.getsize(path)

def photo_theek(path):
    try:
        if os.path.getsize(path) < 20000: return False
        im = Image.open(path).convert("L"); im.verify()
        im = Image.open(path).convert("L")
        if min(im.size) < 400:
            print("NIGRANI: photo bahut choti hai", im.size); return False
        choti = im.resize((64, 64)); px = list(choti.getdata())
        avg = sum(px) / len(px)
        phailav = (sum((p - avg) ** 2 for p in px) / len(px)) ** 0.5
        if phailav < 8:
            print("NIGRANI: photo khali/rang wali lagti hai, chhod raha hu"); return False
        return True
    except Exception as e:
        print("NIGRANI: photo kharab hai:", e); return False

def video_theek(path):
    try:
        return os.path.getsize(path) > 100000 and duration(path) > 1
    except Exception:
        return False

def simple_words(q):
    stop = {"mesopelagic","twilight","hadalpelagic","bathypelagic","abyssopelagic",
            "pelagic","oceanic","chemosynthesis","hydrothermal","zone","zones"}
    words = [w for w in re.findall(r"[a-z]+", q.lower()) if w not in stop]
    tries = [q]
    if words:
        tries.append(" ".join(words[:2])); tries.append(words[0] + " nature")
    tries += ["deep ocean", "nature"]
    seen, out = set(), []
    for t in tries:
        if t not in seen: seen.add(t); out.append(t)
    return out

def pixabay_photo(q, path):
    if not PIXABAY_KEY: return False
    for query in simple_words(q):
        try:
            r = requests.get("https://pixabay.com/api/", params={
                "key": PIXABAY_KEY, "q": query, "image_type": "photo",
                "orientation": "vertical", "per_page": 10, "safesearch": "true"}, headers=HEADERS, timeout=30)
            print("Pixabay:", query, r.status_code)
            hits = r.json().get("hits", []) if r.status_code == 200 else []
            random.shuffle(hits)
            for h in hits:
                try:
                    download(h["largeImageURL"], path)
                    if photo_theek(path):
                        print("Pixabay photo lag gayi:", query); return True
                except Exception as e: print("Pixabay download fail", e)
        except Exception as e: print("Pixabay fail", e)
    return False

def pixabay_video(q, path):
    if not PIXABAY_KEY: return False
    for query in simple_words(q):
        try:
            r = requests.get("https://pixabay.com/api/videos/", params={
                "key": PIXABAY_KEY, "q": query, "per_page": 10, "safesearch": "true"}, headers=HEADERS, timeout=30)
            hits = r.json().get("hits", []) if r.status_code == 200 else []
            random.shuffle(hits)
            for h in hits:
                vids = h.get("videos", {}); v = vids.get("medium") or vids.get("small") or vids.get("large")
                if v and v.get("url"):
                    try:
                        download(v["url"], path)
                        if video_theek(path):
                            print("Pixabay video lag gayi:", query); return True
                        print("NIGRANI: video choti/kharab thi, dusri dhund raha hu")
                    except Exception as e: print("Pixabay video download fail", e)
        except Exception as e: print("Pixabay video fail", e)
    return False

def commons_photo(q, path):
    for query in simple_words(q):
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", params={
                "action": "query", "generator": "search", "gsrsearch": query + " filetype:bitmap",
                "gsrnamespace": 6, "gsrlimit": 10, "prop": "imageinfo",
                "iiprop": "url|size", "iiurlwidth": 1080, "format": "json"}, headers=HEADERS, timeout=30)
            pages = r.json().get("query", {}).get("pages", {})
            for p in pages.values():
                info = (p.get("imageinfo") or [{}])[0]
                url = info.get("thumburl") or info.get("url")
                if url and info.get("width", 0) >= 600:
                    download(url, path)
                    if photo_theek(path):
                        print("asli photo Commons se:", query); return True
        except Exception as e: print("commons fail", e)
    return False

def ai_prompt(scene):
    dikhna = str(scene.get("dikhna") or "").strip()
    if not dikhna: dikhna = scene.get("search", "nature")
    hisse = [dikhna]
    if scene.get("jagah"): hisse.append("in " + str(scene["jagah"]))
    if scene.get("samay"): hisse.append(str(scene["samay"]))
    if scene.get("harkat"): hisse.append(str(scene["harkat"]))
    prompt = ", ".join(hisse) + ", photorealistic, sharp detail, natural light, no text, no watermark"
    print("AI PHOTO PROMPT:", prompt)
    return prompt

def cloudflare_photo(prompt, path):
    if not (CF_ACCOUNT and CF_TOKEN): return False
    for i in range(1, 3):
        try:
            r = requests.post(
                f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                headers={"Authorization": f"Bearer {CF_TOKEN}"},
                json={"prompt": prompt + ", vertical photo, realistic", "steps": 4}, timeout=90)
            print(f"Cloudflare photo try {i}", r.status_code)
            if r.status_code == 429:
                print("Cloudflare free khatam, backup par ja raha hu"); return False
            if r.status_code == 200:
                import base64
                open(path, "wb").write(base64.b64decode(r.json()["result"]["image"]))
                if photo_theek(path): return True
                print("NIGRANI: Cloudflare photo theek nahi, dobara try")
        except Exception as e: print("Cloudflare fail", e)
    return False

def pollinations_photo(prompt, path):
    try:
        from urllib.parse import quote
        url = ("https://image.pollinations.ai/prompt/" + quote(prompt + ", realistic vertical photo")
               + f"?width=1080&height=1920&seed={random.randint(1,99999)}&nologo=true")
        print("Pollinations photo bana raha hu...")
        download(url, path, timeout=120)
        if photo_theek(path):
            print("Pollinations photo lag gayi"); return True
    except Exception as e: print("Pollinations fail", e)
    return False

def color_background(path):
    img = Image.new("RGB", (W, H), (10, 40, 70))
    ImageDraw.Draw(img).rectangle([0, int(H*0.62), W, H], fill=(5, 20, 40))
    img.save(path); print("sab fail, rang wali background bana raha hu")

def photo_clip(frame, clip, seconds):
    try:
        im = Image.open(frame).convert("RGB"); im.thumbnail((1600, 2400)); im.save(frame)
    except Exception:
        color_background(frame)
    frames = max(int(seconds * 30), 1)
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='min(1+0.12*on/{frames},1.12)':d={frames}:s={W}x{H}:fps=30,setsar=1,format=yuv420p")
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", frame, "-t", str(seconds),
           "-vf", vf, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("NIGRANI: zoom wala clip fail, seedha clip bana raha hu", r.stderr[-300:])
        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", frame, "-t", str(seconds),
               "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,setsar=1,format=yuv420p",
               "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip]
        subprocess.run(cmd, check=True, capture_output=True)
    return clip

def make_clip(i, scene, seconds, pehchan=""):
    raw, clip, frame = f"raw{pehchan}{i}.mp4", f"clip{pehchan}{i}.mp4", f"frame{pehchan}{i}.png"
    q = scene.get("search", "nature")
    key = slug(q + " " + str(scene.get("dikhna", ""))[:40])
    print(f"Scene {i+1} ({seconds:.1f} second) video dhund raha hu... search='{q}'")
    got_video = False
    if bag_se_lo(key + ".mp4", raw) and video_theek(raw):
        got_video = True
    elif bag_se_lo(key + ".jpg", frame) and photo_theek(frame):
        print(f"Scene {i+1} bag wali PHOTO lag gayi"); return photo_clip(frame, clip, seconds)
    else:
        got_video = pixabay_video(q, raw)
        if got_video: bag_me_dalo(key + ".mp4", raw)
    if got_video:
        print(f"Scene {i+1} ASLI VIDEO lag gayi")
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,setsar=1,format=yuv420p"
        subprocess.run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", raw, "-t", str(seconds),
                        "-vf", vf, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", clip],
                       check=True, capture_output=True)
        return clip
    print(f"Scene {i+1} video nahi mili, photo dhund raha hu")
    prompt = ai_prompt(scene)
    got = (pixabay_photo(q, frame) or cloudflare_photo(prompt, frame)
           or pollinations_photo(prompt, frame) or commons_photo(q, frame))
    if not got: color_background(frame)
    else: bag_me_dalo(key + ".jpg", frame)
    print(f"Scene {i+1} PHOTO lag gayi")
    return photo_clip(frame, clip, seconds)

def make_subs(voice_text, total, part=1, path="subs.ass"):
    words = voice_text.split()
    chunks = [" ".join(words[i:i+6]) for i in range(0, len(words), 6)]
    per = total / max(len(chunks), 1)
    def ts(s): return f"{int(s//3600)}:{int(s%3600//60):02d}:{s%60:05.2f}"
    khada = H > W; fsize = 64 if khada else 44; marginv = 260 if khada else 90
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Default,Noto Sans Devanagari,{fsize},&H00FFFFFF,&H00000000,&H80000000,1,4,2,2,60,60,{marginv}
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [head]
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an9\\fs{72 if khada else 48}\\c&H00FFFF&\\bord4}}PART {part}")
    lines.append(f"Dialogue: 1,{ts(0)},{ts(total)},Default,,0,0,0,,{{\\an7\\fs{44 if khada else 34}\\bord3}}@HULLENATURE")
    for i, c in enumerate(chunks):
        lines.append(f"Dialogue: 0,{ts(i*per)},{ts((i+1)*per)},Default,,0,0,0,,{c}")
    open(path, "w", encoding="utf-8").write("\n".join(lines))

def saaf_voice(voice):
    voice = re.sub(r"\b[Pp]art\s*(\d+|do|teen|char|paanch|chhah|saat)\s+ke liye", "Agle part ke liye", voice)
    return re.sub(r"\b[Pp]art\s*\d+\s*", "", voice)

def build_video(topic, part, voice, scenes, out_name, pehchan=""):
    voice_file, subs_file, kachhi = f"voice{pehchan}.mp3", f"subs{pehchan}.ass", f"kachhi{pehchan}.mp4"
    make_voice(voice, voice_file); total = duration(voice_file)
    print("LAMBAI second:", round(total, 2))
    per = total / len(scenes)
    clips = [make_clip(i, s, per, pehchan) for i, s in enumerate(scenes)]
    make_subs(voice, total, part, subs_file)
    inputs = []
    for c in clips: inputs += ["-i", c]
    inputs += ["-i", voice_file]; n = len(clips)
    norm = "".join(f"[{i}:v]fps=30,setsar=1,format=yuv420p[v{i}];" for i in range(n))
    concat = norm + "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,ass={subs_file}[v]"
    cmd = ["ffmpeg", "-y"] + inputs + ["-filter_complex", concat, "-map", "[v]", "-map", f"{n}:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-crf", "24", "-preset", "medium",
        "-maxrate", "2500k", "-bufsize", "5000k", "-profile:v", "high", "-level", "4.1", "-g", "60",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-t", str(total), kachhi]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FFMPEG FAIL:", r.stderr[-1500:]); raise SystemExit("video jodne me fail")
    cmd2 = ["ffmpeg", "-y", "-i", kachhi, "-vf", f"scale={W}:{H},fps=30,setsar=1,format=yuv420p",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-crf", "23", "-preset", "medium",
        "-maxrate", "3000k", "-bufsize", "6000k", "-g", "60", "-keyint_min", "60", "-sc_threshold", "0",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-avoid_negative_ts", "make_zero", "-shortest", "-movflags", "+faststart", out_name]
    r2 = subprocess.run(cmd2, capture_output=True, text=True)
    if r2.returncode != 0:
        print("SAAF KARNA FAIL:", r2.stderr[-1000:]); os.rename(kachhi, out_name)
    else:
        print("Video saaf ho gayi:", out_name)
    return total

def telegram_video_bhejo(path, caption_text):
    if not TG_TOKEN or not TG_CHAT:
        print("Telegram ki jaankari nahi hai, video nahi bheji"); return False
    if os.path.getsize(path) > 49 * 1048576:
        print(path, "50 MB se badi hai, Telegram bot nahi bhej sakta"); return False
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                data={"chat_id": TG_CHAT, "caption": caption_text[:1000], "supports_streaming": "true"},
                files={"video": (path, f, "video/mp4")}, timeout=300)
        print("Telegram video jawab:", r.status_code, r.text[:200]); return r.status_code == 200
    except Exception as e:
        print("Telegram video bhejna fail:", e); return False

def telegram_document_bhejo(path, caption_text):
    if not TG_TOKEN or not TG_CHAT: return False
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendDocument",
                data={"chat_id": TG_CHAT, "caption": caption_text[:1000]},
                files={"document": (path, f, "text/plain")}, timeout=120)
        print("Telegram document jawab:", r.status_code, r.text[:200]); return r.status_code == 200
    except Exception as e:
        print("Telegram document fail:", e); return False

def long_banao(svc, file_id, series_text, topic):
    global W, H
    _, parts, scripts = parse_series(series_text)
    print("LONG VIDEO banana shuru:", topic)
    notify(f"Saare part ho gaye. Ab {topic} ki long video 16:9 me bana raha hu, photo/video bag se ayenge...")
    W, H = 1280, 720
    try:
        part_files, starts, samay, script_lines = [], [], 0.0, []
        for p in range(1, TOTAL_PARTS + 1):
            raw = (scripts.get(p) or "").strip()
            voice = raw[len("SCRIPT::"):].strip() if raw.upper().startswith("SCRIPT::") else raw
            if not voice:
                print(f"Part {p} ki script nahi mili, chhod raha hu"); continue
            voice = saaf_voice(voice); script_lines.append(f"PART {p}:\n{voice}")
            data = gemini_script(topic, p, detail=voice); scenes = data["scenes"][:7]
            starts.append(samay); out = f"long_part{p}.mp4"
            samay += build_video(topic, p, voice, scenes, out, pehchan=f"L{p}")
            part_files.append(out); print(f"Long ka Part {p} ban gaya")
        if not part_files: raise SystemExit("Long video ka ek bhi part nahi bana")
        open("long_list.txt", "w").write("\n".join(f"file '{f}'" for f in part_files))
        r = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "long_list.txt",
                            "-c", "copy", "-movflags", "+faststart", "long.mp4"], capture_output=True, text=True)
        if r.returncode != 0:
            print("Seedha jodna fail, dobara bana ke jod raha hu:", r.stderr[-500:])
            subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "long_list.txt",
                            "-c:v", "libx264", "-crf", "23", "-preset", "medium", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-ar", "48000", "-ac", "2",
                            "-movflags", "+faststart", "long.mp4"], check=True, capture_output=True)
        print("Long video ban gayi, MB:", round(os.path.getsize("long.mp4")/1048576, 2))
        poori_script = "\n\n".join(script_lines); det = gemini_details(topic, poori_script)
        chapters = "\n".join(f"{int(s//60):02d}:{int(s%60):02d} Part {i+1}" for i, s in enumerate(starts))
        tags = det.get("tags") or []
        if isinstance(tags, list): tags = ", ".join(str(t) for t in tags)
        hashtags = det.get("hashtags") or []
        if isinstance(hashtags, list):
            hashtags = " ".join(str(h) if str(h).startswith("#") else "#" + str(h).replace(" ", "") for h in hashtags)
        details = (f"TITLE:\n{det.get('title','')}\n\nDESCRIPTION:\n{det.get('description','')}\n\n"
                   f"CHAPTERS:\n{chapters}\n\nTAGS:\n{tags}\n\nHASHTAGS:\n{hashtags}\n\nSCRIPT:\n{poori_script}")
        open("details.txt", "w", encoding="utf-8").write(details)
        gaya = telegram_video_bhejo("long.mp4", f"{topic} | Poori Mystery | YouTube ke liye long video")
        if not gaya and os.path.getsize("long.mp4") > 49 * 1048576:
            print("Long video badi hai, chhoti karke Telegram bhej raha hu")
            try:
                subprocess.run(["ffmpeg", "-y", "-i", "long.mp4", "-vf", "scale=1280:720",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
                                "-c:a", "aac", "-b:a", "96k", "long_small.mp4"],
                               check=True, capture_output=True)
                gaya = telegram_video_bhejo("long_small.mp4", f"{topic} | Poori Mystery | YouTube ke liye long video")
            except Exception as e:
                print("Chhoti nahi bani:", e)
        telegram_document_bhejo("details.txt", f"{topic} | Title, Description, Chapters, Tags, Hashtags aur poori Script")
        if gaya:
            notify_lamba("Long video upar bhej di. YouTube ki details, hashtag aur aakhir me script ke saath:\n\n" + details)
        else:
            notify_lamba("Long video ban gayi lekin Telegram par nahi gayi, GitHub me long.mp4 milegi.\n\nYouTube ki details, hashtag aur aakhir me script ke saath:\n\n" + details)
        mark_long(svc, file_id, series_text, "LONG_BAN_GAYA")
        ho_gaya_me_dalo(svc, topic)
        print("LONG VIDEO HO GAYI")
    finally:
        W, H = 1080, 1920

def long_try(svc, file_id, series_text, topic):
    try:
        long_banao(svc, file_id, series_text, topic)
    except SystemExit as e:
        print("Long video nahi bani:", e)
        notify(f"Long video is baar nahi bani ({e}). Agli baar run hoga to pehle wahi banegi.")
    except Exception as e:
        print("Long video fail:", e)
        notify(f"Long video is baar nahi bani ({e}). Agli baar run hoga to pehle wahi banegi.")

def post_instagram(caption):
    global last_err; last_err = ""
    print("Instagram post shuru, ID ke aakhri 4 ank:", IG_ID[-4:])
    size = os.path.getsize("reel.mp4"); print("reel MB:", round(size / 1048576, 2))
    for attempt in range(1, 4):
        print("Upload try:", attempt)
        r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": caption,
            "thumb_offset": "1000", "share_to_feed": "true", "access_token": IG_TOKEN}, timeout=60)
        print("Step 1 container jawab:", r.status_code, r.text[:300])
        if r.status_code != 200: time.sleep(10); continue
        container_id = r.json()["id"]
        uri = r.json().get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{container_id}"
        with open("reel.mp4", "rb") as f:
            up = requests.post(uri, headers={"Authorization": f"OAuth {IG_TOKEN}", "offset": "0",
                "file_size": str(size), "Content-Type": "application/octet-stream"}, data=f, timeout=300)
        print("Step 2 upload jawab:", up.status_code, up.text[:300]); last_err = up.text[:200]
        if up.status_code not in (200, 201): time.sleep(15); continue
        ready = False
        for i in range(30):
            s = requests.get(f"https://graph.facebook.com/v21.0/{container_id}",
                params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30)
            data = s.json(); print("Step 3 Instagram taiyaari:", data)
            if data.get("status_code") == "FINISHED": ready = True; break
            if data.get("status_code") in ("ERROR", "EXPIRED"): break
            time.sleep(10)
        if not ready: time.sleep(15); continue
        pub = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
            data={"creation_id": container_id, "access_token": IG_TOKEN}, timeout=60)
        print("Step 4 publish jawab:", pub.status_code, pub.text[:300])
        if pub.status_code == 200:
            print("POST HO GAYI"); return True
        time.sleep(15)
    print("POST NAHI HUI"); return False

def reel_link_banao():
    global last_err
    try:
        with open("reel.mp4", "rb") as f:
            r = requests.post("https://litterbox.catbox.moe/resources/internals/api.php",
                data={"reqtype": "fileupload", "time": "72h"},
                files={"fileToUpload": ("reel.mp4", f, "video/mp4")}, timeout=300)
        url = r.text.strip(); print("Litterbox jawab:", r.status_code, url[:100])
        if url.startswith("http"): return url
        last_err = "Litterbox: " + url[:150]
    except Exception as e:
        print("Litterbox fail:", e); last_err = "Litterbox fail: " + str(e)[:150]
    try:
        with open("reel.mp4", "rb") as f:
            r = requests.post("https://tmpfiles.org/api/v1/upload",
                files={"file": ("reel.mp4", f, "video/mp4")}, timeout=300)
        print("Tmpfiles jawab:", r.status_code, r.text[:200])
        url = r.json().get("data", {}).get("url", "")
        if url: return url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
        last_err = "Tmpfiles: " + r.text[:150]
    except Exception as e:
        print("Tmpfiles fail:", e); last_err = "Tmpfiles fail: " + str(e)[:150]
    return None

def post_via_url(caption):
    global last_err
    url = reel_link_banao()
    if not url:
        print("Link hi nahi bana"); return False
    print("Reel ka link:", url)
    r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media", data={
        "media_type": "REELS", "video_url": url, "caption": caption,
        "thumb_offset": "1000", "share_to_feed": "true", "access_token": IG_TOKEN}, timeout=60)
    print("Link wala container jawab:", r.status_code, r.text[:300])
    if r.status_code != 200:
        last_err = "Link container: " + r.text[:180]; return False
    cid = r.json()["id"]
    for i in range(40):
        s = requests.get(f"https://graph.facebook.com/v21.0/{cid}",
            params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30)
        data = s.json(); print("Link wali taiyaari:", data)
        if data.get("status_code") == "FINISHED": break
        if data.get("status_code") in ("ERROR", "EXPIRED"):
            last_err = "Link taiyaari: " + str(data)[:180]; return False
        time.sleep(15)
    else:
        last_err = "Link wali reel samay par taiyaar nahi hui"; return False
    pub = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
        data={"creation_id": cid, "access_token": IG_TOKEN}, timeout=60)
    print("Link wala publish jawab:", pub.status_code, pub.text[:300])
    if pub.status_code == 200:
        print("POST HO GAYI link se"); return True
    last_err = "Link publish: " + pub.text[:180]; return False

def main():
    notify("Reel banana shuru ho gaya hai")
    svc, file_id, series_text, topic, part, file_script = get_series()
    load_bag(svc)
    if part == 0:
        long_try(svc, file_id, series_text, topic); print("HO GAYA"); return
    raw = file_script.strip()
    if raw.upper().startswith("SCRIPT::"):
        voice = raw[len("SCRIPT::"):].strip(); print("SCRIPT:: mila, final script hai")
        data = gemini_script(topic, part, detail=voice)
    elif raw:
        print("SCRIPT:: nahi mila, ye detail hai, Gemini script likhega")
        data = gemini_script(topic, part, detail=raw); voice = data["voice"]
    else:
        data = gemini_script(topic, part); voice = data["voice"]
    title, scenes = data["title"], data["scenes"][:7]; voice = saaf_voice(voice)
    print("TITLE:", title, "SCENES:", len(scenes), "PART", part); print("VOICE SCRIPT:", voice)
    try:
        total = build_video(topic, part, voice, scenes, "reel.mp4")
    except SystemExit:
        notify(f"RUK GAYA! {topic} PART {part} jodne me fail hua. Log dekho."); raise
    print("REEL LAMBAI second:", round(total, 2))
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-show_entries", "format=duration,size", "-of", "default=noprint_wrappers=1", "reel.mp4"],
        capture_output=True, text=True)
    print("REEL JAANKARI:\n", pr.stdout); print("reel.mp4 ban gaya")
    subprocess.run(["ffmpeg", "-y", "-i", "reel.mp4", "-frames:v", "1", "cover.jpg"], capture_output=True)
    caption = f"{title} | Part {part}\n\nAgle part ke liye comment karo\n\n#nature #facts #hindi #reels #part{part}"
    open("caption.txt", "w", encoding="utf-8").write(caption)
    if post_instagram(caption) or post_via_url(caption):
        series_text = mark_ban_gaya(svc, file_id, series_text, part)
        notify(f"POST HO GAYI: {topic} PART {part}")
        if telegram_video_bhejo("reel.mp4", f"{topic} PART {part} Instagram par post ho gayi, reel ye rahi. Caption:\n\n{caption}"):
            print(f"PART {part} Telegram par bhi bhej diya")
        else:
            notify(f"PART {part} Instagram par post ho gayi lekin Telegram par reel nahi gayi. GitHub me reel.mp4 milegi.")
            print(f"PART {part} Telegram par nahi gaya, BAN GAYA pehle hi likh diya hai")
        if part >= TOTAL_PARTS:
            series_text = mark_long(svc, file_id, series_text, "LONG_PENDING")
            long_try(svc, file_id, series_text, topic)
    else:
        notify(f"POST NAHI HUI: {topic} PART {part}. Instagram jawab: {last_err}")
        if telegram_video_bhejo("reel.mp4", f"{topic} PART {part} post nahi hui, reel ye rahi. Haath se post kar do. Caption:\n\n{caption}"):
            series_text = mark_ban_gaya(svc, file_id, series_text, part)
            notify(f"Reel Telegram par bhej di, isliye PART {part} par BAN GAYA likh diya. Haath se post karna mat bhoolna.")
            if part >= TOTAL_PARTS:
                series_text = mark_long(svc, file_id, series_text, "LONG_PENDING")
                long_try(svc, file_id, series_text, topic)
        else:
            print(f"POST NAHI HUI aur Telegram par bhi nahi gayi, isliye PART {part} par BAN GAYA nahi likha")
            print("Series purani hi rahegi, agla run yahi PART dobara banayega")
    print("HO GAYA")

if __name__ == "__main__":
    main()
