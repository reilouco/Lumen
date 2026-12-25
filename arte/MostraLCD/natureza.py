from arte import *
def mountain(y,h,c,shift,seed=10):
    pts=[]
    for i,(r,*_) in enumerate(seeds(seed,121)):
        x=i*4
        v=x*.032+shift
        z=.42*cos(v+1.6)+.22*sin(v*1.7)+.09*sin(v*4.5-2)+.08*(r-.5)
        pts.append((x,y+h*z))
    poly(pts+[(480,460),(0,460)],c)
def pine(x,y,height,c):
    w=height*.19
    line((x,y-height),(x,y),c,height*.038)
    for i in range(5):
        d=(i+1)/6
        poly([(x,y-height*(1-i*.125)),(x-w*d,y-height*(.69-i*.145)),(x,y-height*(.72-i*.145)),(x+w*d,y-height*(.69-i*.145))],c)
def reflect(frame,h,t,colr,amount=.42):
    n=400-h
    y=Y[:n]+200
    s=tau*t
    warp=(np.sin(y*.715+2*s)+1.4*np.sin(y*.24-3*s)+.85*np.sin(y*1.91+s+X[:n]*.033))
    src=cv.remap(frame,X[:n]+200+warp*(1+y*.043),h-y*(h/400+.27)+np.cos(y*.14+X[:n]*.11-s)*1.76,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)
    shade=remap(y/n,*colr.split())
    frame[h:]=cv.addWeighted(src,amount,shade,1-amount,0)
    canvas(frame)
def bird(x,y,s,a,c):
    h=(.38+.53*sin(a))*s
    for side in (-1,1):
        stroke(bez((x,y),(x+side*.27*s,y-h*.96),(x+side*.63*s,y-h*1.42),(x+side*s,y-h*.66),9),c,max(.65,s*.18))
def lake(t):
    s=tau*t
    canvas(bg('332155 c65762 ffad72 ffdb95 ffc990',vertical=True))
    x=180+32*sin(s);y=146-49*cos(s)
    halo(x,y,160,'ff7335',.41);disc(x,y,47,'fff6bd')
    for j,(u,v,o,k,b,d) in enumerate(seeds(1,63)):
        px=(u*560+t*560)%560-80
        ellipse(px,54+106*v,10+b*42,1.3+2*o,mix('ffb281','ffd998',k))
    mountain(191,55,'b85358',1.8)
    mountain(196,45,'963d59',5.1)
    mountain(218,38,'622e55',5)
    mountain(228,24,'34244e',.4)
    for j in range(39):pine(j*11,238,12+16*abs(j-21)/21+sin(j*3)*7,'34244e')
    reflect(finish(),232,t,'ff9872 be506c 4d285a',.51)
    for j,(u,r,l,_,q,h) in enumerate(seeds(6,140)):
        yy=233+r*134
        X0=x+(u-.5)*(48+1.46*(yy-232))+10*sin(3*s+q*tau)
        line((X0-1-l*6,yy),(X0+1+l*6,yy),'ffedab' if abs(X0-x)<27 else 'e18582',.48+h)
    poly([(0,254),(46,277),(85,311),(158,329),(220,401),(0,401)],'201637')
    poly([(400,240),(329,312),(278,328),(218,401),(400,401)],'201637')
    for x0,y0,j in [(38,300,160),(83,333,119),(121,351,80),(314,365,110),(349,303,118),(394,271,177)]:pine(x0,y0,j,'18152f')
    for i in range(6):bird(((1-t)*558+29*i)%558-78,99+12*i+6*cos(s+2*i),6+i%3*2,s*8+i*2,'342144')
    return finish(.43,185,.019)
@memo(1)
def japan_base():
    canvas(bg('f5c99e ffe0b0 e2cec2 8679a1 764a7b',vertical=True))
    disc(250,126,69,'ec5653')
    for x,y,w in [(64,123,128),(313,158,209),(285,98,131),(58,69,116)]:
        for i in range(3):ellipse(x+32*cos(i*4),y-i*4,w*(1-i*.28),2.7,'ffe0b0')
    poly([(0,218),(89,168),(145,115),(168,115),(213,169),(268,205),(400,248),(0,248)],'645677')
    poly([(108,150),(145,115),(168,115),(200,153),(163,128),(181,160),(151,127),(123,163),(135,135)],'ffebd4')
    mountain(226,36,'443761',3)
    mountain(232,22,'322c4f',6)
    def gate(x,y,k):
        def z(p,c):poly(trans(p,x,y,0,k),c)
        for sign in (-1,1):
            u=sign*63
            z([(u-7,1),(u+7,1),(u+sign*7+10,155),(u+sign*7-10,155)],'411c36')
            z([(u-7,1),(u-1,1),(u+sign*7-1,155),(u+sign*7-10,155)],'d44436')
            z([(u-14,135),(u+15,135),(u+15,156),(u-14,156)],'291c35')
        z([(-101,0),(101,0),(94,13),(-94,13)],'b42d32')
        z([(-94,35),(94,35),(94,45),(-94,45)],'a6282f')
        z([(-9,10),(9,10),(9,36),(-9,36)],'692337')
        z([(-114,-19),(-67,-10),(67,-10),(114,-19),(102,-2),(57,3),(-57,3),(-102,-2)],'2e1934')
        z([(-8,11),(8,11),(8,31),(-8,31)],'f0a744')
    gate(209,103,1.)
    stroke(bez((0,10),(81,15),(50,49),(177,79)),'46213e',9)
    stroke(bez((83,54),(98,21),(128,45),(163,36)),'46213e',3)
    for u,r,l,m,q,h in seeds(212,100):
        p=(19+143*u,24+47*r+u*7)
        disc(*p,3+6*l,mix('cd416a','fff0c8',q))
    return finish()
def torii(t):
    s=tau*t
    reflect(japan_base().copy(),256,t,'ef7d81 cd8192 524271',.35)
    for i in range(17):
        x=(i*127)%400
        line((x-24+10*sin(s+i),258+7*i),(x+74+14*sin(s+i),258+7*i),'f8cab2',.94)
    for i,(u,r,l,k,g,h) in enumerate(seeds(7,74)):
        q=(t*(1+(i%3==0))+u)%1
        x=(r*440+153*q+23*sin(4*pi*q+u*9))%440-20
        y=-22+450*q
        ellipse(x,y,1.9+5*h,.8+2*l,'fff5db' if l>.36 else 'ff91a0',a=q*17+g*43)
    return finish(.2,216,.039)
def sail(t):
    v=tau*t
    canvas(bg('070e38 184577 469ca1 81a9aa',vertical=True));sky(t,160)
    halo(230,110,130,'9ddcca',.5)
    disc(230,110,63,'fff4c4');disc(252,94,58,'244870')
    for n in range(6):bird(98+n*17,116+20*cos(v+n*.3),8-3*cos(n),v*5+n,'b5eeea')
    mountain(223,58,'255772',4)
    def wave(x,y,i):
        return y+sin(x*.032-i*.4+v*(1+i%3))*9+4*cos(x*.055-v*2+i)
    def row(i,h,c,crest):
        a=[(x,wave(x,h,i)) for x in range(-4,408,3)]
        poly(a+[(407,415),(-4,415)],c)
        stroke(a,crest,1.75)
        for j in range(9):
            b=(15*j-i*11)%106
            stroke([(x,y+5+3*cos(i+j)) for x,y in a[b:b+8]],crest,.8)
    for i in range(4):row(i,218+i*10,mix('468b97','204b7d',i/3),'8ecec6')
    x=190+23*sin(v);y=wave(x,264,4)
    a=.13*sin(v*2)+.05
    def boat(ps,c):poly(trans(ps,x,y,a),c)
    boat([(-81,-11),(87,-11),(48,16),(-51,16)],'101a38')
    boat([(-63,-8),(75,-8),(58,-2),(-59,-2)],'ff9363')
    boat([(-11,-139),(-7,-139),(-5,0),(-11,0)],'37243a')
    boat([(-16,-123),(-70,-39),(-90,-17),(-17,-18)],'e56c55')
    boat([(-3,-135)]+bez((-2,-128),(54,-88),(31,-35),(81,-22))+[(-3,-16)],'ffefb9')
    boat([(5,-99),(29,-57),(34,-30),(5,-24)],'f8bb72')
    boat([(-9,-138),(-43,-130+6*cos(v*5)),(-9,-120)],'ff544f')
    for i in range(4,11):row(i,260+(i-4)*23,mix('124673','050e37',(i-4)/6),mix('8ee4c7','1f6c93',(i-4)/6))
    return finish(.41,175,.022)
def medusa(t):
    a=tau*t
    canvas(bg('264973 101948 0c0b27 020416',160,52,364))
    for j,(u,l,o,k,b,c) in enumerate(seeds(8,145)):
        px=u*400+7*sin(a+b*12);py=(l*420-t*420)%420-10
        disc(px,py,.45+3*k**5,fade('8ddefe',b*.7+.1),.6)
    def jelly(x,y,size,q,color):
        w=size*(1+.13*sin(q));h=size*(1-.09*sin(q))
        for j in range(19):
            u=(j-9)/9
            p=[]
            for n in range(42):
                z=n/41
                X=x+73*u*w+(4+z*14)*size*sin(9*z-q+j*.29)+13*size*sin(4*z-q*.5+j*.25)*z
                Y=y+(z*(187-73*abs(u))+7*cos(q+4*u))*size
                p.append((X,Y))
            stroke(p,mix('562975',color,.34+.63*cos(4*j)**4),size*(.84+3*cos(j*2.7)**8))
        for j in range(21):
            b=j/20
            ellipse(x,y,86*w*(1-.76*b),88*h*(1-.88*b),mix(color,'170f42',.58+.39*b),a=0,start=180,end=360)
        for j in range(11):
            u=(j-5)/5
            stroke(bez((x,y-86*h),(x+u*66*w,y-78*h),(x+u*79*w,y-36*h),(x+u*86*w,y)),mix('7754c2',color,(j%4)/4),size*.86)
        ellipse(x,y,86*w,88*h,color,2*size,0,180,360)
        for i in range(15):
            u=i/14*2-1
            r=(10+1.7*cos(q+6*u))*size
            disc(x+u*79*w,y+6*h*cos(3*u),r,mix(color,'6c4ac9',.48))
            disc(x+u*79*w,y+6*h*cos(3*u),r,color,1.3)
        halo(x,y-38*h,111*size,color,.39)
        for j in range(6):disc(x+w*(j-3)*13,y-22*h-7*cos(j*3),size*2,'fff0ff')
    jelly(334,109+23*sin(a),.34,a*2,'6ccfff')
    jelly(52,224-16*sin(a*2),.42,a*2+2,'60e5ff')
    jelly(202+21*cos(a),145+22*sin(a*2),1.05,2*a,'f68ded')
    return finish(.98,78)
@memo(1)
def bosque():
    canvas(bg('c9ed97 318780 135562 0a2335 061121',219,180,219))
    for j in range(3):
        for i,(u,s,k,o,q,h) in enumerate(seeds(41+j,24-j*5)):
            x=400*u
            if abs(x-204)<65+j*22:continue
            w=(2.8+9*k)*(1+j*.72)
            c=mix('217170','080f23',min(.99,.29*j+.15+.33*h))
            line((x,351),(x+(u-.5)*68,-20),c,w)
            for m in range(5):
                y=121-m*21+k*129
                stroke([(x+(u-.5)*31,y),(x+21*sin(m*3+i),y-38),(x+57*sin(m*3+i),y-56)],c,w*.22)
                disc(x+53*sin(m*3+i),y-63-q*69,14+29*s,c)
        mountain(223+j*39,24+20*j,mix('21595a','071a26',j*.46),j*3.1)
    # Silhueta de cervo na clareira
    c='0c2930'
    ellipse(197,218,36,19,c,a=-.05)
    poly([(208,222),(229,171),(246,173),(228,221)],c)
    ellipse(242,176,17,9,c,a=.35)
    for i in (-1,1):
        x=196+22*i
        for sign in (-1,1):stroke([(x,222),(x+sign*7,247),(x+sign*11+4*i,273)],c,5)
        poly([(236,175),(237+i*16,157),(235+i*6,171)],c)
        stroke([(235,172),(236+i*17,148),(234+i*21,122)],c,3)
        for d in (0,1):stroke([(235+i*(15+d*3),149-d*12),(238+i*(25+6*d),141-18*d),(237+i*(28+6*d),129-18*d)],c,2)
    disc(247,175,1.8,'ffe198')
    mountain(282,48,'071621',1)
    for i in range(100):
        x=i*4
        line((x,310),(x+cos(i*4)*10,262+25*cos(i*3)),'071621',2)
    return finish(grain=.015)
def forest(t):
    canvas(bosque())
    for i,(u,r,l,q,b,h) in enumerate(seeds(65,107)):
        s=tau*t
        x=u*400+(5+h*8)*cos(s+l*tau)
        y=r*354+34+19*sin(s*(i%2+1)+q*tau)
        k=.5+.5*cos(s*(i%3+1)+l*17)
        if i%3==0:halo(x,y,10+11*h,'bef33f',k*.69)
        if k>.32:disc(x,y,(.6+1.7*h)*k,fade('eaff97',.6+.4*k))
    return finish(.52,114)
def koi(t):
    v=tau*t
    canvas(bg('326677 123646 071626'))
    for i in range(10):
        z=(i*.213+t)%1
        x,y=polar(i*2.4,110+55*cos(i*3))
        disc(x,y,3+41*z,mix('5b9598','153440',z),.76)
    for j in range(2):
        a=v+j*pi+.12*sin(2*v)
        x,y=polar(a,85+6*sin(3*v))
        def p(l,m):return polar(a+pi/2,m,*polar(a,l,x,y))
        white='fff1d2' if j==0 else 'ffc553'
        def q(i):
            z=i/52
            return -33*z*z+22*z*sin(v*5-z*5),44-z*134
        end=q(52)
        for side in [-1,1]:
            fins=[p(*end),p(end[0]+side*29,end[1]-38),p(end[0]+side*5,end[1]-29)]
            poly(fins,white)
            fin=[p(16*side,13),p(45*side,-6),p(39*side,-22),p(15*side,-17)]
            poly(fin,white)
            for k in range(4):line(fin[0],p(42*side,-6-k*4),'f59550',.75)
        for i in reversed(range(53)):
            z=i/52;cx,cy=q(i)
            r=4+23*(1-z)**.81*(.68+.54*sin(pi*z*1.62))
            c=white if i<9 or i in range(19,31) or i>43 else ('ee5230' if not j else 'ba321d')
            dot(p(cx,cy),r,c)
            if i in (0,12,24):dot(p(cx-6,cy),r*.41,'f84a2a' if not j else '321c26')
        stroke([p(*q(i)) for i in range(15,46)],'fdd692',2.4)
        for side in [-1,1]:
            dot(p(13*side,49),3.7,'322432')
            dot(p(13*side,50),1,'ffffff')
    for j in range(6):
        x,y=polar(j*2.67+.12*sin(v),166)
        ellipse(x,y,27,17,'317466',a=j)
        for k in range(7):
            p=polar(k*tau/7+.2*sin(v),10,x,y)
            ellipse(*p,10,5,'ffd3ca' if k%2 else 'ff948b',a=k*tau/7+.2*sin(v))
        disc(x,y,5,'ffcd5c')
    return finish(.25,193,.025)
ITEMS={'alvorada':(lake,12,.14),'torii':(torii,10,.37),'vela':(sail,10,.45),'medusa':(medusa,8,.35),'bosque':(forest,10,.5),'koi':(koi,12,.62)}
if __name__=='__main__':run(ITEMS,'natureza')
