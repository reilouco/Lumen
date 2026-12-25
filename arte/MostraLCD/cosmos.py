from arte import *
@memo(25)
def dust(seed,n=5):
    g=np.random.default_rng(seed)
    q=np.zeros_like(X)
    for k in range(n):
        m=5*2**k
        q+=cv.resize(g.standard_normal((m,m)).astype('float32'),(400,400),interpolation=cv.INTER_CUBIC)*.59**k
    return q
@memo(6)
def cosmos(n=1):
    z=dust(n)
    v=clip(.31+.19*z+.17*dust(n+1)-R*.001)
    return remap(v,'02040e','090c25','292055','5f347e','317ea4')
def jump(t):
    a=t*tau
    tex=cv.warpAffine(cosmos(3),cv.getRotationMatrix2D((200,200),-360*t,1.05),(400,400),borderMode=cv.BORDER_REFLECT)
    x,y=200+28*cos(a),200+18*sin(a)
    canvas(tex)
    sky(t,90)
    for i,(u,v,k,f,z,b) in enumerate(seeds(13,680)):
        d=(v+t*(1+int(b*2)))%1
        r=9+306*d**2.75
        if r>263:continue
        angle=u*tau+.25*sin(a)+.8*(1-d)
        c=mix('9ddcff','6037ff' if k>.38 else 'fc57be',k*.9)
        s=max(.6,1.7*z*d)
        length=(.035+.23*f)*r*(.75+.26*cos(a*3))
        p0=polar(angle,r,x,y);p1=polar(angle,r+length,x,y)
        line(p0,p1,fade(c,ease(.04,.44,d)*(.58+b)),s)
        if v>.47:
            line(p0,polar(angle,r+length*.4,x,y),fade('f8fdff',ease(.16,.68,d)*(.6+b)),s*.55)
    halo(x,y,152,'1539c4',.82);halo(x,y,59,'43dfff',1.17);halo(x,y,18,'ffffff',1)
    for j in range(3):
        q=(t*4+j/3)%1
        disc(x,y,8+q**2*66,fade('8df5ff',1-q),.7)
    line((x-55,y),(x+55,y),'cfffff',.7)
    return finish(.77,150)
@memo(1)
def planet_base():
    canvas(cosmos(12));sky(0,540);return finish()
def saturn(t):
    v=tau*t
    tilt=.37*sin(v)-.31;b=.25+.10*cos(v)
    u=cos(tilt)*X+sin(tilt)*Y
    w=-sin(tilt)*X+cos(tilt)*Y
    r=np.hypot(u,w/b)
    z=np.sqrt(np.maximum(0,106**2-R*R))
    shade=clip((-u*.63-w*.45+z*.55)/101)
    bands=.31*np.sin(w*.19)+.13*np.cos(.92*w)+.06*np.cos(1.71*w)
    bands+=.18*cv.remap(dust(4),np.mod(u+200+400*t,400),np.mod(w*4+200,400),cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)
    palette=remap(.48+.23*np.sin(w*.10)+.47*bands+.10*np.sin(w*.36),'6e3742','c16540','ffc376','fff1c8','ad8276')
    planet=u8(palette*(.11+.95*shade**.72)[:,:,None]+(clip((R-96)*.1)*70*(.38+shade))[:,:,None]*np.float32((.96,.68,.55)))
    # Anéis à frente cobrem o globo na metade próxima e se escondem na distante.
    rf=clip((r-125)*1.1)*clip((191-r)*1.5)
    rf*=clip((abs(r-161)-2)*1.1)*(.78+.18*np.sin(r*2)+.04*np.sin(r*4))
    rf*=np.where((r>139)&(r<157),1,.58)
    rf*=np.where((w<0)&(R<106),0,1)
    rf*=np.where((u>0)&(w<0)&(abs(w)<25),.21,1)
    colors=remap((r-125)/65,'cd8f77','ffe6ba','ffe2af','df9279','ffe89a')
    out=np.where((R<106)[:,:,None],planet,planet_base())
    frame=u8(out+(colors.astype('float32')-out)*rf[:,:,None])
    canvas(frame)
    for j in range(2):
        a=v*(1+j)+2.5*j
        x,y=rotated(149*cos(a),126*sin(a),.75)
        disc(200+x,200+y,7-j*2,'fbc992')
        disc(202.5+x,202+y,6-j*2,'68434b')
    return finish(.5,181)
def horizon(t):
    v=tau*t
    a=-.28+.12*sin(v)
    u=cos(a)*X+sin(a)*Y
    w=-sin(a)*X+cos(a)*Y
    # Dois arcos de lente, jato equatorial e disco ocluído pela sombra.
    rr=R+1e-4
    az=np.arctan2(w,u)
    src=planet_base()
    magn=1-4300/(rr*rr)
    field=cv.remap(src,X*magn+200,Y*magn+200,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT)
    arr=field.astype('float32')*clip((rr-78)/38)[:,:,None]*.72
    for i,(r0,height) in enumerate([(77.,13.),(87.,7.),(98.,4.)]):
        r=rr+r0*.12*np.sin(az)+.9*np.cos(3*az+v*3+i)
        ty=clip(1-abs(r-r0)/height)
        density=.65+.22*np.sin(r*2+2*np.sin(3*az-v*4))+.09*np.cos(10*az-v*5)
        arr+=(ty*density*(1-.55*np.cos(az))*1.07)[:,:,None]*np.float32((220,114,42))
    trail=abs(w-16*np.exp(-u*u/8000))
    lens=np.sqrt(u*u+(trail*1.95)**2)
    wd=4+9*clip(lens/200)
    phi=np.arctan2(w*4,u)
    swirl=.65+.24*np.sin(trail*1.87+2.7*np.sin(lens*.05+phi*2-v*6))+.15*np.sin(phi*17-4*v+trail)
    opacity=clip((215-abs(u))*.024)
    stream=np.exp(-(trail/wd)**2)*opacity*swirl
    arr+=(stream*(1.9-u/180))[:,:,None]*np.float32((243,133,44))
    core=np.exp(-(trail/1.76)**2)*opacity
    rim=clip(1-abs(R-67)*.52)
    arr+=(core+rim*.78+np.exp(-abs(R-69)*.14)*.3)[:,:,None]*np.float32((245,228,175))
    return glow(u8(arr),1.25,135)
def drift(t):
    v=t*tau
    canvas(cosmos(2));sky(t,260)
    disc(311,592,307,'4768ad')
    disc(311,592,303,'a3f6fe')
    disc(311,592,300,'3689cb')
    for j in range(3):
        ellipse(299,589+j*14,301,292,'4388ab' if j==0 else '234378',4,.3,190,355)
    for k,(u,s,a,b,g,h) in enumerate(seeds(54,116)):
        ang=-pi/2+(u-.6)*1.25+.13*sin(v)
        r=255+40*b
        p=polar(ang,r,311,592)
        ellipse(*p,2+14*h,1+a*2,mix('509cdc','cef8ff',g*.8),a=ang+pi/2)
    x=189+27*cos(v);y=194+23*sin(v)
    ang=-.24+.32*sin(v)
    def p(i,j):return trans([(i,j)],x,y,ang)[0]
    def path0(ps):return trans(ps,x,y,ang)
    wire=bez(p(-24,14),(-6,209+36*cos(v)),(226,292),(13,302+32*sin(v)),60)
    stroke(wire,'0a1834',7);stroke(wire,'f4b655',4);stroke(wire,'ffe29c',1)
    navy='1c294b';blue='99bbdb';white='f3f6fa'
    def boot(a,b,c):
        for P,Q,w,fill in [(a,b,40,navy),(a,b,33,blue),(a,b,26,white),(b,c,34,navy),(b,c,28,blue)]:
            line(p(*P),p(*Q),fill,w)
        dot(p(*c),12,white)
    for k in [-1,1]:
        boot((k*18,37),(k*28+6*cos(v),76),(k*38+8*cos(v),87))
        boot((k*30,2),(k*59,11-k*18*cos(v)),(k*85,15-k*35*cos(v)))
        line(p(k*49,7-k*11*cos(v)),p(k*52,8-k*14*cos(v)),'f66b31',23)
    def placa(w,lo,hi,c):
        poly(path0([(-w,lo),(w,lo),(w,hi),(-w,hi)]),c)
    placa(43,-37,55,navy);placa(39,-34,50,blue);placa(35,-33,38,white)
    placa(28,1,32,navy);placa(24,5,28,'395685')
    for k,c in enumerate(('fa7959','53f4db','fdcb62')):dot(p(-15+14*k,16),4,c)
    for r,c in [(63,navy),(59,blue),(55,white)]:dot(p(0,-61),r,c)
    for j in [-1,1]:
        dot(p(j*58,-61),12,navy);dot(p(j*58,-61),8,'fb8954')
    for i,(h,w,c) in enumerate([(44,51,navy),(40,47,'fab65e'),(36,43,'121d42')]):
        ellipse(*p(1,-58),w,h,c,a=ang)
    ellipse(*p(0,-59),38,30,'243576',a=ang,start=182,end=336)
    ellipse(*p(1,-62),37,27,'86ddf7',5,ang,198,256)
    dot(p(13,-86),3.7,'ffffff');star(*p(23,-51),8,'91f3ff',ang)
    line(p(-37,-103),p(-50,-129),'e8dfff',2)
    dot(p(-50,-129),5,'ff7155');halo(*p(-50,-129),18,'ec3222',.72+.2*sin(4*v))
    return finish(.36,190)
@memo(1)
def neb():
    im=canvas('04020f')
    for i,(s,c,a,b,z,v) in enumerate(seeds(745,18500)):
        r=7+216*s**1.25
        phi=4.4*math.log(1+r/31)+round(a*4)*pi/2+(z-.5)*(.78 if b>.19 else 6)
        clr=mix('5099f8','fe66c1',.5+.45*cos(phi*.68+1.93))
        dot(polar(phi,r),.27+v**8*1.5,fade(clr,(.12+.89*c**2)*(1-.69*s)))
    b=cv.GaussianBlur(im,(0,0),8)
    q=cv.addWeighted(im,.87,b,1.58,0)
    return cv.resize(q,(400,400),interpolation=cv.INTER_AREA)
def galaxy(t):
    angle=360*t
    img=cv.warpAffine(neb(),cv.getRotationMatrix2D((200,200),angle,1.02),(400,400))
    canvas(cv.addWeighted(img,1,cosmos(5),.49,0))
    for j in range(3):halo(200,200,[170,79,31][j],['93346a','ffac66','ffed98'][j])
    sky(t,250)
    star(200,200,40+5*sin(t*tau*5),'fff8e4',.08,4,k=.073)
    return finish(.62,100)
@memo(1)
def flamebase():
    g=np.random.default_rng(189)
    raw=g.normal(size=2100).astype('float32')
    return [cv.GaussianBlur(raw.reshape(1,-1),(0,0),w).flatten() for w in [1.1,4,15,37]]
def eclipse(t):
    q=t*tau
    n=(A/tau+1)*2100+14*np.sin(R*.057+A*9+q)+7*cos(q)
    tex=flamebase()
    rays=clip(.54+.29*tex[0][np.int32(n)%2100]+.78*tex[1][np.int32(n+q*2100/tau)%2100]+1.85*tex[2][np.int32(n+43*sin(q))%2100]+1.42*tex[3][np.int32(n)%2100])
    x=R-101
    intensity=clip(.5+.5*np.cos(A-q))**11
    lum=clip((np.exp(-np.maximum(x,0)/25)*(.55+.59*rays)+.14*rays*clip(1-x/97))*(1+intensity*1.5))
    frame=remap(lum,'030418','371337','a53730','ed6d27','ffbf50','fff9db')
    canvas(np.where((x>0)[:,:,None],frame,remap(clip(R/104),'0a0512','03030c','140813')))
    p=polar(q,102);halo(*p,55,'ff782b');halo(*p,24,'fffec4',1.4)
    star(*p,32,'ffffff',q,4,k=.11)
    for a,z,b,h,v,j in seeds(73,132):
        s=(a+t*(int(z*2)+1))%1
        xy=polar(b*tau+.15*s,105+s*109)
        if h<.79:dot(xy,.34+j,fade('ffb627',1-s))
    return finish(.76,168)
ITEMS={'salto':(jump,8,.35),'saturno':(saturn,12,.69),'horizonte':(horizon,8,.7),'deriva':(drift,8,.64),'andromeda':(galaxy,12,.32),'eclipse':(eclipse,10,.64)}
if __name__=='__main__':run(ITEMS,'cosmos')
