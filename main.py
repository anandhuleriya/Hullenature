print("VERSION 44 SAB KUCH + DRIVE FOLDER + CINEMATIC 3D PHOTO")
import os, json, io, re, subprocess, asyncio, time, base64, hashlib
from datetime import datetime, timezone, timedelta
import requests
from PIL import Image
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
print("Cloudflare secret mila:", bool(CF_ACCOUNT_ID and CF_TOKEN))
print("Instagram secret mila:", bool(IG_TOKEN and IG_ID))
IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(IST).strftime("%d %b, %I:%M %p")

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

def find_in(parent, name):
    if not svc or not parent: return None
    try:
        q = f"name='{name}' and '{parent}' in parents and trashed=false"
        files = svc.files().list(q=q, fields="files(id,name,mimeType)").execute().get("files", [])
        return files[0]["id"] if files else None
    except Exception: return None

def folder_id(name):
    fid = find_in(DRIVE_FOLDER_ID, name)
    if fid: return fid
    try:
        return svc.files().create(body={"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [DRIVE_FOLDER_ID]}, fields="id").execute()["id"]
    except Exception as e:
        print("FOLDER ERROR", name, e); return None

def read_file(parent, name):
    fid = find_in(parent, name)
    if not fid:
        print(name, "nahi mili"); return "", None
    try:
        from googleapiclient.http import MediaIoBaseDownload
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, svc.files().get_media(fileId=fid))
        done = False
        while not done: _, done = dl.next_chunk()
        return buf.getvalue().decode("utf-8", "ignore"), fid
    except Exception as e:
        print("READ ERROR", name, e); return "", fid

def write_file(parent, name, fid, text):
    if not svc: return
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

TOPICS_F = folder_id("topics")
ONGOING_F = folder_id("ongoing")
HO_F = folder_id("ho_gaya")
print("Folder mile:", bool(TOPICS_F), bool(ONGOING_F), bool(HO_F))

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
        r = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","list":"search","srsearch":q,"format":"json","srlimit":3}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
        qwords = [w.lower() for w in q.split() if len(w) > 3]
        for h in r.json().get("query",{}).get("search",[]):
            if qwords and not any(w in h["title"].lower() for w in qwords): continue
            r2 = requests.get("https://en.wikipedia.org/w/api.php", params={"action":"query","prop":"extracts","explaintext":1,"titles":h["title"],"format":"json"}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
            for pg in r2.json().get("query",{}).get("pages",{}).values():
                out += pg.get("extract","")[:4000] + "\n"
            if out: break
    except Exception as e: print("SEARCH ERROR", e)
    print("SEARCH se mila:", len(out), "akshar")
    return out[:7000]

def heading(title):
    return "="*36 + "\n   " + title.upper() + "\n" + "="*36 + "\n"

# ---- purani jaankari padho ----
topics_text, topics_fid = read_file(TOPICS_F, "topics.txt")
series_text, series_fid = read_file(ONGOING_F, "series.txt")
ho_text, ho_fid = read_file(HO_F, "ho_gaya_topics.txt")
done_topics = [x.strip() for x in ho_text.splitlines() if x.strip() and not x.startswith(("=","-")) and "Part poore" not in x and "Aakhri reel" not in x]
topic_list = [x.strip() for x in topics_text.splitlines() if x.strip()]

state = {}
for line in series_text.splitlines():
    if line.startswith("STATE::"):
        try: state = json.loads(line[7:])
        except Exception: state = {}

topic = ""; part_no = 1; covered = ""; parts_done = []
if state.get("topic") and state.get("has_next"):
    topic = state["topic"]; part_no = int(state.get("part",1)) + 1
    covered = state.get("covered",""); parts_done = state.get("parts",[])
    print("SERIES chal rahi hai, PART", part_no, topic)
if part_no > 5:
    topic = ""; part_no = 1; covered = ""; parts_done = []

# ---- topic kam hon to khud bhar do ----
if not topic and len(topic_list) < 3:
    print("Topic kam hain, naye dhund raha hu...")
    data_t = parse_json(gemini(f"""Sirf JSON do: {{"topics":["topic 1","topic 2"]}}
15 naye mystery nature topic do, English me chhota naam. Sirf ajeeb janwar, samundar ki gehrai, jungle, pahad, gufa, jheel, registan, aasmaan, purani jagah.
Film, cricket, politics, celebrity bilkul nahi.
Ye topic pehle ho chuke hain, ye mat do: {done_topics + topic_list}"""))
    for t in data_t.get("topics", []):
        if t.strip() and t.strip() not in topic_list:
            topic_list.append(t.strip())
    write_file(TOPICS_F, "topics.txt", topics_fid, "\n\n\n".join(topic_list) + "\n")
    print("Naye topic likh diye, kul:", len(topic_list))

if not topic:
    topic = topic_list[0] if topic_list else ""
    if topic:
        topic_list = topic_list[1:]
        write_file(TOPICS_F, "topics.txt", topics_fid, "\n\n\n".join(topic_list) + "\n")
print("TOPIC:", topic, "PART NO:", part_no)

search_text = wiki_search(topic) if topic else ""
finish_line = "YE AAKHRI PART 5 HAI. Poori story yahi finish karo, poora jawab do, has_next false rakho." if part_no >= 5 else f"Story Part 5 me finish hogi. Is part ka jawab mat do, aakhir me aisa sawal chhodo ki log Part {part_no+1} mangein. has_next true rakho."

scene_fmt = ",".join('{"text":"Hinglish me","text_hi":"Devanagari me","image_prompt":"deep detail English photo prompt"}' for _ in range(9))
prompt = f"""Tum ek Hindi mystery facts reel writer ho. text Hinglish Roman me, text_hi me wahi baat Devanagari Hindi me.
Topic: {topic}
Ye PART {part_no} hai. {finish_line}
Pichle part me bataya ja chuka hai, mat dohrana: {covered if covered else "kuch nahi"}
Search se mili asli jaankari, script isi par rakho:
{search_text if search_text else "(search me kuch nahi mila, pakki jaankari use karo)"}
Sirf JSON do:
{{"topic":"topic ka naam","title":"4-6 shabd ka shocking title Hinglish me","scenes":[{scene_fmt}],"has_next":true,"covered":"is part ka 2 line summary","caption":"caption 5-7 hashtag ke sath"}}
Kul 9 scenes. Pehla scene sirf 6-8 shabd ka SHOCKING SAWAL ho. Intro bilkul nahi, seedha sawal, naam ya number ke sath.
Baaki 8 scene 9-11 shabd ke hon. Kul 80-90 shabd.
Har scene chhoti-chhoti line me likho. Beech me ... lagao taaki voice ruk ke bole, jaise: Raat ke do baje the... aur aasmaan me... ek ajeeb roshni dikhi. text_hi me bhi ... waisa hi rakho.
Dusra scene re-hook se shuru ho: Lekin asli baat ab hai...
Har scene me ek pakki baat, naam saal ya number ke sath. Filler bilkul nahi.
Aakhri scene jawab mat do. Aisa suspense sawal chhodo ki log Part {part_no+1} mangein, aur aakhir me bolo: Part {part_no+1} ke liye comment karo.
text_hi me number Hindi shabdon me, English shabd bhi Hindi me jaise वीडियो, कमेंट.
IMAGE PROMPT sabse important hai. Har scene ki image_prompt deep detail me English me 40-60 shabd ki likho. Usme ye sab ho:
jagah kaisi hai, kya dikh raha hai, aage kya hai peeche kya hai, roshni kaisi hai, rang kaun se hain, mahaul kaisa hai, camera kaha se dekh raha hai (close-up ya door se ya upar se).
Har scene ki photo bilkul alag ho: alag jagah, alag nazara, kabhi close-up kabhi door se.
Photo me wahi dikhe jo us scene me bola ja raha hai. Photo me koi text, koi insaan ka chehra mat rakho.
Jhoothi baat mat banao."""
data = parse_json(gemini(prompt))
title = data.get("title", "Mystery Fact")
scenes = [x for x in data.get("scenes", []) if x.get("text")][:9]
fact = " ".join(x["text"] for x in scenes)
fact_voice = " ".join(x.get("text_hi") or x["text"] for x in scenes)
print("VOICE SCRIPT:", fact_voice)
for i, sc in enumerate(scenes, 1):
    print(f"PHOTO PROMPT {i}:", sc.get("image_prompt",""))
final_topic = topic or data.get("topic") or title
has_next = bool(data.get("has_next")) and part_no < 5
print("TITLE:", title, "SCENES:", len(scenes), "PART", part_no, "AGLA:", has_next)

W, H = 1080, 1920
used_hashes = set()
def fresh(img):
    if img is None: return None
    h = hashlib.md5(img.convert("L").resize((16,16)).tobytes()).hexdigest()
    if h in used_hashes: return None
    used_hashes.add(h); return img

PHOTO_STYLE = (", cinematic 3D render, ultra detailed, deep depth, volumetric light, "
               "dramatic fog, rich colors, sharp focus, movie still, vertical portrait, "
               "no text, no watermark, no human face")

def cloudflare_photo(prompt_text, seed):
    if not CF_ACCOUNT_ID or not CF_TOKEN: return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    for try_no in range(3):
        try:
            r = requests.post(url, timeout=120, headers={"Authorization": f"Bearer {CF_TOKEN}", "Content-Type": "application/json"},
                json={"prompt": prompt_text + PHOTO_STYLE + f", variation {seed + try_no}", "steps": 8})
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
    try:
        r = requests.get("https://commons.wikimedia.org/w/api.php", params={"action":"query","generator":"search","gsrsearch":words+" filetype:bitmap","gsrnamespace":6,"gsrlimit":15,"prop":"imageinfo","iiprop":"url|size|mime","iiurlwidth":900,"format":"json"}, timeout=30, headers={"User-Agent":"mystery-reel/1.0"})
        for pg in r.json().get("query",{}).get("pages",{}).values():
            ii = (pg.get("imageinfo") or [{}])[0]
            if ii.get("mime") not in ("image/jpeg","image/png"): continue
            if ii.get("width",0) < 600 or ii.get("height",0) < 600: continue
            ir = requests.get(ii.get("thumburl") or ii.get("url"), timeout=60, headers={"User-Agent":"mystery-reel/1.0"})
            if ir.status_code == 200 and len(ir.content) > 30000:
                img = fresh(Image.open(io.BytesIO(ir.content)).convert("RGB"))
                if img:
                    print("asli photo Commons se"); return img
    except Exception as e: print("commons fail", e)
    return None

last_photo = None
for idx, sc in enumerate(scenes):
    print("Photo", idx+1, "bana raha hu...")
    photo = cloudflare_photo(sc.get("image_prompt","mysterious nature place"), idx*7+3)
    if photo is None:
        photo = commons_photo((final_topic + " " + " ".join(sc.get("image_prompt","").split()[:3])).strip())
    if photo is None:
        photo = last_photo.copy() if last_photo else None
    if photo is None: raise SystemExit("PHOTO NAHI MILI")
    last_photo = photo.copy()
    photo = photo.crop((0,0,photo.width,int(photo.height*0.92)))
    scale = max(W/photo.width, H/photo.height)
    photo = photo.resize((int(photo.width*scale)+1, int(photo.height*scale)+1))
    x = (photo.width-W)//2; y0 = (photo.height-H)//2
    bg = photo.crop((x,y0,x+W,y0+H))
    shade = Image.new("L",(1,H))
    for i in range(H):
        top = max(0,200-i//3) if i<700 else 0
        bot = max(0,(i-1150)//3) if i>1150 else 0
        shade.putpixel((0,i), min(215, max(top,bot)))
    bg = Image.composite(Image.new("RGB",(W,H),(0,0,0)), bg, shade.resize((W,H)))
    bg.save(f"frame{idx}.png")

word_times = []
async def make_voice():
    import edge_tts
    for voice, pitch in [("hi-IN-MadhurNeural","-12Hz"), ("hi-IN-MadhurNeural","-12Hz"), ("hi-IN-SwaraNeural","-18Hz")]:
        try:
            print("Voice try:", voice); word_times.clear()
            if os.path.exists("voice.mp3"): os.remove("voice.mp3")
            comm = edge_tts.Communicate(fact_voice, voice, pitch=pitch, rate="-8%")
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
def ts(v): return f"{int(v//3600)}:{int(v%3600//60):02d}:{v%60:05.2f}"
ass = "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\nStyle: P,Noto Sans Devanagari,52,&H00FF00FF,&H00000000,&H96000000,1,4,1,9,40,40,60\nStyle: T,Noto Sans Devanagari,58,&H0000FFFF,&H00000000,&H96000000,1,5,2,8,60,60,70\nStyle: H,Noto Sans Devanagari,84,&H0000FFFF,&H00000000,&H96000000,1,6,2,5,70,70,0\nStyle: S,Noto Sans Devanagari,88,&H0000FFFF,&H00000000,&H96000000,1,7,2,2,70,70,480\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
ass += f"Dialogue: 1,{ts(0)},{ts(dur)},P,,0,0,0,,PART {part_no}\n"
ass += f"Dialogue: 1,{ts(0)},{ts(dur)},T,,0,0,0,,MYSTERY FACT\\N{title}\n"
if has_next:
    ass += f"Dialogue: 1,{ts(max(0,dur-4))},{ts(dur)},H,,0,0,0,,PART {part_no+1} ?\\NCOMMENT KARO\n"
if word_times:
    for i in range(0, len(word_times), 3):
        grp = word_times[i:i+3]
        st = grp[0][0]; en = grp[-1][0] + grp[-1][1] + 0.12
        txt = " ".join(g[2] for g in grp)
        ass += f"Dialogue: 0,{ts(st)},{ts(en)},S,,0,0,0,,{txt}\n"
else:
    words = fact_voice.replace("..."," ").split()
    per = dur / max(1, len(words))
    for i in range(0, len(words), 3):
        grp = words[i:i+3]
        ass += f"Dialogue: 0,{ts(i*per)},{ts((i+len(grp))*per)},S,,0,0,0,,{' '.join(grp)}\n"
open("subs.ass","w",encoding="utf-8").write(ass)
inputs = []; filters = []
for i in range(len(scenes)):
    seg = (starts[i+1] if i+1 < len(scenes) else dur) - starts[i]
    inputs += ["-loop","1","-t",str(seg+0.5),"-i",f"frame{i}.png"]
    zoom = "min(1+0.0022*on,1.25)" if i % 2 == 0 else "max(1.25-0.0022*on,1.0)"
    pan = "iw/2-(iw/zoom/2)+on*1.2" if i % 3 == 0 else "iw/2-(iw/zoom/2)-on*1.2"
    filters.append(f"[{i}:v]scale=1620:2880,zoompan=z='{zoom}':x='{pan}':y='ih/2-(ih/zoom/2)':d={int(seg*30)+15}:s=1080x1920:fps=30,trim=duration={seg},setpts=PTS-STARTPTS,fade=t=in:st=0:d=0.15[v{i}]")
filters.append("".join(f"[v{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=1:a=0,ass=subs.ass:fontsdir=.[vout]")
n = len(scenes)
filters.append(f"[{n}:a]volume=1.0[voice]")
filters.append(f"[{n+1}:a]lowpass=f=300,volume=0.10[drone]")
filters.append(f"[{n+2}:a]lowpass=f=500,volume=0.05[noise]")
filters.append(f"[{n+3}:a]volume=0.35,afade=t=out:st=0.1:d=1.2[boom]")
filters.append("[voice][drone][noise][boom]amix=inputs=4:duration=first:dropout_transition=0[aout]")
subprocess.run(["ffmpeg","-y"]+inputs+["-i","voice.mp3",
    "-f","lavfi","-t",str(dur+1),"-i","sine=frequency=55:sample_rate=44100",
    "-f","lavfi","-t",str(dur+1),"-i","anoisesrc=color=pink:amplitude=0.5",
    "-f","lavfi","-t","1.5","-i","sine=frequency=42:sample_rate=44100",
    "-filter_complex",";".join(filters),"-map","[vout]","-map","[aout]",
    "-c:v","libx264","-preset","veryfast","-c:a","aac","-b:a","192k","-pix_fmt","yuv420p","-shortest","reel.mp4"], check=True)
subprocess.run(["ffmpeg","-y","-i","reel.mp4","-frames:v","1","cover.jpg"], check=False)
print("reel.mp4 ban gaya")
open("caption.txt","w",encoding="utf-8").write(data.get("caption", title))

# ---- Drive me detail likho ----
parts_done = [p for p in parts_done if p.get("part") != part_no]
parts_done.append({"part": part_no, "script": fact, "time": NOW})
parts_done.sort(key=lambda p: p["part"])
new_state = {"topic": final_topic if has_next else "", "part": part_no, "has_next": has_next,
             "covered": (covered + " " + data.get("covered",""))[-1500:] if has_next else "",
             "parts": parts_done if has_next else []}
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

# ---- Instagram post ----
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
                    print("INSTAGRAM POST HO GAYI:", p.status_code, p.text[:500]); break
                if s.get("status_code") == "ERROR":
                    print("Instagram ne mana kar diya"); break
        else:
            print("Container nahi bana, Step 1 wala jawab dekho")
except Exception as e: print("POST ERROR:", e)
print("HO GAYA")
