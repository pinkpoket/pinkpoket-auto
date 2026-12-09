import mido, random, sys
# 잔잔한 피아노: 왼손 넓은 분산화음 + 오른손 느린 선율, 서스테인 페달, 70 BPM 안팎
NOTE = {'C':0,'C#':1,'Db':1,'D':2,'Eb':3,'E':4,'F':5,'F#':6,'Gb':6,'G':7,'Ab':8,'A':9,'Bb':10,'B':11}
def chord(root, kind, octv=3):
    r = 12*(octv+1) + NOTE[root]
    third = 3 if kind == 'm' else 4
    return [r, r+7, r+12, r+12+third, r+19]   # 근음-5도-옥타브-3도-5도
PIECES = {
 'piano-01': dict(bpm=66, seed=1, prog=[('C',''),('G',''),('A','m'),('F',''),('C',''),('G',''),('F',''),('C','')]),
 'piano-02': dict(bpm=62, seed=2, prog=[('F',''),('C',''),('D','m'),('Bb',''),('F',''),('A','m'),('Bb',''),('C','')]),
 'piano-03': dict(bpm=68, seed=3, prog=[('G',''),('E','m'),('C',''),('D',''),('G',''),('B','m'),('C',''),('D','')]),
}
def build(name, bpm, seed, prog, loops=3):
    random.seed(seed)
    mid = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(bpm)))
    tr.append(mido.Message('program_change', program=0, channel=0))
    tr.append(mido.Message('control_change', control=91, value=70, channel=0))   # 잔향
    tr.append(mido.Message('control_change', control=7, value=100, channel=0))
    ev = []  # (tick, type, note, vel)
    T = 480; bar = 4*T; t = 0
    for lp in range(loops):
        for i,(root,kind) in enumerate(prog):
            notes = chord(root, kind, 2 if NOTE[root] > 6 else 3)
            ev.append((t, 'cc', 64, 0)); ev.append((t+5, 'cc', 64, 127))       # 페달 다시 밟기
            pattern = [0,1,2,3,4,3,2,1]
            for k,p in enumerate(pattern):                                       # 8분음표 분산화음
                n = notes[p]; st = t + k*T//2
                v = 38 + random.randint(-4,4) + (6 if k == 0 else 0)
                ev.append((st,'on',n,v)); ev.append((st+T*2,'off',n,0))
            if lp > 0 or i >= 2:                                                  # 오른손 선율 (첫 두 마디는 쉼)
                top = notes[3] + 12
                scale = [top, notes[4]+12, notes[2]+12+12 if False else notes[2]+12, top+2 if kind=='' else top+1]
                rhythm = random.choice([[0,2,3],[0,1.5,3],[0,2],[1,3]])
                for b in rhythm:
                    n = random.choice(scale[:3]); st = t + int(b*T)
                    v = 48 + random.randint(-5,5)
                    ev.append((st,'on',n,v)); ev.append((st+int(T*1.8),'off',n,0))
            t += bar
    # 마지막 화음 길게
    root,kind = prog[0]; notes = chord(root, kind, 2 if NOTE[root] > 6 else 3)
    for n in notes + [notes[3]+12]:
        ev.append((t,'on',n,36)); ev.append((t+T*8,'off',n,0))
    ev.append((t+T*8,'cc',64,0))
    ev.sort(key=lambda e:(e[0], 0 if e[1]=='off' else 1))
    last = 0
    for tick,typ,n,v in ev:
        d = tick-last; last = tick
        if typ == 'cc': tr.append(mido.Message('control_change', control=n, value=v, channel=0, time=d))
        elif typ == 'on': tr.append(mido.Message('note_on', note=n, velocity=v, channel=0, time=d))
        else: tr.append(mido.Message('note_off', note=n, velocity=0, channel=0, time=d))
    mid.save(f'{name}.mid')
for k,v in PIECES.items(): build(k, **v)
print('ok')
