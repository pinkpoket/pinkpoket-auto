# -*- coding: utf-8 -*-
"""인생ON 업로드 점검 (2026-12-09 핑포 요청: "쇼츠가 하루 넘게 안 올라가면 알림줘").

하루 두 번(한국 13시대·21시대) GitHub 이 돌린다. 문제가 있을 때만 텔레그램으로 알린다.
  - 쇼츠: 마지막 공개 쇼츠가 14시간 넘게 없음 (하루 3편: 07:21 · 12:21 · 18:21)
  - 긴 영상: 13시 점검 때 오늘 7시 편, 21시 점검 때 오후 4시 편까지 안 올라감, 마지막 긴 영상이 20시간 넘게 없음
  - 대기열에 2시간 넘게 걸린 대본 (제작 실패)
  - 최근 기록의 오류
  - 보관함이 거의 빔
TEST=1 이면 문제가 없어도 "시험 알림"을 보낸다.
"""
import datetime as dt
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ai"))
os.environ.setdefault("GEMINI_API_KEY", "")
import gemini_write as gw  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)


def load(p):
    try:
        return json.load(open(ROOT / p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []


def kst(at):
    """기록의 at 은 UTC "YYYY-MM-DD HH:MM"."""
    try:
        return dt.datetime.strptime(str(at)[:16], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).astimezone(KST)
    except ValueError:
        return None


def last_ok(log):
    for e in reversed(log):
        if e.get("url") and not e.get("error"):
            t = kst(e.get("at"))
            if t:
                return t, e
    return None, None


def stuck(qdir, hours=2):
    out = []
    for f in glob.glob(str(ROOT / qdir / "*.json")):
        name = os.path.basename(f)
        try:
            t = dt.datetime.strptime(name[:13], "%Y%m%d-%H%M").replace(tzinfo=KST)
        except ValueError:
            continue
        if (NOW - t).total_seconds() > hours * 3600:
            out.append(name)
    return out


def main():
    probs = []
    s_log, l_log = load("life/data/shorts_log.json"), load("life/data/long_log.json")

    t, e = last_ok(s_log)
    if not t or (NOW - t).total_seconds() > 14 * 3600:
        h = int((NOW - t).total_seconds() // 3600) if t else 0
        probs.append(f"🔴 쇼츠가 {h}시간째 안 올라왔어요 (마지막: {t:%m/%d %H:%M} 「{(e or {}).get('title', '')[:25]}」)" if t
                     else "🔴 쇼츠 기록을 못 읽었어요")

    t, e = last_ok(l_log)
    if NOW.hour >= 13:
        today = [x for x in l_log if x.get("url") and not x.get("error")
                 and kst(x.get("at")) and kst(x.get("at")).date() == NOW.date()]
        need = 2 if NOW.hour >= 17 else 1  # 7시 편 + 오후 4시 편 (2026-12-13)
        if len(today) < need:
            probs.append(f"🔴 오늘 긴 영상이 {len(today)}편만 올라갔어요 (지금쯤 {need}편이어야 해요: 7시·오후 4시)")
    if not t or (NOW - t).total_seconds() > 20 * 3600:
        probs.append(f"🔴 긴 영상이 마지막으로 올라간 지 오래됐어요 (마지막: {t:%m/%d %H:%M})" if t else "🔴 긴 영상 기록을 못 읽었어요")

    for q in ("life/shorts/queue", "life/long/queue"):
        st = stuck(q)
        if st:
            probs.append(f"🟠 {q} 에 대본이 2시간 넘게 걸려 있어요: {', '.join(st)} (제작 실패 가능성)")

    since = NOW - dt.timedelta(hours=14)
    for name, log in (("쇼츠", s_log), ("긴 영상", l_log)):
        for x in log[-8:]:
            k = kst(x.get("at"))
            if x.get("error") and k and k > since:
                probs.append(f"🟠 {name} 오류 ({k:%m/%d %H:%M}): {str(x['error'])[:120]}")

    nb = len(glob.glob(str(ROOT / "life/shorts/bank/*.json")))
    nl = len(glob.glob(str(ROOT / "life/long/bank/*.json")))
    nli = len(glob.glob(str(ROOT / "life/shorts/listbank/*.json")))
    if nb <= 2 or nl <= 2 or nli <= 1:
        probs.append(f"🟡 보관함이 거의 비었어요 (쇼츠 {nb} · 긴 영상 {nl} · 목록 쇼츠 {nli}편)")

    if probs:
        msg = "[인생ON 점검] 업로드에 문제가 있어요\n" + "\n".join(probs) + "\n→ Claude 에게 '인생ON 점검 알림 봤어, 고쳐줘' 라고 말해 주세요."
    elif os.environ.get("TEST") == "1":
        msg = f"[인생ON 점검] 시험 알림이에요 ✅ 지금은 문제없어요 (보관함 쇼츠 {nb} · 긴 영상 {nl} · 목록 쇼츠 {nli}편). 앞으로 문제가 있을 때만 이렇게 알려 드려요."
    else:
        print("문제 없음")
        return
    print(msg)
    gw.telegram(msg)


if __name__ == "__main__":
    main()
