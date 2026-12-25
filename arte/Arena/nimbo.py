"""Reino de Nimbo · jogo de plataforma em pixel art, desenhado na grade de 200 × 200."""
from palco import *
DUR=16
PAL='251346'
nut='4a213a'
iv='fff6cf'
hi='fffdee'
peach='ffa64a'
red='e64440'
lime='aff856'
lag='0e7e80'
def rgb(c):return col(c)
def rect(x,y,w,h,c):
    x=round(x);y=round(y)
    if w<1 or h<1:return
    brush.rectangle((x,y,x+round(w)-1,y+round(h)-1),fill=rgb(c))
def seg(p,q,c,w=1):brush.line([*map(round,p),*map(round,q)],rgb(c),width=int(w))
def ell(x,y,rx,ry,c):
    x,y=round(x),round(y)
    brush.ellipse((x-rx,y-ry,x+rx,y+ry),rgb(c))
def form(points,c):brush.polygon([(round(x),round(y)) for x,y in points],rgb(c))
def plus(x,y,r,c):
    r=int(r)
    if not r:return
    rect(x-r,y,r*2+1,1,c);rect(x,y-r,1,2*r+1,c)
    if r>2:rect(x-1,y-1,3,3,c)
def puff(x,y,k,d,base):
    nodes=[(-46,0,9),(-36,-3,13),(-24,-8,17),(-10,-12,23),(5,-7,16),(15,-5,18),(27,-2,11),(37,1,8)]
    for i,(l,v,r) in enumerate(nodes):
        ell(x+l*k,y+v*k,int(r*k),int(r*k),base)
    for i,(l,v,r) in enumerate(nodes):
        ell(x+(l-2)*k,y+(v-4)*k,max(1,int(r*k-2)),max(1,int(r*k-2)),d)
    rect(x-49*k,y+1,93*k,7*k,base)
    rect(x-62*k,y+4,30*k,2,d)
    rect(x+18*k,y+9,34*k,2,d)
def banner(x,y,t,k,shade):
    seg((x,y),(x,y-18*k),shade,max(1,int(2*k)))
    for i in range(round(16*k)):
        yy=y-17*k+1.6*sin(i*.36-t*tau*2)
        rect(x-i,yy,1,round(6*k-i*.22),red if i<9 else 'ae2953')
def mill(x,y,t,k):
    outline='514574'
    def p(i,j):return x+i*k,y+j*k
    form([p(i,j) for i,j in [(-14,0),(-8,-44),(8,-44),(14,0)]],outline)
    form([p(i,j) for i,j in [(-12,0),(-6,-45),(5,-41),(8,0)]],'ffe5b5')
    form([p(i,j) for i,j in [(0,-63),(-15,-40),(15,-40)]],outline)
    form([p(i,j) for i,j in [(0,-61),(-12,-42),(6,-42)]],'df4151')
    rect(*p(-5,-19),8*k,19*k,outline)
    rect(*p(-4,-10),6*k,k,'ffa252')
    for s in (-1,1):rect(*p(6*s-2,-30),3*k,6*k,'664977')
    for i in range(4):
        a=t*tau*5/DUR+i*pi/2
        q=p(0,-39);pts=trans([(3,0),(36,0),(36,7),(14,10),(12,2)],*q,a,k)
        form(pts,outline)
        form(trans([(14,1),(34,1),(34,6),(15,8)],*q,a,k),'ffefcf')
        seg(q,pts[1],outline,max(1,round(2*k)))
    ell(x,y-39*k,int(5*k),int(5*k),outline)
    ell(x-1,y-40*k,int(2*k),int(2*k),'ffcd4a')
def city(p,y,k,n,c):
    for j in range(n):
        xx=p+j*13*k
        top=y-k*(18+22*cos(j*22))
        w=9+int(4*sin(j*77)**2)
        rect(xx,top,12*k,y-top+23,c)
        form([(xx-2,top),(xx+(w/2)*k,top-12*k),(xx+w*k+3,top)],c)
        for h in range(2):rect(xx+3*k,top+6+9*h,2,4,'a6f9ff')
def horizon(t,u,cam):
    dusk=span(t,5.3,7.65,10.96,12.7)
    # Céu e superfícies ao fundo avançam em velocidades diferentes.
    for y in range(0,200,3):
        rect(0,y,200,3,mix(mix('306ecf','74379e',dusk),mix('8bfff6','ffe185',dusk),y/114))
    sun=(132+12*sin(u),43+4*cos(u))
    ell(*sun,29,29,'83e6eb');ell(*sun,26,26,'ffe791');ell(*sun,24,24,'fff7bd')
    for i in range(4):
        rect(sun[0]-29,sun[1]+6+i*5,58,i+1,'8ae5ec')
    for j in range(7):
        x=(j*58-406*t/DUR)%406-88
        if -73<x<277:puff(x,69+21*cos(j*71)+cam*.14,.63,mix('f9ffff','fff7b2',dusk),mix('b2e8fc','ffac9f',dusk))
    for j in range(5):
        x=(j*98-490*t/DUR)%490-80
        if -79<x<255:
            y=107+cam*.23+9*cos(j*50)
            city(x,y,.76,5,'5d9cca')
            form([(x-12,y+7),(x+50,y-4),(x+66,y+28),(x+12,y+63)],'6c9bc8')
    for i in range(8):
        x=(i*78-624*t/DUR)%624-112
        if -110<x<291:puff(x,142+15*sin(i*8+2*u)+cam*.33,1.03,mix('b7f5ff','ffccad',dusk),mix('69cddd','b780bc',dusk))
    for i in range(4):
        x=(128+i*190-760*t/DUR)%760-75
        if -70<x<275:
            y=113+cam*.44+11*cos(i*4)
            if i%2==0:mill(x,y,t,.81)
            else:
                city(x-20,y,.7,4,'485d99')
                banner(x+4,y-32,t,.8,PAL)
            form(trans([(-44,2),(-29,13),(-24,23),(-14,23),(-3,37),(14,19),(21,19),(35,3)],x,y),'525e9b')
            form(trans([(-44,3),(6,3),(-7,13),(-14,16),(-18,10),(-27,13)],x,y),'6684bc')
            for j in range(4):
                ell(x-30+j*18,y,13,6,'308c81')
                ell(x-30+j*18,y-3,11,5,'63cc79')
            rect(x-13,y-4,9,119,'46b9dc')
            rect(x-12,y-4,4,112,'bbf7f4')
            for j in range(5):rect(x-12+j%9,y+((t*105+j*18)%84),3,9,'efffef')
    for j in range(5):
        x=(j*102-1020*t/DUR)%510-92
        if -72<x<280:puff(x,194+7*sin(j*14),1.25,'dbfbfa','90d9f8')
    for j,b,i,d,e,f in seeds(73,24):
        x=(j*235+t*235/DUR)%235-17
        y=b*172
        plus(x,y,1+sin(e*24+u*5),iv)
HEIGHTS=[143,124,145,131,119,150,126,142]
def floor(i):return HEIGHTS[i%8]
def jump(t):
    i=math.floor(t*.5)
    v=t-i*2;a=floor(i);b=floor(i+1)
    left=.55;right=1.48
    if i%8 in (2,5):left=.42;right=1.62
    z=ramp(v,left,right)
    h=37+8*cos(7*i%56)
    double=i%8 in (2,5)
    y=lerp(a,b,z)-4*z*(1-z)*h
    if double:
        # Duplo salto com novo impulso na descida.
        if z<.5:
            d=z*2
            y=a-120*d+96*d*d
        else:
            d=z*2-1
            y=lerp(a-24,b,d)-152*d*(1-d)
    return y,z,double
def ledge(x,y,w,i,u):
    left=round(x-w);r=round(x+w)
    rect(left+3,y+1,2*w-6,70,'4a3b71')
    for j in range(11):
        a=left+5+j*13
        if a<-19 or a>207 or a>r-7:continue
        for n in range(4):
            q=y+9+12*n
            rect(a,q,12,11,'80516a')
            rect(a+1,q+7,11,4,'6d4161')
            rect(a+2,q+2,3+int(7*sin(j*n)**2),2,'a76861')
            if (n+j+i)%3==1:
                form([(a+5,q+1),(a+10,q+5),(a+6,q+10),(a+1,q+5)],'492d58')
                rect(a+4,q+4,3,3,'ca814d')
    for j in range(0,2*w,4):
        a=left+j
        if a<-18 or a>204:continue
        v=6+round(6*cos(j*517)**2)
        rect(a,y,5,v+3,'21566b')
        rect(a,y+1,5,v,'15aa72')
        rect(a,y,5,4+(j%3),'69dc44')
        rect(a,y,5,2,'d4fd74')
        if j%7==0:
            rect(a,y+6,3,19,'138065')
            for n in range(3):rect(a+(n%2)*4-2,y+7+n*6,5,4,'4fcb54')
        if j%5==1:
            seg((a,y-1),(a-2+2*sin(8*u),y-6),'3c8d46')
            plus(a-1,y-6,2,'ff4393' if j%2 else hi)
            rect(a-1,y-6,1,1,'ffbe36')
    if i%4==0:banner(x-43,y,u*DUR/tau,1.26,'825257')
def gem(x,y,v,kind):
    c1,c2,c3=[('7c1d69','ff3082','ff89c0'),('1831a7','16c5ff','75f8fb'),('b24d28','ff9e0a','fff458')][kind]
    w=round(4+3*sin(v)**2)
    def draw(g,h,c):form([(x-g,y-2),(x-g+2,y-h),(x+g-2,y-h),(x+g,y-2),(x,y+h+1)],c)
    draw(w,7,PAL);draw(w-1,6,c1);draw(w-2,5,c2)
    form([(x-w+2,y-2),(x,y-5),(x+2,y-2),(x,y+5)],c3)
    seg((x-w+2,y-2),(x+w-2,y-2),iv)
    rect(x-1,y-4,2,2,hi)
    if cos(v)>.58:plus(x-4,y-5,2,hi)
def bird(x,y,t):
    v=sin(t*tau*6)
    for s in (-1,1):
        form([(x,y),(x+19*s,y-9*v),(x+11*s,y+5),(x,y+4)],PAL)
        form([(x,y+1),(x+15*s,y-7*v),(x+11*s,y+3),(x,y+4)],'c753df')
    ell(x,y,8,7,PAL);ell(x,y-2,7,5,'9f37bd')
    rect(x-7,y,12,3,nut);rect(x-6,y,3,2,'ffaa14');rect(x,y,2,2,'ffaa14')
    for s in (-1,1):form([(x+s*4,y-4),(x+s*9,y-11),(x+s*8,y-2)],'64177b')


def fox(x,foot,t,z,double):
    walk=t*tau*3
    flying=0<z<1
    step=0 if flying else sin(walk)
    ground=foot
    foot=round(foot-(0 if flying else 4*abs(sin(walk))))
    y=foot-11
    # Cauda articulada, branca na ponta, e cachecol ao vento.
    c='f57921'
    tail=[]
    for j in range(12):
        h=y-2-5*sin(j*.46)-j*.53+3*cos(t*13*pi-j*.48)
        tail.append((x-5-j*1.83,h))
    for j,(xx,yy) in enumerate(tail):ell(xx,yy,5-j//5,5-j//5,PAL)
    for j,(xx,yy) in enumerate(tail):
        r=4-j//5
        ell(xx,yy,r,r,iv if j>=8 else c)
        rect(xx,yy-r,2,1,hi if j>=8 else 'ffb839')
    cape=[]
    for j in range(20):
        cape.append((x-3-j,y-9-3*sin(walk*2-.41*j)-j*.23))
    for j,(xx,yy) in enumerate(cape):rect(xx,yy,1,6 if j<17 else 4,'aa244b')
    for j,(xx,yy) in enumerate(cape):rect(xx,yy+1,1,3,'ff3650')
    for i in (-1,1):
        xt=x+i*(10*step+2 if not flying else 8)
        yt=foot-3-(0 if flying else 3*max(0,-i*cos(walk)))
        if flying and i==1:yt-=3+4*sin(z*pi)
        if flying and i==-1:yt-=3*abs(cos(z*tau))
        seg((x,y),(xt,yt),PAL,6)
        seg((x,y),(xt,yt),'d75619',4)
        rect(xt-3,yt-2,9,5,PAL)
        rect(xt-2,yt-1,7,2,'3169bd')
        rect(xt,yt+1,5,1,iv)
    ell(x,y-2,8,8,PAL);ell(x,y-2,7,7,'22639b')
    rect(x+1,y-6,5,9,'88efff')
    rect(x-7,y+1,14,3,'553051')
    rect(x+4,y+1,3,3,'ffde3d')
    for s in (-1,1):
        px=x+s*(9*step-2 if not flying else 10)
        py=y-2-(4+7*sin(z*tau))*(s==1 and flying)-4*abs(step)
        seg((x,y-6),(px,py),PAL,6);seg((x,y-6),(px,py),c,4)
        ell(px,py,4,3,PAL);ell(px,py-1,3,2,iv)
    rect(x-9,y-12,17,6,'ac1f39');rect(x-9,y-12,17,4,'ff4336')
    # Cabeça de raposa aviadora. Óculos turquesa levantados, orelhas e focinho.
    xx=x+2; yy=y-20+(1 if flying and z>.53 else 0)
    for s in (-1,1):
        form([(xx+s*10,yy-3),(xx+s*13,yy-16),(xx+s*1,yy-8)],PAL)
        form([(xx+s*9,yy-4),(xx+s*12,yy-13),(xx+s*3,yy-7)],c)
        form([(xx+s*8,yy-5),(xx+s*10,yy-10),(xx+s*5,yy-6)],'ff957d')
    ell(xx,yy,13,11,PAL);ell(xx,yy,12,10,c)
    ell(xx+4,yy+4,12,6,PAL)
    ell(xx+4,yy+4,11,5,iv)
    form([(xx-12,yy-2),(xx-5,yy+1),(xx+4,yy+5),(xx-7,yy+8),(xx-11,yy+5),(xx-8,yy+4)],iv)
    rect(xx+12,yy+1,5,3,PAL);rect(xx+12,yy+1,2,1,'936056')
    rect(xx-10,yy-6,21,3,nut)
    for m in (-4,6):
        ell(xx+m,yy-7,5,4,PAL);ell(xx+m,yy-7,4,3,'0f90a6')
        rect(xx+m-2,yy-9,5,2,'6cffff');rect(xx+m-2,yy-9,2,2,hi)
    blink=0<(t+.31)%3.2<.079
    for m in (1,9):
        rect(xx+m,yy-2 if not blink else yy+1,3,5 if not blink else 1,PAL)
        if not blink:rect(xx+m+1,yy-2,1,2,hi)
    seg((xx+7,yy+5),(xx+11,yy+5),PAL)
    rect(xx+6,yy+4,1,1,PAL)
    rect(xx-4,yy+3,3,2,'ffb495')
    if not flying:
        for i in range(3):
            off=(i/3+3*t)%1
            r=round((1-off)*3)
            ell(x-12-27*off,ground-6*off-1,r,r,hi)
    if double and .5<z<.78:
        a=(z-.50)/.28
        for i in range(13):
            r=4+31*a
            plus(x-74*(z-.5)+r*cos(i*tau/13),foot+82*(z-.50)+.3*r*sin(i*tau/13),3*(1-a),iv)

def winged(x,y,t):
    for s in (-1,1):
        for j in range(3):
            point=(x+s*7,y+j*3)
            endpoint=(x+s*(22-3*j),y-6+3*j+6*sin(8*t*pi))
            seg(point,endpoint,PAL,6)
            seg(point,endpoint,'96e9ff',4)
            seg(point,offset(endpoint,0,-1),iv,3)
    for r,c in [(12,PAL),(10,'8051e0'),(8,'e862ff'),(5,hi)]:
        form(regular(4,r,t*4*pi,x,y),c)
    plus(x+6,y-6,4,hi)

def kingdom(t):
    global brush
    t%=DUR
    pic=Image.new('RGB',(200,200))
    brush=ImageDraw.Draw(pic)
    v=tau*t/DUR
    y,z,double=jump(t)
    cam=(143-y)*.34
    horizon(t,v,cam)
    X0=83+5*sin(v*3)
    power=span(t,5.24,5.40,11.46,12.12)
    idx=math.floor(t/2)
    for i in range(idx-1,idx+3):
        x=X0+(2*i-t)*90
        if not -99<x<285:continue
        ledge(x,floor(i)+cam,64 if i%8 not in (2,3,5,6) else 59,i%8,v)
        if i%4 in (1,3):
            bird(x+88,floor(i)*.42+floor(i+1)*.58+cam-6+5*sin(6*v+2*i),t)
    for i in range(idx-1,idx+2):
        for j in range(3):
            when=2*i+.68+.32*j
            target=jump(when)[0]-26
            dt=t-when+.06
            x=X0+(when-t)*90
            if dt<0:
                if i%8 in (2,5) and j==2:winged(x,target+cam,t)
                else:gem(x,target+cam,t*8*pi+j,(j+i*3)%3)
            elif dt<.49:
                k=dt/.49
                for n in range(8):
                    a=tau*n/8+3*k
                    p=(x+24*k*cos(a),target+cam+24*k*sin(a)-24*k)
                    plus(*p,3*(1-k)+1,hi if n%2 else 'ffed50')
                plus(x,target+cam-37*k,4*(1-k),hi)
    if power:
        for j in range(66):
            here=jump(t-j/100)[0]
            for h,c in enumerate(('ff2870','ff902e','fff238','91ef46','66edff','7960da')):
                rect(X0-j-6,here+cam-24+h*2,2,2,mix('f4f3fc',c,(1-j/78)*power))
        for j in range(11):
            a=t*3.1+j*tau/11
            plus(X0+29*cos(a),y+cam-22+29*sin(a),power*(2+sin(t*12+j)),hi)
    fox(X0,round(y+cam),t,z,double)
    for a,b,h,d,k,q in seeds(73,24):
        x=(a*311-t*311*6/DUR)%311-56
        yy=193-b*17+2*cos(v*5+d)
        seg((x,yy+14),(x-7+5*cos(8*v+3*k),yy-4*h),'114562',3)
        if k>.5:plus(x-4,yy,2,'ff6684')
    return cv.resize(np.asarray(pic),(400,400),interpolation=cv.INTER_NEAREST)
if __name__=='__main__':
    run_scene(kingdom,'arena_nimbo',DUR,7.19,[.01,.57,.99,1.34,2.77,3.23,4.96,5.31,7.99,9.20,11.27,14.68])

