#!/usr/bin/env python3
"""한 장 목록 쇼츠 (2026-12-01 핑포 결정, 「명언작가」 @TV-ge2bs 벤치마킹).

미색 종이 바탕 + 큰 2줄 제목 + 번호 목록 + 오른쪽 아래 그림 한 장을 6초짜리 정지 화면으로 만든다.
6초 안에 다 못 읽어서 멈추거나 다시 보게 되는 것이 핵심(시청 지속률·반복 시청).

대본(JSON) 예:
{"format": "list", "title": "...", "list_title": ["자식에게 [절대] 하면 안 되는 말", "12가지"],
 "items": [["그래서 내가 뭐랬니", "지난 실수 꺼내기"], ...],   # [굵은 말, 빨간 설명] — 설명은 비워도 됨
 "illust": "worried Korean grandmother holding a phone", "description": "...", "tags": [...]}
"""
import os
import random
import re
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc"


def _font(weight, size):
    path = SANS.format(weight)
    if not os.path.exists(path):
        path = SANS.format("Bold")
    for idx in range(10):
        try:
            f = ImageFont.truetype(path, size, index=idx)
            if "KR" in " ".join(f.getname()):
                return f
        except Exception:  # noqa: BLE001
            break
    return ImageFont.truetype(path, size)


def paper(seed=0):
    """미색 종이 바탕 (살짝 결 + 가장자리 어둡게)."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), (249, 242, 226))
    noise = Image.effect_noise((W // 4, H // 4), 18).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    tint = Image.new("RGB", (W, H), (236, 226, 204))
    img = Image.composite(tint, img, noise.point(lambda v: int(max(0, v - 120) * 0.35)))
    vig = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(vig)
    for k in range(40):
        d.rectangle([k * 3, k * 3, W - k * 3, H - k * 3], outline=int(60 - k * 1.5))
    vig = vig.filter(ImageFilter.GaussianBlur(25))
    img = Image.composite(Image.new("RGB", (W, H), (222, 208, 182)), img, vig)
    if rnd.random() < 0:  # 자리 표시 (무늬 바꾸기용)
        pass
    return img


def _parts(text):
    """'[빨간]말' → [(글, 빨강여부)]"""
    out = []
    for i, p in enumerate(re.split(r"\[|\]", text)):
        if p:
            out.append((p, i % 2 == 1))
    return out


TRACK = -0.04  # 글자 사이를 살짝 좁혀 같은 폭에 더 크게 (벤치마킹 채널처럼 꽉 찬 글씨)


def tlen(d, text, f):
    return d.textlength(text, font=f) + TRACK * f.size * max(len(text) - 1, 0)


def ttext(d, xy, text, f, fill, stroke=0, stroke_fill=(0, 0, 0)):
    x, y = xy
    for ch_ in text:
        d.text((x, y), ch_, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x += d.textlength(ch_, font=f) + TRACK * f.size
    return x


def _draw_rich(d, x, y, parts, f, base, hi, stroke=0):
    for t, red in parts:
        c = hi if red else base
        x = ttext(d, (x, y), t, f, c, stroke if c == YELLOW else 0)  # 테두리는 노란 글씨에만
    return x


def _fit(d, parts, weight, max_w, start, lo=40):
    size = start
    while size > lo:
        f = _font(weight, size)
        if sum(tlen(d, t, f) for t, _ in parts) <= max_w:
            return f
        size -= 4
    return _font(weight, lo)


def feather(im, r=60):
    """그림 가장자리를 종이에 스미게."""
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([r // 2, r // 2, im.size[0] - r // 2, im.size[1] - r // 2], radius=r, fill=255)
    return m.filter(ImageFilter.GaussianBlur(r // 2))


YELLOW = (255, 212, 0)


def render(script, out_png, red=(214, 32, 62), dark=(28, 28, 32), illust=None, brand=None, logo=None, seed=0,
           title_style="red", desc=None):
    """title_style="yellow": 제목을 노란 글씨 + 굵은 검정 테두리 ([ ] 낱말만 빨강).
    title_style="yellow1": 제목 첫 줄의 빨강만 노랑(검정 테두리)으로, 나머지는 그대로 (2026-12-11 핑포 결정).
    desc: 목록 설명 글씨 색 (없으면 red)."""
    desc = desc or red
    img = paper(seed)
    d = ImageDraw.Draw(img)
    # 맨 위 작은 채널 표시
    y = 46
    if brand and os.environ.get("LIST_BRAND_LINE"):
        bf = _font("Bold", 34)
        bw = d.textlength(brand, font=bf)
        ls = 44 if logo and os.path.exists(logo) else 0
        bx = int((W - bw - ls - (10 if ls else 0)) / 2)
        if ls:
            lg = Image.open(logo).convert("RGBA").resize((ls, ls), Image.LANCZOS)
            img.paste(lg, (bx, y - 2), lg)
            bx += ls + 10
        d.text((bx, y), brand, font=bf, fill=(120, 105, 90))
        y += 70
    # 제목 2줄: 첫 줄은 빨강, 둘째 줄은 검정 ([ ] 안은 반대 색)
    lines = script.get("list_title") or [script.get("title", "")]
    for k, line in enumerate(lines[:2]):
        parts = _parts(line)
        if title_style == "yellow":  # 2026-12-11 핑포: 빨강이 너무 많아 제목을 노랑으로
            base, hi, stroke = YELLOW, red, 9
        elif title_style == "yellow1" and k == 0:
            base, hi, stroke = YELLOW, dark, 9
        else:
            base, hi, stroke = ((red, dark) if k == 0 else (dark, red)) + (0,)
        f = _fit(d, parts, "Black", W - 60 - stroke * 2, 160 if k == 0 else 150)
        tw = sum(tlen(d, t, f) for t, _ in parts)
        _draw_rich(d, (W - tw) / 2, y + stroke, parts, f, base, hi, stroke)
        y += int(f.size * 1.12) + stroke
    y += 24
    # 그림 자리 (오른쪽 아래)
    items = [it if isinstance(it, (list, tuple)) else [it, ""] for it in script["items"]][:16]
    n = len(items)
    iw, ih = (400, 520) if illust and os.path.exists(illust) else (0, 0)
    ix, iy = W - iw - 30, H - ih - 40
    bottom = H - 70
    # 목록: 모든 줄을 같은 크기로 — 칸 높이와 (그림 옆 줄은 그림 왼쪽까지의) 폭에 모두 맞는 가장 큰 크기.
    # 설명을 옆에 붙이는 한 줄 방식과 아래에 쓰는 두 줄 방식 중 글씨가 더 커지는 쪽을 고른다.
    x0 = 40
    has_b = any(b for _, b in items)

    def layout(size, two):
        fk, fv = _font("Black", size), _font("Bold", int(size * 0.9))
        need = size * (2.0 if two else 1.0) + size * 0.28
        lh = min((bottom - y) / n, need + size * 0.9)
        if lh < need:
            return None
        nw = d.textlength("10", font=fk) + 16
        for i, (a, b) in enumerate(items):
            yy = y + i * lh
            max_w = (ix - 10 - x0) if (iw and yy + need > iy + 40) else (W - 36 - x0)
            w1 = nw + tlen(d, a, fk)
            if two:
                w = max(w1, nw + tlen(d, b, fv))
            else:
                w = w1 + (14 + tlen(d, "— " + b, fv) if b else 0)
            if w > max_w:
                return None
        return fk, fv, lh, nw, two

    best = None
    for two in ([False, True] if has_b else [False]):
        size = 84
        while size > 26 and not layout(size, two):
            size -= 2
        if best is None or size > best[0]:
            best = (size, two)
    size, two = best
    fk, fv, lh, nw, two = layout(size, two) or (_font("Black", 26), _font("Bold", 21), 40, 60, two)
    for i, (a, b) in enumerate(items):
        yy = y + i * lh
        d.text((x0, yy), f"{i + 1}", font=fk, fill=dark)
        tx = x0 + nw
        ex = ttext(d, (tx, yy), a, fk, dark)
        if b and two:
            ttext(d, (tx, yy + size * 1.1), b, fv, desc)
        elif b:
            ttext(d, (ex + 14, yy + size * 0.1), "— " + b, fv, desc)
    if iw:
        il = Image.open(illust).convert("RGB")
        r = max(iw / il.width, ih / il.height)
        il = il.resize((int(il.width * r), int(il.height * r)), Image.LANCZOS)
        il = il.crop(((il.width - iw) // 2, (il.height - ih) // 2, (il.width - iw) // 2 + iw, (il.height - ih) // 2 + ih))
        img.paste(il, (ix, iy), feather(il))
    img.save(out_png, quality=95)
    return out_png


def video(png, out_mp4, seconds=6.0, bgm=None, vol=0.35):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-i", png]
    if bgm:
        cmd += ["-ss", "3", "-i", bgm]
        af = f"[1:a]volume={vol},afade=t=in:st=0:d=0.5,afade=t=out:st={seconds - 0.8:.2f}:d=0.8[a]"
        cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a"]
    cmd += ["-t", f"{seconds}", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-shortest", out_mp4]
    subprocess.run(cmd, check=True)
    return out_mp4


def description(script):
    """설명란: 목록 전체를 글로 (멈춰 읽기 어려운 분들을 위해)."""
    lines = [re.sub(r"\[|\]", "", " ".join(script.get("list_title") or [script["title"]])), ""]
    for i, it in enumerate(script["items"]):
        a, b = (it if isinstance(it, (list, tuple)) else [it, ""])[:2]
        lines.append(f"{i + 1}. {a}" + (f" — {b}" if b else ""))
    if script.get("closing"):
        lines += ["", script["closing"]]
    return "\n".join(lines)
