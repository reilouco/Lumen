"""Mar de Estrelas · ação de nave vertical. O corpo da Serpente acompanha o trajeto da cabeça."""
from palco import *
DUR=18
INK='050627'
DARK='12103d'
AQUA='29f1fa'
BLUE='207bff'
PINK='ff2369'
SUN='ffbe34'
GOLD='e8772b'
IV='fff4a8'
@memo(1)
def cosmos():
    r=np.random.default_rng(349)
    h=800;w=400
    clouds=np.zeros((h,w),'float32')
    for n in (4,8,16,32,64,128):
        f=r.random((n*2,n),dtype='float32')
        field=cv.resize(np.tile(f,(3,1)),(w,h*3),interpolation=cv.INTER_CUBIC)[h:h*2]
        clouds+=field/n**.42
    y,x=np.mgrid[0:h,0:w].astype('float32')
    g=np.exp(-((x-201-119*np.sin(y/800*tau+clouds*.82))/91)**2)
    a=remap((clouds*.9)**2*g,'040524','111442','263175','6340aa','bd427e','ff995b')
    return a
@memo(1)
def planet():
    r=137
    y,x=np.mgrid[-r:r+1,-r:r+1].astype('float32')/r
    d=x*x+y*y
    z=np.sqrt(clip(1-d))
    light=clip(x*.55-y*.7+z*.44)
    v=(.355+y*.5+x*.34+np.sin(z*26)*.01)
    cloud=.08*np.sin(94*v)+.12*np.sin(v*28+z*.87)+.04*np.sin(188*v+x*7)
    a=remap(light**1.5+cloud,'070724','18154c','39235c','94265a','fe6847','ffdf84')
    g=cv.add(a,u8(np.exp(-np.abs(d-1)*25)[:,:,None]*np.float32([103,89,102])))
    return np.dstack((g,u8(clip((1-d)*176)*255)))
def galaxy(t,u):
    canvas(np.roll(cosmos(),round(t*800/DUR),axis=0)[:400])
    sky(t/DUR,171,0,792)
    p=(111+47*cos(u),200+280*sin(u-.84))
    for j in range(2):
        rad=129+8*j
        crescent(p,rad,pi,tau,4+j,'ca655f',.22,.47)
    rendercel(planet(),p,.57)
    for j in range(2):crescent(p,129+8*j,0,pi,4+j,'fba769',.22,.47)
    wash(INK,.32+.43*span(t,4.2,5.82,14.71,16.3))
    for a,b,c,d,e,f in seeds(88,124):
        z=(b+t*(3+int(e*7))/DUR)%1
        L=2+2*c+29*span(t,14.9,15.95,16.54,17.92)
        p=a*400,470*z-35
        spark(p,offset(p,0,-L),.9+.9*d,mix('4a5fb1','d2f9ff',f))
def burst(p,t,r,seed=86,c=SUN):
    if t<0 or t>.91:return
    q=clamp(t/.91)
    z=q**.66
    for m in (-1,1):
        a=2*m+t*3
        crescent(p,(.27+z)*r,a,a+3.26,r*.09*(1-q),IV if m<0 else c,.9)
    for i,b,d,k,j,s in seeds(seed,29):
        a=i*tau
        tip=rel(p,a,r*(.31+1.53*z)*(.53+.57*b))
        spark(tip,rel(tip,a+pi,r*(.28+d*.28)*(1-z)),(.02+.081*k)*(1-z)*r,white if i>.59 else c)
        if k>.61:
            poly(regular(3,r*.096*(1-z),a+9*t,*tip),GOLD)
    v=ease(.67,.05,q)
    if v>0:
        star(*p,r*v,c,t,9,.58)
        star(*p,r*.79*v,IV,-t,8,.35)
        dot(p,r*.36*v,white)
        flare(p,r*2,c,v*.81)
def fighter(t):
    k=tau*t/DUR
    x=200+97*sin(k*3)+23*sin(k*7)
    y=300-12*cos(k*5)-9*sin(k*9)
    a=.172*cos(k*3)+.09*cos(k*7)
    return (x,y),a
def vessel(t):
    p,a=fighter(t)
    def world(x,y):return offset(p,*rotated(x,y,a))
    def draw(l,c,w=1.27):
        shape(trans(l,*p,a),c,INK,w)
    k=1+.64*span(t,14.87,15.44,16.32,17.92)
    for s in (-1,1):
        q=world(13*s,15)
        tail=world(13*s,15+(31+4*sin(33*t+s))*k)
        taper(q,tail,11,BLUE)
        taper(q,lerps(q,tail,.74),8,AQUA)
        taper(q,lerps(q,tail,.54),6,white)
        flare(q,27,BLUE,.8)
        draw([(s*x,y) for x,y in [(8,-12),(28,8),(33,22),(15,17),(5,9)]],'4498fb')
        draw([(s*x,y) for x,y in [(24,8),(32,13),(33,22),(14,14)]],'1153bc')
        draw([(s*x,y) for x,y in [(6,-9),(13,-19),(19,-4),(18,16),(10,18)]],'acf6ff')
        line(world(s*13,1),world(s*14,12),BLUE,5)
        line(world(s*12,3),world(s*12,10),white,1)
        dot(world(14*s,16),2,white)
        line(world(s*26,-7),world(s*26,11),'98bacc',2)
        dot(world(26*s,-7),1.25,white)
        line(world(s*24,3),world(s*26,11),PINK,2)
    draw([(0,-35),(-11,1),(-7,17),(0,12),(7,17),(11,1)],'d7fafd',2)
    poly(trans([(0,-29),(0,11),(6,15),(9,2)],*p,a),'6b9fdb')
    draw([(0,-18),(-5,-1),(0,5),(5,-1)],'1767cb')
    line(world(0,-14),world(-1,-3),AQUA,2.7)
    dot(world(-1,-7),1.6,white)
    flare(world(0,-2),19,AQUA,.33)
def scout(t,i):
    v=(t-.56-.49*i)
    l=-1 if i%2 else 1
    x=200+l*(133*cos(.5+i*.63+v*1.50))
    y=-15+104*v+14*sin(v*4+i)
    return (x,y)
def drone(t,i):
    pos=scout(t,i)
    a=sin(i*4+t*6)*.46
    for s in (-1,1):
        pts=[(s*x,y) for x,y in [(0,-9),(27,-17),(20,6),(10,13),(5,0)]]
        shape(trans(pts,*pos,a),'be3881',INK,2)
        poly(trans([(27*s,-17),(21*s,-4),(8*s,-2)],*pos,a),'fff49a')
        line(rel(pos,a,13*s),rel(pos,a+.48*s,16*s),'ff7a56',3)
    shape(regular(6,13,a,*pos),'61339d',INK,1.8)
    dot(pos,9,'25134e');dot(pos,6,PINK);dot(pos,3,'fffca0')
    flare(pos,21,'ff184a',.67)
def laser(t,launch,target,k=1):
    f=(t-launch)/.307
    if not 0<=f<=1:return
    p,a=fighter(launch)
    for s in (-1,1):
        tip=offset(p,*rotated(15*s,-11,a))
        q=lerps(tip,target,f)
        tail=lerps(tip,target,max(0,f-.24))
        line(q,tail,BLUE,7*k)
        line(q,tail,AQUA,3.8*k)
        line(q,tail,white,1.53*k)
        flare(q,19*k,AQUA,.51)
def snake(t):
    # Memória da trajetória. Os segmentos viram depois que a cabeça passa.
    if t<6.88:
        g=t-4.63
        return 121+34*g+76*sin(2.84*g),-77+106*g
    g=t-6.88
    start=121+34*2.25+76*sin(2.84*2.25)
    k=ease(0,1.47,g)
    rest=ease(5.33,6.54,g)
    x=lerp(start+26*sin(5*g),200+87*sin(g*2.47)+19*sin(g*4.05),k)
    y=lerp(161.5-23*sin(2.14*g),127+42*cos(g*2.16),k)
    return lerps((x,y),(200+6*sin(13*t),128+11*cos(6*t)),rest)
@memo(7)
def spine(t):
    p=snake(t)
    path=[p]
    # Intervalos fixos de arco, mantendo o comprimento mesmo quando o chefe para para atacar.
    z=t
    step=.008
    for idx in range(18):
        want=20.7-idx*.47
        last=path[-1]
        for j in range(870):
            candidate=snake(z-step)
            arc=distance(last,candidate)
            if arc>=want:
                z-=step*want/arc
                path.append(lerps(last,candidate,want/arc))
                break
            want-=arc
            z-=step
            last=candidate
    return path
def serpent(t):
    pts=spine(min(t,14.26))
    for i in range(len(pts)-1,0,-1):
        r=20-i*.62
        p=pts[i]
        tm=14.26+.066*i
        if t>=tm:continue
        if p[1]<-52:continue
        a=angle(pts[i],pts[i-1])
        shape(regular(8,r*1.04,a,*p),'25164f',INK,2)
        dot(p,r*.76,'ffac29')
        for s in (-1,1):
            pts2=[(-.9,1.65),(.58,.68),(.81,0),(.03,.41),(-.74,.51)]
            shape(trans([(x,s*y) for x,y in pts2],*p,a,r),'df4977',INK,1.43)
            poly(trans([(x,s*y) for x,y in [(-.9,1.65),(.58,.68),(-.07,.72)]],*p,a,r),'fff19a')
        dot(p,r*.54,'31185e');dot(p,r*.31,PINK)
        dot(p,r*.23,white if (i+t*12)%8<1.6 else 'fa6d54')
    p=pts[0]
    if t>=14.26:return
    # Abrir as placas em torno da joia, expondo o núcleo.
    charge=span(t,10.43,11.67,12.32,12.72)
    x,y=p
    k=1+.22*charge
    steer=sin(t*3)*.14
    for s in (-1,1):
        a=s*(.10*sin(t*8)+.22*charge)+steer
        for n in (2,1,0):
            j=n*15
            def tile(coords,c,w=1.24):
                shape(trans([(s*xx,yy) for xx,yy in coords],x,y,a,k),c,INK,w)
            tile([(13,-12),(55+j*.65,-28+j*.21),(75+j*.35,-54+j*1.86),(47+j*.33,-4+j),(24,17+j*.27)],['e58511','d73934','8b295f'][n],2)
            tile([(30,-12+j*.53),(60+j*.48,-22+j*.86),(43+j*.57,-8+j),(30,6+j*.4)],'ffeb5d' if n<2 else 'f97a3a')
        tile([(9,7),(28,10),(40,22),(31,48),(21,26),(8,25)],'ffd563',1.8)
        tile([(19,17),(30,19),(31,33),(21,25)],'c5452c')
    shape(regular(10,38,steer,*p),'cb4637',INK,2.7)
    for n in range(8):
        a=t*3+n*tau/8
        shape(trans([(23,-8),(35,-13),(33,6),(26,10)],x,y,a),'ffdb58',INK,1.25)
    dot(p,25,'25134e');dot(p,21,'05041c')
    dot(p,17,PINK);dot(p,12,'840839');dot(p,7+4*charge,'ffc730')
    ellipse(x,y,3,10,white)
    flare(p,56,'ff3b00',.53+.47*charge)
    crescent(p,42+25*charge,t*5,t*5+4,3.2,IV)
def plasma(t,p,r=6):
    dot(p,r+1.15,INK)
    dot(p,r,PINK)
    dot(p,r*.51,'fff6d8')
    flare(p,2.7*r,'ff1352',.66)


def shots(t,hero):
    shock=0
    storms=[(6.34,14),(7.71,16),(8.56,13),(9.63,12),(10.31,18),(12.47,20)]
    for stamp,n in storms:
        v=t-stamp
        if not 0<=v<=3.35:continue
        origin=snake(stamp)
        for j in range(n):
            a=tau*j/n+stamp*.53+.21*v
            p=rel(origin,a,42+144*v)
            if distance(p,(200,200))>206:continue
            if distance(p,hero)<42:
                shock=1
                star(*p,12,IV,t*5);continue
            plasma(t,p,5.5)
    if 11.03<=t<12.54:
        v=ramp(t,11,12.41)
        p=snake(t)
        q=(79+316*v,431)
        power=span(t,11.44,11.62,12.27,12.54)
        line(p,q,'ff2355',1)
        if power:
            mid=lerps(p,q,.5)
            if distance(lerps(p,q,ramp(hero[1],p[1],431)),hero)<48:shock=1
            for w,c in ((29,'ff0a3b'),(18,'ff6317'),(10,'fff6a1'),(4,white)):line(p,q,c,w*power)
            flare(mid,116,'ff174b',power*.39)
            bolt(p,q,47*t,'ffae1a',22,1.11,14)
    return shock
def level(t):
    t%=DUR
    u=tau*t/DUR
    galaxy(t,u)
    hero,angle0=fighter(t)
    shield=0
    for i in range(7):
        hit=2.22+.49*i
        p=scout(hit,i)
        if hit-1.66<t<hit:
            drone(t,i)
            if hit-t<.40:laser(t,hit-.307,p)
        if hit-.77<t<hit+.76:
            x,y=scout(hit-.77,i)
            v=(t-hit+.77)/1.53
            q=(x-52*v,y+259*v)
            if distance(q,hero)>34:plasma(t,q,5)
            else:shield=1
        burst(p,t-hit,37,77+i)
    if 4.65<t<15.54:
        serpent(t)
        shield=max(shield,shots(t,hero))
        for i in range(23):
            h=5.86+i*.31
            if h-.307<=t<h+.24:
                p=snake(h)
                laser(t,h-.307,p,.79)
                if h<=t<h+.24:star(*p,(1-(t-h)/.24)*27,white,t*7)
        k=span(t,12.25,13.07,14.21,14.56)
        if k>.01:
            q=offset(hero,0,-29)
            flare(q,63,AQUA,k*.82)
            for i in range(4):
                a=t*7+i*pi/2
                crescent(q,23+k*11,a,a+1.23,k*5,AQUA)
            dot(q,k*13,white)
            beam=span(t,13.02,13.28,14.26,14.46)
            if beam>0:
                p=snake(min(t,14.26))
                for w,c in ((31,'493aff'),(22,'0096ff'),(14,AQUA),(7,white)):
                    line(q,p,c,w*beam)
                bolt(q,p,40*t,BLUE,14,1.3,17)
                for i in range(4):
                    v=(t*4+.25*i)%1
                    ellipse(*lerps(q,p,v),23,9,white,1.7)
                star(*p,36+11*sin(23*t),white,t*5,6)
                flare(p,72,AQUA,.65*beam)
    if 14.26<=t<16.45:
        burst(snake(14.26),t-14.26,90)
        for i,p in enumerate(spine(14.26)[1:]):
            burst(p,t-14.26-(i+1)*.066,34-1.02*i,88+i,PINK if i%2 else SUN)
    if shield or 11.47<t<12.53:
        dot(hero,38,AQUA,2)
        for i in range(3):crescent(hero,42,t*9+i*tau/3,t*9+i*tau/3+1.65,4.2,white)
        flare(hero,76,AQUA,.32)
    if 14.32<t<17.16:
        for i,p in enumerate(spine(14.26)[:11]):
            z=ramp(t,14.28+i*.08,15.78+i*.11)
            if not 0<z<1:continue
            x,y=lerps(p,hero,z*z)
            x+=sin(pi*z)*cos(i*13)*47
            r=10*sin(z*pi)**.42
            shape(regular(4,r,t*4+i,x,y),SUN,'ff8c03',1)
            star(x,y,r*.79,white,t*4+i)
            flare((x,y),21,'ffbb23',.62)
    vessel(t)
    shake(t,1.86*span(t,13.21,14.18,14.42,15.25))
    return finish(.31,164)
if __name__=='__main__':
    run_scene(level,'arena_aster',DUR,9.80,[.2,1.85,2.4,3.8,5.76,6.52,7.63,8.35,9.8,11.1,11.9,12.81,13.84,14.41,15.4,16.3])

