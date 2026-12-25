"""Estação Íon · voo orbital em primeira pessoa, passarelas e alvos robóticos."""
from palco import *
from aster import burst
DUR=16
TEAL='38feeb'
ORANGE='ff6321'
NAVY='091329'
INK='070b24'
AQUA='b4ffff'
RUBY='ff283b'
STAR='ffc349'
F=228
@memo(1)
def horizon():
    y,x=np.mgrid[0:400,0:400].astype('float32')
    d=np.hypot((x-336),(y-785))
    c=remap(d/671,'081b3b','0e4368','067da9','76e1ed','cefbff')
    out=bg('643171 311d61 0c1035 04041c',x=72,y=206,r=302)
    atmosphere=u8(np.exp(-np.abs(d-666)*.063)[:,:,None]*np.float32([40,134,254]))
    tex=np.random.default_rng(42).random((97,31),dtype='float32')
    clouds=cv.resize(tex,(400,400),interpolation=cv.INTER_CUBIC)
    land=cv.addWeighted(c,.62,remap(clouds**3,'14497e','0c3968','93dadd','ecffff'),.38,0)
    return cv.add(np.where((d<666)[:,:,None],land,out),atmosphere)
def skyspace(u,vanish,tilt):
    cx,cy=vanish
    canvas(surface(horizon(),cx+12*sin(u),cy+19*cos(2*u),455,-.21+.23*sin(u)))
    for i,b,d,k,f,e in seeds(79,192):
        p=(cx+(i-.5)*506,cy-235+b*187)
        dot(p,.19+.76*f,mix('5168c9','feffe8',e**2))
    q=(cx+113+18*sin(u),cy-78+14*cos(3*u))
    dot(q,48,'110e31')
    crescent(q,49,.16,3.8,11,'c4607d',1,-.38)
    crescent(q,50,.6,3.3,4,'ffb77a',1,-.38)
    flare(offset(q,-33,34),83,'ff8337',.47)
    for i in range(3):crescent(q,76-i*4,0,3.4,2.4,'9d4c86',.22,.44)
    # Balizas ao longe e luz da estrela.
    p=(cx-124,cy-47+11*sin(u))
    flare(p,156,'ff4f1d',.71);flare(p,112,'ffac21',.87,8)
    dot(p,14,'fff2af')
    star(*p,29,white,u,8,.35)
class Camera:
    def __init__(self,t):
        self.t=t
        u=t*tau/DUR;self.u=u
        self.xy=1.77*sin(u*3+.4)+.48*cos(u*8),.54*cos(4*u)-.31*sin(3*u)
        self.yaw=.23*cos(u*3-.32)+.078*sin(5*u)
        self.h=187+17*sin(u*2)+11*cos(5*u)
        self.roll=.057*sin(4*u)+.094*cos(u*3+.8)
        self.vanish=(200-self.yaw*F,self.h)
    def p(self,x,y,z):
        scale=F/max(.48,z)
        return self.vanish[0]+(x-self.xy[0])*scale,self.vanish[1]+(y-self.xy[1])*scale
    def hallway(self):
        skyspace(self.u,self.vanish,self.roll)
        # Passarela de lançamento. O comprimento do circuito é múltiplo exato dos painéis.
        for n in range(18,-2,-1):
            z=n*6+.01+(6-self.t*24%6)
            if z>=108 or z+6<.6:continue
            k=round((z+self.t*24)/6)%64
            zz=z+6
            p=self.p
            def tile(l,c,s=1):
                poly([p(s*x,y,z+q) for x,y,q in l],c)
            enclosed=k<8 or k>=55
            for side in (-1,1):
                tile([(0,3,0),(5,3,0),(5,3,6),(0,3,6)],'303e59' if k%2 else '2b334f',side)
                tile([(2,3,0),(2.47,3,0),(2.47,3,6),(2,3,6)],'0e1d35',side)
                tile([(2.17,3,0),(2.3,3,0),(2.3,3,6),(2.17,3,6)],TEAL if k%2 else '3689ab',side)
                tile([(3.2,3,0),(4.5,3,0),(4.18,3,5),(3.2,3,5)],'19253e',side)
                tile([(.16,3,0),(.21,3,0),(.21,3,6),(.16,3,6)],'18213f',side)
                tile([(.6,3,.6),(1.4,3,1.3),(1.4,3,3),(.6,3,2)],'566985',side)
                if k%3==0:
                    tile([(.02,3,3),(1.71,3,.67),(1.71,3,1.36),(.02,3,3.62)],STAR,side)
                line(p(0,3,z),p(5*side,3,z),NAVY,1.91)
                tile([(5,3,0),(6,2,0),(6,2,6),(5,3,6)],'132138',side)
                tile([(5.83,2.17,0),(5.93,2.07,0),(5.93,2.07,6),(5.83,2.17,6)],'ff7b32',side)
                if enclosed:
                    tile([(6,2,0),(6,-3,0),(6,-3,6),(6,2,6)],'1b2846',side)
                    tile([(6,1.6,.6),(6,-2.14,.6),(6,-2.14,5.6),(6,1.6,5.6)],'2e3b58' if k%2 else '364767',side)
                    tile([(6,-.6,.6),(6,-1.7,.6),(6,-1.7,5.4),(6,-.6,5.4)],'0d1532',side)
                    tile([(6,-1.4,1),(6,-1.51,1),(6,-1.51,5),(6,-1.4,5)],TEAL,side)
                    tile([(6,.4,0),(6,.26,0),(6,.26,6),(6,.4,6)],'ee6429',side)
                    tile([(6,-3,0),(4,-4.5,0),(4,-4.5,6),(6,-3,6)],'263954',side)
                    tile([(4,-4.5,0),(0,-4.5,0),(0,-4.5,6),(4,-4.5,6)],'101531',side)
                    tile([(1.62,-4.5,.4),(1.27,-4.5,.4),(1.27,-4.5,5),(1.62,-4.5,5)],AQUA,side)
                if z<.65:continue
                if (enclosed and k%2==0) or (not enclosed and k%5==0):
                    edges=[p(side*x,y,z) for x,y in [(5,3),(6,2),(6,-3),(4,-4.5),(0,-4.5)]]
                    m=F/z
                    stroke(edges,NAVY,max(1.7,.61*m));stroke(edges,'465372',max(1,.31*m))
                    line(edges[2],edges[3],TEAL,max(1,.135*m))
                    flare(edges[2],min(109,2.56*m),TEAL,.44)
                elif k%3==0:
                    # Módulos externos dos dois lados.
                    tile([(7,2.1,0),(7,-.6,0),(8.2,-1.9,0),(9.82,-1.9,0),(10.67,1.12,0),(9,3,0)],NAVY,side)
                    tile([(7.2,1.1,0),(7.2,-.55,0),(8.2,-1.51,0),(9.5,-1.51,0),(9.73,1.1,0)],'4a4b67',side)
                    line(p(side*7.5,-.51,z),p(side*9.37,-.51,z),ORANGE,max(1,.16*F/z))
    def bank(self):
        art.im=surface(art.im,200,200,402,self.roll)
def bot(p,t,r,level=0):
    # Duas asas estabilizadoras oscilam em sentidos opostos em torno da carcaça.
    k=r/40
    a=.34*sin(7*t+level)
    def plate(points,c,w=1.54):
        shape(trans(points,*p,a,k),c,NAVY,max(.5,k*w))
    for s in (-1,1):
        for h in (-1,1):
            d=h*5*cos(t*14)
            plate([(x*s,y*h)for x,y in [(9,13),(19,35+d),(42,23+d),(37,5),(32,13),(21,19)]],'ac3b31')
            plate([(x*s,y*h)for x,y in [(20,27+d),(42,23+d),(29,13),(24,17)]],'ffb250')
            plate([(x*s,y*h)for x,y in [(13,29+d),(38,37+d),(42,22+d),(21,31+d)]],'ffd583')
        plate([(s*17,-7),(s*36,-11),(s*48,1),(s*36,13),(s*17,9)],'f5672e')
        q=rel(p,a,33*k*s)
        dot(q,9*k,NAVY);dot(q,6*k,'4d668e');dot(q,3*k,AQUA)
        flare(q,19*k,'25bdff',.52)
    dot(p,26*k,INK)
    for i in range(7):
        shape(trans([(15,-6),(23,-13),(27,1),(22,7),(15,6)],*p,t*2+tau*i/7,k),'ea6242',INK,1)
    dot(p,17*k,'252e4d')
    dot(p,12*k,RUBY)
    dot(p,7*k,white)
    flare(p,41*k,'ff1515',.84,16*k)
    spark(offset(p,-41*k,0),offset(p,42*k,0),2.1*k,'ff602b')


TIMES=[1.29,2.38,3.54,4.35,5.49,6.37,7.44,8.36,9.25,10.33,11.02,11.68,12.41,12.97,13.43,14.01]
def moving(i,t):
    v=TIMES[i]-t
    p=((129,178),(271,158),(173,132),(248,191),(109,150),(261,133),(171,176),(270,181),(149,128))[i]
    side=(-1)**i
    return (p[0]+side*(102*sin(3.4*v)+44*sin(1.7*v)),p[1]-45*cos(i+v*4)+45*cos(i)-48*v)
def core(t):
    return 199+58*sin(3.9*(t-11)),145+24*cos(5.1*t)
def loc(i,t):
    if i<9:return moving(i,t)
    return core(min(t,TIMES[-1]))
def scene(t):
    c=Camera(t)
    c.hallway();c.bank()
    wash('080525',.15)
    return c.u
def lock(q,t,r,value,c):
    for j in range(4):
        a=t*3+tau*j/4
        step=.8*r
        line(rel(q,a,r+3),rel(q,a,step),c,1.3)
        crescent(q,r,a-.68,a+.45,2.4,c)
    if value>.76:
        for i in range(3):
            a=t*4+i*tau/3
            taper(rel(q,a,r+8),rel(q,a,r+2),6,white)
def reactor(p,r,t):
    k=r/70
    # Cinco placas giram em sentido contrário às travas do núcleo.
    for i in range(5):
        a=i*tau/5+t*1.52
        opening=1+.09*sin(t*12)
        def hull(points,c,w=1.55):shape(trans(points,*p,a,k*opening),c,NAVY,max(.7,w*k))
        hull([(32,2),(75,-19),(99,-16),(113,4),(86,12),(66,27),(44,18)],'562b43')
        hull([(37,0),(68,-18),(96,-15),(87,12),(66,16),(55,12)],'e35422')
        hull([(63,-14),(91,-12),(82,8),(63,9),(59,-1)],'ffae30')
        hull([(80,-14),(99,-14),(112,2),(101,6),(90,-2)],'ede6de')
        q=rel(p,a,74*k*opening)
        dot(q,9*k,NAVY)
        dot(q,6*k,'fc2227')
        dot(q,2.42*k,white)
        flare(q,r*.44,RUBY,.72)
    dot(p,r*.72,NAVY)
    for i in range(9):
        a=-t*2.6+i*tau/9
        shape(trans([(32,-8),(46,-16),(53,-5),(46,15),(35,11)],*p,a,k),'e9ede9',INK,2)
        line(rel(p,a,r*.54),rel(p,a,r*.64),ORANGE,2)
    dot(p,r*.46,'75355b')
    dot(p,r*.37,'280b26')
    dot(p,r*.28,RUBY);dot(p,r*.17,'ffffd8')
    flare(p,1.67*r,'ff291f',.75,r*.46)
    for j in range(3):
        crescent(p,r*1.33,t*4+j*tau/3,t*4+j*tau/3+1.63,2.6*k,ORANGE)
def blaster(t,u,target,beat,charge):
    p=237+9*sin(7*u)+11*beat+target[0]*.15,238+6*cos(24*u)+16*beat+target[1]*.08
    a=.207+.07*cos(9*u)+target[0]*.0017-.133*beat
    k=.151+.011*beat+.009*charge
    rendercel(asset('pulso'),p,k,a,1,(62,155))
    flare(p,55,TEAL,.78*charge+.24)
    g=offset(p,*rotated(327*k,184*k,a))
    flare(g,52,'02d2ff',.31+beat*.46+.61*charge)
    return p
def ion(t):
    t%=DUR
    u=scene(t)
    for i in range(9):
        dt=(t-TIMES[i]+8)%DUR-8
        p=moving(i,TIMES[i]+dt)
        if -1.68<dt<0:
            g=ease(-1.68,0,dt)
            r=(10+32*g)*ease(-1.68,-1.47,dt)
            if r<.9:continue
            bot(p,t,r,i)
            if dt>-.48:lock(p,t,r*1.38+31*abs(dt),g,TEAL)
            if -.79<dt<-.21:
                k=clamp((dt+.79)/.58)
                tip=lerps(moving(i,TIMES[i]-.79),((-47 if i%2 else 446),326 if i%3 else 16),k)
                taper(tip,p,8,RUBY)
                dot(tip,6+6*k,'ffedc4')
                flare(tip,58,RUBY,.93)
        elif dt>=0:burst(loc(i,TIMES[i]),dt,54,i+57)
    last=TIMES[-1]
    strength=span(t,9.54,10.56,13.84,last)
    if strength>0 and t>9.557:
        q=core(t);r=(70+8*sin(t*6))*(.075+.925*ease(9.54,10.41,t))
        reactor(q,r,t)
        lock(q,t,r*.55,1,TEAL)
        for i in range(8):
            age=t-10.31-i*.42
            if 0<age<.67:
                start=core(10.31+i*.42)
                end=rel(start,1.8+i*2.05,399)
                tip=lerps(start,end,ramp(age,0,.67))
                spark(lerps(start,tip,.45),tip,10,ORANGE)
                dot(tip,5+age*12,'fff4b1');flare(tip,45,'ff2710',.79)
    if last<=t<15.65:
        burst(core(last),t-last,120,31)
        for j in range(8):
            burst(rel(core(last),j*tau/8,68),t-last-.073*j,56,j+87,ORANGE if j%2 else TEAL)
        flare(core(last),166,STAR,ease(14.55,last,t))
    # O pulso disparado deve alcançar a joia no quadro do impacto.
    point=np.array([200+15*sin(3*u),183+12*cos(5*u)])
    power=0;kick=0;firing=None
    for i,ht in enumerate(TIMES):
        dt=t-ht
        if -.68<dt<.46:
            h=span(dt,-.68,-.19,.01,.46)
            point=lerps(point,loc(i,min(ht,t)),h)
            power=max(power,span(dt,-.45,-.18,-.05,.17))
            kick=max(kick,bump(dt,-.19,-.09,.22))
            if -.20<dt<.14:firing=i,dt
    shimmer=span(t,13.48,13.81,14.01,14.13)
    # Quatro pequenas miras prendem o olhar ao centro.
    for i in range(4):
        a=tau*i/4
        line(rel(point,a,7),rel(point,a,15),NAVY,3)
        line(rel(point,a,7),rel(point,a,15),white,1.3)
    dot(point,1.21,TEAL)
    q=blaster(t,u,offset(point,-200,-185),kick,power)
    if firing:
        j,dt=firing
        dest=loc(j,TIMES[j])
        v=ramp(dt,-.20,0)
        end=lerps(q,dest,v)
        start=lerps(q,dest,ramp(dt,-.095,.135))
        width=9+11*shimmer
        line(start,end,'037cff',width*1.3)
        line(start,end,TEAL,width)
        line(start,end,white,width*.43)
        flare(end,67,TEAL,.53)
        star(*q,(22+12*shimmer)*kick,white,4*t,7)
        if j>=9 and dt>-.018:burst(dest,dt,27,42+j)
    if shimmer:
        bolt(q,core(t),t*18,TEAL,12,2.87*shimmer,11)
        flare(q,96,TEAL,.72*shimmer)
    for i in (-1,1):
        a=(pi if i<0 else 0)
        crescent((200,200),185,a-.57,a+.57,3,TEAL)
        for j in range(10):
            h=a+(j-4.5)*.064
            line(polar(h,170),polar(h,179),white if j<9-kick*3 else ORANGE,2)
    shake(t,1.43*kick+4.1*bump(t,14.,14.16,14.52))
    return finish(.28,160)
if __name__=='__main__':
    run_scene(ion,'arena_ion',DUR,11.19,[0,1.2,2.22,3.35,4.26,5.24,6.44,7.02,8.23,9.42,10.16,11.19,12.42,13.86,14.26,15.72])

