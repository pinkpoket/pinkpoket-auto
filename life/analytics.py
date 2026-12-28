#!/usr/bin/env python3
"""인생ON 채널 성적 모으기 (주간 분석용).

1) 토큰이 인생ON 채널인지 확인
2) 최근 영상 목록 + 공개 숫자 (YouTube Data API)
3) 시청 지속률·평균 시청 시간·구독 증가 (YouTube Analytics API, yt-analytics.readonly 권한 필요)
결과: life/data/analytics.json
"""
import datetime as dt
import json
import os
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "life", "data", "analytics.json")
WANT = os.environ.get("YT_CHANNEL_ID", "").strip()


def token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30).json()
    if "access_token" not in r:
        raise SystemExit(f"[분석] 토큰 오류: {r}")
    return r["access_token"], r.get("scope", "")


def watch_goal(h):
    """4,000시간 목표: 최근 365일 긴 영상(쇼츠 뺌) 실제 시청 시간 합계와 최근 28일 하루별 (2026-12-28)."""
    end = dt.date.today()
    out = {}
    for key, days, dims in (("last365_hours", 365, ""), ("daily28", 28, "day")):
        p = {"ids": "channel==MINE", "startDate": (end - dt.timedelta(days=days)).isoformat(), "endDate": end.isoformat(),
             "metrics": "estimatedMinutesWatched", "filters": "creatorContentType==videoOnDemand"}
        if dims:
            p.update(dimensions=dims, sort=dims)
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=h, timeout=60, params=p).json()
        if "error" in r:
            print(f"[목표] 오류: {str(r['error'])[:300]}")
            continue
        rows = r.get("rows", [])
        out[key] = ({d: round(m / 60, 1) for d, m in rows} if dims else round(sum(x[0] for x in rows) / 60, 1))
    print(f"[목표] 긴 영상 실제 시청 시간: {out}")
    return out


def main():
    tok, scope = token()
    h = {"Authorization": f"Bearer {tok}"}
    ch = requests.get("https://www.googleapis.com/youtube/v3/channels",
                      params={"part": "snippet,statistics,contentDetails", "mine": "true"}, headers=h, timeout=30).json()
    item = (ch.get("items") or [{}])[0]
    if WANT and item.get("id") != WANT:
        raise SystemExit(f"[분석] 연결된 채널({item.get('id')})이 인생ON({WANT})이 아니에요")
    print(f"[분석] 채널 확인: {item['snippet']['title']} / 구독자 {item['statistics'].get('subscriberCount')}")
    try:  # 채널 프로필 사진을 쇼츠 화면 로고로 쓰기 위해 저장
        th = item["snippet"]["thumbnails"]
        url = (th.get("high") or th.get("medium") or th.get("default"))["url"].replace("=s88", "=s800").replace("=s240", "=s800")
        img = requests.get(url, timeout=30).content
        os.makedirs(os.path.join(ROOT, "life", "brand"), exist_ok=True)
        open(os.path.join(ROOT, "life", "brand", "channel.jpg"), "wb").write(img)
        print(f"[분석] 채널 프로필 사진 저장 ({len(img)} bytes)")
    except Exception as e:  # noqa: BLE001
        print(f"[분석] 프로필 사진 저장 실패: {e}")
    uploads = item["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while len(ids) < 400:
        pl = requests.get("https://www.googleapis.com/youtube/v3/playlistItems", headers=h, timeout=30, params={
            "part": "contentDetails", "playlistId": uploads, "maxResults": 50, **({"pageToken": page} if page else {})}).json()
        ids += [x["contentDetails"]["videoId"] for x in pl.get("items", [])]
        page = pl.get("nextPageToken")
        if not page:
            break
    videos = {}
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=h, timeout=30, params={
            "part": "snippet,contentDetails,statistics", "id": ",".join(ids[i:i + 50])}).json()
        for it in r.get("items", []):
            st = it.get("statistics", {})
            videos[it["id"]] = {"id": it["id"], "title": it["snippet"]["title"], "published": it["snippet"]["publishedAt"],
                                "duration": it["contentDetails"]["duration"], "views": int(st.get("viewCount", 0)),
                                "likes": int(st.get("likeCount", 0) or 0), "comments": int(st.get("commentCount", 0) or 0)}
    analytics_ok = "yt-analytics" in scope
    if analytics_ok:
        end = dt.date.today()
        start = end - dt.timedelta(days=int(os.environ.get("DAYS", "90")))
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=h, timeout=60, params={
            "ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat(),
            "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained",
            "dimensions": "video", "sort": "-views", "maxResults": 200}).json()
        cols = [c["name"] for c in r.get("columnHeaders", [])]
        for row in r.get("rows", []):
            rec = dict(zip(cols, row))
            v = videos.setdefault(rec["video"], {"id": rec["video"]})
            v.update({"avg_view_sec": rec.get("averageViewDuration"), "avg_view_pct": rec.get("averageViewPercentage"),
                      "shares": rec.get("shares"), "subs_gained": rec.get("subscribersGained"), "views_period": rec.get("views"),
                      # 실제 시청 시간(시간). ⚠️ 조회수×평균 시청 시간으로 계산하면 약 4배 부풀려진다 (2026-12-28 스튜디오와 대조)
                      "watch_hours": round((rec.get("estimatedMinutesWatched") or 0) / 60, 1)})
        if "error" in r:
            print(f"[분석] Analytics 오류: {str(r['error'])[:300]}")
    else:
        print("[분석] 토큰에 yt-analytics.readonly 권한이 없어 시청 지속률은 빼고 모았어요")
    goal = watch_goal(h) if analytics_ok else {}
    out = {"at": dt.datetime.utcnow().isoformat() + "Z", "channel": item["snippet"]["title"],
           "subscribers": item["statistics"].get("subscriberCount"), "analytics": analytics_ok, "goal": goal,
           "videos": sorted(videos.values(), key=lambda v: v.get("published", ""), reverse=True)}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[분석] 영상 {len(videos)}개 저장, 시청 지속률 {'있음' if analytics_ok else '없음'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
