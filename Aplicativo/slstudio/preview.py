"""Esquema de posição da SL 120. O centro mostra a mídia local, ampliada para leitura."""
from __future__ import annotations
from functools import lru_cache
import math
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from .geometry import DOTS, ORDER, TRACKS
from .color import verify

SIDE=400
def segment(i):
    _,inside,p,n=ORDER[i]
    x,y=DOTS[i]
    before=DOTS[i-1] if p else (x,y-18)
    after=DOTS[i+1] if p+1<n else (x,y+18)
    def mid(other,gap):
        a,b=other
        k=.5-gap/math.dist(other,(x,y))
        return x+(a-x)*k,y+(b-y)*k
    return mid(before,1.1),(x,y),mid(after,1.1)
SEGMENTS=tuple(segment(i) for i in range(40))

def nearest(x,y):
    # A faixa externa tem menos LEDs e distância maior entre seus centros.
    # Aceitar toda a região iluminada, inclusive nas pontas diagonais.
    def distance(i):
        _,inner,_,_=ORDER[i]
        a,m,b=SEGMENTS[i]
        def part(v):
            dx,dy=v[0]-m[0],v[1]-m[1]
            t=max(0,min(1,((x-m[0])*dx+(y-m[1])*dy)/(dx*dx+dy*dy)))
            return math.hypot(x-m[0]-dx*t,y-m[1]-dy*t)
        return min(part(a),part(b)) / (13 if inner else 9)
    i=min(range(40),key=distance)
    return i if distance(i)<=1 else None
def radial(angle,r,org=200.):
    return org+math.cos(angle)*r,org+math.sin(angle)*r
def corner(d,x,y):
    d.ellipse((x-10,y-10,x+10,y+10),fill='#070c14',outline='#36465c',width=2)
    d.ellipse((x-6,y-6,x+6,y+6),fill='#182334')
    d.line((x-3,y,x+3,y),fill='#35465a',width=1)
    d.line((x,y-3,x,y+3),fill='#35465a',width=1)

@lru_cache(maxsize=1)
def base():
    im=Image.new('RGB',(400,400),'#131c29');d=ImageDraw.Draw(im)
    d.rounded_rectangle((7,6,392,393),32,fill='#1d293b',outline='#34445a',width=2)
    d.rounded_rectangle((15,15,384,384),28,fill='#101723',outline='#263448')
    for x in (43,357):
        for y in (30,370):corner(d,x,y)
    for i in range(6):
        d.ellipse((31+i,31+i,369-i,369-i),outline=('#26344a','#243247','#1e2939','#111923','#0a111c','#101725')[i])
    d.ellipse((37,37,363,363),fill='#0a111b')
    for k in range(9):
        a=k*math.tau/9
        pts=[]
        for j in range(17):
            t=j/16
            pts.append(radial(a+t*t*.63,81+80*t))
        for j in range(16,-1,-1):
            t=j/16
            pts.append(radial(a+.37+.49*t,81+80*t))
        d.polygon(pts,fill='#1d2939')
        d.line(pts[:17],fill='#304157',width=1)
        d.line(pts[17:],fill='#152030',width=2)
    for track in TRACKS:
        path=[SEGMENTS[track[0]][0],*(DOTS[i] for i in track),SEGMENTS[track[-1]][2]]
        w=14 if ORDER[track[0]][1] else 7
        d.line(path,fill='#334159',width=w+7,joint='curve')
        d.line(path,fill='#080f1c',width=w+5,joint='curve')
    d.ellipse((96,96,304,304),fill='#070c16',outline='#394a5d',width=2)
    d.ellipse((101,101,299,299),fill='#151f2c',outline='#223043',width=2)
    return im

@lru_cache(maxsize=1)
def stencils():
    # O desenho é fixo. Em cada quadro só mudam as 40 cores da paleta.
    paint=Image.new('L',(SIDE*2,SIDE*2))
    beam=Image.new('L',(SIDE,SIDE))
    light,g=ImageDraw.Draw(paint),ImageDraw.Draw(beam)
    for i,(points,(_,inside,_,_)) in enumerate(zip(SEGMENTS,ORDER,strict=True),1):
        w=14 if inside else 6
        g.line(points,fill=i,width=w+6,joint='curve')
        light.line([(round(2*x),round(2*y)) for x,y in points],fill=i,width=w*2,joint='curve')
    alpha=paint.point([0]+[255]*255).resize((SIDE,SIDE),Image.Resampling.LANCZOS)
    # Estenda as cores para cobrir pixels parciais da borda antisserrilhada.
    indices=paint.resize((SIDE,SIDE),Image.Resampling.NEAREST)
    indices.paste(indices.filter(ImageFilter.MaxFilter(3)),mask=indices.point([255]+[0]*255))
    return indices,beam,alpha

def lights(pixels=None,sel=None):
    im=base().copy()
    if pixels is None:pixels=((21,33,49),)*40
    palette=bytes(3)+bytes(c for rgb in verify(pixels) for c in rgb)
    indices,beam,opacity=stencils()
    strips=indices.copy()
    strips.putpalette(palette)
    glow=beam.copy()
    glow.putpalette(palette)
    glow=glow.convert('RGB')
    im.paste(strips.convert('RGB'),(0,0),opacity)
    d=ImageDraw.Draw(im)
    if sel is not None and 0<=sel<len(DOTS):
        x,y=DOTS[sel]
        d.ellipse((x-10,y-10,x+10,y+10),outline='#101723',width=4)
        d.ellipse((x-9,y-9,x+9,y+9),outline='#ffffff',width=2)
    return ImageChops.screen(im,glow.filter(ImageFilter.GaussianBlur(radius=10)).point(lambda c:c*.55))


@lru_cache(maxsize=6)
def mask(size):
    m=Image.new('L',(size*2,size*2),0)
    ImageDraw.Draw(m).ellipse((0,0,size*2-1,size*2-1),fill=255)
    return m.resize((size,size),Image.Resampling.LANCZOS)
def render(static,lcd,side=400,large=False):
    if large:
        image=Image.new('RGB',(side,side),'#131c29')
        rad=side-6
    else:
        image=static.resize((side,side),Image.Resampling.LANCZOS)
        rad=round(side*.469)
    if lcd is not None:
        cut=(side-rad)//2
        image.paste(lcd.resize((rad,rad),Image.Resampling.LANCZOS),(cut,cut),mask(rad))
    return image

@lru_cache(maxsize=1)
def brushes(side):
    """Máscaras locais na escala da janela. O desfoque não roda durante o efeito."""
    k=side/SIDE
    frame=base().resize((side,side),Image.Resampling.LANCZOS)
    pieces=[]
    for path,(_,inner,_,_) in zip(SEGMENTS,ORDER,strict=True):
        margin=39 if inner else 35
        xx,yy=zip(*path)
        x=max(0,math.floor((min(xx)-margin)*k))
        y=max(0,math.floor((min(yy)-margin)*k))
        w=min(side,math.ceil((max(xx)+margin)*k))-x
        h=min(side,math.ceil((max(yy)+margin)*k))-y
        def stroke(width,level):
            shape=Image.new('L',(2*w,2*h))
            xy=[(round((a*k-x)*2),round((b*k-y)*2)) for a,b in path]
            ImageDraw.Draw(shape).line(xy,fill=level,width=round(width*k*2),joint='curve')
            return shape.resize((w,h),Image.Resampling.LANCZOS)
        def local(a):
            left,top,right,bottom=a.getbbox()
            return (x+left,y+top),a.crop((left,top,right,bottom))
        beam=14 if inner else 6
        glow=stroke(beam+6,150).filter(ImageFilter.GaussianBlur(radius=10*k))
        pieces.append((local(glow),local(stroke(beam,255))))
    return frame,tuple(pieces)


def paint_leds(pixels,sel,side):
    base_image,pieces=brushes(side)
    im=base_image.copy()
    px=verify(pixels) if pixels is not None else ((21,33,49),)*40
    for rgb,((xy,halo),_) in zip(px,pieces):
        if any(rgb):
            im.paste(tuple(min(255,x+t) for x,t in zip(rgb,(16,24,35))),xy,halo)
    for rgb,(_, (xy,line)) in zip(px,pieces):im.paste(rgb,xy,line)
    if sel is not None and 0<=sel<len(DOTS):
        d=ImageDraw.Draw(im)
        x,y=DOTS[sel]
        k=side/SIDE
        for r,color,w in ((10,'#101723',4),(9,'#ffffff',2)):
            d.ellipse(((x-r)*k,(y-r)*k,(x+r)*k,(y+r)*k),outline=color,width=max(1,round(w*k)))
    return im


class Surface:
    """Guarda só a última moldura e o último LCD. Sem fila de imagens."""
    def __init__(self,side):
        self.side=side
        self.last_leds=self.last_lcd=self.frame=self.thumb=None

    def draw(self,pixels,sel,lcd,large):
        side=self.side
        if large:
            image=Image.new('RGB',(side,side),'#131c29')
            rad=side-6
        else:
            if self.last_leds!=(pixels,sel):
                self.frame=paint_leds(pixels,sel,side)
                self.last_leds=(pixels,sel)
            image=self.frame.copy()
            rad=round(side*.469)
        if lcd is not None:
            if lcd is not self.last_lcd or self.thumb.width!=rad:
                self.thumb=lcd.resize((rad,rad),Image.Resampling.LANCZOS,reducing_gap=1.5)
                self.last_lcd=lcd
            cut=(side-rad)//2
            image.paste(self.thumb,(cut,cut),mask(rad))
        return image

    def release(self):
        self.last_leds=self.last_lcd=self.frame=self.thumb=None
        brushes.cache_clear()


def badge():
    from .identity import mark
    return mark()
