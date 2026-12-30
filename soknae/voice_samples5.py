#!/usr/bin/env python3
"""인생속내 목소리 5차 (2026-12-31): 실제 제작과 똑같은 함수로 내일 대본 앞부분을 만들어 쉼을 확인한다 (무료)."""
import json, os, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_story as m  # noqa: E402

OUT = os.path.join(HERE, "data", "voice5")
os.makedirs(m.WORK, exist_ok=True)
d = json.load(open(os.path.join(HERE, "bank", "20270101.json"), encoding="utf-8"))
sents = d["hook"] + [m.GREETING, m.SUB_OPEN] + d["parts"][0]["sentences"][:24]
sents += ["“왔어?” 남편은 그 말만 하고 어색하게 국자를 내려놓았습니다."]  # 섞인 문장 확인용
items = [[s, m.SENT_PAD, None, ""] for s in sents]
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
