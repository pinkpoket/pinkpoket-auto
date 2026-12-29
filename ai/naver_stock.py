# -*- coding: utf-8 -*-
"""네이버 원고 사진이 0장일 때(Cloudflare 무료 한도 초과) Pixabay 무료 사진으로 채운다.

여행 원고 실제 장소 사진 (2026-12-29 핑포 요청 — 인기 여행 블로그처럼 바나힐·호이안 같은 실제 장소가 보이게):
작업 파일에 "images" 없이 "real": [{"stock": "golden bridge danang"}, ...] (최대 6개)만 넣으면
AI 사진을 만들지 않고(naver_bot.py 는 "images" 만 봄) 이 스크립트가 Pixabay 에서 실제 사진을 찾아 ID-N.jpg 로 올린다.
"""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("PIXABAY_API_KEY", "").strip()
STOP = set("a an the of in on at by with and or for to from no text logo people person realistic photo soft light "
           "lighting bright clean cozy tidy small modern minimal apartment interior centered close up natural "
           "warm sunlight daylight morning style shot view inside".split())
REPO = "pinkpoket/pinkpoket-auto"


def query(prompt):
    words = [w for w in re.findall(r"[a-z]+", prompt.lower()) if w not in STOP and len(w) > 2]
    return words[:4]


def search(words):
    for n in (len(words), 2, 1):
        q = " ".join(words[:n])
        if not q:
            continue
        r = requests.get("https://pixabay.com/api/", timeout=30, params={
            "key": KEY, "q": q, "image_type": "photo", "orientation": "horizontal",
            "safesearch": "true", "per_page": 30, "lang": "en", "min_width": 1280})
        hits = [h for h in r.json().get("hits", [])
                if not PEOPLE & {t.strip() for t in h.get("tags", "").split(",")}]
        if hits:
            return hits
    return []


PEOPLE = {"woman", "women", "man", "men", "girl", "boy", "model", "portrait", "people", "person", "child",
          "baby", "face", "female", "male", "fashion", "selfie", "couple", "family", "hand", "hands"}


def main():
    if not KEY:
        return
    bf = Path("/tmp/naver_body.json")
    if bf.exists():  # Gemini 원고 (ai-write.yml)
        paths = [str(ROOT / f"naver/jobs/{json.loads(bf.read_text(encoding='utf-8'))['id']}.result.json")]
    else:  # Claude 원고 (naver.yml): 오늘 만든 작업 중 사진 0장인 것
        import datetime as dt
        today = (dt.datetime.utcnow() + dt.timedelta(hours=9)).strftime("%Y%m%d")
        # 오늘 + 미리 쓰기(발행 예정 날짜가 미래인 작업)도 채운다 (2026-12-05 미리 쓰기에서 12-07·08 작업이 0장으로 남았음)
        paths = sorted(p for p in glob.glob(str(ROOT / "naver/jobs/*.result.json"))
                       if os.path.basename(p)[:8].isdigit() and os.path.basename(p)[:8] >= today)
    for res_path in paths:
        res = json.loads(Path(res_path).read_text(encoding="utf-8"))
        if res.get("images"):
            continue
        job = json.loads(Path(res_path.replace(".result.json", ".json")).read_text(encoding="utf-8"))
        jid = os.path.basename(res_path)[:-12]
        used, files = set(), []
        items = job.get("real")[:6] if job.get("real") else job.get("images", [])[:3]
        for i, it in enumerate(items, 1):
            words = str(it.get("stock", "")).lower().split() or query(it.get("prompt", ""))
            for h in search(words):
                if h["id"] in used:
                    continue
                used.add(h["id"])
                out = ROOT / f"images/naver/{jid}-{i}.jpg"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(requests.get(h["largeImageURL"], timeout=60).content)
                files.append(out)
                print(f"[Pixabay] {jid} #{i}: {h['tags']}")
                break
        if not files:
            continue
        subprocess.run(["git", "add", *map(str, files)], cwd=ROOT, check=False)
        subprocess.run(["git", "commit", "-q", "-m", f"네이버 원고 사진 {jid} (Pixabay)"], cwd=ROOT, check=False)
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        res["images"] = [f"https://cdn.jsdelivr.net/gh/{REPO}@{sha}/images/naver/{f.name}" for f in files]
        Path(res_path).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
