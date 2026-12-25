"""Neon 77 · corrida de rua por projeção em perspectiva. Carrocerias e pista em metros."""
from palco import *
DUR=16
LOOP=672.
F=237.
RIM='1edffb'
RED='ff1660'
INK='090719'
GOLD='ffab13'
def track(s):
    v=s*tau/LOOP
    return 17*sin(2*v)+6.8*sin(4*v-.31)+11*cos(v)
def slope(s):
    v=s*tau/LOOP
    return (34*cos(2*v)+27.2*cos(4*v-.31)-11*sin(v))*tau/LOOP
def grade(s):return 1.37*cos(tau*3*s/LOOP)+.45*sin(tau*6*s/LOOP)
class Road:
    def __init__(self,t):
        self.t=t
        self.s=t*LOOP/DUR
        self.u=tau*t/DUR
        self.lat=2.1*sin(3*self.u+.36)+.58*sin(5*self.u-1.42)
        self.eye=2.16+.15*cos(3*self.u)+.21*cos(self.u)
        self.base=track(self.s)
        self.g=grade(self.s)
        self.dy=(grade(self.s+2)-self.g)/2
        self.yaw=slope(self.s)
        self.curve=clamp((slope(self.s+26)-self.yaw)*1.57,-1,1)
        self.turn=self.curve*.135
        self.h=155+3*sin(self.u*4)+.48*sin(t*16*tau)
        self.zp=3.56+.43*cos(self.u*3)+.21*sin(self.u*2)
        self.diff=.28*sin(self.u*5)-.20*cos(self.u*2)
    @memo(1024)
    def xz(self,z):
        x=track(self.s+z)-self.base-self.lat-(self.yaw+self.turn)*z
        y=grade(self.s+z)-self.g-self.dy*z
        return x,y,F/max(.2,z)
    def p(self,x,y,z):
        xx,yy,m=self.xz(z)
        return (200+(x+xx)*m,self.h+(self.eye-yy-y)*m)
    def world(self,x,y,z):
        return 200+x*F/z,self.h+(self.eye-y)*F/z
    def skyline(self):
        src=asset('metropole')
        size=466
        cx=235-self.yaw*109
        canvas(surface(src,cx,self.h+26,size,0,(.5,.716)))
        for i,k in enumerate([1.,1.4]):
            for j in range(41):
                x=(j*26-(self.yaw+self.turn)*278*k+182*i)%1066-313
                if x<-55 or x>465:continue
                h=8+34*(.5+.5*sin(j*137+i*34))**2.5
                top=self.h+24-h/k
                if abs(x-200)<89:top+=h*.47
                c='2a1c56' if i==0 else '101238'
                w=18+16*sin(47*j+31*i)**2
                box(x,top,x+w,self.h+32,c)
                col0=RIM if (j+i)%2==0 else 'fe3274'
                line((x,top),(x+w,top),col0,.8)
                for n in range(4):
                    if h>25:
                        line((x+3,top+6+4*n),(x+w-5,top+6+4*n),'7653cc',.72)
                if j%3==0:
                    line((x+5,top),(x+5,top-9),c,1)
                    dot((x+5,top-9),1,RED)
        flare((200,self.h-4),202,'2a5ad7',.47,56)
    def pavement(self):
        p=self.p
        # Faixas de asfalto, acostamento e barras de luz com profundidade contínua.
        box(-6,self.h+17,414,430,'140e27')
        z0=self.s%2
        for n in range(89,0,-1):
            z=n*2-z0
            far=z+2.;z=max(.92,z)
            h=int((self.s+z+.1)/2)
            v=clamp(7/z)
            def slab(l,r,y,c,b=0):
                poly([p(l,y,z),p(r,y,z),p(r,y,far+b),p(l,y,far+b)],c)
            slab(-8,8,0,mix('39306b','151432' if (h%3) else '171635',v**.67))
            for s in (-1,1):
                c=RIM if s<0 else 'ff237c'
                slab(4.95*s,5.75*s,.001,mix(c,'2c1053',.57 if h%2 else .75))
                slab(4.70*s,4.87*s,.002,'b5eeff' if s==-1 else 'ff9bcf')
                slab(3.92*s,4.73*s,.002,'283a6b' if s<0 else '4e245b')
                if h%4==0:
                    slab(1.69*s,1.81*s,.01,'e8e2fe',.83)
                elif h%4==2:
                    slab(1.70*s,1.74*s,.01,'606596')
                for i in range(2):
                    slab(s*(3.25+.32*i),s*(3.32+.32*i),.01,'1b1b42')
                z2=5.81*s
                poly([p(z2,0,z),p(z2,.77,z),p(z2,.77,far),p(z2,0,far)],'100d2b')
                for y,col0,size in ((.77,'8194c9',.09),(.67,c,.10),(.33,'512d73',.09),(.16,c,.12)):
                    line(p(z2,y,z),p(z2,y,far),col0,max(.55,size*F/z))
                if h%2:
                    line(p(z2,.06,z),p(z2,.76,z),'130c2a',.19*F/z)
                if h%3==2:
                    line(p(z2,.45,z),p(z2,.53,z),white,.22*F/z)
        # Rastros de reflexo no piso úmido.
        for x,y,z,d,h,i in seeds(79,180):
            depth=3+(64*x-self.s)%56
            side=1 if y>.5 else -1
            q=p(side*(2.3+2.35*d),.01,depth)
            tip=p(side*(2.3+2.35*d),.01,depth+1+h*5)
            if -20<q[0]<424 and 164<q[1]<458:
                spark(q,tip,.6+1.6*i,mix(RIM if side==-1 else 'ff198b','2b1f57',.4+.55*z))
    def props(self):
        p=self.p
        for j in range(14,-1,-1):
            z=(12.-self.s%12)+j*12
            if z<1.6:continue
            i=int((self.s+z+.1)/12)%56
            for s in (-1,1):
                c=RIM if s<0 else 'ff2a87'
                q=p(s*6.28,0,z)
                if q[0]<-160 or q[0]>560:continue
                def stripe(x,y,X,Y,col,w):line(p(x*s,y,z),p(X*s,Y,z),col,max(.68,w*F/z))
                if i%4==0:
                    stripe(6.26,0,6.26,5.0,INK,.7)
                    stripe(6.26,4.79,4.49,6.29,INK,.74)
                    stripe(4.49,6.29,0,6.29,INK,.8)
                    stripe(6,.69,6,4.78,c,.135)
                    stripe(6,4.78,4.32,6.06,c,.15)
                    stripe(4.32,6.06,.08,6.06,c,.11)
                    stripe(4.32,6.06,2.1,6.06,white,.069)
                    for k in range(3):
                        x=1.4+k*.45
                        stripe(x,6.05,x-.24,6.34,'fff484',.15)
                        stripe(x-.24,6.34,x,6.52,'fff484',.15)
                else:
                    stripe(6.45,.54,6.45,5.4,'080b23',.19)
                    stripe(6.45,5.33,4.94,5.81,INK,.22)
                    stripe(6.45,5.21,4.94,5.7,white,.09)
                    flare(p(s*5.45,5.6,z),max(5,2.6*F/z),c,.87)
                    if i%3==0 or abs(self.curve)>.42:
                        poly([p(s*x,y,z) for x,y in [(5.9,1.2),(8.6,1.2),(8.6,3.8),(5.9,3.8)]],INK)
                        for m in range(3):
                            x=6.9+.49*m
                            off=.56 if self.curve*s<0 else -.56
                            stripe(x,1.55,x+off,2.51,c,.23)
                            stripe(x+off,2.51,x,3.41,c,.23)
                flare(p(s*6,.59,z),max(4,F/z*2.35),c,.6,8)
    def clear(self):self.xz.cache_clear()

class Car:
    def __init__(self,rd,lane,z,drift,body='ef082b',accent='ff1c0d',boost=0,hero=False):
        self.rd=rd;self.z=z;self.body=body;self.accent=accent;self.boost=boost
        self.hero=hero
        x,y,m=rd.xz(z)
        self.x=lane+x;self.y=y
        self.yaw=drift+slope(rd.s+z)-rd.yaw-rd.turn
        self.lean=-.045*drift
        self.m=m
        self.cyan=RIM if hero else 'ff39dc'
        self.c=cos(self.yaw);self.s=sin(self.yaw)
    def p(self,x,y,z):
        return self.rd.world(self.x+x*self.c+z*self.s,self.y+y-x*self.lean,self.z+z*self.c-x*self.s)
    def patch(self,points,color,edge=None,w=.016):
        pts=[self.p(*p) for p in points]
        poly(pts,color)
        if edge:stroke(pts,edge,max(.48,self.m*w),True)
    def trim(self,points,c,w):
        stroke([self.p(*p) for p in points],c,max(.5,w*self.m))
    def paint(self):
        c=self.body;g=self.m;P=self.p
        center=P(0,.3,1)
        if center[0]<-g*2.5-40 or center[0]>440+g*2.5:return
        R=mix(c,'ffffff',.22);D=fade(c,.48)
        front=mix(c,'fba2c3',.26)
        k=1 if self.x-self.z*self.s<0 else -1
        self.patch([(-1.14,.005,-.45),(1.14,.005,-.45),(1.08,.005,3.86),(-1.08,.005,3.86)],'07071c')
        flare(P(0,0,.5),1.85*g,self.cyan,.64,.44*g)
        for s in [-k,k]:
            for z in [2.77,.5]:
                self.patch([(s*x,y,z+dz) for x,y,dz in [(.72,0,-.29),(1.08,0,-.30),(1.1,.64,-.24),(.69,.64,-.28)]],'070612')
                self.patch([(1.09*s,y,z+dz) for y,dz in [(0,-.29),(.34,-.42),(.63,-.25),(.71,0),(.62,.31),(.28,.42),(0,.2)]],'100d22','070612')
            side=lambda coords,color,edge=None:self.patch([(s*x,y,z)for x,y,z in coords],color,edge)
            trim=lambda coords,color,w:self.trim([(s*x,y,z)for x,y,z in coords],color,w)
            side([(1.07,.23,.04),(1.04,.24,3.23),(.86,.61,3.68),(.84,.80,2.28),(.98,.89,.76),(1.07,.71,.18)],D,INK)
            side([(1.055,.33,.79),(.96,.43,2.58),(.96,.69,2.65),(1.04,.61,.8)],fade(c,.86))
            trim([(1.04,.26,0),(1,.26,3.41)],self.cyan,.042)
            side([(.57,1.18,1.2),(.56,1.17,2.21),(.90,.73,3.09),(.86,.8,1.01)],'12182c',c)
            trim([(.6,1.14,1.51),(.77,.84,2.51),(.86,.74,2.8)],'454c7f',.035)
            side([(.84,.76,2.21),(1.17,.77,2.33),(1.14,.9,2.31),(.95,.94,2.33)],c,INK)
            trim([(.94,.91,2.30),(1.12,.87,2.29)],white,.02)
        # Teto, vidro traseiro, vincos e capô do motor.
        self.patch([(-.63,1.2,1.18),(-.54,1.23,2.32),(.54,1.23,2.32),(.63,1.2,1.18)],front,INK)
        self.patch([(-.48,1.23,1.29),(-.42,1.25,2.26),(.42,1.25,2.26),(.48,1.23,1.29)],'151332')
        self.patch([(-.63,1.2,1.26),(.63,1.2,1.26),(.85,.84,.35),(-.85,.84,.35)],'0d1021',INK)
        self.trim([(-.72,1.04,.87),(-.61,1.17,1.22),(.61,1.17,1.22),(.72,1.04,.87)],'6073c1',.02)
        for i in range(4):
            w=.75-.036*i
            self.trim([(-w,.89+i*.067,.5+.16*i),(w,.89+i*.067,.5+.16*i)],'343852',.04)
        for s in (-1,1):
            self.patch([(s*x,y,z) for x,y,z in [(.53,1.19,1.21),(.68,1.2,1.27),(.96,.83,.5),(1.06,.78,0),(.60,.78,.027)]],c,INK)
            self.trim([(s*.64,1.17,1.18),(s*.9,.84,.43),(s*1.04,.78,0)],RIM if s<0 else 'ffacc8',.029)
        self.patch([(-1.066,.75,0),(-.92,.88,.4),(.92,.88,.4),(1.066,.75,0),(1.02,.58,-.06),(-1.02,.58,-.06)],c,INK)
        self.patch([(-1.07,.7,0),(1.07,.7,0),(.99,.16,-.02),(.69,.12,-.06),(-.69,.12,-.06),(-.99,.16,-.02)],D,INK)
        self.patch([(-.98,.56,-.02),(.98,.56,-.02),(.87,.19,-.08),(-.87,.19,-.08)],'0c0b21',INK)
        self.patch([(-.63,.19,-.11),(-.46,.44,-.11),(.46,.44,-.11),(.63,.19,-.11)],'1b1933','ff3c45')
        self.trim([(-.96,.21,-.055),(-.6,.12,-.1),(.6,.12,-.1),(.96,.21,-.055)],'08091b',.09)
        for j in range(-2,3):
            x=.14*j
            self.trim([(x,.35,-.1),(x,.16,-.16)],'020417',.052)
        self.patch([(-1.062,.76,-.028),(1.062,.76,-.028),(.89,.51,-.076),(-.89,.51,-.076)],'130e23',INK)
        for s in (-1,1):
            self.trim([(s*.13,.617,-.08),(s*.64,.637,-.08),(s*.98,.71,-.07),(s*.82,.56,-.078),(s*.53,.57,-.08)],self.accent,.071)
            self.trim([(s*.14,.616,-.081),(s*.63,.65,-.081),(s*.98,.713,-.072)],'fff4c4',.025)
            for i in range(3):
                x=s*(.87-.082*i)
                self.trim([(x,.62,-.09),(x+.052*s,.678,-.09)],'fffce6',.018)
            flare(P(s*.73,.645,-.085),.77*g,self.accent,.79,.24*g)
            line(P(s*1.02,.52,-.03),P(s*.98,.27,-.11),c,.089*g)
            self.trim([(s*.74,.9,.09),(s*.67,1.03,.22)],INK,.077)
        # Lâmina aerodinâmica de carbono.
        self.patch([(-1.1,1.077,.08),(1.1,1.077,.08),(1.056,1.043,.38),(-1.056,1.043,.38)],'211b40',INK)
        self.trim([(-1.1,1.089,.06),(0,1.04,.05),(1.1,1.089,.06)],INK,.055)
        self.trim([(-1.10,1.098,.07),(-.11,1.064,.07)],'4ba9e5',.019)
        for s in (-1,1):
            self.trim([(s*1.11,1.00,.04),(s*1.10,1.147,.083)],c,.052)
            q=P(.688*s,.332,-.11)
            ellipse(*q,.14*g,.09*g,'7b79a2')
            ellipse(*q,.116*g,.069*g,'040415')
            glow=.17+.83*self.boost
            ellipse(*q,.085*g,.044*g,mix('78285f','c8fafe',glow))
            if self.boost>.1:
                b=self.boost*(1+.1*sin(self.rd.u*196+s))
                ray=(q[0]+(.20*s-self.s)*g*b,q[1]+1.036*g*b)
                for j,color in enumerate(('2954ff',RIM,'ecfcfd')):
                    taper(q,lerps(q,ray,1-j*.24),g*(.28-j*.08),color)
                flare(q,.76*g,RIM,b)
            flare(P(.79*s,0,-.31),.44*g,self.accent,.5,.92*g)
        if self.hero:
            p=P(0,.604,-.13)
            poly(trans([(0,-.05),(.083,.012),(0,.059),(-.083,.012)],*p,0,g),'ffe3b4')


def night(t):
    t%=DUR
    rd=Road(t)
    u=rd.u
    rd.skyline()
    rd.pavement()
    rd.props()
    boost=clamp(span(t,2.1,2.31,3.8,4.27)+span(t,7.36,7.54,8.52,8.94)+span(t,12.46,12.62,14.18,14.66))
    drift=rd.curve*.63-.08*cos(4*u)
    lane=rd.lat+rd.diff-.54*drift
    rd.zp+=.38*boost
    hero=Car(rd,lane,rd.zp,drift,boost=boost,hero=True)
    rivals=[hero]
    for i,(c,b) in enumerate([('fec819','ff433a'),('16eaea','ff28c1'),('6a23ff','fd3050')]):
        a=u+i*tau/3-.22
        z=13+17*cos(a)
        side=1 if i%2 else -1
        if z<.64:continue
        # Cada ultrapassagem aproveita a faixa livre. A separação lateral aumenta perto da câmera.
        x=side*2.88+1.01*sin(a*2)
        if z<13:
            other=-1 if sin(a)>0 else 1
            x=lerp(x,clamp(lane+3.38*other,-4.18,4.18),ease(13,8.35,z))
        rivals.append(Car(rd,x,z,cos(a)*.16,c,b,.43*ease(.35,1,-sin(a))))
    for car in sorted(rivals,key=lambda h:h.z,reverse=True):car.paint()
    smoke=ease(.13,.41,abs(drift))
    if smoke>.02:
        prev=art.im
        canvas('000000')
        for i,k,a,b,l,d in seeds(829,40):
            v=(i+t*(3+int(2*k)))%1
            sign=1 if l>.5 else -1
            p=hero.p(1*sign,.14,.08)
            pos=offset(p,sign*v*(71+b*81)-114*drift*v,44*v+37*(k-.5))
            r=smoke*(3+23*v)
            ellipse(*pos,r*1.7,r,fade(mix('635fa6','ccd9ff',a),1-v*.85))
            if a>.69:spark(pos,offset(pos,33*sign,22),1.6,GOLD)
        fog=cv.GaussianBlur(cv.resize(art.im,(110,110)),(0,0),2.56)
        art.im=cv.addWeighted(prev,1,cv.resize(fog,(W,W)),.52,0)
    if boost>.01:
        streaks(t,(200,154),RIM if t<7 else 'ff74c7',int(62*boost),126,6,2.33)
        flare((200,361),173,'0937ff',boost*.29,86)
    for i,k,a,b,l,d in seeds(132,83):
        p=((i*435+t*435/16)%435-17,(k*442+t*442*(3+int(2*b))/16)%442-21)
        if distance(p,(200,212))<108:continue
        spark(p,offset(p,(p[0]-200)*.085,5+17*d),.26+.73*b,'756ac6' if l<.6 else 'a2bbef')
    roll=-rd.curve*.108
    if abs(roll)>.0001:art.im=surface(art.im,200,200,401,roll)
    rd.clear()
    return finish(.43,150)
if __name__=='__main__':
    run_scene(night,'arena_neon',DUR,3.43,[0,.86,1.8,2.5,3.43,4.87,5.91,6.98,7.83,8.56,9.78,10.6,11.46,12.92,13.76,15.56])

