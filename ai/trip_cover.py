# -*- coding: utf-8 -*-
"""여행 원고 대표 사진(표지): 첫 사진 위에 큰 글자를 얹는다 (2026-12-29 핑포 요청 — 인기 여행 블로그처럼
검색 결과 섬네일에 "다낭 바나힐 호이안 / 투어 가격 비교" 같은 글자가 보이게).

사용: python3 ai/trip_cover.py 사진.jpg 출력.jpg "큰 글자 줄(12자 안팎)" "작은 글자 줄(16자 안팎)"
- 사진 아래쪽을 어둡게 깔고, 큰 글자(흰색 굵게) + 작은 글자(분홍 띠 위 흰색)를 가운데 정렬로 넣는다.
- 글꼴: Noto Sans CJK KR (Black / Bold). Claude 작업 컨테이너에 기본으로 있음.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIR = Path("/usr/share/fonts/opentype/noto")
PINK = (194, 91, 127)


def font(weight, size):
    for name in (f"NotoSansCJK-{weight}.ttc", "NotoSansCJK-Bold.ttc", "NotoSansCJK-Regular.ttc"):
        p = FONT_DIR / name
        if p.exists():
            return ImageFont.truetype(str(p), size, index=1)  # index 1 = KR
    raise SystemExit("한글 글꼴(Noto Sans CJK)이 없어요: apt-get install fonts-noto-cjk")


def fit(draw, text, weight, size, max_w):
    while size > 20:
        f = font(weight, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 4
    return font(weight, size)


def make(src, out, big, small="", side=1280):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    s = min(w, h)  # 네이버 섬네일은 정사각형으로 잘리므로 가운데를 정사각형으로
    im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2)).resize((side, side), Image.LANCZOS)
    # 아래쪽 45% 를 점점 어둡게
    shade = Image.new("L", (side, side), 0)
    sd = ImageDraw.Draw(shade)
    top = int(side * 0.40)
    for y in range(top, side):
        sd.line([(0, y), (side, y)], fill=int(225 * min(1, (y - top) / (side * 0.35))))
    im = Image.composite(Image.new("RGB", im.size, (20, 20, 28)), im, shade.filter(ImageFilter.GaussianBlur(8)))
    d = ImageDraw.Draw(im)
    pad = int(side * 0.07)
    fb = fit(d, big, "Black", int(side * 0.105), side - pad * 2)
    y = int(side * 0.70)
    if small:
        fs = fit(d, small, "Bold", int(side * 0.05), side - pad * 3)
        tw = d.textlength(small, font=fs)
        bh = int(fs.size * 1.55)
        by = y - bh - int(side * 0.025)
        bx = (side - tw) / 2 - fs.size * 0.6
        d.rounded_rectangle([bx, by, side - bx, by + bh], radius=bh // 2, fill=PINK)
        d.text((side / 2, by + bh / 2), small, font=fs, fill="white", anchor="mm")
    d.text((side / 2, y), big, font=fb, fill="white", anchor="ma",
           stroke_width=max(2, fb.size // 22), stroke_fill=(25, 25, 35))  # 밝은 사진에서도 읽히게 테두리
    im.save(out, "JPEG", quality=92)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    print(make(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else ""))
