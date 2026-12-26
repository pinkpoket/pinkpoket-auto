"""올라간 영상의 썸네일만 바꾼다: soknae/thumbs/set.json = {"영상ID": "soknae/thumbs 안의 그림 파일"} (2026-12-26)."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_story as m  # noqa: E402

LOG = os.path.join(HERE, "data", "rethumb_log.json")
log = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else {}
bad = 0
for vid, name in json.load(open(os.path.join(HERE, "thumbs", "set.json"), encoding="utf-8")).items():
    if log.get(vid, {}).get("file") == name:
        continue
    try:
        m.set_thumbnail(vid, os.path.join(HERE, "thumbs", name))
        log[vid] = {"file": name, "at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())}
        print(f"[썸네일] {vid} ← {name}")
    except Exception as e:  # noqa: BLE001
        bad += 1
        print(f"[실패] {vid}: {e}")
json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sys.exit(1 if bad else 0)
