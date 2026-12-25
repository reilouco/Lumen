"""Ferramentas da coleção Arena. Usadas na renderização offline dos filmes, fora do Studio."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[1]
ART=ROOT/'arte'
MOV=ROOT/'prontos'
CHECK=ROOT/'provas'
sys.path[:0]=[str(ROOT.parent/'MostraLCD'),str(PROJECT/'Aplicativo')]
import arte as art
from arte import *
art.DEST=DEST=MOV
art.PROOF=PROOF=CHECK
low()
white='fffefa'
def lerp(a,b,u):return a+(b-a)*u
def lerps(a,b,u):return tuple(lerp(x,y,u) for x,y in zip(a,b))
def ramp(t,l,r):return clamp((t-l)/(r-l))
def bump(t,a,b,c):return ease(a,b,t)*ease(c,b,t)
def span(t,a,b,c,d):return ease(a,b,t)*ease(d,c,t)
def px(t,keys):
    if t<keys[0][0]:return keys[0][1:]
    for i,rec in enumerate(keys[1:]):
        if t<rec[0]:
            return lerps(keys[i][1:],rec[1:],ease(keys[i][0],rec[0],t))
    return keys[-1][1:]
def rot(a):return cos(a),sin(a)
def offset(p,x,y):return p[0]+x,p[1]+y
def rel(p,a,d):return polar(a,d,*p)
def distance(p,q):return math.hypot(p[0]-q[0],p[1]-q[1])
def angle(p,q):return atan2(q[1]-p[1],q[0]-p[0])
def shape(points,fill,ink='100f21',wd=1.5):
    poly(points,fill)
    if wd>0:stroke(points,ink,wd,True)
def crescent(p,r,a,b,w,shade,slant=1.,orient=0):
    steps=max(8,int(abs(a-b)*17));u=[i/steps for i in range(steps+1)]
    def z(i,r):return (r*cos(a+i*(b-a)),r*sin(a+i*(b-a))*slant)
    poly(trans([z(i,r) for i in u]+[z(i,r-w*sin(i*pi)**.65) for i in reversed(u)],*p,orient),shade)
def taper(p,q,width,shade):
    a=angle(p,q)
    poly((rel(p,a+pi/2,width*.5),q,rel(p,a-pi/2,width*.5)),shade)
def spark(p,q,w,c):
    a=angle(p,q)
    b=lerps(p,q,.32)
    poly([p,rel(b,a+pi/2,w/2),q,rel(b,a-pi/2,w/2)],c)
def bolt(p,q,t,shade,steps=10,wd=1.7,jitter=6.,outer=True):
    ax=angle(p,q)+pi/2
    pts=[rel(lerps(p,q,i/steps),ax,jitter*(sin(i*14.23+t)+.65*sin(i*8.46+t*1.6))*sin(pi*i/steps)) for i in range(steps+1)]
    if outer:stroke(pts,shade,3*wd)
    stroke(pts,'fffdf8' if outer else shade,wd)
    return pts
def streaks(phase,center,mixcolor,count=60,rx=90,start=12,speed=1.,seed=538):
    for k,j,l,m,n,o in seeds(seed,count):
        a=k*tau
        f=(l+phase*speed*(1+int(2*n)))%1
        radius=rx+f*160+j*45
        if radius>280:continue
        point=rel(center,a,radius)
        tail=rel(point,a,18+n*52+start)
        taper(tail,point,m*(1+sin(pi*f))*2,mixcolor)
def wash(c,k):
    if k<=0:return
    q=clamp(k)
    cv.addWeighted(art.im,1-q,flat(col(c)),q,0,dst=art.im)
@memo(14)
def flat(c):return np.full((W,W,3),col(c),'uint8')
@memo(64)
def asset(name):
    with Image.open(ART/(name+'.png')) as im:
        return np.asarray(im.convert('RGBA' if 'A' in im.getbands() else 'RGB')).copy()
def surface(src,x=200,y=200,size=400,a=0,center=(.5,.5)):
    """Câmera ortográfica. Recorte com tamanho e rotação rígidos."""
    h,w=src.shape[:2];k=S*size/w
    m=cv.getRotationMatrix2D((center[0]*w,center[1]*h),-a*180/pi,k)
    m[0,2]+=S*x-center[0]*w;m[1,2]+=S*y-center[1]*h
    return cv.warpAffine(src,m,(W,W),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
def rendercel(src,xy,scale=1.,a=0,face=1,pivot=None,opacity=1,light=None):
    """Células desenhadas em poses independentes, com movimento rígido de câmera e pivô."""
    h,w=src.shape[:2]
    u,v=pivot or (w*.5,h*.5)
    z=scale*S
    co,si=cos(a)*z,sin(a)*z
    M=np.array([[face*co,-si,xy[0]*S-u*face*co+v*si],[face*si,co,xy[1]*S-u*face*si-v*co]],np.float32)
    corners=M@np.float32([[0,w,0,w],[0,0,h,h],[1,1,1,1]])
    x0,y0=np.maximum(0,np.floor(corners.min(axis=1)-2).astype(int))
    x1,y1=np.minimum(W,np.ceil(corners.max(axis=1)+2).astype(int))
    if x0>=x1 or y0>=y1 or opacity<=0:return
    M[:,2]-=x0,y0
    tex=cv.warpAffine(src,M,(int(x1-x0),int(y1-y0)),flags=cv.INTER_LINEAR)
    bg=art.im[y0:y1,x0:x1,:]
    rgb=cv.cvtColor(tex,cv.COLOR_RGBA2RGB)
    if light:rgb=cv.addWeighted(rgb,1-light[1],np.full_like(rgb,col(light[0])),light[1],0)
    # Alpha de cobertura em inteiros, sem acumular quadros fantasma.
    alpha=cv.extractChannel(tex,3)
    if opacity<.999:alpha=cv.convertScaleAbs(alpha,alpha=opacity)
    alpha=cv.cvtColor(alpha,cv.COLOR_GRAY2RGB)
    cv.add(cv.multiply(bg,cv.bitwise_not(alpha),scale=1./255.),cv.multiply(rgb,alpha,scale=1./255.),dst=bg)
def show(f,times,label,cols=4,size=220):
    sheet(((str(round(t,3)),f(t)) for t in times),cols,size,label+'.png')
def run_scene(fn,key,duration,poster,grid=None):
    if 'render' in sys.argv:export(key,lambda u:fn(u*duration),duration,poster/duration,crf=15)
    else:show(fn,grid or [duration*i/12 for i in range(12)],key)
@memo(1)
def bloom_texture():
    d=np.arange(-40,41,dtype=np.float32)/40
    r=d[None,:]**2+d[:,None]**2
    s=np.maximum(0,(np.exp(-5*r)-.007)*255).astype('uint8')
    return cv.cvtColor(s,cv.COLOR_GRAY2RGB)
def flare(p,r,c,power=.65,ry=None):
    """Luz radial aditiva. O custo é proporcional à área visível."""
    if r<.1 or power<.005:return
    x,y=pt(*p);rx=max(1,int(r*S));ry=max(1,int((ry or r)*S))
    l=max(x-rx,0);up=max(y-ry,0);rr=min(x+rx,W);b=min(y+ry,W)
    if rr<=l or b<=up:return
    tex=cv.multiply(bloom_texture(),tuple(float(a*power/255) for a in col(c))+(0.,))
    glow=cv.resize(tex,(2*rx,2*ry))
    frame=art.im[up:b,l:rr]
    cv.add(frame,glow[up-y+ry:b-y+ry,l-x+rx:rr-x+rx],dst=frame)
def band(points,widths,c):
    one=[];other=[]
    for i,(p,w) in enumerate(zip(points,widths)):
        a=angle(points[max(0,i-1)],points[min(len(points)-1,i+1)])+pi/2
        one.append(rel(p,a,w*.5));other.append(rel(p,a,-w*.5))
    poly(one+other[::-1],c)
def shake(t,force):
    if force<.05:return
    u,v=force*sin(86*t),force*sin(117*t+.8)
    art.im=cv.warpAffine(art.im,np.float32([[1,0,u*S],[0,1,v*S]]),(W,W),borderMode=cv.BORDER_REFLECT_101)
def surface_at(src,pivot,xy,scale,a=0):
    return surface(src,*xy,src.shape[1]*scale,a,(pivot[0]/src.shape[1],pivot[1]/src.shape[0]))
@memo(16)
def shapes_by_row(name,rows,cols,minratio=.0014):
    src=asset(name)
    _,_,boxes,_=cv.connectedComponentsWithStats((src[:,:,3]>115).astype(np.uint8))
    shapes=sorted([tuple(map(int,s[:4])) for s in boxes[1:] if s[4]>src.shape[0]*src.shape[1]*minratio],key=lambda q:q[1]+q[3]*.5)
    assert len(shapes)==rows*cols,(name,shapes)
    return sum([sorted(shapes[cols*i:cols*i+cols]) for i in range(rows)],[])
def region(src,rect,border=2):
    x,y,w,h=rect
    l=max(0,x-border);u=max(0,y-border)
    return src[u:y+h+border,l:x+w+border],l,u
