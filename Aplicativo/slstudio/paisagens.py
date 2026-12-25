"""Atmosfera do LCD. O mapa lógico tem 12 + 8 amostras de cada lado."""
from __future__ import annotations
import ctypes as C,threading
from functools import lru_cache
from pathlib import Path
from math import sin,cos,tau
from PIL import Image,ImageDraw,ImageChops
from . import assets,rituais
from .dials import mix,point
from .geometry import palette

LIB=Path(__file__).with_name('AtmosferaSL.dll')
DIGEST='b86c17a9c639d97425adeb2477f6338a016d5567d023c141374338e76c0a24a5'
N=256
_LOCAL=threading.local()
@lru_cache(1)
def _load():
    if LIB.resolve()!=LIB or LIB.is_symlink() or assets.checksum(LIB,2_000_000)!=DIGEST:
        raise ValueError('Confira a biblioteca AtmosferaSL.')
    dll=C.CDLL(str(LIB),winmode=0x900)
    fn=dll.draw_sl
    fn.argtypes=(C.c_int,C.c_char_p,C.c_int,C.c_float,C.c_void_p,C.c_int,C.c_int)
    fn.restype=C.c_int
    return fn
def native(mode,px,t,tint=22):
    packed=bytes(v for color in px for v in color)
    n=400 if mode==3 else N
    if not hasattr(_LOCAL,'pixels'):_LOCAL.pixels={}
    buffers=_LOCAL.pixels
    if n not in buffers:buffers[n]=C.create_string_buffer(3*n*n)
    data=buffers[n]
    if not _load()(mode,packed,len(packed),float(t%1800.),data,len(data),tint):
        raise ValueError('A atmosfera precisa de 40 cores válidas.')
    im=Image.frombytes('RGB',(n,n),data)
    return im if mode==3 else im.resize((400,400),Image.Resampling.BILINEAR)
@lru_cache(5)
def rim(depth):
    # Centro intocado, inclusive nos painéis com números ou legendas grandes.
    stops=Image.radial_gradient('L').resize((400,400),Image.Resampling.BILINEAR)
    return stops.point([round(255*depth*.01*min(1.,max(0.,(k-107)/73))**2) for k in range(256)])
@lru_cache(2)
def atmosphere(px):
    return native(0,px,0)
def border(im,px,depth):
    if not depth or not px:return im
    if im.mode!='RGB':im=im.convert('RGB')
    color=atmosphere(tuple(tuple(c) for c in px))
    return Image.composite(ImageChops.screen(im,color),im,rim(depth))

def glint(f,x,y,size,color):
    f.d.polygon([(x,y-size),(x+size*.22,y-size*.22),(x+size*.85,y),(x+size*.22,y+size*.22),
                 (x,y+size),(x-size*.22,y+size*.22),(x-size*.85,y),(x-size*.22,y-size*.22)],color)
def land(f,view,px):
    t=f.t*view.config['rate']*.01
    key=f.key
    mode=rituais.SKIES.index(key)+1
    incoming=px if px is not None else palette()
    if not hasattr(f,'soft') or t<getattr(f,'past',0.) or t-f.past>.45:f.soft=incoming
    else:
        fraction=1-.28**(max(0.,t-f.past)*14)
        f.soft=tuple(mix(a,b,fraction) for a,b in zip(f.soft,incoming))
    f.past=t
    f.im=native(mode,f.soft,t,view.config['gravity']);f.d=ImageDraw.Draw(f.im)
    if mode==3:return
    if not any(max(c)>4 for c in incoming):return
    if mode!=4:
        for i in range(13):
            angle=(i*137.5+27)%360
            x,y=point(angle,126+i*17%64)
            if mode==1 and y>140:continue
            if mode==2 and y>180 and x<155:continue
            glint(f,x,y,2.4+1.55*sin(t*1.9+i),mix(f.soft[i*3],'#e8f3ff',.72))
    if mode==1:
        x=257+8*cos(t*.18);y=99+4*sin(t*.17)
        f.glow(x,y,39,'#7595c5')
        f.circle(x,y,18,'#d7e8f9')
        f.circle(x-6,y-5,16,'#6a87b2')
        # O reflexo da lua é interrompido pelas ondas.
        for i in range(23):
            dx=sin(i*13+t*2)*(1+i*.36)
            q=247+4.8*i+2*sin(t*2+i)
            length=(2+sin(i*6+t))*4
            f.d.line((x+dx-length,q,x+dx+length,q),mix('#1d2b45','#c4e7fd',.48*(1-i/25)),1)
        # Barco distante, sem texto por cima do Ambilight.
        x=124+24*sin(.24*t);y=265+2*sin(1.7*t)
        f.d.polygon([(x-16,y),(x+16,y-1),(x+10,y+5),(x-10,y+5)],'#050d18')
        f.d.line((x,y,x,y-21),'#101d2e',2)
        f.d.polygon([(x-1,y-20),(x-2,y-3),(x-13,y-3)],'#bfdce8')
        f.d.polygon([(x+2,y-14),(x+10,y-4),(x+2,y-3)],'#6297bb')
    elif mode==2:
        for i in range(2):
            x,y=point(i*179+t*(8+i*4),157+12*i);s=9-i*3
            f.circle(x,y,s,mix(f.soft[i*20],'#c9e8ff',.69))
            f.circle(x+s*.28,y+s*.19,s*.85,mix(f.soft[i*20],'#0c1a34',.65))
    else:
        for i in range(86):
            frac=(i*.618+t*(.12+i%9*.022))%1
            q=i*37.31
            x=200+160*cos(q)*(1-.5*frac)+18*sin(frac*10+q)
            y=412-404*frac
            c=mix(f.soft[i%40],'#ffffda',.37+.39*sin(t*3+i))
            f.circle(x,y,.8+(1-frac)*1.5,mix(c,'#100d21',frac*.58))
def paint(f):
    from .vida import default_snapshot
    view=getattr(f.v,'life',None) or default_snapshot()
    if f.key in rituais.SKIES:land(f,view,f.px)
    else:
        from .vivaz import draw
        draw(f,view)
