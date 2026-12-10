# -*- coding: utf-8 -*-
"""네이버 원고를 노트북용 Claude 페이지(아티팩트) HTML 로 만든다.

사용: python ai/naver_page.py [--theme=travel] [--series=travel/series/guam.json:2] 본문.html "제목" "카테고리" 사진1.jpg 사진2.jpg 사진3.jpg 출력.html
- 본문 HTML 은 /tmp 같은 저장소 밖에 둔다 (본문은 저장소에 올리지 않음 — 네이버 유사문서 방지).
- 아티팩트는 바깥 사진을 못 불러오므로 사진·서명 그림을 페이지 안에 넣는다.
  '본문 복사' 할 때는 서명 그림 주소를 원래 jsDelivr 주소로 바꿔서 복사한다.
"""
import base64
import html
import io
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
# 서명 배너 그림 태그 전체 (큰 그림·작은 그림 모두)
SIG_TAG_RE = re.compile(r'<img [^>]*src="https://cdn\.jsdelivr\.net/gh/pinkpoket/pinkpoket-auto@[0-9a-f]+/brand/naver/naver-signature(?:-sm)?\.png"[^>]*>')
# ⭐ 2026-11-19 핑포 요청: 맨 아래 배너가 너무 커서 글 폭에 맞게 줄임 → 가로 460px 작은 그림을 쓴다.
#   네이버는 붙여 넣은 그림을 원래 크기로 보여 주므로 그림 파일 자체가 작아야 한다.
SIG_SM_PATH = "brand/naver/naver-signature-sm.png"
SIG_SM_URL = "https://cdn.jsdelivr.net/gh/pinkpoket/pinkpoket-auto@0cd444cc782e26f20699b254559df4c6524bfad4/brand/naver/naver-signature-sm.png"
SIG_W = 460
# 여행 블로그(핑포 트립) 이웃추가 배너 (2026-12-05 핑포 요청: 살림처럼 맨 아래 친추 배너 + 링크)
TRIP_SIG_PATH = "brand/travel/trip-signature-sm.png"
TRIP_SIG_URL = "https://cdn.jsdelivr.net/gh/pinkpoket/pinkpoket-auto@60ea3a0451e95c341ec25359d1dc096511874665/brand/travel/trip-signature-sm.png"
TRIP_BUDDY = "https://m.blog.naver.com/BuddyAddForm.naver?blogId=pingpo-trip"
TAGS_P_RE = re.compile(r'<p[^>]*>(?:(?!</p>).)*#[^<\s]+(?:(?!</p>).)*</p>\s*$', re.S)


def add_trip_banner(body):
    """여행 원고: 태그 줄 바로 앞에 이웃추가 배너(링크 포함)를 넣는다. 원고에 이미 있으면 그대로 둔다."""
    if "trip-signature" in body:
        return body
    tag = (f'<p style="text-align:center"><a href="{TRIP_BUDDY}" target="_blank">'
           f'<img src="{png_uri(ROOT / TRIP_SIG_PATH)}" data-orig="{TRIP_SIG_URL}" width="{SIG_W}" '
           f'style="width:{SIG_W}px;max-width:100%" alt="핑포 트립 이웃 추가"></a></p><p>&nbsp;</p>')
    m = TAGS_P_RE.search(body.rstrip())
    if m:
        return body[:m.start()] + tag + body[m.start():]
    return body + tag


CIRCLE = "①②③④⑤⑥⑦⑧⑨⑩"


def load_series(spec):
    """'travel/series/guam.json:2' → (시리즈 dict, 지금 편 번호)"""
    import json
    f, no = spec.rsplit(":", 1)
    path = Path(f) if Path(f).is_absolute() else ROOT / f
    return json.loads(path.read_text(encoding="utf-8")), int(no)


def series_nav(sr, no):
    """여행 시리즈 목차 상자 (본문 안, 이웃추가 배너 앞). 네이버에 붙도록 inline 스타일만 쓴다.
    2026-12-07 핑포 요청: 한 편만 보고 끝나지 않게 시리즈로 이어 보기."""
    # 2026-12-10 핑포 요청: "시리즈는 본문 글씨보다 작게 — 같으면 본문도 시리즈도 묻히는 느낌" → 목차는 13px·회색 톤
    S = 'font-size:13px;color:#777777'
    rows = []
    for ep in sr["episodes"]:
        n = ep["no"]
        mark = CIRCLE[n-1] if n <= len(CIRCLE) else f"{n}."
        if n == no:
            rows.append(f'<p><span style="font-size:13px;color:#c25b7f"><b>{mark} {html.escape(ep.get("title") or ep["topic"])} ← 지금 보는 글</b></span></p>')
        elif ep.get("title") and ep.get("url"):  # 발행한 네이버 글 주소가 있으면 링크를 바로 건다
            rows.append(f'<p><span style="{S}">{mark} <a href="{html.escape(ep["url"])}" target="_blank">{html.escape(ep["title"])}</a></span></p>')
        elif ep.get("title"):
            rows.append(f'<p><span style="{S}">{mark} {html.escape(ep["title"])}</span></p>')
        else:
            rows.append(f'<p><span style="font-size:13px;color:#aaaaaa">{mark} {html.escape(ep["topic"])} (곧 올라와요)</span></p>')
    tag = html.escape(sr.get("tag", ""))
    nxt = next((e for e in sr["episodes"] if e["no"] == no + 1), None)
    tail = (f'<p><span style="{S}">다음 편은 <b>{html.escape(nxt["topic"])}</b> 이야기예요 ✈️</span></p>' if nxt else
            f'<p><span style="{S}">이 시리즈의 마지막 편이에요. 지난 편도 함께 봐 주세요 ✈️</span></p>')
    return ('<p>&nbsp;</p><h3><span style="font-size:12px;color:#c25b7f;letter-spacing:2px"><b>SERIES</b></span><br>'
            f'<span style="font-size:17px;color:#42282a"><b>📚 {html.escape(sr["name"])} 시리즈</b></span></h3><p>&nbsp;</p>'
            + "".join(rows) + '<p>&nbsp;</p>' + tail
            + (f'<p><span style="{S}">블로그에서 <b>{tag}</b> 태그를 누르면 시리즈를 모아 볼 수 있어요.</span></p>' if tag else "")
            + '<p>&nbsp;</p>')


def add_series(body, sr, no):
    """시리즈 목차를 태그 줄(배너가 있으면 배너) 바로 앞에 넣는다."""
    if "📚" in body:
        return body
    box = series_nav(sr, no)
    m = TAGS_P_RE.search(body.rstrip())
    if m:
        return body[:m.start()] + box + body[m.start():]
    return body + box


def series_helper(sr, no):
    """본문 복사 영역 밖: 발행할 때 지난 편에 링크 거는 안내."""
    prev = [e for e in sr["episodes"] if e["no"] != no and e.get("title") and not e.get("url")]
    li = "".join(f'<li>{CIRCLE[e["no"]-1]} {html.escape(e["title"])}</li>' for e in prev)
    return (f'<div class="box notice"><b>📚 {html.escape(sr["name"])} 시리즈 {no}편</b> (전체 {len(sr["episodes"])}편)'
            + (f'<div style="margin-top:6px">발행할 때 본문 맨 아래 시리즈 목차에서 아래 지난 편 제목을 드래그 → 🔗 링크 버튼으로 그 글 주소를 걸어 주세요. '
               f'(지난 편 글에도 이번 글 링크를 걸어 두면 독자가 계속 이어 봐요)<ul>{li}</ul></div>' if li else
               '<div style="margin-top:6px">지난 편 링크는 목차에 이미 걸려 있어요 (또는 첫 편이에요).</div>')
            + f'<div class="note">태그 {html.escape(sr.get("tag",""))} 는 시리즈 모든 편에 똑같이 들어가요.</div></div>')


def data_uri(path, max_side=1024, quality=85):
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def png_uri(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()


HEAD_PX = 24  # 소제목 글자 크기 (2026-11-18 핑포 요청: 네이버에 붙이면 소제목이 본문과 크기가 비슷해서 키움)


def section_gap(body):
    """여행 원고: 번호 소제목(01·02…·CHECK·SERIES) 바로 앞 빈 줄을 2개로 (2026-12-10 핑포 요청: "01 02 사이에 한 칸씩 더 띄어 줘, 글이 더 길어 보이게").
    소제목 바로 뒤·문단 사이는 그대로 1개 (2026-12-09 지적: 소제목 뒤 빈 줄이 많으면 안 됨). 원고 본문(body.html)은 1개 규칙대로 쓰고 여기서만 늘린다."""
    return re.sub(r'(?:<p>&nbsp;</p>\s*)+(<h3)', r'<p>&nbsp;</p>\n<p>&nbsp;</p>\n\1', body)


def big_heads(html, px=HEAD_PX):
    """<h3> 소제목 안 span 마다 글자 크기를 직접 넣는다 (네이버 편집기는 h3 크기를 지우고 inline font-size 만 남김)."""
    def fix(m):
        inner = re.sub(r'<span style="(?![^"]*font-size)', f'<span style="font-size:{px}px;', m.group(2))
        return f'{m.group(1)}{inner}</h3>'
    return re.sub(r'(<h3[^>]*>)(.*?)</h3>', fix, html, flags=re.S)


# 페이지 색 (본문 복사 영역 바깥만 — 네이버에 붙는 본문 모양은 같음)
# travel = 여행 블로그(pingpo-trip) 원고: 살림 원고(분홍)와 헷갈리지 않게 파란색 (2026-12-05 핑포 결정)
THEMES = {
    "pink": dict(prefix="네이버 원고", bg="#fff7fa", main="#d9488b", hover="#c23a7a", line="#f3c1d6",
                 dark="#4a1f35", dash="#e7a9c4", notice=""),
    "travel": dict(prefix="여행 원고", bg="#f2f8fd", main="#2b7bb9", hover="#1f6299", line="#bcd8ef",
                   dark="#1f3a4a", dash="#9cc3e4",
                   notice='<div class="box notice"><b>✈️ 여행 블로그(pingpo-trip)에 올릴 원고예요</b> — 살림 블로그와 헷갈리지 않게 확인해 주세요'
                          '<div style="margin-top:8px">🔗 이웃추가 주소: <span id="buddy">https://m.blog.naver.com/BuddyAddForm.naver?blogId=pingpo-trip</span></div>'
                          '<button class="btn" onclick="cpText(\'buddy\')">이웃추가 주소 복사</button><div class="ok" id="msg2"></div>'
                          '<div class="note">맨 아래 이웃추가 배너에 이 주소 링크가 걸려 있어요. 붙여 넣은 뒤 링크가 빠졌으면 배너 사진을 누르고 → 🔗 링크 버튼 → 이 주소를 넣어 주세요.</div></div>'),
}


def build(body, title, cat, photos, orig_urls=None, theme="pink", series=None):
    """series: 'travel/series/guam.json:2' 처럼 시리즈 파일:편 번호 (여행 시리즈 글만)."""
    th = THEMES[theme]
    helper = ""
    if series:
        sr, no = load_series(series) if isinstance(series, str) else series
        body = add_series(body, sr, no)
        helper = series_helper(sr, no)
    body = big_heads(body)
    if theme == "travel":
        body = section_gap(body)
    if theme == "travel":
        body = add_trip_banner(body)
    m = SIG_TAG_RE.search(body)
    if m:
        sig_tag = (f'<img src="{png_uri(ROOT / SIG_SM_PATH)}" data-orig="{SIG_SM_URL}" '
                   f'width="{SIG_W}" style="width:{SIG_W}px;max-width:100%" alt="">')
        body = body[:m.start()] + sig_tag + body[m.end():]
    # 📷 [사진 N] 자리에 사진을 바로 넣는다 (본문 복사하면 사진도 같이 붙음)
    uris = [data_uri(p) for p in photos]
    for i, u in enumerate(uris, 1):
        orig = orig_urls[i-1] if orig_urls and i <= len(orig_urls) else ""
        tag = (f'<img src="{u}" data-orig="{orig}" style="width:100%" alt="">' if orig
               else f'<img src="{u}" style="width:100%" alt="">')
        body, n = re.subn(rf'<p>\s*📷\s*\[사진 {i}\]\s*</p>', f'<p>{tag}</p>', body)
        if not n:
            body = body.replace(f'📷 [사진 {i}]', tag)
    ph = []
    for i, p in enumerate(photos, 1):
        link = ""
        if orig_urls and i <= len(orig_urls):
            link = f' · <a href="{orig_urls[i-1]}">원본 열기</a>'
        ph.append(f'<div class="ph"><b>사진 {i}</b> (오른쪽 클릭 → 이미지 저장){link}<br>'
                  f'<img src="{uris[i-1]}" alt="사진 {i}"></div>')
    t = html.escape(title)
    c = html.escape(cat)
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{th["prefix"]} · {t}</title>
<style>
body{{font-family:-apple-system,'Noto Sans KR','Malgun Gothic',sans-serif;margin:0;padding:18px;background:{th["bg"]};color:#222;line-height:1.7}}
.wrap{{max-width:760px;margin:0 auto}}
.cat{{font-size:22px;font-weight:800;color:{th["main"]};margin:6px 0 12px}}
.box{{background:#fff;border:2px solid {th["line"]};border-radius:12px;padding:14px;margin:14px 0}}
.btn{{display:block;width:100%;padding:13px;font-size:17px;font-weight:700;border:0;border-radius:10px;background:{th["main"]};color:#fff;margin:8px 0;cursor:pointer}}
.btn:hover{{background:{th["hover"]}}}
#body p,#body h3{{margin:0;word-break:keep-all;overflow-wrap:break-word}} #body img{{max-width:100%}}
.ph img{{width:100%;border-radius:8px;margin:6px 0 16px}}
.ok{{color:#2a8a4a;font-weight:700;text-align:center;min-height:1.4em}}
.note{{font-size:13px;color:#888}}
.vw{{display:flex;gap:6px;margin:4px 0 10px}} .vw button{{flex:1;padding:8px;border:1px solid {th["line"]};border-radius:8px;background:#fff;color:{th["dark"]};font-weight:700;cursor:pointer}}
.vw button.on{{background:{th["dark"]};color:#fff;border-color:{th["dark"]}}}
#frame{{margin:0 auto;transition:max-width .2s}} #frame.m{{max-width:360px;border:1px dashed {th["dash"]};border-radius:10px;padding:12px}} #frame.pc{{max-width:693px}}
</style></head><body><div class="wrap">
<div class="cat">📁 카테고리: {c}</div>
{th["notice"]}
{helper}
<div class="box"><b>제목</b><div id="title" style="font-size:20px;font-weight:700;margin-top:6px">{t}</div>
<button class="btn" onclick="cp('title')">제목 복사</button></div>
<div class="box"><button class="btn" onclick="cp('body')">본문 복사</button><div class="ok" id="msg"></div>
<div class="vw"><button id="vpc" class="on" onclick="vw('pc')">💻 PC 화면으로 보기</button><button id="vm" onclick="vw('m')">📱 모바일 화면으로 보기</button></div>
<div id="frame" class="pc"><div id="body">{body}</div></div>
<button class="btn" onclick="cp('body')">본문 복사</button></div>
<div class="box"><b>예비용 사진 {len(photos)}장</b> — 사진이 본문에 이미 들어가 있어요. 붙여 넣은 뒤 사진이 안 보일 때만 여기서 저장해 넣어 주세요.<br>{''.join(ph)}</div>
<p class="note">발행 전에 한 번 읽어 봐 주세요.</p>
</div>
<script>
function vw(m){{document.getElementById('frame').className=m;document.getElementById('vpc').className=m=='pc'?'on':'';document.getElementById('vm').className=m=='m'?'on':'';}}
function cpText(id){{
  var t=document.getElementById(id).textContent, m=document.getElementById('msg2');
  try{{navigator.clipboard.writeText(t).then(function(){{m.textContent='복사했어요!';}},function(){{m.textContent='주소를 길게 눌러 복사해 주세요';}});}}
  catch(e){{m.textContent='주소를 길게 눌러 복사해 주세요';}}
}}
function say(t){{document.getElementById('msg').textContent=t;}}
async function cp(id){{
  var el=document.getElementById(id);
  var imgs=el.querySelectorAll('img[data-orig]'), keep=[];
  imgs.forEach(function(i){{keep.push(i.getAttribute('src'));i.setAttribute('src',i.getAttribute('data-orig'));}});
  var h=el.innerHTML, txt=el.innerText;
  imgs.forEach(function(i,k){{i.setAttribute('src',keep[k]);}});
  try{{
    if(window.ClipboardItem&&navigator.clipboard&&navigator.clipboard.write){{
      await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([h],{{type:'text/html'}}),'text/plain':new Blob([txt],{{type:'text/plain'}})}})]);
      say('복사했어요! 네이버 글쓰기 창에 붙여 넣으세요 (Ctrl+V)');return;
    }}
  }}catch(e){{}}
  imgs.forEach(function(i){{i.setAttribute('src',i.getAttribute('data-orig'));}});
  var r=document.createRange();r.selectNodeContents(el);var s=window.getSelection();s.removeAllRanges();s.addRange(r);
  var ok=false;try{{ok=document.execCommand('copy');}}catch(e){{}}
  imgs.forEach(function(i,k){{i.setAttribute('src',keep[k]);}});
  if(ok){{s.removeAllRanges();say('복사했어요! 네이버 글쓰기 창에 붙여 넣으세요 (Ctrl+V)');}}
  else say('선택해 두었어요 — Ctrl+C 를 눌러 복사해 주세요');
}}
</script></body></html>"""


if __name__ == "__main__":
    args = sys.argv[1:]
    theme = "pink"
    series = None
    while args and args[0].startswith("--"):
        k, v = args.pop(0)[2:].split("=", 1)
        if k == "theme":
            theme = v
        elif k == "series":
            series = v
    body_f, title, cat, *rest = args
    *photos, out = rest
    urls = []
    for p in photos:  # images/naver/ID-N.jpg → result.json 의 jsDelivr 주소
        jid = re.sub(r"-\d+\.jpg$", "", Path(p).name)
        rj = ROOT / f"naver/jobs/{jid}.result.json"
        if rj.exists():
            import json
            urls = json.loads(rj.read_text(encoding="utf-8")).get("images", [])
    Path(out).write_text(build(Path(body_f).read_text(encoding="utf-8"), title, cat, photos, urls, theme, series), encoding="utf-8")
    print("만듦:", out)
