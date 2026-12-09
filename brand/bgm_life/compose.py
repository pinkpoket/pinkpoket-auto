"""인생ON 쇼츠 배경 피아노 3곡 — 곡마다 연주 방식이 다르다 (2026-12-09 핑포: "1번 2번 똑같은 거 아니야?")
piano-01: 흐르는 분산화음 (C장조, 4/4, 66) — 반주가 8분음표로 잔잔히 굴러감
piano-02: 느린 왈츠 (F장조, 3/4, 84) — 첫 박 낮은 음 + 둘·셋째 박 화음, 노래하는 선율
piano-03: 고요한 여백 (D장조, 4/4, 54) — 긴 화음 한 번 누르고 높은 음 몇 개만 띄엄띄엄
"""
import mido
T = 480
NOTE = {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11,'Bb':10,'F#':6,'C#':1}
def n(name, octv):  # 'E5' 같은 표기
    return 12*(octv+1) + NOTE[name]
def P(s):  # "E5 D5 C5" → 음 번호
    out = []
    for tok in s.split():
        if tok == '-': out.append(None); continue
        out.append(n(tok[:-1], int(tok[-1])))
    return out
class Song:
    def __init__(self, bpm, num=4):
        self.mid = mido.MidiFile(ticks_per_beat=T); self.tr = mido.MidiTrack(); self.mid.tracks.append(self.tr)
        self.tr.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(bpm)))
        self.tr.append(mido.MetaMessage('time_signature', numerator=num, denominator=4))
        self.tr.append(mido.Message('program_change', program=0))
        self.tr.append(mido.Message('control_change', control=91, value=80))
        self.ev = []
    def note(self, t, p, dur, v):
        if p is None: return
        self.ev.append((int(t), 1, p, v)); self.ev.append((int(t+dur), 0, p, 0))
    def pedal(self, t):
        self.ev.append((int(t), 2, 64, 0)); self.ev.append((int(t)+8, 2, 64, 127))
    def save(self, path, end):
        self.ev.append((int(end), 2, 64, 0))
        self.ev.sort(key=lambda e: (e[0], e[1]))
        last = 0
        for t, k, p, v in self.ev:
            d = t-last; last = t
            if k == 2: self.tr.append(mido.Message('control_change', control=p, value=v, time=d))
            elif k == 1: self.tr.append(mido.Message('note_on', note=p, velocity=v, time=d))
            else: self.tr.append(mido.Message('note_off', note=p, velocity=0, time=d))
        self.mid.save(path)

def piano01():
    s = Song(66); bar = 4*T; t = 0
    chords = [("C3 G3 C4 E4 G4"),("G2 D3 G3 B3 D4"),("A2 E3 A3 C4 E4"),("F2 C3 F3 A3 C4")]*2 + \
             [("C3 G3 C4 E4 G4"),("E2 B2 E3 G3 B3"),("F2 C3 F3 A3 C4"),("G2 D3 G3 B3 D4")]
    mel = ["- - E5 D5","D5 - B4 -","C5 - - E5","F5 E5 C5 -","E5 - G5 -","D5 - - -","C5 - A4 C5","B4 - - -",
           "G5 - E5 -","G5 F5 E5 -","F5 - A5 -","G5 - - -"]
    for rep in range(2):
        for i, ch in enumerate(chords):
            notes = P(ch); s.pedal(t)
            for k, idx in enumerate([0,1,2,3,4,3,2,1]):
                s.note(t + k*T/2, notes[idx], T*1.6, 36 + (6 if k == 0 else 0))
            if rep or i >= 1:
                for b, p in enumerate(P(mel[i])):
                    s.note(t + b*T, p, T*1.7, 50)
            t += bar
    for p in P("C3 G3 C4 E4 G4 C5"): s.note(t, p, T*8, 34)
    s.save('piano-01.mid', t + T*8)

def piano02():
    s = Song(84, 3); bar = 3*T; t = 0
    prog = [("F2","A3 C4 F4"),("C2","G3 C4 E4"),("D2","A3 D4 F4"),("A1","A3 C4 E4"),
            ("Bb1","Bb3 D4 F4"),("F2","A3 C4 F4"),("G2","Bb3 D4 G4"),("C2","G3 C4 E4")]
    mel = ["A5 - G5","G5 - E5","F5 - A5","E5 - -","D5 - F5","C5 - A4","Bb4 C5 D5","C5 - -"]
    for rep in range(3):
        for i, (b, ch) in enumerate(prog):
            s.pedal(t)
            s.note(t, P(b+" ")[0], T*2.8, 44)                    # 첫 박: 낮은 음
            for beat in (1, 2):                                  # 둘째·셋째 박: 화음 살짝
                for p in P(ch): s.note(t + beat*T, p, T*0.9, 30)
            if rep:                                              # 둘째 바퀴부터 선율
                for k, p in enumerate(P(mel[i])):
                    s.note(t + k*T, None if p is None else p - (12 if rep == 2 else 0), T*1.5, 52)
            t += bar
    s.note(t, P("F2")[0], T*6, 40)
    for p in P("A3 C4 F4 A4"): s.note(t + T, p, T*5, 30)
    s.save('piano-02.mid', t + T*6)

def piano03():
    s = Song(54); bar = 4*T; t = 0
    prog = ["D2 A2 F#3 A3", "B1 F#2 D3 F#3", "G1 D2 B2 D3", "A1 E2 C#3 E3"]
    sparkle = [["- - A5 -", "- F#5 - -"], ["- - - D6", "- B5 - -"], ["- G5 - -", "- - B5 -"], ["- - E5 -", "C#6 - - -"]]
    for rep in range(4):
        for i, ch in enumerate(prog):
            s.pedal(t)
            for k, p in enumerate(P(ch)): s.note(t + k*40, p, T*7.5, 32)   # 화음을 살짝 흩어 한 번만
            if rep:
                pat = sparkle[i][rep % 2]
                for b, p in enumerate(P(pat)): s.note(t + b*T, p, T*3, 40)
            t += bar
    for k, p in enumerate(P("D2 A2 D3 F#3 A3 D5")): s.note(t + k*60, p, T*10, 30)
    s.save('piano-03.mid', t + T*10)

piano01(); piano02(); piano03(); print('ok')
