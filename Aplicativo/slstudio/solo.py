"""Composição 100% local para os 40 pontos da SL, sem novo emissor de hardware."""
from __future__ import annotations
from functools import lru_cache
from math import sin,cos,hypot
from .geometry import CENTERS
from .artemis import Frame,tick_ms
import threading

@lru_cache(maxsize=32)
def coordinates(count,mask,orientation=0):
    # Proporção do mapa físico. A cena usa os limites dos pontos selecionados.
    if count==104:
        from .vata_mapa import KEYS,WIDTH,HEIGHT
        return tuple((i,*k.center) for i,k in enumerate(KEYS) if mask[i]=='1'),WIDTH/HEIGHT
    centers=CENTERS
    if count>40:
        centers=(*centers,*((x,9.5+20*(11-y if orientation&(1<<i) else y))
                            for i,x in enumerate((194.,217.),4) for y in range(12)),
                 *((-50+19.5*(19-i if orientation&64 else i),280.) for i in range(20)))
    indexes=[i for i in range(count) if mask[i]=='1']
    if not indexes:return (),1.
    xy=[centers[i] for i in indexes]
    x,y=zip(*xy);x0=min(x)-8;y0=min(y)-9.5
    w=max(x)+8-x0;h=max(y)+9.5-y0
    return tuple((i,(a-x0)/w,(b-y0)/h) for i,(a,b) in zip(indexes,xy)),w/h

def blend(a,b,t):
    t=min(1.,max(0.,t))
    return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t)
def rgb(p,level=1.):
    return bytes(min(255,max(0,int(u*level+.5))) for u in p)
def smooth(v):
    v=max(0.,min(1.,v))
    return v*v*(3.-2*v)
def effect(count,mask,palette,style,t,amount=100,kick=0.,orientation=0):
    """Os mesmos gradientes espaciais do plugin, com fundo preto fora da seleção."""
    if style>=9:
        from .partituras import frame
        return frame(style,palette,t,amount,orientation,mask[:count])
    out=bytearray(3*count)
    positions,ratio=coordinates(count,mask,orientation)
    if not amount or not positions:return bytes(out)
    a,b,c=(bytes.fromhex(v[1:]) for v in palette)
    power=amount*.01
    wave=sin(t*1.35);roll=cos(t*.85);diag=hypot(ratio,1.)
    stops=(a,b,c,b,a)
    knots=(0.,.24,.5,.76,1.)
    gain=(1.,)*5
    radial=None
    if style==1:line=(-.12+.33*wave,.2+.18*roll,.98+.33*wave,.75+.18*roll)
    elif style==2:
        xx=t*.32%2.-1
        line=(xx,.4,xx+1,.6)
        gain=(.15,.48,1.,.48,.15);knots=(0.,.3,.5,.7,1.)
    elif style==3:
        stops=(c,b,a,b,c);radial=(.5+.38*cos(t*1.44),.5+.38*sin(t*1.44),diag*.67)
    elif style==4:
        line=(0.,.15*roll,1.,.5+.15*roll)
        stops=(a,b,c,a,b);power*=.66
    elif style==5:radial=(.5,.5,diag*(.56+.19*roll));power*=.68+.32*wave
    elif style==6:line=(0.,0.,.4+.16*roll,1.);stops=(b,a,b,a,b);power*=.45
    elif style==7:radial=(.5+.22*wave,.5+.14*roll,diag*(.42+.18*kick+.1*roll));power*=.76+.24*kick
    elif style==8:line=(.4,-.35+.32*roll,.57,1.10+.32*roll);stops=(c,b,a,b,c)
    else:return bytes(out)
    if not radial:
        x0,y0,x1,y1=line;dx=(x1-x0)*ratio;dy=y1-y0
        den=dx*dx+dy*dy
    for i,x,y in positions:
        if radial:
            cx,cy,r=radial;q=hypot((x-cx)*ratio,y-cy)/r
        else:q=((x-x0)*ratio*dx+(y-y0)*dy)/den
        q=1.-abs(q%2.-1.)
        k=0 if q<=knots[1] else 1 if q<=.5 else 2 if q<=knots[3] else 3
        f=(q-knots[k])/(knots[k+1]-knots[k])
        out[i*3:i*3+3]=rgb(blend(stops[k],stops[k+1],f),power*(gain[k]+(gain[k+1]-gain[k])*f))
    if style in (4,6):
        celeb=style==4
        for i in range(24):
            phase=(i*.618034+t*(.22 if celeb else .073)*(1+(i%4)*.26))%1.
            x=(i+1)*.381966%1+.05*sin(i*2.7+t*1.6);y=phase if celeb else 1.-phase
            radius=diag*(.051 if celeb else .035)*(1.+.25*sin(i+t*2))
            amp=smooth(phase*6)*smooth((1-phase)*6)*amount*.01
            color=stops[0] if i%3==2 else c if i%3==0 else b
            for index,px,py in positions:
                factor=max(0.,min(1.,(radius+.022-hypot((x-px)*ratio,y-py))/.044))
                if factor<=0:continue
                k=index*3
                out[k:k+3]=rgb(blend(out[k:k+3],color,amp*factor))
    return bytes(out)

def bars(plan,levels,peaks,palette):
    out=bytearray(120)
    a,b,c=(bytes.fromhex(x[1:]) for x in palette)
    for lane,(start,n) in enumerate(((0,12),(12,8),(20,12),(32,8))):
        height=levels[lane]*.001;peak=peaks[lane]*.001
        for j in range(n):
            key=start+j
            if not plan.pixels[4*key+3]:continue
            i=j if plan.flip&(1<<lane) else n-1-j
            x=(i+.5)/n
            col=blend(a,b,x/.52) if x<=.52 else blend(b,c,(x-.52)/.48)
            level=plan.bg*.01+max(0.,min(1.,height*n-i))*(1.-plan.bg*.01)
            if plan.trail and peak>.15 and i==min(n-1,int(peak*n)) and peak>height+.025:
                col=blend(c,(255,255,255),.46)
                level=.75
            out[3*key:3*key+3]=rgb(col,level*.01*plan.strength)
    return bytes(out)

class Local:
    """Produção por demanda, no relógio já usado para ler a cor do Artemis."""
    def __init__(self):
        self.lock=threading.Lock()
        self.plan=None;self.until=0.;self.serial=0
        self.last=self.last_key=self.last_colors=None
        self.epoch=self.next=0.
    def update(self,plan,now):
        with self.lock:
            self.until=now+1.15 if plan else 0.
            if self.plan==plan:return
            self.plan=plan;self.next=0.
            self.last=self.last_key=self.last_colors=None;self.epoch=now
            if plan:self.mask=''.join('1' if x else '0' for x in plan.pixels[3:160:4])
    def sample(self,now,levels,peaks,kick):
        with self.lock:
            p=self.plan
            if not p or now>self.until or '1' not in self.mask:return
            if now<self.next and self.last:return self.last
            if p.flags&1:
                key=levels,peaks,p.tones(now,kick)
                if self.last_key!=key:
                    self.last_colors=bars(p,*key)
                    self.last_key=key
            elif p.flags&16:
                self.last_colors=effect(40,self.mask,p.palette,p.effect,(now-self.epoch)*p.speed*.01,p.strength,levels[6]*.001)
            elif p.flags&(2|32) and self.last_colors is None:
                self.last_colors=b''.join(p.pixels[j:j+3] if p.pixels[j+3] else b'\0\0\0' for j in range(0,160,4))
            if self.last_colors is not None:
                self.serial+=1;self.next=now+.018
                self.last=Frame(-4,self.serial,tick_ms(),40,self.last_colors)
                return self.last
