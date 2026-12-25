"""Mapa interativo na mesma orientação da SL no gabinete, visto pelo vidro."""
from __future__ import annotations
from functools import lru_cache
import math,random
from . import ui_local as tk
from PIL import Image,ImageTk,ImageDraw
from . import presets as ps,identity as ui

def spots():
    for right in (False,True):
        for j in range(12):
            dx=max(0,2-min(j,11-j))*16
            yield (248-dx if right else 68+dx,35+18*j,15,16)
        for j in range(8):yield (270 if right else 46,35+198*j/7,11,23)
    for i in range(2):
        for j in range(12):yield (320+i*34,35+18*j,21,16)
    for j in range(20):yield (31+18*j,278,15,12)
SPOTS=tuple(spots())
def _glow(im,xy,r,c):
    mask=Image.radial_gradient('L').resize((2*r,2*r)).point([int(255*max(0.,1-i/183)**2) for i in range(256)])
    x,y=xy
    im.paste(c,(x-r,y-r,x+r,y+r),mask)
@lru_cache(maxsize=6)
def surface(w,h):
    z=3
    im=Image.new('RGB',(402*z,310*z),ui.CARD)
    _glow(im,(132*z,85*z),192*z,'#3d3278')
    _glow(im,(309*z,200*z),135*z,'#173757')
    draw=ImageDraw.Draw(im)
    q=lambda *p:tuple(round(t*z) for t in p)
    def circle(x,y,r,fill,edge=None,l=1):draw.ellipse(q(x-r,y-r,x+r,y+r),fill=fill,outline=edge,width=round(l*z))
    def roundbox(rect,r,fill,edge):draw.rounded_rectangle(q(*rect),round(r*z),fill,edge,width=round(z*1.1))
    # Constelação discreta, placa da fan com rebaixo e hélice.
    for i in range(17):
        for j in range(11):
            if (i+j)%3==0:circle(8+i*24,11+j*24,.8,'#393851')
    roundbox((29,6,287,262),22,'#1c2031','#413f65')
    roundbox((33,10,283,258),18,'#0e1220','#292c42')
    roundbox((55,18,261,250),13,'#161b29','#2d3246')
    circle(158,134,102,'#080c18','#313754',2)
    for b in range(10):
        theta=b*math.tau/10
        def xy(theta,r):return q(158+math.cos(theta)*r,134+math.sin(theta)*r)
        vertices=[]
        for i in range(20):
            t=i/19
            vertices.append(xy(theta+.85*t,54+43*t))
        for i in range(19,-1,-1):
            t=i/19
            vertices.append(xy(theta+.62+.74*t,51+44*t))
        draw.polygon(vertices,'#1d2434')
        draw.line(vertices[:20],fill='#363958',width=3)
    for i in (0,1):
        cx=320+i*34
        roundbox((cx-15,13,cx+15,255),7,'#0c1020','#444d60')
        roundbox((cx-12,22,cx+12,246),4,'#1a2435','#263550')
        for b in range(3):draw.line(q(cx-6+b*6,17,cx-7+b*6,19),fill='#b9cdf3',width=2*z)
    roundbox((14,267,388,289),9,'#0a0f1d','#373c5a')
    circle(158,134,82,'#2d334c','#626987',1.2)
    circle(158,134,78,'#0a0c17','#111626',1.4)
    circle(158,134,72,'#090d18','#474e6b')
    return im.resize((w,h),Image.Resampling.LANCZOS)
def lit(colors,levels,mask,style,flip=0,orientation=0,background=0,peaks=None,strength=100):
    output=[]
    for i,n in enumerate(ps.COUNT):
        inv=((flip^orientation)>>i)&1
        for j in range(n):
            key=len(output);pos=j
            if (i<6 and not inv) or (i==6 and inv):pos=n-1-pos
            group=n;h=levels[i]*.001
            if i==6 and style==0:
                right=pos>=10;pos=pos-10 if right else 9-pos;group=10
                h=.73*h+.00027*levels[2 if right else 0]
            x=(pos+.5)/group
            power=min(1.,max(0.,h*group-pos))
            if i==6 and style==2:x=power=.06*h+.00094*levels[min(5,pos*6//20)]
            c=ui.lerp(colors[0],colors[1],x/.52) if x<=.52 else ui.lerp(colors[1],colors[2],(x-.52)/.48)
            level=background*.01+power*(1-background*.01)
            if peaks and (i<6 or style==1):
                peak=peaks[i]*.001
                if peak>.15 and pos==min(n-1,int(peak*n)) and peak>h+.025:
                    c=ui.lerp(colors[2],ui.TEXT,.46);level=.75
            output.append(ui.lerp('#090d19',c,level*strength*.01) if mask[key]=='1' else '#242b3f')
    return tuple(output)

class RigView:
    def __init__(self,h,parent,width=402,edit=False):
        self.h=h;self.edit=edit
        self.width=width
        w=h.q(width);self.scale=w/402
        self.q=lambda x:round(self.scale*x)
        self.canvas=cv=tk.Canvas(parent,bg=ui.CARD,width=w,height=self.q(310),bd=0,highlightthickness=0,takefocus=edit)
        cv.pack()
        self.image=ImageTk.PhotoImage(surface(w,self.q(310)),master=cv)
        cv.create_image(0,0,image=self.image,anchor='nw')
        self.box=[];self.last=[None]*84
        self.hit=self.hover=None
        self.dragged=set();self.focus=0
        self.mask=ps.ALL;self.cols=None;self.lcd=None
        q=self.q
        for i,(x,y,a,b) in enumerate(SPOTS):
            self.box.append(ui.rounded(cv,q(x-a/2),q(y-b/2),q(x+a/2),q(y+b/2),q(3.2),'#282f43'))
        if edit:
            cv.bind('<Motion>',self.motion)
            cv.bind('<Button-1>',self.press)
            cv.bind('<B1-Motion>',self.drag)
            cv.bind('<ButtonRelease-1>',lambda e:self.dragged.clear())
            cv.bind('<Leave>',lambda _:self.describe(-1))
            for key,sign in [('Right',1),('Down',1),('Left',-1),('Up',-1)]:
                cv.bind('<'+key+'>',lambda e,s=sign:self.move(s))
            cv.bind('<space>',lambda e:self.hit(self.focus,True) if self.hit else None)
            cv.bind('<FocusIn>',lambda e:self.describe(self.focus))
            cv.bind('<FocusOut>',lambda e:self.describe(-1))
    def screen(self,im):
        cv=self.canvas;q=self.q
        n=q(142)
        if self.lcd is None:
            self.mask_lcd=Image.new('L',(n,n));ImageDraw.Draw(self.mask_lcd).ellipse((0,0,n-1,n-1),fill=255)
            self.lcd=cv.create_image(q(158),q(134))
        region=im.convert('RGB') if im.mode!='RGB' else im
        region=region.resize((n,n),Image.Resampling.LANCZOS)
        region.putalpha(self.mask_lcd)
        self.art=ImageTk.PhotoImage(region,master=cv)
        cv.itemconfigure(self.lcd,image=self.art)
    def mark(self,one,two,three=None):
        cv=self.canvas;q=self.q
        cv.delete('label')
        cv.create_text(q(158),q(103),text=one,font=self.h.font(12,True),fill=ui.VIOLET,tags='label')
        cv.create_text(q(158),q(133),text=two,font=self.h.font(26,True),fill=ui.TEXT,tags='label')
        if three:cv.create_text(q(158),q(161),text=three,font=self.h.font(12),fill=ui.SOFT,tags='label')
    def paint(self,cols,mask=ps.ALL):
        self.cols=cols;self.mask=mask
        for i,c in enumerate(cols):
            k=(c,mask[i])
            if self.last[i]==k:continue
            self.last[i]=k
            muted=mask[i]!='1';dim=max(ui.rgb(c))<38
            edge=ui.EDGE if muted else '#56627b' if dim else ui.lerp(c,'#ffffff',.26)
            self.canvas.itemconfigure(self.box[i],fill='#1c2231' if muted else c,outline=edge,width=1)
    def describe(self,i):
        cv=self.canvas;cv.delete('hover')
        if i>=0:
            x,y,a,b=SPOTS[i];q=self.q
            ui.rounded(cv,q(x-a/2-2),q(y-b/2-2),q(x+a/2+2),q(y+b/2+2),q(4),'',ui.TEXT,max(1,q(2)),tags='hover')
        if self.hover:self.hover(i)
    def nearest(self,e):
        x,y=e.x/self.scale,e.y/self.scale
        return next((i for i,(u,v,w,h) in enumerate(SPOTS) if abs(x-u)<=w/2+1.5 and abs(y-v)<=h/2+1.4),-1)
    def motion(self,e):
        i=self.nearest(e);self.canvas.configure(cursor='hand2' if i>=0 else 'arrow')
        self.describe(i)
    def move(self,step):
        self.focus=(self.focus+step)%84;self.describe(self.focus)
        return 'break'
    def press(self,e):
        self.canvas.focus_set();self.dragged.clear()
        self.drag(e)
    def drag(self,e):
        i=self.nearest(e)
        if i<0 or i in self.dragged:return
        self.focus=i
        if self.hit:self.h.call(self.hit,i,not self.dragged)
        self.dragged.add(i)
        self.describe(i)
