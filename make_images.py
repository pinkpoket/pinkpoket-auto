#!/usr/bin/env python3
"""아직 발행 안 된 글(또는 수정 대기 글)의 이미지를 무료 AI로 만들어 images/ 에 저장한다.

1순위: Cloudflare Workers AI (무료 하루 한도, GitHub 변수 CF_ACCOUNT_ID + 비밀값 CF_API_TOKEN 필요)
(pollinations 는 유료화되어 쓰지 않음)

글 JSON 의 "images": [{"prompt": "english prompt", "alt": "..."}] (최대 2개)를 읽는다.
만든 파일은 워크플로가 커밋하고, blog_bot.py 가 jsDelivr 주소로 글에 넣는다.
실패해도 글 발행은 막지 않는다(이미지 없이 올라간다).
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import blog_bot as bb
import channel as ch

STYLE = ch.P["image_style"]


def style_for(seed):
    styles = ch.P.get("image_styles") or [""]
    return styles[seed % len(styles)]


def fetch_cloudflare(prompt, path, seed, style=None, steps=6):
    account = os.environ.get("CF_ACCOUNT_ID", "").strip()
    token = os.environ.get("CF_API_TOKEN", "").strip()
    if not account or not token:
        raise RuntimeError("Cloudflare 설정 없음")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    tail = f"{style_for(seed)}, {STYLE}" if style is None else style
    body = json.dumps({"prompt": f"{prompt}, {tail}"[:1500], "steps": steps}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": bb.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            res = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
    img = (res.get("result") or {}).get("image")
    if not img:
        raise RuntimeError(f"Cloudflare 응답에 이미지 없음: {str(res)[:200]}")
    data = base64.b64decode(img)
    if len(data) < 20000:
        raise RuntimeError("이미지가 너무 작음")
    with open(path, "wb") as f:
        f.write(data)


def fetch(prompt, path, seed, style=None, steps=6):
    # pollinations 는 유료화(402)되어 Cloudflare 만 쓴다.
    # style=None 이면 채널 기본 스타일(살림 집 안 사진), 아니면 그 문구만 붙인다 (여행 원고 등).
    return fetch_cloudflare(prompt, path, seed, style, steps)


def fetch_pollinations(prompt, path, seed):
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(f"{prompt}, {STYLE}")
           + f"?width=1200&height=675&nologo=true&seed={seed}")
    req = urllib.request.Request(url, headers={"User-Agent": bb.USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
        ctype = resp.headers.get("Content-Type", "")
    if "image" not in ctype or len(data) < 20000:
        raise RuntimeError(f"이미지가 아님({ctype}, {len(data)} bytes)")
    with open(path, "wb") as f:
        f.write(data)


def main():
    os.makedirs(bb.IMAGES_DIR, exist_ok=True)
    state = bb.load_state()
    made = 0
    queue = ch.path("data", "update_queue.txt")
    queued = []
    # 새 글 발행 워크플로는 SKIP_QUEUE=1 로 수정 큐 사진을 건드리지 않는다 (수정 워크플로와 같은 사진을 동시에 만들어 충돌 나는 것 막기)
    if os.path.exists(queue) and os.environ.get("SKIP_QUEUE", "").strip() != "1":
        queued = [l.strip() for l in open(queue, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if not (os.environ.get("CF_ACCOUNT_ID", "").strip() and os.environ.get("CF_API_TOKEN", "").strip()):
        print("[이미지] Cloudflare 설정이 없어 이미지 없이 진행합니다.")
        return 0
    for name in bb.pending_posts(state) + queued:
        try:
            obj = bb.read_post(name)
        except Exception:  # noqa: BLE001
            continue
        for idx, item in enumerate((obj.get("images") or [])[:1]):
            prompt = str(item.get("prompt", "")).strip()
            path = os.path.join(bb.IMAGES_DIR, bb.image_file(name, idx))
            if not prompt or os.path.exists(path):
                continue
            seed = int(bb.hashlib.md5(f"{name}{idx}".encode()).hexdigest()[:6], 16)
            for attempt in range(2):
                try:
                    fetch(prompt, path, seed + attempt)
                    made += 1
                    print(f"[이미지] {os.path.basename(path)} 저장")
                    break
                except Exception as e:  # noqa: BLE001
                    print(f"[이미지] {name} #{idx + 1} 실패({attempt + 1}/2): {e}")
                    time.sleep(10)
    print(f"[이미지] 새로 만든 이미지 {made}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
