from arte import *
from cosmos import dust
def gear(x,y,n,a,color):
    r=n*3.4
    ink='2b1921'
    metal=mix(color,'ffffff',.43)
    outline=[]
    for i in range(n):
        for j,h in ((0,-5),(.17,-5),(.29,5),(.54,5),(.68,-5)):
            outline.append(polar(a+tau*(i+j)/n,r+h,x,y))
    poly(outline,color);stroke(outline,ink,2,True)
    stroke([(p,q-1) for p,q in outline],metal,.76,True)
    disc(x,y,r-12,ink,3);disc(x,y,r-18,'140f17')
    for j in range(6):
        ang=a+j*pi/3
        poly(trans([(0,-5),(r-16,-9),(r-16,9),(0,5)],x,y,ang),color)
        line(polar(4+ang,4,x,y),polar(ang-.11,r-17,x,y),metal,1.3)
        dot(polar(ang,r-8,x,y),2,ink)
    for k,c in [(21,ink),(19,color),(14,metal),(11,ink),(7,'ad6a3d')]:disc(x,y,k,c)
    line(polar(a,6,x,y),polar(a+pi,6,x,y),ink,2)
def works(t):
    s=t*tau
    canvas(bg('794237 3d2428 100d16'))
    for i in range(4):disc(200,200,193-i*6,'b18b5c',2)
    for j in range(120):
        a=tau*j/120
        line(polar(a,151 if j%5==0 else 158),polar(a,166),'ffe4aa',2.4 if j%5==0 else .8)
    gear(200,200,30,s,'db8d43')
    for j in range(5):
        a=j*tau/5-pi/2
        gear(*polar(a,153),15,-2*s+3*a+pi-1.33*tau/15,'bba174')
    for r,c,w in [(197,'171018',9),(193,'fee2a4',2),(188,'743c26',6),(183,'f7c37a',3)]:
        disc(200,200,r,c,w)
    for j in range(12):
        x,y=polar(j*tau/12,188)
        disc(x,y,3,'f3c373');disc(x+1.3,y-1.6,1,'fff1ca')
    return finish(.31,150,.03)
def rose(t):
    s=tau*t
    canvas('080d21')
    navy='091433';lead='0c0b21';gold='f9c97d'
    for i in range(16):
        a=i*tau/16
        shape=[polar(a-pi/16,149),polar(a,129),polar(a+pi/16,149),polar(a+.165,190),polar(a-.165,190)]
        poly(shape,mix('274e9d','7b1552',.5+.5*cos(s*3+i*1.7)))
        stroke(shape,lead,4,True)
        x,y=polar(a,168)
        disc(x,y,13,'121128')
        disc(x,y,11,'f58944')
        star(x,y,11,gold,a,6,.45)
    for j,(n,r) in enumerate([(12,149),(8,106),(6,64)]):
        for i in range(n):
            a=tau*i/n+s*(1 if j%2 else -1)/n*(2 if n!=6 else 3)
            w=.78*pi*r/n
            p=trans(bez((r*.24,0),(r*.5,-w),(r*.8,-w),(r,0))+bez((r,0),(r*.8,w),(r*.5,w),(r*.24,0)),a=a)
            c=mix(['b21959','08b7c9','fe9e33'][j],['582391','065da7','c21a47'][j],.5+.45*cos(s*2+a*n/2)) if j!=2 else 'f28d2a'
            poly(p,c);stroke(p,lead,6,True);stroke(p,'f5ba66',1,True)
            k=polar(a,r*.74)
            dot(k,r*.095,navy)
            star(*k,r*.08,'fff4bf',a,4,.38)
            stroke([polar(a,r*.84),polar(a,r*.98)],gold,.85)
    for r,c in [(33,lead),(28,'efb456'),(25,'610e45')]:disc(200,200,r,c)
    star(200,200,25,'ffe784',s,8,.52)
    for r in [151,192,195]:disc(200,200,r,'d6a858',2)
    return finish(.44,117,.054)
def armillary(t):
    s=t*tau
    canvas(bg('34188a 190f46 07091b'))
    sky(t,143)
    for i in range(120):
        a=tau*i/120
        line(polar(a,173 if i%5==0 else 180),polar(a,186),'ecbb7d',1.9 if i%5==0 else .5)
    disc(200,200,189,'987149',2)
    for front in (False,True):
        if front:
            for r in range(64,0,-1):
                disc(200+(64-r)*-.28,200-.41*(64-r),r,mix('bb4e24','fff49b',(1-r/64)**.83))
            halo(200,200,115,'ff772a',.57)
        for i in range(4):
            a=i*pi/4+.55*sin(s)
            h=132+9*i;v=.18+.49*sin(s+i)
            start=0 if front else pi
            c=['aad6ee','e1a355','62c6ca','dc6684'][i]
            pts=trans([(cos(start+n*pi/90)*h,sin(start+n*pi/90)*h*v) for n in range(91)],a=a)
            stroke(pts,fade(c,.43),5);stroke(pts,c,2)
            for k in range(6,90,6):dot(pts[k],1.7,'fbe3c2')
            z=(i*pi/2+s*(1+i%3))%tau
            if (z<pi)==front:
                x,y=trans([(h*cos(z),h*v*sin(z))],a=a)[0]
                r=9+2*i
                disc(x,y,r,fade(c,.52));disc(x-1,y-2,r-2,c);disc(x-4,y-5,r*.31,'fff3d4')
    return finish(.56,123)
def liquid(t):
    s=t*tau
    u=X/120;v=Y/120
    for i in range(1,5):
        u,v=u+.59/i*np.sin(v*i*2.7+s+.4*i),v+.7/i*np.cos(u*i*2.1-s-i)
    d=np.sin(5.1*u+4.4*v+np.cos(8*v-2*s)*.8)
    h=np.sin(u*v*7-2*s+2*d)
    f=clip(.51+.31*d+.18*h)
    z=remap(f,'070627','462269','b12f7d','ea805b','ffe9b7','42c2bb','14457a','071a35')
    light=np.gradient(f,axis=1)*7+np.gradient(f,axis=0)*3
    return glow(u8(z*(.68+clip(light+.18)*.49)[:,:,None]+(clip(light-.56)*175)[:,:,None]),.17,186)
def petals(t):
    v=tau*t
    canvas(bg('6f3810 301224 0b0c1a'))
    for i in reversed(range(436)):
        r=sqrt(i)*9.26
        a=i*2.39996323-v+.13*sin(v*2+r*.04)
        x,y=polar(a,r)
        c=mix('db5524','ffda6f',.5+.5*cos(i*.915+v*3))
        u=.63+.37*sin(5*a+v*4+r*.059)
        ellipse(x,y,9+3*u,4.2,fade(c,u),a=a+.24*cos(v*3+i*.06))
        if i%5:ellipse(x,y,6,1.5,fade('fff7ce',u*.94),a=a+.24*cos(v*3+i*.06))
    halo(200,200,60,'fc8e29',.89)
    return finish(.52,146)
@memo(1)
def knot_data():
    a=np.linspace(0,tau,430,endpoint=False,dtype='float32')
    return np.stack([(2+np.cos(3*a))*np.cos(2*a),(2+np.cos(3*a))*np.sin(2*a),-np.sin(3*a)],axis=-1)*47
@memo(128)
def ball(r):
    y,x=np.mgrid[-r:r+1,-r:r+1].astype('float32')/r
    z=np.sqrt(clip(1-x*x-y*y))
    d=clip(-.43*x-.69*y+.58*z)
    env=(.29+.79*d+.43*(1-z)**3)[:,:,None]
    light=clip(-.21*x-.47*y+.86*z)**42*.8+.36*np.exp(-((y+.73*z+.25*x)**2)*130)
    return env,light[:,:,None]*195,(z*r/S).astype('float32')
def knot(t):
    v=tau*t
    dst=canvas(bg('221339 160c28 020615'))
    # Projeção em perspectiva e ordenação dos elos pelo eixo z.
    a=.6*sin(v);b=.81*cos(v);c=v
    pts=knot_data() @ np.float32(((cos(c),sin(c),0),(-sin(c),cos(c),0),(0,0,1))) @ np.float32(((1,0,0),(0,cos(a),sin(a)),(0,-sin(a),cos(a)))) @ np.float32(((cos(b),0,sin(b)),(0,1,0),(-sin(b),0,cos(b))))
    count=len(pts)
    depth=np.full((W,W),-500,'float32')
    for i in np.argsort(pts[:,2]):
        px,py,pz=pts[i].tolist()
        u=580/(580-pz)
        x,y=pt(200+px*u,200+py*u)
        r=round(37*u)
        shade,l,m=ball(r)
        color=[.5+.5*cos(v*2+tau*i/count+j*tau/3) for j in range(3)]
        rgb=np.float32([42+210*f for f in color])
        region=dst[y-r:y+r+1,x-r:x+r+1]
        if region.shape[:2]!=m.shape[:2]:continue
        sub=depth[y-r:y+r+1,x-r:x+r+1]
        front=(m>0)&(m+pz>sub)
        sub[front]=(m+pz)[front]
        np.copyto(region,u8((shade*rgb+l)*clamp(.87+pz*.0035,.45,1)),where=front[:,:,None])
    return finish(.39,161)
ITEMS={'engrenagens':(works,12,.43),'vitral':(rose,12,.2),'astrolabio':(armillary,12,.34),'marmore':(liquid,12,.57),'filotaxia':(petals,10,.63),'laco':(knot,8,.08)}
if __name__=='__main__':run(ITEMS,'cinetica')
