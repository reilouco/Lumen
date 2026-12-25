"""Submerso · mergulho de reconhecimento e encontro no escuro."""
from palco import *
DUR=20
INK='040b1e'
CYAN='2dfdee'
YEL='ffb018'
AQUA='8ff7ff'
@memo(1)
def sea():
    picture=bg('239eb3 126888 083650 07192d 040921',x=148,y=-18,r=387).copy()
    tex=cv.resize(np.random.default_rng(77).normal(141,34,(20,20)).clip(0,255).astype('uint8'),(400,400),interpolation=cv.INTER_CUBIC)
    return cv.addWeighted(picture,1,cv.cvtColor(tex,cv.COLOR_GRAY2RGB),.116,-16)
def underwater(t,u,k):
    canvas(sea())
    before=art.im.copy()
    for i,(l,d,m,w,q,b) in enumerate(seeds(163,19)):
        start=(50+281*b,-25)
        end=(start[0]-187+43*sin(i+2*u),421)
        taper(end,start,24+d*60,'52deec' if q>.65 else '328fa7')
    for i in range(12):
        x=(i*41-492*t/DUR)%492-51
        y=0
        for j in range(4):
            q=205+58*sin(j*77+i*3)
            spark((x+j*27,q*.13),(x+j*25-151,q),3.7,'68dde3')
    cv.addWeighted(before,.923,art.im,.077,0,dst=art.im)
    wash('030515',.53*k)
    # Recifes em silhueta, luzes de corais e fontes hidrotermais.
    for layer in (1,2):
        pts=[]
        for i in range(201):
            x=i*2
            y=284+41*layer+12*sin(i*.031+u*layer)+8*cos(i*.234+u)+4*sin(i*2.9+u*6)
            y-=93*(abs(x-196)/207)**2
            pts.append((x,y))
        color=('081d34','041025')[layer-1]
        poly(pts+[(400,421),(-1,421)],color)
        for i,(x,y) in enumerate(pts[::20]):
            h=(22+23*sin(i*7+layer)**2)
            for w in range(4):
                end=(x+17*sin(i*6+w),y-h+11*w)
                taper((x+4*w,y+21),end,16,color)
                for j in range(6):
                    a=tau*j/6
                    dot(rel(end,a,4+4*cos(i)),1.28,mix('0a3450','23bdd2',.4+.3*sin(6*u+w+i+j)))
def kelp(t,u):
    for i,(x,y,g,h,b,m) in enumerate(seeds(83,40)):
        q=x*414
        k=abs(q-200)/200
        nn=8
        path=[(q+18*sin(2*u+j*.66+i)*j/nn,420-(j/nn)*(48+141*k*k)*(.5+g)) for j in range(nn+1)]
        band(path,[12*(1-j/nn) for j in range(nn+1)],'050c1b')
        for j in range(4,8):
            tilt=(-1)**j
            spark(path[j],offset(path[j],tilt*16,6-21*b),8,'061427')
def school(t,u):
    for i,(a,b,c,d,e,f) in enumerate(seeds(215,20)):
        q=(580*(.5+a*.21-t*(1+int(b*2))/DUR)%580)-90,111+59*d+37*sin(2*u+.6*a)
        k=2+5*e
        x,y=q
        body='08223e'
        ellipse(x,y,k,k*.32,body,-1,.2*sin(u*9+c))
        d=k*.61*cos(t*4*tau+8*f)
        poly([offset(q,.4*k,0),offset(q,1.42*k,d),offset(q,1.42*k,-d)],body)
        line(offset(q,-k*.38,-1),offset(q,k*.38,-1),'1e607c',.48)
def mote(t,u,front=False):
    for j,(b,d,e,m,f,g) in enumerate(seeds(372,118)):
        if (b>.58)!=front:continue
        v=(g-t/DUR*(1+int(2*m)))%1
        p=(e*420-15+10*sin(3*u+24*d),v*472-35)
        c=mix('0d2f47','9ffcf6',f*(.67 if front else .31)*(.62+.32*sin(4*u+90*b)))
        if f>.92:
            dot(p,1+2*d,c,.5)
            dot(offset(p,-.6,-1),.54,AQUA)
        else:dot(p,.25+.68*d,c)
def sub(p,t,k,a,alarm):
    def at(x,y):return offset(p,*rotated(x*k,y*k,a))
    def body(pts,c,w=1.36):shape(trans(pts,*p,a,k),c,INK,k*w)
    def bar(x,y,z,w,c,r):line(at(x,y),at(z,w),c,r*k)
    def ring(x,y,r,c):dot(at(x,y),r*k,c)
    # Cone do refletor.
    origin=at(21,3)
    v=a+.095*sin(t*4*pi)
    for i in range(7):
        z=.26-.03*i
        pts=(origin,rel(origin,v-z,271),rel(origin,v+z,272))
        layer=art.im.copy()
        poly(pts,'8de3ea')
        cv.addWeighted(layer,.96,art.im,.04,0,dst=art.im)
    for i,j,b,d,r,s in seeds(73,24):
        f=(i+.95*t)%1
        q=at(-32-68*f,6*j-23*f*f+4*sin(15*f+j*10))
        dot(q,1+2.7*r,fade(AQUA,.65-.57*f),.86)
    for i in (-1,1):
        q=at(-28,i*8*cos(7*t*tau))
        line(at(-24,0),q,'91bbbc',3*k)
    bar(-19,-20,-19,0,INK,2.4)
    bar(-7,-17,-7,0,INK,6)
    bar(-7,-18,0,-18,'356992',4)
    ring(-19,-20,3.8,INK)
    ring(-19,-20,2.6,'ff4c29' if alarm else CYAN)
    flare(at(-19,-20),23,'ff2208' if alarm else CYAN,.45+.37*sin(t*5*tau))
    body([(-29,-8),(-11,-9),(-10,9),(-28,9),(-25,0)],'865333')
    ellipse(*p,26*k,16*k,INK,-1,a)
    ellipse(*at(-1,0),23*k,14*k,'bc4c18',-1,a)
    ellipse(*at(-1,-3),22*k,11*k,YEL,-1,a)
    bar(-18,-6,-6,-9,'ffe899',3)
    for i in range(3):bar(-16+4*i,-2,-16+4*i,5,'5d291d',2.2)
    bar(-14,15,-18,21,INK,3)
    bar(9,13,12,21,INK,3)
    bar(-21,21,15,21,INK,4)
    bar(-19,20,13,20,'378d9c',1)
    for r,c in [(14,INK),(12,'d7bc85'),(10,'153450'),(8,'08668c')]:ring(10,-2,r,c)
    ring(13,-6,4,'55f8ff');ring(14,-7,2,white)
    ring(24,5,4,INK);ring(25,4,2.9,white)
    flare(at(27,4),37,'89fbff',.94)
    flare(at(35,5),69,AQUA,.48,15)


def sonar(t,p):
    for start in (1.32,2.14,4.35,5.13,8.4,8.76,16.9,17.74):
        z=ramp(t,start,start+1.79)
        if not 0<z<1:continue
        color=mix('46ebd8','154060',z)
        a=angle(p,(401,178))
        crescent(p,z*280+27,a-1.11,a+1.11,2.21*(1-z),color)
        crescent(p,z*280+20,a-.68,a+.68,.83,color)
def jelly(t,u):
    for i,(l,k,a,b,d,e) in enumerate(seeds(13,9)):
        x=(l*460+29*cos(u*3+d*6)+460*t/DUR)%460-30
        y=(470*b-t*470/DUR)%470-35
        r=9+11*d
        pulse=sin(10*u+45*e)
        color=mix('188296','24d4bc',b)
        flare((x,y),r*2.7,'06d2da',.42+.2*pulse)
        for j in range(5):
            pts=[]
            for n in range(16):
                p=(x+r*(j-2)*.22+r*.18*sin(n*.51-17*u+13*j),y+r*n*.166)
                pts.append(p)
            band(pts,[1.5-n*.09 for n in range(16)],color)
        h=r*(.61+.21*pulse)
        w=r*(.76-.15*pulse)
        ellipse(x,y,w,h,'0f5a78',-1,0,180,360)
        ellipse(x,y,w,h,color,1.21,0,180,360)
        ellipse(x,y,w,w*.18,color,1.15)
        spark((x-w*.72,y-h*.39),(x,y-h*.78),1.6,AQUA)
def shadow(t):
    if not 2.26<t<7.7:return
    alpha=span(t,2.26,3.54,6.45,7.7)
    before=art.im.copy()
    p=(592-270*(t-2.26),124-32*sin(2*t))
    q=[offset(p,j*13,57*sin(j*.097+t*3.1)) for j in range(68)]
    band(q,[122*(1-j/68.)**.87 for j in range(68)],'030b19')
    for j in range(3,53):
        r=48*(1-j/63)
        a=q[j]
        poly([offset(a,-6,-r*.64),offset(a,42,-r*1.76),offset(a,13,-r*.45)],'030b19')
        if j%2==0:
            dot(offset(a,0,-r*.66),2 if j<17 else 1.33,'34bfae')
            flare(offset(a,0,-r*.66),22,'02b9be',.42)
    ellipse(*q[0],110,58,'030b19')
    dot(offset(q[0],-38,-7),6,'ffae19')
    flare(offset(q[0],-38,-7),49,'f8790d',.54)
    a=q[-1]
    poly([offset(a,-24,-4),offset(a,24,-58),offset(a,16,6),offset(a,47,38),offset(a,-18,8)],'030b19')
    cv.addWeighted(before,1-.74*alpha,art.im,.74*alpha,0,dst=art.im)
def hunter(t):
    # A fuligem ciano nas guelras revela a escala antes da investida.
    if not 6.7<t<16.45:return
    k=span(t,6.7,8.86,14.88,16.45)
    x,y,z,theta,gap=px(t,[(6.7,526,193,.362,-.02,.04),(7.7,384,215,.36,-.17,.08),(8.56,224,202,.31,-.093,.13),
        (9.67,153,216,.37,.11,.08),(10.7,94,211,.48,-.01,.12),(11.74,46,226,.59,.055,.23),
        (12.52,108,205,.53,.069,.31),(13.26,53,191,.58,.098,.48),(13.92,-32,208,.51,.098,.56),
        (14.33,-95,214,.55,.084,.013),(14.78,-106,214,.56,-.075,.07),(15.36,-45,208,.53,.09,.04),(16.45,477,147,.42,-.19,.06)])
    x+=5*cos(t*4.85);y+=10*sin(t*4.7);gap+=.018*sin(t*9.41)
    shift=span(t,10.36,11.86,13.01,13.84)
    # Pivô comum dentro do crânio, com coluna de água em volta do focinho.
    pivot=(x+z*1193,y+z*theta*1193)
    def world(px,py):return offset(pivot,*rotated((px-1202)*z,(py-535)*z,theta))
    hinge=theta+.232-1.10*gap
    def lower(px,py):return offset(pivot,*rotated((px-1151)*z,(py-852)*z,hinge))
    # Céu da boca e fundo da garganta, preservando a abertura clara entre as presas frontais.
    before=art.im.copy()
    poly([world(971,304),world(115,436),world(56,482),lower(26,1042),lower(941,1010),lower(1204,1001),world(1211,321)],'080715')
    for j in range(7):
        x=397+80*j
        top,bot=world(x,423),lower(x,1075)
        ctrl=lerps(top,bot,.5)
        pts=bez(top,offset(ctrl,-25,-22),offset(ctrl,-23,38),bot,15)
        poly(pts+[lower(1199,902),world(1143,435)],mix('13091d','360e27',j/6))
        stroke(pts,'1f0a20',1.25)
    poly(bez(lower(114,1059),lower(483,835),lower(523,1100),lower(992,867))+[lower(1003,1081),lower(284,1128)],'390f28')
    flare(lower(421,988),139,'bb0923',gap*.31)
    khead=world(369,359)
    tex=asset('abissal')
    # O canino inferior se encaixa por dentro do maxilar, oculto pela silhueta do focinho.
    rendercel(tex[744:],pivot,z,hinge,1,(1151,852-744))
    clipper=np.zeros((W,W),'uint8')
    cv.fillConvexPoly(clipper,path([world(-200,-500),world(378,-500),world(399,416),world(-200,446)]),255)
    cv.copyTo(before,clipper,art.im)
    rendercel(tex[:740],pivot,z,theta,1,(1202,535))
    for j,(gx,gy) in enumerate([(202,422),(513,347),(675,309),(727,304),(866,405),(911,430)]):
        flare(world(gx,gy),37,'00d2e0',.24+.16*sin(4*t+j*.55))
    blink=bump(t,9.23,9.33,9.49)+bump(t,14.18,14.34,14.48)
    iris=offset(khead,-5*cos(t*3)*z,8*sin(t*5)*z)
    if blink<.94:
        ellipse(*iris,z*(7+3*cos(t*4)),35*z*(1-blink),'120a0d',-1,theta-.139)
        dot(offset(iris,-9*z,-22*z),3.7*z,white)
        flare(iris,35+46*shift,'ff7010',(.24+.27*shift)*(1-blink))
    if blink>.02:
        for i in (-1,1):
            ellipse(*offset(khead,0,i*(55-40*blink)*z),43*z,22*z,'071827',-1,theta-.17)
    if k<1:cv.addWeighted(art.im,k,before,1-k,0,dst=art.im)
    if 13.35<t<15.23:
        v=ease(13.35,14.71,t)
        k=span(t,13.35,13.7,14.64,15.23)
        for i,m,h,e,a,g in seeds(268,71):
            p=((i*579+580-650*v)%579-75,(m*455-157*v)%455-21)
            dot(p,(1.2+5.9*h)*k,'7bc8d7',1)
            spark(p,offset(p,6+22*e,10),1.4*k,'76b5bd')
def dive(t):
    t%=DUR
    u=tau*t/DUR
    k=span(t,3.7,8.38,15.48,18.57)
    underwater(t,u,k)
    if k<1:
        layer=art.im.copy()
        school(t,u)
        jelly(t,u)
        if k>.001:cv.addWeighted(art.im,1-k,layer,k,0,dst=art.im)
    mote(t,u)
    shadow(t)
    x,y,a,s=px(t,[(0,153,221,-.08,1.52),(1.54,213,181,-.12,1.45),(3.10,258,233,.21,1.33),(4.36,197,225,-.13,1.39),
                    (5.82,163,247,-.22,1.36),(7.36,127,207,-.13,1.18),(8.93,102,222,-.21,1.14),
                    (10.68,132,260,-.57,.92),(11.93,104,275,-.52,.88),(12.79,155,251,-.34,.9),
                    (13.39,150,227,-.03,.96),(13.74,116,173,-.32,1),(14.24,102,66,-.24,1.14),
                    (15.31,167,84,.4,1.39),(16.32,247,162,.43,1.55),(17.65,207,237,.19,1.63),(18.71,167,248,-.12,1.55),(20,153,221,-.08,1.52)])
    q=x+6*cos(6*u),y+5*sin(10*u)
    sonar(t,q)
    hunter(t)
    sub(q,t,s,a+.07*sin(8*u),7.93<t<16.37)
    if 13.44<t<15.3:
        for j,w,b,e,l,i in seeds(784,46):
            v=(w+1.53*t)%1
            p=offset(q,(j-.5)*(28+v*124),35+170*v)
            dot(p,1+3.46*e,'4c9fba',1.06)
            dot(offset(p,-1,-1),.98,'86e3e7')
    kelp(t,u)
    mote(t,u,True)
    shake(t,4.4*bump(t,13.99,14.31,14.92))
    return finish(.32,113,.025)
if __name__=='__main__':
    run_scene(dive,'arena_submerso',DUR,11.48,[0,1.5,2.5,3.89,5.56,7.52,8.85,9.89,10.78,11.8,12.95,13.72,14.29,15.11,16.56,18.61])

