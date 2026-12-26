import json,os,sys
sys.path.insert(0,'soknae'); import make_story as m, art
O='soknae/_t'; os.makedirs(O,exist_ok=True)
for day in ('done/20261227','bank/20261228'):
    d=json.load(open(f'soknae/{day}.json')); n=day[-4:]
    keep=[]; g=art.generate
    def gg(*a,**k):
        x=g(*a,**k); keep.append(x); return x
    art.generate=gg; t=art.thumb_art(d); art.generate=g
    for i,x in enumerate(keep): x and x.save(f'{O}/{n}_cand{i+1}.jpg',quality=90)
    if t: t.save(f'{O}/{n}_pick.jpg',quality=93)
    if t and d.get('scenes'):
        for i,x in enumerate(art.scene_art(d,t) or []): x.save(f'{O}/{n}_s{i}.jpg',quality=88)
    if t: art.compose_thumb(t,d['thumb']['line1'],d['thumb']['line2'],f'{O}/{n}_final.jpg')
