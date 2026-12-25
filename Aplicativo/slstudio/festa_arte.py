"""Ilustrações animadas para o visor circular de 400 px. Todos os elementos fixos são pré-compostos."""
from __future__ import annotations
from datetime import datetime
from functools import lru_cache as memo
from math import sin,cos,pi,tau,sqrt,exp
from pathlib import Path
import math,os,random
from PIL import Image,ImageDraw,ImageFilter,ImageFont,ImageChops,ImageColor
from . import festas as f,idioma,retrato,festa_luz as luz

# Cada célula do atlas é lida diretamente pela composição, sem dependências gráficas externas.
SLOTS=((19,0,410,413),(438,25,815,401),(824,8,1254,394),
       (16,413,414,831),(415,426,826,806),(826,423,1254,828),
       (0,833,426,1254),(426,837,830,1247),(831,841,1254,1254))
# Tinta central, céu, borda, fio metálico, cor da tipografia.
MOOD=(
    ('#138779','#052424','#090e20','#cf9848','#ffd382'),
    ('#43397b','#191743','#080e21','#df9c44','#ffca66'),
    ('#731888','#380b56','#110d33','#ec8c60','#ffbf57'),
    ('#e99cda','#7968bc','#2e285e','#ffc8e6','#ffe3a2'),
    ('#c51958','#4e0729','#23091e','#ff7a91','#ffbbaf'),
    ('#9b462e','#183265','#141332','#ff9229','#ffcc57'),
    ('#8833ac','#310e50','#150d32','#ab529e','#ff9f3c'),
    ('#13905d','#063c32','#041e20','#f4bd46','#ffda64'),
    ('#863a96','#382055','#140f35','#f788a8','#ffc08e'),
)
BDAY_SKIES=(MOOD[8],('#816022','#162957','#0b1831','#deb05b','#ffcf64'),
            ('#5738ad','#37265f','#150d39','#7b94ff','#52eaff'),
            ('#c24468','#7b2147','#370c2b','#ffa8a0','#ffd3ac'))
R=random.Random(82413)
PARTS=tuple((R.random(),R.random(),R.random(),R.random(),R.random()) for _ in range(200))
@memo(maxsize=256)
def rgb(value):return ImageColor.getrgb(value)
def mix(a,b,x):
    if isinstance(a,str):a=rgb(a)
    if isinstance(b,str):b=rgb(b)
    x=min(1.,max(0.,x))
    return tuple(round(aa+(bb-aa)*x) for aa,bb in zip(a,b))
def oval(d,x,y,rx,ry,c,edge=None,w=1):
    d.ellipse((round(x-rx),round(y-ry),round(x+rx),round(y+ry)),fill=c,outline=edge,width=w)
def star(d,x,y,r,c,n=4,ratio=.26,theta=0.):
    d.polygon([(x+sin(i*pi/n+theta)*(r*ratio if i%2 else r),y-cos(i*pi/n+theta)*(r*ratio if i%2 else r)) for i in range(2*n)],fill=c)
def pt(t,r,x=200,y=200):
    return round(x+sin(t)*r),round(y-cos(t)*r)
@memo(maxsize=42)
def halo(r):
    return Image.radial_gradient('L').resize((2*r,2*r)).point([round(255*max(0.,1-i/181)**2.4) for i in range(256)])
@memo(maxsize=150)
def haze(r,strength):
    return halo(r) if strength==100 else halo(r).point([int(x*strength/100) for x in range(256)])
def glow(im,x,y,r,c,strength=100):
    x=round(x);y=round(y)
    im.paste(c,(x-r,y-r,x+r,y+r),haze(r,round(strength/5)*5))
def glint(im,d,x,y,r,shade='#ffb440'):
    if r<.9:return
    glow(im,x,y,round(r*2.7),shade,64)
    star(d,x,y,r,'#fff6c1',ratio=.22)
    if r>5:oval(d,x,y,1,1,'white')

@memo(maxsize=1)
def atlas():
    with Image.open(Path(__file__).with_name('festas.png')) as src:
        return src.convert('RGBA')
@memo(maxsize=14)
def piece(number,size):
    raw=atlas().crop(SLOTS[number])
    raw.thumbnail((size,size),Image.Resampling.LANCZOS)
    return raw
def place(im,sprite,x,y,shadow=False):
    a=round(x-sprite.width*.5);b=round(y-sprite.height*.5)
    alpha=sprite.getchannel('A')
    if shadow:
        im.paste('#0f061e',(a,b+5,a+sprite.width,b+5+sprite.height),alpha.point([int(i*.58) for i in range(256)]).filter(ImageFilter.GaussianBlur(5)))
    im.paste(sprite,(a,b),alpha)
    return a,b

@memo(maxsize=80)
def font(file,size):
    root=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for title in (file,'segoeuib','arialbd'):
        try:return ImageFont.truetype(str(root/(title+'.ttf')),size)
        except OSError:pass
    return ImageFont.load_default(size=size)

@memo(maxsize=80)
def words(text,px,limit,family,metal,color):
    z=2
    for p in range(px*z,15,-2):
        ft=font(family,p)
        left,top,right,bottom=ft.getbbox(text)
        if right-left<=limit*z:break
    margin=10*z
    w=(right-left+margin*2+1)//2*2;h=(bottom-top+margin*2+1)//2*2
    base=Image.new('L',(w,h))
    ImageDraw.Draw(base).text((margin-left,margin-top),text,fill=255,font=ft)
    matte=base.filter(ImageFilter.MaxFilter(7 if px>31 else 5))
    result=Image.new('RGBA',(w,h),(0,0,0,0))
    result.paste((12,4,27,230),(0,4,w,h+4),matte.filter(ImageFilter.GaussianBlur(4)))
    result.paste((26,8,33,235),(0,1,w,h+1),matte)
    if metal:
        grad=Image.new('RGB',(1,h))
        lo=rgb(color);toplight=(255,253,232)
        for j in range(h):
            a=(j-margin)/max(1,h-margin*2)
            v=.12+.83*abs(cos(pi*(a-.06)))
            if a>.53:v=min(.9,.19+(a-.54)*1.6)
            grad.putpixel((0,j),mix(lo,toplight,v))
        result.paste(mix(color,'#69091c',.48),(0,4,w,h+4),base)
        result.paste(grad.resize((w,h)),(0,0),base)
    else:result.paste(color,(0,0,w,h),base)
    return result.resize((min(w//2,limit+margin),h//2),Image.Resampling.LANCZOS)
def title(im,text,y,px=40,maxw=306,family='georgiaz',color='#ffc556',metal=True):
    if not text:return
    sprite=words(str(text),px,maxw,family,metal,color)
    place(im,sprite,200,y)
def tagline(im,text,y,tone,width=246,size=19):
    if len(text)<=20:
        title(im,text,y,size,width,'segoeuib',tone,False)
        return
    cut=min((k for k,s in enumerate(text) if s==' ' and abs(len(text)*.5-k)<8),key=lambda j:abs(j-len(text)*.5),default=-1)
    if cut<0:cut=round(len(text)*.5)
    for i,part in enumerate((text[:cut].rstrip(),text[cut:].lstrip())):
        title(im,part,y-9+i*19,17,width-i*20,'segoeuib',tone,False)

@memo(maxsize=13)
def sky(index,color):
    a,b,c,gold,lit=BDAY_SKIES[color] if index==8 else MOOD[index]
    img=Image.new('RGB',(400,400),c)
    d=ImageDraw.Draw(img)
    for r in range(198,0,-1):
        col=mix(a,b,(r/182.)**.87) if r<182 else mix(b,c,(r-182)/15.)
        oval(d,200,200,r,r,col)
    if index in (2,3,5,7,8):
        for i in range(21):
            theta=tau*i/21+.065
            d.polygon([(200,208),pt(theta,219),pt(theta+.118,219)],fill=mix(b,a,.20 if i%2 else .13))
        glow(img,200,190,181,a,90)
    if index in (0,1,6):
        if index==6:
            # Lua de colheita iluminando a floresta.
            glow(img,293,124,83,'#ffb665',65)
            oval(d,293,124,37,37,'#ffcd76')
            for x,y,r in ((277,116,7),(286,106,4),(313,131,8),(290,152,5)):
                oval(d,x,y,r,r,'#efb563')
        for layer in (0,1):
            tint=mix(c,b,.84 if layer==0 else .19)
            if index==1:
                for i,(u,v,o,z,_) in enumerate(PARTS[:33]):
                    left=i*13+2*layer;top=round(295-62*u+layer*42)
                    d.rectangle((left,top,left+14,399),tint)
                    if i%5==1:d.line((left+6,top-15,left+6,top),tint,2)
                    for n in range(10):
                        if (n*i+layer*5)%11<6:
                            x=left+2+6*(n%2);y=top+4+n//2*7
                            d.rectangle((x,y,x+2,y+2),'#bb7b42' if n%3 else '#826b96')
            else:
                for i,(u,v,o,z,_) in enumerate(PARTS[:19]):
                    x=20*i+8;h=53+u*100
                    base=326+layer*47
                    for j in range(4):
                        yy=base-h+j*h*.175
                        rr=h*(.12+j*.026)
                        d.polygon(((x,yy),(x-rr,yy+h*.42),(x+rr,yy+h*.42)),fill=tint)
                d.rectangle((0,base,400,400),tint)
        if index==0:
            for x,y,c in ((93,365,'#64a4bc'),(304,361,'#96c2ce'),(186,389,'#cfecff')):
                oval(d,x,y,218,87,c)
    if index==7:
        for i,tone in enumerate(('#e7a339','#e0dc5c','#47cc71','#1a99bc','#8858b8')):
            r=174-i*5
            d.arc((200-r,217-r,200+r,217+r),189,351,mix(b,tone,.65),5)
    if index==3:
        for i,(x,y) in enumerate(((72,334),(340,316),(200,368))):
            oval(d,x,y,201,95,('#72bdac','#358f8a','#136478')[i])
        for u,v,r,a0,b0 in PARTS[:46]:
            x=24+u*352;y=257+v*60;s=2+3*r
            star(d,x,y,s,'#fff3c2' if r>.55 else '#ffc4df',5,.59,a0*5)
            oval(d,x,y,1,1,'#ff9b1d')
    for u,v,r,phase,fac in PARTS:
        x=u*400;y=v*400
        if (x-200)**2+(y-200)**2>188**2:continue
        if r>.935:glow(img,x,y,round(10+27*fac),lit,25)
        elif r>.65:oval(d,x,y,1,1,mix(gold,'#ffffff',phase*.48))
        elif r<.24:d.point((x,y),mix(gold,b,.31))
    return img


def confetti(d,t,tones,amount=48,side=False):
    for i,(u,v,o,s,r) in enumerate(PARTS[:amount]):
        x=u*392+sin(2.6*t+r*7)*13
        y=(v*418+(52+53*r)*t)%426-13
        if side and abs(x-200)<116 and 65<y<348:continue
        angle=2.3*t+o*6.28
        dx=cos(angle)*4;dy=sin(angle)*4
        d.line((x-dx,y-dy,x+dx,y+dy),fill=tones[i%4],width=1+int(abs(sin(t*4+s*5))*3))

def fireworks(im,d,t,count=4):
    # Aceleração constante, rastros e queda independente de cada estrela.
    for j in range(count):
        u=(t+j*1.04)%4.16
        cx,cy=((78,152),(309,101),(118,74),(320,211))[j]
        size=(80,67,48,69)[j]
        c=('#ffba47','#ff73a1','#9dceff','#fbdb86')[j]
        if u<.42:
            x=cx+9*sin(2*u);y=cy+((.42-u)/.42)**2*(288-cy)
            d.line((x,y,x-1,y+13),c,1);glint(im,d,x,y,3)
        elif u<1.78:
            a=(u-.42)/1.36
            n=24 if j%2 else 32
            gleam=(1.-a)**.8
            glow(im,cx,cy,34,c,75*gleam**3)
            for k in range(n):
                phi=tau*(k/n+j*.09)
                z=PARTS[k][2]
                length=size*(.35+.68*z)
                rt=length*(1.-(1.-a)**3);trail=length*(max(0.,1.-a-.12)*(1.-a)*.31)
                x=cx+sin(phi)*rt;y=cy-cos(phi)*rt+52*a*a
                if k%4==0 and a>.82:continue
                dc=mix((50,39,69),c,gleam)
                d.line((x-trail*sin(phi),y+trail*cos(phi)-7*a,x,y),fill=dc,width=1)
                if z>.36 and (a<.45 or sin(31*a+k)>.2):
                    oval(d,x,y,.81,.81,mix(dc,'#fff9de',gleam*.9))

def flakes(d,t,n=56,front=False):
    for i,(u,v,r,s,o) in enumerate(PARTS[:n]):
        x=400*u+13*sin(1.75*t+v*5)
        y=(v*416+t*(21+27*s))%416-8
        if front and abs(x-200)<113 and (y>275 or y<64):continue
        rad=(1 if r<.52 else 1.65) if r<.9 else 4+2*o
        if rad<3:oval(d,x,y,rad,rad,'#c7e9ef' if not front else '#f7ffff')
        else:
            for j in range(3):
                a=t*.66+j*pi/3+r
                dx=cos(a)*rad;dy=sin(a)*rad
                d.line((x-dx,y-dy,x+dx,y+dy),'#deffff',1)
                for side in (-1,1):
                    for step in (-1,1):
                        x1=x+side*.63*dx;y1=y+side*.63*dy
                        d.line((x1,y1,x1+side*cos(a+.87*step)*rad*.45,y1+side*sin(a+.87*step)*rad*.45),'#deffff')

def streamers(d,t,tones):
    for i in range(6):
        x=(42+21*(i%3)) if i<3 else 400-(42+21*(i%3))
        y=(i*127+t*(35+3*i))%514-83
        for j in range(21):
            z=t*3+i*8+j*.66
            d.line((x+10*sin(z),y+j*3,x+10*sin(z+.66),y+j*3+3),tones[(i+(1 if cos(z)>0 else 0))%4],3)
def pennants(d,t):
    cc=('#ff4959','#0ce4dc','#ffdf36','#9665ff','#ff7b32')
    for s,off in ((-1,16),(1,29)):
        line=[]
        for i in range(13):
            x=200+s*(2+i*17);y=off+54+sin(i*.18)*13+i*(-3.5 if s==1 else -2.)
            y+=2*sin(2*t+i*.55)
            line.append((x,y))
        d.line(line,'#e28f45',1)
        for i in range(11):
            x,y=line[i];x1,y1=line[i+1];z=4*sin(3*t+i*.66+s)
            d.polygon(((x+2*s,y),(x1-s,y1),(x1-s+z,y1+20),(x+8*s+z,y+13),(x+s+z,y+19)),cc[(i+s)%5])
def bats(d,t):
    for i in range(8):
        y=89+(i*91)%141+sin(t*2.7+i)*13
        x=(i*87+t*(26+i*3))%466-31
        if i%2:x=400-x
        s=(.7+(i%3)*.33);a=sin(t*7.7+i)*6
        for j in (s,-s):
            d.polygon(((x,y),(x+4*j,y-5+a),(x+12*j,y-6+a),(x+9*j,y+1+a*.5),(x+7*j,y+a*.5),
                       (x+5*j,y+3),(x+3*j,y+2),(x,y+6)),fill='#110923')
        oval(d,x,y,2,3,'#110923')
def hearts(im,d,t,colors,clover=False,n=28):
    for i,(u,v,r,s,b) in enumerate(PARTS[:n]):
        x=23+352*u+13*sin(t*1.6+b*6)
        y=407-((v*425+t*(26+32*r))%425)
        k=4+6*s
        c=colors[i%4]
        if clover:
            for j in range(3):
                oval(d,*pt(j*tau/3+sin(t+u)*.5,k*.53,x,y),k*.49,k*.49,c)
            d.line((x,y,x-k*.24,y+k*1.46),c,2)
            oval(d,x,y,1,1,'#fdee98')
        else:
            oval(d,x-k*.42,y-k*.22,k*.52,k*.53,c)
            oval(d,x+k*.42,y-k*.22,k*.52,k*.53,c)
            d.polygon(((x-k*.89,y),(x+k*.89,y),(x,y+k)),c)
            oval(d,x-k*.44,y-k*.4,k*.15,k*.09,'#fff4de')

def breeze(d,t):
    for i,(u,v,r,s,o) in enumerate(PARTS[:36]):
        x=(u*419+t*(19+26*s))%419-9;y=(v*418+t*16+12*sin(t*2+r*6))%418-8
        theta=sin(t*2+s)*3
        dx=cos(theta)*3;dy=sin(theta)*3
        d.line((x-dx,y-dy,x+dx,y+dy),'#fffafa' if i%2 else '#ffcee7',1+round(3*r))
def sparks(im,d,t):
    for u,v,r,s,o in PARTS[:46]:
        a=(v+t*(.26+.2*r))%1.
        x=200+212*(u-.5)*(1+a*.77)+8*sin(t*2+s*5)
        y=342-260*a
        d.line((x,y,x+2*sin(t*3+o),y+1+s*6),mix('#ffdd3d','#cb4115',a),1+round(o))

def candle(im,d,x,y,h,c,t):
    w=4
    d.rounded_rectangle((x-w,y-h,x+w,y+2),2,c,outline='#fff4c4',width=1)
    for n in range(0,h-4,6):d.line((x-3,y-n,x+3,y-n-4),'#ffefcc',2)
    y-=h;dx=2.1*sin(t*6+x*.51)+.38*sin(t*15)
    glow(im,x,y-9,24,'#ffb419',70)
    d.line((x,y+1,x,y-4),'#702d24',1)
    d.polygon(((x-3,y-5),(x-4,y-8),(x+dx,y-19-2*sin(t*9)),(x+4,y-9),(x+3,y-5),(x,y-3)),fill='#ffa509')
    oval(d,x,y-8,2,4,'#ffffb8')

def wish_burst(im,d,t,tones,with_image=False):
    a=luz.birthday(t)
    if a>2.65:return
    for i,(u,v,r,s,o) in enumerate(PARTS[:56]):
        speed=54+180*r;angle=(.55+u*.88)*(1 if i%2 else -1)
        x=200+speed*a*sin(angle)
        y=(282 if with_image else 181)-speed*a*cos(angle)*1.8+114*a*a
        if with_image and abs(x-200)<82 and y<267:continue
        if 21<x<379 and 43<y<329:
            if i%3==0:star(d,x,y,4.2,tones[i%4],5,.46,a*6+s*4)
            else:d.line((x,y,x+sin(s*7+a*5)*5,y+cos(s*7+a*5)*5),tones[i%4],2)


@memo(maxsize=24)
def rim(i,color):
    _,_,base,gold,lit=BDAY_SKIES[color] if i==8 else MOOD[i]
    n=2;im=Image.new('RGBA',(400*n,400*n));d=ImageDraw.Draw(im)
    def xy(a,r):
        x=200+sin(a)*r;y=200-cos(a)*r
        return round(x*n),round(y*n)
    d.ellipse((6,6,794,794),outline=mix(gold,base,.60),width=2)
    d.ellipse((13,13,787,787),outline=mix(gold,base,.26),width=2)
    for k in range(84):
        t=tau*k/84
        if k%7==0:
            star(d,*xy(t,187),8,lit,4,.34,t)
        else:
            d.line((xy(t,190),xy(t,188 if k%3 else 186)),mix(lit,base,.31),width=2)
    return im.resize((400,400),Image.Resampling.LANCZOS)
def border(im,d,art,color,t,tones):
    band=rim(art,color)
    im.paste(band,(0,0),band)
    for j in range(6):
        a=t*.49+j*tau/6
        glint(im,d,*pt(a,193),4+1.4*sin(t*3+j),tones[j%4])
@memo(maxsize=13)
def ornament(index):
    im=Image.new('RGBA',(400,400))
    icon=piece(index,(259,149,265,231,236,230,245,224,216)[index])
    cx,cy=((197,164),(201,262),(200,188),(200,183),(200,185),(200,197),(198,198),(200,181),(200,216))[index]
    x=cx-icon.width//2;y=cy-icon.height//2
    mask=Image.new('L',im.size)
    mask.paste(icon.getchannel('A'),(x,y+6))
    im.paste((12,3,26,202),(0,0,400,400),mask.filter(ImageFilter.GaussianBlur(8)))
    im.alpha_composite(icon,(x,y))
    return im
def hero(im,index):
    layer=ornament(index)
    im.paste(layer,(0,0),layer)
def lights(im,d,index,t):
    if index==0:
        spots=((201,67),(159,138),(239,136),(207,115),(215,176),(146,173),(171,198),(263,202),(213,220),(124,220),
               (147,259),(232,268),(286,235),(196,186),(155,218),(221,154),(247,242))
        for j,(x,y) in enumerate(spots):
            strength=.5+.5*cos(tau*(.43*t+.19*j))
            glint(im,d,x,y,(15+strength*7) if j==0 else .7+strength*6.1,'#ffb329' if j%3 else '#fff3bb')
        glow(im,200,65,41,'#ffe898',35+20*sin(t*3))
    if index==1:
        for j in range(2):
            for k in range(12):
                a=(t*(.33+.1*(k%3))+k*.117)%1
                x=(171 if j==0 else 226)+(k%5-2)*3.1+(1 if j else -1)*(a*8)+1.4*sin(t*5+k)
                y=259-a*45
                oval(d,x,y,.7,.7,'#fff8d5')
        glint(im,d,199,208,3+6*max(0.,cos(2*t)))
    if index==6:
        for x,y,r in ((165,221,24),(237,220,24),(200,257,43)):
            glow(im,x,y,r,'#ffdf23',28+19*sin(4*t)+8*sin(10*t+x))
    if index in (2,4,5,7):
        spots={2:((201,217),(106,181),(295,186),(252,229),(164,237)),4:((133,123),(227,201),(285,163),(243,224)),
               5:((267,177),(121,181),(213,211),(296,150)),7:((167,226),(226,165),(163,278),(245,203))}[index]
        for j,(x,y) in enumerate(spots):
            glint(im,d,x,y,8*max(0.,cos(t*3+j*1.6)),'#ffcb71')

def birthday_scene(im,d,t,entry,day,tones,langs,lit,skin):
    image,cutout,leap=retrato.celebration(entry,skin,t,179)
    a=f.age(f.BIRTH,entry,day)
    name=entry['who']
    note=entry['note']
    if image is None:
        hero(im,8)
        x,y,h=35,155,33
        for j in range(3):candle(im,d,200+(j-1)*x,y+int(j!=1)*3,h-int(j!=1)*6,tones[j],t)
        if a is not None:
            # Selo de idade repousando sobre a cobertura.
            oval(d,200,223,31,31,'#412044','#fff0b0',3)
            oval(d,200,223,26,26,None,'#e99848')
            title(im,str(a),222,35,47,'segoeuib',lit)
        label_y=315
    else:
        glow(im,200,169,132,tones[1],55)
        if not cutout:
            oval(d,200,169,95,95,'#ffdb85','#fff2c0',2)
            oval(d,200,169,92,92,'#46204b')
        place(im,image,200,169-leap)
        cake=piece(8,108)
        place(im,cake,200,273)
        for j in range(2):
            candle(im,d,177+j*46,244,20,tones[j],t)
        if a is not None:
            oval(d,277,231,29,29,'#5e2854','#fff4ba',3)
            title_away(im,str(a),277,231,32,43,lit)
        label_y=331
    wish_burst(im,d,t,tones,image is not None)
    title(im,langs,50,37,205,'georgiaz',lit)
    if name:
        title(im,name,label_y-(10 if note and image is not None else 5 if note else 0),34 if note else 40,251 if image is not None else 276,'segoeuib',lit,True)
    if note:
        tagline(im,note,(359 if image is not None else 353) if name else label_y+16,'#fff7e2',185 if name else 227)
    elif not name:
        for x,r in ((179,4),(200,7),(221,4)):star(d,x,label_y+21,r,'#ffe08f',5,.47)
def title_away(im,text,x,y,px,w,c):
    place(im,words(text,px,w,'segoeuib',True,c),x,y)
def render(key,entry,t,now=None,skin=None):
    """O relógio do movimento não depende de quantos quadros o computador conseguiu enviar."""
    now=now or datetime.now()
    day=now.date();spec=f.DAYS[key];i=spec.art;color=entry['color'] if key==f.BIRTH else 0
    tones=luz.palette(key,color);lit=(BDAY_SKIES[color] if i==8 else MOOD[i])[4]
    im=sky(i,color).copy()
    d=ImageDraw.Draw(im)
    note=entry['note'];say=spec.wish()
    if i==0:flakes(d,t,80)
    if i==1:fireworks(im,d,t)
    if i==2:
        confetti(d,t,tones,85);streamers(d,t,tones)
    if i==3:breeze(d,t)
    if i==4:
        b=t%1.55
        glow(im,200,209,166,'#ff4876',35+35*max(0.,1-abs(b-.18)*4,.65-abs(b-.48)*4))
        hearts(im,d,t,tones)
    if i==5:
        sparks(im,d,t);pennants(d,t)
    if i==6:
        glow(im,149,208,118,'#ac22eb',25+15*sin(t*2));bats(d,t)
    if i==7:hearts(im,d,t,tones,True)
    if i==8:
        confetti(d,t,tones,65,True)
        birthday_scene(im,d,t,entry,day,tones,say,lit,skin)
    else:
        hero(im,i);lights(im,d,i,t)
        if i==0:flakes(d,t+.55,17,True)
        if i==1:
            count=f.midnight(entry,now)
            if count:
                say=idioma.local('Faltam','Countdown','Compte à rebours')
                text=f'00:{count:02d}' if count<60 else '01:00'
                d.arc((25,25,375,375),-90,270-6*(count-1),fill='#ffd764',width=3)
            else:text=str(f.edition(key,entry,day))
            title(im,say,69,34,237,'georgiaz',lit)
            title(im,text,138,88,258,'georgiab',lit)
            if note:tagline(im,note,350,'#fff7dd',193)
        else:
            size=(42,0,44,41,38,44,46,39)[i]
            family=('georgiaz','','georgiaz','georgiaz','georgiaz','georgiab','georgiab','georgiaz')[i]
            title(im,say,311 if note else 318,size,287 if note else 277,family,lit)
            if note:tagline(im,note,350,'#fff1c8' if i!=3 else '#fffbfa',194)
            elif i in (0,2,3,4,5,6,7):
                for x,r in ((177,3.8),(200,6),(223,3.8)):
                    star(d,x,354,r,lit,4,.41,t*.37)
    border(im,d,i,color,t,tones)
    return im

def paint(dial):
    snap=getattr(dial.v,'life',None)
    action=snap.action if snap else None
    data=f.details(snap.config if snap else {},dial.key,action)
    t=dial.t
    if not getattr(dial,'example',False):
        start=action.start if action and action.rule.get('holiday') and action.rule['scene']==dial.key else 0.
        t=max(0.,dial.wall-start)
    dial.im=render(dial.key,data,t,dial.now,snap.config.get('skin') if snap else None)
