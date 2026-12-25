"""Duelo do Eclipse · roteiro de combate aéreo com animação de células e efeitos em primeira camada."""
from roteiro_luta import *

def stone(p,r,a,lit=False):
    pts=trans([(-.9,-.6),(.18,-.89),(.97,-.38),(.65,.78),(-.32,1),(-1,.11)],*p,a,r)
    shape(pts,'372439','25162e',min(1.7,r/4))
    poly([pts[0],pts[1],pts[2],p,pts[5]],'ffa06a' if lit else 'b75a46')
    poly([p,pts[2],pts[3]],'834342')
    line(pts[0],pts[1],'ffcf7e',max(.45,r*.16))

def cliff(t):
    k=span(t,6.32,7.40,8.0,8.68)
    if k<=.01:return
    top=310+124*(1-k)
    pts=[(0,32),(74,16),(111,18),(157,3),(191,7),(203,-1),(239,3),(283,-11),(294,-6),(308,-11),(402,11),(402,119),(-2,119)]
    shape(trans(pts,0,top),'85424b','321e42',2)
    for x,z,w,h,m,o in seeds(73,24):
        x=x*400
        v=top+17+z*48
        shape(trans([(-29,21),(-12,-7),(7,-11),(23,3),(32,34)],x,v,-.11,w+1),'543046','442038',1)
        poly(trans([(-29,21),(-12,-7),(7,-11),(23,3),(3,-5)],x,v,-.11,w+1),'df7961')
    band(trans(pts[:-2],0,top),[5+4*sin(i) for i in range(len(pts)-2)],'ffad6e')
    if t<7.5:return
    f=t-7.5
    for x,z,w,h,m,o in seeds(93,20):
        d=(x-.5)*430*f
        v=top+30*f-w*145*f+97*f*f
        r=(16+26*m)*sin(pi*clamp(1.17*f-z*.32))
        if r>2:
            disc(221+d,v,r,'c67158')
            disc(221+d+2,v-r*.18,r*.91,'fca16a')
            crescent((221+d+2,v-r*.18),.91*r,-pi,-.30,4,'ffdea0')
    for x,y,z,v,m,n in seeds(724,28):
        a=pi*(x-1)
        p=rel((204,top),a,(150+220*v)*f)
        if p[1]+f*f*320<top:stone(offset(p,0,f*f*320),2.5+z*8,15*f+x*22)

def heaven(t,u,k,wind):
    # Órbita da câmera em torno do desfiladeiro. As montanhas têm paralaxe curta.
    x=200+12*sin(2*u)-15*bump(t,3.8,5.6,6.7)+17*bump(t,6.2,8.4,9.5)
    y=200+8*sin(3*u)+37*bump(t,4.6,5.6,6.6)-32*bump(t,6.2,7.5,8.7)
    size=442+46*bump(t,.85,2.7,5.3)+65*bump(t,4.2,5.8,6.8)+34*span(t,6.3,7,8,8.5)+46*k
    canvas(surface(asset('abismo'),x,y,size,.039*sin(u*4)-.085*bump(t,4.4,5.5,6.6)+.14*bump(t,7.7,8.98,9.8)))
    wash('1b123f',k*.72)
    # Poeira iluminada pelo crepúsculo e pedras soltas.
    for a,b,c,d,e,f in seeds(712,62):
        v=(a-cos(u)*.06+u/tau*(1+int(d*3)))%1
        p=(442*v-21,b*400+sin(2*u+32*e)*18)
        if abs(p[0]-200)<140 and abs(p[1]-180)<90:continue
        spark(p,offset(p,4+c*7+wind*39,-2-c*3),.8+1.5*d,'ffeaab' if f>.3 else 'ffa75b')
    for a,b,c,d,e,f in seeds(713,12):
        p=(a*460-30+20*sin(u*3+e*16),(b*500-500*(u/tau)*(1+int(2*f))-k*98)%500-50)
        if distance(p,(200,190))>135:stone(p,2+c*6,u*(1+int(d*4))+a*5,k>.2)
    cliff(t)
    if wind>.12:streaks(t,(200,201),'ffdbb2' if k<.35 else 'a06581',int(wind*63),116,18,speed=1.41)
    if k>.05:
        flare((50,180),162,'009bff',.47*k)
        flare((350,180),162,'ff3922',.47*k)

def aura(g,t,k):
    if k<=.02:return
    x,y=g.xy
    L=g.h/170
    r=L*(37+27*k);base=y+78*L
    phase=t*17+g.who*2
    flare(g.xy,r*2,g.color,.39*k,1.9*r)
    # Línguas ascendentes sempre mudam de comprimento. Os dois contornos correm em fases distintas.
    for layer,c in enumerate((g.color,g.light)):
        pts=[]
        for i in range(75):
            a=tau*i/75
            f=max(0,-sin(a))
            vr=1+.034*sin(phase*1.6+i*2)+.052*sin(i*3+phase)
            z=((.3+.7*abs(sin(i+phase/4))) if i%3==0 else .03)*k
            dx=r*cos(a)*(vr-.13*layer+z*.3)
            dy=(vr-.12*layer)*sin(a)*(r*1.44)-z*r*(f*.98+.3)
            pts.append((x+dx,y+dy))
        if k>.47:
            shape(pts,c,g.dark if layer==0 else g.color,1.6)
        elif not layer:
            for j in (0,25,51):stroke(pts[j:j+int(k*38)],c,3*k)
    for a,b,c,d,e,f in seeds(714+g.who,21):
        v=(b+t*(1.9+d))%1
        p=(x+(a-.5)*r*2.7,base-v*(178+32*L))
        tail=offset(p,(a-.5)*15,-(15+35*c)*k)
        spark(p,tail,(.4+3.1*e)*k,white if a>.56 else g.light)
    if k>.48:
        for i in (-1,1):
            pt=(x+r*i*.75,y-75+sin(phase)*17)
            bolt(pt,offset(pt,i*8,142),phase*1.5+i,g.color,8,1.3,9)
        ellipse(x,y+64*L,r*1.26,r*.23,white,1.4,-.14*g.facing,30+phase*29%360,161+phase*29%360)

def trail(g,t):
    # Rastro só no movimento. A pose passada acompanha a trajetória real.
    a=cast(max(t-.105,0))[g.who]
    v=distance(a.xy,g.xy)
    if v<13 and g.pose not in (2,19):return
    if g.facing!=a.facing:return
    back=angle(g.xy,a.xy)
    if v<9:back=(pi if g.facing==1 else 0)+g.a
    L=min(150,25+v*1.7)
    for j in range(10):
        p=rel(g.xy,back+pi/2,g.h*(.5-j/10)*.45)
        taper(p,rel(p,back,L*(.8+.21*sin(j*91+26*t))),8+3*sin(j*57),g.light if j%3==1 else g.color)
    if v>24:a.body(.34,(g.color,.72))
    flare(g.xy,65,g.color,.47)

def strike(t,p,w,k,shade=None):
    if not -.018<t<.42:return
    z=clamp(t/.42)
    a=tau*z
    c=shade or ('55faff' if not w else 'ffac41')
    r=k*(12+92*z**.7)
    if z<.84:
        crescent(p,r,.4+a*.47,pi+1.1+a*.47,6.2*(1-z),white,.77,-.7)
        crescent(p,r*1.13,3.8-a*.4,5.7-a*.4,3*(1-z),c,.86,.3)
    v=1-ease(.03,.43,z)
    if v>0:
        flare(p,70,'ffab35',v*k)
        star(*p,(37+z*35)*v*k,'ff9127',.49+a*.17,9,.42)
        star(*p,51*v*k,'fff979',.28-a*.16,7,.25)
        star(*p,39*v*k,white,.28-a*.16,7,.35)
        dot(p,10*v,white)
    for f,h,i,j,m,n in seeds(76+w,24):
        b=f*tau
        s=(16+z*(82+70*j))*k
        tip=offset(rel(p,b,s),0,29*z*z)
        q=rel(tip,b,-(1-z)*k*(32*i+5))
        spark(q,tip,(1-z)*(1.2+3.5*h)*k,c if i<.55 else 'fff7ae')
def slash(t,a,b,w,r,side):
    if abs(t)>.2:return
    j=clamp((t+.2)/.4)
    d=side*(j-.5)*2.1
    k=sin(j*pi)**.77
    crescent(a,r,b+d-side*1.28,b+d+side*.49,10*k,w)
    crescent(a,r+6,b+d-side*.95,b+d+side*.53,4*k,white)
    crescent(a,r-7,b+d-side*1.48,b+d,2*k,'fffca8')


def orb(p,g,t,r,charge=0):
    if r<.6:return
    dot(p,r*1.08,g.dark)
    dot(p,r,g.color)
    dot(p,r*.75,g.light)
    dot(p,r*.55,white)
    flare(p,3.5*r,g.color,.64)
    for h in range(3):
        a=h*tau/3+10*t*g.facing
        crescent(p,r*1.27,a,a+1.6,r*.18,white)
        if charge>.1:
            bolt(rel(p,a,r),rel(p,a+.93,r*(1.3+.38*charge)),32*t,g.color,5,1.1,r*.14)
    if charge>0:
        for i,j,z,h,m,n in seeds(917,15):
            phase=(z+t*(.92+1.5*m))%1
            r0=r+phase*65
            spark(rel(p,tau*i,r0+14),rel(p,tau*i,r0),2+2*j,g.light if i>.5 else white)

def volley(t,a,b):
    if not 9.5<=t<=11.80:return 0
    j=0
    for i,tm in enumerate([9.98,10.55,11.02]):
        if tm-.38<t<tm and b.pose==13:
            orb(b.hit,b,t,15*ramp(t,tm-.38,tm))
        if not tm<=t<tm+.70:continue
        P=cast(tm)[1].hit
        Q=cast(tm+.30)[0].hit if i<2 else (305,222)
        u=(t-tm)/.30
        if u<1 or i==2:
            p=lerps(P,Q,u)
            tail=lerps(P,Q,u-.47)
            for s,z in enumerate([13,9,5]):
                v=lerps(tail,p,.2*s)
                taper(p,v,z*2,(b.color,'ffb900','fffdab')[s])
            orb(p,b,t,13+2*sin(21*t))
        elif i<2:
            dt=t-tm-.30
            strike(dt,Q,1,.85,'ffbb37')
            j=max(j,1-clamp(dt/.18))
            if dt<.17:
                crescent(a.xy,63,2.4,4.76,j*10,'24e9ff')
                crescent(a.xy,72,2.8,4.91,j*5,white)
    return j
@memo(4)
def eye(which):
    src=asset('desafio')
    l,r=[(0,311),(316,624),(630,939),(945,1254)][which]
    return np.ascontiguousarray(src[l:r,::-1 if which>1 else 1])
def faceoff(t):
    k=span(t,11.78,12.01,13.33,13.56)
    s=ramp(t,11.78,13.56)
    rows=[]
    for who,tm in enumerate((12.41,12.78)):
        act=int(t>=tm)
        c=('05faff','ff4820')[who];d=1-2*who
        x=200+d*(40*s-10)
        y=200-d*(91+(1-k)*224)
        size=946+135*s+81*ease(tm,tm+.35,t)
        src=eye(who*2+act)
        canvas(surface(src,x,y,size,-.079,(.60 if not who else .392,.51)))
        if act:
            f=exp(-max(0,t-tm)*6)
            flare((x,y),115,c,.37+f,63)
            flare((x,y),260,c,f,11)
            spark((x-166,y+12),(x+186,y-14),f*5,white)
            if f>.23:star(x,y,f*34,white,t*2)
        for i,j,b,m,w,n in seeds(129+who,24):
            u=(t*1.7+i)%1
            p=(x+d*(590*u-290),y+(1 if j>.5 else -1)*(59+b*61))
            spark(p,offset(p,-d*(70+m*174),d*13),1+w*3,c if j>.5 else white)
        rows.append(art.im)
    return rows,k
def split(t,scene):
    (a,b),k=faceoff(t)
    h=200+8*sin((t-11.78)*3.9)
    def mask(s):
        return path([(0,0),(400,0),(400,s-29),(0,s+29)])
    ma=np.zeros((W,W),'uint8');mb=ma.copy()
    d=(1-k)*244
    cv.fillConvexPoly(ma,mask(h-d),255);cv.fillConvexPoly(mb,mask(h+d),255)
    art.im=scene
    cv.copyTo(a,ma,art.im);cv.copyTo(b,cv.bitwise_not(mb),art.im)
    for l,c in ((-1,'25fdff'),(1,'ff7e33')):
        q=h+l*d
        line((0,q+29),(400,q-29),'0b091b',6)
        line((0,q+29+l*3),(400,q-29+l*3),c,1.6)
    if k>.95:
        flare((200,h),235,'ffcd88',.55,13)
        p=((t-12.0)*440)%455
        star(p,h+29-.145*p,13,white,.1)

def stream(t,g,p,q,w):
    a=angle(p,q)
    d=distance(p,q)
    if d<3:return
    def pos(x,y=0):return rel(rel(p,a,d*x),a+pi*.5,y)
    for z,c in ((1.38,g.dark),(1.2,g.color),(.87,g.light),(.47,white)):
        points=[];widths=[]
        for i in range(26):
            f=i/25
            points.append(pos(f,1.6*sin(i*.36-t*44+g.who)*sin(f*pi)))
            widths.append(z*w*(.37+.65*f+.08*sin(i*1.74+t*30+z)))
        band(points,widths,c)
    for n in range(4):
        u=(t*2.7+n/4)%1
        radius=(.29+u*.44)*w
        ellipse(*pos(u),.4*radius,radius,white if n%2 else g.light,1.8,a,-111,101)
        p0=pos(u,(-1)**n*radius*.75)
        spark(p0,rel(p0,a+pi,50),2.6,white)
    bolt(pos(.05,w*.35),pos(1,w*.67),t*32,g.color,9,1.4,w*.16)
    flare(lerps(p,q,.5),1.1*d,g.color,.23,w*1.4)
def collision(t,a,b):
    k=span(t,15.92,16.3,19.1,19.28)
    full=ease(18.45,19.17,t)
    if k<=0:return
    f=t-16
    q=(202+20*sin(5.5*f)*k*(1-full),201+13*sin(4*f)*k*(1-full))
    v=clamp((t-15.935)/.22)
    for g in (a,b):
        if g.pose!=14:continue
        p=g.hit
        flare(p,83,g.color,.41)
        stream(t,g,p,lerps(p,q,v),(16+13*k+9*full+3*sin(f*19))*v)
        orb(p,g,t,10+2*sin(29*f))
    if v<.95:return
    r=7+(11+3*sin(f*16)+28*full)*k
    for j in range(3):
        s=(t*2.2+j/3)%1
        z=r+117*s
        c=(a.color,b.color,'fffde1')[j]
        crescent(q,z,t*3+j,t*3+j+4.4,6*(1-s),c,.44,1.41)
    for j in range(7):
        m=t*.60+j*2.97
        z=sin(t*12+j)*20+r+69
        if abs(sin(m))<.4:continue
        bolt(rel(q,m,r*.62),rel(q,m+.2,z),t*31+j,b.color if cos(m)>.05 else a.color,9,1.6,9)
    for j,l,m,n,o,u in seeds(319,32):
        h=(t*(2+j*1.6)+n)%1
        ray=(pi/2 if m>.5 else -pi/2)+2*(l-.5)
        z=r+177*h
        spark(rel(q,ray,z),rel(q,ray,z+42*(1-h)),1+4*o,'fff7c0' if u>.33 else 'ff9834')
    dot(q,r*1.1,'ff9746');dot(q,r,'ffeb92')
    star(*q,r*2.13,'ffd46f',f*3,11,.38)
    dot(q,r*.89,white);star(*q,r*1.73,white,f*3,11,.29)
    flare(q,106,'ffa252',.44)
    flare(q,24,'ffde79',.54,140)
def nova(t):
    z=t-19.115
    if not 0<=z<=1.53:return
    p=200,198
    f=clamp(z/.54)
    radius=25+320*f
    if f<1:
        for j,c in enumerate(('ffe19b','ff944b','fff5cf')):
            start=z*3+j*.93
            crescent(p,radius-j*7,start,start+5.9,17-4*j,c)
        if z<.31:
            dot(p,33+f*128,'fff7b2')
            star(*p,66+f*205,white,z*2,16,.47)
    flare(p,266,'ffbf6a',1.22*ease(.76,.15,z))
    wash('fff5c9',.83*bump(z,.01,.23,.49))
    for j,m,w,h,b,s in seeds(93,56):
        u=clamp(z/(.5+.91*w))
        if u==1:continue
        q=offset(rel(p,j*tau,40+(116+259*s)*u**.82),0,u*u*65)
        if h>.84:stone(q,(1-u)*(3+12*b)*ease(0,.15,u),j+z*13,True)
        else:spark(q,rel(q,tau*j+pi,30*(1-u)),4*(1-u),'ffefa8' if h>.34 else 'ff7c42')

def duel(t):
    t%=DUR
    u=t*tau/DUR
    charge=span(t,13.39,14.18,19.27,20.78)
    wind=clamp(sum(bump(t,*q) for q in [(.75,1.33,1.73),(3.3,3.63,3.99),(4.03,4.95,5.63),(5.63,6.1,6.5),(8.2,8.9,9.44),(11.3,11.88,12.5),(15.3,16.1,16.9),(18.34,19.18,19.78)]))
    heaven(t,u,charge,wind)
    rivals=cast(t)
    shake_amount=0
    for i,g in enumerate(rivals):
        k=clamp(span(t,13.49,13.98,14.48,14.93)+span(t,7.90,8.17,8.24,8.54)*i+span(t,15.43,16.06,19.16,19.48)*.38+bump(t,.44,1.0,1.39)*.47)
        aura(g,t,k)
        if .96<t<12 or 19.3<t<20.6:trail(g,t)
        for tm,contact,w,power in HITS:
            if w==i and tm in (3.59,4.47,4.93,6.07):
                d=-g.facing if tm!=6.07 else 1
                slash(t-tm,g.xy,angle(g.xy,contact),g.color,distance(g.xy,contact),d)
    if 8.71<t<9.20:
        line((20,280),(369,92),'ffe291',2)
        flare((200,195),173,'ffb045',.4,41)
    for g in rivals:
        highlight=span(t,19.09,19.29,19.54,19.89)*.54
        g.body(light=('fff199',highlight) if highlight else None)
        if g.pose==13 and 14.72<t<15.96:
            v=ramp(t,14.72,15.63)
            orb(g.hit,g,t,9+v*22+2*sin(t*19),v)
        if g.pose==12:
            for n in (-1,1):
                y=g.xy[1]+24*cos(t*13.4+n*2)
                bolt((g.xy[0]+n*21,y-20),(g.xy[0]+n*57,y+22),t*17,g.color,7,1.2,7)
    for tm,contact,w,power in HITS:
        z=t-tm
        if -.018<z<.42:
            strike(z,contact,w,power)
            shake_amount=max(shake_amount,4.4*power*ease(.21,0,z))
    shake_amount=max(shake_amount,volley(t,*rivals)*3,1.25*bump(t,13.72,14.31,14.64))
    collision(t,*rivals)
    nova(t)
    if 11.78<t<13.56:split(t,art.im)
    shake(t,shake_amount+span(t,16.08,16.35,19.21,19.78)*(1.43+3.45*bump(t,18.79,19.29,19.71)))
    return finish(.19,170)
if __name__=='__main__':
    run_scene(duel,'arena_duelo',DUR,17.4,[0,1.42,2.44,3.62,4.96,6.1,7.59,8.9,10.16,11.27,12.21,13.1,14.1,15.5,16.32,17.38,18.18,19.14,19.49,21.32])

