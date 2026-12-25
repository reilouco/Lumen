"""Amostras offline e controle de qualidade dos mostradores."""
from arte import *
sys.path[:0]=[str(HOME/'pronto'),str(HOME.parents[2]/'outputs')]
from slstudio import dials,media,faces,gauges
from datetime import datetime
now=datetime(2026,12,21,21,48,36,450000)
vals=media.Values(62,43,1226,63.4,71,87,64,59.8,'Umbrella CORP')
stats=gauges.Stats(31.8,18.1,259,22735.,1862.,178.2,38.2,1.27,'C:')
px=tuple(tuple(round(135+105*sin(i*.27+j*tau/3)) for j in range(3)) for i in range(40))
def diagnostics(indices,store=False):
    scenes=[]
    for i,k in enumerate(faces.KEYS):
        if i not in indices:continue
        model=dials.Dial(k)
        if k in ('grafico','banda'):
            for j in range(51):model.trace.append((j-50,43+21*cos(j*.36)+8*sin(j*.8),70+15*sin(j*.48)))
        base=model.draw(vals,px,now,1.37,stats)
        empty=model.draw(media.Values(),None,now,1.68,gauges.Stats())
        assert base.size==(400,400) and empty.mode=='RGB'
        if store:base.resize((210,210),Image.Resampling.LANCZOS).save(DEST/(k+'.png'))
        scenes.append((k,base))
    sheet(scenes,3 if len(scenes)<=12 else 6,245 if len(scenes)<=12 else 190,'paineis.png')
if __name__=='__main__':
    a=int(sys.argv[1]) if len(sys.argv)>1 else 0
    b=int(sys.argv[2]) if len(sys.argv)>2 else 36
    diagnostics(range(a,b),'salvar' in sys.argv)
