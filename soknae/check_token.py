#!/usr/bin/env python3
"""인생속내 채널 연결 확인 (2026-12-15): 토큰으로 연결된 채널 ID·이름을 soknae/data/token_check.json 에 남긴다 (토큰 값은 남기지 않음)."""
import datetime as dt, json, os, requests

want = "UCtGsooIDqaaBxr8mEaM_gzQ"
out = {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "want": want}
r = requests.post("https://oauth2.googleapis.com/token", data={
    "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
    "refresh_token": os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip(), "grant_type": "refresh_token"}, timeout=30).json()
tok = r.get("access_token")
if not tok:
    out["error"] = r.get("error"), r.get("error_description")
else:
    out["scopes"] = r.get("scope", "").split()
    c = requests.get("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true",
                     headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()
    items = c.get("items", [])
    out["channels"] = [{"id": i["id"], "title": i["snippet"]["title"], "videos": i["statistics"].get("videoCount"),
                        "subscribers": i["statistics"].get("subscriberCount")} for i in items]
    out["ok"] = any(i["id"] == want for i in items)
    if not items:
        out["error"] = c.get("error", {}).get("message", "채널 없음")
print(json.dumps(out, ensure_ascii=False))
os.makedirs("soknae/data", exist_ok=True)
json.dump(out, open("soknae/data/token_check.json", "w"), ensure_ascii=False, indent=1)
