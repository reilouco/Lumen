"""Mostradores animados da SL. Desenho local em RGB, sem dependências gráficas externas."""
from __future__ import annotations
from datetime import datetime
import math,os,time
from collections import deque
from math import sin,cos,tau,pi,radians,sqrt
from pathlib import Path
from functools import lru_cache as memo
from PIL import Image,ImageDraw,ImageFont,ImageOps
from .faces import MODELS
from . import idioma
from .gauges import Gauges
from . import paleta,measurements as measures

WEEK=('SEG','TER','QUA','QUI','SEX','SÁB','DOM')
MONTH=('JAN','FEV','MAR','ABR','MAI','JUN','JUL','AGO','SET','OUT','NOV','DEZ')
WHITE='#f6faf8';ICE='#7aebff';GOLD='#ffcb70';CORAL='#ff6c63';MINT='#5ef5cb';LILAC='#bb9cff'
FONTS={'ui':'segoeuib.ttf','light':'segoeuil.ttf','mono':'consolab.ttf','digits':'bahnschrift.ttf','heavy':'impact.ttf',
       'book':'georgia.ttf','serif':'georgiab.ttf','thin':'segoeui.ttf','vintage':'courbd.ttf'}
@memo(64)
def font(size,family):
    p=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    try:return ImageFont.truetype(str(p/FONTS[family]),size,layout_engine=ImageFont.Layout.BASIC)
    except OSError:return ImageFont.truetype(str(p/'segoeui.ttf'),size)
@memo(220)
def lettering(text,size,family,limit):
    ft=font(size,family)
    for _ in range(3):
        x,y,w,h=ft.getbbox(text)
        if w-x<=limit:break
        size=max(8,int(size*limit/(w-x)))
        ft=font(size,family)
    x,y,w,h=ft.getbbox(text)
    im=Image.new('L',(max(1,w-x+2),max(1,h-y+2)))
    ImageDraw.Draw(im).text((1-x,1-y),text,font=ft,fill=255)
    return im

def unit(v,maxv=100):
    return min(1.,max(0.,v/maxv)) if v is not None and maxv else 0.
def num(v,suffix='',digits=0):
    if v is None or not math.isfinite(v):return '—'
    if not digits:return str(round(v))+suffix
    number=f'{v:.{digits}f}'
    return (number if idioma.CURRENT=='en' else number.replace('.',','))+suffix
def rate(v):
    if v is None:return '—'
    if 0<v<.01:return '<0.01' if idioma.CURRENT=='en' else '<0,01'
    return num(v,'',2 if v<10 else 1 if v<100 else 0)
@memo(460)
def rgb(code):
    return tuple(bytes.fromhex(code[1:])) if isinstance(code,str) else code
def mix(a,b,x):
    x=unit(x,1)
    return tuple(round(u+(v-u)*x) for u,v in zip(rgb(a),rgb(b)))
def point(angle,r,x=200,y=200):
    a=radians(angle)
    return round(x+r*sin(a)),round(y-r*cos(a))
@memo(1280)
def band(r,a,span,w):
    # Para os traços curtos, rasterizar apenas um setor e reutilizar os vértices.
    # O arco completo do Pillow percorre a elipse a cada traço, mesmo em 4 graus.
    n=max(1,math.ceil(span/4.5))
    outer=[point(a+span*j/n,r) for j in range(n+1)]
    return outer+[point(a+span*j/n,r-w+1) for j in range(n,-1,-1)]
def corners(x,y,r):
    return (round(x-r),round(y-r),round(x+r),round(y+r))
def poly(n,r,angle=0,x=200,y=200):
    return [point(angle+i*360/n,r,x,y) for i in range(n)]
def rot(pts,deg,x=200,y=200):
    c=cos(radians(deg));s=sin(radians(deg))
    return [(round(x+i*c-j*s),round(y+i*s+j*c)) for i,j in pts]
@memo(8)
def radial(top,bottom):
    im=Image.radial_gradient('L').resize((400,400))
    return ImageOps.colorize(im,top,bottom,whitepoint=190)
@memo(12)
def disk_mask(w,h):
    return Image.radial_gradient('L').resize((w,h)).point([int(255*max(0,1-i/182)**2) for i in range(256)])
def face_fluidez(f):
    f.surface('#0c2231','#060b17')
    f.circle(200,200,189,'#223b50',2)
    f.d.arc((11,11,389,389),210,330,'#64e4ca',4)
    f.text(200,60,'FLUIDEZ   /   FPS',16,'#7ae7d3','mono',225)
    v=f.v
    f.text(200,122,str(round(v.game_fps)) if v.game_fps else '—',86,'#f4fcff','digits',253)
    for y in (184,217,250):f.d.line((55,y,345,y),'#1a3749',1)
    trace=v.times[-84:]
    if len(trace)>1:
        top=max(20.,max(trace))
        pts=[(55+i*290/(len(trace)-1),250-65*min(1,x/top)) for i,x in enumerate(trace)]
        f.d.line(pts,fill='#66e7cf',width=3,joint='curve')
        f.circle(*pts[-1],4,'#aaffef')
    else:f.text(200,218,'Aguardando o jogo',20,'#a8b8cd')
    for x,label,value,shade in ((133,'AGORA',v.ms,'#a6d7fd'),(267,'P99 · 30 S',v.p99,'#c4abff')):
        f.text(x,283,label,16,shade,'mono',113)
        f.text(x,319,(f'{value:.1f}'.replace('.',',') if value else '—')+' ms',23,'#edf4ff','digits',110)

class Dial:
    def __init__(self,key):
        self.key=key
        self.meta=MODELS[key]
        self.paint=globals().get('face_'+key)
        if self.meta.needs=='festas':
            from .festa_arte import paint
            self.paint=paint
        elif self.paint is None:
            from .paisagens import paint
            self.paint=paint
        self.reader=Gauges()
        self.extras=paleta.Extras() if key=='paleta' else None
        self.trace=deque(maxlen=61)
        self.stamp=-1000
        self.start=None
    def draw(self,v,px=None,now=None,t=None,stats=None):
        clock=time.monotonic()
        if self.start is None:self.start=clock
        self.t=clock-self.start if t is None else t
        self.now=now or datetime.now()
        self.v=v;self.px=px
        if self.key=='glitch':
            from .glitch import render
            # O mix do Artemis usa o mesmo relógio monotônico. A prévia
            # determinística mantém o instante explícito do editor.
            self.im=render(clock if t is None else t)
            return self.im
        if self.meta.needs=='festas':
            self.example=t is not None;self.wall=clock
            self.paint(self)
            return self.im
        if stats is not None:self.info=stats
        elif self.extras is not None:self.info=self.extras.read(v.palette,clock)
        else:self.info=self.reader.read(self.meta.needs,clock)
        self.paint(self)
        return self.im
    def surface(self,color,edge=None):
        self.im=Image.new('RGB',(400,400),color) if edge is None else radial(color,edge).copy()
        self.d=ImageDraw.Draw(self.im)
    def glow(self,x,y,r,color):
        w=round(r*2)
        self.im.paste(color,(round(x-r),round(y-r),round(x-r)+w,round(y-r)+w),disk_mask(w,w))
    def text(self,x,y,string,size,color=WHITE,family='ui',limit=332,align='c'):
        theme=getattr(self.v,'theme',None)
        if theme:
            from .layers import text
            big=size>=32
            scale=theme['size']/48 if big else theme['small']/23
            height=round(size*min(1.32,scale))
            return text(self.im,x,y,string,max(9,height),theme['primary' if big else 'secondary'],
                        theme['font'],limit,theme['stroke'],100,align)
        mask=lettering(str(idioma.tr(string)),size,family,limit)
        w,h=mask.size
        x=round(x-(w/2 if align=='c' else w if align=='r' else 0))
        y=round(y-h/2)
        self.im.paste(rgb(color),(x,y,x+w,y+h),mask)
    def circle(self,x,y,r,c,width=0):
        self.d.ellipse(corners(x,y,r),fill=None if width else c,outline=c if width else None,width=width or 1)
    def dot(self,a,r,s,c,x=200,y=200):
        self.circle(*point(a,r,x,y),s,c)
    def arc(self,r,a,b,c,w=2,x=200,y=200):
        if b<=a+.1:return
        theme=getattr(self.v,'theme',None)
        if theme:
            c=theme['secondary']
            w=max(1,min(round(r),round(w*theme['width']/8)))
        if x==200 and y==200 and b-a<10 and w>1:
            self.d.polygon(band(r,a,b-a,w),c)
        elif x==200 and y==200 and b-a<72 and w<=5:
            steps=math.ceil((b-a)/4)
            self.d.line([point(a+(b-a)*j/steps,r-(w-1)/2) for j in range(steps+1)],c,w)
        else:self.d.arc(corners(x,y,r),a-90,b-90,fill=c,width=w)
    def ticks(self,r,n,c,major=5,short=5,long=13,start=0,degrees=360,width=2,x=200,y=200):
        for i in range(n+int(degrees<360)):
            a=start+degrees*i/n
            self.d.line([point(a,r-(short if i%major else long),x,y),point(a,r,x,y)],fill=c,width=width)
    def star(self,x,y,r,c,a=0,n=4,k=.32):
        self.d.polygon([point(a+180*i/n,(r*k if i%2 else r),x,y) for i in range(n*2)],c)
    def sparkle(self,n,c,r=160):
        for i in range(n):
            x,y=point(i*137.5,r+12*sin(i*151))
            self.star(x,y,4+2*sin(2*self.t+i*13),c,self.t*13)
    def bar(self,y,p,c,x=78,w=244,h=10,rest='#2b3557'):
        self.d.rounded_rectangle((x,y,x+w,y+h),h//2,fill=rest)
        val=round(w*unit(p,1))
        if val:self.d.rounded_rectangle((x,y,x+val,y+h),min(val//2,h//2),fill=c)
    @property
    def date(self):
        return idioma.calendar(self.now)
    @property
    def hm(self):return self.now.strftime('%H:%M')
    @property
    def seconds(self):return self.now.second+self.now.microsecond/1e6
    def hands(self,lengths,colors,x=200,y=200):
        m=self.now.minute+self.seconds/60
        h=(self.now.hour%12)+m/60
        for a,L,w,c in zip((30*h,m*6,self.seconds*6),lengths,(9,5,2),colors):
            self.d.line([point(a,-15,x,y),point(a,L,x,y)],c,w)
            self.dot(a,L,round(w/2),c,x,y)
        self.circle(x,y,9,colors[0]);self.circle(x,y,4,colors[-1])
    def animarc(self,r,a,c,len0=72,w=3):
        self.arc(r,a,a+len0,c,w)
        self.dot(a+len0,r-w/2,w,c)
    def stars(self,size=70):
        for i in range(size):
            a=137.5*i
            r=(i*127%195+20*self.t)%195
            self.dot(a,r,i%6==0 and 1.7 or 1,mix('#112144','#e2f4ff',unit(r,195)))

def face_reator(f):
    v=f.v;t=f.t
    f.surface('#122c46','#020815')
    for radius,col in [(189,ICE),(178,'#225079'),(171,'#2c506a')]:f.circle(200,200,radius,col,2)
    for i in range(12):
        a=i*30+t*7
        f.arc(183,a,a+26,mix('#143651',ICE,.5+.48*sin(t*2+i)),4)
    for i in range(3):
        f.animarc(161,t*45+i*120,ICE,69,3)
        f.arc(153,-t*29+i*120,-t*29+i*120+62,CORAL,3)
    f.d.line((64,201,336,201),'#306680',2)
    for k,color,name in [(0,ICE,'CPU'),(1,CORAL,'GPU')]:
        reading,symbol=measures.read(v,name.lower())
        y=132+121*k
        f.text(118,y,name,24,color,'mono')
        f.text(230,y,num(reading,symbol),67,WHITE,'digits',153)
        f.bar(y+39,unit(reading),color,110,180,6)
    f.d.polygon(poly(6,16,30),ICE);f.d.polygon(poly(6,11,-t*15),'#071a2c')
    f.circle(200,200,4,WHITE)
def face_hangar(f):
    f.surface('#223c4e','#080d1b')
    v=f.v
    f.ticks(190,72,'#7395af',6,4,10)
    for j in range(9):
        a=f.t*48+40*j
        p=[point(a+deg,r) for deg,r in [(-8,90),(3,135),(14,168),(28,172),(39,159),(18,129),(11,88)]]
        f.d.polygon(p,'#236783')
        f.d.line(p[:4],ICE,3)
        f.d.line(p[4:],MINT,2)
    f.circle(200,200,110,'#040c16')
    f.circle(200,200,103,'#396883',2)
    f.text(200,139,'SL  /  RPM',20,ICE,'mono')
    f.text(200,193,num(v.rpm),71,WHITE,'digits',177)
    f.text(200,249,'PWM  '+num(v.pwm,'%'),22,MINT,'mono')
def face_radar(f):
    f.surface('#083d31','#030d15')
    for r in (45,84,124,165,190):f.circle(200,200,r,'#1a6956',2)
    for i in range(8):f.d.line([(200,200),point(45*i,165)],'#135041',2)
    f.ticks(183,90,'#41c789',5,4,10,width=1)
    a=f.t*65
    for i in range(24):
        q=a-i*2.7
        f.d.polygon([(200,200),point(q-3,163),point(q,163)],mix('#062a26','#1f9760',1-i/24))
    f.d.line([(200,200),point(a,162)],'#79ffb0',3)
    for i in range(8):
        loc=i*137;u=1-((a-loc)%360)/360
        f.dot(loc,112+39*sin(i*5),round(2+4*u),mix('#25a876','#e3ffac',u))
    f.circle(200,200,106,'#031e1c')
    f.text(200,140,'CPU',25,MINT,'mono')
    f.text(200,192,num(f.v.load,'%'),67,WHITE,'digits',187)
    f.text(200,251,'RAM  '+num(f.v.memory,'%'),21,MINT,'mono')
def face_hiper(f):
    f.surface('#5d2148','#120920')
    for i in range(110):
        p=((i*.618+f.t*.52)%1)**1.5;r=96+112*p
        c=mix('#311937',LILAC if i%3 else CORAL,unit(p*2,1))
        f.d.line((point(i*43,r),point(i*43,r+6+26*p)),c,1+i%3)
    for r,cl in [(139,CORAL),(132,'#602a72')]:
        pts=[(x,round(200+.85*(y-200))) for x,y in poly(6,r,90)]
        f.d.polygon(pts,'#150c24',cl,width=3)
    f.text(200,134,'GPU',24,CORAL,'mono')
    if measures.mode(f.v,'gpu',measures.BOTH)==measures.BOTH:
        f.text(200,197,num(f.v.gpu_load,'%'),84,WHITE,'heavy',214)
        f.text(200,271,num(f.v.gpu_temp,' °C'),30,LILAC,'digits',153)
    else:
        value,symbol=measures.read(f.v,'gpu')
        f.text(200,201,num(value,'°C' if symbol=='°' else '%'),84,WHITE,'heavy',209)
        f.bar(261,unit(value),LILAC,134,132,7,'#40214e')
def face_satelites(f):
    f.surface('#1d1b45','#080d22');f.stars(63)
    f.circle(200,200,132,'#151430')
    vals=(f.v.load,f.v.gpu_load,f.v.memory)
    for i,(r,c,key,value) in enumerate(zip((184,164,144),(MINT,'#f49edd',GOLD),('CPU','GPU','RAM'),vals)):
        a=f.t*(8+5*i)+i*120
        f.circle(200,200,r,'#36355d',2)
        f.arc(r,a,a+360*unit(value),c,5);f.dot(a+360*unit(value),r-2,7,c)
        y=136+i*64
        f.text(147,y,key,24,c,'mono');f.text(285,y,num(value,'%'),45,WHITE,'digits',114,'r')
def face_espectro(f):
    f.surface('#142136','#050919')
    for i in range(40):
        v=f.px[i] if f.px else (0,0,0)
        a=i*9
        f.arc(188,a,a+7,'#22364c',41)
        if max(v):
            f.arc(188,a,a+7,v,13+round(max(v)*.23))
        else:f.arc(186,a,a+7,'#395467',3)
    f.animarc(112,60*f.t,WHITE,32,2)
    f.text(200,141,'ARTEMIS',20,MINT,'mono')
    f.text(200,201,num(f.v.fps),74,WHITE,'digits',175)
    f.text(200,261,'Q/S  •  SL',19,ICE,'mono')

def sprite(f,x,y,pixels,size,colors):
    ps=pixels.split()
    x=round(x-len(ps[0])*size/2);y=round(y-len(ps)*size/2)
    for j,row in enumerate(ps):
        for i,k in enumerate(row):
            if k!='.':
                a=x+i*size;b=y+j*size
                f.d.rectangle((a,b,a+size-1,b+size-1),colors[k])
def pixel_frame(f,c):
    for j in range(32):
        x,y=point(360*j/32,181)
        f.d.rectangle((x-4,y-4,x+4,y+4),mix('#282342',c,.5+.47*sin(f.t*3-j*.53)))
def face_vidas(f):
    f.surface('#421738','#170f2b')
    pixel_frame(f,'#ff577d')
    f.text(200,88,'RAM LIVRE',24,'#ffbad1','mono')
    pct=1-unit(f.v.memory) if f.v.memory is not None else 0
    for i in range(5):
        c='#ff4574' if i+.5<=pct*5 else '#63334e'
        sprite(f,78+i*61,144+4*sin(4*f.t+i),'.rr.rr. rwrrrwr rrrrrrr rrrrrrr .rrrrr. ..rrr.. ...r...',7,{'r':c,'w':mix(c,WHITE,.76)})
    f.text(200,223,num(f.info.available,'',1),91,WHITE,'heavy',235)
    f.text(200,291,'GiB',25,'#ffc4ac','mono')
    f.text(200,324,num(f.v.memory,'% EM USO'),20,'#d7adcb','mono')
def face_blocos(f):
    f.surface('#0c1530')
    v=f.v
    for j,c in enumerate(('#ff5778','#ffc356','#64e5c4')):
        for i in range(7):
            if i==round(3+2*sin(2*f.t)) and j==2:continue
            if (i==0 or i==6) and j==0:continue
            x=66+39*i;y=52+19*j
            f.d.rectangle((x,y,x+33,y+13),c)
            f.d.line((x,y,x+33,y),WHITE)
    for x,n,val,col in [(122,'CPU',v.load,GOLD),(278,'GPU',v.gpu_load,MINT)]:
        f.text(x,151,n,26,col,'mono')
        f.text(x,205,num(val,'%'),62,WHITE,'digits',142)
        f.bar(250,unit(val),col,x-59,117,10)
    x=200+82*sin(f.t*1.95)
    y=319-42*abs(sin(f.t*3.9))
    f.d.rectangle((x-5,y-5,x+5,y+5),GOLD)
    f.d.rounded_rectangle((x-27,333,x+27,344),4,ICE)
def face_mascote(f):
    f.surface('#24434d','#11142a')
    f.sparkle(16,MINT)
    x=200;y=133+round(8*sin(f.t*3.4))
    value,symbol=measures.read(f.v,'cpu')
    hot=value is not None and value>=(90 if symbol=='%' else 70)
    color=CORAL if hot else MINT
    f.d.line((x,y-54,x,y-86),ICE,4);f.circle(x,y-86,7,color)
    f.d.rounded_rectangle((120,y-28,280,y+23),13,GOLD)
    f.d.rounded_rectangle((132,y-53,268,y+43),25,'#8fbeca')
    f.d.rounded_rectangle((132,y-53,268,y+37),25,'#eee9d9')
    f.d.rounded_rectangle((146,y-38,254,y+24),17,'#12162e')
    for sign in (-1,1):
        cx=x+26*sign+round(4*cos(f.t*2))
        h=10 if sin(f.t*2)<.963 else 2
        f.d.rounded_rectangle((cx-6,y-9-h,cx+6,y-9+h),5,color)
    f.arc(8,90 if not hot else -90,270 if not hot else 90,color,3,x,y)
    f.text(200,215,'CPU',23,color,'mono')
    f.text(200,265,num(value,' °C' if symbol=='°' else '%'),65,WHITE,'digits',208)
    f.text(200,325,f.hm,26,GOLD,'mono')
def duration(n):
    if n is None:return '—'
    h,m=divmod(int(n)//60,60)
    return f'{h:02}:{m:02}'
def face_console(f):
    f.surface('#082618','#010a0b')
    for y in range(0,400,5):f.d.line((0,y,400,y),'#0c321e')
    c='#8aff9c'
    f.text(200,70,'> SYSTEM',27,c,'mono')
    for i,(tag,value) in enumerate([('CPU',num(f.v.load,'%')),('RAM',num(f.v.memory,'%')),('PROC',num(f.info.processes)),('UPTIME',duration(f.info.uptime))]):
        y=124+i*46
        f.text(82,y,tag,26,'#65ce83','mono',115,'l')
        f.text(318,y,value,33,'#d2ffce','mono',132,'r')
    f.text(197,322,f.hm,26,c,'mono')
    if sin(f.t*5)>0:f.d.rectangle((251,311,261,333),c)
    q=round((f.t*89)%414)
    f.d.line((0,q-9,400,q-9),'#36724b',2)
def face_duelo(f):
    f.surface('#1b1a3e')
    f.d.polygon([(0,0),(253,0),(143,400),(0,400)],'#182d50')
    f.d.line((253,0,143,400),'#86619e',3)
    for i,(x,name,c) in enumerate([(119,'CPU',ICE),(279,'GPU','#fe777d')]):
        val,symbol=measures.read(f.v,name.lower())
        f.text(x,98,name,23,c,'mono')
        sprite(f,x,174+8*sin(f.t*3+i*2),'..aaa.. .aaaaa. aaaaaaa aw...wa aa...aa .aaaaa. .a...a.' if not i else 'a.....a .a...a. .aaaaa. aaaaaaa a.awa.a .aaaaa. aa...aa',12,{'a':c,'w':WHITE})
        f.text(x,260,num(val,symbol),60,WHITE,'digits',132)
        f.bar(302,unit(val),c,x-48,96,10,'#382e5b')
    f.circle(200,178,24,'#150e2a')
    f.text(200,178,'VS',23,GOLD,'heavy')
    f.sparkle(12,'#b3c0e8',164)
def face_tesouro(f):
    f.surface('#45334f','#170f29');f.sparkle(17,GOLD,155)
    p=f.info
    sprite(f,200,219,'bbbbbbbbbb bybbbbbbwb byybbbbbyb byyywwyyyb byyywwyyyb byyyyyyyyb bbbbbbbbbb',16,{'b':'#733146','y':'#e8862b','w':GOLD})
    for j in range(7):
        x=200+round(59*sin(5*j));a=(.6*f.t+j/7)%1
        y=round(172-99*sin(pi*a))
        w=round(4+10*abs(cos(3*pi*a)))
        f.d.ellipse((x-w,y-14,x+w,y+14),'#ffb436','#ffec80',3)
    f.d.rectangle((137,201,263,253),GOLD)
    f.text(200,227,num(p.free),49,'#2b1539','heavy',116)
    f.text(200,302,'GiB LIVRES',23,GOLD,'mono')
    f.text(200,333,p.volume,21,WHITE,'mono')
def face_cronografo(f):
    f.surface('#27334a','#0d1729')
    f.circle(200,200,187,'#b99c6b',3)
    f.ticks(179,60,'#ffe2a6',5,5,14)
    for h in range(1,13):
        f.text(*point(30*h,138),str(h),26,WHITE,'digits')
    f.text(200,135,'S   L',19,GOLD,'serif')
    f.d.rounded_rectangle((181,244,219,272),4,'#eadcbf')
    f.text(200,257,f'{f.now.day:02}',21,'#14223a','mono')
    f.hands((72,119,155),(GOLD,WHITE,'#ff6d4a'))
def face_solar(f):
    z=(f.now.hour+f.now.minute/60)/24
    day=.5-.5*cos(tau*z)
    f.surface(mix('#403763','#ffb473',day),mix('#0c1937','#ea725a',day))
    f.arc(159,270,450,'#f8eaca',2,200,217)
    x,y=point(z*180+270,159,200,217)
    f.circle(x,y,18,'#fff6bd')
    if day<.5:f.circle(x+8,y-6,16,'#302e58')
    f.text(200,130,f.date,21,WHITE,'ui',222)
    f.text(200,205,f.hm,82,'#fff5dc','digits',272)
    for j,c in enumerate(('#612c55','#302047','#181937')):
        pts=[(x,round(271+j*28+14*sin(.029*x+j*1.64+f.t*.32)+7*cos(.05*x+f.t*.27))) for x in range(-2,407,4)]
        f.d.polygon(pts+[(408,404),(-3,404)],fill=c)
    for x,y in [(124,78),(263,84),(307,138),(81,134)]:f.star(x,y,4+2*sin(f.t*2+x),WHITE)
def face_ponteiros(f):
    f.surface('#ecebe3')
    k='#1b2633'
    f.circle(200,200,183,'#cecec6',2)
    f.arc(184,0,6*f.seconds,k,5)
    f.dot(f.seconds*6,181,9,'#ff5437')
    f.text(200,112,f.date,21,k,'thin')
    f.text(200,198,f.hm,111,k,'light',302)
    f.text(200,284,f'{f.now.second:02}',36,'#dc4528','digits')
def face_romano(f):
    f.surface('#fff3cf','#b58656')
    ink='#402217'
    for r,w in ((193,4),(184,2),(125,2),(117,1)):f.circle(200,200,r,ink,w)
    f.ticks(179,60,ink,5,4,10,width=2)
    for j,key in enumerate('XII I II III IV V VI VII VIII IX X XI'.split()):
        f.text(*point(j*30,146),key,25,ink,'serif')
    f.star(200,200,109,'#dcb26b',0,16,.68)
    f.circle(200,200,73,'#fae3b2')
    f.hands((83,120,166),(ink,'#25364a','#aa321a'))
def face_nixie(f):
    f.surface('#39170f','#130d10')
    orange='#ff8641';pale='#fff2ac'
    f.text(200,78,f.date,22,orange,'mono')
    for i,k in enumerate(f.now.strftime('%H%M')):
        x=77+77*i+(13 if i>=2 else 0)
        f.d.rounded_rectangle((x-34,116,x+34,250),29,'#170e12','#a94c25',3)
        f.glow(x,185,67,mix('#793111','#c14417',.46+.33*sin(3*f.t+i)))
        f.text(x,185,k,91,pale,'digits',57)
        f.d.line((x-26,141,x-26,169),'#ffbd77',2)
        f.d.rectangle((x-24,257,x+24,265),'#794127')
    for y in (166,205):f.circle(199,y,4,orange if f.seconds%1<.58 else '#793111')
    f.text(200,316,f'{f.now.second:02} s',32,orange,'mono')
def face_pendulo(f):
    f.surface('#4d332b','#1b1319')
    c='#d4a768'
    for x in (106,294):f.d.line((x,155,x,338),c,6)
    a=180+18*sin(f.t*pi)
    x,y=point(a,172,200,154)
    f.d.line((200,154,x,y),GOLD,7)
    f.circle(x,y,36,c);f.circle(x,y,30,'#f8d992',3)
    f.circle(x-9,y-11,7,'#ffeabe')
    f.circle(200,148,120,c);f.circle(200,148,110,'#fbeac2')
    f.ticks(104,48,'#49362e',4,4,15,x=200,y=148)
    f.text(200,113,idioma.weekday(f.now),22,'#77402a','serif')
    f.text(200,179,f.hm,60,'#291e20','serif',191)
    f.arc(93,0,6*f.seconds,'#a43520',5,200,148)

def face_nautica(f):
    navy='#132837';g='#e9bf79'
    f.surface('#23505a',navy)
    f.circle(200,200,192,g,2);f.circle(200,200,166,g,1)
    f.ticks(183,64,g,4,5,14)
    for i,c in enumerate(('N','L','S','O')):
        f.text(*point(90*i,147),c,22,g,'serif')
    for j in range(8):
        a=j*45+7*sin(f.t)
        h=121 if j%2==0 else 144
        for sign in (-1,1):
            f.d.polygon([point(a,h),point(a+16*sign,88),point(a,41)],g if sign==1 else '#977257')
    f.circle(200,200,99,navy)
    f.circle(200,200,93,g,2)
    f.text(200,147,'RPM',18,GOLD,'book')
    f.text(200,193,num(f.v.rpm),56,WHITE,'serif',155)
    f.text(200,243,num(f.v.pwm,'% PWM'),20,g,'serif',142)
def face_ampulheta(f):
    f.surface('#422a33','#160f1f')
    sand='#eeb459';glass='#ffe8b7';c='#a1693d'
    for k in (-1,1):
        for r in (100,110):f.d.line((200+r*k,112,200+r*k,280),c,5)
        f.d.line([(200,186),(200+79*k,124),(200+79*k,111)],glass,3)
        f.d.line([(200,186),(200+79*k,250),(200+79*k,264)],glass,3)
    for y in [103,269]:
        f.d.rounded_rectangle((76,y-6,324,y+6),6,c,glass,2)
    frac=unit(f.v.memory)
    if f.v.memory is not None:
        z=178-61*sqrt(1-frac)
        f.d.polygon([(200,179),(200+(178-z)*1.12,z),(200-(178-z)*1.12,z)],sand)
        f.d.polygon([(128,260),(200,260-57*frac),(272,260)],sand)
        for i in range(9):f.circle(200+1.6*sin(i+5*f.t),180+(i*8+41*f.t)%66,1.8,sand)
    f.text(200,61,'MEMÓRIA',22,GOLD,'serif')
    f.text(200,323,num(f.v.memory,'%'),48,WHITE,'book',178)
    f.sparkle(13,GOLD,164)
def face_lotus(f):
    f.surface('#581c5a','#16102e')
    for j in range(3):
        for i in range(12):
            a=30*i+f.t*(6 if j%2==0 else -8)+j*15
            r=179-j*25+8*sin(f.t*1.6+pi*j*.5)
            p=rot([(0,-r),(-26,-r+36),(-29,-r+56),(0,-r+86),(29,-r+56),(26,-r+36)],a)
            f.d.polygon(p,('#56234f','#9a3565','#dc6381')[j],('#cb7598','#ff9e92','#ffcc92')[j],2)
            f.dot(a,r-19,2.1,'#ffeeaf')
    f.circle(200,200,94,'#371438')
    f.circle(200,200,89,'#ffb48d',2)
    f.text(200,158,'GPU',23,'#ffc980','serif')
    value,symbol=measures.read(f.v,'gpu')
    f.text(200,221,num(value,symbol),71,'#fff2c8','book',151)
def stone(f):
    p=f.info
    if not p.disk_total or p.free is None:return None
    return 100*unit(1-p.free/p.disk_total,1)
def face_mosaico(f):
    f.surface('#193f53','#081e33')
    v=stone(f)
    for i in range(36):
        a=i*10
        c=mix('#23847a','#f0c35b',.5+.5*cos(i*1.42+f.t))
        for j,r in enumerate([185,148]):
            p=[point(a,r),point(a+5,r+12),point(a+9,r),point(a+5,r-21)]
            f.d.polygon(p,c if not j else '#d07645' if i/36<unit(v) else '#305462','#ffdf9a',1)
        f.dot(a+5,178,3,'#083043')
    for r in (113,121):f.circle(200,200,r,'#fee2a6',2)
    f.text(200,138,'DISCO  '+f.info.volume,20,GOLD,'serif')
    f.text(200,203,num(v,'%'),64,'#fff8df','book',189)
    f.text(200,263,'EM USO',18,'#8de6ca','serif')
def face_escaravelho(f):
    f.surface('#134e65','#09192e')
    gold='#ebad50'
    for i in range(40):
        a=i*9
        f.d.polygon([point(a-3,175),point(a,192),point(a+3,175)],gold if i%2 else '#349497')
    f.circle(200,200,43,gold)
    f.circle(200,92,42,'#fa8843');f.circle(200,92,37,'#ffc655')
    f.text(200,93,'GPU',22,'#4e2020','serif')
    for k in (-1,1):
        for j in reversed(range(10)):
            a=k*(41+5*j+6*sin(2*f.t))
            p=rot([(9*k,-66),(k*12,-162),(k*2,-174),(-8*k,-158),(-4*k,-60)],a)
            f.d.polygon(p,('#22778c','#0ec3bd','#154275')[j%3],gold,2)
        for j in range(3):
            f.d.line([(200+k*40,210+19*j),(200+85*k,232+j*13),(200+108*k,210+j*37)],GOLD,4)
    f.d.ellipse((135,135,265,280),'#121935',gold,5)
    if measures.mode(f.v,'gpu',measures.BOTH)==measures.BOTH:
        f.text(200,202,num(f.v.gpu_load,'%'),44,WHITE,'digits',107)
        f.text(200,246,'USO',16,GOLD,'mono')
        f.text(200,318,num(f.v.gpu_temp,' °C'),34,WHITE,'serif',167)
    else:
        value,symbol=measures.read(f.v,'gpu')
        f.text(200,201,num(value,symbol),48,WHITE,'digits',109)
        f.text(200,245,'USO' if symbol=='%' else 'TEMP',17,GOLD,'mono')
        f.bar(314,unit(value),GOLD,128,144,8,'#2b4254')
def face_papiro(f):
    f.surface('#f8dfaf','#c58751')
    ink='#532621';red='#9d3e2e'
    for i in range(24):
        a=i*15+.8*sin(f.t+3*i)
        f.d.polygon([point(a-6,158),point(a,188),point(a+6,158)],ink if i%2 else red)
    f.circle(200,200,150,red,2)
    for d in (-1,1):
        x=200+104*d
        f.d.line((x,149,x,253),red,3)
        for j in range(5):f.d.polygon([(x,163+j*19),(x+14*d,143+j*19),(x+14*d,158+j*19)],red)
    f.text(200,98,idioma.weekday(f.now),27,red,'serif')
    f.text(200,167,f'{f.now.day:02}',91,ink,'serif',173)
    f.text(200,239,idioma.verbatim(idioma.month(f.now)+' '+str(f.now.year)),23,red,'serif',180)
    f.text(200,291,f.hm,38,ink,'book')
    f.dot(f.seconds*6,151,7,ink)
def face_mare(f):
    f.surface('#071f31')
    p=f.info
    level=350-unit(f.v.memory)*300
    for j,c in enumerate(('#176381','#218a9f','#21bcb1')):
        pts=[(x,round(level+j*14+12*cos(x*.028+f.t*(1+j*.3)+j*2))) for x in range(-1,403,4)]
        f.d.polygon(pts+[(402,401),(-2,401)],c)
    f.circle(200,200,141,'#071f31')
    f.text(200,114,'RAM  /  GiB',23,MINT,'thin')
    used=p.total-p.available if p.total is not None and p.available is not None else None
    f.text(200,194,num(used,'',1),91,WHITE,'digits',244)
    f.text(200,272,'de '+num(p.total,'',1),35,ICE,'light')
def face_dupla(f):
    f.surface('#ecf3eb');k='#132c32';c='#ea5d40'
    x=200+round(10*sin(f.t))
    f.d.rectangle((x,0,400,400),k)
    for x,label,number,col in [(111,'CPU',f.v.load,k),(289,'GPU',f.v.gpu_load,'#ecf3eb')]:
        f.text(x,144,label,25,col,'digits')
        f.text(x,212,num(number,'%'),54,col,'ui',146)
        f.bar(260,unit(number),c,x-59,118,7,'#95a8a2')
    f.dot(14*f.t,174,10,c);f.dot(180+14*f.t,174,10,c)
def face_disco(f):
    f.surface('#eeeade')
    p=f.info;c='#202938';a='#166954'
    free=unit(p.free,p.disk_total)
    f.circle(200,200,181,'#d7cdb7',16)
    f.arc(181,0,free*360,a,16)
    f.animarc(155,f.t*34,'#c66a44',36,2)
    f.text(200,114,'LIVRE  '+p.volume,22,a,'digits')
    f.text(200,188,num(p.free),82,c,'light',250)
    f.text(200,249,'GiB',21,a,'ui')
    f.text(200,292,'de '+num(p.disk_total)+' GiB',20,c,'thin',212)
def face_sessao(f):
    f.surface('#141519')
    f.ticks(183,60,'#3b3d42',5,9,16)
    info=f.info
    if info.uptime is not None:
        sec=(int(info.uptime)+f.t%1)%60
        f.arc(182,0,sec*6,'#ffd56d',10)
    f.text(200,97,'TEMPO LIGADO',23,'#ffd56d','digits')
    f.text(200,178,duration(info.uptime),90,WHITE,'digits',289)
    f.text(200,235,'HORAS   /   MINUTOS',17,'#b1b8c5','thin')
    f.text(200,295,num(info.processes)+' processos',24,GOLD,'thin',223)
def face_gota(f):
    f.surface('#e5f1fc')
    navy='#102843';cyan='#247899'
    for j,(y,c,v,k) in enumerate([(145,cyan,f.info.down,1),(253,navy,f.info.up,-1)]):
        a=round(y+6*sin(3*f.t+j*pi))
        f.d.line((94,a-21*k,94,a+21*k),c,6)
        f.d.line([(77,a+6*k),(94,a+24*k),(111,a+6*k)],c,6)
        f.text(226,y,rate(v),64,c,'digits',194)
    f.d.line((43,200,356,200),'#afc9df',2)
    f.text(200,71,'REDE',21,navy,'ui')
    f.text(200,325,'MiB/s',26,navy,'thin')
def face_neve(f):
    f.surface('#073b50','#082b44')
    for i in range(54):
        x=200+round(175*cos(i*12.53+sin(i)*3)+7*sin(f.t+i))
        y=(i*17+f.t*(23+i%4*10))%415
        if (x-200)**2+(y-200)**2<127**2:continue
        f.circle(x,y,.9+i%4,('#8adae3','#e6fbfe','#3b7792')[i%3])
    f.text(200,117,'SL  /  RPM',22,'#84e5ef','digits')
    f.text(200,196,num(f.v.rpm),88,WHITE,'light',279)
    f.text(200,277,f.hm,36,ICE,'digits')

def face_tacometro(f):
    f.surface('#272033','#0a0c11')
    n=unit(f.v.rpm,2200)
    for i in range(55):
        a=228+i*4.8
        c=CORAL if i>42 else '#e4edff'
        f.arc(183,a,a+3.8,c if i/55<n else '#433141',23 if i%5 else 33)
        if i%10==0:f.text(*point(a,127),str(i//5*2),19,c,'digits')
    f.text(200,148,'RPM',21,'#b5bdd4','digits')
    f.text(200,207,num(f.v.rpm),71,WHITE,'heavy',194)
    value,symbol=measures.read(f.v,'cpu')
    f.text(200,266,'CPU   '+num(value,' °C' if symbol=='°' else '%'),25,CORAL,'digits',181)
    if f.v.rpm is not None:
        a=228+264*n
        f.d.polygon([point(a-3,193),point(a+3,193),point(a,147)],GOLD)
    for i in range(4):
        y=310+i*9
        f.d.line((142+i*7,y,258-i*7,y),mix('#41172e',CORAL,.5+.48*sin(f.t*4-i)),4)
def trace(f,a,b):
    if f.t-f.stamp>=1:
        f.stamp=f.t
        f.trace.append((f.t,a,b))
    while f.trace and f.trace[0][0]<f.t-60:f.trace.popleft()
def face_banda(f):
    f.surface('#122c42','#090f1a')
    down,up=f.info.down,f.info.up
    trace(f,down,up)
    f.text(200,71,'REDE  /  MiB/s',21,WHITE,'mono')
    for j,(value,name,c,y) in enumerate([(down,'RX',MINT,134),(up,'TX',GOLD,267)]):
        f.text(100,y,name,22,c,'mono')
        f.text(224,y,rate(value),50,WHITE,'digits',183)
        ceiling=max([.02]+[p[1+j] or 0 for p in f.trace])
        for i in range(27):
            x=81+i*9
            val=f.trace[i-27][1+j] if 27-i<=len(f.trace) else None
            h=round(37*unit(val,ceiling))
            bottom=y+68
            f.d.rectangle((x,bottom-39,x+5,bottom),'#21384b')
            if val is not None:f.d.rectangle((x,bottom-max(h,1),x+5,bottom),c)
        y0=y+31+round(36*(f.t*.58%1))
        f.d.line((80,y0,319,y0),mix('#233344',c,.46),1)
def face_sistema(f):
    f.surface('#0b1528')
    f.animarc(186,19*f.t,ICE,90,3);f.animarc(186,180+19*f.t,CORAL,90,3)
    for x,k,c,l in [(122,'CPU',ICE,f.v.load),(278,'GPU',CORAL,f.v.gpu_load)]:
        r,symbol=measures.read(f.v,k.lower())
        both=measures.mode(f.v,k.lower(),measures.BOTH)==measures.BOTH
        f.text(x,93,k,25,c,'mono')
        f.text(x,160,num(r,symbol),59,WHITE,'digits',131)
        f.bar(204,unit(l if both else r),c,x-59,118,9)
        if both:f.text(x,242,num(l,'%'),28,c,'digits')
        else:f.text(x,242,'USO' if symbol=='%' else 'TEMP',20,c,'mono')
    f.d.line((200,74,200,259),'#304665',2)
    f.d.rounded_rectangle((94,285,306,330),20,'#203050')
    f.text(200,306,'RAM    '+num(f.v.memory,'%'),23,WHITE,'mono')
def face_grafico(f):
    f.surface('#051316')
    trace(f,f.v.load,f.v.gpu_load)
    for k in range(7):
        x=56+48*k
        f.d.line((x,156,x,272),'#254241',1)
        if k<5:f.d.line((56,156+29*k,344,156+29*k),'#254241',1)
    for j,(c,name,val) in enumerate(((MINT,'CPU',f.v.load),('#fa916f','GPU',f.v.gpu_load))):
        x=133+j*134
        f.text(x,68,name,20,c,'mono')
        f.text(x,114,num(val,'%'),43,WHITE,'digits',120)
        prev=None
        for stamp,a,b in f.trace:
            q=a if j==0 else b
            if q is None:prev=None;continue
            u0=round(344-4.8*(f.t-stamp));h=round(272-116*unit(q))
            if prev:
                f.d.line((prev[0],prev[1],u0,h),c,3)
            prev=u0,h
        if prev:f.circle(*prev,4,c)
    f.text(200,320,'USO   /   60 s',21,'#b8d3c8','mono')
    f.animarc(182,33*f.t,MINT,27,2)
def face_deco(f):
    f.surface('#16272a','#081518');c='#e9bb63'
    for k in range(36):
        a=k*10
        f.d.polygon([point(a-4,164),point(a,189),point(a+4,164),point(a,144)],None,mix('#7a5627',c,.5+.5*cos(f.t*2+k*.5)),2)
    for r in [145,150]:f.circle(200,200,r,c,2)
    for s in (1,-1):
        for j in range(3):f.d.line((200+s*33,129+j*5,200+s*(78-9*j),129+j*5),c,2)
    f.text(200,132,'CPU',20,c,'serif')
    value,symbol=measures.read(f.v,'cpu')
    f.text(200,204,num(value,symbol),76,'#fcf5e1','book',205)
    if measures.mode(f.v,'cpu',measures.BOTH)==measures.BOTH:
        f.text(200,273,num(f.v.load,'%  USO'),21,c,'serif')
    else:f.text(200,273,'USO' if symbol=='%' else 'TEMPERATURA',18,c,'serif',180)
    f.star(200,91,16,c,f.t*17)
    f.star(200,311,15,c,-f.t*17)
def face_musica(f):
    from .visualizer import frame
    f.im=frame(f.t,getattr(f.v,'music',None),f.px)
    f.d=ImageDraw.Draw(f.im)

def face_paleta(f):
    f.surface('#141626','#070912')
    if getattr(f.v,'aligned',False):
        paleta.paint(f)
        return
    for i in range(40):
        v=f.px[i] if f.px else (0,0,0)
        a=i*9+f.t*6
        f.d.line([point(a,143),point(a,157+.12*max(v))],v if max(v)>20 else '#343848',14)
    f.animarc(132,-f.t*28,'#a996f2',49,2)
    paleta.paint(f)
