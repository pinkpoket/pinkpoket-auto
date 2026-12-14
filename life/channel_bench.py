#!/usr/bin/env python3
"""채널 하나 벤치마킹 (읽기만, 공개 정보): 채널 정보 + 최근 영상 최대 300편의 조회수·좋아요·댓글·길이·제목·설명
+ 조회수 상위 쇼츠 몇 편의 화면(유튜브 자동 썸네일 프레임) 저장.
결과: analysis/benchmark/channels/<handle>/channel.json, frames/<id>-<n>.jpg
"""
import datetime as dt
import json
import os
import re
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HANDLE = os.environ.get("HANDLE", "").strip().lstrip("@")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()  # 한글 핸들 대신 채널 ID 로 찾기 (2026-12-14)
OUT = os.path.join(ROOT, "analysis", "benchmark", "channels", os.environ.get("OUT_NAME") or re.sub(r"[^\w-]", "_", HANDLE))
TOP = int(os.environ.get("TOP", "8") or 8)


def dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def main():
    tok = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    api = "https://www.googleapis.com/youtube/v3/"
    r = requests.get(api + "channels", headers=h, timeout=30, params={
        "part": "snippet,statistics,contentDetails,brandingSettings", **({"id": CHANNEL_ID} if CHANNEL_ID else {"forHandle": "@" + HANDLE})}).json()
    if not r.get("items"):
        print("채널을 못 찾음:", r); sys.exit(1)
    c = r["items"][0]
    info = {"id": c["id"], "title": c["snippet"]["title"], "description": c["snippet"].get("description", ""),
            "created": c["snippet"].get("publishedAt"), "country": c["snippet"].get("country"),
            "subscribers": int(c["statistics"].get("subscriberCount", 0)),
            "views": int(c["statistics"].get("viewCount", 0)), "videos": int(c["statistics"].get("videoCount", 0)),
            "keywords": c.get("brandingSettings", {}).get("channel", {}).get("keywords", "")}
    print(json.dumps(info, ensure_ascii=False)[:800])
    up = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while len(ids) < 300:
        p = {"part": "contentDetails", "playlistId": up, "maxResults": 50}
        if page:
            p["pageToken"] = page
        r = requests.get(api + "playlistItems", headers=h, timeout=30, params=p).json()
        ids += [it["contentDetails"]["videoId"] for it in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break
    # 업로드 목록 순서가 어긋날 때가 있어 최신 영상은 검색으로도 한 번 더 모은다
    r = requests.get(api + "search", headers=h, timeout=30, params={
        "part": "id", "channelId": c["id"], "order": "date", "type": "video", "maxResults": 50}).json()
    newest = [it["id"]["videoId"] for it in r.get("items", [])]
    print("검색 최신:", len(newest), r.get("error", {}).get("message", ""))
    ids = list(dict.fromkeys(newest + ids))
    vids = []
    for i in range(0, len(ids), 50):
        r = requests.get(api + "videos", headers=h, timeout=30, params={
            "part": "snippet,contentDetails,statistics", "id": ",".join(ids[i:i + 50])}).json()
        for it in r.get("items", []):
            sn, st = it["snippet"], it.get("statistics", {})
            vids.append({"id": it["id"], "title": sn.get("title"), "published": sn.get("publishedAt"),
                         "seconds": dur(it["contentDetails"].get("duration")),
                         "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0) or 0),
                         "comments": int(st.get("commentCount", 0) or 0),
                         "description": (sn.get("description") or "")[:600], "tags": (sn.get("tags") or [])[:20]})
    vids.sort(key=lambda v: v["published"])
    os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
    shorts = sorted([v for v in vids if v["seconds"] <= 180], key=lambda v: -v["views"])
    for v in shorts[:TOP]:
        for n in ("oar2", "hq1", "hq2", "hq3"):  # 유튜브 자동 프레임: 대표·25%·50%·75%
            try:
                b = requests.get(f"https://i.ytimg.com/vi/{v['id']}/{n}.jpg", timeout=20)
                if b.ok and len(b.content) > 2000:
                    open(os.path.join(OUT, "frames", f"{v['id']}-{n}.jpg"), "wb").write(b.content)
            except requests.RequestException:
                pass
    json.dump({"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "channel": info, "videos": vids},
              open(os.path.join(OUT, "channel.json"), "w"), ensure_ascii=False, indent=1)
    print(f"영상 {len(vids)}편 (쇼츠 {len(shorts)}), 상위 {TOP}편 화면 저장")


if __name__ == "__main__":
    main()
