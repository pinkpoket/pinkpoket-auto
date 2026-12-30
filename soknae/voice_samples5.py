#!/usr/bin/env python3
"""인생속내 목소리 5차 (2026-12-31): 실제 제작과 똑같은 함수로 내일 대본 앞부분을 만들어 쉼을 확인한다 (무료)."""
import json, os, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_story as m  # noqa: E402

OUT = os.path.join(HERE, "data", "voice5")
os.makedirs(m.WORK, exist_ok=True)
d = json.load(open(os.path.join(HERE, "done", "20270101.json"), encoding="utf-8"))
P = d["parts"]
pick = lambda n, a, b: [[x, m.SENT_PAD, None, "", P[n]["voices"]] for x in P[n]["sentences"][a:b]]  # noqa: E731
at = next(i for i, x in enumerate(P[2]["sentences"]) if x.startswith("“어머님, 아래층에서"))
at2 = next(i for i, x in enumerate(P[4]["sentences"]) if x.startswith("“태식아, 엄마"))
items = [[x, m.SENT_PAD, None, "", d["hook_voices"]] for x in d["hook"]] + [[x, m.SENT_PAD, None, ""] for x in (m.GREETING, m.SUB_OPEN)]
items += pick(0, 0, 14) + pick(2, at - 2, at + 7) + pick(4, at2, at2 + 9)
for c, n in zip(items, items[1:]):
    c[1] = m.pause_after(c[0], n[0])
items[len(d["hook"]) + 1][1] = m.PART_PAD
m.END_SECS = 0.5
wav = os.path.join(m.WORK, "s5.wav")
times = m.edge_voice(items, wav, 24000, m.VOICE)
m.ms.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", m.ms.VOICE_MASTER, "-ar", "44100", "-b:a", "128k",
          os.path.join(OUT, "sunhi_pause.mp3")])
with wave.open(wav) as w:
    total = w.getnframes() / 24000
json.dump({"voice": m.VOICE, "rate": m.ms.TTS_RATE, "pitch": m.ms.TTS_PITCH, "total": total, "times_sum": sum(times) + 0.5,
           "items": [[i[0], i[1], round(t, 2)] for i, t in zip(items, times)]},
          open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)
