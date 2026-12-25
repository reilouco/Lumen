from origem import NEW,OUT,HERE,digest
import os,json,sys,hashlib,re,itertools
from pathlib import Path
src=OUT if '--instalado' in sys.argv else NEW
sys.path.insert(0,str(src))
from slstudio import glitch as g
assert os.path.samefile(g.__file__,src/'slstudio/glitch.py')
base=HERE/'Glitch2'
def validate():
    original=json.loads((base/'visor_original.json').read_text('utf8'))
    assert digest(src/'slstudio/glitch.png')==original['arte']
    assert digest(src/'previas-lcd/glitch.mp4')==original['filme']
    assert digest(src/'previas-lcd/glitch.webp')==original['poster']
    assert len(original['frames'])==g.STEPS==480
    series=[g.frame(n/g.HZ) for n in range(g.STEPS)]
    delta=[0]*84
    starved=[0]*84
    dark_lanes=[0]*len(g.SECTIONS)
    widest=[0]*len(g.SECTIONS)
    lit=[]
    for n,row in enumerate(series):
        assert hashlib.sha256(g.render(n/g.HZ).tobytes()).hexdigest()==original['frames'][n],n
        prev=series[n-1]
        on=[]
        for i in range(84):
            offset=i*4
            delta[i]+=int(max(abs(row[k]-prev[k]) for k in range(offset,offset+3))>110)
            on.append(max(row[offset:offset+3])>=16)
            starved[i]+=int(not on[-1])
        lit.append(sum(on))
        j=0
        for line,width in enumerate(g.SECTIONS):
            group=on[j:j+width]
            gap=max([len(list(run)) for key,run in itertools.groupby(group) if not key] or [0])
            dark_lanes[line]+=int(gap>=2)
            widest[line]=max(widest[line],gap)
            j+=width
    print('LCD idêntico em',len(series),'quadros. Pontos acesos',min(lit),max(lit),'Saltos individuais',min(delta),max(delta),flush=True)
    print('Quadros com cortes por fileira',dark_lanes,'maior bloco apagado',widest,flush=True)
    assert min(dark_lanes)>50 and min(widest)>=2 and min(delta)>24 and min(starved)>0 and max(starved)<300
    assert min(lit)>32 and max(lit)<82
    assert len(set(series))==g.STEPS
    assert all(g.frame(t/40)==g.frame(t/40+12) for t in range(480))
    hits=[]
    for p in src.rglob('*'):
        if p.suffix.lower() not in ('.py','.pyw','.json','.md','.html','.txt','.ini','.qml','.xml') or (p.parent==src and p.name.lower().startswith('restaurar ')):continue
        txt=p.read_text('utf8',errors='ignore')
        if re.search(r'(?i)fixar|\bfixad[ao]s?\b|\bfixaç\w+|\bcena fixa\b',txt):hits.append(p.name)
    print('Ocorrências residuais',hits,flush=True)
    assert not hits
    return True
if __name__=='__main__':validate()
