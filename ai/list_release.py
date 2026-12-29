# -*- coding: utf-8 -*-
"""한 장 목록 쇼츠 보관함에서 꺼내기 (2026-12-01 핑포 결정, 명언작가 벤치마킹 시험).

CH=life  → life/shorts/listbank → life/shorts/queue → shorts-life.yml (인생ON 하루 1편, 한국 12:21, 창 12~14시)
CH=salim → shorts/listbank      → shorts/queue      → shorts.yml      (살림 하루 2편, 한국 09:21·20:21, 창 9~11시·20~22시
                                                                       — 2026-12-03 핑포 결정)
life-timer 가 시간에 맞춰 부른다. 창 밖이거나 그 창 몫을 이미 올렸으면 건너뛴다.
보관함이 비면 Gemini 가 한 편 대신 쓴다 (키가 있을 때).
"""
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ai"))
os.environ.setdefault("GEMINI_API_KEY", "")
import gemini_write as gw  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
CFG = {
    "life": {"bank": "life/shorts/listbank", "queue": "life/shorts/queue", "log": "life/data/shorts_log.json",
             "next": "shorts-life.yml", "win": [(12, 14)], "name": "인생ON", "gap": 180},  # 2026-12-27 핑포 결정: 다시 하루 1편 12:21 (12-25~27 하루 2편은 5편 11~73회), 앞 쇼츠와 3시간 띄우려고 창 안에서 기다릴 수 있음
    "salim": {"bank": "shorts/listbank", "queue": "shorts/queue", "log": "data/shorts_log.json",
              "next": "shorts.yml", "win": [(9, 11), (20, 22)], "name": "살림"},
}


def out(k, v):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{k}={v}\n")


def count_today(c):
    """오늘(한국) 대기열·완료 폴더에 있는 목록 쇼츠 수."""
    n = 0
    for d in (c["queue"], c["queue"].replace("queue", "done")):
        for f in glob.glob(str(ROOT / d / f"{NOW:%Y%m%d}-*.json")):
            if (gw.load(f, {}) or {}).get("format") == "list":
                n += 1
    return n


def busy(c):
    """앞 쇼츠와 너무 붙는지: 대기열에 일반 쇼츠가 만들어지는 중이거나, 마지막 업로드가 gap 분 안이면 남은 분(int), 아니면 0.
    (2026-12-24 핑포 결정: 12-21 아침 쇼츠가 제작 실패 뒤 12:25 에 다시 올라가 12:24 목록 쇼츠와 1분 차이 → 7회·317회로 둘 다 묻힘)"""
    for f in glob.glob(str(ROOT / c["queue"] / "*.json")):
        if (gw.load(f, {}) or {}).get("format") != "list":
            return c["gap"]
    log = gw.load(ROOT / c["log"], []) or []
    now = dt.datetime.now(dt.timezone.utc)
    worst = 0
    for e in log[-5:]:
        try:
            t = dt.datetime.strptime(str(e.get("at", ""))[:16], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
        left = c["gap"] - (now - t).total_seconds() / 60
        if left > 0:
            worst = max(worst, int(left) + 1)
    return worst


def wait_gap(c, hi=None):
    """앞 쇼츠와 gap 분이 될 때까지 기다린다 (창이 닫히기 전까지). 기다려도 창 안에 못 맞추면 False."""
    import subprocess
    import time
    while True:
        left = busy(c)
        now = dt.datetime.now(KST)
        if not left:
            return True
        hi = hi if hi is not None else c["win"][0][1]
        if (now + dt.timedelta(minutes=min(left, 30))).hour > hi:
            print(f"앞 쇼츠와 3시간을 띄우면 창({hi}시 59분)을 넘겨서 오늘은 건너뜀 — 대본은 보관함에 그대로 둠")
            return False
        print(f"앞 쇼츠와 너무 붙어서 기다림 (지금 한국 {now:%H:%M}, 약 {left}분 남음)")
        time.sleep(min(left, 10) * 60)
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"], cwd=ROOT, check=False)


def main():
    ch = os.environ.get("CH", "life")
    c = CFG[ch]
    # ⏸ 2026-12-29 핑포 결정: 인생ON 목록 쇼츠 쉬기 (12-20 뒤 중간값 77회). life/PAUSE_LIST 첫 줄 날짜(한국)부터 다시 올림. 살림은 그대로
    pf = ROOT / "life/PAUSE_LIST"
    if ch == "life" and pf.exists() and f"{NOW:%Y-%m-%d}" < pf.read_text(encoding="utf-8").split()[0]:
        print("⏸ 인생ON 목록 쇼츠 쉬는 중 — 건너뜀")
        return
    if os.environ.get("AUTO") == "1":
        i = next((k for k, (lo, hi) in enumerate(c["win"]) if lo <= NOW.hour <= hi), None)
        if i is None:
            print(f"창 밖 (지금 한국 {NOW:%H:%M}, 창 {c['win']}) — 건너뜀")
            return
        n = count_today(c)
        if n > i:
            print(f"이번 창({i + 1}번째) 몫은 이미 올렸거나 만드는 중 (오늘 {n}편) — 건너뜀")
            return
    if c.get("gap") and not wait_gap(c, next((h for lo, h in c["win"] if lo <= NOW.hour <= h), None)):
        return
    q = ROOT / c["queue"]
    q.mkdir(parents=True, exist_ok=True)
    dst = q / f"{dt.datetime.now(KST):%Y%m%d-%H%M}.json"
    b = sorted(glob.glob(str(ROOT / c["bank"] / "*.json")))
    if b:
        shutil.move(b[0], dst)
        print("꺼냄:", os.path.basename(b[0]), "→", dst.relative_to(ROOT), f"(남은 {len(b) - 1}편)")
        if len(b) - 1 <= 1:
            gw.telegram(f"[{c['name']}] 한 장 목록 쇼츠 보관함이 거의 비었어요 ({len(b) - 1}편 남음).")
    elif os.environ.get("GEMINI_API_KEY"):
        print("보관함이 비어 Gemini 가 한 편 씀")
        d = gw.list_short(ch, gw.pick_models("flash"))
        gw.save(dst, d)
    else:
        print("보관함이 비어 이번엔 쉼")
        return
    out("next", c["next"])


if __name__ == "__main__":
    main()
