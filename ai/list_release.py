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
             "next": "shorts-life.yml", "win": [(12, 14)], "name": "인생ON"},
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


def main():
    ch = os.environ.get("CH", "life")
    c = CFG[ch]
    if os.environ.get("AUTO") == "1":
        i = next((k for k, (lo, hi) in enumerate(c["win"]) if lo <= NOW.hour <= hi), None)
        if i is None:
            print(f"창 밖 (지금 한국 {NOW:%H:%M}, 창 {c['win']}) — 건너뜀")
            return
        n = count_today(c)
        if n > i:
            print(f"이번 창({i + 1}번째) 몫은 이미 올렸거나 만드는 중 (오늘 {n}편) — 건너뜀")
            return
    q = ROOT / c["queue"]
    q.mkdir(parents=True, exist_ok=True)
    dst = q / f"{NOW:%Y%m%d-%H%M}.json"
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
