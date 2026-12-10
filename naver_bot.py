#!/usr/bin/env python3
"""네이버 블로그 원고용 사진·쿠팡 링크 준비 (GitHub Actions 에서 실행).

naver/jobs/ID.json  : {"images": [{"prompt": "english"}...], "coupang_keywords": [...]}
  → 글 본문은 저장소에 올리지 않는다 (네이버 유사문서 방지). 사진 프롬프트·상품 검색어만.
결과: images/naver/ID-N.jpg, naver/jobs/ID.result.json
  {"images": [jsDelivr 주소...], "products": [{"name","url"}...]}
"""
import glob
import json
import os
import subprocess
import time

import coupang_api
import make_images

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "images", "naver")
REPO = "pinkpoket/pinkpoket-auto"


# 여행 블로그(핑포 트립) 원고 사진: 살림용 집 안 스타일 대신 여행 사진 스타일 (2026-12-05 핑포 요청: 고퀄리티)
TRAVEL_STYLES = [
    "professional travel photography, golden hour, rich natural colors, wide angle, sharp focus, high detail",
    "editorial travel magazine photo, soft morning light, shallow depth of field, cinematic composition",
    "scenic landscape photo, clear winter daylight, crisp air, deep blue sky, ultra detailed, 35mm lens",
    "cozy travel mood photo, warm evening light, soft bokeh, calm atmosphere, high resolution",
]
TRAVEL_TAIL = "photorealistic, no people, no faces, no text, no letters, no signs, no logos, no watermark"
STEPS = 8  # flux-1-schnell 최대 단계 = 가장 선명 (네이버 원고는 사진이 핵심이라 최고 화질)


def style_of(jid, i):
    if "-t" in jid:
        return f"{TRAVEL_STYLES[(i + len(jid)) % len(TRAVEL_STYLES)]}, {TRAVEL_TAIL}"
    return None  # 살림 원고: 채널 기본 스타일


# 2026-12-10 핑포 결정: 여행 원고(-t) 사진은 살림 계정 대신 거의 안 쓰이는 인생ON 쪽 Cloudflare 계정으로.
# (12-10 오전 살림 계정 하루 무료 한도 10,000 neurons 가 바닥 — 네이버 살림·여행, 살림 구글 블로그·쇼츠가 한 계정을 나눠 씀)
MAIN_CF = (os.environ.get("CF_ACCOUNT_ID", "").strip(), os.environ.get("CF_API_TOKEN", "").strip())
TRAVEL_CF = (os.environ.get("TRAVEL_CF_ACCOUNT_ID", "").strip(), os.environ.get("TRAVEL_CF_API_TOKEN", "").strip())


def accounts(jid):
    """이 원고가 차례로 쓸 Cloudflare 계정. 여행은 여행용 계정 먼저, 한도가 끝나면 살림 계정."""
    out = []
    if "-t" in jid and all(TRAVEL_CF):
        out.append(("travel", TRAVEL_CF))
    if all(MAIN_CF):
        out.append(("main", MAIN_CF))
    return out


def use(cf):
    os.environ["CF_ACCOUNT_ID"], os.environ["CF_API_TOKEN"] = cf


def main():
    os.makedirs(OUT, exist_ok=True)
    quota_out = set()  # 하루 무료 한도(4006)가 끝난 계정은 AI 시도 없이 넘김 → naver_stock.py 가 무료 사진으로 채움
    for job in sorted(glob.glob(os.path.join(ROOT, "naver", "jobs", "*.json"))):
        if job.endswith(".result.json") or os.path.exists(job[:-5] + ".result.json"):
            continue
        jid = os.path.basename(job)[:-5]
        obj = json.load(open(job, encoding="utf-8"))
        files = []
        for i, it in enumerate((obj.get("images") or [])[:3], 1):
            path = os.path.join(OUT, f"{jid}-{i}.jpg")
            done = False
            for name, cf in accounts(jid):
                if done or name in quota_out:
                    continue
                use(cf)
                for attempt in range(3):
                    try:
                        make_images.fetch(str(it.get("prompt", "")), path, i + attempt,
                                          style=style_of(jid, i), steps=STEPS)
                        files.append(path)
                        done = True
                        if name != "main":
                            print(f"[네이버 사진] {jid} #{i}: 여행용 계정으로 만듦")
                        break
                    except Exception as e:  # noqa: BLE001
                        print(f"[네이버 사진] {jid} #{i} 실패({name}): {e}")
                        if "4006" in str(e) or "daily free allocation" in str(e):
                            quota_out.add(name)  # 2026-12-05: 한도 초과에 15초씩 재시도하다 20분 제한에 걸려 결과가 안 올라왔음
                            break
                        if attempt < 2:
                            time.sleep(15)  # 잠깐 몰린 요청(429 등)은 조금 기다리면 풀리는 경우가 많음
        products = []
        try:
            products = coupang_api.pick(obj.get("coupang_keywords") or [], count=2,
                                        sub_id=os.environ.get("COUPANG_SUB_ID", "").strip())
        except Exception as e:  # noqa: BLE001
            print(f"[쿠팡] {e}")
        if files:
            subprocess.run(["git", "add", OUT], check=False)
            subprocess.run(["git", "commit", "-q", "-m", f"네이버 원고 사진 {jid}"], check=False)
        sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        res = {"images": [f"https://cdn.jsdelivr.net/gh/{REPO}@{sha}/images/naver/{os.path.basename(f)}" for f in files],
               "products": products}
        json.dump(res, open(job[:-5] + ".result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"[네이버] {jid}: 사진 {len(files)}장, 상품 {len(products)}개")


if __name__ == "__main__":
    main()
