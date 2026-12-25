"""Camadas do visor circular. O mesmo desenho atende à prévia e ao envio."""
from __future__ import annotations
from datetime import datetime
from dataclasses import replace
from functools import lru_cache
import os,math,time
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from . import options as op,media,faces,paleta,optics
from . import idioma

FONT_FILES={'Segoe UI':'segoeuib.ttf','Consolas':'consolab.ttf','Arial':'arialbd.ttf','Georgia':'georgiab.ttf'}
@lru_cache(maxsize=80)
def font(family,pt):
    try:return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/FONT_FILES[family]),pt,layout_engine=ImageFont.Layout.BASIC)
    except (OSError,KeyError):return media.font(pt)
@lru_cache(maxsize=480)
def lettering(text,limit,family,pt,outline):
    ft=font(family,pt)
    for _ in range(3):
        x,y,r,b=ft.getbbox(text,stroke_width=outline)
        if r-x<=limit or pt<=8:break
        pt=max(8,int(pt*limit/(r-x)))
        ft=font(family,pt)
    x,y,r,b=ft.getbbox(text,stroke_width=outline)
    mask=Image.new('L',(max(1,r-x+2),max(1,b-y+2)))
    ImageDraw.Draw(mask).text((1-x,1-y),text,font=ft,fill=255,stroke_width=outline)
    return mask
def text(im,x,y,s,size,col,family='Segoe UI',limit=320,outline=0,opacity=100,align='c'):
    display=str(idioma.tr(s))
    for width,tint in ([(outline,'#080914')] if outline else [])+[(0,col)]:
        mask=lettering(display,round(limit),family,int(size),width)
        if opacity!=100:mask=mask.point(alpha(opacity))
        w,h=mask.size
        left=round(x-(w/2 if align=='c' else w if align=='r' else 0))
        top=round(y-h/2)
        im.paste(tint,(left,top,left+w,top+h),mask)
@lru_cache(40)
def alpha(n):return [round(x*n/100) for x in range(256)]
def luminance(rgb):
    return sum(k*v for k,v in zip((.2126,.7152,.0722),rgb))
def contrast(im,layer):
    x,y=layer['x'],layer['y']
    area=im.crop((max(x-34,0),max(y-19,0),min(x+34,400),min(y+19,400)))
    color=tuple(bytes.fromhex(layer['color'][1:]))
    return abs(luminance(color)-luminance(area.resize((1,1)).getpixel((0,0))))>=68 or layer['stroke']>=2

def number(key,data,stats,now):
    if key=='used':return None if stats.total is None or stats.available is None else stats.total-stats.available
    if key in ('up','down','free'):return getattr(stats,key)
    if key in ('clock','uptime'):return None
    return getattr(data,{'cpu':'temp','gpu':'gpu_temp','gload':'gpu_load','ram':'memory','leds':'fps','fps':'game_fps'}.get(key,key),None)
def angle(key,value):
    maximum={'rpm':2150,'vram':8192,'watts':150,'fps':240,'leds':60,'p99':50,'ms':40,'used':32,'free':1000}.get(key,100)
    return min(1.,max(0.,(value or 0.)/maximum))
def box(x,y,r):return (x-r,y-r,x+r,y+r)
def arc(d,x,y,r,w,a,b,tint):
    if r<2 or w<1 or b<=a:return
    steps=max(1,math.ceil((b-a)/4.))
    inner=max(r-w,0)
    pts=[]
    for i in range(steps+1):
        rad=math.radians(a+(b-a)*i/steps)
        pts.append((math.cos(rad),math.sin(rad)))
    d.polygon([(round(x+r*u),round(y+r*v)) for u,v in pts]+
              [(round(x+inner*u),round(y+inner*v)) for u,v in reversed(pts)],fill=tint)
@lru_cache(maxsize=28)
def tracks(x,y,r,w):
    result=[]
    for inset,a,b in media.ARCS:
        outer=r if inset==9 else r-w-max(2,round(w*.32))
        if outer<2:result.append([]);continue
        n=max(1,math.ceil((b-a)/4))
        path=[math.radians(a+(b-a)*j/n) for j in range(n+1)]
        result.append([(round(x+radius*math.cos(t)),round(y+radius*math.sin(t))) for radius,row in
            ((outer,path),(max(1,outer-w),reversed(path))) for t in row])
    return result
def bars(draw,px,x,y,r,width,opacity):
    for poly,clr in zip(tracks(x,y,r,width),px or ((0,0,0),)*40):
        if poly:draw.polygon(poly,fill=(*clr,opacity))

def draw(im,items,data,px,now,stats,theme=None,pulse=0.):
    if not items:return im
    im=im.copy()
    d=ImageDraw.Draw(im,'RGBA')
    for layer in items:
        if not layer['show'] or not layer['opacity']:continue
        x,y,kind=layer['x'],layer['y'],layer['kind']
        opacity=layer['opacity'];a=round(opacity*2.55)
        r=layer['diameter']//2;w=layer['width']
        tint=layer['color']
        color=(*bytes.fromhex(tint[1:]),a)
        if kind in ('Texto','Dado'):
            key=layer['field']
            msg=idioma.verbatim(layer['text'])
            if kind=='Dado':
                field=paleta.FIELDS[key]
                msg=(paleta.reading(key,data,stats,now) or '—')+(' '+field.unit if field.unit else '')
                if layer['caption']:msg=idioma.verbatim((layer['text'] or idioma.tr(field.label))+'  '+msg)
            distance=max(abs(y-200)+layer['size']*.48,0.)
            limit=max(24,2*(math.sqrt(max(0,198**2-distance**2))-abs(x-200)))
            text(im,x,y,msg,layer['size'],tint,layer['font'],limit,layer['stroke'],opacity)
        elif kind=='Anel SL':bars(d,px,x,y,r,min(r//2,w),a)
        elif kind=='Medidor':
            v=number(layer['field'],data,stats,now)
            d.arc(box(x,y,r),135,405,fill=(73,88,113,a//2),width=w)
            arc(d,x,y,r,w,135,135+270*angle(layer['field'],v),color)
        elif kind=='Batida':
            size=round(r*(.84+.16*pulse))
            d.ellipse(box(x,y,size),outline=(*color[:3],round(a*(.27+.73*pulse))),width=max(1,round(w*(.48+.85*pulse))))
        elif kind=='Anel':d.ellipse(box(x,y,r),outline=color,width=w)
    return im

def alert(im,notice):
    if not notice:return im
    name,value,*shade=notice
    tone=shade[0] if shade else '#ffb973'
    im=im.copy()
    d=ImageDraw.Draw(im,'RGBA')
    d.rounded_rectangle((70,254,330,327),24,fill=(7,14,25,244),outline=tone,width=2)
    text(im,200,273,name,15,tone,'Consolas',213)
    text(im,200,301,value,24,'#f9f8ff','Segoe UI',190)
    return im

def report_view(report,g=None):
    from .dials import radial
    im=radial('#1e3947','#071320').copy()
    d=ImageDraw.Draw(im)
    d.ellipse((9,9,390,390),outline='#2b5360',width=3)
    d.arc((10,10,389,389),207,333,'#6be8ce',4)
    m,s=divmod(report.seconds,60)
    text(im,200,64,'SESSÃO   /   '+f'{m}:{s:02d}',18,'#84f6d5','Consolas',204)
    if g and not all(g[n] for n in ('report_cpu','report_gpu','report_fps')):
        fields=[]
        if g['report_fps']:
            fields.append(('FPS MÉDIO',str(round(report.fps)) if report.fps else '—'))
            fields.append(('MAIOR P99',f'{report.p99:.1f} ms'.replace('.',',') if report.p99 else '—'))
            fields.append(('MAIOR QUADRO',f'{report.worst:.1f} ms'.replace('.',',') if report.worst else '—'))
        if g['report_cpu']:fields.append(('PICO CPU',str(round(report.peak_cpu))+' °C' if report.peak_cpu else '—'))
        if g['report_gpu']:fields.append(('PICO GPU',str(round(report.peak_gpu))+' °C' if report.peak_gpu else '—'))
        for i,(name,value) in enumerate(fields):
            gap=67 if len(fields)>3 else 84
            y=211+round(gap*(i-(len(fields)-1)*.5))
            text(im,200,y-18,name,15,'#90d4f4','Consolas',229)
            text(im,200,y+10,value,32 if gap==67 else 40,'#f6fcff',232)
        return im
    text(im,200,137,'—' if report.fps is None else str(round(report.fps)),94,'#f1faff',limit=275)
    text(im,200,190,'FPS MÉDIO',18,'#8eceee')
    for x,label,value in [(136,'CPU',report.peak_cpu),(264,'GPU',report.peak_gpu)]:
        text(im,x,236,label+' MÁX.',16,'#aab8cf','Consolas',118)
        text(im,x,268,(str(round(value))+'°' if value else '—'),36,'#effcff')
    text(im,200,309,'P99 máx.   '+(f'{report.p99:.1f} ms'.replace('.',',') if report.p99 else '—'),18,'#d7bbff','Consolas',220)
    text(im,200,333,'Pior quadro   '+(f'{report.worst:.1f} ms'.replace('.',',') if report.worst else '—'),16,'#a6d7fd','Consolas',220)
    return im

class Decorator:
    """Somente referências publicadas pelo cliente. Uma instância por compositor."""
    def __init__(self,a,preview=False):
        self.a=a;self.preview=preview
        self.extra=paleta.Extras()
        self.version=None;self.layers=()
        self.error=''
        self.theme=None
        self.beat=False;self.fields=();self.needs_px=False
        self.stats=None
        self.expanded=False
        self.life=None
        self.resting=False
        self.application=False
    def configure(self,conf):
        plus=self.a.plus
        studio=self.a.daily.catalog.studio
        ident=(id(studio),plus.revision,conf.layout,conf.face)
        if self.version==ident:return
        mix=studio['mix'].get(conf.layout,{})
        rule=plus.rule if not self.preview else op.RULE
        self.theme=studio['styles'].get(mix.get('style') or rule['style'])
        layers=list(mix.get('layers',[]))
        if rule['ring']:layers.append(op.layer(dict(kind='Anel SL',diameter=390,width=9)))
        if rule['beat']:layers.append(op.layer(dict(kind='Batida',diameter=376,color=plus.scores['color'])))
        self.layers=tuple(it for it in layers if it['show'] and it['opacity'])
        self.fields=tuple(dict.fromkeys(it['field'] for it in self.layers if it['kind'] in ('Dado','Medidor')))
        self.beat=any(it['kind']=='Batida' for it in self.layers) or (faces.model(conf.face) and faces.KEYS[conf.face-faces.NATIVE]=='musica')
        self.needs_px=any(it['kind']=='Anel SL' for it in self.layers)
        self.colored_beat=rule['beat'] and plus.scores['artemis']
        self.version=ident;self.error=''
    def prepare(self,conf,px,values,start):
        self.configure(conf)
        from . import vida,rituais
        life=getattr(self.a.plus,'life',None)
        key=vida.panel(conf)
        self.life=life.current if life else None
        rest=None if self.preview else getattr(getattr(self.a.plus,'direct',None),'rest',None)
        self.resting=bool(rest)
        self.application=not (self.preview or self.resting) and bool(getattr(getattr(self.a.plus,'direct',None),'app_lcd',None))
        if self.application and self.life and self.life.action:
            self.life=replace(self.life,action=None)
        if rest and self.life:
            # Somente a imagem enviada muda. A skin e a evolução são as do
            # mascote atual e a rotina não substitui seu estado permanente.
            buddy=self.life.buddy
            if key=='lumi' and rest.rule['arg']=='sleep':
                cfg=self.life.config
                buddy=replace(buddy,mood='sleep',name=cfg['nickname'],persona=cfg['persona'],tint=cfg['tint'])
            self.life=replace(self.life,buddy=buddy,action=None)
        self.expanded=bool(self.life and self.life.expand(key))
        if px is None and (self.needs_px or self.colored_beat or self.expanded):
            px=self.a.mapped(self.a.src.status()[0])
        if px is not None:px=optics.logical(px,self.a.pref.tune)
        if self.fields:
            values=self.a.input_values(panel=conf.face,fields=self.fields)
            self.stats=self.extra.read(self.fields,start)
        if values and (self.theme or self.needs_px):
            values=replace(values,theme=self.theme,aligned=self.needs_px)
        if values and self.life and (key in rituais.SCENES or key in faces.HOLIDAYS):
            values=replace(values,life=self.life)
            if (self.life.config['audio'] and self.life.song.playing and
                    (key=='spotify' or key=='lumi' and self.life.buddy.mood=='music')):
                values=replace(values,music=self.a.plus.sound())
        self.pulse=0.
        if self.beat:
            audio=self.a.plus.sound()
            self.pulse=audio[0]
            if values:values=replace(values,music=audio)
        return px,values
    def stamp(self,px,values,now):
        plus=self.a.plus
        if not (self.preview or self.resting or self.application) and plus.report_image is not None:return ('resumo',id(plus.report_image))
        if self.error:return None
        return (self.version,px if self.needs_px or self.colored_beat or self.expanded else None,
                tuple(paleta.reading(k,values,self.stats,now) for k in self.fields) if self.fields else (),
                round(self.pulse,3),None if self.preview or self.resting or self.application else plus.notice)
    def finish(self,im,px,values,now):
        plus=self.a.plus
        if not (self.preview or self.resting or self.application) and plus.report_image is not None:return plus.report_image
        if self.expanded and px:
            from .paisagens import border
            im=border(im,px,self.life.config['depth'])
        items=self.layers
        if self.colored_beat and px and items:
            from .visualizer import tones,mix
            a,b=tones(plus.scores,px)
            items=(*items[:-1],dict(items[-1],color='#'+bytes(mix(a,b,self.pulse)).hex()))
        if items:im=draw(im,items,values,px,now,self.stats,self.theme,self.pulse)
        return im if self.preview or self.resting or self.application else alert(im,plus.notice)
    def fast(self):
        return self.needs_px or self.beat or self.expanded
