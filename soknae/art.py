"""인생속내 그림 (2026-12-26 핑포 결정: 클릭률 1.8% → 인물 그림 썸네일 + 목차마다 장면 그림).

- 썸네일: 인물 2명 그림 3장을 만들어 제일 나은 것 하나 + 큰 글씨 2줄 (흰색 / 노랑)
- 영상 화면: 맨 앞과 목차마다 장면 그림 1장, 썸네일 그림을 참고로 넣어 인물이 이어지게
Cloudflare 무료 한도 안(편당 13장 안팎). 실패하면 None 을 돌려주고 봇이 옛 화면·옛 썸네일로 만든다.
"""
import base64
import io
import os
import re

import requests
from PIL import Image, ImageDraw, ImageFont

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
STYLE = ("Detailed warm digital painting illustration, Korean family drama, rich colors, cinematic light, expressive faces, "
         "clean healthy skin, no text, no letters, no logo, no watermark, no frame, no border")
THUMB_STYLE = ("medium close-up from the chest up, large faces, both heads near the top of the frame at the same height, "
               "painting fills the whole frame, " + STYLE)
SCENE_STYLE = ("medium shot, main subject in the upper half of the frame, painting fills the whole frame, " + STYLE)


def accounts():
    out = []
    for a, t in (("CF_ACCOUNT_ID", "CF_API_TOKEN"), ("CF_ACCOUNT_ID2", "CF_API_TOKEN2")):
        acc, tok = os.environ.get(a, "").strip(), os.environ.get(t, "").strip()
        if acc and tok and (acc, tok) not in out:
            out.append((acc, tok))
    return out


def generate(prompt, seed, ref=None):
    """그림 한 장(1280x720). ref = 참고할 PIL 그림 (인물 이어지게)."""
    err = "Cloudflare 설정 없음"
    for acc, tok in accounts():
        files = {k: (None, str(v)) for k, v in dict(prompt=prompt[:2000], width=1280, height=720, seed=seed).items()}
        if ref is not None:
            b = io.BytesIO()
            ref.resize((512, 288), Image.LANCZOS).save(b, "JPEG", quality=90)
            files["input_image_0"] = ("ref.jpg", b.getvalue(), "image/jpeg")
        for _ in range(2):
            try:
                r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{MODEL}",
                                  headers={"Authorization": f"Bearer {tok}"}, files=files, timeout=180)
                img = (r.json().get("result") or {}).get("image") if r.ok else None
                if img:
                    return Image.open(io.BytesIO(base64.b64decode(img))).convert("RGB").resize((1280, 720), Image.LANCZOS)
                err = f"{r.status_code} {r.text[:200]}"
                if r.status_code in (401, 403, 429):
                    break
            except Exception as e:  # noqa: BLE001
                err = str(e)[:200]
    print(f"[그림] 실패: {err}")
    return None


def pick(imgs, prompt):
    """무료 제미나이로 제일 나은 그림 고르기. 안 되면 첫 장."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if len(imgs) < 2 or not key:
        return imgs[0]
    parts = [{"text": "Pick the best YouTube thumbnail illustration for Korean seniors. Reject images with readable or garbled text, black bars, "
                      "extra or broken fingers, bruise-like or bloody eyes, cut-off heads, or people looking much younger than described. Prefer clear strong "
                      f"facial emotion.\nDescription: {prompt[:900]}\nAnswer with only the image number (1-{len(imgs)})."}]
    for im in imgs:
        b = io.BytesIO()
        im.resize((640, 360), Image.LANCZOS).save(b, "JPEG", quality=85)
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
    api = "https://generativelanguage.googleapis.com/v1beta/models"
    try:
        names = [m["name"].split("/", 1)[1] for m in requests.get(api, params={"key": key, "pageSize": 200}, timeout=30).json()["models"]
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
        names = [n for n in names if re.match(r"gemini-\d", n) and "flash" in n
                 and not any(x in n for x in ("image", "tts", "audio", "live", "embedding", "exp", "preview"))]
        ver = lambda n: float(re.search(r"gemini-(\d+(?:\.\d+)?)", n).group(1))  # noqa: E731
        names = sorted(names, key=lambda n: ("lite" not in n, ver(n)), reverse=True)
        names = [n for n in names if "lite" not in n][:2] + [n for n in names if "lite" in n][:2]
    except Exception as e:  # noqa: BLE001
        print(f"[그림] 고르기 건너뜀: {str(e)[:120]}")
        return imgs[0]
    for name in names:
        try:
            r = requests.post(f"{api}/{name}:generateContent", params={"key": key}, json={"contents": [{"parts": parts}]}, timeout=90)
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            n = int(re.search(r"[1-9]", txt).group())
            print(f"[그림] 썸네일 {len(imgs)}장 중 {n}번 ({name})")
            return imgs[min(n, len(imgs)) - 1]
        except Exception as e:  # noqa: BLE001
            print(f"[그림] {name} 고르기 안 됨: {str(e)[:80]}")
    return imgs[0]


def seed_of(text):
    return sum(ord(c) * (i + 1) for i, c in enumerate(text)) % 90000 + 1


def ready(script, name):
    """미리 만들어 확인해 둔 그림(soknae/art_ready/<이름>/)이 있으면 그것을 쓴다."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "art_ready", str(script.get("art_ready") or "-"), name)
    return Image.open(p).convert("RGB") if os.path.exists(p) else None


def thumb_art(script):
    if ready(script, "thumb.jpg"):
        return ready(script, "thumb.jpg")
    t = script.get("thumb") or {}
    if not t.get("image"):
        return None
    p = f"{t['image']}. {THUMB_STYLE}"
    s = int(t.get("seed") or seed_of(script["title"]))
    imgs = [x for x in (generate(p, s + k) for k in range(1 if t.get("seed") else 3)) if x]
    return pick(imgs, t["image"]) if imgs else None


def _font(text, max_w, size):
    while size > 40:
        f = ImageFont.truetype(FONT, size, index=1)
        if f.getlength(text) <= max_w:
            return f
        size -= 2
    return f


def shade(img, y0, y1, dark):
    """y0 부터 아래로 어두워지는 그늘 (글씨가 잘 보이게)."""
    w, h = img.size
    g = Image.new("L", (1, h))
    for y in range(h):
        g.putpixel((0, y), 0 if y < y0 else min(dark, int((y - y0) / (y1 - y0) * dark)))
    img.paste((8, 6, 10), (0, 0, w, h), g.resize((w, h)))
    return img


def compose_thumb(img, line1, line2, out):
    im = shade(img.copy(), 390, 610, 185)
    d = ImageDraw.Draw(im)
    d.text((40, 520), line1, font=_font(line1, 1200, 98), fill="white", stroke_width=7, stroke_fill="black", anchor="ls")
    # 오른쪽 아래는 유튜브 시간 표시 자리라 비워 둔다
    d.text((40, 662), line2, font=_font(line2, 1050, 118), fill=(255, 226, 20), stroke_width=8, stroke_fill="black", anchor="ls")
    im.save(out, quality=93)


def scene_art(script, ref):
    """맨 앞(0) + 목차마다 한 장. 돌려주는 목록 길이 = len(parts)+1, 실패한 자리는 앞 그림으로 채움."""
    prompts = script.get("scenes") or []
    n = len(script["parts"]) + 1
    base = seed_of(script["title"]) + 500
    out, last = [], ref
    for i in range(n):
        im = ready(script, f"s{i}.jpg")
        if im is None and i < len(prompts) and prompts[i]:
            im = generate(f"{prompts[i]}. Only the people described here appear, each person appears only once, nobody else. "
                          f"New scene and new composition; keep the faces, hair and painting style of the reference image. {SCENE_STYLE}", base + i, ref)
        last = im or last
        out.append(last)
    print(f"[그림] 장면 {sum(x is not None for x in out)}/{n}")
    return out if out[0] is not None else None


def opening_art(script, ref):
    """클릭 직후 그림 (2026-12-28 핑포 요청): hook 둘째 문장부터 + 첫 목차 앞 문장들에 한 장씩. 실패한 자리는 None."""
    base = seed_of(script["title"]) + 900
    out = []
    for i, p in enumerate((script.get("opening") or [])[:9]):
        im = ready(script, f"o{i}.jpg")
        out.append(im or generate(f"{p}. Only the people described here appear, each person appears only once, nobody else. New scene and new "
                                  f"composition; keep the faces, hair and painting style of the reference image. {SCENE_STYLE}", base + i, ref))
    if out:
        print(f"[그림] 앞부분 {sum(x is not None for x in out)}/{len(out)}")
    return out
