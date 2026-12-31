import glob, os, re, sys, subprocess
import cv2, numpy as np
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import make_story as m
O=os.path.join(H,"_t"); os.makedirs(O,exist_ok=True)
V=glob.glob("old/**/*.mp4",recursive=True)[0]; print("VID",V)
it=m.ms.requests.get("https://www.googleapis.com/youtube/v3/videos",params={"part":"snippet","id":"wy9kOBBWZlk"},headers={"Authorization":"Bearer "+m.ms.yt_access_token()},timeout=60).json()["items"][0]["snippet"]
th=it["thumbnails"]; print("TH",{k:(v["width"],v["height"]) for k,v in th.items()})
open(O+"/thumb_final.jpg","wb").write(m.ms.requests.get((th.get("maxres") or th["high"])["url"],timeout=60).content)
T=[]
for a,b in re.findall(r"^(\d+:\d\d(?::\d\d)?) (.+)$",it["description"],re.M):
    p=[int(x) for x in a.split(":")]; T.append((sum(x*60**(len(p)-1-i) for i,x in enumerate(p)),b))
print("CH",T)
dur=float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",V],capture_output=True,text=True).stdout)
def grab(t):
    r=subprocess.run(["ffmpeg","-v","error","-ss",f"{t:.2f}","-i",V,"-frames:v","1","-f","rawvideo","-pix_fmt","bgr24","-"],capture_output=True).stdout
    return np.frombuffer(r,np.uint8).reshape(1080,1920,3)
ch=[x for x in T if x[0]>5]
for i,(t,b) in enumerate(ch,1):
    end=ch[i][0] if i<len(ch) else dur-60
    a=t+(35 if i==1 else 3)
    S=np.stack([grab(x) for x in np.linspace(a,end-4,31)])
    # 첫 목차 앞의 다른 그림이 섞였을 때를 대비해 가운데 값
    cv2.imwrite(f"{O}/s{i}.jpg",np.median(S,axis=0).astype(np.uint8),[1,95]); print("S",i,b,round(a),round(end))
prev=None; k=0
for t in np.arange(0.5,75,0.5):
    f=grab(t); g=cv2.resize(f,(320,180)).astype(int)
    if prev is None or abs(g-prev).mean()>1.2:
        cv2.imwrite(f"{O}/f{k:02d}.jpg",f,[1,95]); print("F",k,t); k+=1
    prev=g
