#!/usr/bin/env python3
"""인생ON '많이 들으신 이야기' 재생목록 (2026-12-28, 4,000시간 목표).

실제 시청 시간(analytics.json 의 watch_hours)이 긴 긴 영상 순서로 재생목록을 만들고 채운다.
한 편이 끝나면 다음 히트편이 저절로 이어지게 하려는 것. 이미 든 영상은 다시 넣지 않는다.
결과: life/data/playlist.json {"id", "videos"}
"""
import json
import os
import time

import analytics as A
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "playlist.json")
API = "https://www.googleapis.com/youtube/v3/"
N = 20

tok, _ = A.token()
h = {"Authorization": f"Bearer {tok}"}
me = requests.get(API + "channels", params={"part": "id", "mine": "true"}, headers=h, timeout=30).json()["items"][0]["id"]
if me != A.WANT:
    raise SystemExit(f"연결된 채널({me})이 인생ON 이 아니에요")
hours = {v["id"]: v.get("watch_hours") or 0 for v in json.load(open(A.OUT, encoding="utf-8"))["videos"]}
logs = json.load(open(os.path.join(HERE, "data", "long_log.json"), encoding="utf-8"))
top = sorted((x["video_id"] for x in logs if x.get("privacy") == "public" and hours.get(x.get("video_id"), 0) > 0),
             key=lambda i: -hours[i])[:N]
data = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
if not data.get("id"):
    r = requests.post(API + "playlists?part=snippet,status", headers=h, timeout=30, json={
        "snippet": {"title": "가장 많이 들으신 인생 이야기 | 이어 듣기", "defaultLanguage": "ko",
                    "description": "인생ON에서 가장 많이 들으신 이야기를 모았어요. 틀어 두시면 다음 이야기가 저절로 이어집니다."},
        "status": {"privacyStatus": "public"}})
    if not r.ok:
        raise SystemExit(f"재생목록 만들기 실패 {r.status_code}: {r.text[:300]}")
    time.sleep(8)  # 막 만든 재생목록에 바로 넣으면 409 가 난다
    data = {"id": r.json()["id"], "videos": []}
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, vid in enumerate(top):
    if vid in data["videos"]:
        continue
    r = requests.post(API + "playlistItems?part=snippet", headers=h, timeout=30, json={
        "snippet": {"playlistId": data["id"], "position": min(k, len(data["videos"])), "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    print(vid, hours[vid], "넣음" if r.ok else r.text[:200])
    if r.ok:
        data["videos"].append(vid)
json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("재생목록:", data["id"], len(data["videos"]), "편")
