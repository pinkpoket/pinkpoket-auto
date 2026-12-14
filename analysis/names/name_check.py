#!/usr/bin/env python3
"""채널 이름 후보가 유튜브에 이미 있는지 확인 (2026-12-14, 사연 채널 이름 정하기).
1) 유튜브 채널 검색 화면(무료, 쿼터 안 씀)에서 비슷한 채널 이름·구독자 수
2) 핸들(@이름) 이 이미 쓰이는지 — Data API channels?forHandle (1 unit)
결과: analysis/names/result.json
"""
import json, os, re, urllib.parse
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
names = [l.strip() for l in open(os.path.join(HERE, "request.txt"), encoding="utf-8") if l.strip()]
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}

tok = ""
try:
    tok = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30).json().get("access_token", "")
except Exception as e:  # noqa: BLE001
    print("토큰 없음:", e)


def walk(o, out):
    if isinstance(o, dict):
        if "channelRenderer" in o:
            c = o["channelRenderer"]
            title = c.get("title", {}).get("simpleText", "")
            sub = (c.get("videoCountText") or c.get("subscriberCountText") or {}).get("simpleText", "")
            handle = (c.get("subscriberCountText") or {}).get("simpleText", "")
            out.append({"title": title, "id": c.get("channelId"), "info": [handle, sub]})
        for v in o.values():
            walk(v, out)
    elif isinstance(o, list):
        for v in o:
            walk(v, out)


def search(q):
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=EgIQAg%253D%253D"
    html = requests.get(url, headers=UA, timeout=30).text
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    if not m:
        return None
    out = []
    walk(json.loads(m.group(1)), out)
    return out[:10]


def handle_taken(h):
    if not tok:
        return None
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=30,
                     headers={"Authorization": f"Bearer {tok}"}, params={"part": "snippet", "forHandle": "@" + h}).json()
    return [it["snippet"]["title"] for it in r.get("items", [])]


res = []
for n in names:
    compact = n.replace(" ", "")
    hits = search(n)
    res.append({"name": n, "search": hits, "handle": compact, "handle_taken": handle_taken(compact)})
    print(n, "| 핸들:", res[-1]["handle_taken"], "| 검색:", [(h["title"], h["info"]) for h in (hits or [])[:5]])
json.dump(res, open(os.path.join(HERE, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
