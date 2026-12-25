"""Miniaturas e atalhos do Lumen. Cada botão funciona também pelo teclado."""
from .widgets import *

def fit(font,title,width):
    title=idioma.tr(title)
    if font.measure(title)<=width:return title
    lo=0;hi=len(title)
    while hi>lo:
        m=(lo+hi+1)//2
        if font.measure(title[:m]+'…')<=width:lo=m
        else:hi=m-1
    return idioma.verbatim(title[:lo].rstrip()+'…')

def thumbnail(im,n,round_lcd=True):
    if round_lcd:
        im=im.convert('RGB').resize((n,n),Image.Resampling.LANCZOS)
        mask=Image.new('L',(n*2,n*2))
        ImageDraw.Draw(mask).ellipse((0,0,n*2-1,n*2-1),fill=255)
        im.putalpha(mask.resize((n,n),Image.Resampling.LANCZOS))
    else:
        im=im.copy()
        im.thumbnail((n,n),Image.Resampling.LANCZOS)
    return im

class Tile(tk.Canvas):
    def __init__(self,h,p,n,cmd,*,subtitle=False):
        q=h.q
        super().__init__(p,width=1,height=q(n+47+(18 if subtitle else 0)),bg=titled(p),
                         takefocus=True,bd=0,highlightthickness=0,cursor='hand2')
        self.h=h;self.n=n;self.cmd=cmd;self.title='';self.sub=''
        self.on=self.hot=self.chosen=self.star=False;self.pic=None
        self.live=None
        self.fnt=ui.tkfont.Font(root=p,font=h.font(13,True))
        self.small=ui.tkfont.Font(root=p,font=h.font(12))
        self.bind('<Configure>',self.redraw)
        self.bind('<FocusIn>',lambda e:self.state('on',True))
        self.bind('<FocusOut>',lambda e:self.state('on',False))
        self.bind('<Enter>',lambda e:self.state('hot',True))
        self.bind('<Leave>',lambda e:self.state('hot',False))
        for e in ('<Button-1>','<Return>','<space>'):self.bind(e,lambda e:h.call(self.cmd))
    def state(self,name,value):
        if getattr(self,name)!=value:setattr(self,name,value);self.redraw()
    def change(self,im,title,sub='',*,chosen=False,star=False,round_lcd=True):
        self.title=title;self.sub=sub;self.star=star;self.chosen=chosen
        self.pic=ImageTk.PhotoImage(thumbnail(im,self.h.q(self.n),round_lcd),master=self)
        self.redraw()
    def redraw(self,*_):
        w=self.winfo_width();h=self.winfo_height()
        if w<10 or not self.pic:return
        self.delete('all')
        q=self.h.q
        bg=ui.SELECT if self.chosen else ui.HOVER if self.hot else CARD if titled(self.master)==BG else PANE
        rim=GREEN if self.on else VIOLET if self.chosen else '#494867' if self.hot else '#272e43'
        ui.rounded(self,1,1,w-1,h-1,q(13),bg,rim,q(2) if self.chosen or self.on else 1)
        self.create_image(w/2,q(11+self.n*.5),image=self.pic)
        self.create_text(w/2,q(self.n+27),text=fit(self.fnt,self.title,w-q(10)),font=self.fnt,fill=TEXT)
        if self.sub:self.create_text(w/2,q(self.n+45),text=fit(self.small,self.sub,w-q(10)),font=self.small,fill=SOFT)
        if self.star:
            self.badge=ui.picture(self,'fav',WARM,q(14));self.create_image(q(13),q(14),image=self.badge)
        if self.live:
            ui.rounded(self,w-q(40),q(6),w-q(5),q(24),q(6),'#134842')
            self.create_text(w-q(22.5),q(15),text='LCD',fill='#a0ffe8',font=self.h.font(11,True))
        elif self.chosen and self.live is None:
            self.ok=ui.picture(self,'check',GREEN,q(15));self.create_image(w-q(13),q(14),image=self.ok)

def link(h,p,name,title,subtitle,cmd,color=VIOLET):
    q=h.q
    cv=tk.Canvas(p,bg=titled(p),height=q(75),width=1,highlightthickness=0,bd=0,takefocus=1,cursor='hand2')
    cv.pack(fill='x',pady=(0,q(10)))
    cv.pic=ui.picture(cv,name,color,q(22));cv.arrow=ui.picture(cv,'next',FAINT,q(14))
    a=ui.tkfont.Font(root=p,font=h.font(15,True));b=ui.tkfont.Font(root=p,font=h.font(12))
    cv.focused=False;cv.hot=False
    def draw(*_):
        cv.delete('all');w=cv.winfo_width()
        if w<10:return
        ui.rounded(cv,1,1,w-1,q(74),q(14),PANE if cv.hot else CARD,GREEN if cv.focused else EDGE)
        ui.rounded(cv,q(14),q(17),q(54),q(57),q(11),ui.lerp(CARD,color,.15))
        cv.create_image(q(34),q(37),image=cv.pic)
        cv.create_text(q(66),q(26),text=fit(a,title,w-q(92)),font=a,fill=TEXT,anchor='w')
        cv.create_text(q(66),q(48),text=fit(b,subtitle,w-q(88)),font=b,fill=SOFT,anchor='w')
        cv.create_image(w-q(18),q(37),image=cv.arrow)
    def mark(k,v):setattr(cv,k,v);draw()
    cv.bind('<Configure>',draw)
    for event,k,v in [('<FocusIn>','focused',True),('<FocusOut>','focused',False),('<Enter>','hot',True),('<Leave>','hot',False)]:
        cv.bind(event,lambda e,k=k,v=v:mark(k,v))
    for e in ('<Button-1>','<Return>','<space>'):cv.bind(e,lambda e:h.call(cmd))
    return cv

def toggle(h,p,name,selected,detail='',on=None):
    """Linha inteira responde ao clique. Realce de foco e estado legível sem cor."""
    q=h.q
    var=tk.BooleanVar(p,bool(selected))
    bg=titled(p)
    bar=h.row(p,3,7)
    cv=tk.Canvas(bar,width=q(43),height=q(26),bg=bg,highlightthickness=0,bd=0,takefocus=1,cursor='hand2')
    cv.pack(side='right',padx=(q(10),0));var.widget=cv
    txt=h.label(bar,name,14,TEXT,True,bottom=1)
    detail=h.hint(bar,detail,340,bottom=1) if detail else None
    def redraw(*_):
        cv.delete('all');on_state=var.get()
        ui.rounded(cv,q(1),q(2),q(42),q(24),q(11),ui.PURPLE if on_state else EDGE,GREEN if str(cv.tk.call('focus'))==str(cv) else '',q(2))
        center=30 if on_state else 13
        cv.create_oval(q(center-8),q(5),q(center+8),q(21),fill=TEXT if on_state else SOFT,outline='')
    var.trace_add('write',redraw)
    def change(*_):
        var.set(not var.get())
        if on:h.call(on)
    for w in (bar,txt,detail,cv):
        if w:w.configure(cursor='hand2');w.bind('<Button-1>',change)
    for e in ('<space>','<Return>'):cv.bind(e,change)
    for e in ('<FocusIn>','<FocusOut>'):cv.bind(e,redraw)
    redraw()
    return var
