"""Identidade visual, pictogramas e componentes nativos do Lumen."""
from functools import lru_cache
from math import cos,sin,pi
from . import ui_local as tk
from tkinter import font as tkfont
from .idioma import tr
from PIL import Image,ImageTk,ImageDraw

BG='#0c0e16'
SIDE='#11141f'
CARD='#171b28'
PANE='#1e2334'
ENTRY='#242b40'
EDGE='#30374e'
TEXT='#f5f6ff'
SOFT='#bbc3d9'
FAINT='#929db8'
GREEN='#65e8c5'
VIOLET='#b7a3ff'
WARM='#ffcb88'
BAD='#ff989f'
PURPLE='#7357e2'
HOVER='#333951'
SELECT='#2b2749'
def rgb(x):return bytes.fromhex(x[1:])
def lerp(a,b,f):
    return '#'+bytes(min(255,max(0,round(u+(v-u)*f))) for u,v in zip(rgb(a),rgb(b))).hex()

@lru_cache(maxsize=10)
def mark(n=112):
    # Um L em fita, com três faces e uma estrela.
    r=4 if n<=100 else 2
    im=Image.new('RGBA',(n*r,n*r),(0,0,0,0));d=ImageDraw.Draw(im)
    q=lambda x:round(x*n*r/100)
    rect=(0,0,n*r-1,n*r-1)
    d.rounded_rectangle(rect,q(26),fill='#242344',outline='#463f76',width=max(1,q(1)))
    def poly(pts,c):d.polygon([(q(x),q(y)) for x,y in pts],c)
    poly([(19,66),(43,17),(60,17),(39,61),(27,80)],'#79f0d7')
    poly([(19,66),(40,53),(51,62),(27,80)],'#43b7e5')
    poly([(27,80),(50,58),(86,58),(74,80)],'#a58afb')
    poly([(27,80),(50,58),(86,58),(57,70)],'#d7c6ff')
    poly([(74,19),(78,30),(89,34),(78,38),(74,49),(70,38),(59,34),(70,30)],'#fff0d6')
    return im.resize((n,n),Image.Resampling.LANCZOS)

@lru_cache(maxsize=156)
def icon(key,tint,n=20):
    k=4;z=n*k
    im=Image.new('RGBA',(z,z));d=ImageDraw.Draw(im)
    q=lambda a:round(a*z/24)
    def box(a):return tuple(q(v) for v in a)
    def ln(*p,w=1.8):
        line=[(q(x),q(y)) for x,y in zip(p[::2],p[1::2])]
        d.line(line,tint,q(w),joint='curve')
        for x,y in [line[0],line[-1]]:
            r=q(w*.45);d.ellipse((x-r,y-r,x+r,y+r),fill=tint)
    def circ(x,y,r,fill=False):
        d.ellipse(box((x-r,y-r,x+r,y+r)),fill=tint if fill else None,outline=tint,width=q(1.7))
    def rect(a,b,c,e,r=2):d.rounded_rectangle(box((a,b,c,e)),q(r),outline=tint,width=q(1.65))
    if key=='hoje':
        ln(2,10,12,2,22,10);ln(4,9,4,20,10,20,10,14,14,14,14,20,20,20,20,9)
    elif key=='galeria':
        for x in (3,13):
            for y in (3,13):rect(x,y,x+8,y+8)
    elif key=='perfis':
        ln(4,5,4,14,6,16,15,16);circ(4,5,2.4);circ(18,16,3);ln(11,10,13,8,11,6);ln(13,8,18,8,18,12)
    elif key=='aplicativos':
        ln(9,19,4,19,3,18,3,5,4,4,20,4,21,5,21,13)
        ln(3,8,21,8);ln(12,11,21,16,17,17,15,21,12,11)
    elif key=='listas':
        for i in (5,11,17):ln(3,i,11 if i>5 else 19,i)
        ln(16,11,22,15,16,19,16,11)
    elif key=='teclado':
        rect(1,5,23,19,3)
        for x in (5,8.5,12,15.5,19):
            for y in (9,12.4):ln(x,y,x+.22,y,w=1.6)
        ln(8,15.7,16,15.7,w=1.6)
    elif key=='leds':
        for y in (5,12,19):
            for x in (5,12,19):circ(x,y,1.95,(x/7+y/7)%2>1)
    elif key=='musica':
        for x,h in ((3,2),(7.5,6),(12,10),(16.5,4),(21,7)):ln(x,12-h,x,12+h,w=2.3)
    elif key=='ambilight':
        rect(2,4,22,17,2);ln(12,17,12,21);ln(8,21,16,21);ln(5,12,9,8,13,12,18,7)
    elif key=='luna':
        ln(3,10,3,4,9,7,15,7,21,4,21,16,18,19,12,21,6,19,3,16,3,10)
        circ(8,12,1.2,True);circ(16,12,1.2,True);ln(11,16,13,16,w=1.3)
    elif key=='festas':
        rect(2,7,22,12,1);rect(4,12,20,21,1)
        ln(12,7,12,21)
        ln(12,7,9,3,7,2,5,3,5,5,8,7)
        ln(12,7,15,3,17,2,19,3,19,5,16,7)
    elif key=='eventos':
        ln(13,2,4,14,11,14,10,22,20,9,13,9,13,2)
    elif key=='criar':
        ln(3,19,14,8,17,11,6,22,3,19);ln(16,4,20,4);ln(18,2,18,6);ln(4,7,9,7);ln(6.5,4.5,6.5,9.5);circ(19,17,1.35,True)
    elif key=='ajustes':
        for y,x in ((5,8),(12,16),(19,10)):
            ln(3,y,x-3,y);ln(x+3,y,21,y);circ(x,y,2.5)
    elif key=='repouso':
        d.arc(box((2,2,22,22)),14,256,tint,q(1.7))
        d.arc(box((11,-2,27,15)),90,182,tint,q(1.7))
        ln(19,3,19,9);ln(16,6,22,6)
    elif key=='sistema':
        ln(2,12,6,12,9,4,14,20,17,12,22,12)
    elif key=='ajuda':
        circ(12,12,9.5);d.arc(box((9,6.5,15,12.5)),176,90,tint,q(1.8));ln(12,12.5,12,13.7);circ(12,17,1,True)
    elif key=='buscar':circ(10,10,7);ln(15,15,21,21)
    elif key=='plus':ln(4,12,20,12);ln(12,4,12,20)
    elif key=='check':ln(4,12,10,18,20,6,w=2.5)
    elif key=='next':ln(9,5,16,12,9,19)
    elif key=='up':ln(4,12,12,4,20,12);ln(12,4,12,20)
    elif key=='external':ln(6,18,18,6);ln(7,6,18,6,18,17)
    elif key=='power':d.arc(box((3,4,21,22)),300,240,tint,q(2));ln(12,2,12,12,w=2.2)
    elif key=='fav':
        pts=[(q(12+sin(i*pi/5)*r),q(12-cos(i*pi/5)*r)) for i,r in enumerate([10,5]*5)]
        d.polygon(pts,tint)
    return im.resize((n,n),Image.Resampling.LANCZOS)

def rounded(cv,x0,y0,x1,y1,r,fill,edge='',width=1,**kwargs):
    r=min(r,(y1-y0)/2,(x1-x0)/2)
    return cv.create_polygon(x0+r,y0,x1-r,y0,x1,y0,x1,y0+r,x1,y1-r,x1,y1,x1-r,y1,x0+r,y1,
            x0,y1,x0,y1-r,x0,y0+r,x0,y0,smooth=True,splinesteps=16,outline=edge,fill=fill,width=width,**kwargs)

def picture(master,key,tint,n=20):
    return ImageTk.PhotoImage(icon(key,tint,n),master=master)

class SoftButton(tk.Canvas):
    """Botão com foco de teclado, acessível com Enter e Espaço."""
    def __init__(self,parent,hub,title,command,primary,accent,size,compact,icon_key=None):
        self.q=hub.q;self.f=hub.font(size,True)
        self.fontdata=tkfont.Font(parent,font=self.f)
        self.cmd=command
        self.title=title
        self.fill=PURPLE if primary else ENTRY
        self.hover='#8669f2' if primary else HOVER
        self.color=accent or TEXT
        self.disabled=FAINT
        self.inactive=False;self.focused=False;self.hot=False;self.down=False
        self.icon_key=icon_key;self.primary=primary
        self.tight=compact
        q=self.q
        super().__init__(parent,width=max(q(33),self.fontdata.measure(tr(title))+q(22+(22 if icon_key else 0))),
                         height=q(30 if compact else max(36,size+21)),highlightthickness=0,bd=0,background=parent.cget('bg'),
                         cursor='hand2',takefocus=True)
        for event,attr,value in (('<Enter>','hot',True),('<Leave>','hot',False),('<FocusIn>','focused',True),
                                  ('<FocusOut>','focused',False),('<ButtonPress-1>','down',True)):
            self.bind(event,lambda e,k=attr,v=value:self._mark(k,v))
        self.bind('<ButtonRelease-1>',self._release)
        self.bind('<Return>',lambda e:self.invoke())
        self.bind('<space>',lambda e:self.invoke())
        self.bind('<Configure>',self.redraw)
    def _mark(self,attr,value):setattr(self,attr,value);self.redraw()
    def _release(self,e):
        if not self.down:return
        self._mark('down',False)
        if 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height():self.invoke()
    def invoke(self):
        if not self.inactive:return self.cmd()
    def configure(self,cnf=None,**kwargs):
        if cnf or not kwargs:return super().configure(cnf,**kwargs)
        for k,attr in [('text','title'),('bg','fill'),('fg','color'),('disabledforeground','disabled'),
                       ('activebackground','hover'),('command','cmd')]:
            if k in kwargs:setattr(self,attr,kwargs.pop(k))
        if 'state' in kwargs:
            self.inactive=kwargs.pop('state')=='disabled'
            kwargs.update(cursor='arrow' if self.inactive else 'hand2',takefocus=not self.inactive)
        if kwargs:super().configure(**kwargs)
        self.redraw()
    config=configure
    def cget(self,key):
        if key=='text':return self.title
        if key=='fg':return self.color
        if key=='bg':return self.fill
        if key=='state':return 'disabled' if self.inactive else 'normal'
        return super().cget(key)
    __getitem__=cget
    def redraw(self,*_):
        w,h=self.winfo_width(),self.winfo_height()
        if w<3 or h<3:return
        self.delete('all')
        bg=self.hover if self.hot and not self.inactive else self.fill
        fg=self.disabled if self.inactive else self.color
        if self.down and self.hot:bg=lerp(bg,'#000000',.14)
        q=self.q
        rounded(self,1,1,w-1,h-1,q(9),bg,GREEN if self.focused else '',q(2))
        text=tr(self.title)
        available=w-q(10+(20 if self.icon_key else 0))
        f=self.f
        if self.fontdata.measure(text)>available:
            f=(self.f[0],-max(q(11),round(-self.f[1]*available/max(1,self.fontdata.measure(text)))))
        center=w/2
        if self.icon_key:
            self.pic=picture(self,self.icon_key,fg,q(16))
            self.create_image((w-self.fontdata.measure(text))/2-q(4),h/2,image=self.pic)
            center+=q(11)
        self.create_text(center,h/2,text=text,fill=fg,font=f)
