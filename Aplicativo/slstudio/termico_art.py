"""Mostrador circular do aviso. O conteúdo é estável, só a moldura respira."""
from functools import lru_cache
from math import cos,sin,pi
from PIL import Image,ImageDraw,ImageFilter,ImageFont
from pathlib import Path
import os
from . import idioma

S=2
N=400
INK=(255,250,247)
SECOND=(223,218,222)

def blend(a,b,f):
    return tuple(round(x+(y-x)*f) for x,y in zip(a,b))

@lru_cache(maxsize=24)
def face(name,size):
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    try:return ImageFont.truetype(str(fonts/(name+'.ttf')),size*S)
    except OSError:return ImageFont.truetype(str(fonts/'segoeuib.ttf'),size*S)

def box(*args):
    return tuple(round(v*S) for v in args)

def label(d,xy,string,size,color=INK,width=330,name='segoeuib'):
    for pt in range(size,8,-1):
        f=face(name,pt)
        l,t,r,b=d.textbbox((0,0),string,font=f)
        if r-l<=width*S:break
    x,y=box(*xy)
    d.text((round(x-(l+r)*.5),round(y-(t+b)*.5)),string,fill=color,font=f)

def at(deg,r):
    a=deg*pi/180
    return box(200+cos(a)*r,200+sin(a)*r)

@lru_cache(maxsize=1)
def rim():
    m=Image.new('L',(N*S,N*S))
    d=ImageDraw.Draw(m)
    for i in range(4):
        a=45+i*90
        d.arc(box(6,6,394,394),a+2,a+88,255,7*S)
        d.arc(box(16,16,384,384),a+4,a+86,136,2*S)
        d.line((at(a,184),at(a,194)),255,3*S)
    return m.resize((N,N),Image.Resampling.LANCZOS)

@lru_cache(maxsize=2)
def background(rgb,lang):
    size=N*S
    base=(11,12,19)
    accent=blend(rgb,INK,.23)
    circle=Image.new('RGB',(size,size))
    d=ImageDraw.Draw(circle)
    for r in range(200,0,-1):
        col=blend(base,rgb,.025+.31*(r/200)**6)
        d.ellipse(box(200-r,200-r,200+r,200+r),fill=col)
    glow=Image.new('L',(size,size),0)
    ImageDraw.Draw(glow).ellipse(box(140,12,260,119),fill=70)
    circle.paste(rgb,(0,0,size,size),glow.filter(ImageFilter.GaussianBlur(34*S)))
    for i in range(0,360,3):
        long=i%15==0
        if abs(i-90)<23 or abs(i-270)<23:continue
        d.line((at(i,169 if long else 174),at(i,178)),blend(rgb,INK,.16) if long else blend(rgb,base,.38),2*S if long else S)
    d.line(box(84,127,316,127),blend(rgb,SECOND,.31),width=S)
    for s in (-1,1):
        for j in range(3):
            x=200+s*(46+9*j)
            d.line(box(x,55,x-6*s,66),blend(rgb,INK,.33-.13*j),width=3*S)
    # Pictograma próprio, sem depender de emoji ou da fonte do sistema.
    tri=[box(200,36),box(175,77),box(225,77)]
    d.polygon(tri,accent)
    for x,y in tri:d.ellipse((x-3*S,y-3*S,x+3*S,y+3*S),fill=accent)
    d.line(tri+[tri[0]],accent,6*S)
    d.rounded_rectangle(box(197,46,203,62),3*S,fill=base)
    d.ellipse(box(196.5,67,203.5,74),fill=base)
    label(d,(200,104),idioma.tr('ALERTA TÉRMICO'),25,INK,255)
    return circle

@lru_cache(maxsize=5)
def content(rgb,rows,demo,cooling,lang):
    im=background(rgb,lang).copy()
    d=ImageDraw.Draw(im)
    accent=blend(rgb,INK,.45)
    dual=len(rows)>1
    if dual:d.line(box(200,150,200,273),blend(rgb,SECOND,.24),S)
    for j,(k,v,limit) in enumerate(rows):
        x=(123,277)[j] if dual else 200
        w=132 if dual else 263
        label(d,(x,154),k.upper(),27,accent,w)
        text='—' if v is None else str(v)
        size=72 if dual else 96
        width=100 if dual else 190
        delta=15 if dual else 21
        label(d,(x-delta,213),text,size,INK,width,'bahnschrift')
        f=face('bahnschrift',size)
        span=min(width,d.textlength(text,font=f)/S)
        label(d,(x-delta+span*.5+delta+1,198 if dual else 192),'°C',23 if dual else 32,SECOND,delta*2+4)
        label(d,(x,272),idioma.local('Limite','Limit','Seuil')+' '+str(limit)+' °C',19 if dual else 22,SECOND,w+5)
    missing=any(v is None for k,v,l in rows)
    state='TESTE' if demo else 'SEM LEITURA' if missing else 'RESFRIANDO' if cooling else 'LIMITE ATINGIDO'
    state=idioma.tr(state)
    w=192 if len(state)>12 else 162 if len(state)>6 else 111
    d.rounded_rectangle(box(200-w/2,300,200+w/2,339),radius=19*S,fill=blend(rgb,(15,13,22),.78),outline=blend(rgb,INK,.23),width=S)
    label(d,(200,319),state,18,INK,w-18)
    d.line(box(180,357,220,357),accent,width=3*S)
    return im.resize((N,N),Image.Resampling.LANCZOS)

def draw(alert,now,angle=0):
    rows=tuple((k,None if v is None else round(v),limit) for k,v,limit in alert.rows)
    result=content(alert.rgb,rows,alert.demo,alert.cooling,idioma.CURRENT).copy()
    result.paste(alert.color(now),(0,0,N,N),rim())
    if angle:
        result=result.transpose((None,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90)[angle])
    return result
