
import os, requests, time, urllib.parse, textwrap, subprocess
from PIL import Image, ImageDraw, ImageFont

GEMINI=os.environ["GEMINI_API_KEY"]; TOKEN=os.environ["IG_ACCESS_TOKEN"]; USER_ID=os.environ["IG_USER_ID"]
PAGE_NAME="@tumhara_page"  # <-- yaha apna page naam likhna


# --- DRIVE ACCESS ---
import io, json
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

def drive_service():
    info=json.loads(os.environ["GOOGLE_DRIVE_JSON"])
    creds=service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/drive"])
    return build("drive","v3",credentials=creds)

def drive_find(service, name):
    folder=os.environ["DRIVE_FOLDER_ID"]
    q=f"name='{name}' and '{folder}' in parents and trashed=false"
    files=service.files().list(q=q,fields="files(id,name)").execute().get("files",[])
    return files[0]["id"] if files else None

def drive_read_text(service, name):
    fid=drive_find(service,name)
    if not fid: return "", None
    data=io.BytesIO(); MediaIoBaseDownload(data, service.files().get_media(fileId=fid)).next_chunk()
    return data.getvalue().decode("utf-8"), fid

def drive_write_text(service, fid, text):
    if fid:
        service.files().update(fileId=fid, media_body=MediaIoBaseUpload(io.BytesIO(text.encode()),mimetype="text/plain")).execute()

def drive_download_audio(service):
    # audio naam ke folder me se pehla mp3, na mile to None
    folder=os.environ["DRIVE_FOLDER_ID"]
    q=f"'{folder}' in parents and mimeType contains 'audio' and trashed=false"
    files=service.files().list(q=q,fields="files(id,name)").execute().get("files",[])
    if not files: return None
    data=io.BytesIO(); MediaIoBaseDownload(data, service.files().get_media(fileId=files[0]["id"])).next_chunk()
    open("bg.mp3","wb").write(data.getvalue()); return "bg.mp3"
# --- DRIVE ACCESS KHATAM ---

# 1 topic Drive se uthao
service=drive_service()
topics_text, topics_fid = drive_read_text(service, "topics.txt")
topics=[l.strip() for l in topics_text.splitlines() if l.strip()]
topic=topics[0] if topics else None

# 2 Gemini se fact likhwao
prompt=f"Mystery fact topic: {topic}. Hindi Hinglish me sirf 3 line me fact likho, pehli line title ho. Example format:\nTITLE: ...\nFACT: ..." if topic else "Ek naya mystery fact topic khud chuno jo pehle na aaya ho. Hindi Hinglish me sirf 3 line me fact likho, pehli line title ho. Format:\nTITLE: ...\nFACT: ..."
r=requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI}",json={"contents":[{"parts":[{"text":prompt}]}]}).json()
text=r["candidates"][0]["content"]["parts"][0]["text"]
title=text.split("TITLE:")[1].split("FACT:")[0].strip() if "TITLE:" in text else (topic or "Mystery Fact")
fact=text.split("FACT:")[1].strip() if "FACT:" in text else text
print(title,fact)

# 3 Real wali image - Pollinations free, style fix
img_prompt=urllib.parse.quote(f"{title}, photorealistic, dark mystery, cinematic lighting, ultra detailed, no text")
img_data=requests.get(f"https://image.pollinations.ai/prompt/{img_prompt}?width=900&height=800&model=flux&nologo=true",timeout=120).content
open("topic.jpg","wb").write(img_data)

# 4 Fix background pe lagao
W,H=1080,1920
img=Image.new("RGB",(W,H),(10,10,18)); d=ImageDraw.Draw(img)
for y in range(H):
    c=int(10+25*y/H); d.line([(0,y),(W,y)],fill=(c//2,c//2,c+10))
d.rounded_rectangle([40,40,W-40,H-40],radius=40,outline=(212,175,55),width=6)
def font(sz,b=False):
    p="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if b else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p,sz)
def center(t,y,f,fill):
    w=d.textbbox((0,0),t,font=f)[2]; d.text(((W-w)/2,y),t,font=f,fill=fill); return y+f.size+20
center("MYSTERY FACT",140,font(68,True),(212,175,55))
topic_img=Image.open("topic.jpg").convert("RGB").resize((900,800))
img.paste(topic_img,(90,280)); d=ImageDraw.Draw(img)
d.rounded_rectangle([90,280,W-90,1080],radius=30,outline=(212,175,55),width=4)
y=1160
for line in textwrap.wrap(title,22): y=center(line,y,font(62,True),(255,255,255))
y+=20
for line in textwrap.wrap(fact,32): y=center(line,y,font(50),(230,230,230))
center(PAGE_NAME,1720,font(46,True),(212,175,55))
img.save("reel.png")

# 5 Voice - Swara halki deep
subprocess.run(["edge-tts","--voice","hi-IN-SwaraNeural","--pitch=-10Hz","--text",f"{title}. {fact}","--write-media","voice.mp3"],check=True)

# 6 Video banao
subprocess.run(["ffmpeg","-y","-loop","1","-i","reel.png","-i","voice.mp3","-c:v","libx264","-tune","stillimage","-c:a","aac","-pix_fmt","yuv420p","-shortest","reel.mp4"],check=True)

# 7 Instagram post - video ko repo me commit karke raw link se (workflow karega) / yaha container
print("reel.mp4 ban gayi")
# topic ho_gaya me
if topics:
    drive_write_text(service, topics_fid, "\n".join(topics[1:]))
    old, old_fid = drive_read_text(service, "ho_gaya_topics.txt")
    if old_fid: drive_write_text(service, old_fid, old.rstrip()+"\n"+topics[0]+"\n")
