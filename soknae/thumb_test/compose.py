from PIL import Image, ImageDraw, ImageFont
import os, sys
H=os.path.dirname(os.path.abspath(__file__)); O=os.path.join(H,"out"); os.makedirs(O,exist_ok=True)
F="/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
T={"1_동서":("dongseo_4b_22","주말마다 놀러 오던 동서가","내 집으로 돈을 벌었다"),
   "2_사위":("sawi_4b_31","“자네, 내 건물 노리지?”","14년 구박한 사위의 정체"),
   "3_효부상":("hyobu_4b_31","생활비만 챙긴 맏동서가","효부상을 받던 날")}
def font(t,mx,s):
    while True:
        f=ImageFont.truetype(F,s,index=1)
        if f.getlength(t)<=mx: return f
        s-=2
def make(src,a,b,out):
    im=Image.open(f"{H}/raw/{src}.jpg").convert("RGB").resize((1280,720),Image.LANCZOS)
    g=Image.new("L",(1,720)); 
    for y in range(720): g.putpixel((0,y),0 if y<390 else min(185,int((y-390)/220*185)))
    im.paste((8,6,10),(0,0,1280,720),g.resize((1280,720)))
    d=ImageDraw.Draw(im)
    f1=font(a,1200,98); f2=font(b,1050,118)
    d.text((40,520),a,font=f1,fill="white",stroke_width=7,stroke_fill="black",anchor="ls")
    d.text((40,662),b,font=f2,fill=(255,226,20),stroke_width=8,stroke_fill="black",anchor="ls")
    im.save(out,quality=93)
for n,(s,a,b) in T.items(): make(s,a,b,f"{O}/{n}.jpg")
