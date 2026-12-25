"""Painéis do Lumen. O serviço atual desenha seus próprios anéis e lê os sensores."""
from __future__ import annotations

from dataclasses import dataclass,replace
from datetime import datetime
import math
from functools import lru_cache
from PIL import Image,ImageDraw
from . import media,idioma
from . import measurements
from .media import label,dash

@dataclass(frozen=True)
class Instrument:
    label:str
    subtitle:str
    kind:int
    style:int
    colors:tuple
    symbol:str

PANELS={
    'cpu':Instrument('Núcleo','Temperatura da CPU',1,0,('#54f6d4','#417dff','#091727'),'°C'),
    'load':Instrument('Pulso','Uso da CPU',0,2,('#ffb465','#ff5867','#200e1e'),'%'),
    'rpm':Instrument('Turbina','Velocidade da SL',6,1,('#c2acff','#6870ff','#17152b'),'rpm'),
    'gpu':Instrument('Cobalto','Temperatura da GPU',4,3,('#75e2ff','#3150ee','#061727'),'°C'),
    'gpu-load':Instrument('Horizonte','Uso da GPU',3,4,('#ff9ac6','#a666f7','#1e1034'),'%'),
}

OPTIONS={**PANELS,'cpu-uso':replace(PANELS['cpu'],kind=0,symbol='%',subtitle='Uso da CPU'),
         'gpu-uso':replace(PANELS['gpu'],kind=3,symbol='%',subtitle='Uso da GPU')}

def variant(key,values):
    return key+'-uso' if key in ('cpu','gpu') and measurements.mode(values,key)==measurements.LOAD else key

def rgb(hex_color):
    return tuple(bytes.fromhex(hex_color[1:]))

def solid(code):
    # Os dois espaços de cor são gravados pelo serializador WPF local.
    from .color import LUT
    r,g,b=rgb(code)
    return dict(ColorContext=None,A=255,R=r,G=g,B=b,ScA=1.,ScR=LUT[r],ScG=LUT[g],ScB=LUT[b])

def sensor_config(original,panel):
    p=OPTIONS[panel]
    a,b,c=p.colors
    info=dict(zip(('Color1','Color2','BgColor','MainFontColor','FontTopColor','FontBottomColor'),
                  map(solid,(a,b,c,'#f3f8ff',a,'#b4cbe0')),strict=True))
    return dict(Info=info,Style=p.style,Type=p.kind,Rotate=original['Rotate'],
                SensorLoopTimeInterval=10,NamedPipeName=None,
                SensorBackgroundPath=original['SensorBackgroundPath'],Sensor6Colors=2,Sensor7Colors=0)

def match_sensor(actual,expected):
    sensor=actual.get('Sensor') or {}
    if (actual.get('MediaType')!=4 or actual.get('Rotate')!=expected['Rotate']
        or sensor.get('Style')!=expected['Style'] or sensor.get('Type')!=expected['Type']
        or actual.get('SensorBackgroundPath')!=expected['SensorBackgroundPath']
        or actual.get('NamedPipeName') or actual.get('Sync') is not None):return False
    info=actual.get('Info') or {}
    return all(all((info.get(name) or {}).get(ch)==val[ch] for ch in 'RGBA')
               for name,val in expected['Info'].items())

def metric(key,values):
    return {1:values.temp,0:values.load,6:values.rpm,4:getattr(values,'gpu_temp',None),
            3:getattr(values,'gpu_load',None)}.get(OPTIONS[variant(key,values)].kind)

def draw(key,values):
    """Visualização local e desenho para o modo USB direto."""
    value=metric(key,values)
    theme=getattr(values,'theme',None)
    if theme:
        from .layers import text
        p=OPTIONS[variant(key,values)]
        image=Image.new('RGB',(400,400),p.colors[-1])
        d=ImageDraw.Draw(image)
        width=theme['width'];accent=theme['secondary']
        ratio=0 if value is None else min(1,max(0,value/(1900 if p.kind==6 else 100)))
        d.arc((25,25,375,375),135,405,fill='#304055',width=width)
        if ratio:d.arc((25,25,375,375),135,135+270*ratio,fill=accent,width=width)
        resource='S L' if p.kind==6 else ('G P U' if p.kind in (3,4) else 'C P U')
        small=min(39,theme['small'])
        label2='ROTAÇÃO' if p.kind==6 else 'USO' if p.kind in (0,3) else 'TEMPERATURA'
        for y,s,pt,ink,limit in ((93,resource,small,accent,231),(185,dash(None if value is None else round(value)),
                 min(118,2*theme['size']),theme['primary'],275),(263,p.symbol.upper(),small,accent,193),
                 (319,label2,min(small,21),accent,198)):
            text(image,200,y,s,pt,ink,theme['font'],limit,theme['stroke'])
        return image
    return _panel(variant(key,values),None if value is None else round(value),idioma.CURRENT).copy()

@lru_cache(maxsize=7)
def _panel(key,reading,lang):
    p=OPTIONS[key]
    a,b,bg=p.colors
    image=Image.new('RGB',(400,400),bg)
    d=ImageDraw.Draw(image)
    def point(r,angle):
        u=math.radians(angle)
        return (round(200+r*math.cos(u)),round(200+r*math.sin(u)))
    # A temperatura bruta continua no serviço e na interface.
    ratio=0 if reading is None else min(1,max(0,reading/(1900 if p.kind==6 else 100)))
    lo,hi=rgb(b),rgb(a)
    for i in range(81):
        t=i/80
        color=tuple(round(x*(1-t)+y*t) for x,y in zip(lo,hi)) if reading is not None and t<=ratio else '#304055'
        angle=135+270*t
        d.line([point(154 if i%10==0 else 161,angle),point(180,angle)],color,5)
    d.arc((52,52,348,348),135,405,fill='#304055',width=2)
    if ratio>0:d.arc((52,52,348,348),135,135+270*ratio,fill=a,width=3)
    resource='S L' if p.kind==6 else ('G P U' if p.kind in (3,4) else 'C P U')
    label(d,(200,104),resource,23,a)
    label(d,(200,186),dash(reading),96,limit=260)
    label(d,(200,263),p.symbol.upper(),28,a)
    label(d,(200,319),('ROTAÇÃO' if p.kind==6 else 'USO' if p.kind in (0,3) else 'TEMPERATURA'),17,'#c4cfe4',limit=179)
    d.rounded_rectangle((183,353,217,357),radius=2,fill=a)
    return image

