"""Oficina de arte para o LCD. Só usada na exportação, fora do Studio."""
from __future__ import annotations
import os
for v in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[v]='1'
import math,sys,functools,random,subprocess,hashlib,time,json
from math import sin,cos,pi,sqrt,tau,atan2,exp
from pathlib import Path
from functools import lru_cache as memo
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont
cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)
HOME=Path(__file__).resolve().parent
DEST=HOME/'pronto'/'slstudio'/'galeria'
PROOF=HOME/'amostras'
DEST.mkdir(parents=True,exist_ok=True)
PROOF.mkdir(parents=True,exist_ok=True)
W=800
S=W//400
Y,X=np.mgrid[0:400,0:400].astype('float32')+.5
X-=200;Y-=200
R=np.hypot(X,Y);A=np.arctan2(Y,X)
def clamp(t,a=0,b=1):return min(b,max(a,t))
def smooth(t):
    x=clamp(t)
    return x*x*(3-2*x)
def ease(a,b,x):return smooth((x-a)/(b-a))
def u8(z):return np.clip(z,0,255).astype('uint8')
def clip(z):return np.clip(z,0,1)
@memo(maxsize=2048)
def col(c):
    if isinstance(c,str):return tuple(bytes.fromhex(c.removeprefix('#')))
    return tuple(map(lambda x:round(clamp(float(x),0,255)),c))
def mix(a,b,t):
    t=clamp(t);a=col(a);b=col(b)
    return (round(a[0]+(b[0]-a[0])*t),round(a[1]+(b[1]-a[1])*t),round(a[2]+(b[2]-a[2])*t))
def fade(a,t):return mix('000000',a,t)
def remap(val,*colors):
    stops=np.linspace(0,255,len(colors))
    lut=np.stack([np.interp(np.arange(256),stops,x) for x in zip(*(col(c) for c in colors))],axis=1).astype('uint8')
    return lut[u8(val*255)]
def pt(x,y):return round(x*S),round(y*S)
def polar(a,r,x=200,y=200):return x+cos(a)*r,y+sin(a)*r
def rotated(x,y,a):
    c=cos(a);s=sin(a)
    return x*c-y*s,x*s+y*c
def trans(coords,x=200,y=200,a=0,k=1,ky=None):
    c=cos(a);s=sin(a);ky=k if ky is None else ky
    return [(x+u*c*k-v*s*ky,y+u*s*k+v*c*ky) for u,v in coords]
def path(p):
    return np.rint(np.asarray(p)*S).astype('int32')
def ellipse(x,y,rx,ry,c,wd=-1,a=0,start=0,end=360):
    cv.ellipse(im,pt(x,y),(max(0,round(rx*S)),max(0,round(ry*S))),a*180/pi,start,end,col(c),max(1,round(wd*S)) if wd>=0 else -1,cv.LINE_AA)
def disc(x,y,r,c,wd=-1):
    if r<=0:return
    cv.circle(im,pt(x,y),max(1,round(r*S)),col(c),max(1,round(wd*S)) if wd>=0 else -1,cv.LINE_AA)
def dot(p,r,c,wd=-1):disc(*p,r,c,wd)
def box(x0,y0,x1,y1,c,wd=-1):
    cv.rectangle(im,pt(x0,y0),pt(x1,y1),col(c),-1 if wd<0 else max(1,round(wd*S)),cv.LINE_AA)
def poly(p,c):
    if len(p)>=3:cv.fillPoly(im,[path(p)],col(c),cv.LINE_AA)
def line(a,b,c,wd=1):
    cv.line(im,pt(*a),pt(*b),col(c),max(1,round(wd*S)),cv.LINE_AA)
def stroke(p,c,wd=1,cycle=False):
    if len(p)>1:cv.polylines(im,[path(p)],cycle,col(c),max(1,round(wd*S)),cv.LINE_AA)
def bez(a,b,c,d,n=36):
    return [tuple((1-t)**3*q+3*t*(1-t)**2*w+3*(1-t)*t*t*e+t**3*r for q,w,e,r in zip(a,b,c,d)) for t in (i/n for i in range(n+1))]
def regular(n,r,a=0,x=200,y=200):
    return [polar(a+tau*i/n,r,x,y) for i in range(n)]
def star(x,y,r,c,a=0,n=4,k=.21):
    poly([polar(a+i*pi/n,r*(k if i%2 else 1),x,y) for i in range(n*2)],c)
def canvas(bg='030613'):
    global im
    if isinstance(bg,np.ndarray):im=cv.resize(bg,(W,W),interpolation=cv.INTER_LINEAR) if bg.shape[:2]!=(W,W) else bg.copy()
    else:im=np.full((W,W,3),col(bg),'uint8')
    return im
def finish(bloom=0,threshold=135,grain=0):
    frame=cv.resize(im,(400,400),interpolation=cv.INTER_AREA)
    if bloom:frame=glow(frame,bloom,threshold)
    if grain:frame=cv.addWeighted(frame,1,noise(),grain,-127*grain)
    return frame
def glow(frame,k=.65,threshold=130):
    small=cv.resize(frame,(200,200),interpolation=cv.INTER_AREA)
    sig=cv.cvtColor(small,cv.COLOR_RGB2GRAY)
    part=cv.multiply(small,cv.cvtColor(cv.convertScaleAbs(cv.subtract(sig,threshold),alpha=255/(255-threshold)),cv.COLOR_GRAY2RGB),scale=1/255)
    bl=cv.GaussianBlur(part,(0,0),2)
    bl2=cv.resize(cv.GaussianBlur(cv.resize(part,(80,80)),(0,0),3.7),(200,200))
    return cv.addWeighted(frame,1,cv.resize(cv.addWeighted(bl,.8,bl2,.9,0),(400,400)),k,0)
@memo(1)
def noise():return np.repeat(np.random.default_rng(59).integers(0,255,(400,400,1),'uint8'),3,axis=2)
@memo(32)
def bg(colors,x=200,y=175,r=260,vertical=False):
    d=(Y+200)/400 if vertical else np.hypot(X+200-x,Y+200-y)/r
    return remap(d,*colors.split())
@memo(64)
def seeds(seed=0,n=500,k=6):return np.random.default_rng(seed).random((n,k)).tolist()
def sky(t,count=260,drift=0,seed=72):
    for x,y,z,v,h,_ in seeds(seed,count):
        size=.28+1.15*v**4
        light=(.3+.7*z)*(.82+.18*cos(tau*(h+t*(1+int(v*4)))))
        px=(400*x+drift*t)%400;py=400*y
        clr=fade(mix('ffd59b','b8e4ff',h),light)
        if v>.966:star(px,py,size*3,clr)
        disc(px,py,size,clr)
@memo(120)
def halo_kernel(r):
    y,x=np.mgrid[-r:r+1,-r:r+1].astype('float32')
    return np.exp(-5*(x*x+y*y)/(r*r))[:,:,None]
def halo(x,y,r,c,intensity=1):
    x,y=pt(x,y);r=max(2,int(r*S));u,v=max(0,x-r),max(0,y-r)
    e,f=min(W,x+r+1),min(W,y+r+1)
    if u>=e or v>=f:return
    tex=halo_kernel(r)[v-y+r:f-y+r,u-x+r:e-x+r]
    im[v:f,u:e]=cv.add(im[v:f,u:e],u8(tex*(np.float32(col(c))*intensity)))
def upscale(frame):return cv.resize(frame,(W,W),interpolation=cv.INTER_CUBIC)
def put(image,x,y):
    # RGB premultiplicado por alfa na composição final
    a,b=pt(x,y);h,w=image.shape[:2];u,v=max(0,a),max(0,b);e,f=min(W,a+w),min(W,b+h)
    if u>=e or v>=f:return
    dst=im[v:f,u:e];src=image[v-b:f-b,u-a:e-a]
    if src.shape[-1]==3:dst[:]=src
    else:
        alpha=src[:,:,3:4].astype('float32')/255
        dst[:]=(src[:,:,:3]*alpha+dst*(1-alpha)).astype('uint8')
def save(img,path):Image.fromarray(img).save(path)
def low():
    if os.name=='nt':
        import ctypes as c
        c.windll.kernel32.SetPriorityClass(c.windll.kernel32.GetCurrentProcess(),0x4000)
def export(name,fn,seconds,thumb=.32,fps=30,crf=15):
    import imageio_ffmpeg
    low()
    frames=int(seconds*fps)
    temp=DEST/(name+'.part.mp4')
    args=[imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-nostdin','-f','rawvideo','-s','400x400','-framerate',str(fps),'-pix_fmt','rgb24','-i','pipe:0','-an','-filter_threads','1','-c:v','libx264','-preset','veryfast','-threads','1','-pix_fmt','yuv420p','-crf',str(crf),'-maxrate','4300k','-bufsize','5400k','-g',str(fps*2),'-movflags','+faststart',str(temp)]
    start=time.monotonic()
    with subprocess.Popen(args,stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
        try:
            for i in range(frames):
                a=fn(i/frames)
                assert a.shape==(400,400,3) and a.dtype=='uint8'
                if i==round(thumb*frames):
                    Image.fromarray(a).resize((210,210),Image.Resampling.LANCZOS).save(DEST/(name+'.png'))
                proc.stdin.write(a.tobytes())
        finally:proc.stdin.close()
        if proc.wait()!=0:raise ValueError(name)
    target=DEST/(name+'.mp4')
    temp.replace(target)
    print(f'{name}   {frames}f   {target.stat().st_size/1e6:.2f} MB   {time.monotonic()-start:.1f} s',flush=True)
def sheet(items,cols=4,side=230,dest='prova.png',caption=True):
    items=list(items)
    cell=side+16
    row=cell+(25 if caption else 0)
    out=Image.new('RGB',(cell*cols,row*((len(items)+cols-1)//cols)),'#10151f')
    mask=Image.new('L',(side,side));ImageDraw.Draw(mask).ellipse((0,0,side-1,side-1),fill=255)
    d=ImageDraw.Draw(out)
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',15)
    for i,(tag,img) in enumerate(items):
        if not isinstance(img,Image.Image):img=Image.fromarray(img)
        x=i%cols*cell+8;y=i//cols*row+8
        out.paste(img.resize((side,side),Image.Resampling.LANCZOS),(x,y),mask)
        if caption:d.text((x+side/2,y+side+10),str(tag),font=font,anchor='mt',fill='#bfd7e2')
    out.save(PROOF/dest)
def run(items,label):
    if 'render' in sys.argv:
        for i,(key,(fn,secs,frame)) in enumerate(items.items()):
            if len(sys.argv)>2 and key not in sys.argv:continue
            export(key,fn,secs,frame)
    else:
        sheet([(key,fn((frame+z)%1)) for key,(fn,secs,frame) in items.items() for z in [0,.28,.66]],3,240,label+'.png')
