"""A Última Fogueira · confronto de magia e fogo sobre a cidadela."""
from palco import *
DUR=18
EMBER='ff530b'
GOLD='ffbd36'
ICE='49edff'
BONE='ffe4a0'
# Garras e focinho, nas 9 células. Posição de base idêntica no ciclo de batidas de asa.
DR=[(246,279,416,239),(650,279,817,242),(1077,280,1247,243),(244,621,405,579),(656,622,824,582),(1075,621,1249,581),
    (248,1075,402,1057),(659,1082,795,1138),(1074,1064,1229,972)]
KN=[(252,352,357,344),(656,352,762,342),(1058,352,1180,345),(249,788,425,680),
    (653,788,786,383),(1052,785,1144,603),(246,1227,330,1220),(651,1225,741,1224),(1060,1230,1106,792)]
def cels(name,pose,p,k,a,side,light=None):
    ax,ay,hx,hy=(DR if name=='draco' else KN)[pose]
    sprite,l,top=region(asset(name),shapes_by_row(name,3,3)[pose],1)
    rendercel(sprite,p,k,a,side,(ax-l,ay-top),1,light)
    return offset(p,*rotated((hx-ax)*k*side,(hy-ay)*k,a))
def skyway(t,u,shadow):
    # A luz entra pela abertura entre as torres, com nuvens de poeira em dois planos.
    k=1+shadow*.078
    x=199+9*sin(2*u); y=201+11*sin(u)
    w=438*k
    orig=surface(asset('cidadela'),x,y,w)
    canvas(orig)
    sun=x+w*(.305-.5),y+w*(.255-.5)
    beacon=x+w*(.538-.5),y+w*(.34-.5)
    for i in range(8):
        a=.37+.13*i+.044*cos(u*3+i*56)
        taper(rel(sun,a,456),sun,11+14*sin(i*3+12)**2,'ffecbc')
    cv.addWeighted(orig,.88,art.im,.12,0,dst=art.im)
    wash('1b1530',shadow*.59)
    flare(sun,128,'ffe683',.24*(1-shadow*.8))
    # A torre permanece visível mesmo durante o eclipse.
    line(beacon,offset(beacon,0,-29),'fae59f',.79)
    star(*beacon,6+3*sin(6*u),'fff5ae',0,4,.10)
    flare(beacon,36,GOLD,.42+.14*sin(7*u))
    for j in range(11):
        d=(j*31-t*576/DUR)%576-90
        yy=152+7*(j%3)+sin(3*u+j)*11
        v=1.6*sin(j+24*u)
        for dir in (-1,1):
            taper((d,yy),(d+3*dir,yy-v),.85,'312530')
    for j in range(2):
        c='273850' if j else '504a59'
        pts=[]
        for i in range(401):
            a=u*(1+j)+i*.014
            ht=17*sin(a*3+3*j)+6*sin(a*11)+3*sin(a*19)
            y=281+19*j+ht-62*(i/200-1)**2
            pts.append((i,y))
        scene=art.im.copy()
        poly(pts+[(400,401),(-2,401)],c)
        cv.addWeighted(art.im,.4,scene,.6,0,dst=art.im)

def rock(t,u):
    sides=[(-19,301),(25,286),(66,294),(92,290),(119,300),(151,299),(178,301),(204,299),(219,306),(242,308),(251,317),(282,319),(303,311),(327,327),(342,327),(380,334),(409,365),(422,412),(-1,422)]
    shape(sides,'282436','19182c')
    for i in range(len(sides)-3):
        q,p=sides[i:i+2]
        lo=offset(p,-11,15+17*sin(i)**2)
        poly([p,q,lo],'63404a' if i%2 else '4a3740')
        line(q,p,'d38151',1.22)
        line(q,lo,'3e2d38',1.1)
    for a,b,c,d,e,f in seeds(73,98):
        x=a*410
        y=301+58*b+max(0,(x-187)*.29)
        r=2+9*d
        shape(trans([(-1,0),(-.32,-.5),(.72,-.74),(1,.14),(.32,.43),(-.8,.51)],x,y,c*.7,r),mix('30242e','674143',f),'241d28',.8)
        line((x-r,y),(x+.7*r,y-r*.56),'976047',.71)
    for a,b,c,d,e,f in seeds(19,100):
        x=6+366*a
        if 110<x<282:continue
        y=300+b*24+max(0,(x-194)*.2)
        h=5+31*d
        col0='241929' if b>.45 else '51303e'
        p=(x,y);v=(x-12*c+8*sin(u*6+x*.01),y-h)
        taper(p,v,2.1,col0)
        if e<.45:spark(v,offset(v,-9,-10),2.6,'e0a354')
    # As brasas pulsam durante a luta.
    x,y=233,311
    for i in range(3):line((x-19,y+i*2),(x+18,y+3-i*4),'261824',5)
    for i in range(8):
        d=9*sin(i*7.7)
        phase=40*u+3*i
        length=16+14*cos(4*i)+6*sin(phase)
        pts=bez((x+d,y),(x-8+d,y-11),(x+9*cos(phase)+d,y-length*.66),(x-3+d+3*sin(phase),y-length),7)
        band(pts,[10,11,9,10,7,5,3,.1],EMBER if i%2==0 else GOLD)
    flare((x,y-7),86,'ff620d',.5+.11*sin(23*u))
    flare((x,y-11),31,'ffdb56',1.22)
    for a,b,c,d,e,f in seeds(71,73):
        phase=(t*(4+int(d*9))/DUR+c)%1
        p=(x+26*(a-.5)-55*phase+10*sin(7*u+d*90),y-91*phase)
        spark(p,offset(p,-1,-5),2*(1-phase),mix(GOLD,'ce5331',phase))

def breath(t,p,q,on,off):
    if not on<t<off+.42:return
    # Intervalo finito entre abrir as mandíbulas, alcançar o escudo e o último rastro.
    front=clamp((t-on)/.42)
    back=clamp((t-off)/.42)
    def loc(z):return offset(lerps(p,q,z),-6*sin(pi*z),12*sin(pi*z))
    f=span(t,on,on+.13,off,off+.42)
    for j,c in enumerate(('b72715','fc430f','ffad0f','fffac0')):
        v=[lerp(back,front,i/23) for i in range(24)]
        pts=[offset(loc(z),z*5*sin(18*z-t*23),z*2*cos(28*z-t*19)) for z in v]
        band(pts,[f*(.36+z*2.35)*(21-j*5.25)*(1+.17*sin(37*z-t*30+j)) for z in v],c)
    for i,j,m,w,b,e in seeds(166,58):
        z=(i+t*(1.9+w*1.1))%1
        if z>front or z<back:continue
        xy=offset(loc(z),(j-.5)*(12+68*z),(m-.5)*(8+56*z))
        spark(xy,offset(xy,-8-19*z,13*z),(1+w*9)*f,'fff18b' if j>.38 else 'ff6607')
    flare(loc(.52),112,'ff4307',.49*f)
    flare(p,56,'ff7a0e',f*.96)
    k=span(t,on+.27,on+.46,off+.32,off+.42)
    if k:
        for i in range(3):
            r=33+i*7+6*sin(20*t)
            crescent(q,r,-2.36,.74,k*6,white if i==0 else ICE,1.3,-.17)
        dot(q,12*k,white)
        flare(q,84,'ff6617',k*.60)
        for i,j,m,w,b,e in seeds(771,30):
            z=(i+t*(2+j*1.9))%1
            r=z*128*k
            a=tau*m
            xy=offset(rel(q,a,r),0,59*z*z)
            spark(xy,rel(xy,a+pi,16),k*3,'ffef85')
def rune(p,r,t,k):
    if k<.05:return
    flare(p,1.8*r,ICE,k*.75)
    for w in (-1,1):
        a=t*1.53*w
        stroke(regular(3,r*.89,a,*p),ICE,2*k,True)
        crescent(p,r*1.08,a,a+3.99,2.5*k,white)
        for h in range(5):
            pos=rel(p,a+h*tau/5,r*.84)
            dot(pos,3*k,white)
    for j in (r*.7,r):dot(p,j,ICE,1.52*k)
    star(*p,r*.79,white,t*2,6,.3)
    dot(p,r*.28,white)
def magic(t,p,q):
    k=span(t,10.48,11.67,12.76,13.55)
    if k<.01:return
    rune(p,(29+6*cos(9*t))*k,t,k)
    for j,b,i,d,e,f in seeds(91,36):
        f=1-(b+2*t)%1
        h=t*tau*.35+j*tau
        spark(rel(p,h,f*81),rel(p,h,f*93),3*k,ICE if d>.4 else white)
    v=span(t,11.83,12.12,12.56,13.13)
    if v<.01:return
    tip=lerps(p,q,ease(11.83,12.15,t))
    for j in range(3):
        bolt(p,tip,t*27+j*7,'1271ff' if j==0 else '34caff',13,(4-j*1.4)*v,12)
    star(*tip,46*v,white,t,8,.37)
    flare(tip,98,'22dcff',.76*v)
    crescent(tip,28+54*v,t*14,t*14+4,v*6,'99ffff')
    for j,b,i,d,e,f in seeds(78,36):
        f=(b+1.4*t)%1
        spark(rel(tip,j*tau,f*109*v),rel(tip,j*tau,f*151*v),3*v,'cbfafa')


def flights(t,u):
    phase=t*1.72
    fight=5.28<t<14.76
    if t<5.28:
        x=-87+125*t
        y=114-31*sin(t*.99)+13*sin(3*t)
        k=.25+.06*sin(t*1.35)+.052*t
        a=.16*cos(1.47*t)
    elif fight:
        x,y,k,a=px(t,[(5.28,586,134,.56,.11),(6.1,397,128,.67,.06),(6.81,334,114,.73,-.17),
                       (7.59,322,87,.79,-.08),(8.27,339,110,.86,-.11),(9.19,309,94,.76,-.28),
                       (9.94,349,102,.72,-.06),(10.63,319,126,.64,.06),(11.42,315,127,.77,-.13),
                       (12.07,312,124,.74,-.13),(12.48,340,104,.82,.22),(12.86,368,103,.71,.37),
                       (13.47,439,74,.62,.43),(14.76,611,-50,.41,.69)])
    else:
        x,y,k,a=(480-(t-14.76)*190,95-25*cos(t*4),.15+.09*sin(t),.13*cos(t*4))
    if x<-110 or x>580:return None
    y+=5.5*sin(phase*tau)
    n=int(phase*6)%6
    zm=span(t,6.51,6.93,9.34,9.77)
    if 6.47<t<6.87 or 9.40<t<9.83 or 11.55<t<12.42:n=6
    if 6.87<=t<=9.40:n=7
    if 12.42<=t<=13.02:n=8
    if zm>0:
        a+=.07*sin(8*t)*zm
        x+=(7+9*cos(9*t))*zm
        k*=1-.15*zm
    x+=27*span(t,9.89,10.64,12.33,12.86)
    pos=x,y
    glow=span(t,12.05,12.21,12.51,12.88)
    q=cels('draco',n,pos,k,a,-1 if t>5.28 else 1,(ICE,.28*glow) if glow else None)
    if 6.52<t<9.63:
        flare(q,53,EMBER,span(t,6.52,6.93,9.23,9.63))
        flare(offset(q,24,-15),17,GOLD,.74)
    return q
def watch(t):
    t%=DUR
    u=tau*t/DUR
    shadow=span(t,4.99,6.97,12.89,15.28)
    skyway(t,u,shadow)
    q=flights(t,u)
    rock(t,u)
    stand=span(t,1.94,2.77,15.53,16.56)
    s=int(t*5)%4
    idx=(0,1,2,1)[s]
    if t<2.17 or t>=16.3:idx=6
    elif t<2.68 or 15.8<t:idx=7
    elif 5.68<t<6.08:idx=3
    elif 6.08<=t<=9.92:idx=5
    elif 9.92<t<=10.28:idx=3
    elif 10.28<t<=11.13 or 13.36<t<=13.83:idx=4
    elif 11.13<t<=13.36:idx=8
    elif 13.83<t<=14.05:idx=3
    # Movimento de respiração sobre o mesmo ponto de apoio.
    x=145+4*cos(2*u)-12*shadow
    k=.424+.027*stand+.038*shadow+.004*sin(7*u)
    a=.016*sin(5*u)-.015*stand
    g=span(t,7.17,7.47,9.33,9.71)
    w=span(t,10.48,11.38,12.56,13.69)
    shade=(EMBER,.145*g) if g>0 else (ICE,.15*w) if w>0 else None
    p=cels('sentinela',idx,(x,305),k,a,1,shade)
    if idx==5:
        r=span(t,6.15,6.96,9.33,9.86)
        crescent(p,30+9*r,-2.17,.54,4*r,ICE,1.15,.22)
        flare(p,56,ICE,.69*r)
    if q is not None:
        breath(t,q,p,6.93,8.94)
        magic(t,p,q)
    if idx in (4,8):
        flare(p,58,ICE,.74)
        star(*p,11+5*sin(14*t),white,t)
    for j,b,i,d,e,f in seeds(97,64):
        v=(j+t*(1+int(e*2))/DUR)%1
        z=(b+u/tau*(2+int(f*2)))%1
        q=(450*v-25,441*(1-z)-21+13*cos(3*u+d*10))
        if distance(q,(202,178))<116:continue
        spark(q,offset(q,5*d,-5*d),.52+1.77*i,'ffe286' if d>.43 else 'ffaa41')
        if i>.93:flare(q,12,GOLD,.53)
    shake(t,1.3*g+3*bump(t,12.02,12.2,12.77))
    return finish(.16,173,.022)
if __name__=='__main__':
    run_scene(watch,'arena_vigia',DUR,7.84,[0,1.84,2.5,3.2,4.15,5.91,6.71,7.13,7.84,9.21,10.8,11.44,12.25,12.93,15.85,17.4])

