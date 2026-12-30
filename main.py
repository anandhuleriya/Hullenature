print("VERSION 54 MARK BADLO TO WAHI PART, POST KE BAAD BAN GAYA")
import os, json, io, re, subprocess, asyncio, time, base64, hashlib, random
from datetime import datetime, timezone, timedelta
import requests
from PIL import Image, ImageEnhance, ImageDraw, ImageFilter
try:
    fr = requests.get("https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf", timeout=60)
    open("NotoSansDevanagari.ttf","wb").write(fr.content)
    print("Hindi font aa gaya")
except Exception as e:
    print("font fail", e)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "").strip()
GOOGLE_DRIVE_JSON = os.environ.get("GOOGLE_DRIVE_JSON", "").strip()
CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID", "").strip()
CF_TOKEN = os.environ.get("CF_TOKEN", "").strip()
IG_TOKEN = os.environ.get("IG_TOKEN", "").strip()
IG_ID = os.environ.get("IG_ID", "").strip()
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
print("Cloudflare secret mila:", bool(CF_ACCOUNT_ID and CF_TOKEN))
print("Instagram secret mila:", bool(IG_TOKEN and IG_ID))
print("Pixabay key mili:", bool(PIXABAY_API_KEY))
IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(IST).strftime("%d %b, %I:%M %p")
UA = {"User-Agent": "mystery-reel/1.0"}

def drive_service():
    if not GOOGLE_DRIVE_JSON or not DRIVE_FOLDER_ID: return None
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        creds = service_account.Credentials.from_service_account_info(
            json.loads(GOOGLE_DRIVE_JSON), scopes=["https://www.googleapis.com/auth/drive"])
        return build("drive", "v3", credentials=creds)
    except Exception as e:
        print("DRIVE ERROR:", e); return None

svc = drive_service()

def list_in(parent, name):
    if not svc or not parent: return []
    try:
        q = f"name='{name}' and '{parent}' in parents and trashed=false"
        return svc.files().list(q=q, fields="files(id,name,mimeType)").execute().get("files", [])
    except Exception: return []

def find_in(parent, name):
    files = list_in(parent, name)
    return files[0]["id"] if files else None

def read_by_id(fid):
    try:
        from googleapiclient.http import MediaIoBaseDownload
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, svc.files().get_media(fileId=fid))
        done = False
        while not done: _, done = dl.next_chunk()
        return buf.getvalue().decode("utf-8", "ignore")
    except Exception as e:
        print("READ ERROR", e); return ""

def best_folder(folder_name, file_name):
    folders = list_in(DRIVE_FOLDER_ID, folder_name)
    print(folder_name, "folder mile:", len(folders))
    best = None; best_text = ""; best_fid = None
    for fo in folders:
        fid = find_in(fo["id"], file_name)
        text = read_by_id(fid) if fid else ""
        print(" ", folder_name, "/", file_name, "akshar:", len(text.strip()))
        if best is None or len(text.strip()) > len(best_text.strip()):
            best, best_text, best_fid = fo["id"], text, fid
    if best is None:
        try:
            best = svc.files().create(body={"name": folder_name, "mimeType": "application/vnd.google-apps.folder", "parents": [DRIVE_FOLDER_ID]}, fields="id").execute()["id"]
        except Exception as e:
            print("FOLDER ERROR", folder_name, e)
    return best, best_text, best_fid

def write_file(parent, name, fid, text):
    if not svc or not parent: return
    try:
        from googleapiclient.http import MediaIoBaseUpload
        media = MediaIoBaseUpload(io.BytesIO(text.encode()), mimetype="text/plain")
        if fid:
            svc.files().update(fileId=fid, media_body=media).execute()
        else:
            svc.files().create(body={"name": name, "parents": [parent]}, media_body=media).execute()
        print(name, "likh diya")
    except Exception as e:
        print("WRITE ERROR", name, e)

TOPICS_F, topics_text, topics_fid = best_folder("topics", "topics.txt")
ONGOING_F, series_text, series_fid = best_folder("ongoing", "series.txt")
HO_F, ho_text, ho_fid = best_folder("ho_gaya", "ho_gaya_topics.txt")

def gemini(prompt):
    last = ""
    for round_no in range(3):
        if round_no: time.sleep(20)
        for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash-lite", "gemini-3.8-flash", "gemini-flash-lite-latest"]:
            try:
                resp = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", timeout=60,
                    headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                    json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}})
                r = resp.json(); print("MODEL:", model, "STATUS:", resp.status_code)
                if "candidates" in r:
                    t = "".join(x.get("text","") for x in r["candidates"][0]["content"]["parts"])
                    if t.strip(): return t
                last = str(r); print("GEMINI JAWAB:", r)
            except Exception as e:
                last = str(e); print("GEMINI ERROR:", model, e)
    raise SystemExit("Gemini ne jawab nahi diya " + last[:400])

def parse_json(text):
    clean = re.sub(r"```json|```", "", text).strip()
    return json.loads(clean[clean.find("{"):clean.rfind("}")+1])

def wiki_search(q):
    out = ""
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","list":"search","srsearch":q,"format":"json","srlimit":3}, timeout=20, headers=UA)
        qwords = [w.lower() for w in q.split() if len(w) > 3]
        for h in r.json().get("query",{}).get("search",[]):
            if qwords and not any(w in h["title"].lower() for w in qwords): continue
            r2 = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","prop":"extracts","explaintext":1,"titles":h["title"],"format":"json"}, timeout=20, headers=UA)
            for pg in r2.json().get("query",{}).get("pages",{}).values():
                out += pg.get("extract","")[:4000] + "\n"
            if out: break
    except Exception as e: print("SEARCH ERROR", e)
    print("SEARCH se mila:", len(out), "akshar")
    return out[:7000]

def heading(title):
    return "="*36 + "\n   " + title.upper() + "\n" + "="*36 + "\n"

def tod_lines(lines):
    if lines and len(lines) < 3:
        return [s.strip() for s in re.split(r"(?<=[.?!])\s+", " ".join(lines)) if s.strip()]
    return lines

def script_theek(lines):
    lines = tod_lines(lines)
    return len(lines) >= 3 and len(" ".join(lines).split()) >= 20

def parse_topics(text):
    entries = []; current = None; mode = None; part = None
    for raw in text.splitlines():
        line = raw.strip()
        m_script = re.match(r"SCRIPT\s*::?\s*PART\s*(\d+)\s*:?$", line, re.I)
        m_detail = re.match(r"PART\s*(\d+)\s*:?$", line, re.I)
        if m_script:
            mode = "scripts"; part = int(m_script.group(1))
            if current is not None:
                current["scripts"].setdefault(part, [])
            continue
        if m_detail:
            mode = "details"; part = int(m_detail.group(1))
            if current is not None:
                current["details"].setdefault(part, [])
            continue
        if not line:
            mode = None; part = None
            continue
        if mode is not None and current is not None:
            current[mode][part].append(line)
        else:
            current = {"topic": line, "scripts": {}, "details": {}}
            entries.append(current)
    return entries

def format_topics(entries):
    blocks = []
    for e in entries:
        block = e["topic"]
        for p in sorted(set(e["scripts"]) | set(e["details"])):
            if e["details"].get(p):
                block += f"\n\n\nPART {p}\n" + "\n".join(e["details"][p])
            if e["scripts"].get(p):
                block += f"\n\n\nSCRIPT::PART {p}\n" + "\n".join(e["scripts"][p])
        blocks.append(block)
    return "\n\n\n".join(blocks) + ("\n" if blocks else "")

done_topics = [x.strip() for x in ho_text.splitlines() if x.strip() and not x.startswith(("=","-")) and "Part poore" not in x and "Aakhri reel" not in x]
entries = parse_topics(topics_text)
print("DRIVE topics.txt me mile topic:", [e["topic"] for e in entries])
for e in entries:
    for p, lines in e["details"].items():
        print(" ", e["topic"], "PART", p, "DETAIL line:", len(lines))
    for p, lines in e["scripts"].items():
        print(" ", e["topic"], "PART", p, "SCRIPT line:", len(tod_lines(lines)), "shabd:", len(" ".join(lines).split()), "theek hai:", script_theek(lines))

state = {}
for line in series_text.splitlines():
    if line.startswith("STATE::"):
        try: state = json.loads(line[7:])
        except Exception: state = {}

banna_baaki = [int(x) for x in re.findall(r"PART\s*(\d+)\s*\[ABHI BANNA HAI\]", series_text)]
print("ABHI BANNA HAI wale part:", banna_baaki)
if state.get("topic") and banna_baaki:
    chahiye = min(banna_baaki)
    if chahiye != int(state.get("part", 1)) + 1:
        print("Tumne mark badla hai, ab PART", chahiye, "banega")
        state["part"] = chahiye - 1
        state["has_next"] = True
        state["parts"] = [p for p in state.get("parts", []) if p.get("part", 0) < chahiye]

topic = ""; part_no = 1; covered = ""; parts_done = []; script_parts = {}; detail_parts = {}
if state.get("topic") and state.get("has_next"):
    topic = state["topic"]; part_no = int(state.get("part",1)) + 1
    covered = state.get("covered",""); parts_done = state.get("parts",[])
    script_parts = state.get("script_parts", {})
    detail_parts = state.get("detail_parts", {})
    print("SERIES chal rahi hai, PART", part_no, topic)
if part_no > 5:
    topic = ""; part_no = 1; covered = ""; parts_done = []; script_parts = {}; detail_parts = {}

if not topic and len(entries) == 0:
    print("topics.txt khaali hai, naye topic dhund raha hu...")
    data_t = parse_json(gemini(f"""Sirf JSON do: {{"topics":["topic 1","topic 2"]}}
15 naye mystery nature topic do, English me chhota naam. Sirf ajeeb janwar, samundar ki gehrai, jungle, pahad, gufa, jheel, registan, aasmaan, purani jagah.
Film, cricket, politics, celebrity bilkul nahi.
Ye topic pehle ho chuke hain, ye mat do: {done_topics}"""))
    for t in data_t.get("topics", []):
        if t.strip() and t.strip() not in [e["topic"] for e in entries]:
            entries.append({"topic": t.strip(), "scripts": {}, "details": {}})
    write_file(TOPICS_F, "topics.txt", topics_fid, format_topics(entries))
    print("Naye topic likh diye, kul:", len(entries))

if not topic and entries:
    first = entries[0]
    topic = first["topic"]
    script_parts = {str(p): tod_lines(lines) for p, lines in first["scripts"].items() if script_theek(lines)}
    detail_parts = {str(p): lines for p, lines in first["details"].items() if lines}
    for p, lines in first["scripts"].items():
        if not script_theek(lines):
            print(f"PART {p} ki script bahut chhoti hai, use detail maan ke khud script bana raha hu")
            detail_parts.setdefault(str(p), lines)
    print("DRIVE se pehla topic uthaya:", topic)
    print(" script wale part:", sorted(script_parts.keys()), "detail wale part:", sorted(detail_parts.keys()))
    entries = entries[1:]
    write_file(TOPICS_F, "topics.txt", topics_fid, format_topics(entries))
print("TOPIC:", topic, "PART NO:", part_no)

file_lines = tod_lines(script_parts.get(str(part_no), []))
use_file_script = script_theek(file_lines)
detail_lines = detail_parts.get(str(part_no), [])
if use_file_script:
    print(f"SCRIPT LIKHA THA, FILE WALI SCRIPT CHALEGI, PART {part_no}, line:", len(file_lines))
elif detail_lines:
    print(f"SCRIPT NAHI LIKHA, DETAIL MILI HAI PART {part_no}, usi se script bana raha hu:")
    for line in detail_lines:
        print("  detail:", line)
else:
    print("Na script mili na detail, Gemini khud dhund ke banayega")

search_text = "" if use_file_script else (wiki_search(topic) if topic else "")
detail_text = "\n".join(detail_lines)
finish_line = "YE AAKHRI PART 5 HAI. Poori story yahi finish karo, poora jawab do, has_next false rakho." if part_no >= 5 else f"Story Part 5 me finish hogi. Is part ka jawab mat do, aakhir me aisa sawal chhodo ki log Part {part_no+1} mangein. has_next true rakho."
scene_fmt = ",".join('{"text":"Hinglish me","text_hi":"Devanagari me","image_prompt":"deep detail English photo prompt","video_search":"2-3 English words","wiki_search":"asli English naam"}' for _ in range(7))

if use_file_script:
    numbered = "\n".join(f"{i}. {line}" for i, line in enumerate(file_lines, 1))
    prompt = f"""Script pehle se likhi hui hai. Tumhe script BADALNI NAHI hai, ek shabd bhi nahi.
Topic: {topic}, PART {part_no}
Script ki {len(file_lines)} line ye hain:
{numbered}
Sirf JSON do:
{{"topic":"{topic}","title":"4-6 shabd ka shocking title Hinglish me","scenes":[{scene_fmt}],"has_next":{str(part_no < 5).lower()},"covered":"is part ka 2 line summary","caption":"caption 5-7 hashtag ke sath"}}
scenes kul {len(file_lines)} hon, har scene ki text me upar wali wahi line bilkul waise hi likho.
text_hi me wahi line Devanagari Hindi me likho, number Hindi shabdon me, English shabd bhi Hindi me jaise वीडियो, कमेंट.
VIDEO SEARCH: har scene ki video_search sirf 2-3 English shabd me, jo cheez dikhani hai wahi.
wiki_search me us cheez ka asli English naam likho.
IMAGE PROMPT: har scene ki image_prompt deep detail me English me 40-60 shabd ki likho.
Photo realistic 3D lage: aage kya hai, beech me main cheez, peeche kya hai, roshni kaha se aa rahi hai, rang, mahaul.
Camera neeche se ya side se dekh raha ho. Photo roshan ho, kaali bilkul na bane.
Har scene ki photo bilkul alag ho. Photo me koi text, koi insaan ka chehra mat rakho."""
else:
    prompt = f"""Tum ek Hindi mystery facts reel writer ho. text Hinglish Roman me, text_hi me wahi baat Devanagari Hindi me.
Topic: {topic}
Ye PART {part_no} hai. {finish_line}
Pichle part me bataya ja chuka hai, ye vishay dobara bilkul mat uthao: {covered if covered else "kuch nahi"}
User ne is part ke liye ye detail di hai, script ISI detail par banao, isse bahar ki baat mat jodo:
{detail_text if detail_text else "(detail nahi di, search wali jaankari use karo)"}
Search se mili asli jaankari:
{search_text if search_text else "(search me kuch nahi mila, pakki jaankari use karo)"}
Sirf JSON do:
{{"topic":"topic ka naam","title":"4-6 shabd ka shocking title Hinglish me","scenes":[{scene_fmt}],"has_next":true,"covered":"is part ka 2 line summary","caption":"caption 5-7 hashtag ke sath"}}
Kul 7 scenes. Pehla scene sirf 6-8 shabd ka SHOCKING SAWAL ya SHOCKING NUMBER ho. Intro bilkul nahi.
Baaki 6 scene 8-9 shabd ke hon. Kul 55-65 shabd, isse zyada bilkul nahi.
SABSE ZAROORI: poori reel EK HI KAHANI ho. Har line pichli line se judi ho.
Alag alag fact ki list bilkul mat banao.
Agar ye Part 1 nahi hai to pehle scene me pichle part ke aakhri sawal ka jawab do, fir kahani aage badhao.
Har number ke saath unit aur matlab zaroor do.
Mushkil English shabd aaye to usi line me asaan matlab do.
Shabd sahi likho: do sau, paintis, suraj ki kirnein. Doshau, paitis jaisi galti bilkul nahi.
Poori baat ek saans me bolne jaisi likho. Beech me ... bilkul mat lagao.
Aakhri scene me kahani se nikla hua suspense sawal chhodo.
Aakhir me bolo: Part {part_no+1} ke liye comment karo.
text_hi me number Hindi shabdon me, English shabd bhi Hindi me jaise वीडियो, कमेंट.
VIDEO SEARCH: har scene ki video_search sirf 2-3 English shabd me likho, jo cheez dikhani hai wahi.
rahasya, ajeeb, darawna jaise shabd mat likho, unpar video nahi milti.
wiki_search me us cheez ka asli English naam likho.
IMAGE PROMPT: har scene ki image_prompt deep detail me English me 40-60 shabd ki likho.
Photo realistic 3D lage: aage kya hai, beech me main cheez, peeche kya hai, roshni kaha se aa rahi hai, rang, mahaul.
Camera neeche se ya side se dekh raha ho. Photo roshan ho, kaali bilkul na bane.
Har scene ki photo bilkul alag ho. Photo me koi text, koi insaan ka chehra mat rakho.
Jhoothi baat mat banao."""

data = parse_json(gemini(prompt))
title = data.get("title", "Mystery Fact")
scenes = [x for x in data.get("scenes", []) if x.get("text")][:7]
if use_file_script:
    while len(scenes) < len(file_lines):
        scenes.append({"text": file_lines[len(scenes)], "text_hi": file_lines[len(scenes)],
                       "image_prompt": topic, "video_search": "old village forest", "wiki_search": topic})
    scenes = scenes[:len(file_lines)]
    for i, sc in enumerate(scenes):
        sc["text"] = file_lines[i]
for sc in scenes:
    sc["text"] = sc["text"].replace("...", " ").replace("..", " ")
    sc["text_hi"] = (sc.get("text_hi") or sc["text"]).replace("...", " ").replace("..", " ")
fact = " ".join(x["text"] for x in scenes)
fact_voice = " ".join(x["text_hi"] for x in scenes)
print("VOICE SCRIPT:", fact_voice)
print("KUL SHABD:", len(fact.split()))
for i, sc in enumerate(scenes, 1):
    print(f"SCENE {i} VIDEO SEARCH:", sc.get("video_search",""), "| WIKI:", sc.get("wiki_search",""))
final_topic = topic or data.get("topic") or title
has_next = (part_no < 5) if use_file_script else (bool(data.get("has_next")) and part_no < 5)
print("TITLE:", title, "SCENES:", len(scenes), "PART", part_no, "AGLA:", has_next)

word_times = []
async def make_voice():
    import edge_tts
    for voice, pitch in [("hi-IN-MadhurNeural","-8Hz"), ("hi-IN-MadhurNeural","-8Hz"), ("hi-IN-SwaraNeural","-14Hz")]:
        try:
            print("Voice try:", voice); word_times.clear()
            if os.path.exists("voice.mp3"): os.remove("voice.mp3")
            comm = edge_tts.Communicate(fact_voice, voice, pitch=pitch, rate="+8%")
            with open("voice.mp3","wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio": f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        word_times.append((chunk["offset"]/10000000, chunk["duration"]/10000000, chunk["text"]))
            if os.path.exists("voice.mp3") and os.path.getsize("voice.mp3") > 5000:
                print("Voice ban gayi:", voice, "shabd:", len(word_times)); return
        except Exception as e:
            print("Voice fail:", voice, e); await asyncio.sleep(5)
    raise Exception("Voice nahi bani")
asyncio.run(make_voice())
dur = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","voice.mp3"]))
print("REEL LAMBAI second:", dur)
total = max(1, len(fact.split())); starts = []; t = 0.0
for sc in scenes:
    starts.append(t); t += dur*len(sc["text"].split())/total
segs = [((starts[i+1] if i+1 < len(scenes) else dur) - starts[i]) for i in range(len(scenes))]

W, H = 1080, 1920
used_urls = set(); used_hashes = set()
def brightness(img):
    small = img.convert("L").resize((32,32))
    return sum(small.getdata()) / (32*32)
def rang_score(img):
    small = img.convert("RGB").resize((32,32))
    kul = 0
    for r, g, b in small.getdata():
        kul += max(r,g,b) - min(r,g,b)
    return kul / (32*32)
def fresh(img):
    if img is None: return None
    rang = rang_score(img)
    print("photo ka rang:", round(rang))
    if rang < 14:
        print("photo black and white hai, nahi lagayenge")
        return None
    h = hashlib.md5(img.convert("L").resize((16,16)).tobytes()).hexdigest()
    if h in used_hashes: return None
    used_hashes.add(h); return img

def video_roshni(path):
    try:
        vals = []; rang_vals = []
        for sec in ["0.5", "2", "4"]:
            subprocess.run(["ffmpeg","-y","-ss",sec,"-i",path,"-frames:v","1","check.jpg"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists("check.jpg"):
                frame = Image.open("check.jpg").convert("RGB")
                vals.append(brightness(frame))
                rang_vals.append(rang_score(frame))
        return (max(vals) if vals else 0), (max(rang_vals) if rang_vals else 0)
    except Exception:
        return 0, 0

def download(url, path, max_mb=45):
    if not url or url in used_urls: return False
    try:
        with requests.get(url, timeout=90, headers=UA, stream=True) as r:
            if r.status_code != 200: return False
            size = 0
            with open(path, "wb") as f:
                for chunk in r.iter_content(1024*256):
                    size += len(chunk)
                    if size > max_mb*1000000:
                        print("video bahut badi, chhod di"); return False
                    f.write(chunk)
        if os.path.getsize(path) < 50000: return False
        d = float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",path]))
        if d < 2: return False
        roshni, rang = video_roshni(path)
        print("video mili, second:", round(d,1), "MB:", round(os.path.getsize(path)/1000000,1), "roshni:", round(roshni), "rang:", round(rang))
        used_urls.add(url)
        if roshni < 38:
            print("video andheri hai, nahi lagayenge, dusri dhund raha hu")
            return False
        if rang < 14:
            print("video black and white hai, nahi lagayenge, dusri dhund raha hu")
            return False
        return True
    except Exception as e:
        print("download fail", e); return False

def pixabay_video(words, path):
    if not PIXABAY_API_KEY: return False
    try:
        r = requests.get("https://pixabay.com/api/videos/", params={"key": PIXABAY_API_KEY, "q": words, "per_page": 20, "safesearch": "true"}, timeout=30)
        hits = r.json().get("hits", [])
        random.shuffle(hits)
        hits.sort(key=lambda h: 0 if h["videos"].get("medium",{}).get("height",0) > h["videos"].get("medium",{}).get("width",1) else 1)
        for h in hits:
            for size in ["medium", "large", "small"]:
                v = h["videos"].get(size, {})
                if v.get("width",0) >= 540 and download(v.get("url"), path):
                    print("Pixabay video lag gayi:", words); return True
    except Exception as e: print("pixabay fail", e)
    return False

def wikimedia_video(words, path):
    for q in [words, words + " nature"]:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php",
                params={"action":"query","generator":"search","gsrsearch":q+" filetype:video","gsrnamespace":6,"gsrlimit":20,
                        "prop":"imageinfo","iiprop":"url|size|mime","format":"json"}, timeout=30, headers=UA)
            pages = list(r.json().get("query",{}).get("pages",{}).values())
            random.shuffle(pages)
            for pg in pages:
                ii = (pg.get("imageinfo") or [{}])[0]
                if ii.get("mime") not in ("video/webm","video/mp4","application/ogg"): continue
                if ii.get("width",0) < 640: continue
                if ii.get("size",0) > 45000000: continue
                print("Wikimedia mili:", pg.get("title","")[:70])
                if download(ii.get("url"), path):
                    print("Wikimedia video lag gayi:", q); return True
        except Exception as e: print("wikimedia fail", e)
    return False

def archive_video(words, path):
    try:
        r = requests.get("https://archive.org/advancedsearch.php",
            params={"q": f'({words}) AND mediatype:movies', "fl[]": "identifier", "rows": 6, "output": "json"}, timeout=30, headers=UA)
        docs = r.json().get("response",{}).get("docs",[])
        random.shuffle(docs)
        for doc in docs:
            ident = doc.get("identifier")
            m = requests.get(f"https://archive.org/metadata/{ident}", timeout=30, headers=UA).json()
            for f in m.get("files", []):
                name = f.get("name","")
                if not name.lower().endswith((".mp4",".ogv",".webm")): continue
                if int(f.get("size",0) or 0) > 45000000 or int(f.get("size",0) or 0) < 200000: continue
                url = f"https://archive.org/download/{ident}/{requests.utils.quote(name)}"
                print("Archive mili:", ident, name[:50])
                if download(url, path):
                    print("Archive video lag gayi:", words); return True
    except Exception as e: print("archive fail", e)
    return False

PHOTO_STYLE = (", photorealistic 3D render, octane render, ultra detailed textures, deep depth of field, "
               "foreground and background layers, volumetric light rays, bright glowing light in center, "
               "well lit, dramatic atmosphere, rich vivid colors, sharp focus, 【entity-National Geographic¦canonical_name=National Geographic】 photography, "
               "cinematic movie still, vertical portrait, no text, no watermark, no human face, "
               "not cartoon, not illustration, not dark, not black")

def cloudflare_photo(prompt_text, seed):
    if not CF_ACCOUNT_ID or not CF_TOKEN: return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    prompts = [prompt_text + PHOTO_STYLE,
               prompt_text + PHOTO_STYLE + f", different camera angle {seed}",
               " ".join(prompt_text.split()[:18]) + PHOTO_STYLE + ", bright daylight"]
    for try_no, p in enumerate(prompts):
        try:
            r = requests.post(url, timeout=120, headers={"Authorization": f"Bearer {CF_TOKEN}", "Content-Type": "application/json"},
                json={"prompt": p, "steps": 8})
            print("Cloudflare photo try", try_no+1, r.status_code)
            if r.status_code == 200:
                if "application/json" in r.headers.get("content-type",""):
                    b64 = r.json().get("result",{}).get("image","")
                    raw = base64.b64decode(b64) if b64 else b""
                else: raw = r.content
                if len(raw) > 20000:
                    img = fresh(Image.open(io.BytesIO(raw)).convert("RGB"))
                    if img:
                        print("AI photo ban gayi"); return img
            else: print("Cloudflare jawab:", r.text[:300])
        except Exception as e: print("Cloudflare fail", e)
        time.sleep(5)
    return None

def commons_photo(words):
    for q in [words, final_topic, "deep sea ocean nature"]:
        try:
            r = requests.get("https://commons.wikimedia.org/w/api.php", params={"action":"query","generator":"search","gsrsearch":q+" filetype:bitmap","gsrnamespace":6,"gsrlimit":20,"prop":"imageinfo","iiprop":"url|size|mime","iiurlwidth":900,"format":"json"}, timeout=30, headers=UA)
            pages = list(r.json().get("query",{}).get("pages",{}).values())
            random.shuffle(pages)
            for pg in pages:
                ii = (pg.get("imageinfo") or [{}])[0]
                if ii.get("mime") not in ("image/jpeg","image/png"): continue
                if ii.get("width",0) < 600 or ii.get("height",0) < 600: continue
                ir = requests.get(ii.get("thumburl") or ii.get("url"), timeout=60, headers=UA)
                if ir.status_code == 200 and len(ir.content) > 30000:
                    img = fresh(Image.open(io.BytesIO(ir.content)).convert("RGB"))
                    if img:
                        print("asli photo Commons se"); return img
        except Exception as e: print("commons fail", e)
    return None

def rang_wali_background(seed):
    print("sab fail, rang wali background bana raha hu")
    img = Image.new("RGB", (W,H), (10,40,80))
    d = ImageDraw.Draw(img, "RGBA")
    rang = [(0,120,200),(0,200,180),(120,0,200),(200,80,0),(0,160,60)]
    random.seed(seed)
    for _ in range(40):
        x, y = random.randint(-200,W), random.randint(-200,H)
        r = random.randint(120,520)
        c = rang[random.randint(0,len(rang)-1)]
        d.ellipse([x-r,y-r,x+r,y+r], fill=c+(70,))
    return img.filter(ImageFilter.GaussianBlur(90))

LOOK = "eq=brightness=0.05:contrast=1.12:saturation=1.25,unsharp=5:5:0.8:5:5:0.0,vignette=angle=0.45"
last_photo = None
for idx, sc in enumerate(scenes):
    seg = segs[idx]
    raw = f"raw{idx}.mp4"; clip = f"clip{idx}.mp4"
    print(f"Scene {idx+1} ({round(seg,1)} second) video dhund raha hu...")
    mila = (pixabay_video(sc.get("video_search","nature"), raw)
            or wikimedia_video(sc.get("wiki_search") or sc.get("video_search","nature"), raw)
            or wikimedia_video(sc.get("video_search","nature"), raw)
            or archive_video(sc.get("video_search","nature"), raw))
    if mila:
        subprocess.run(["ffmpeg","-y","-stream_loop","-1","-i",raw,"-t",str(seg),
            "-vf",f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,{LOOK},setsar=1",
            "-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",clip], check=True)
        print(f"Scene {idx+1} ASLI VIDEO lag gayi")
        continue
    print(f"Scene {idx+1} video nahi mili, AI photo bana raha hu")
    photo = cloudflare_photo(sc.get("image_prompt","mysterious nature place"), idx*7+3)
    if photo is None:
        photo = commons_photo(sc.get("wiki_search") or final_topic)
    if photo is None and last_photo is not None:
        photo = ImageEnhance.Color(last_photo.copy()).enhance(1.4)
    if photo is None:
        photo = rang_wali_background(idx+1)
    last_photo = photo.copy()
    if photo.size != (W,H):
        photo = photo.crop((0,0,photo.width,int(photo.height*0.92)))
        scale = max(W/photo.width, H/photo.height)
        photo = photo.resize((int(photo.width*scale)+1, int(photo.height*scale)+1))
        x = (photo.width-W)//2; y0 = (photo.height-H)//2
        bg = photo.crop((x,y0,x+W,y0+H))
    else:
        bg = photo
    roshni = brightness(bg)
    if roshni < 80:
        bg = ImageEnhance.Brightness(bg).enhance(min(2.8, 105/max(10,roshni)))
        print("photo andheri thi, roshan kar di, ab:", round(brightness(bg)))
    bg = ImageEnhance.Color(bg).enhance(1.15)
    bg = ImageEnhance.Sharpness(bg).enhance(1.6)
    bg.save(f"frame{idx}.png")
    frames = int(seg*30)+15
    if idx % 2 == 0:
        zoom = f"1+0.28*on/{frames}"
    else:
        zoom = f"1.28-0.28*on/{frames}"
    pan_x = f"iw/2-(iw/zoom/2)+({idx%3-1})*on*1.6"
    pan_y = f"ih/2-(ih/zoom/2)+({1 if idx%2 else -1})*on*0.9"
    subprocess.run(["ffmpeg","-y","-loop","1","-t",str(seg+0.5),"-i",f"frame{idx}.png",
        "-vf",f"scale=2160:3840,zoompan=z='{zoom}':x='{pan_x}':y='{pan_y}':d={frames}:s=1080x1920:fps=30,trim=duration={seg},setpts=PTS-STARTPTS,{LOOK}",
        "-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",clip], check=True)
    print(f"Scene {idx+1} AI PHOTO lag gayi")

def ts(v): return f"{int(v//3600)}:{int(v%3600//60):02d}:{v%60:05.2f}"
def wrap(text, max_akshar=17):
    lines = []; line = ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > max_akshar:
            lines.append(line); line = word
        else:
            line = (line + " " + word).strip()
    if line: lines.append(line)
    return "\\N".join(lines)

ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,DejaVu Sans,72,&H0000FFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,9,5,8,50,50,190,1
Style: P,DejaVu Sans,56,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,3,14,0,9,40,40,190,1
Style: S,DejaVu Sans,66,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,10,6,5,60,60,0,1
Style: H,DejaVu Sans,88,&H0000FFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,11,6,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ass += f"Dialogue: 2,{ts(0)},{ts(dur)},P,,0,0,0,,{{\\pos(950,250)}}PART {part_no}\n"
ass += f"Dialogue: 2,{ts(0)},{ts(3)},T,,0,0,0,,{{\\pos(540,300)\\fad(200,600)}}MYSTERY FACT\\N{wrap(title,18)}\n"
for i, sc in enumerate(scenes):
    st = starts[i]
    en = starts[i+1] if i+1 < len(scenes) else dur
    ass += f"Dialogue: 1,{ts(st)},{ts(en)},S,,0,0,0,,{{\\pos(540,1180)}}{wrap(sc['text'],17)}\n"
if has_next:
    ass += f"Dialogue: 3,{ts(max(0,dur-3.5))},{ts(dur)},H,,0,0,0,,{{\\pos(540,780)}}PART {part_no+1} ?\\NCOMMENT KARO\n"
open("subs.ass","w",encoding="utf-8").write(ass)

inputs = []
for i in range(len(scenes)):
    inputs += ["-i", f"clip{i}.mp4"]
n = len(scenes)
filters = ["".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0,ass=subs.ass:fontsdir=.[vout]",
           f"[{n}:a]volume=1.0[voice]",
           f"[{n+1}:a]lowpass=f=300,volume=0.10[drone]",
           f"[{n+2}:a]lowpass=f=500,volume=0.05[noise]",
           f"[{n+3}:a]volume=0.35,afade=t=out:st=0.1:d=1.2[boom]",
           "[voice][drone][noise][boom]amix=inputs=4:duration=first:dropout_transition=0[aout]"]
subprocess.run(["ffmpeg","-y"]+inputs+["-i","voice.mp3",
    "-f","lavfi","-t",str(dur+1),"-i","sine=frequency=55:sample_rate=44100",
    "-f","lavfi","-t",str(dur+1),"-i","anoisesrc=color=pink:amplitude=0.5",
    "-f","lavfi","-t","1.5","-i","sine=frequency=42:sample_rate=44100",
    "-filter_complex",";".join(filters),"-map","[vout]","-map","[aout]",
    "-c:v","libx264","-preset","veryfast","-c:a","aac","-b:a","192k","-pix_fmt","yuv420p","-shortest","reel.mp4"], check=True)
subprocess.run(["ffmpeg","-y","-i","reel.mp4","-frames:v","1","cover.jpg"], check=False)
print("reel.mp4 ban gaya")
open("caption.txt","w",encoding="utf-8").write(data.get("caption", title))

post_ho_gayi = False
try:
    if not IG_TOKEN or not IG_ID:
        print("IG_TOKEN ya IG_ID secret nahi mila, post nahi hui")
    else:
        print("Instagram post shuru, ID ke aakhri 4 ank:", IG_ID[-4:])
        r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media",
            data={"media_type": "REELS", "upload_type": "resumable", "caption": data.get("caption", title), "access_token": IG_TOKEN}, timeout=60)
        print("Step 1 container jawab:", r.status_code, r.text[:500])
        cj = r.json(); creation_id = cj.get("id"); upload_uri = cj.get("uri")
        if creation_id and upload_uri:
            video_bytes = open("reel.mp4","rb").read()
            print("Step 2 video bhej raha hu, MB:", round(len(video_bytes)/1000000,2))
            up = requests.post(upload_uri, timeout=300,
                headers={"Authorization": f"OAuth {IG_TOKEN}", "offset": "0", "file_size": str(len(video_bytes))}, data=video_bytes)
            print("Step 2 upload jawab:", up.status_code, up.text[:500])
            for i in range(30):
                time.sleep(10)
                s = requests.get(f"https://graph.facebook.com/v21.0/{creation_id}",
                    params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30).json()
                print("Step 3 Instagram taiyaari:", s)
                if s.get("status_code") == "FINISHED":
                    p = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
                        data={"creation_id": creation_id, "access_token": IG_TOKEN}, timeout=60)
                    print("INSTAGRAM POST HO GAYI:", p.status_code, p.text[:500])
                    if p.status_code == 200:
                        post_ho_gayi = True
                    break
                if s.get("status_code") == "ERROR":
                    print("Instagram ne mana kar diya"); break
        else:
            print("Container nahi bana, Step 1 wala jawab dekho")
except Exception as e: print("POST ERROR:", e)

if not post_ho_gayi:
    print(f"POST NAHI HUI, isliye PART {part_no} par BAN GAYA nahi likha")
    print("Series purani hi rahegi, agla run yahi PART dobara banayega")
else:
    parts_done = [p for p in parts_done if p.get("part") != part_no]
    parts_done.append({"part": part_no, "script": fact, "time": NOW})
    parts_done.sort(key=lambda p: p["part"])
    new_state = {"topic": final_topic if has_next else "", "part": part_no, "has_next": has_next,
                 "covered": (covered + " " + data.get("covered",""))[-1500:] if has_next else "",
                 "parts": parts_done if has_next else [],
                 "script_parts": script_parts if has_next else {},
                 "detail_parts": detail_parts if has_next else {}}
    body = heading(final_topic) + "\n"
    for p in parts_done:
        body += f"\nPART {p['part']}  [BAN GAYA - {p['time']}]\n" + "-"*36 + "\n" + p["script"] + "\n\n\n"
    if has_next:
        body += f"\nPART {part_no+1}  [ABHI BANNA HAI]\n" + "-"*36 + "\n\n\n"
    body += "\nSTATE::" + json.dumps(new_state, ensure_ascii=False) + "\n"
    write_file(ONGOING_F, "series.txt", series_fid, body)
    if not has_next:
        note = heading(final_topic)
        note += f"   {part_no} Part poore ho gaye\n   Aakhri reel: {NOW}\n" + "-"*36 + "\n"
        for p in parts_done:
            note += f"\nPART {p['part']}  [{p['time']}]\n" + p["script"] + "\n\n\n"
        write_file(HO_F, "ho_gaya_topics.txt", ho_fid, (ho_text.rstrip() + "\n\n\n" + note) if ho_text.strip() else note)
print("HO GAYA")
