"""인생속내 대본 검사 (2026-12-26). 쓰는 법: python3 soknae/check_script.py soknae/bank/20261229.json ..."""
import json
import re
import sys

DIALECT = re.compile(r"아지매|할매|할배|캤|카는|카이|아입니|그라[고믄]|그란데|인자[는 ]|우떻|데이[.!]|[했었았겠]소[.?!,]|하소[.?!]|이소[.?!]|하요[.?!]|당께|[했었았]슈|아니유|혀[.?!]|거여[.?!]|능교")
BAN = ("실화", "제보", "실제 있었", "참말")


def check(path):
    e, w = [], []
    d = json.load(open(path, encoding="utf-8"))
    parts = d.get("parts", [])
    body = d.get("hook", []) + [s for p in parts for s in p["sentences"]] + d.get("outro", [])
    n = sum(map(len, body))
    if not 15000 <= n <= 16500:
        e.append(f"글자 수 {n:,} (15,000~16,500)")
    if not 8 <= len(parts) <= 9:
        e.append(f"목차 {len(parts)}개 (8~9)")
    e += [f"45자 넘는 문장: {s}" for s in body if len(s) > 45][:5]
    e += [f"문장에 숫자: {s}" for s in body if re.search(r"\d", s)][:5]
    e += [f"목차 이름 12자 넘음: {p['title']}" for p in parts if len(p["title"]) > 12]
    if not 25 <= len(d["title"]) <= 40:
        e.append(f"제목 {len(d['title'])}자 (25~40)")
    if len(d.get("thumb_lines", [])) != 5 or any(len(x) > 16 for x in d["thumb_lines"]):
        e.append("thumb_lines 5줄·16자 이하")
    t = d.get("thumb") or {}
    if not 7 <= len(t.get("line1", "")) <= 16:
        e.append("thumb.line1 8~14자")
    if not 6 <= len(t.get("line2", "")) <= 14:
        e.append("thumb.line2 7~12자")
    if len(t.get("image", "").split()) < 40 or re.search("[가-힣]", t.get("image", "")):
        e.append("thumb.image 영어 60낱말 이상")
    sc = d.get("scenes", [])
    if len(sc) != len(parts) + 1:
        e.append(f"scenes {len(sc)}개 (목차+1 = {len(parts) + 1}개)")
    e += [f"scenes[{i}] 짧거나 한글" for i, x in enumerate(sc) if len(x.split()) < 15 or re.search("[가-힣]", x)]
    op, need = d.get("opening", []), len(d.get("hook", [])) + 2
    if len(op) != need:
        e.append(f"opening {len(op)}개 (hook 문장 수 + 2 = {need}개)")
    e += [f"opening[{i}] 짧거나 한글" for i, x in enumerate(op) if len(x.split()) < 12 or re.search("[가-힣]", x)]
    # 남자 대사 표시 (2026-12-31): 표시가 없으면 할아버지·남편 말도 여자 목소리로 읽힌다
    marked = 0
    for name, sents, v in ([("hook", d.get("hook", []), d.get("hook_voices")), ("outro", d.get("outro", []), d.get("outro_voices"))]
                           + [(p["title"], p["sentences"], p.get("voices")) for p in parts]):
        quotes = set(re.findall("“[^”]*”", " ".join(sents)))
        if quotes and v is None:
            e.append(f"[{name}] 대사가 있는데 voices 표시가 없음 (남자 대사가 없으면 빈 {{}} 를 넣기)")
        for role, qs in (v or {}).items():
            marked += len(qs)
            if role not in ("할아버지", "남자"):
                e.append(f"[{name}] voices 이름은 '할아버지'·'남자' 만: {role}")
            e += [f"[{name}] voices 의 대사가 본문과 다름: {q}" for q in qs if q not in quotes][:5]
    if not marked:
        w.append("남자 대사 표시가 하나도 없음 — 정말 남자 인물의 말이 없는지 확인")
    text = d["title"] + d.get("description", "") + d.get("comment", "") + " ".join(d.get("thumb_lines", []) + body)
    e += [f"금지어 {b}" for b in BAN if b in text]
    e += [f"사투리: {s}" for s in body if "“" in s and DIALECT.search(s)][:8]
    if re.search(r"(무너졌|얼어붙|주저앉)", d["title"]):
        w.append("제목 말끝이 옛 틀(무너졌다·얼어붙었다·주저앉았다) — 일주일에 1편까지만")
    if parts and re.search(r"(고향|나고 자라)", "".join(parts[0]["sentences"][:5])):
        w.append("첫 목차가 고향 이야기로 시작 — 갈등이 시작되는 날로")
    return e, w


bad = 0
for path in sys.argv[1:]:
    e, w = check(path)
    print(("❌ " if e else "✅ 통과 ") + path)
    for x in e:
        print("   -", x)
    for x in w:
        print("   (주의)", x)
    bad += bool(e)
sys.exit(1 if bad else 0)
