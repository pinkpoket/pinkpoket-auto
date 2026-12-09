"""시리즈가 끝난 뒤 앞 편들 목차를 한 번에 바꾸는 '목차 교체용' 페이지 (2026-12-09 핑포 요청).

발행한 네이버 글은 자동으로 바뀌지 않아서, 앞 편 목차는 "곧 올라와요"로 남는다.
마지막 편 주소까지 받으면 이 페이지를 만들어 핑포가 각 편을 '수정'할 때
맨 아래 📚 목차만 지우고 새 목차(모든 편 링크)를 붙여 넣게 한다.

사용: python3 ai/series_toc.py travel/series/guam.json /tmp/travel/toc/page.html
"""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import naver_page as np  # noqa: E402


def build(sr):
    eps = sr["episodes"]
    missing = [e for e in eps if not e.get("url")]
    blocks = []
    for e in eps:
        no = e["no"]
        nav = np.big_heads(np.series_nav(sr, no))
        link = (f'<a href="{html.escape(e["url"])}" target="_blank">글 열기</a>' if e.get("url") else "주소 없음")
        blocks.append(
            f'<div class="box"><div class="ep"><b>{np.CIRCLE[no-1]} {no}편</b> · {html.escape(e.get("title") or e["topic"])} · {link}</div>'
            f'<button class="btn" onclick="cp(\'toc{no}\')">{no}편에 붙일 목차 복사</button><div class="ok" id="msg{no}"></div>'
            f'<div class="toc" id="toc{no}">{nav}</div></div>')
    warn = ("" if not missing else
            '<div class="box warn">⚠️ 아직 주소를 못 받은 편: '
            + ", ".join(f'{np.CIRCLE[e["no"]-1]} {html.escape(e.get("title") or e["topic"])}' for e in missing)
            + ' — 이 편은 목차에 링크 없이 나와요.</div>')
    name = html.escape(sr["name"])
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>여행 목차 교체 · {name} 시리즈</title>
<style>
:root{{--bg:#f2f8fd;--main:#2b7bb9;--line:#bcd8ef}}
body{{font-family:-apple-system,'Noto Sans KR','Malgun Gothic',sans-serif;margin:0;padding:18px;background:var(--bg);color:#222;line-height:1.7}}
.wrap{{max-width:760px;margin:0 auto}}
h1{{font-size:22px;color:var(--main);margin:6px 0 12px}}
.box{{background:#fff;border:2px solid var(--line);border-radius:12px;padding:14px;margin:14px 0}}
.warn{{border-color:#f0c36d;background:#fffaf0}}
.btn{{display:block;width:100%;padding:13px;font-size:17px;font-weight:700;border:0;border-radius:10px;background:var(--main);color:#fff;margin:8px 0;cursor:pointer}}
.ok{{color:#2a8a4a;font-weight:700;text-align:center;min-height:1.4em}}
.toc p,.toc h3{{margin:0}} .toc{{border:1px dashed #9cc3e4;border-radius:10px;padding:12px}}
ol li{{margin:4px 0}}
</style></head><body><div class="wrap">
<h1>📚 {name} 시리즈 · 앞 편 목차 바꾸기</h1>
<div class="box"><b>이렇게 바꿔 주세요</b> (편마다 한 번씩)
<ol><li>아래에서 그 편의 <b>글 열기</b>를 눌러 네이버 글을 열고 <b>수정</b>을 눌러요.</li>
<li>본문 맨 아래 <b>SERIES · 📚 {name} 시리즈</b> 소제목부터 <b>"태그를 누르면 시리즈를 모아 볼 수 있어요"</b> 줄까지 지워요. (이웃추가 배너와 태그는 그대로)</li>
<li>그 자리에 이 페이지의 <b>목차 복사</b> 버튼으로 복사한 목차를 붙여 넣고 다시 발행해요.</li></ol>
마지막 편은 이미 모든 링크가 걸려 있으면 건너뛰어도 돼요.</div>
{warn}
{''.join(blocks)}
</div>
<script>
async function cp(id){{
  var el=document.getElementById(id), n=id.replace('toc',''), m=document.getElementById('msg'+n);
  function say(t){{m.textContent=t;}}
  try{{
    if(window.ClipboardItem&&navigator.clipboard&&navigator.clipboard.write){{
      await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([el.innerHTML],{{type:'text/html'}}),'text/plain':new Blob([el.innerText],{{type:'text/plain'}})}})]);
      say('복사했어요! 네이버 수정 화면에 붙여 넣으세요');return;
    }}
  }}catch(e){{}}
  var r=document.createRange();r.selectNodeContents(el);var s=window.getSelection();s.removeAllRanges();s.addRange(r);
  var ok=false;try{{ok=document.execCommand('copy');}}catch(e){{}}
  if(ok){{s.removeAllRanges();say('복사했어요! 네이버 수정 화면에 붙여 넣으세요');}}
  else say('선택해 두었어요 — Ctrl+C 를 눌러 복사해 주세요');
}}
</script></body></html>"""


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    sr = json.loads(Path(src).read_text(encoding="utf-8"))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(build(sr), encoding="utf-8")
    print("만듦:", out)
