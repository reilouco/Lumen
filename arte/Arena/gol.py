"""No Ângulo · arrancada, bicicleta, voo do goleiro e celebração."""
from palco import *
DUR=15
INK='0c1130'
IV='fffcc4'
SUN='ffca19'
GREEN='05ba70'
AQUA='31ebff'
@memo(1)
def stands():
    canvas(bg('080f35 1355b6 23165f',vertical=True))
    for j in range(3):
        y=90+36*j
        box(0,y-3,400,y+42,'122454')
        for q,a,b,d,v,k in seeds(422+j,1337):
            x=q*400; yy=y+37*a
            sh=fade([SUN,'25dd67','ffffff','3465ce','ee6163'][int(v*5)],.26+.32*b)
            dot((x,yy),1.27+.9*k,sh)
        box(0,y+26,400,y+34,'08244c')
        line((0,y+28),(400,y+28),'4da7c9',1.85)
        line((0,y+34),(400,y+34),'050829',3)
    return cv.GaussianBlur(art.im,(7,7),1.32)
def arena(t,move=0,mode=0):
    u=tau*t/DUR
    canvas(np.roll(stands(),-int(move*S)%W,axis=1))
    for j in range(7):
        x=(j*82-move*.86)%574-86
        if not -32<x<432:continue
        pos=x,79+4*cos(2*u+j)
        line(pos,offset(pos,0,-23),INK,3)
        for i in range(14):
            y=pos[1]-23+2*sin(29*u+j*7-i*.51)
            line((x+i*1.65,y),(x+i*1.65,y+13),[SUN,'00cf8e','2fa2f4','f95249'][j%4],1.7)
            line((x+i*1.65,y+6),(x+i*1.65,y+8),white if j%2 else '2b52b4',1.89)
    for h in range(7):
        x=(h*96-move*.96)%672-138
        if x<-80 or x>484:continue
        y=51+h%2*4
        poly([(x-56,86),(x-34,66),(x+34,66),(x+54,86)],INK)
        line((x-8,43),(x-8,85),INK,4)
        line((x+8,43),(x+8,85),INK,4)
        box(x-24,y-12,x+24,y+9,'3e6195')
        for j in range(8):
            for i in range(3):
                box(x-22+6*j,y-10+6*i,x-18+6*j,y-6+6*i,white)
        flare((x,y),74,'5eafff',.68)
        flare((x,y),27,'c8ecff',.88)
    for i,b,h,d,k,j in seeds(233,54):
        q=((400*i-move)%400,93+97*b)
        pulse=clamp(sin(17*u+81*h))**16
        if pulse>.11:
            star(*q,(5+2*d)*pulse,white)
            flare(q,23,'70daff',.91*pulse)
    y0=211 if mode!=1 else 235
    box(0,193,403,y0,'0b1c47')
    for j in range(12):
        x=(j*43-move*1.29)%516-60
        for k in range(3):
            off=3*sin(t*tau)+x+k*9
            stroke([(off,196),(off+5,201),(off,206)],AQUA if j%3 else SUN,2)
    box(0,y0,402,400,'00a973')
    for i in range(28):
        z=i*7
        box(0,y0+z,402,y0+z+7,mix('109c79','133c58',i/23))
    if mode!=1:
        for i in range(9):
            x=(i*152-move*2.7)%1368-477
            poly([(x,y0),(x+92,y0),(x+92+1.9*(x-150),401),(x+1.9*(x-232),401)],'058764')
        line((0,234),(400,234),'c8fbc5',3)
        line((0,359),(400,359),'8be98d',5)
        for i,j,z,h,m,k in seeds(73,182):
            p=((i*521-move*3.4)%521-43,245+149*j)
            spark(p,offset(p,7*z+5,-1),.6+1*k,'3bba72' if m>.5 else '0e765d')
    else:
        for i in range(10):
            y=y0+5+i**1.95*2.27
            line((0,y),(401,y),'108263',4+.68*i)
        line((0,257),(400,257),'ebfcdf',3)
        line((0,339),(400,339),'dce7a8',4)
        line((150,376),(250,376),'d5e7cc',5)
def football(p,r,t):
    # Gomos projetados sobre uma esfera orientada no espaço, com rotação em dois eixos.
    if r<.5:return
    dot(p,r+1.36,INK)
    dot(p,r,'c2ddff')
    dot(offset(p,-r*.094,-r*.11),r*.85,white)
    def map3d(a,b,c):
        x,z=rotated(a,c,t*5.4)
        x,y=rotated(x,b,1.34*t)
        y,z=rotated(y,z,.4)
        return x,y,z
    phi=(1+sqrt(5))/2
    pts=[]
    for s in (-1,1):
        for d in (-1,1):
            for v in [(0,s,d*phi),(s,d*phi,0),(d*phi,0,s)]:
                pts.append(np.float64(map3d(*v))/sqrt(phi*phi+1))
    def xy(v):return offset(p,r*v[0],r*v[1])
    for i,v in enumerate(pts):
        if v[2]<-.48:continue
        pairs=[]
        for j,u in enumerate(pts):
            if .44<float(v@u)<.45:
                q=v*.68+u*.32; q/=np.linalg.norm(q)
                pairs.append(q)
                if (q[2]>.01 and u[2]>.02):
                    line(xy(q),xy(u),'263657',max(.63,r*.03))
        e=pairs[0]-v
        cross=np.cross(v,e)
        pairs=sorted(pairs,key=lambda q:atan2(q@cross,q@e))
        if v[2]>-.11:
            shape([xy(q) for q in pairs],INK,INK,max(.37,r*.013))
    crescent(p,r*.97,.16,2.25,r*.101,'587abb')
    crescent(p,r*.91,3.8,5.1,r*.057,white)
# Pivô de quadril e posição da chuteira nas dezesseis poses.
BODY=[(132,137,168,250),(434,147,523,243),(776,148,904,263),(1103,150,1112,293),
      (130,481,263,600),(472,472,575,602),(784,431,795,529),(1098,443,1128,482),
      (160,794,90,781),(455,798,453,645),(760,788,862,649),(1059,770,1232,706),
      (128,1082,170,1218),(450,1074,487,1216),(777,1084,888,1223),(1100,1158,1040,1218)]
def player(n,p,k,a=0,alpha=1):
    tex,left,top=region(asset('voleio'),shapes_by_row('voleio',4,4)[n],1)
    x,y,h,v=BODY[n]
    rendercel(tex,p,k,a,1,(x-left,y-top),alpha)
    return offset(p,*rotated((h-x)*k,(v-y)*k,a))
def turf(p,t,k=1):
    for j,h,i,m,w,n in seeds(8,37):
        f=(t*2.86+j)%1
        q=offset(p,-174*f*k,-150*f*(1-f)*h)
        spark(q,offset(q,-17*m,-3+i*8),(1-f)*4,'99db2b' if w>.42 else 'd2e779')
def play(t):
    # Câmera lateral acompanhando o atacante. O passe alto desacelera na virada da bicicleta.
    move=177*t if t<2.1 else 177*2.1+41*(1-exp(-4.33*(t-2.1)))
    arena(t,move)
    x=152+19*sin(.61*t)
    y=307
    if t<2.19:
        n=math.floor(t*12)%4
        p=x,219-5*abs(sin(t*tau*3))
        k=.63
        ellipse(x+8,y,72,8,'095242')
        turf((x-13,y),t)
        player(n,p,k)
        pos=(x+80+16*sin(t*tau*1.5),283-11*abs(cos(t*tau*1.5)))
        ellipse(pos[0],301,19,3,'114943')
        football(pos,17,t*2)
        return
    now=[(2.19,4,x,218,.65,0),(2.54,4,162,222,.67,-.03),(2.84,5,171,210,.67,0),
         (3.15,5,151,204,.68,-.06),(3.48,6,145,192,.67,-.06),(3.76,7,150,178,.68,.05),
         (4.11,8,157,184,.74,-.22),(4.36,8,165,191,.79,.07),(4.61,9,175,208,.79,.04),
         (4.87,10,186,219,.82,-.03),(5.16,11,190,224,.81,.05),(5.4,11,189,228,.76,.14)]
    import bisect
    i=min(len(now)-2,max(0,bisect.bisect_right(now,t,key=lambda k:k[0])-1))
    a,b=now[i:i+2]
    g=ramp(t,a[0],b[0]); n=a[1] if g<.68 else b[1]
    xx,y0,k,tilt=lerps(a[2:],b[2:],g)
    ellipse(xx,306,81,8,'125940')
    streaks(t,(215,116),'ffdf8d',int(55*bump(t,3.0,4.59,5.4)),128,8,1.64)
    tip=player(n,(xx,y0),k,tilt)
    if t<2.52:
        p=lerps((x+96,280),(265,275),ramp(t,2.19,2.52))
    elif t<4.64:
        s=ramp(t,2.52,4.64)
        p=lerps((265,275),(179,68),s)
        p=offset(p,-72*sin(pi*s),-69*4*s*(1-s))
    else:
        v=ramp(t,4.64,5.38)
        p=(178+304*v,67+126*v*v)
        taper(p,(151,68),31,'ff9621')
        taper(p,(172,65),16,IV)
    if t>4.24:
        v=bump(t,4.24,4.64,5.12)
        crescent((175,198),126,-3.22,-1.34+(t-4.64)*3,24*v,'ffb81b')
        crescent((175,198),121,-3.03,-1.12+(t-4.64)*3,11*v,white)
        star(180,77,59*v,'ffe261',t*4,9,.35)
        flare((179,73),138,SUN,v*.77)
    football(p,18+5*ease(3.76,4.64,t),2*t)


KEEPER=[(215,217),(616,248),(1035,248),(199,667),(575,653),(997,643),(202,1059),(613,1102),(1032,1092)]
def keeper(t):
    import bisect
    motion=[(5.12,0,181,209,.325,0),(5.56,1,184,219,.33,.045),(5.97,2,193,213,.34,.02),
       (6.28,3,200,209,.347,.01),(6.57,4,211,189,.367,-.1),(6.89,5,219,196,.37,0),
       (7.21,6,237,226,.39,.09),(7.39,7,249,242,.405,-.03),(7.91,7,265,239,.412,.013),
       (8.29,8,266,233,.399,0),(8.87,8,265,234,.396,0)]
    i=min(len(motion)-2,max(0,bisect.bisect_right(motion,t,key=lambda q:q[0])-1))
    row,nxt=motion[i:i+2]
    s=ramp(t,row[0],nxt[0])
    q=row[1] if s<.58 else nxt[1]
    x,y,k,a=lerps(row[2:],nxt[2:],s)
    tex,l,h=region(asset('goleiro'),shapes_by_row('goleiro',3,3)[q])
    px,py=KEEPER[q]
    ellipse(x,259,44+24*sin(s*pi)*.31,6,'123747')
    rendercel(tex,(x,y),k,a,1,(px-l,py-h))
def net(t):
    age=t-6.92
    # O pulso se propaga pelo tecido da rede, com amortecimento e atraso radial.
    def node(i,j):
        x=46+14*i;y=133+11*j
        p=(x,y)
        d=distance((307,155),p)
        z=age-d*.0018
        if z>0:
            amp=exp(-d/82)*exp(-z*3.47)*sin(z*16)*sin(pi*i/22)**.5*sin(pi*j/11)**.5
            return offset(p,53*amp,-36*amp)
        return p
    box(44,131,356,256,'112b48')
    for s in (-1,1):
        poly([(200+s*155,132),(200+s*155,255),(200+s*128,237),(200+s*128,145)],'264366')
    box(46,235,355,256,'126b60')
    for i in range(23):stroke([node(i,j) for j in range(12)],'7191ad',.68)
    for j in range(12):stroke([node(i,j) for i in range(23)],'527da8',.8)
    for c,w in ((INK,11),('b8cff1',8),(white,4)):
        stroke([(43,256),(43,129),(357,129),(357,256)],c,w)
    if 0<=age<1:
        f=clamp(age)
        for k in range(2):
            r=27+114*f-13*k
            crescent((311,150),r,4*f,4*f+5,4*(1-f),white if k else SUN)
        flare((311,150),104,'f8df7c',ease(.65,0,f))
def shot(t):
    arena(t,0,1)
    net(t)
    keeper(t)
    if t<6.92:
        q=ramp(t,5.17,6.92)
        p=lerps((54,337),(307,155),q)
        p=offset(p,42*sin(q*pi),-55*sin(q*pi))
        tail=offset(p,-123,91*(1-q))
        taper(p,tail,28,SUN)
        taper(p,offset(tail,12,-2),15,white)
        streaks(t,(305,149),'cafdff',int((1-q)*54),155,36)
        r=12+26*(1-q)**1.85
    else:
        z=t-6.92
        p=px(t,[(6.92,307,155),(7.03,331,146),(7.41,317,202),(7.65,310,241),(7.92,302,215),(8.25,300,242),(8.51,297,237),(8.75,296,242)])
        r=11
        if z>=1.12:
            ellipse(299,249,14,2,'143243')
    football(p,r,t*3.1)
    zoom=1+.22*span(t,5.58,6.97,7.23,8.48)
    art.im=surface(art.im,200-(zoom-1)*77,200+(zoom-1)*21,400*zoom,-.03*sin(t*pi/2)*ease(5.35,6.4,t))
    shake(t,3.8*bump(t,6.89,7.07,7.51)+2*bump(t,7.28,7.4,7.64))
def joy(t):
    slide=clamp((t-9.87)/2.46)
    arena(t,161*clamp((t-8.58)/1.44)+329*(2*slide-slide**2))
    if t<9.78:
        a=(t-8.58)
        q=math.floor(12*t)%4 if t<9.42 else 13
        p=(106+a*53,196-4*sin(6*pi*t)**2)
        ellipse(p[0],304,68,6,'174536')
        player(q,p,.721,.03)
        turf((p[0]-7,304),t)
    elif t<11.77:
        f=ease(9.78,11.77,t)
        p=(163+76*f,252-6*sin(14*t))
        ellipse(p[0],302,104,8,'115044')
        player(15,p,.72+.22*f,-.14+.24*f)
        turf(offset(p,-41,53),t,1-f*.65)
        for i in range(5):
            q=offset(p,-24,52-i*2.7)
            spark(q,offset(q,-220,-7),2,'eedb7b')
    else:
        k=ramp(t,11.77,13.43)
        q=12 if k<.13 else (13 if k<.31 else 14)
        p=(203-17*sin(8*k),204+10*cos(k*8))
        player(q,p,.62+.35*smooth(k),.056*cos(k*9))
        if q==14:
            h=offset(p,*rotated(35*(.62+.35*smooth(k)),-154*(.62+.35*smooth(k)),.056*cos(k*9)))
            star(*h,17,'ffe377',3*t)
            flare(h,48,SUN,.46)
    for i,a,j,b,v,r in seeds(79,152):
        z=(a+t*(.49+.31*r))%1
        p=(i*478-39+34*sin(4*t+b*12),z*449-34)
        k=.5+r
        if distance(p,(202,178))<90:continue
        color=[SUN,'0be682','157adf',white][int(4*j)]
        poly(trans([(-3,-2),(3,-2),(3,2),(-3,2)],*p,t*7+i*19,k,cos(t*6+b*33)*k),color)
def kickoff(t):
    t%=DUR
    if t<5.17:play(t)
    elif t<8.63:shot(t)
    elif t<13.36:joy(t)
    else:play(t-DUR)
    # Uma bandeira em primeiro plano limpa a tela para a comemoração e a nova jogada.
    for sec,d in ((8.63,1),(13.36,-1)):
        z=ramp(t,sec-.53,sec+.53)
        if not 0<z<1:continue
        x=200+d*(z-.5)*1220
        for j,c in enumerate(('096451','18be63',SUN,'184797','1a77ac')):
            width=340-61*j
            for i in range(0,400,4):
                xx=x+72*sin(i/97+3*z)+.27*(i-200)
                box(xx-width,i,xx+width,i+4,c)
    return finish(.18,177)
if __name__=='__main__':
    run_scene(kickoff,'arena_gol',DUR,4.59,[.6,2.4,3.4,4.6,5.22,5.79,6.52,6.96,7.37,8.19,9.21,10.36,11.30,12.41,12.94,14.4])

