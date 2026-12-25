"""Placa ANSI interativa. Atualiza só as teclas que mudaram na janela visível."""
from __future__ import annotations
from functools import lru_cache
from .widgets import tk,ui,GREEN,TEXT,FAINT,BG,EDGE,idioma
from .vata_mapa import KEYS,EXTRA,WIDTH,HEIGHT,INDEX,ZERO

@lru_cache(maxsize=4096)
def colors(trio):
    strength=max(trio)
    if strength<2:return '#1b2030','#2b344b','#8190a8'
    r,g,b=trio
    # A legenda continua legível mesmo no branco suave de 15%.
    def tint(base,v):
        return '#'+bytes(min(255,round(a+x*v)) for a,x in zip(base,(r,g,b))).hex()
    return tint((23,28,40),.28),tint((37,45,65),.74),tint((185,192,209),.6)
class Board:
    def __init__(self,hub,parent,*,extra=False,pick=None,hover=None,drag=False):
        self.h=hub;self.rows=KEYS+EXTRA if extra else KEYS;self.extra=extra
        self.pick=pick;self.hover=hover;self.hot=None;self.drag=drag
        self.frame=ZERO;self.selected=frozenset();self.chips={};self.boxes={};self.last=None
        self.cv=cv=tk.Canvas(parent,bg='#0e121f',highlightthickness=0,bd=0,width=1,height=hub.q(210))
        cv.pack(fill='x',pady=(hub.q(2),hub.q(6)))
        cv.bind('<Configure>',self.resize)
        if pick or hover:
            cv.bind('<Motion>',self.move);cv.bind('<Leave>',lambda _:self.over(None))
        if pick:
            cv.bind('<Button-1>',lambda e:self.tap(e,1))
            cv.bind('<Button-3>',lambda e:self.tap(e,3))
            if drag:
                cv.bind('<B1-Motion>',lambda e:self.tap(e,1,True))
                cv.bind('<B3-Motion>',lambda e:self.tap(e,3,True))
    def resize(self,e):
        if e.width<=20 or self.last==e.width:return
        self.last=e.width
        q=self.h.q;cv=self.cv;cv.delete('all')
        self.boxes.clear();self.chips.clear()
        margin=q(11);offset=5 if self.extra else 0
        unit=min(q(14),(e.width-margin*2)/WIDTH)
        dx=(e.width-unit*WIDTH)*.5
        height=round((HEIGHT+offset)*unit+2*margin)
        if e.height!=height:cv.configure(height=height)
        u=unit*4
        gap=max(1.,unit*.21)
        font=self.h.font(min(14,max(9,round(u*.37*100/max(1,q(100))))),True)
        small=self.h.font(min(12,max(8,round(u*.29*100/max(1,q(100))))),True)
        for k in self.rows:
            x=dx+unit*k.x;y=margin+unit*(offset+k.y)
            w=unit*k.w;h=unit*k.h
            self.boxes[k.id]=(x,y,x+w,y+h)
            face=ui.rounded(cv,x+gap,y+gap,x+w-gap,y+h-gap,unit*.62,'#131724',EDGE,1)
            label=cv.create_text(x+w*.5,y+h*.5-1,text=idioma.verbatim(k.title),font=small if len(k.title)>2 else font,fill=TEXT)
            self.chips[k.id]=(face,label)
        if self.extra:
            for i in range(9):
                cv.create_line(dx+(81+i*.75)*unit,margin+unit,dx+(81+i*.75)*unit,margin+unit*3,
                    fill=('#54627e' if i%2 else '#30374e'),width=max(1,int(unit*.2)))
        self.paint(self.frame,self.selected,force=True)
    def paint(self,frame=None,selected=(),force=False):
        frame=frame if isinstance(frame,bytes) and len(frame)==312 else ZERO
        selected=frozenset(selected)
        if not force and frame==self.frame and self.selected==selected:return
        previous=self.selected;old=self.frame;self.selected=selected;self.frame=frame
        for i,k in enumerate(self.rows):
            if k.id not in self.chips:continue
            chunk=frame[3*i:3*i+3] if i<104 else bytes((48,64,100))
            if not force and (k.id in previous)==(k.id in selected) and (i>=104 or chunk==old[3*i:3*i+3]):continue
            self.key(k.id,chunk)
    def key(self,name,chunk=None):
        if name not in self.chips:return
        if chunk is None:
            pos=3*INDEX.get(name,104);chunk=self.frame[pos:pos+3] or bytes((48,64,100))
        base,line,fg=colors(chunk)
        focused=name==self.hot
        if name in self.selected:line=GREEN
        if focused:line='#ffffff'
        face,label=self.chips[name]
        self.cv.itemconfigure(face,fill=base,outline=line,width=max(2,self.h.q(2)) if name in self.selected or focused else 1)
        self.cv.itemconfigure(label,fill=fg)
    def coord(self,e):
        return next((k for k,(x,y,r,b) in self.boxes.items() if x<=e.x<r and y<=e.y<b),None)
    def over(self,k):
        if self.hot==k:return
        prev=self.hot;self.hot=k;self.key(prev);self.key(k)
        self.cv.configure(cursor='hand2' if k and self.pick else '')
        if self.hover:self.h.call(self.hover,k)
    def move(self,e):self.over(self.coord(e))
    def tap(self,e,button,moving=False):
        k=self.coord(e)
        if moving and k==self.hot:return
        self.over(k)
        if k:self.h.call(self.pick,k,button,moving)
        return 'break'
