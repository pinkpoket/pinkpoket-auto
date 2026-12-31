#!/usr/bin/env python3
"""인생속내 사연 오디오북(가로 16:9, 약 1시간) 자동 제작 + 유튜브 업로드 (2026-12-15 시작).

화면 (2026-12-15 핑포 결정: 장면 사진 없이 큰 자막 위주, 달빛라디오 화면 참고):
  짙은 바탕 가운데에 지금 읽는 문장을 아주 큰 글씨로, 아래 팥색 띠에 로고 + 오늘 사연 제목 고정.
  따옴표 대사는 연노랑 글씨. 진행자 얼굴·AI 인물은 넣지 않는다.

soknae/queue/*.json 대본 (형식은 soknae/GUIDE.md):
{
  "title": "유튜브 제목 (한 문장 훅)",
  "thumb": {"line1", "line2", "image"}, "scenes": [...],   # 2026-12-26 그림 방식 (GUIDE.md)
  "thumb_lines": ["썸네일 1줄", ... 5줄],   # 그림이 안 될 때만 쓰는 예비
  "hook": ["영상 맨 앞 2~4문장 (절정 장면 미리 듣기)"],
  "parts": [{"title": "목차 이름", "sentences": ["한 문장씩", ...]}],
  "outro": ["마무리 문장", ...],
  "description": "설명 (목차·구독·창작 안내는 봇이 붙임)",
  "tags": ["..."],
  "comment": "고정 댓글"
}
"""
import array
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("CHANNEL", "soknae")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "shorts"))
sys.path.insert(0, REPO)
import make_short as ms  # noqa: E402
import channel as ch  # noqa: E402
import art  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

W, H, FPS = 1920, 1080, 15
QUEUE = os.path.join(REPO, os.environ["STORY_QUEUE"]) if os.environ.get("STORY_QUEUE") else os.path.join(HERE, "queue")
DONE = os.path.join(HERE, "done")
WORK = os.path.join(HERE, "_work")
OUT = os.path.join(HERE, "_out")
PREVIEW = os.path.join(REPO, os.environ.get("PREVIEW_DIR") or "soknae/data/preview")
LOG = os.path.join(HERE, "data", "story_log.json")
ICON = os.path.join(HERE, "brand", "icon.png")
VOICE = ch.P.get("voice", "ko-KR-SunHiNeural")

BG = (20, 15, 15)
RED = (140, 31, 43)
GOLD = (204, 153, 66)
CREAM = (246, 236, 217)
WHITE = (250, 248, 244)
QUOTE = (255, 222, 140)   # 따옴표 대사
SENT_PAD = 0.45           # 문장 사이 쉬는 시간(초)
PART_PAD = 1.6            # 목차가 바뀔 때 쉬는 시간
END_SECS = 15.0           # 마지막 멘트 뒤 최종 화면 자리

GREETING = "인생속내입니다."
SUB_OPEN = "구독 한 번 눌러 주시면 매일 밤 새 사연으로 찾아뵙겠습니다."
SUB_LINE = "오늘 이야기가 마음에 닿으셨다면 구독과 좋아요 눌러 주세요. 매일 밤 새 사연으로 찾아뵙겠습니다."
SUB_TEXT = "🔔 구독과 좋아요 눌러 주시면 매일 밤 새 사연으로 찾아뵙겠습니다."
NOTICE = ("※ 이 채널의 사연은 실제 인물·사건과 관계없는 창작 이야기입니다.\n"
          "※ AI 음성과 AI 그림을 사용해 만들었습니다.\n📩 문의: dalbitanbu@gmail.com")

FONT_BLACK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def kfont(path, size):
    for idx in range(10):
        try:
            f = ImageFont.truetype(path, size, index=idx)
            if "KR" in " ".join(f.getname()):
                return f
        except Exception:  # noqa: BLE001
            break
    return ms.font(size)


def wrap(d, text, f, max_w):
    toks = text.split()
    return [" ".join(toks[k] for k in line) for line in ms.wrap_tokens(d, toks, f, max_w)]


# ---------------------------------------------------------------- 화면

def base_frame(title):
    """영상 내내 같은 바탕: 짙은 바탕 + 아래 팥색 띠(로고 + 오늘 사연 제목)."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    top = 830
    d.rectangle([0, top, W, H], fill=RED)
    d.rectangle([0, top, W, top + 6], fill=GOLD)
    try:
        ic = Image.open(ICON).convert("RGB").resize((200, 200), Image.LANCZOS)
        mask = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 199, 199], fill=255)
        img.paste(ic, (50, top + 26), mask)
    except Exception:  # noqa: BLE001
        pass
    fb = kfont(FONT_BOLD, 42)
    d.text((290, top + 40), "인생속내 · 오늘의 사연", font=fb, fill=GOLD)
    # 짧은 제목을 띠에 (2026-12-15): 한 줄에 들어가면 크게, 아니면 두 줄
    ft = kfont(FONT_BOLD, 62)
    if d.textlength(title, font=ft) <= W - 340:
        d.text((290, top + 112), title, font=ft, fill=CREAM)
        return img
    ft = kfont(FONT_BOLD, 52)
    lines = wrap(d, title, ft, W - 340)
    if len(lines) > 2:
        lines = lines[:2]
        lines[-1] = lines[-1].rstrip(" ,.…") + "…"
    y = top + 100
    for ln in lines:
        d.text((290, y), ln, font=ft, fill=CREAM)
        y += 64
    return img


def chapter_tag(d, chapter):
    """아래 띠 오른쪽 위: 지금 듣고 있는 목차 (중간부터 들어도 어디쯤인지 보이게, 2026-12-15 핑포 결정)."""
    if not chapter:
        return
    f = kfont(FONT_BOLD, 38)
    tw = d.textlength(chapter, font=f)
    x1, y0 = W - 50, 830 + 34
    d.rounded_rectangle([x1 - tw - 48, y0, x1, y0 + 62], radius=31, fill=GOLD)
    d.text((x1 - tw - 24, y0 + 8), chapter, font=f, fill=(40, 16, 18))


def text_frame(base, sentence, out, chapter=""):
    img = base.copy()
    d = ImageDraw.Draw(img)
    chapter_tag(d, chapter)
    color = QUOTE if any(q in sentence for q in "\"“”") else WHITE
    for size in (100, 88, 76, 66):
        f = kfont(FONT_BLACK, size)
        lines = wrap(d, sentence, f, W - 200)
        if len(lines) <= 3:
            break
    lh = int(f.size * 1.42)
    y = (830 - lh * len(lines)) // 2 - 10
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.text(((W - tw) / 2, y), ln, font=f, fill=color)
        y += lh
    img.save(out, compress_level=1)


def art_base(img, title):
    """장면 그림 바탕 (2026-12-26): 그림이 화면을 채우고, 아래쪽 그늘에 큰 자막, 왼쪽 위에 로고 + 제목."""
    im = art.shade(img.resize((W, H), Image.LANCZOS), 480, 760, 225)
    d = ImageDraw.Draw(im)
    f = kfont(FONT_BOLD, 34)
    t = f"인생속내 · {title}"
    while d.textlength(t, font=f) > W - 560:
        t = t[:-2].rstrip(" ,.…") + "…"
    x = 40
    pill = Image.new("RGB", (int(d.textlength(t, font=f)) + 110, 68), RED)
    mask = Image.new("L", pill.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pill.width - 1, 67], radius=34, fill=215)
    im.paste(pill, (x, 32), mask)
    try:
        ic = Image.open(ICON).convert("RGB").resize((60, 60), Image.LANCZOS)
        m2 = Image.new("L", (60, 60), 0)
        ImageDraw.Draw(m2).ellipse([0, 0, 59, 59], fill=255)
        im.paste(ic, (x + 4, 36), m2)
    except Exception:  # noqa: BLE001
        pass
    d.text((x + 78, 40), t, font=f, fill=CREAM)
    return im


def art_frame(base, sentence, out, chapter=""):
    img = base.copy()
    d = ImageDraw.Draw(img)
    if chapter:
        f = kfont(FONT_BOLD, 34)
        tw = d.textlength(chapter, font=f)
        d.rounded_rectangle([W - 40 - tw - 44, 32, W - 40, 100], radius=34, fill=GOLD)
        d.text((W - 40 - tw - 22, 40), chapter, font=f, fill=(40, 16, 18))
    color = QUOTE if any(q in sentence for q in "\"“”") else WHITE
    for size in (96, 86, 76, 66):
        f = kfont(FONT_BLACK, size)
        lines = wrap(d, sentence, f, W - 180)
        if len(lines) <= 2:
            break
    lh = int(f.size * 1.36)
    y = 860 - lh * len(lines) // 2 - 10
    for ln in lines:
        d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=color, stroke_width=5, stroke_fill=(0, 0, 0))
        y += lh
    img.save(out, quality=90)


def end_frame(base, out):
    img = base.copy()
    d = ImageDraw.Draw(img)
    f = kfont(FONT_BLACK, 92)
    for i, (t, c) in enumerate((("오늘도 함께해 주셔서", WHITE), ("고맙습니다", QUOTE))):
        tw = d.textlength(t, font=f)
        d.text(((W - tw) / 2, 250 + i * 140), t, font=f, fill=c)
    fs = kfont(FONT_BOLD, 50)
    t = "구독과 좋아요로 인생속내를 응원해 주세요"
    d.text(((W - d.textlength(t, font=fs)) / 2, 600), t, font=fs, fill=GOLD)
    img.save(out, quality=92) if out.endswith(".jpg") else img.save(out, compress_level=1)


THUMB_COLORS = [(170, 20, 30), (20, 20, 20), (20, 50, 160), (20, 105, 50), (170, 20, 30)]


def thumbnail(lines, out):
    """흰 바탕 굵은 글씨 5줄 (줄마다 색), 오른쪽 아래 작은 로고."""
    TW, TH = 1280, 720
    img = Image.new("RGB", (TW, TH), (253, 251, 246))
    d = ImageDraw.Draw(img)
    lines = [x for x in lines if x.strip()][:5]
    n = max(1, len(lines))
    slot = (TH - 40) / n
    size = int(slot * 0.82)
    for ln in lines:  # 가장 긴 줄이 폭에 맞을 때까지 줄임 (모든 줄 같은 크기)
        while size > 40 and d.textlength(ln, font=kfont(FONT_BLACK, size)) > TW - 190:
            size -= 2
    f = kfont(FONT_BLACK, size)
    y = 20 + (slot - size * 1.15) / 2
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        d.text(((TW - tw) / 2, y), ln, font=f, fill=THUMB_COLORS[i % len(THUMB_COLORS)])
        y += slot
    try:
        ic = Image.open(ICON).convert("RGB").resize((84, 84), Image.LANCZOS)
        mask = Image.new("L", (84, 84), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 83, 83], fill=255)
        img.paste(ic, (TW - 94, 10), mask)
    except Exception:  # noqa: BLE001
        pass
    img.save(out, quality=92)


# ---------------------------------------------------------------- 소리

def to_wav(src, dst):
    ms.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", dst])


PAUSE_SCALE = 0.8  # 전체 쉼을 한꺼번에 늘리거나 줄일 때 이 숫자만 (평균 약 0.6초, 2026-12-31 핑포: 쉼을 줄여 달라 1.2→0.8)
TALK_PITCH = ch.P.get("talk_pitch") or ms.TTS_PITCH  # “ ” 대사만 톤을 높게 (2026-12-31 핑포)
TALK_GAP = 0.3     # 한 문장 안에서 대사와 이야기가 바뀔 때 쉼(초)
TIME_CUT = re.compile(r"^(그날|그해|이듬해|다음 ?날|다음 ?달|다음 ?해|이튿날|며칠|몇 (달|해|년|주)|얼마 (뒤|후|지나)|그로부터|"
                      r"(그 ?뒤|그 ?후)로?[ ,]|지난(봄|여름|가을|겨울|해|달|주)|어느 (날|아침|저녁|밤|봄|여름|가을|겨울)|"
                      r"\S+ (뒤|후|무렵)[,였에 ]|그 (아침|저녁|밤|봄|여름|가을|겨울))")
TURN = re.compile(r"^(그런데|하지만|그러나|그때였|그 순간|그제야|알고 보니|뜻밖에)")
LINK = re.compile(r"^(그리고|그래서|그러고|그러니|그러자|그랬더니|아니면|또 |게다가)")


def is_talk(s):
    return s.lstrip()[:1] in ("“", '"', "‘")


def pause_after(cur, nxt):
    """문장 뒤에 쉴 초 — 내용에 맞게 다르게 (2026-12-31 핑포: 목소리가 AI 같고 편안하지 않다 → 쉼 조절)."""
    a, b = cur.strip(), nxt.strip()
    talk_a, talk_b = is_talk(a), is_talk(b)
    if talk_a and talk_b:
        p = 0.60                       # 주고받는 말
    elif talk_a:
        p = 0.85                       # 대사가 끝나고 이야기로 돌아올 때 여운
    elif talk_b:
        p = 0.55                       # 대사 바로 앞
    elif TIME_CUT.search(b):
        p = 1.20                       # 날·장면이 바뀔 때
    elif TURN.search(b):
        p = 1.00                       # 이야기가 꺾일 때
    elif LINK.search(b):
        p = 0.50                       # 앞 문장에 바로 이어지는 말
    else:
        p = 0.65
    bare = a.rstrip("”\"’ ")
    if bare.endswith(("?", "…", "까요.", "을까.", "일까.", "을까요")):
        p = max(p, 0.90)               # 묻는 말·말끝을 흐린 뒤
    if len(a) >= 32:
        p += 0.10                      # 긴 문장 뒤에는 숨 한 번 더
    elif len(a) <= 12 and not talk_a:
        p += 0.10                      # 짧게 툭 던진 말은 여운
    return round(p * PAUSE_SCALE, 2)


def trim_silence(frames, rate, head=0.03, tail=0.06):
    """무료 목소리는 문장마다 앞뒤에 빈 소리가 붙어 와서 쉼이 늘 같아진다 → 잘라 내고 쉼은 pause_after 로만."""
    a = array.array("h", frames)
    step = rate // 100
    loud = [k for k in range(0, len(a), step) if max(map(abs, a[k:k + step])) > 180]
    if not loud:
        return frames
    lo = max(0, loud[0] - int(head * rate))
    hi = min(len(a), loud[-1] + step + int(tail * rate))
    return a[lo:hi].tobytes()


ROLE_VOICES = ch.P.get("role_voices") or {}


SPLIT_MIN = 7       # 이보다 짧은 토막은 다음 말에 붙여 읽힌다 (따로 읽히면 툭툭 끊겨 들림)
BREATH = {"?": 0.42, "…": 0.45, "!": 0.30, ".": 0.34}   # 대사 안에서 문장이 끝날 때 숨 쉬는 틈(초)


def talk_bits(quote):
    """대사 하나를 숨 쉬는 자리에서 나눈다 → [(말, 앞에 쉴 초)] (2026-12-31 핑포: 남자 목소리가 부자연스럽다 → 쉼 조절)."""
    body = quote.strip("“”").strip()
    lead = 0.40 if body.startswith("…") else 0.0   # 뜸 들이고 꺼내는 말
    body = body.lstrip("… ")
    raw = [x.strip() for x in re.findall(r"[^.?!…]+[.?!…]*", body) if re.search(r"[0-9A-Za-z가-힣]", x)]
    bits = []
    for x in raw:
        if bits and len(bits[-1]) < SPLIT_MIN:
            bits[-1] += " " + x
        else:
            bits.append(x)
    if len(bits) > 1 and len(bits[-1]) < SPLIT_MIN:
        last = bits.pop()
        bits[-1] += " " + last
    return [(x, lead if k == 0 else BREATH.get(bits[k - 1][-1], 0.34)) for k, x in enumerate(bits)] or [(quote, 0.0)]


def voice_pieces(text, voice, roles=None):
    """한 문장을 (글, 목소리, 높이, 빠르기, 앞에 쉴 초) 조각으로. 말끝이 . ? ! … 인 “ ” 만 대사로 본다(낱말 인용은 그대로).
    roles = {"할아버지": ["“대사”", ...], "남자": [...]} 에 있는 대사는 남자 목소리, 나머지 대사는 이야기 목소리를 조금 높게."""
    who = {q: r for r, qs in (roles or {}).items() for q in qs}
    out = []
    for x in re.split(r"(“[^”]*[.?!…]”)", text):
        if not re.search(r"[0-9A-Za-z가-힣]", x):
            continue
        gap = TALK_GAP if out else 0.0
        if not re.fullmatch(r"“[^”]*[.?!…]”", x):
            out.append((x.strip(), voice, ms.TTS_PITCH, ms.TTS_RATE, gap))
            continue
        how = ROLE_VOICES[who[x]] if who.get(x) in ROLE_VOICES else (voice, TALK_PITCH, ms.TTS_RATE)
        out += [(t, *how, max(gap, g) if k == 0 else g) for k, (t, g) in enumerate(talk_bits(x))]
    return out or [(text, voice, ms.TTS_PITCH, ms.TTS_RATE, 0.0)]


def speaker(text, roles=None):
    """이 문장을 읽는 사람 (목소리가 바뀌는 자리에 조금 더 쉬려고)."""
    q = re.match(r"\s*(“[^”]*”)", text)
    return next((r for r, qs in (roles or {}).items() if q and q.group(1) in qs), "")


def loudness(frames):
    """말소리가 있는 부분의 평균 크기."""
    a = array.array("h", frames)[::4]
    a = [x * x for x in a if abs(x) > 300]
    return (sum(a) / len(a)) ** 0.5 if a else 0.0


def louder(frames, gain):
    return array.array("h", [max(-32000, min(32000, int(x * gain))) for x in array.array("h", frames)]).tobytes()


def edge_voice(items, audio, rate, voice):
    """무료 edge-tts: 문장마다 따로 만들어 샘플 단위로 이어 붙인다 (정확한 시간표)."""
    # 2026-12-30: 무료 목소리 서버가 가끔 "No audio was received" 로 응답을 안 줘서, 500여 문장 중 하나만 3번 연속 막혀도
    #   전체가 실패하고 실패 메일이 갔음 → 동시 요청을 줄이고, 만든 문장은 보관해 다음 실행에서 이어 쓰고, 막힌 문장만 쉬었다가 다시.
    os.makedirs(CACHE, exist_ok=True)

    units, owner = [], []  # 실제로 읽힐 조각과, 그 조각이 속한 문장 번호
    for n, it in enumerate(items):
        for u in voice_pieces(it[0], voice, it[4] if len(it) > 4 else None):
            units.append(u); owner.append(n)

    def cached(i):
        key = "|".join(["edge", units[i][1], units[i][3], units[i][2], ms.speakable(units[i][0])])
        return os.path.join(CACHE, "edge_" + hashlib.sha1(key.encode("utf-8")).hexdigest() + ".mp3")

    def speak(i):
        keep = cached(i)
        if os.path.exists(keep):
            return True
        mp3 = os.path.join(WORK, f"a{i:04d}.mp3")
        try:
            ms.tts(units[i][0], units[i][1], mp3, units[i][2], units[i][3])
        except Exception:  # noqa: BLE001  (막힌 문장은 아래에서 모아서 다시)
            return False
        shutil.move(mp3, keep)
        return True

    t0 = time.time()
    todo = [i for i in range(len(units)) if not os.path.exists(cached(i))]
    print(f"[음성] edge {len(units)}개 중 새로 만들 것 {len(todo)}개")
    for turn, (workers, rest) in enumerate([(4, 0), (2, 30), (2, 60), (1, 120), (1, 180)]):
        if not todo:
            break
        if rest:
            print(f"[음성] 막힌 문장 {len(todo)}개 → {rest}초 쉬고 다시 ({turn}번째)")
            time.sleep(rest)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            ok = list(ex.map(speak, todo))
        todo = [i for i, good in zip(todo, ok) if not good]
    if todo:
        raise RuntimeError(f"음성 생성 실패: {len(todo)}문장 (나머지는 보관됨, 다음 실행에서 이어서 만듦) 예: {units[todo[0]][0][:40]}")

    def decode(i):
        wav = os.path.join(WORK, f"a{i:04d}.wav")
        to_wav(cached(i), wav)
        return wav

    with ThreadPoolExecutor(max_workers=4) as ex:
        wavs = list(ex.map(decode, range(len(units))))
    print(f"[음성] edge {len(wavs)}개 {time.time() - t0:.0f}초")
    times = []
    with wave.open(audio, "wb") as wo:
        wo.setnchannels(1); wo.setsampwidth(2); wo.setframerate(rate)
        cut = []
        for wv in wavs:
            with wave.open(wv, "rb") as wi:
                cut.append(trim_silence(wi.readframes(wi.getnframes()), rate))
        size = {}  # 목소리마다 크기가 달라서 이야기 목소리 크기에 맞춘다
        for v in {u[1] for u in units}:
            xs = [y for y in (loudness(c) for c, u in zip(cut, units) if u[1] == v) if y]
            size[v] = sum(xs) / len(xs) if xs else 0.0
        voiced = [[] for _ in items]
        for n, u, c in zip(owner, units, cut):
            if u[1] != voice and size[u[1]] and size.get(voice):
                c = louder(c, max(0.5, min(2.0, size[voice] / size[u[1]])))
            voiced[n].append((u[4], c))
        for it, bits in zip(items, voiced):
            frames = b"".join(b"\x00\x00" * int(g * rate) + c for g, c in bits)
            wo.writeframes(frames)
            wo.writeframes(b"\x00\x00" * int(it[1] * rate))
            times.append((len(frames) // 2 + int(it[1] * rate)) / rate)
        wo.writeframes(b"\x00\x00" * int(END_SECS * rate))
    return times


# ---------------------------------------------------------------- 제미나이 목소리 (2026-12-15 핑포 선택: 7번 Gacrux 성숙)
# 2.5 Flash TTS (출력 100만 개당 10달러). preview 모델은 종료 예정이라 정식 이름을 먼저 쓴다
GEMINI_MODELS = ("gemini-2.5-flash-tts", "gemini-2.5-flash-preview-tts")
# 2026-12-16 핑포 선택(목소리 3차 2번): "예순 후반 여성처럼"을 따라 쉰 소리를 내서 거칠었음 → 나이 흉내 없이 맑게
GEMINI_STYLE = ("다음 글을 라디오 사연 진행자가 듣는 분께 이야기를 들려주듯 읽어 주세요. "
                "목소리는 맑고 부드럽고 편안하게, 처음부터 끝까지 같은 목소리로 읽어 주세요. "
                "나이 든 목소리를 흉내 내지 말고, 쉰 소리나 갈라지는 소리, 떨리는 소리, 속삭이는 소리는 내지 마세요. "
                "긴장되는 대목에서도 목소리를 긁지 말고 속도와 쉼으로만 분위기를 살려 주세요. "
                "조금 느리게, 한 줄이 끝날 때마다 잠깐 쉬고, 글을 빼거나 덧붙이지 말고 그대로 읽어 주세요.")
# 한 번에 읽힐 양 (2026-12-16): 5분씩 길게 읽히면 목소리가 갈라지고 자막이 밀림, 3문장씩은 요청이 너무 많아
# 유료 1등급 하루 한도(TTS 100번/일, 10번/분)에 걸림 → 6문장·450자(약 1분 15초) 이하로 끊어 1시간 영상 ≈ 40~45번
# 처음 미리보기 때 쓴 말투 지시 (2026-12-16 첫 영상은 핑포 결정으로 이 목소리(보관본) 그대로 올림 → 대본 "gemini_style": "old")
GEMINI_STYLE_OLD = ("다음 글을 예순 후반의 한국 여성이 라디오에서 자기 인생 이야기를 들려주듯 읽어 주세요. "
                    "차분하고 따뜻하게, 조금 느리게, 한 줄이 끝날 때마다 자연스럽게 잠깐 쉬면서 읽어 주세요. "
                    "따옴표 안의 말은 그 사람 말투를 살려서 읽고, 글을 빼거나 덧붙이지 말고 그대로 읽어 주세요.")
CHUNK_CHARS = 450
CHUNK_SENTS = 6
MAX_REQUESTS = 90   # 키 하나당 하루 100번 — 키가 2개면 2배까지 (아래 gemini_voice 에서 키 수를 곱함)
CACHE = os.path.join(HERE, "_tts_cache")  # 이미 만든 덩어리 음성은 다시 돈 내고 만들지 않게 보관 (Actions 캐시)


class QuotaError(RuntimeError):
    pass


KEY_AT = [0]  # 지금 쓰는 키 번호 — 하루 한도가 끝나면 다음 프로젝트 키로 (2026-12-17: 프로젝트 2개 = 하루 200번)


def gemini_keys():
    ks = [os.environ.get(n, "").strip() for n in ("GEMINI_TTS_API_KEY", "GEMINI_TTS_API_KEY2")]
    ks = [k for k in ks if k]
    return ks or [x for x in [os.environ.get("GEMINI_API_KEY", "").strip()] if x]


class BlockedText(RuntimeError):
    """제미나이가 안전 필터로 읽기를 거절한 글 (2026-12-17: 물난리에 사람이 죽는 장면 덩어리가 PROHIBITED_CONTENT)."""


def gemini_tts(text, voice, dst, style=None):
    """글 한 덩어리 → 24kHz wav. 하루 한도가 끝나면 QuotaError."""
    import base64
    # 목소리 전용 유료 키가 있으면 그걸 쓴다 (블로그 글쓰기 무료 키와 따로, 2026-12-15)
    keys = gemini_keys()
    if not keys:
        raise RuntimeError("GEMINI_API_KEY 없음")
    key = keys[min(KEY_AT[0], len(keys) - 1)]
    body = {"contents": [{"parts": [{"text": (style or GEMINI_STYLE) + "\n\n" + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    last = ""
    for attempt in range(8):
        for model in GEMINI_MODELS:
            try:
                r = ms.requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                                     json=body, timeout=300)
            except Exception as e:  # noqa: BLE001
                last = str(e); continue
            if r.status_code == 404:
                continue
            if r.status_code == 402 and KEY_AT[0] + 1 < len(keys):  # 이 프로젝트 크레딧이 없으면 다음 키로
                KEY_AT[0] += 1
                print(f"[음성] 크레딧 없음 → {KEY_AT[0] + 1}번째 목소리 키로 바꿈")
                return gemini_tts(text, voice, dst, style)
            if r.status_code == 402:  # 선불 크레딧이 다 떨어짐 → 대본을 그대로 두고 다음에 (2026-12-15)
                raise QuotaError(f"제미나이 선불 크레딧 없음 (AI Studio에서 충전 필요): {r.text[:200]}")
            if r.status_code == 429:
                last = r.text[:300]
                if "PerDay" in r.text or "per day" in r.text.lower():
                    if KEY_AT[0] + 1 < len(keys):  # 다음 프로젝트 키로 넘어가서 바로 다시
                        KEY_AT[0] += 1
                        print(f"[음성] 하루 한도 → {KEY_AT[0] + 1}번째 목소리 키로 바꿈")
                        return gemini_tts(text, voice, dst, style)
                    raise QuotaError(f"제미나이 하루 한도: {last}")
                break  # 분당 한도 → 잠시 쉬고 다시
            if '"finishReason": "PROHIBITED_CONTENT"' in r.text or '"finishReason": "SAFETY"' in r.text:
                raise BlockedText(text[:80])  # 같은 글로 다시 해도 또 거절 → 요청 낭비 없이 바로 넘김
            try:
                part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(part["data"])
                with wave.open(dst, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
                return dst
            except Exception:  # noqa: BLE001
                last = f"{r.status_code} {r.text[:300]}"
        time.sleep(35)
    raise RuntimeError(f"제미나이 음성 실패: {last}")


def silences(wav):
    """(시작, 끝) 조용한 구간들."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "silencedetect=noise=-38dB:d=0.22", "-f", "null", "-"],
                       capture_output=True, text=True)
    out, st = [], None
    for ln in p.stderr.splitlines():
        if "silence_start:" in ln:
            st = float(ln.split("silence_start:")[1].split()[0])
        elif "silence_end:" in ln and st is not None:
            out.append((max(0.0, st), float(ln.split("silence_end:")[1].split()[0])))
            st = None
    return out


def split_times(wav, sents, rate):
    """덩어리 음성을 문장 n개로 나눌 시간: 가장 긴 쉼 n-1곳 → 모자라면 글자 수 비율."""
    with wave.open(wav, "rb") as wi:
        dur = wi.getnframes() / rate
    n = len(sents)
    if n == 1:
        return [dur]
    sil = [x for x in silences(wav) if 0.3 < (x[0] + x[1]) / 2 < dur - 0.3]
    cuts = sorted(sorted(sil, key=lambda x: -(x[1] - x[0]))[:n - 1], key=lambda x: x[0])
    if len(cuts) == n - 1:
        pts = [(a + b) / 2 for a, b in cuts]
    else:  # 쉼을 다 못 찾으면 글자 수 비율로
        tot = sum(len(x) for x in sents)
        acc, pts = 0, []
        for x in sents[:-1]:
            acc += len(x)
            pts.append(dur * acc / tot)
    edges = [0.0] + pts + [dur]
    return [edges[k + 1] - edges[k] for k in range(n)]


def gemini_voice(items, audio, rate, style=None):
    voice = ch.P.get("gemini_voice", "Gacrux")
    style = style or GEMINI_STYLE
    # 덩어리 나누기: 목차가 바뀌는 곳에서 끊고, 900자 안팎으로
    chunks, cur, size = [], [], 0
    for i, it in enumerate(items):
        if cur and (it[2] or size + len(it[0]) > CHUNK_CHARS or len(cur) >= CHUNK_SENTS):
            chunks.append(cur); cur, size = [], 0
        cur.append(i); size += len(it[0])
    if cur:
        chunks.append(cur)
    t0 = time.time()
    times = [0.0] * len(items)

    import hashlib
    os.makedirs(CACHE, exist_ok=True)
    texts = ["\n".join(ms.speakable(items[i][0]) for i in idx) for idx in chunks]
    keys = [hashlib.sha1(f"{voice}|{style}|{t}".encode()).hexdigest()[:20] for t in texts]
    need = sum(1 for k in keys if not os.path.exists(os.path.join(CACHE, k + ".wav")))
    print(f"[음성] 제미나이 덩어리 {len(chunks)}개 중 새로 만들 것 {need}개 (나머지는 보관된 음성)")
    if need > MAX_REQUESTS * max(1, len(gemini_keys())):
        raise QuotaError(f"요청이 {need}번 필요해 하루 한도(100번)를 넘을 수 있어 시작 전에 멈춤 — 대본을 나누거나 덩어리를 키워야 함")

    def make(k):
        idx = chunks[k]
        wav = os.path.join(WORK, f"g{k:03d}.wav")
        cached = os.path.join(CACHE, keys[k] + ".wav")
        if os.path.exists(cached):
            shutil.copy(cached, wav)
        else:
            try:
                gemini_tts(texts[k], voice, wav, style)
            except BlockedText:
                print(f"[음성] 덩어리 {k + 1} 안전 필터 거절 → 한 문장씩 다시")
                pieces = []
                for j, i in enumerate(idx):
                    pw = os.path.join(WORK, f"g{k:03d}_{j}.wav")
                    try:
                        gemini_tts(ms.speakable(items[i][0]), voice, pw, style)
                    except BlockedText:
                        print(f"[음성] 거절된 문장은 선희 목소리로: {items[i][0][:40]}")
                        mp3 = pw + ".mp3"
                        ms.tts(items[i][0], VOICE, mp3)
                        to_wav(mp3, pw)
                    pieces.append(pw)
                gap = os.path.join(WORK, "gap.wav")  # 문장 사이 쉼 (자막 시간 나누기용)
                ms.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anullsrc=r={rate}:cl=mono",
                        "-t", "0.5", gap])
                lst = os.path.join(WORK, f"g{k:03d}.txt")
                open(lst, "w").write("".join(f"file '{p_}'\nfile '{gap}'\n" for p_ in pieces))
                ms.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-ar", str(rate), "-ac", "1", wav])
            shutil.copy(wav, cached)
        trimmed = wav + ".t.wav"  # 앞뒤 조용한 부분 다듬기
        ms.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af",
                "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-45dB,areverse", "-ar", str(rate), "-ac", "1", trimmed])
        return trimmed, split_times(trimmed, [items[i][0] for i in idx], rate)

    done = [0]
    def job(k):
        r = make(k)
        done[0] += 1
        if done[0] % 20 == 0:
            print(f"[음성] 제미나이 {done[0]}/{len(chunks)}")
        return r
    with ThreadPoolExecutor(max_workers=2) as ex:  # 분당 10번 한도라 동시에 2개만
        results = list(ex.map(job, range(len(chunks))))
    with wave.open(audio, "wb") as wo:
        wo.setnchannels(1); wo.setsampwidth(2); wo.setframerate(rate)
        for idx, (trimmed, parts) in zip(chunks, results):
            with wave.open(trimmed, "rb") as wi:
                wo.writeframes(wi.readframes(wi.getnframes()))
            # 덩어리 사이 쉼: 목차가 끝나면 길게, 아니면 문장 사이만큼
            pad = items[idx[-1]][1]
            wo.writeframes(b"\x00\x00" * int(pad * rate))
            for i, d in zip(idx, parts):
                times[i] = d
            times[idx[-1]] += pad
        wo.writeframes(b"\x00\x00" * int(END_SECS * rate))
    print(f"[음성] 제미나이 {len(chunks)}번 요청, {time.time() - t0:.0f}초")
    return times


def build(script, out_path):
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK, exist_ok=True)
    # 1) 문장 목록: (문장, 뒤에 쉴 초, 목차 시작 표시)
    items = []  # [문장, 뒤에 쉴 초, 목차 시작 표시, 화면에 보일 목차]
    hook = [x for x in script.get("hook", []) if x.strip()]
    for s in hook:
        items.append([s, SENT_PAD, None, "", script.get("hook_voices")])
    for s in (GREETING, SUB_OPEN):
        items.append([s, SENT_PAD, None, ""])
    if items:
        items[-1][1] = PART_PAD
    for n, p in enumerate(script["parts"], 1):
        sents = [x.strip() for x in p["sentences"] if x.strip()]
        for k, s in enumerate(sents):
            items.append([s, PART_PAD if k == len(sents) - 1 else SENT_PAD, p["title"] if k == 0 else None,
                          f"{n}. {p['title']}", p.get("voices")])
    outro = [x for x in script.get("outro", []) if x.strip()]
    if not any("구독" in x for x in outro):
        outro.append(SUB_LINE)
    for s in outro:
        items.append([s, SENT_PAD, None, "마무리", script.get("outro_voices")])
    for cur, nxt in zip(items, items[1:]):  # 목차 끝(PART_PAD)은 그대로, 나머지는 내용에 맞게
        if cur[1] == SENT_PAD:
            cur[1] = pause_after(cur[0], nxt[0])
            now, then = (speaker(x[0], x[4] if len(x) > 4 else None) for x in (cur, nxt))
            if now != then:
                cur[1] = round(cur[1] + 0.12, 2)   # 남자 ↔ 이야기 목소리가 바뀔 때 한 박자 더
            elif now:
                cur[1] = max(cur[1], 0.65)         # 남자 혼자 길게 털어놓는 말은 천천히
    print(f"[대본] 문장 {len(items)}개, 글자 {sum(len(i[0]) for i in items):,}자")

    # 2)~3) 음성 + 시간표 (문장마다 몇 초 보여 줄지)
    rate = 24000
    audio = os.path.join(WORK, "voice.wav")
    engine = script.get("tts_engine") or ch.P.get("tts_engine", "edge")
    if engine == "gemini":
        times = gemini_voice(items, audio, rate, GEMINI_STYLE_OLD if script.get("gemini_style") == "old" else None)
    else:
        times = edge_voice(items, audio, rate, script.get("voice") or VOICE)
    marks, t = [], 0.0
    for it, dur in zip(items, times):
        if it[2]:
            marks.append((t, it[2]))
        t += dur
    with wave.open(audio, "rb") as wi:
        total = wi.getnframes() / rate
    print(f"[소리] {total / 60:.1f}분 ({engine})")

    # 4) 화면: 문장마다 그림 한 장, 보여 줄 시간만큼
    base = base_frame(script["title"])
    tart = scenes = None
    try:
        if not os.path.exists(os.path.join(HERE, "art_ready", str(script.get("art_ready") or "-"), "base_s0.jpg")):
            tart = art.thumb_art(script)
        scenes = art.scene_art(script, tart) if script.get("scenes") and tart else None
    except Exception as e:  # noqa: BLE001 — 그림이 안 돼도 업로드는 끊기지 않게
        print(f"[그림] 옛 화면으로 만듦: {e}")
    kept = os.path.join(HERE, "art_ready", str(script.get("art_ready") or "-"))
    if (script.get("thumb") or {}).get("image") and not (tart and scenes) and not os.path.exists(os.path.join(kept, "base_s0.jpg")):
        import datetime as dt   # 2026-12-31: 그림 무료 한도(아침 9시에 새로 참)가 바닥난 날 그림 없는 영상이 나갈 뻔함 → 시간이 넉넉하면 기다린다
        left = (dt.datetime.fromisoformat(script["publish_at"]) - dt.datetime.now(dt.timezone.utc)).total_seconds() / 3600 if script.get("publish_at") else 0
        if left > 14:
            raise QuotaError(f"그림을 못 만듦 — 공개까지 {left:.0f}시간 남아 다음 실행에서 다시 (목소리는 보관됨)")
    ext = "jpg" if scenes else "png"
    bases = [art_base(x, script["title"]) for x in scenes] if scenes else None
    kept = os.path.join(HERE, "art_ready", str(script.get("art_ready") or "-"))   # 이미 만든 영상에서 되살린 화면 바탕 (2026-12-31)
    if os.path.exists(os.path.join(kept, "base_s0.jpg")):
        load = lambda n: Image.open(os.path.join(kept, f"base_{n}.jpg")).convert("RGB")  # noqa: E731
        bases, ext = [load(f"s{k}") for k in range(len(script["parts"]) + 1)], "jpg"
    pos, part_of = 0, []
    for it in items:   # 문장마다 몇 번째 목차인지 (0 = 맨 앞, 마무리는 마지막 그림)
        if it[2]:
            pos += 1
        part_of.append(pos)
    if bases and os.path.exists(os.path.join(kept, "base_h0.jpg")):
        for i, n in [(k, f"h{k}") for k in range(len(hook))] + [(len(hook) + 2 + k, f"p{k}") for k in range(3)]:
            bases.append(load(n))
            part_of[i] = len(bases) - 1
    elif bases and tart:   # 클릭 직후: 썸네일 그림 → 문장마다 새 그림 → 인사 → 첫 목차 앞 문장도 새 그림 (2026-12-28)
        try:
            ops = art.opening_art(script, tart)
            slots = list(range(1, len(hook))) + list(range(len(hook) + 2, len(items)))
            if hook:
                bases.append(art_base(tart, script["title"]))
                part_of[0] = len(bases) - 1
            for i, im in zip(slots, ops):
                if im is not None:
                    bases.append(art_base(im, script["title"]))
                    part_of[i] = len(bases) - 1
        except Exception as e:  # noqa: BLE001
            print(f"[그림] 앞부분 그림 건너뜀: {e}")
    lst = os.path.join(WORK, "frames.txt")
    def draw(i):
        png = os.path.join(WORK, f"f{i:04d}.{ext}")
        if bases:
            art_frame(bases[part_of[i]], items[i][0], png, items[i][3])
        else:
            text_frame(base, items[i][0], png, items[i][3])
        return png
    with ThreadPoolExecutor(max_workers=2) as ex:
        pngs = list(ex.map(draw, range(len(items))))
    endp = os.path.join(WORK, f"end.{ext}")
    end_frame(base, endp)
    with open(lst, "w") as f:
        for png, dur in zip(pngs, times):
            f.write(f"file '{png}'\nduration {dur:.4f}\n")
        f.write(f"file '{endp}'\nduration {END_SECS:.4f}\nfile '{endp}'\n")
    t0 = time.time()
    ms.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio,
            "-vf", f"fps={FPS},scale=out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
            "-crf", "28", "-g", str(FPS * 10), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-t", f"{total:.2f}", "-movflags", "+faststart", out_path])
    print(f"[영상] {time.time() - t0:.0f}초, {os.path.getsize(out_path) / 1e6:.0f}MB")
    if (script.get("tts_engine") or ch.P.get("tts_engine", "edge")) == "gemini":
        tmp = out_path + ".m.mp4"  # 2026-12-16: 갈라지는 소리 방지 — 자음 강조·압축 없이 크기만 고르게
        ms.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_path, "-af", "highpass=f=70,loudnorm=I=-15:TP=-2:LRA=9",
                "-ar", "48000", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp])
        os.replace(tmp, out_path)
    else:
        ms.master_audio(out_path)
    thumb = os.path.join(WORK, "thumb.jpg")
    if os.path.exists(os.path.join(kept, "thumb_final.jpg")):
        shutil.copy(os.path.join(kept, "thumb_final.jpg"), thumb)
    elif tart:
        art.compose_thumb(tart, script["thumb"]["line1"], script["thumb"]["line2"], thumb)
    else:
        thumbnail(script.get("thumb_lines") or [script["title"]], thumb)
    return ms.duration(out_path), marks, thumb, pngs


def stamp(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def description(script, marks):
    lines = [script.get("description", "").strip(), "", "📌 목차", "0:00 시작"]
    lines += [f"{stamp(t)} {title}" for t, title in marks]
    lines += ["", SUB_TEXT, "", NOTICE]
    tags = " ".join("#" + x.lstrip("#").replace(" ", "") for x in script.get("tags", [])[:12])
    if tags:
        lines += ["", tags]
    return "\n".join(lines).strip()


def comment(script):
    body = (script.get("comment") or "").strip()
    return body + "\n\n" + SUB_TEXT


def set_thumbnail(vid, path):
    tok = ms.yt_access_token()
    with open(path, "rb") as f:
        r = ms.requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                             headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, data=f, timeout=60)
    if r.status_code >= 300:
        raise RuntimeError(f"썸네일 실패 {r.status_code}: {r.text[:200]}")


def schedule(vid, when_iso):
    """비공개로 올린 영상을 when_iso(예: 2026-12-16T20:30:00+09:00)에 자동 공개."""
    import datetime as dt
    when = dt.datetime.fromisoformat(when_iso)
    now = dt.datetime.now(dt.timezone.utc)
    if when <= now + dt.timedelta(minutes=3):
        status = {"privacyStatus": "public"}
    else:
        status = {"privacyStatus": "private", "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    status.update({"selfDeclaredMadeForKids": False, "containsSyntheticMedia": ms.SYNTH[0]})
    tok = ms.yt_access_token()
    r = ms.requests.put("https://www.googleapis.com/youtube/v3/videos?part=status",
                        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                        json={"id": vid, "status": status}, timeout=60)
    if r.status_code >= 300:
        raise RuntimeError(f"예약 실패 {r.status_code}: {r.text[:300]}")
    return when, status["privacyStatus"]


def unschedule(vid):
    """다시 만든 영상으로 바꿀 때 옛 예약 영상의 예약을 풀고 비공개로 둔다. 지우지 않으며, 이미 공개된 영상은 건드리지 않는다 (2026-12-31)."""
    api = "https://www.googleapis.com/youtube/v3/videos"
    head = {"Authorization": f"Bearer {ms.yt_access_token()}", "Content-Type": "application/json"}
    look = lambda: ms.requests.get(api, params={"part": "status", "id": vid}, headers=head, timeout=60).json()["items"][0]["status"]  # noqa: E731
    if look().get("privacyStatus") == "public":
        raise RuntimeError("이미 공개된 영상이라 그대로 둠")
    r = ms.requests.put(api, params={"part": "status"}, headers=head, timeout=60,
                        json={"id": vid, "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                                                    "containsSyntheticMedia": ms.SYNTH[0]}})
    if r.status_code >= 300:
        raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
    for _ in range(6):   # 유튜브가 바뀐 상태를 늦게 보여 줄 때가 있어 잠깐씩 기다려 확인
        time.sleep(10)
        st = look()
        if not st.get("publishAt"):
            break
    if st.get("publishAt") or st.get("privacyStatus") != "private":
        raise RuntimeError(f"예약이 안 풀림: {st}")
    data = json.load(open(LOG, encoding="utf-8"))
    for e in data:
        if e.get("video_id") == vid:
            e["privacy"] = "replaced"
    json.dump(data, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def log(entry):
    data = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else []
    data.append(entry)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    json.dump(data[-300:], open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def save_preview(name, video, thumb, pngs, desc):
    """미리보기: 썸네일 + 화면 4장 + 앞부분 3분 영상 + 설명란 (전체 영상은 Actions 보관함)."""
    os.makedirs(PREVIEW, exist_ok=True)
    shutil.copy(thumb, os.path.join(PREVIEW, f"{name}-thumb.jpg"))
    for k, i in enumerate([0, len(pngs) // 3, len(pngs) * 2 // 3, len(pngs) - 1]):
        Image.open(pngs[i]).convert("RGB").resize((960, 540), Image.LANCZOS).save(
            os.path.join(PREVIEW, f"{name}-screen{k + 1}.jpg"), quality=85)
    ms.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-t", "180", "-c", "copy",
            os.path.join(PREVIEW, f"{name}-first3min.mp4")])
    open(os.path.join(PREVIEW, f"{name}-description.txt"), "w", encoding="utf-8").write(desc)


BANK = os.path.join(HERE, "bank")
PUBLISH_HM = "20:00"  # 매일 저녁 8시 공개 (2026-12-16 핑포 결정: 밤 10시는 늦음)


def release_from_bank():
    """보관함(soknae/bank/YYYYMMDD.json)에서 오늘(한국 날짜) 이전 날짜 대본을 하나 꺼내 queue 로 (공개 시각 넣기).
    주 1회 몰아쓴 대본을 매일 한 편씩 내보낸다 (2026-12-16)."""
    import datetime as dt
    if os.environ.get("STORY_QUEUE"):  # 미리보기 실행에서는 꺼내지 않음
        return
    # 2026-12-17 핑포: "매일 업로드 끊기면 곤란, 항상 미리 대비" → 공개 하루 전에 미리 만들어 예약해 둔다.
    # 한도·안전 필터·예약 지연으로 실패해도 공개 전까지 하루 동안 다시 할 시간이 생긴다.
    ahead = (dt.datetime.utcnow() + dt.timedelta(hours=9 + 24)).strftime("%Y%m%d")
    for path in sorted(glob.glob(os.path.join(BANK, "*.json"))):
        day = os.path.basename(path)[:8]
        if day > ahead:
            break
        script = json.load(open(path, encoding="utf-8"))
        script.setdefault("publish_at", f"{day[:4]}-{day[4:6]}-{day[6:]}T{PUBLISH_HM}:00+09:00")
        os.makedirs(QUEUE, exist_ok=True)
        open(os.path.join(QUEUE, os.path.basename(path)), "w", encoding="utf-8").write(
            json.dumps(script, ensure_ascii=False, indent=2) + "\n")
        os.remove(path)
        print(f"[보관함] {os.path.basename(path)} 꺼냄 → {script['publish_at']} 공개")
        return


def pending_comments():
    """예약 공개된 영상에 고정 댓글이 아직 없으면 단다 (공개 전에는 댓글을 못 달아서 다음 실행에서, 2026-12-17)."""
    import datetime as dt
    if os.environ.get("DRY_RUN") == "1" or not os.path.exists(LOG):
        return
    data = json.load(open(LOG, encoding="utf-8"))
    now = dt.datetime.now(dt.timezone.utc)
    changed = False
    for e in data:
        if e.get("privacy") != "scheduled" or e.get("comment_done") or not e.get("video_id"):
            continue
        if e.get("file") == "20261216-story.json":  # 첫 영상은 공개 때 이미 댓글을 달았음
            continue
        if dt.datetime.fromisoformat(e["publish_at"]) > now:
            continue
        try:
            src = os.path.join(DONE, e["file"])
            script = json.load(open(src, encoding="utf-8")) if os.path.exists(src) else {}
            ms.yt_comment(e["video_id"], comment(script))
            e["comment_done"] = True
            changed = True
            print(f"[댓글] {e['video_id']} 고정 댓글 달음")
        except Exception as ex:  # noqa: BLE001
            print(f"[댓글] {e.get('video_id')}: {ex}")
    if changed:
        json.dump(data, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    os.makedirs(DONE, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    pending_comments()
    if not glob.glob(os.path.join(QUEUE, "*.json")):
        release_from_bank()
    files = sorted(glob.glob(os.path.join(QUEUE, "*.json")))
    if not files:
        print("대기 중인 사연 대본 없음")
        return 0
    failed = 0
    for path in files[:1]:  # 한 번에 한 편
        name = os.path.splitext(os.path.basename(path))[0]
        entry = {"file": os.path.basename(path), "at": time.strftime("%Y-%m-%d %H:%M")}
        try:
            script = json.load(open(path, encoding="utf-8"))
            entry["title"] = script["title"]
            video = os.path.join(OUT, f"{name}.mp4")
            secs, marks, thumb, pngs = build(script, video)
            entry["seconds"] = round(secs, 1)
            desc = description(script, marks)
            print(f"[완성] {name}: {secs / 60:.1f}분, 목차 {len(marks)}개")
            if os.environ.get("DRY_RUN") == "1":
                save_preview(name, video, thumb, pngs, desc)
                print(desc)
                entry["preview"] = True
                log(entry)
                os.makedirs(os.path.join(HERE, "preview_done"), exist_ok=True)
                shutil.move(path, os.path.join(HERE, "preview_done", os.path.basename(path)))
                continue
            vid, privacy = ms.yt_upload(video, script["title"], desc, script.get("tags", []), shorts=False)
            entry.update(video_id=vid, url=f"https://youtu.be/{vid}", privacy=privacy)
            print(f"[유튜브] 업로드 완료 ({privacy}): https://youtu.be/{vid}")
            try:
                set_thumbnail(vid, thumb)
            except Exception as e:  # noqa: BLE001
                entry["thumb_error"] = str(e)[:200]
                print(f"[썸네일] {e}")
            if script.get("publish_at"):
                import datetime as dt
                when, privacy = schedule(vid, script["publish_at"])
                entry.update(privacy="scheduled" if privacy == "private" else privacy, publish_at=script["publish_at"])
                print(f"[예약] {script['publish_at']} 공개")
                if script.get("replaces"):   # 새 영상이 예약된 뒤에만 옛 영상을 내린다
                    try:
                        unschedule(script["replaces"])
                        entry["replaced"] = script["replaces"]
                        print(f"[교체] 옛 영상 {script['replaces']} 예약 해제 → 비공개")
                    except Exception as e:  # noqa: BLE001
                        entry["replace_error"] = str(e)[:200]
                        print(f"[교체 실패] {e}")
                wait = (when - dt.datetime.now(dt.timezone.utc)).total_seconds() + 90
                if 0 < wait < 90 * 60:  # 공개될 때까지 기다렸다가 고정 댓글
                    time.sleep(wait)
                    privacy = "public"
            if privacy == "public":
                try:
                    ms.yt_comment(vid, comment(script))
                except Exception as e:  # noqa: BLE001
                    print(f"[댓글] {e}")
            shutil.move(path, os.path.join(DONE, os.path.basename(path)))
        except QuotaError as e:
            entry["error"] = "하루 무료 한도 — 대본은 그대로 두고 다음 실행에 다시 만듦: " + str(e)[:200]
            print(f"[보류] {name}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            entry["error"] = str(e)[:400]
            print(f"[실패] {name}: {e}")
        log(entry)
    return 1 if failed or warn_soon() else 0


def warn_soon():
    """미리 알림 (2026-12-17): ① 36시간 안에 공개할 대본이 아직 queue 에 남아 있음(못 만듦) ② 보관함+queue 대본이 3일 치보다 적음.
    작업을 실패로 끝내 GitHub 실패 메일이 가게 한다 (Claude 사용량을 쓰지 않는 알림)."""
    import datetime as dt
    if os.environ.get("DRY_RUN") == "1":
        return False
    now = dt.datetime.now(dt.timezone.utc)
    bad = False
    for path in glob.glob(os.path.join(QUEUE, "*.json")):
        try:
            when = dt.datetime.fromisoformat(json.load(open(path, encoding="utf-8")).get("publish_at", ""))
        except Exception:  # noqa: BLE001
            continue
        if when - now < dt.timedelta(hours=14):
            print(f"⚠️ [경고] {os.path.basename(path)} — {when:%m-%d %H:%M} 공개인데 아직 못 만듦 (한도·크레딧·안전 필터 확인)")
            bad = True
    # ② 대본이 다음 몰아쓰기(일요일 밤) 전까지 모자라는지 (2026-12-25 고침):
    #    예전엔 "3편 미만"이면 경고라, 일요일에 채우기 전 목·금·토마다 멀쩡한데도 실패 메일이 갔음.
    #    이제 내일부터 '다음 일요일 다음 날(월)'까지 날짜마다 대본(보관함·queue·이미 만든 것)이 있는지 본다.
    kst = (now + dt.timedelta(hours=9)).date()
    have = {os.path.basename(p)[:8] for d in (BANK, QUEUE, DONE) for p in glob.glob(os.path.join(d, "*.json"))}
    until = kst + dt.timedelta(days=(6 - kst.weekday()) % 7 + 1)  # 다음 일요일(오늘이 일요일이면 오늘) 다음 날 = 월
    missing = []
    day = kst + dt.timedelta(days=1)
    while day <= until:
        if day.strftime("%Y%m%d") not in have:
            missing.append(day.strftime("%m/%d"))
        day += dt.timedelta(days=1)
    if missing:
        print(f"⚠️ [경고] 다음 몰아쓰기 전까지 대본이 없는 날: {', '.join(missing)} (몰아쓰기 예약 작업 확인)")
        bad = True
    else:
        print(f"[대본] {until:%m/%d}(다음 몰아쓰기 다음 날)까지 대본 있음")
    return bad


if __name__ == "__main__":
    sys.exit(main())
