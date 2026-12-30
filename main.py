print("VERSION 42 SEEDHA 【entity-INSTAGRAM¦canonical_name=Instagram】 UPLOAD + VOICE HINDI FIX")
import os, json, io, re, subprocess, urllib.parse, asyncio, time, base64, hashlib
import requests
from PIL import Image, ImageDraw, ImageFont
try:
    fr = requests.get("https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf", timeout=60)
    open("NotoSansDevanagari.ttf","wb").write(fr.content)
    print("Hindi font aa gaya", len(fr.content))
except Exception as e:
    print("font fail", e)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
DRIVE_FOLDER_ID = os.environ.get("DRIVE_FOLDER_ID", "").strip()
GOOGLE_DRIVE_JSON = os.environ.get("GOOGLE_DRIVE_JSON", "").strip()
CF_ACCOUNT_ID = os.environ.get("CF_ACCOUNT_ID", "").strip()
CF_TOKEN = os.environ.get("CF_TOKEN", "").strip()
IG_TOKEN = os.environ.get("IG_TOKEN", "").strip()
IG_ID = os.environ.get("IG_ID", "").strip()
print("Cloudflare secret mila:", bool(CF_ACCOUNT_ID and CF_TOKEN))
print("【entity-Instagram¦canonical_name=Instagram】 secret mila:", bool(IG_TOKEN and IG_ID))
print("IG_ID ke aakhri 4 ank:", IG_ID[-4:] if IG_ID else "khali")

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

def drive_write(svc, name, fid, text):
    if not svc: return
    try:
        from googleapiclient.http import MediaIoBaseUpload
        media = MediaIoBaseUpload(io.BytesIO(text.encode()), mimetype="text/plain")
        if fid:
            svc.files().update(fileId=fid, media_body=media).execute()
        else:
            svc.files().create(body={"name": name, "parents": [DRIVE_FOLDER_ID]}, media_body=media).execute()
        print(name, "likh diya")
    except Exception as e:
        print("DRIVE WRITE ERROR:", e)
def wiki_search(q):
    out = ""
    try:
        r = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","list":"search","srsearch":q,"format":"json","srlimit":3}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
        qwords = [w.lower() for w in q.split() if len(w) > 3]
        for h in r.json().get("query",{}).get("search",[]):
            if qwords and not any(w in h["title"].lower() for w in qwords):
                print("search page chhoda (topic se mel nahi):", h["title"]); continue
            r2 = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","prop":"extracts","explaintext":1,"titles":h["title"],"format":"json"}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
            for pg in r2.json().get("query",{}).get("pages",{}).values():
                out += pg.get("extract","")[:4000] + "\n"
            if out: break
    except Exception as e:
        print("SEARCH ERROR", e)
    print("SEARCH se mila:", len(out), "akshar")
    return out[:7000]
def drive_find(svc, name, parent):
    if not svc: return None
    try:
        q = f"name='{name}' and '{parent}' in parents and trashed=false"
        files = svc.files().list(q=q, fields="files(id,name,mimeType)").execute().get("files", [])
        return files[0]["id"] if files else None
    except Exception as e:
        print("DRIVE FIND ERROR", e); return None
def drive_folder(svc, name, parent):
    fid = drive_find(svc, name, parent)
    if fid: return fid
    try:
        f = svc.files().create(body={"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]}, fields="id").execute()
        print("folder banaya:", name); return f["id"]
    except Exception as e:
        print("FOLDER ERROR", e); return None
def drive_create_file(svc, name, parent, text):
    if drive_find(svc, name, parent): return
    try:
        from googleapiclient.http import MediaIoBaseUpload
        svc.files().create(body={"name": name, "parents": [parent]}, media_body=MediaIoBaseUpload(io.BytesIO(text.encode()), mimetype="text/plain")).execute()
        print("file banayi:", name)
    except Exception as e:
        print("FILE ERROR", e)
def drive_move(svc, name, from_parent, to_parent):
    fid = drive_find(svc, name, from_parent)
    if not fid or not to_parent: return
    try:
        svc.files().update(fileId=fid, addParents=to_parent, removeParents=from_parent).execute()
        print(name, "ho_gaya me move ho gayi")
    except Exception as e:
        print("MOVE ERROR", e)
def drive_list(svc, parent):
    if not svc or not parent: return []
    try:
        q = f"'{parent}' in parents and trashed=false"
        return svc.files().list(q=q, fields="files(id,name,mimeType)", orderBy="name").execute().get("files", [])
    except Exception as e:
        print("LIST ERROR", e); return []
def drive_read_id(svc, fid):
    try:
        from googleapiclient.http import MediaIoBaseDownload
        buf = io.BytesIO(); dl = MediaIoBaseDownload(buf, svc.files().get_media(fileId=fid))
        done = False
        while not done: _, done = dl.next_chunk()
        return buf.getvalue().decode("utf-8","ignore")
    except Exception as e:
        print("READ ID ERROR", e); return ""
svc = drive_service()
for _fn in ["topics", "ongoing", "ho_gaya"]:
    drive_folder(svc, _fn, DRIVE_FOLDER_ID)
print("FOLDER BAN GAYE: topics, ongoing, ho_gaya")
topics_text, topics_id = drive_read(svc, "topics.txt")
done_text, done_id = drive_read(svc, "ho_gaya_topics.txt")
done = {x.strip().lower() for x in done_text.splitlines() if x.strip()}
topics = [x.strip() for x in topics_text.splitlines() if x.strip() and x.strip().lower() not in done]
topic = topics[0] if topics else ""
print("TOPIC:", topic if topic else "AUTO (Drive khali ya sab ho gaya)")
series_text, series_id = drive_read(svc, "series.txt")
part_no = 1; covered = ""
try:
    st = json.loads(series_text) if series_text.strip() else {}
except Exception:
    st = {}
if st.get("topic") and st.get("has_next"):
    topic = st["topic"]; part_no = int(st.get("part",1))+1; covered = st.get("covered","")
    print("SERIES chal rahi hai, PART", part_no, topic)
if part_no > 5:
    print("Part 5 se upar gaya, naya topic Part 1 se shuru")
    part_no = 1; topic = ""; covered = ""
print("PART NO:", part_no)
manual_outline = ""
try:
    topics_folder_id = drive_folder(svc, "topics", DRIVE_FOLDER_ID)
    ongoing_folder_id = drive_folder(svc, "ongoing", DRIVE_FOLDER_ID)
    ho_folder_id = drive_folder(svc, "ho_gaya", DRIVE_FOLDER_ID)
    manual_folders = [f for f in drive_list(svc, ongoing_folder_id) if f["mimeType"].endswith("folder")]
    if not manual_folders:
        manual_folders = [f for f in drive_list(svc, topics_folder_id) if f["mimeType"].endswith("folder")]
        if manual_folders:
            drive_move(svc, manual_folders[0]["name"], topics_folder_id, ongoing_folder_id)
            print(manual_folders[0]["name"], "topics se ongoing me gaya (tumhara dala folder)")
    if manual_folders:
        mf = manual_folders[0]
        part_files = [f for f in drive_list(svc, mf["id"]) if f["name"].lower().startswith("part")]
        def part_num(f):
            m = re.search(r"part(\d+)", f["name"].lower())
            return int(m.group(1)) if m else 99
        part_files = [f for f in part_files if part_num(f) <= 5]
        part_files.sort(key=part_num)
        if part_files:
            topic = mf["name"]
            part_no = part_num(part_files[0])
            manual_outline = drive_read_id(svc, part_files[0]["id"])
            print("TUMHARI FILE mili:", topic, part_files[0]["name"], "PART", part_no, len(manual_outline), "akshar")
        else:
            print("Folder me Part 5 se upar ki file hai, folder ho_gaya me bhej raha hu")
            drive_move(svc, mf["name"], ongoing_folder_id, ho_folder_id)
            topic = ""; part_no = 1; covered = ""
except Exception as e:
    print("MANUAL FOLDER ERROR", e)
search_text = wiki_search(topic) if topic else ""
finish_line = "YE AAKHRI PART 5 HAI. Poori story yahi finish karo, poora jawab do, has_next false rakho, next part ki baat bilkul mat karo." if part_no >= 5 else f"Agar detail bachi hai to has_next true rakho aur aakhir me bolo asli rahasya Part {part_no+1} me khulega. Story Part 5 me finish honi hai, us hisaab se baat baanto."

# ---------- Gemini ----------
prompt = f"""Tum ek Hindi mystery facts reel writer ho. text Hinglish Roman me likho, jaise: Samundar ki sabse gehri jagah. text_hi me wahi baat Devanagari Hindi me likho.
Topic: {topic if topic else "khud ek naya topic chuno sirf mystery aur nature se, jaise ajeeb janwar, samundar ki gehrai, jungle, pahad, gufa, jheel, registan, aasmaan, purani jagah. Film, cricket, politics, celebrity wala topic bilkul mat chuno"}
Ye is topic ka PART {part_no} hai.
{finish_line}
Pichle part me ye bataya ja chuka hai, ye mat dohrana: {covered if covered else "kuch nahi, ye pehla part hai"}
{("Tumne is part ke liye ye likh ke diya hai, script isi par banao: " + manual_outline) if manual_outline else ""}
Neeche search se mili asli jaankari hai, script isi par based rakho, isse bahar ki baat mat banao:
{search_text if search_text else "(search me kuch nahi mila, apni pakki jaankari use karo)"}
Sirf JSON do, aur kuch nahi. Format:
{{"topic":"topic ka naam","title":"chhota title max 6 shabd Hinglish Roman me","hook":"pehli 3 second wali hook line 8-10 shabd Hinglish Roman me","scenes":[{{"text":"19-21 shabd Hinglish Roman me","text_hi":"wahi baat Devanagari Hindi me","image_prompt":"realistic photo description in English, no text, different scene"}},{{"text":"dusra hissa Hinglish me","text_hi":"dusra hissa Devanagari me","image_prompt":"..."}},{{"text":"teesra hissa Hinglish me","text_hi":"teesra hissa Devanagari me","image_prompt":"..."}},{{"text":"chautha hissa Hinglish me","text_hi":"chautha hissa Devanagari me","image_prompt":"..."}},{{"text":"aakhri hissa Hinglish me","text_hi":"aakhri hissa Devanagari me","image_prompt":"..."}}],"has_next":true,"next_hook":"agar detail bachi hai to Part {part_no+1} ke liye hook line, warna khali","covered":"is part me jo bataya uska 2 line summary","outlines":["Part 1 me kya hai","Part 2 me kya hoga","Part 3 me kya hoga","Part 4 me kya hoga","Part 5 me story finish"],"caption":"Hindi caption hashtags ke sath"}}
Total 5 scenes, kul 95-100 shabd, 50 second se zyada bilkul nahi. Har scene ki image_prompt dusre se bilkul alag ho, alag jagah, alag nazara.
text_hi me wahi scene Devanagari me likho, jaise: एक ऐसी जगह जहाँ रात को आसमान में लाल रोशनी दिखती है। Number bhi Hindi shabdon me likho, ank mat likho. English shabd text_hi me mat likho, use bhi Hindi me likho jaise वीडियो, कमेंट.
Pehla scene hook se shuru ho, 0-2 second me zor-daar shocking sawal wali line, intro bilkul nahi. Number ya naam hook me zaroor ho.
Title 4-6 shabd ka ho, bada aur shocking.
Dusra scene re-hook se shuru ho, jaise "Lekin asli baat ab hai..."
Aakhri line pehli hook line se judi ho, taaki reel loop me fir se shuru lage.
Aakhri scene ke aakhir me bolo: {"comment karo, dost ko bhejo aur save kar lo" if part_no >= 5 else "Next part ke liye comment karo, dost ko bhejo aur save kar lo"}.
Caption me 5-7 hashtag hon, pehli line shocking ho.
Har scene me ek pakki baat ho, naam, saal ya number ke sath. Filler bilkul mat likho. Sirf topic ki baat karo.
outlines me zyada se zyada 5 part hon, Part 5 me story finish ho.
Agar baat shareer ke andar ki hai to image_prompt me "anatomy diagram, cross section, inside view, medical illustration" likho.
Number Hindi shabdon me likho, ank mat likho. English number bilkul mat likho.
Jhoothi baat mat banao."""
text = ""
last_error = ""
MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash-lite", "gemini-3.8-flash", "gemini-flash-lite-latest"]
for round_no in range(3):
    if text:
        break
    if round_no:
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
            last_error = str(r); print("GEMINI JAWAB:", r)
        except Exception as e:
            last_error = str(e); print("GEMINI ERROR:", model, e)
if not text:
    raise SystemExit("Gemini ne jawab nahi diya. Upar GEMINI JAWAB dekho. " + last_error[:500])

clean = re.sub(r"```json|```", "", text).strip()
try:
    data = json.loads(clean[clean.find("{"):clean.rfind("}")+1])
except Exception:
    data = {"topic": topic or "Mystery", "title": "Mystery Fact", "fact": clean[:350], "image_prompt": "mysterious realistic place", "caption": clean[:200]}
title = data.get("title", "Mystery Fact")
hook = data.get("hook", title)
scenes = data.get("scenes") or [{"text": data.get("fact",""), "text_hi": data.get("fact",""), "image_prompt": data.get("image_prompt","mysterious realistic place")}]
scenes = [x for x in scenes if x.get("text")][:5]
fact = " ".join(x["text"] for x in scenes)
fact_voice = " ".join(x.get("text_hi") or x["text"] for x in scenes)
print("VOICE SCRIPT:", fact_voice)
final_topic = topic or data.get("topic") or title
has_next = bool(data.get("has_next")) and part_no < 5
next_hook = data.get("next_hook","")
print("TITLE:", title); print("HOOK:", hook); print("SCENES:", len(scenes), "PART", part_no, "AGLA PART:", has_next)
W, H = 1080, 1920
used_hashes = set()
def photo_hash(img):
    return hashlib.md5(img.convert("L").resize((16,16)).tobytes()).hexdigest()
def fresh(img):
    if img is None: return None
    h = photo_hash(img)
    if h in used_hashes:
        print("ye photo pehle use ho chuki hai, chhod di")
        return None
    used_hashes.add(h)
    return img
def commons_photo(words, seed=0):
    try:
        r = requests.get("https://commons.wikimedia.org/w/api.php", params={"action":"query","generator":"search","gsrsearch":words+" filetype:bitmap","gsrnamespace":6,"gsrlimit":15,"prop":"imageinfo","iiprop":"url|size|mime","iiurlwidth":900,"format":"json"}, timeout=30, headers={"User-Agent":"mystery-reel/1.0"})
        cands = []
        for pg in r.json().get("query",{}).get("pages",{}).values():
            ii = (pg.get("imageinfo") or [{}])[0]
            if ii.get("mime") not in ("image/jpeg","image/png"): continue
            w,h = ii.get("width",0), ii.get("height",0)
            if w < 600 or h < 600: continue
            title_l = pg.get("title","").lower()
            if any(b in title_l for b in ["painting","icon","mural","fresco","drawing","illustration","saint","church","map","diagram","logo","stamp","coin"]): continue
            keys = [k for k in words.lower().split() if len(k) > 3]
            overlap = sum(1 for k in keys if k in title_l)
            if keys and overlap == 0: continue
            cands.append((overlap*10 + h/max(1,w), ii.get("thumburl") or ii.get("url")))
        cands.sort(reverse=True)
        cands = cands[seed % len(cands):] + cands[:seed % len(cands)] if cands else cands
        for _, url in cands[:6]:
            try:
                ir = requests.get(url, timeout=60, headers={"User-Agent":"mystery-reel/1.0"})
                if ir.status_code == 200 and len(ir.content) > 30000:
                    img = fresh(Image.open(io.BytesIO(ir.content)).convert("RGB"))
                    if img:
                        print("asli photo Commons se:", words)
                        return img
            except Exception: pass
    except Exception as e:
        print("commons fail", e)
    return None
def commons_video(words, idx):
    try:
        r = requests.get("https://commons.wikimedia.org/w/api.php", params={"action":"query","generator":"search","gsrsearch":words+" filetype:video","gsrnamespace":6,"gsrlimit":8,"prop":"imageinfo","iiprop":"url|size|mime","format":"json"}, timeout=30, headers={"User-Agent":"mystery-reel/1.0"})
        for pg in r.json().get("query",{}).get("pages",{}).values():
            ii = (pg.get("imageinfo") or [{}])[0]
            if ii.get("mime") not in ("video/mp4","video/webm"): continue
            if ii.get("size",0) > 80000000: continue
            ir = requests.get(ii["url"], timeout=180, headers={"User-Agent":"mystery-reel/1.0"})
            if ir.status_code == 200 and len(ir.content) > 100000:
                path = f"clip{idx}.mp4" if ii["mime"]=="video/mp4" else f"clip{idx}.webm"
                open(path,"wb").write(ir.content)
                print("asli video mila:", words, path)
                return path
    except Exception as e:
        print("video fail", e)
    return None
def archive_video(words, idx):
    try:
        r = requests.get("https://archive.org/advancedsearch.php", params={"q": words+" AND mediatype:movies","fl[]":"identifier","rows":5,"output":"json"}, timeout=30)
        for doc in r.json().get("response",{}).get("docs",[]):
            ident = doc.get("identifier")
            m = requests.get(f"https://archive.org/metadata/{ident}", timeout=30).json()
            for f in m.get("files",[]):
                name = f.get("name","")
                if name.lower().endswith(".mp4") and int(f.get("size",0) or 0) < 80000000:
                    ir = requests.get(f"https://archive.org/download/{ident}/{name}", timeout=180)
                    if ir.status_code == 200 and len(ir.content) > 100000:
                        path = f"clip{idx}.mp4"; open(path,"wb").write(ir.content)
                        print("asli video Archive se:", words)
                        return path
    except Exception as e:
        print("archive fail", e)
    return None
def cloudflare_photo(prompt_text, seed):
    if not CF_ACCOUNT_ID or not CF_TOKEN:
        print("Cloudflare secret nahi hai, AI photo nahi banegi")
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    for try_no in range(3):
        try:
            r = requests.post(url, timeout=120, headers={"Authorization": f"Bearer {CF_TOKEN}", "Content-Type": "application/json"},
                json={"prompt": prompt_text + f", photorealistic, cinematic, dramatic light, vertical portrait, no text, no watermark, variation {seed + try_no}", "steps": 6})
            print("Cloudflare photo try", try_no+1, r.status_code)
            if r.status_code == 200:
                if "application/json" in r.headers.get("content-type",""):
                    b64 = r.json().get("result",{}).get("image","")
                    raw = base64.b64decode(b64) if b64 else b""
                else:
                    raw = r.content
                if len(raw) > 20000:
                    img = fresh(Image.open(io.BytesIO(raw)).convert("RGB"))
                    if img:
                        print("AI photo Cloudflare se ban gayi")
                        return img
            else:
                print("Cloudflare jawab:", r.text[:300])
        except Exception as e:
            print("Cloudflare fail", e)
        time.sleep(5)
    return None
def get_photo(prompt_text, seed):
    words = (topic + " " + " ".join(prompt_text.split()[:3])).strip()
    photo = commons_photo(words, seed)
    if photo: return photo
    if topic:
        photo = commons_photo(topic, seed+2)
        if photo: return photo
    try:
        r = requests.get("https://api.openverse.org/v1/images/", params={"q": words, "page_size": 15}, timeout=30)
        results = r.json().get("results", [])
        results = results[seed % len(results):] + results[:seed % len(results)] if results else results
        for item in results:
            try:
                ir = requests.get(item["url"], timeout=60)
                if ir.status_code == 200 and len(ir.content) > 30000:
                    img = fresh(Image.open(io.BytesIO(ir.content)).convert("RGB"))
                    if img:
                        print("asli photo Openverse se:", words)
                        return img
            except Exception: pass
    except Exception as e:
        print("openverse fail", e)
    print("asli alag photo nahi mili, AI se bana raha hu")
    return cloudflare_photo(prompt_text, seed)
last_photo = None
scene_media = []
for idx,sc in enumerate(scenes):
    print("Photo/Video",idx+1,"dhund raha hu...")
    clip = commons_video((topic + " " + " ".join(sc.get("image_prompt","").split()[:3])).strip(), idx)
    if not clip:
        clip = archive_video(topic, idx)
    scene_media.append(clip)
    photo = get_photo(sc.get("image_prompt","mysterious place"), idx*7+3)
    if photo is None:
        photo = cloudflare_photo((topic or title) + " " + sc.get("image_prompt","nature mystery"), idx*13+5)
    if photo is None:
        photo = last_photo.copy() if last_photo else None
    if photo is None:
        raise SystemExit("PHOTO NAHI MILI, reel nahi banegi")
    last_photo = photo.copy()
    photo=photo.crop((0,0,photo.width,int(photo.height*0.92)))
    scale=max(W/photo.width,H/photo.height)
    photo=photo.resize((int(photo.width*scale)+1,int(photo.height*scale)+1))
    x=(photo.width-W)//2; y0=(photo.height-H)//2
    bg=photo.crop((x,y0,x+W,y0+H))
    shade=Image.new("L",(1,H))
    for i in range(H):
        top=max(0,200-i//3) if i<700 else 0
        bot=max(0,(i-1150)//3) if i>1150 else 0
        shade.putpixel((0,i),min(215,max(top,bot)))
    bg=Image.composite(Image.new("RGB",(W,H),(0,0,0)),bg,shade.resize((W,H)))
    bg.save(f"frame{idx}.png")
word_times = []
async def make_voice():
    import edge_tts
    voices = ["hi-IN-MadhurNeural", "hi-IN-MadhurNeural", "hi-IN-SwaraNeural"]
    for voice in voices:
        try:
            print("Voice try:", voice)
            word_times.clear()
            if os.path.exists("voice.mp3"):
                os.remove("voice.mp3")
            comm = edge_tts.Communicate(fact_voice, voice, pitch="-8Hz", rate="+0%")
            with open("voice.mp3","wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        word_times.append((chunk["offset"]/10000000, chunk["duration"]/10000000, chunk["text"]))
            if os.path.exists("voice.mp3") and os.path.getsize("voice.mp3") > 5000:
                print("Voice ban gayi:", voice, "shabd mile:", len(word_times))
                return
        except Exception as e:
            print("Voice fail:", voice, e)
            await asyncio.sleep(5)
    raise Exception("Teeno baar voice nahi bani")
asyncio.run(make_voice())
dur=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","voice.mp3"]))
print("REEL LAMBAI second:", dur)
total=max(1,len(fact.split())); starts=[]; t=0.0
for sc in scenes:
    starts.append(t); t+=dur*len(sc["text"].split())/total
def ts(v): return f"{int(v//3600)}:{int(v%3600//60):02d}:{v%60:05.2f}"
ass="[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\nStyle: P,Noto Sans Devanagari,44,&H00FF00FF,&H00000000,&H96000000,1,3,1,9,40,40,60\nStyle: T,Noto Sans Devanagari,50,&H0000FFFF,&H00000000,&H96000000,1,4,2,8,60,60,70\nStyle: H,Noto Sans Devanagari,68,&H0000FFFF,&H00000000,&H96000000,1,5,2,5,70,70,0\nStyle: S,Noto Sans Devanagari,70,&H00FFFFFF,&H00000000,&H96000000,1,5,2,2,80,80,520\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
ass += f"Dialogue: 1,{ts(0)},{ts(dur)},P,,0,0,0,,PART {part_no}\n"
ass += f"Dialogue: 1,{ts(0)},{ts(dur)},T,,0,0,0,,MYSTERY FACT\\N{title}\n"
if has_next:
    ass += f"Dialogue: 1,{ts(max(0,dur-5))},{ts(dur)},H,,0,0,0,,PART {part_no+1} JALD AA RAHA HAI\n"
if word_times:
    hing = fact.split()
    for i in range(0, len(word_times), 3):
        grp = word_times[i:i+3]
        st = grp[0][0]; en = grp[-1][0] + grp[-1][1] + 0.15
        txt = " ".join(hing[i:i+3]) if i < len(hing) else " ".join(g[2] for g in grp)
        ass += f"Dialogue: 0,{ts(st)},{ts(en)},S,,0,0,0,,{txt}\n"
else:
    words = fact.split(); chunks = [" ".join(words[i:i+3]) for i in range(0,len(words),3)]
    per = dur/max(1,len(chunks))
    for i,c in enumerate(chunks):
        ass += f"Dialogue: 0,{ts(i*per)},{ts((i+1)*per)},S,,0,0,0,,{c}\n"
open("subs.ass","w",encoding="utf-8").write(ass)
inputs=[]; filters=[]
for i in range(len(scenes)):
    seg=(starts[i+1] if i+1<len(scenes) else dur)-starts[i]
    if i < len(scene_media) and scene_media[i]:
        inputs+=["-stream_loop","-1","-t",str(seg+0.5),"-i",scene_media[i]]
        filters.append(f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,trim=duration={seg},setpts=PTS-STARTPTS[v{i}]")
    else:
        inputs+=["-loop","1","-t",str(seg+0.5),"-i",f"frame{i}.png"]
        filters.append(f"[{i}:v]scale=1620:2880,zoompan=z='if(eq(mod({i},2),0),min(1+0.0012*on,1.18),max(1.18-0.0012*on,1.0))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(seg*30)+15}:s=1080x1920:fps=30,trim=duration={seg},setpts=PTS-STARTPTS[v{i}]")
filters.append("".join(f"[v{i}]" for i in range(len(scenes)))+f"concat=n={len(scenes)}:v=1:a=0,ass=subs.ass:fontsdir=.[vout]")
filters.append(f"[{len(scenes)}:a]volume=1.0[voice];[{len(scenes)+1}:a]lowpass=f=400,volume=0.05[music];[voice][music]amix=inputs=2:duration=first:dropout_transition=0[aout]")
subprocess.run(["ffmpeg","-y"]+inputs+["-i","voice.mp3","-f","lavfi","-t",str(dur+1),"-i","anoisesrc=color=pink:amplitude=0.6","-filter_complex",";".join(filters),"-map","[vout]","-map","[aout]","-c:v","libx264","-preset","veryfast","-c:a","aac","-b:a","192k","-pix_fmt","yuv420p","-shortest","reel.mp4"],check=True)
subprocess.run(["ffmpeg","-y","-ss","1","-i","reel.mp4","-frames:v","1","cover.jpg"],check=False)
print("cover.jpg ban gaya")
print("reel.mp4 ban gaya")
with open("caption.txt", "w", encoding="utf-8") as f:
    f.write(data.get("caption", title))

try:
    outlines = (data.get("outlines") or [])[:5]
    topics_folder = drive_folder(svc, "topics", DRIVE_FOLDER_ID)
    ongoing_folder = drive_folder(svc, "ongoing", DRIVE_FOLDER_ID)
    if topics_folder and ongoing_folder and not drive_find(svc, final_topic, ongoing_folder):
        drive_folder(svc, final_topic, topics_folder)
        drive_move(svc, final_topic, topics_folder, ongoing_folder)
        print(final_topic, "topics se ongoing me gaya")
    topic_folder = drive_folder(svc, final_topic, ongoing_folder) if ongoing_folder else None
    ho_folder = drive_folder(svc, "ho_gaya", DRIVE_FOLDER_ID)
    ho_topic = drive_folder(svc, final_topic, ho_folder) if ho_folder else None
    if outlines and topic_folder:
        for i, ol in enumerate(outlines, 1):
            drive_create_file(svc, f"part{i}.txt", topic_folder, str(ol))
    if topic_folder and not drive_find(svc, f"part{part_no}.txt", topic_folder):
        drive_create_file(svc, f"part{part_no}.txt", topic_folder, data.get("covered",""))
    if topic_folder and ho_topic:
        drive_move(svc, f"part{part_no}.txt", topic_folder, ho_topic)
    if not has_next and ongoing_folder and ho_folder:
        drive_move(svc, final_topic, ongoing_folder, ho_folder)
        print("Story finish, poora folder ho_gaya me gaya")
except Exception as e:
    print("FOLDER STRUCTURE ERROR", e)
drive_write(svc, "series.txt", series_id, json.dumps({"topic": final_topic if has_next else "", "part": part_no, "has_next": has_next, "covered": (covered+" "+data.get("covered",""))[-1500:] if has_next else ""}, ensure_ascii=False))
if not has_next:
    drive_append(svc, "ho_gaya_topics.txt", done_id, done_text, final_topic)

# ---------- Drive me save (sirf save, post yaha se nahi) ----------
try:
    from googleapiclient.http import MediaFileUpload
    reel_name = f"{final_topic} Part {part_no}.mp4"
    svc.files().create(
        body={"name": reel_name, "parents": [DRIVE_FOLDER_ID]},
        media_body=MediaFileUpload("reel.mp4", mimetype="video/mp4", resumable=True),
        fields="id").execute()
    print("Drive me save ho gayi:", reel_name)
except Exception as e:
    print("DRIVE SAVE ERROR:", e)

# ---------- Instagram post, seedha upload ----------
try:
    if not IG_TOKEN or not IG_ID:
        print("IG_TOKEN ya IG_ID secret nahi mila, post nahi hui")
    else:
        cap = data.get("caption", title)
        print("Instagram post shuru, account ID ke aakhri 4 ank:", IG_ID[-4:])
        r = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media",
            data={"media_type": "REELS", "upload_type": "resumable", "caption": cap, "access_token": IG_TOKEN}, timeout=60)
        print("Step 1 container jawab:", r.status_code, r.text[:500])
        cj = r.json()
        creation_id = cj.get("id")
        upload_uri = cj.get("uri")
        if creation_id and upload_uri:
            video_bytes = open("reel.mp4", "rb").read()
            print("Step 2 video bhej raha hu, size MB:", round(len(video_bytes)/1000000, 2))
            up = requests.post(upload_uri, timeout=300,
                headers={"Authorization": f"OAuth {IG_TOKEN}", "offset": "0", "file_size": str(len(video_bytes))},
                data=video_bytes)
            print("Step 2 upload jawab:", up.status_code, up.text[:500])
            for i in range(30):
                time.sleep(10)
                s = requests.get(f"https://graph.facebook.com/v21.0/{creation_id}",
                    params={"fields": "status_code,status", "access_token": IG_TOKEN}, timeout=30).json()
                print("Step 3 Instagram taiyaari:", s)
                if s.get("status_code") == "FINISHED":
                    p = requests.post(f"https://graph.facebook.com/v21.0/{IG_ID}/media_publish",
                        data={"creation_id": creation_id, "access_token": IG_TOKEN}, timeout=60)
                    print("【entity-INSTAGRAM¦canonical_name=Instagram】 POST HO GAYI:", p.status_code, p.text[:500])
                    break
                if s.get("status_code") == "ERROR":
                    print("【entity-Instagram¦canonical_name=Instagram】 ne reel mana kar di, upar wala status dekho")
                    break
        else:
            print("Container nahi bana, upar Step 1 wala jawab dekho")
except Exception as e:
    print("POST ERROR:", e)
print("HO GAYA")
