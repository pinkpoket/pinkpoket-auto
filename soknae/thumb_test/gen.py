"""인생속내 새 썸네일 그림 시험 (업로드 안 함). Cloudflare 그림 도구로 배경 그림만 만든다."""
import base64, os, sys, requests
ACC, TOK = os.environ["CF_ACCOUNT_ID"].strip(), os.environ["CF_API_TOKEN"].strip()
OUT = os.path.join(os.path.dirname(__file__), "raw"); os.makedirs(OUT, exist_ok=True)
STYLE = ("Detailed warm digital painting illustration, Korean family drama, rich colors, cinematic light, "
         "very expressive faces, medium close-up from the chest up, large faces in the upper half of the frame, "
         "lower third of the frame is plain dark clothing and shadow, no text, no letters, no logo, no watermark")
P = {
 "sawi": "Inside an old Korean public bathhouse entrance with wooden shoe lockers and soft white steam. Both heads are at the same height near the top of the frame. "
   "On the left, a stern 72 year old Korean grandmother with short white permed hair and a dark purple cardigan, scowling and pointing her finger at the man. On the right, "
   "a middle-aged 47 year old Korean man, a few gray hairs at the temples, light forehead wrinkles, tanned kind honest face, in a navy work jacket, looking down with a hurt lonely "
   "expression, eyes glistening, clean healthy skin",
 "hyobu": "Inside a Korean village hall with an audience behind. Both heads are near the top of the frame. On the left, a tiny 90 year old Korean grandmother with white hair in a "
   "bun, wearing a pale jade hanbok jacket and reading glasses, calmly reading aloud from an old notebook at a microphone. On the right, an elderly 72 year "
   "old Korean woman with gray hair pinned up, deep wrinkles around eyes and mouth, sagging cheeks, in a bright pink hanbok, holding a flower bouquet, mouth open in shock, pale with panic",
}
def run(model, prompt, seed, path):
    f = {k: (None, str(v)) for k, v in dict(prompt=prompt, width=1280, height=720, seed=seed).items()}
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{ACC}/ai/run/@cf/black-forest-labs/{model}",
                      headers={"Authorization": f"Bearer {TOK}"}, files=f, timeout=180)
    img = None
    try: img = (r.json().get("result") or {}).get("image")
    except Exception: pass
    if not img:
        print(path, "실패", r.status_code, r.text[:300]); return
    open(os.path.join(OUT, path), "wb").write(base64.b64decode(img)); print(path, "ok")
for name, p in P.items():
    for s in (31, 32, 33):
        run("flux-2-klein-4b", f"{p}. {STYLE}", s, f"{name}_4b_{s}.jpg")
