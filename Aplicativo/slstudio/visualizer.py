"""Seis desenhos do mostrador musical. Todas as formas são desenhadas a partir das bandas."""
from __future__ import annotations
from functools import lru_cache
import math,random
from PIL import Image,ImageDraw,ImageFilter
from . import options as op

TAU=math.tau
sin=math.sin;cos=math.cos
N=800;C=400
BLACK=(4,6,16);WHITE=(254,253,255)
def color(value):return tuple(bytes.fromhex(value[1:]))
def scale(c,v):return tuple(max(0,min(255,round(k*v))) for k in c)
def mix(a,b,x):
    return tuple(round(i+(j-i)*x) for i,j in zip(a,b))
def point(x,y,r,theta):
    return (round(x+r*cos(theta)),round(y+r*sin(theta)))
def box(r,x=C,y=C):
    return (round(x-r),round(y-r),round(x+r),round(y+r))
@lru_cache(maxsize=32)
def fade(n):
    return Image.radial_gradient('L').point([round(255*max(0.,1-i/180)**2.4) for i in range(256)]).resize((n,n),Image.Resampling.BILINEAR)
def glow(im,x,y,r,tint):
    x=round(x);y=round(y);r=round(r)
    im.paste(tint,(x-r,y-r,x+r,y+r),fade(2*r))
@lru_cache(maxsize=2)
def interior():
    result=Image.new('RGB',(N,N),BLACK)
    glow(result,400,398,600,(32,37,56))
    d=ImageDraw.Draw(result)
    for i in range(144):
        t=i*TAU/144
        d.line((point(C,C,376,t),point(C,C,381 if i%6 else 388,t)),(45,51,69),2 if i%6 else 4)
    return result
@lru_cache(maxsize=1)
def vinyl():
    image=Image.new('RGB',(N,N),(6,7,18))
    d=ImageDraw.Draw(image)
    d.ellipse(box(362),fill=(14,16,24),outline=(92,97,128),width=3)
    for i in range(72):
        r=127+3*i
        c=(35,35,49) if i%12 else (4,6,14)
        d.ellipse(box(r),outline=c,width=2 if i%12 else 4)
        for a in (27,207):
            d.arc(box(r),a-17,a+23,(49,54,75),2)
            d.arc(box(r),a-6,a+10,(70,76,101),1)
    return image
@lru_cache(maxsize=1)
def night():
    im=Image.new('RGB',(N,N),BLACK)
    glow(im,C,495,530,(25,43,75))
    d=ImageDraw.Draw(im)
    rng=random.Random(67)
    for i in range(143):
        x=rng.randint(35,765);y=rng.randint(32,535)
        k=rng.randint(1,2)
        d.ellipse(box(k,x,y),fill=scale(WHITE,rng.uniform(.2,.8)))
    return im

def sample(t,options=None):
    """Sinal de demonstração da oficina. Nunca enviado como som nem usado no visor ao vivo."""
    config=options or op.MUSIC
    t%=8
    strong=math.exp(-7*(t%.5))
    high=math.exp(-12*((t+.125)%.25))
    notes=(8,5,11,15,12,16,9,13)
    focus=notes[int(t)%8]
    volume=config['sensitivity']*.01
    levels=tuple(min(1.,volume*(.095+(.32+.18*sin(12*TAU*t/8.+i*.93))**2+
                 .59*math.exp(-((i-focus)/4.2)**2)*(.7+.3*cos(TAU*t*2))+
                 .76*strong*math.exp(-i*.26)+.56*high*(i/32)**1.4)) for i in range(32))
    return min(1.,strong*volume),levels,config

def tones(config,px):
    a=color(config['color']);b=color(config['accent'])
    if config['artemis'] and px and len(px)==40:
        def choose(row,base):
            # Preservar cada lado em vez de fazer a média de todo o gabinete.
            side=max(row,key=lambda p:max(p)-min(p)+max(p)*.18)
            if max(side)-min(side)>17 and max(side)>31:
                return mix(base,scale(side,min(2.,240/max(side))),.81)
            return base
        return choose(px[:20],a),choose(px[20:],b)
    return a,b

def palette(a,b,middle,k):
    if middle is None:return mix(a,b,k)
    return mix(a,middle,2*k) if k<.5 else mix(middle,b,2*k-1)
def spectrum(t,p,v,a,b,middle=None):
    im=interior().copy()
    glow(im,400,400,355,scale(palette(a,b,middle,.55),.41+.34*p))
    d=ImageDraw.Draw(im)
    for i in range(80):
        q=TAU*i/80-math.pi*.5
        yy=abs(i-40)/40
        h=v[min(31,int(yy*31.98))]
        c=palette(a,b,middle,.5+.48*sin(q+.25*sin(t*1.6)))
        start=171+17*p
        end=start+24+126*h+16*p
        d.line((point(C,C,start,q),point(C,C,end,q)),scale(c,.48+.5*h),9)
        d.ellipse(box(5,*point(C,C,end,q)),fill=mix(c,WHITE,.28))
        d.line((point(C,C,337,q),point(C,C,345+10*h,q)),fill=scale(c,.43),width=3)
    d.ellipse(box(151+p*16),fill=(9,14,28),outline=scale(a,.68),width=3)
    glow(im,400,415,150,scale(a,.29+.3*p))
    for i in range(13):
        mid=1-abs(i-6)/7
        r=(15+88*v[(i*3+5)%32]+12*p)*mid
        x=400+16*(i-6)
        d.rounded_rectangle((x-5,C-r,x+5,C+r),radius=5,fill=mix(palette(a,b,middle,i/12),WHITE,.26))
    return im

def pulse(t,p,v,a,b,middle=None):
    im=interior().copy()
    glow(im,C,C,461,mix(scale(b,.65),a,.28+.46*p))
    d=ImageDraw.Draw(im)
    for i in range(6):
        base=(i+.18)/6
        cycle=(base+t*.29)%1
        radius=118+222*cycle+22*p
        tint=palette(a,b,middle,base*.94)
        k=(1-cycle)**.85
        d.ellipse(box(radius),outline=scale(tint,.09+.74*k+p*.14),width=round(2+k*6))
    for i in range(72):
        q=TAU*i/72
        r=338-21*v[i%32]
        d.ellipse(box(2+4*v[i%32],*point(C,C,r,q)),fill=palette(a,b,middle,(1+cos(q))*.5))
    radius=108+68*p+27*v[1]
    d.ellipse(box(radius),fill=scale(b,.31),outline=mix(a,WHITE,.53),width=4)
    glow(im,C-radius*.26,C-radius*.3,radius*1.33,mix(a,WHITE,.48))
    d.arc(box(radius-17),199,262,mix(a,WHITE,.64),5)
    d.arc(box(radius-12),28,86,scale(b,.98),4)
    for i in range(22):
        angle=i*TAU/22+t*.41
        d.ellipse(box(2+3*v[i],*point(C,C,radius+17,angle)),fill=mix(a,WHITE,.4))
    return im
def record(t,p,v,a,b,middle=None):
    im=vinyl().copy()
    d=ImageDraw.Draw(im)
    for i in range(96):
        q=TAU*i/96
        value=v[i%32]
        r=365+round(10*p)
        d.line((point(C,C,r,q),point(C,C,r+3+16*value,q)),palette(a,b,middle,.5+.5*cos(q)),6)
    d.ellipse(box(128),fill=scale(a,.85+.15*p),outline=(4,9,14),width=5)
    spin=t*90.
    d.pieslice(box(121),spin,spin+167,fill=b)
    d.pieslice(box(114),spin+15,spin+38,fill=mix(a,WHITE,.41))
    d.ellipse(box(88),outline=(14,18,30),width=2)
    d.arc(box(79),spin+100,spin+245,(21,23,41),7)
    d.ellipse(box(38+10*p),fill=BLACK,outline=WHITE,width=3)
    d.ellipse(box(8),fill=WHITE)
    # Braço, contrapeso e cápsula.
    x=526+round(8*p+6*sin(t*.4));y=541
    pts=[(613,161),(648,220),(599,470),(x,y)]
    for shift,w,c in ((7,26,BLACK),(0,20,(95,117,131)),(0,10,(220,225,230))):
        d.line([(u+shift,z+shift) for u,z in pts],fill=c,width=w,joint='curve')
    d.ellipse(box(45,618,187),fill=(43,52,71),outline=(192,203,210),width=6)
    d.ellipse(box(25,618,187),fill=(7,11,25),outline=a,width=3)
    d.line([(x+27,y-27),(x-22,y+22)],(14,18,31),53)
    d.line([(x+19,y-22),(x-19,y+18)],mix(a,WHITE,.18),39)
    return im

def waves(t,p,v,a,b,middle=None):
    im=interior().copy()
    glow(im,C,390,444,scale(palette(a,b,middle,.5),.30+.13*p))
    d=ImageDraw.Draw(im)
    for i in range(1,12):
        w=round(math.sqrt(322**2-(i*51-306)**2))
        d.line((C-w,94+i*51,C+w,94+i*51),(38,49,72),1)
    for k in range(12):
        phi=k/11
        c=palette(a,b,middle,phi)
        line=[]
        for i in range(99):
            u=i/98;x=60+680*u
            freq=u*30;ix=int(freq);w=freq-ix
            rad=1.5*TAU*u+phi*2.7+t*2.8
            amp=71+146*(v[ix]*(1-w)+v[ix+1]*w)+85*p
            y=400+sin(math.pi*u)**1.37*((.88*sin(rad)+.3*sin(1.7*rad+.3*k-t*.65))*amp+(phi-.5)*143)
            line.append((round(x),round(y)))
        d.line(line,fill=scale(c,.51+(.49 if k%4==0 else .19)),width=5 if k%4==0 else 2,joint='curve')
        if k%3==0:
            s=round(49+39*math.sin(t*1.7+k*1.6))
            d.ellipse(box(5+p*3,*line[s]),fill=mix(c,WHITE,.6))
    for i,h in enumerate(v):
        x=400+round((i-15.5)*12)
        length=6+round(h*36)
        for y,sgn in ((161,-1),(639,1)):
            d.line((x,y,x,y+length*sgn),palette(a,b,middle,i/31),5)
    return im

@lru_cache(maxsize=256)
def curtain(amp):
    stripe=Image.frombytes('L',(1,256),bytes(round(255*(i/255)**3) for i in range(256)))
    return stripe.resize((2,amp),Image.Resampling.BILINEAR)
def aurora(t,p,v,a,b,middle=None):
    im=night().copy()
    glow(im,C,369,390,scale(palette(a,b,middle,.46),.28+.18*p))
    d=ImageDraw.Draw(im,'RGBA')
    # Cortinas sobrepostas com pico no limite inferior, acima do horizonte.
    for j in range(2):
        pts=[]
        for i in range(400):
            u=i/399;q=u*TAU
            f=u*30;ix=int(f);w=f-ix
            h=v[ix]*(1-w)+v[ix+1]*w
            x=2*i
            y=round(319+111*j+68*sin(q*1.2-t*.51+1.6*j)+39*sin(2.5*q+t*.91)-24*p)
            amp=81+int((94+113*h+59*p)*(.5+.5*sin(q*.8+t*.56+j)**2))
            c=palette(a,b,middle,.50+.49*sin(q*.8+t*.5+j*2))
            alpha=(.59+.4*h)*(.58+.19*p)
            band=curtain(amp).point(intensity(round(255*alpha)))
            im.paste(c,(x,y-amp,x+2,y),band)
            pts.append((x,y))
        d.line(pts,fill=(*palette(a,b,middle,.43*j),174),width=3)
    glow(im,514,238,93+24*p,scale(WHITE,.93))
    d.ellipse(box(25+8*p,514,238),fill=(234,247,255))
    for n,ink in enumerate(((24,37,60),(11,19,37),(6,9,21))):
        points=[]
        for i in range(121):
            x=i*7
            y=520+68*n+45*sin(i*.112+n+1)+32*cos(i*.21+2*n)+8*sin(i*.95)
            points.append((x,round(y)))
        d.polygon([(0,810),*points,(840,810)],ink)
        if n<2:d.line(points,fill=(*a,78-20*n),width=2)
    return im

@lru_cache(maxsize=256)
def intensity(n):return [round(i*n/255) for i in range(256)]

def orbit(t,p,v,a,b,middle=None):
    image=night().copy()
    glow(image,C,C,375,scale(b,.42+.28*p))
    d=ImageDraw.Draw(image)
    dots=[]
    for i in range(4):
        angle=i*math.pi/4+t*.072
        r=255+53*v[2+i*6]+26*p
        c=palette(a,b,middle,i/3)
        def project(q):
            x=r*cos(q);y=(88+18*i)*sin(q)
            return (round(400+x*cos(angle)-y*sin(angle)),round(400+x*sin(angle)+y*cos(angle)))
        d.line([project(TAU*j/112) for j in range(113)],fill=scale(c,.46),width=3,joint='curve')
        phase=t*(.84+.24*i)*(-1 if i%2 else 1)+i*2.8
        trail=[project(phase-j*.068*(-1 if i%2 else 1)) for j in range(14)]
        for z,pt in enumerate(trail[1:]):
            d.ellipse(box((14-z)*.63,*pt),fill=scale(c,.99-z*.05))
        dots.append((trail[0],c,i))
    d.ellipse(box(82+20*p),fill=scale(a,.25),outline=a,width=3)
    glow(image,376,380,99+18*p,mix(a,WHITE,.7))
    for pt,c,i in dots:
        r=12+19*v[4*i]+9*p
        glow(image,*pt,round(r*2),c)
        d.ellipse(box(r,*pt),fill=mix(c,WHITE,.17),outline=mix(c,WHITE,.73),width=2)
        d.ellipse(box(r*.25,pt[0]-r*.25,pt[1]-r*.32),fill=WHITE)
    return image

DRAW=dict(zip(op.AUDIO,(spectrum,pulse,record,waves,aurora,orbit)))
TEXTURES=(interior,interior,vinyl,interior,night,night)
def frame(t,data,px=None,*,native=True):
    pulse_value,values,config=data or (0.,(0.,)*32,op.MUSIC)
    a,b=tones(config,px)
    middle=color(config['tones'][1]) if config.get('tones') else None
    fn=DRAW.get(config['style'],spectrum)
    active=bool(pulse_value or any(values))
    if native:
        from . import ink
        try:
            index=op.AUDIO.index(config['style'])
            result=ink.draw(index,TEXTURES[index],t if active else 0.,pulse_value,values,a,b,middle)
            if result is not None:return result
        except (ValueError,OSError,RuntimeError,TypeError):pass
    im=fn(t if active else 0.,pulse_value,values,a,b,middle)
    return im.resize((400,400),Image.Resampling.BOX)
