"""Corte da Lua · teatro em tinta e papel com quatro planos de profundidade."""
from palco import *
DUR=14
INK='130f18'
VERM='d31526'
PAPER='fff0ce'
@memo(1)
def paper():
    s=bg('e4ac71 ffddab fff3d8 edc083 ffb364',vertical=True).copy()
    tex=cv.resize(np.random.default_rng(42).integers(50,205,(67,67),dtype='uint8'),(400,400),interpolation=cv.INTER_CUBIC)
    return cv.addWeighted(s,1,cv.cvtColor(tex,cv.COLOR_GRAY2RGB),.064,-8)
def torii(x,y,k,c):
    def p(q):poly(trans(q,x,y,0,k),c)
    for i in [1,-1]:
        p([(i*56,0),(i*43,-119),(i*32,-119),(i*43,0)])
        p([(i*59,0),(i*55,-18),(i*39,-18),(i*38,0)])
    p([(-63,-88),(63,-88),(63,-81),(-63,-81)])
    p([(-70,-114),(70,-114),(62,-105),(-62,-105)])
    p([(-87,-133),(-55,-125),(0,-123),(55,-125),(87,-133),(74,-117),(0,-114),(-74,-117)])
    p([(-7,-109),(7,-109),(7,-81),(-7,-81)])
    if k>.65:
        stroke(bez((x-36*k,y-75*k),(x-22*k,y-57*k),(x+18*k,y-57*k),(x+36*k,y-75*k)),c,1.8*k)
        for i in range(-2,3):
            off=9.6*i
            stroke(trans([(off,-63-i*i),(off-1,-57-i*i),(off+3,-55-i*i),(off,-52-i*i)],x,y,0,k),c,1.9*k)
def maple(p,a,k,c):
    poly(trans([(-1,8),(-1,4),(-7,5),(-4,1),(-9,-4),(-3,-3),(-4,-7),(-1,-5),(1,-12),(3,-5),(6,-6),(4,-2),(10,-3),(5,1),(8,5),(1,4),(0,9)],*p,a,k,max(.36,abs(cos(a*.7)))*k),c)
def bamboo(p,k,a,c,seed):
    def param(dx,dy):return offset(p,*rotated(dx*k,dy*k,a))
    for j in range(7):
        y=-j*73
        w=7-j*.42
        poly([param(i,h+y) for i,h in [(-w,1),(-w+.4,-35),(-w-.2,-71),(w,-72),(w-.6,-37),(w,1)]],c)
        line(param(-w-1,y),param(w+1,y-1),c,k*1.7)
        if k>.7:
            line(param(w*.55,y-5),param(w*.65,y-56),mix(c,PAPER,.23),k*.69)
        if j<2 or (j+seed)%3!=0:continue
        side=1 if (seed+j)%2==0 else -1
        q=param(59*side,y-37)
        stroke([param(0,y),param(18*side,y-19),q],c,k*1.62)
        for i in range(7):
            p0=lerps(param(19*side,y-19),q,i/6)
            tip=offset(p0,side*(15+10*sin(3*i))*k,(32 if i%2 else -23)*k*(1+.3*sin(i)))
            spark(p0,tip,6*k,c)
def setting(t,u,x,flash):
    canvas(paper())
    XX=213+28*cos(u);YY=143+13*sin(2*u)
    r=101+7*sin(u)
    disc(XX,YY,r,'de1c24')
    for a,b,v,d,w,i in seeds(24,44):
        y=(b-.5)*r*1.93
        mx=sqrt(r*r-y*y)
        xx=(a-.5)*1.6*mx
        length=mx*(.21+v*.78)
        line((XX+max(-mx,xx-length),YY+y),(XX+min(mx,xx+length),YY+y),mix('ff8450','a50923',d),.22+.83*w)
    for a,b,v,d,w,i in seeds(29,20):
        xx=(a*612-t*612/DUR)%612-106
        y=b*171
        spark((xx-96,y+3),(xx+113,y),.6+7*d,mix('ffca8e',PAPER,i))
    for j,c in enumerate(('e48e68','cd6250','963d3c')):
        pts=[]
        for i in range(83):
            a=i/82*tau+u*(1+j)
            y=203+31*j+(34-4*j)*sin(2*a)+9*cos(5*a)+7.3*sin(13*a)+3*sin(35*a)
            pts.append((i*5,y))
        poly(pts+[(414,400),(-10,400)],c)
    for j in range(9):
        xx=(j*165-x*1485/4320)%1485-119
        if xx>475:continue
        torii(xx,263+12*sin(j*4),.53+.24*cos(j*3),'803038')
    for j in range(10):
        xx=(j*71-x*2130/4320)%710-155
        if xx>452:continue
        bamboo((xx,304),.74+.05*cos(7*j),sin(19*j)*.11,'863333' if j%3 else '743039',j)
    for i in range(9):
        j=i*11%9
        xx=(i*320-x*2880/4320)%2880-226
        if -130<xx<540:torii(xx,307,1.44,'612234')
    # Andorinhas a diferentes distâncias.
    for i in range(13):
        px=(50+90*i-u/tau*680)%680-100;py=57+16*(i%4)+19*sin(3*u+i*.3)
        f=6*sin(14*u+i)
        line((px-6,py-f),(px,py),INK,1)
        taper((px,py),(px+10,py-f-2),2.6,INK)
    for j in range(13):
        xx=(j*82-x*3198/4320)%1066-132
        if -105<xx<505 and j%2==0:bamboo((xx,318),1.01,.22*cos(j*3),'53202a',j)
    wash('ffdea8',.22*(1-flash))
    if flash:
        wash('7d0f24',min(.60,flash*.52))
        prev=art.im.copy() if flash<.999 else None
        disc(XX,YY,r*(1+.09*flash),mix(VERM,'f63c19',flash))
        if prev is not None:cv.addWeighted(art.im,flash,prev,1-flash,0,dst=art.im)
    # Ponte com degraus e reflexos de tinta.
    box(-1,298,401,400,INK)
    box(-1,303,402,310,'692433')
    for i in range(16):
        xx=(i*36-x)%576-90
        poly([(xx,298),(xx+33,298),(xx+20,307),(xx-28,307)],'e67350')
        line((xx,311),(xx-42,343),'49212c',2)
        taper((xx,315),(xx+76,315),1.2,'9c3d33')
    for j,b,i,d,e,k in seeds(99,36):
        xx=(j*624-x*3744/4320)%624-112
        y=321+65*i
        spark((xx,y),(xx+140*d,y),1+2*b,'46192b')
    for j in range(4):
        px=(j*360-x*5760/4320)%1440-160
        if -70<px<482:
            taper((px,409),(px-50,313),18,INK)
            for i in range(14):
                spark((px,410),(px-81+94*sin(i),299+45*sin(4*i)),7,INK)
def leaves(t,u,x,fg):
    for i,(l,k,a,m,n,b) in enumerate(seeds(78,57)):
        if (n>.72)!=fg:continue
        depth=(575*12 if fg else 575*4)/4320
        xx=(l*575-x*depth-575*(1+int(b*2))*t/DUR)%575-85
        yy=(k*512+t*512*(1+int(a*3))/DUR)%512-56+23*cos(6*u+12*a)
        if fg and 80<xx<320 and 99<yy<282:continue
        p=xx,yy
        maple(p,m*24+u*(6+int(5*n)),(.55+k*.3)*depth,'bf0a20' if b<.6 else 'ef3a21' if b<.8 else INK)
# Pelve, sola do calçado quando em contato, ponta da espada no desenho.
JOINTS=[(149,291,197,158),(450,289,517,172),(765,290,847,169),(1077,290,1155,174),
 (151,611,212,454),(461,610,530,494),(765,609,840,520),(1080,585,1168,463),
 (143,914,207,811),(455,913,630,762),(760,910,925,699),(1085,913,998,656),
 (144,1229,70,952),(435,1235,600,1234),(772,1238,834,973),(1084,1239,1158,1077)]
def ronin(q,x,y,k=1.,theta=0,alpha=1,light=None):
    tex,left,top=region(asset('esgrimista'),shapes_by_row('esgrimista',4,4)[q],1)
    ax,ay,hx,hy=JOINTS[q]
    scale=.66*k
    rendercel(tex,(x,y),scale,theta,1,(ax-left,ay-top),alpha,light)
    return offset((x,y),*rotated((hx-ax)*scale,(hy-ay)*scale,theta))
def oni(p,k,a,t,cut=0):
    # A máscara se separa em duas metades após a lâmina atravessar seu eixo.
    def local(q,s):
        u,v=q;u*=s
        b=rotated(u,v,a+s*cut*.37)
        return offset(p,b[0]*k+s*cut*43,b[1]*k+s*cut*52)
    for s in (-1,1):
        def form(path,c=INK):poly([local(pt,s) for pt in path],c)
        form([(0,-41),(21,-38),(29,-57),(34,-85),(42,-60),(40,-27),(57,-38),(51,-14),(41,2),(52,5),(33,29),(25,57),(0,66)])
        form([(0,-35),(20,-31),(31,-18),(34,0),(22,18),(14,22),(22,35),(16,47),(0,54)],'fff1cb')
        form([(0,-26),(23,-22),(10,-14),(17,-13),(0,-7)],VERM)
        form([(0,-2),(10,4),(35,-10),(21,10),(8,14),(4,7)])
        form([(9,7),(27,-.8),(15,10)],'ff1026')
        form([(24,-30),(33,-62),(33,-33),(29,-25)],'ee4020')
        form([(0,14),(6,18),(0,22)])
        form([(0,27),(22,22),(16,43),(0,45)])
        form([(6,42),(14,40),(20,18)],PAPER)
        form([(2,28),(5,36),(9,27)],VERM)
        form([(22,12),(35,5),(24,17)],'b71b21')
        flare(local((14,6),s),24*k,'ff0000',.38+.23*sin(t*9),8*k)
def spirit(p,k,a,t,cut=0):
    if k<.04:return
    for i in range(8):
        pts=bez(offset(p,7*k,0),offset(p,105*k,-84*k*sin(t*4+i)),offset(p,126*k,132*k*cos(t*5-i)),offset(p,(173+7*i)*k,91*k*sin(i+6*t)),19)
        widths=[(1-z/19)*(21+8*sin(i+z*.5+t*17))*k for z in range(20)]
        band(pts,widths,INK if i%3 else '630f27')
        stroke(pts[2:14],VERM,1+k)
    for i in (-1,1):
        crescent(p,77*k,.9+i*5*t,4.2+i*5*t,12*k,INK,.89,.76)
        crescent(p,66*k,.9+i*4*t,4.2+i*4*t,4*k,VERM)
    oni(p,k,a,t,cut)


def fragments(point,t,seed):
    if not -.005<=t<1.38:return
    g=clamp(t/1.38)
    for i,(l,k,a,m,n,b) in enumerate(seeds(118+seed,47)):
        h=tau*l
        vel=80+n*295
        p=offset(rel(point,h,vel*t),-51*t*t,117*t*t)
        r=(1-g)*(3.1+9*m)
        if i%4==0:maple(p,a*3+t*14,r*.15,VERM)
        elif i%3==0:
            poly(trans([(0,-.7),(.72,.76),(-.08,.54),(-.9,.16)],*p,t*17+l*52,r),INK)
        else:
            c=VERM if i%2 else INK
            dot(p,r*.28,c);taper(p,rel(p,h,-(5+b*26)*(1-g)),r*.39,c)
def swing(t,p,rot,flip=1,major=False):
    if not -.21<t<.52:return
    v=clamp((t+.21)/.73)
    k=bump(t,-.21,.012,.52)
    r=145 if major else 109
    off=(v-.32)*flip*2.7
    pivot=rel(p,rot+pi,r)
    for i,c in enumerate([INK,'e60919','ff6d2e','fff8d8']):
        rad=r+(2-i)*6
        crescent(pivot,rad,rot+off-flip*(.84+.21*i),rot+off+flip*.58,(29-5*i)*k,c)
    if -.06<t<.43:
        value=bump(t,-.08,.018,.43)
        a=rot+pi/2
        for d in (-1,1):
            taper(p,rel(p,a+pi,349*d),17*value,'dc0e18')
            taper(p,rel(p,a,346*d),7*value,PAPER)
        star(*p,43*value,white,a,4,.32)
        flare(p,132,'ff5923',1.18*value,35)
def progress(t):
    # Integral exata dos trechos de corrida e repouso. As velocidades nas duas pontas coincidem.
    def raw(t):
        def step(l,r):
            if t<l:return 0
            if t>r:return t-(l+r)*.5
            z=(t-l)/(r-l)
            return (r-l)*(z**3-.5*z**4)
        return (.96*t-.94*(step(1.47,1.81)-step(3.43,3.85))-.78*(step(5.15,5.49)-step(6.23,6.84))-.94*(step(7.23,7.77)-step(12.13,12.66))) + .6*ease(2.42,3.09,t)+.53*ease(9.56,10.06,t)
    return 4320*raw(t)/raw(DUR)

KEY=[(0,0,133,301,1,0),(1.54,0,129,301,1,0),(1.73,5,121,301,1,0),(2.08,6,104,300,1.10,0),(2.33,8,105,300,1.16,-.02),(2.51,9,147,301,1.17,0),(2.64,10,188,300,1.17,-.04),(2.89,10,232,302,1.1,0),(3.10,14,215,302,1,0),(3.36,15,192,301,.96,0),(3.61,5,169,301,.99,0),(3.84,0,138,301,1,0),(4.85,0,137,301,1,0),
 (5.04,6,130,300,1.04,0),(5.16,7,130,289,.98,-.28),(5.50,12,164,217,.88,-.19),(5.76,11,190,224,.9,.20),(6,13,187,300,1.13,0),(6.45,13,166,299,1.07,0),(6.63,6,143,300,1,0),(6.87,0,137,301,1,0),(7.20,0,135,301,1,0),
 (7.53,5,125,301,1,0),(7.87,4,117,302,.96,0),(8.45,4,106,302,1,0),(8.83,5,104,301,1.13,0),(9.08,6,93,301,1.19,0),(9.45,6,90,301,1.24,0),(9.57,8,100,301,1.24,0),(9.77,9,156,299,1.33,-.11),(9.91,10,226,290,1.28,-.09),(10.17,10,266,302,1.17,0),(10.66,10,260,302,1.10,0),(10.99,14,241,300,1.08,-.03),(11.57,14,239,301,1.08,.01),(11.79,15,230,301,1.07,0),(12.16,4,212,301,1.06,0),(12.36,5,177,301,1.03,0),(12.62,0,151,301,1,0),(14,0,133,301,1,0)]
def move(t):
    import bisect
    i=bisect.bisect_right(KEY,t,key=lambda k:k[0])-1
    a,b=KEY[i:i+2]
    k=ramp(t,a[0],b[0]);f=lerp(k,smooth(k),.58)
    x,y,r,f0=lerps(a[2:],b[2:],f)
    q=a[1] if k<.58 else b[1]
    if q==0:
        q=int(t*16)%4
        y-=6.5*sin(t*8*tau)**2
        f0+=.033*sin(t*4*tau)
    if q==4 or q>=14:
        f0+=.021*sin(t*6)
    return q,x,y,r,f0
def blade(t):
    t%=DUR
    u=tau*t/DUR
    x=progress(t)
    night=span(t,7.47,8.52,10.05,11.44)
    beats=[(2.53,(244,196),-.15,-1),(5.93,(251,258),.51,1),(9.78,(247,168),-.49,-1)]
    pulse=sum(bump(t,d-.071,d,d+.17) for d,*_ in beats)
    setting(t,u,x,night)
    leaves(t,u,x,False)
    # Os fantasmas chegam em planos de profundidade crescente. A máscara da lua é o chefe final.
    for j,(tm,p,rot,sign) in enumerate(beats):
        start=(1.03,4.35,7.03)[j]
        end=tm+(.85 if j==2 else .6)
        if start<t<end:
            a=ramp(t,start,tm)
            q=span(t,start,start+.38,tm+.32,end)
            k=q*(.45+.19*a if j!=2 else .73+.53*a)
            pos=offset(p,196*(1-a)**2-257*max(0,t-tm),sin(a*7)*27*(1-a)+(-45 if j==1 else 69)*(1-a))
            spirit(pos,k,.14*sin(t*4),t,ease(tm,tm+.57,t))
    q,xx,yy,k,a=move(t)
    if 5.13<t<6:
        ellipse(175,302,61,6,'481b29')
    if 9.16<t<9.78 or 2.03<t<2.53:
        v=1-(9.78-t if t>9 else 2.53-t)/.65
        streaks(t,(148,232),'381826',int(47*v),122,19,1.76)
    if 9.57<t<10.15 or 2.40<t<2.88:
        ronin(*move(t-.11),.26,(VERM,.7))
    tip=ronin(q,xx,yy,k,a)
    if q in (8,9,10,11,12,14):
        star(*tip,5+5*sin(18*t),white,t*2)
        flare(tip,25,'ffc879',.8)
    for j,(tm,p,rot,sign) in enumerate(beats):
        swing(t-tm,p,rot,sign,j==2)
        fragments(p,t-tm,j)
    if 11.6<t<12.14:
        v=bump(t,11.6,11.76,12.14)
        pos=(271,200)
        flare(pos,154,'fff794',v,13)
        star(*pos,v*23,white,t*3)
    if 8.19<t<9.78:
        a,b=(305,144),(69,235)
        f=bump(t,8.19,9.21,9.78)
        for j,k0,o,h,n,e in seeds(422,20):
            point=offset(a,(j-.5)*140,(k0-.5)*101)
            end=lerps(point,b,(o+t*1.52)%1)
            spark(end,rel(end,angle(a,b),27*f),2+2*h,'fff1c1' if j>.5 else VERM)
    leaves(t,u,x,True)
    wash('ffcca0',pulse*.19)
    shake(t,4*pulse)
    return finish(.115,187,.088)
if __name__=='__main__':
    run_scene(blade,'arena_corte',DUR,9.46,[.1,1.55,2.1,2.55,2.81,4.16,5.53,5.91,7.9,8.36,9.49,9.81,10.32,11.47,11.77,12.75])

