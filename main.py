print("VERSION 10 PHOTO FIX")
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
    for lang in ["hi", "en"]:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", params={"action":"query","list":"search","srsearch":q,"format":"json","srlimit":2}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
            hits = r.json().get("query",{}).get("search",[])
            for h in hits:
                r2 = requests.get(f"https://{lang}.wikipedia.org/w/api.php", params={"action":"query","prop":"extracts","explaintext":1,"titles":h["title"],"format":"json"}, timeout=20, headers={"User-Agent":"mystery-reel/1.0"})
                pages = r2.json().get("query",{}).get("pages",{})
                for pg in pages.values():
                    out += pg.get("extract","")[:3500] + "\n"
            if len(out) > 800: break
        except Exception as e:
            print("SEARCH ERROR", lang, e)
    print("SEARCH se mila:", len(out), "akshar")
    return out[:7000]
svc = drive_service()
topics_text, _ = drive_read(svc, "topics.txt")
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
print("PART NO:", part_no)
search_text = wiki_search(topic) if topic else ""

# ---------- Gemini ----------
prompt = f"""Tum ek Hindi mystery facts reel writer ho.
Topic: {topic if topic else "khud ek naya mystery topic chuno, space, samundar, purani jagah, ajeeb janwar ya insaan ke shareer se"}
Ye is topic ka PART {part_no} hai.
Pichle part me ye bataya ja chuka hai, ye mat dohrana: {covered if covered else "kuch nahi, ye pehla part hai"}
Neeche search se mili asli jaankari hai, script isi par based rakho, isse bahar ki baat mat banao:
{search_text if search_text else "(search me kuch nahi mila, apni pakki jaankari use karo)"}
Sirf JSON do, aur kuch nahi. Format:
{{"topic":"topic ka naam","title":"chhota title max 6 shabd Hinglish Roman me","hook":"pehli 3 second wali hook line 8-10 shabd Hinglish Roman me","scenes":[{{"text":"28-32 shabd Hinglish Roman me","image_prompt":"realistic photo description in English, no text"}},{{"text":"dusra hissa","image_prompt":"..."}},{{"text":"teesra hissa","image_prompt":"..."}},{{"text":"chautha hissa","image_prompt":"..."}},{{"text":"aakhri hissa","image_prompt":"..."}}],"has_next":true,"next_hook":"agar detail bachi hai to Part {part_no+1} ke liye hook line, warna khali","covered":"is part me jo bataya uska 2 line summary","caption":"Hindi caption hashtags ke sath"}}
Total 5 scenes, kul 140-160 shabd, takreeban 1 minute. Pehla scene hook se shuru ho.
Agar is topic par aur detail bachi hai jo is 1 minute me nahi aayi, to has_next true rakho aur aakhri scene ke aakhir me next_hook wali baat bolkar khatam karo, jaise: lekin asli rahasya to Part {part_no+1} me khulega.
Agar sab khatam ho gaya to has_next false aur aakhri scene me poora jawab dekar khatam karo.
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
scenes = data.get("scenes") or [{"text": data.get("fact",""), "image_prompt": data.get("image_prompt","mysterious realistic place")}]
scenes = [x for x in scenes if x.get("text")][:5]
fact = " ".join(x["text"] for x in scenes)
final_topic = data.get("topic", topic or title)
has_next = bool(data.get("has_next")) and part_no < 6
next_hook = data.get("next_hook","")
print("TITLE:", title); print("HOOK:", hook); print("SCENES:", len(scenes), "PART", part_no, "AGLA PART:", has_next)
W, H = 1080, 1920
def font(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
def wrap(d, txt, f, maxw):
    lines, line = [], ""
    for w in txt.split():
        t=(line+" "+w).strip()
        if d.textbbox((0,0),t,font=f)[2]<=maxw: line=t
        else: lines.append(line); line=w
    if line: lines.append(line)
    return lines
def center(d,y,txt,f,fill):
    box=d.textbbox((0,0),txt,font=f)
    d.text(((W-(box[2]-box[0]))/2+3,y+3),txt,font=f,fill=(0,0,0))
    d.text(((W-(box[2]-box[0]))/2,y),txt,font=f,fill=fill)
def get_photo(prompt_text, seed):
    q = urllib.parse.quote(prompt_text + ", photorealistic, cinematic, dramatic light, vertical")
    urls = [
        f"https://image.pollinations.ai/prompt/{q}?width=720&height=1280&model=turbo&nologo=true&seed={seed}",
        f"https://image.pollinations.ai/prompt/{q}?width=720&height=1280&nologo=true&seed={seed}",
    ]
    for url in urls:
        try:
            r = requests.get(url, timeout=120)
            print("photo try", r.status_code, url[:60])
            if r.status_code == 200 and len(r.content) > 20000:
                return Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception as e:
            print("photo fail", e)
        time.sleep(5)
    # free asli photo search
    try:
        words = " ".join(prompt_text.split()[:4])
        r = requests.get("https://api.openverse.org/v1/images/", params={"q": words, "page_size": 5, "license_type": "all"}, timeout=30)
        for item in r.json().get("results", []):
            try:
                ir = requests.get(item["url"], timeout=60)
                if ir.status_code == 200 and len(ir.content) > 20000:
                    print("asli photo mili:", words)
                    return Image.open(io.BytesIO(ir.content)).convert("RGB")
            except Exception:
                pass
    except Exception as e:
        print("openverse fail", e)
    return None
last_photo = None
for idx,sc in enumerate(scenes):
    print("Photo",idx+1,"ban rahi hai...")
    photo = get_photo(sc.get("image_prompt","mysterious place"), idx*7+3)
    if photo is None:
        photo = last_photo.copy() if last_photo else Image.new("RGB",(720,1280),(15,15,35))
        print("photo nahi mili, purani/kaali photo use ki, reel nahi rukegi")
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
    d=ImageDraw.Draw(bg)
    center(d,70,"MYSTERY FACT",font(58),(255,200,40))
    yy=155
    for line in wrap(d,title,font(64),950)[:2]:
        center(d,yy,line,font(64),(255,255,255)); yy+=78
    if idx==0:
        yy=620
        for line in wrap(d,hook.upper(),font(84),940)[:4]:
            center(d,yy,line,font(84),(255,220,60)); yy+=100
    center(d,1780,f"PART {part_no}",font(52),(255,200,40))
    if idx==len(scenes)-1 and has_next and next_hook:
        yy=620
        for line in wrap(d,("PART "+str(part_no+1)+" JALD AA RAHA HAI").upper(),font(72),940)[:3]:
            center(d,yy,line,font(72),(255,220,60)); yy+=92
    bg.save(f"frame{idx}.png")
word_times = []
async def make_voice():
    import edge_tts
    comm = edge_tts.Communicate(fact, "hi-IN-SwaraNeural", pitch="-18Hz", rate="+3%")
    with open("voice.mp3","wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                word_times.append((chunk["offset"]/10000000, chunk["duration"]/10000000, chunk["text"]))
asyncio.run(make_voice()); print("ladki ki gehri aawaz ban gayi, shabd mile:", len(word_times))
dur=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0","voice.mp3"]))
total=max(1,len(fact.split())); starts=[]; t=0.0
for sc in scenes:
    starts.append(t); t+=dur*len(sc["text"].split())/total
def ts(v): return f"{int(v//3600)}:{int(v%3600//60):02d}:{v%60:05.2f}"
ass="[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\nStyle: S,DejaVu Sans,66,&H00FFFFFF,&H00000000,&H96000000,1,4,2,2,60,60,300\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
if word_times:
    for i in range(0, len(word_times), 3):
        grp = word_times[i:i+3]
        st = grp[0][0]; en = grp[-1][0] + grp[-1][1] + 0.15
        txt = " ".join(g[2] for g in grp)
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
    inputs+=["-loop","1","-t",str(seg+0.5),"-i",f"frame{i}.png"]
    filters.append(f"[{i}:v]scale=1620:2880,zoompan=z='min(1+0.0012*on,1.28)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(seg*30)+15}:s=1080x1920:fps=30,trim=duration={seg},setpts=PTS-STARTPTS[v{i}]")
filters.append("".join(f"[v{i}]" for i in range(len(scenes)))+f"concat=n={len(scenes)}:v=1:a=0,ass=subs.ass[vout]")
subprocess.run(["ffmpeg","-y"]+inputs+["-i","voice.mp3","-filter_complex",";".join(filters),"-map","[vout]","-map",f"{len(scenes)}:a","-c:v","libx264","-preset","medium","-c:a","aac","-b:a","192k","-pix_fmt","yuv420p","-shortest","reel.mp4"],check=True)
print("reel.mp4 ban gaya")
with open("caption.txt", "w", encoding="utf-8") as f:
    f.write(data.get("caption", title))

drive_write(svc, "series.txt", series_id, json.dumps({"topic": final_topic, "part": part_no, "has_next": has_next, "covered": (covered+" "+data.get("covered",""))[-1500:]}, ensure_ascii=False))
if not has_next:
    drive_append(svc, "ho_gaya_topics.txt", done_id, done_text, final_topic)
print("HO GAYA")
