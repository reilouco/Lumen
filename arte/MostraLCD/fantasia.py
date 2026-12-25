from arte import *
from cosmos import dust
from natureza import reflect,mountain
def dragon(t):
    s=tau*t
    canvas(bg('a73821 631318 220e1a'))
    disc(200,200,94,'ffb740');disc(200,200,88,'ffdb6b')
    for j in range(13):
        y=j*16+93
        # A bruma corre de uma borda à outra.
        u=(j*173+562*t)%562-105
        ellipse(u,y,65,3,'e57232')
    ink='1d1624';gold='f9b94e';green='21847a'
    def p(i):
        z=i/135
        a=-1.24*pi+z*1.83*pi+.24*sin(s)
        r=115+26*sin(2.42*a+2*s)+13*cos(3*s+6*a)
        return polar(a,r)
    for i in range(128,-1,-1):
        a,b=p(i),p(i+1);v=atan2(b[1]-a[1],b[0]-a[0])
        w=7+22*(1-i/135)
        if i%2==0:
            poly(trans([(0,-w),(-w*.8,-1.62*w),(w*.42,-.8*w)],*a,v),'ff8335')
        dot(a,w,ink);dot(a,w-2,green if i%3 else '318d76')
        dot(polar(v-.41*pi,w*.72,*a),w*.14,'97cd8b')
        dot(polar(v+.45*pi,w*.77,*a),w*.21,gold)
    head=p(0)
    angle=atan2(head[1]-p(1)[1],head[0]-p(1)[0])
    def pts(xy):return trans(xy,*head,angle)
    def pt0(x,y):return pts([(x,y)])[0]
    for k in (-1,1):
        stroke(pts([(-6,16*k),(-36,38*k),(-54,32*k),(-75,47*k)]),gold,5)
        stroke(pts([(-45,34*k),(-48,52*k),(-55,56*k)]),gold,3)
        poly(pts([(1,12*k),(-14,42*k),(-16,29*k),(-41,40*k),(-24,17*k),(-55,12*k),(-19,2*k)]),'ec4d25')
    shape=pts([(-27,-24),(4,-28),(26,-15),(57,-16),(62,-6),(56,12),(30,14),(6,26),(-30,20),(-15,0)])
    poly(shape,green);stroke(shape,ink,3,True)
    for k in (-1,1):
        dot(pt0(12,13*k),7,'ffe897');dot(pt0(15,13*k),3,ink)
        stroke(pts([(-13,24*k),(1,23*k),(22,18*k)]),gold,5)
        dot(pt0(52,9*k),3,ink)
        stroke(pts(bez((47,8*k),(68,36*k),(21,73*k),(-22,53*k+14*sin(3*s)))),'ffea8b',1.8)
    poly(pts([(-6,0),(30,-5),(43,0),(24,5)]),'73c085')
    pearl=polar(s,19)
    dot(pearl,18,'fffdd4');halo(*pearl,68,'ffb542',.75)
    return finish(.34,190,.035)
def tsuru(t):
    v=tau*t
    canvas(bg('352858 925485 ee9390 ffbf9c f47766',vertical=True));sky(t,100)
    disc(207,181,104,'ffcaae')
    mountain(288,31,'b55372',.43)
    reflect(finish(),292,t,'fc979c 994373 5d3359',.4)
    for i in range(5):ellipse(200,326,33+21*i+12*sin(v*2+i),4+4*i,'fca99d',1)
    x=192+19*sin(v);y=212+10*cos(v*3)
    a=.07*sin(2*v);flap=sin(v*3)
    def piece(coords,c):poly(trans(coords,x,y,a),c)
    # As asas usam a dobra do corpo como articulação.
    piece([(-34,13),(-21-31*flap,-118+45*flap),(58,-20),(29,26)],'c8748c')
    piece([(-35,14),(-21-31*flap,-118+45*flap),(7,-11)],'ffebd4')
    piece([(-7,-8),(-147,-34),(-37,31)],'f8a5a4');piece([(-147,-34),(-42,10),(24,23)],'ffd6c4')
    piece([(0,23),(73,-69),(114,-81),(87,-43),(57,38)],'ffefdd')
    piece([(30,36),(114,-81),(57,38)],'b8537a')
    piece([(114,-81),(150,-43),(99,-60)],'fc7a88')
    piece([(-62,9),(12,-23),(73,16),(15,47)],'fff7ed')
    piece([(15,47),(42,3),(73,16)],'dc758c')
    piece([(-62,9),(15,47),(5,13)],'de8aa4')
    tip=(-109-29*flap,-17+96*flap)
    piece([(-44,11),tip,(6,-12),(33,29)],'fff0ea')
    piece([(-44,11),tip,(-21,2)],'feabb2')
    piece([(-21,2),tip,(33,29)],'ffc5be')
    piece([(6,-12),tip,(33,29)],'fffefa')
    for i,(u,r,l,k,g,h) in enumerate(seeds(1,38)):
        z=(r+t)%1
        ellipse((400*u+18*sin(8*z+u*5))%400,z*440-20,1+6*k,.8+l,'ffe8b5',a=4*pi*z+v)
    return finish(.26,224,.018)
@memo(1)
def seamless_fire():
    # Mistura vertical das texturas para suavizar a emenda.
    h=(1-np.cos((Y+200)*tau/400))*.5
    z=dust(33,6)*h+np.roll(dust(59,6),200,axis=0)*(1-h)
    return np.concatenate([z,z,z])
def fire(t):
    s=tau*t;h=(Y+114)/260
    pulse=cv.remap(seamless_fire(),X*.83+202+19*cos(s),Y*.94+200+800*t,cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT)
    outer=np.sqrt(clip(h))*(.9+.08*np.sin(s*3))*(1.3-clip(h-.86)*4)
    pos=X+27*np.sin(Y*.038-s*2)*(1-h)+12*np.cos(Y*.061-s*3)+23*pulse
    mag=clip((outer-np.abs(pos)/124)*1.13+.12*pulse)*clip((Y+175)/88)*clip((Y-179)/-36)
    field=remap(mag,'080518','3e1230','b51d25','f74316','ff9526','ffdc53','fff9b7')
    canvas(field)
    for i,(a,b,c,h,j,u) in enumerate(seeds(432,119)):
        p=(a+t*(2+i%4))%1
        if p<.05:continue
        x=b*270+70+14*sin(7*p+6*c)
        y=410-p*439
        line((x,y),(x+1,y+1+8*j),fade('ffb550',.98-.77*p),.75+h)
    return finish(.31,170)
def alchemy(t):
    v=t*tau
    canvas(bg('293d54 161731 0c071b',200,218,206))
    sky(t,90)
    for j in range(3):ellipse(200,337,118+18*j,21+j*6,'226573',2.4)
    x=200;y=222+12*sin(v)
    halo(x,y,172,'118c78',.71)
    disc(x,y,97,'6aacbd')
    disc(x,y,93,'112e46')
    box(164,y-153,236,y-72,'6aacbd');box(168,y-151,232,y-69,'112e46')
    # Nível e bolhas limitados ao vidro.
    for i in range(-92,92):
        h=sqrt(max(0,92*92-i*i));top=6*sin(.037*i+v*3)-14
        if top>h:continue
        line((x+i,y+max(-h,top)),(x+i,y+h),mix('0b817c','13deb0',h/92),1.2)
    stroke([(x+i,y-14+6*sin(.037*i+v*3)) for i in range(-87,88)],'8effcb',4)
    for i,(a,b,c,h,j,u) in enumerate(seeds(3,62)):
        q=(u+t*(i%3+1))%1
        px=(a-.5)*140;py=(1-q)*sqrt(82*82-px*px)-16
        disc(x+px+sin(q*14)*3,y+py,(.8+6*j**3)*sin(pi*q),'cdffab',1.8)
    ellipse(x,y,80,81,'e3ffff',7,0,196,231)
    ellipse(x,y,86,86,'90ffdc',3,0,6,66)
    box(171,y-166,229,y-134,'71404d')
    for i in range(7):box(172+i*8,y-166,178+i*8,y-137,mix('cb7541','ffb968',i%3*.45))
    box(159,y-138,241,y-119,'81acc6');box(163,y-135,237,y-124,'40658b')
    line((176,y-114),(176,y-91),'e7fcff',4)
    line((165,y-115),(236,y-108),'c59252',3);line((217,y-113),(250,y-63),'c59252',2)
    star(250,y-54,18,'ffea7a',.17*cos(v*3),5,.51)
    for i in range(7):
        a=i*tau/7+.26*sin(v);p=polar(a,134+14*sin(v*3+i))
        star(*p,7+4*sin(4*v+i),'93ffec',a)
    return finish(.67,118)
def glyph(t):
    v=t*tau
    canvas(bg('433564 172143 040c20'))
    gold='ffc555';aqua='8cf4eb'
    for i in range(52):
        a=i*tau/52+v/4
        line(polar(a,165),polar(a,184 if i%13 else 192),gold,1.3)
    for j in (104,111,118,158,166,185):disc(200,200,j,gold,1.24)
    for j in (0,1):
        p=regular(3,149,-v/3+j*pi)
        stroke(p,aqua if j else gold,3,True)
        for q in p:dot(q,7,gold,2)
    for i in range(12):
        a=i*tau/12+v
        p=polar(a,126)
        dot(p,17,'162341');dot(p,17,gold,2)
        for k,r in enumerate(seeds(i+14,4)):
            lines=[(-7,8),(0,0),(7,-8),(-7,-8),(7,8),(0,-9),(0,9)]
            stroke(trans([lines[int(7*r[0])],lines[int(7*r[1])]],*p,a),aqua,2.4)
    for j in range(4):
        ellipse(200,200,82,35,'cedcff',2.,v+j*pi/4)
    disc(200,200,37,'19113c');star(200,200,35,'ffe683',v,8,.35)
    halo(200,200,98,'a074ef',.55+.21*cos(v*2))
    return finish(.7,141)
def crystal(t):
    v=t*tau
    canvas(bg('3443ad 181249 050921'));sky(t,280)
    for j in range(4):
        a=(v/tau*3+j*.25)%1
        ellipse(200,321,42+92*a,8+14*a,fade('697df5',1-a),2.3)
    for x in (-1,1):
        for j in range(3):
            u=200+x*(107+j*26);y=225+22*cos(.4*j+v)+32*j
            z=11+4*sin(j+v)
            poly([(u-z,y),(u,y-34),(u+z,y),(u,y+21)],'9376ff')
            poly([(u-z,y),(u,y-34),(u+z*.44,y)],'d3d4ff')
    s=sin(.33*cos(v*2));c=sqrt(1-s*s)
    cy=177+14*sin(v*2)
    def p(j,level):
        a=v+j*tau/6
        h=level*(41 if abs(level)==1 else 0)
        x=72*cos(a);z=72*sin(a)
        return (200+x,cy+h*c-z*s,h*s+z*c)
    top=(200,cy-119*c,-119*s);base=(200,cy+119*c,119*s)
    shapes=[]
    for j in range(6):
        a,b,u,w=p(j,-1),p(j+1,-1),p(j,1),p(j+1,1)
        for k,face in enumerate([(a,b,top),(a,u,b),(b,u,w),(u,w,base)]):
            shade=.5+.46*cos(v+j*tau/6+k*2.7)
            color=mix(('775adc','4227a4','5541c9','25217b')[k],('eaffff','72eeff','e1a9ff','c494ff')[k],shade)
            shapes.append((sum(x[2] for x in face),[(x,y) for x,y,z in face],color))
    for z,poly0,color in sorted(shapes):
        poly(poly0,color);stroke(poly0,'b5c5fc',.75,True)
    a=v*2
    for j in range(4):
        q=a+.5*pi*j
        if j==0:ellipse(200,cy,134,40,'77bcfc',1.1,.19,0,180)
        if sin(q)>0:
            x,y=rotated(134*cos(q),40*sin(q),.19)
            star(200+x,cy+y,13,'fffceb',q)
            halo(200+x,cy+y,42,'82c9fd',.93)
    return finish(.66,132)
ITEMS={'dragao':(dragon,10,.5),'tsuru':(tsuru,10,.26),'chama':(fire,6,.45),'pocao':(alchemy,8,.44),'sigilo':(glyph,12,.31),'cristal':(crystal,8,.31)}
if __name__=='__main__':run(ITEMS,'fantasia')
