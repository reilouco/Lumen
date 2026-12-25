"""Cor de cada uma das 84 células. A animação usa o mesmo relógio da ilustração."""
from __future__ import annotations
from functools import lru_cache
from math import sin,cos,tau,floor,exp
from .festas import DAYS,PARTY_COLORS,BIRTH,NEWYEAR,XMAS

SECTIONS=(12,8,12,8,12,12,20)
LENGTH=sum(SECTIONS)
SPEED=40

@lru_cache(maxsize=32)
def points(orientation):
    rows=[]
    if orientation=='keyboard':
        from .vata_mapa import KEYS
        for i,k in enumerate(KEYS):
            x,y=k.center
            lane=6 if k.y==21 else k.y//4
            rows.append((lane,x,x,y,((x-.5)**2+(y-.5)**2)**.5,(i*37%103)/103.,(i*59%107)/107.,i))
        return tuple(rows)
    for lane,n in enumerate(SECTIONS):
        for index in range(n):
            pos=(n-index-1 if (orientation>>lane)&1 else index)/(n-1)
            x=pos if lane==6 else (.145,.035,.555,.666,.81,.94)[lane]
            y=1. if lane==6 else pos*.85
            # Distância ao centro da tela e caminho físico contínuo em cada fileira.
            i=len(rows)
            rows.append((lane,pos,x,y,((x-.35)**2+(y-.45)**2)**.5,
                         (i*37%83)/83.,(i*59%89)/89.,i))
    return tuple(rows)

@lru_cache(maxsize=12)
def palette(key,color):
    colors=PARTY_COLORS[color] if key==BIRTH else DAYS[key].tones
    return tuple(tuple(bytes.fromhex(c[1:])) for c in colors)

def birthday(t):
    # Um desejo a cada volta, com confete partindo do bolo.
    return (t-2.85)%6.4
def stream(t):
    return int(t/.84)%4,(t%.84)/.84
def flash(t,i):
    v=(t-1.42*i)%4.26
    return max(0.,1-abs(v-.42)/.55)

def frame(key,t,amount=85,color=0,orientation=0,countdown=0):
    """Três bytes sRGB e um alfa opaco por célula, na ordem lógica do Artemis."""
    return _draw(key,int(t*SPEED),amount,color,orientation,int(countdown))

@lru_cache(maxsize=16)
def _draw(key,frame_num,amount,color,orientation,countdown):
    t=frame_num/SPEED
    colors=palette(key,color)
    count=len(points(orientation))
    out=bytearray(4*count)
    out[3::4]=b'\xff'*count
    scale=amount*.01
    if key=='f_amor':
        beat=t%1.55
        lub=max(0.,1-abs(beat-.18)/.18,.72-abs(beat-.48)/.25)
    if key==BIRTH:
        age=birthday(t)
        ripple=age*.97
    if key==NEWYEAR:
        zone,age=stream(t)
        lift=1-age*1.35
        tail=max(0.,1-abs(age-.58)/.44)
    for lane,p,x,y,d,r,q,i in points(orientation):
        mix=0.;hi=3
        if key==XMAS:
            # Fitas que percorrem a árvore em espiral, com lâmpadas pontuais.
            band=(x*1.6+y*2.2+t*.22)%1.
            base=1 if band>.43 else 0
            bright=.41+.26*(.5+.5*cos(tau*(band*2+.45)))
            wink=max(0.,cos(tau*(r+t*(.24+.19*q))))**10
            if (i+lane)%3==0:base=2;bright=.35+.44*wink;hi=3
            else:hi=2
            mix=.67*wink
        elif key==NEWYEAR:
            if countdown:
                # A barra da base diminui com os segundos.
                hot=lane!=6 or p<=(countdown-1)/59
                base=1 if hot else 3;bright=(.46 if hot else .11)
                mix=max(0.,cos(tau*(t-.35*d)))**4*(.78 if hot else .10);hi=2
            else:
                center=(.14,.83,.44,.67)[zone]
                burst=max(0.,1-abs(d+.14*abs(x-center)-max(0.,age-.36)*1.62)/.30)
                rocket=max(0.,1-abs(y-lift)/.24-abs(x-center)/.33)
                base=3 if (lane+zone)%4==1 else 0
                bright=.23+.17*sin(t*3+5*x+q)+.45*burst
                hi=2 if i%4 else 1
                mix=min(1.,.88*rocket+burst*.8+tail*q*.24)
        elif key==BIRTH:
            base=(i+int(t*.6+r)+lane)%4
            roll=.5+.5*cos(t*3.1+y*6+x*5)
            bright=.43+.31*roll
            edge=max(0.,1-abs(d-ripple)/.24)
            mix=.36*max(0.,cos(tau*(q+t*.44)))**6
            if age<1.6:mix+=edge*.69
            hi=-1
        elif key=='f_folia':
            z=(2.7*x+1.5*y-.92*t+.22*sin(t*2.7+p*5))%4.
            base=int(z);hi=(base+1)%4;mix=z-base
            bright=.79+.2*sin(t*5+x*8-y*5)
        elif key=='f_coelho':
            z=(1.68*x+1.4*y+t*.33)%4.
            base=int(z);hi=(base+1)%4;mix=.5-.5*cos((z-base)*3.141593)
            bright=.6+.34*sin(t*1.65-4*y+2*x)
        elif key=='f_amor':
            base=0 if lane%2==0 else 1
            bright=.31+.23*(1+sin(t*1.7+x*3-p*6))*.5+.32*lub
            hi=2 if lane!=6 else 3
            mix=.44*lub+.48*max(0.,cos(t*2.45-9*d))**6
        elif key=='f_arraia':
            if lane==6:
                base=0;hi=1;mix=.52+.43*sin(t*3+i*1.4+sin(i-t*2.7))
                bright=.88
            else:
                base=int(2*x+3*y-t*.57+10)%4
                bright=.53+.19*sin(y*5-t*3+lane)
                hi=1;mix=max(0.,cos(t*2+r*4+y*4))**5*.75
        elif key=='f_bruxa':
            base=2 if lane in (1,3,4,5) else 0
            bright=.36+.23*sin(t*1.9+r*.5+y*3+lane*1.6)+.13*cos(t*4.4+p*4)
            bright=max(.12,bright)
            hi=3 if base==2 and i%2 else 1
            mix=(.64 if base==2 else .8)*max(0.,cos(t*1.24-y*4.4-x*6))**9
        else:
            base=0;hi=1
            mix=.32+.32*sin(4*y-t*2+lane)
            bright=.64
            shine=max(0.,cos(t*1.8-4*x+3*y))**12
            if shine>.015 or i%7==0:
                hi=2;mix=.28+.64*shine
                bright=.85
        b=colors[base];h=colors[hi] if hi>=0 else (255,247,217)
        mix=max(0.,min(1.,mix))
        u=(1.-mix)*bright*scale;v=mix*scale
        j=i*4
        out[j]=int(b[0]*u+h[0]*v+.5)
        out[j+1]=int(b[1]*u+h[1]*v+.5)
        out[j+2]=int(b[2]*u+h[2]*v+.5)
    return bytes(out)

def hexes(data):
    return ['#'+data[i:i+3].hex() for i in range(0,len(data),4)]
