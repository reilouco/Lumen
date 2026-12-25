"""Controles comuns da janela de personalização. Nenhum trabalho em segundo plano ao fechar."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from pathlib import Path
import math,threading,time
from . import ui_local as tk
from .ui_local import ttk,messagebox,colorchooser,filedialog
from PIL import Image,ImageTk,ImageDraw
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,FAINT,GREEN,VIOLET,WARM,BAD,set_text
from . import options as op,library,program,paleta,profiles,media
from . import identity as ui
from . import idioma

def personal(items):return [(v,idioma.verbatim(v)) for v in items]
def choices(items):
    return [(v,str(v)) if not isinstance(v,tuple) else v for v in items]
def index(items,current):
    return next((i for i,(k,v) in enumerate(items) if k==current),0)
def clean(v):
    return ' '.join(v.split())
def integer(v,title='valor'):
    try:return int(v.get().strip())
    except (ValueError,TypeError):raise ValueError('Use um número inteiro em '+title+'.')
def hhmm(m):return f'{m//60:02d}:{m%60:02d}'
def minutes(text):
    try:
        h,m=map(int,text.strip().split(':'))
        if 0<=h<24 and 0<=m<60:return h*60+m
    except Exception:pass
    raise ValueError('Use o formato 24 h, por exemplo 22:30.')
def crop(text,n=50):
    text=idioma.tr(text)
    return text if len(text)<=n else idioma.verbatim(text[:n-1].rstrip()+'…')
def brightness(items):
    return [(k,'Herdar do horário' if k<0 else 'Conservar no visor' if k==0 else str(k)+'%') for k in items]
def titled(parent):
    return parent.cget('bg')
def setvar(obj,value):
    if isinstance(obj,Choice):obj.put(value)
    else:obj.set(str(value))

class Choice:
    def __init__(self,hub,parent,items,current=None,on=None):
        self.h=hub
        self.widget=ttk.Combobox(parent,state='readonly',style='SL.TCombobox',font=hub.font(14),width=1,height=15)
        self.widget.pack(fill='x',ipady=hub.q(3),pady=(0,hub.q(5)))
        self.options(items,current)
        if on:self.widget.bind('<<ComboboxSelected>>',lambda _:hub.call(on))
        self.widget.bind('<MouseWheel>',lambda e:hub.wheel(e))
    def options(self,items,current=None):
        self.items=choices(items)
        # Dois vídeos com o mesmo título precisam continuar selecionáveis.
        labels=[];seen=set()
        for k,v in self.items:
            label=v
            if label in seen:label=v+'  ·  '+str(k)[:6]
            seen.add(label);labels.append(label)
        self.widget.configure(values=labels)
        self.put(current)
    def put(self,current):
        if self.items:self.widget.current(index(self.items,current))
        else:self.widget.set('')
    def get(self):
        i=self.widget.current()
        return self.items[i][0] if 0<=i<len(self.items) else ''

class Controls:
    def __init__(self,plus):
        self.s=plus;self.a=plus.a;self.d=plus.d
        self.q=self.a.q;self.font=self.a.font
        self.top=None;self.page='';self.status=None
        self.later=set();self.disposers=[]
        self.job=None;self.poll_id=None;self.last_error=''
        self.last_scope=None
        self.closed=False
    @property
    def c(self):return self.s.c
    @property
    def conf(self):return self.c.studio
    @property
    def general(self):return self.s.g
    def say(self,msg,tone=GREEN):
        if self.closed or not self.status:return
        set_text(self.status,idioma.verbatim(crop(msg if isinstance(msg,str) else str(msg),101).replace('\n','  ·  ')),tone)
    def error(self,exc):
        self.last_error=str(exc) or 'Revise os valores.'
        self.say(self.last_error,BAD)
    def call(self,proc,*args):
        if self.closed:return
        try:return proc(*args)
        except Exception as exc:self.error(exc)
    def yes(self,prompt):
        return messagebox.askyesno('Lumen',prompt,parent=self.top,default='no')
    def later_on(self,ms,callback):
        def step():
            self.later.discard(token)
            self.call(callback)
        token=self.top.after(ms,step);self.later.add(token)
        return token
    def every(self,ms,callback,*,immediate=True):
        def step():
            visible=self.top.state() in ('normal','zoomed') and not self.a.lcd.sleep_mode
            if visible and callback() is False:return
            self.later_on(ms if visible else max(400,ms),step)
        if immediate:step()
        else:self.later_on(ms,step)
    def release(self):
        for token in self.later:
            try:self.top.after_cancel(token)
            except tk.TclError:pass
        self.later.clear()
        for f in self.disposers:
            try:f()
            except Exception:pass
        self.disposers.clear()
    def commit(self,data,*,refresh=True,msg='Alterações salvas neste PC.',**values):
        self.c.change(studio=data,**values)
        self.publish(refresh)
        self.say(msg)
    def publish(self,refresh=True):
        self.s.configure()
        if refresh:self.d.apply_program()
        if self.d.page:
            view=self.d.page
            view.draw_grid=True
            if view.selected not in self.c.cards:view.selected=self.c.base.card
            if self.d.open:view.show(view.section,requested=view.selected)
        self.s.plan(time.monotonic())
        self.a.renderer.notify()
        self.a.actions_key=None
    def update_general(self,settings,msg='Preferências salvas.'):
        self.commit(dict(self.conf,general=dict(self.general,**settings)),refresh=False,msg=msg)
    def gallery(self,key=None,section=0):
        if section==0:return self.open('galeria',key)
        if section==2:return self.open('ajustes')
        return self.legacy(key,section)
    def legacy(self,key=None,section=0):
        self.hide()
        if self.job:return
        self.d.restore()
        if not self.d.page:self.d.library(section)
        self.d.page.show(section,requested=key)
    def go_home(self,page=0):
        self.hide()
        if self.job:return
        self.d.restore()
        if self.d.open:self.d.page.hide()
        self.a.show(page)
    def cancel(self):
        if self.job:
            self.job[0].set()
            self.say('Cancelando a operação…',WARM)
    def work(self,description,action,success,cleanup=None,*,discard=None):
        if self.job:raise ValueError('Uma operação já está em andamento.')
        stop=threading.Event()
        progress=[None]
        def progress_fn(p,*extra):
            progress[0]=str(p) if type(p) is str else str(round(100*min(1,p/(extra[0] if extra else 1))))+'%'
        result=[]
        ownership=threading.Lock()
        def drop():
            with ownership:
                if not discard or not result or not result[0][0]:return
                _,item=result.pop()
            try:discard(item)
            except Exception:pass
        self.drop_job=drop
        def execute():
            try:result.append((True,action(stop,progress_fn)))
            except Exception as e:result.append((False,e))
            if self.closed or stop.is_set():drop()
        # Ao sair o processo espera somente pela conclusão/cancelamento do arquivo em curso.
        thread=threading.Thread(target=execute,name='SL · criação local',daemon=False)
        self.job=(stop,thread)
        self.cancel_btn.pack(side='right',padx=self.q(10))
        self.say(description,SOFT)
        def done():
            self.poll_id=None
            if self.closed:return
            if thread.is_alive():
                if progress[0] and not stop.is_set():self.say(description+'    '+progress[0],SOFT)
                self.poll_id=self.top.after(125,done)
                return
            self.job=None;self.drop_job=None;self.cancel_btn.pack_forget()
            if cleanup:self.call(cleanup)
            if stop.is_set():drop()
            if result and result[0][0]:
                if not stop.is_set():self.call(success,result[0][1])
                else:self.say('Operação cancelada.',SOFT)
            elif stop.is_set():self.say('Operação cancelada.',SOFT)
            else:self.error(result[0][1] if result else 'Não foi possível concluir.')
        thread.start()
        self.poll_id=self.top.after(90,done)
    def frame(self,p,*,color=None,pad=0):
        return tk.Frame(p,bg=color or titled(p),bd=0,padx=self.q(pad),pady=self.q(pad))
    def row(self,p,top=0,bottom=0):
        w=self.frame(p);w.pack(fill='x',pady=(self.q(top),self.q(bottom)))
        return w
    def split(self,p,weights=(1,1),gap=12,top=0,bottom=0):
        r=self.row(p,top,bottom)
        boxes=[]
        for i,k in enumerate(weights):
            r.columnconfigure(i,weight=k,uniform='line')
            f=self.frame(r)
            f.grid(row=0,column=i,sticky='new',padx=(self.q(gap) if i else 0,0))
            boxes.append(f)
        return boxes
    def columns(self,weights=(1,1)):
        return self.split(self.body,weights,gap=15)
    def line(self,p,top=7,bottom=9):
        tk.Frame(p,bg=EDGE,height=1).pack(fill='x',pady=(self.q(top),self.q(bottom)))
    def label(self,p,msg='',size=14,tone=TEXT,bold=False,*,wrap=0,top=0,bottom=4,anchor='w',bg=None):
        w=tk.Label(p,text=msg,font=self.font(size,bold),fg=tone,bg=bg or titled(p),bd=0,
                     anchor=anchor,padx=0,pady=0,justify='left' if anchor=='w' else 'center',
                     wraplength=self.q(wrap) if wrap else 0)
        if wrap:
            limit=self.q(wrap)
            def fit_text(event):
                if event.width<self.q(48):return
                width=min(limit,event.width-self.q(3))
                if int(w.cget('wraplength'))!=width:w.configure(wraplength=width)
            w.bind('<Configure>',fit_text,add='+')
        w.pack(fill='x',pady=(self.q(top),self.q(bottom)))
        return w
    def hint(self,p,msg='',wrap=365,*,tone=SOFT,top=1,bottom=7):
        return self.label(p,msg,13,tone,wrap=wrap,top=top,bottom=bottom)
    def panel(self,p,title='',kicker='',pad=16):
        wrap=tk.Canvas(p,bg=titled(p),bd=0,highlightthickness=0,width=1,height=1)
        wrap.pack(fill='x',pady=(0,self.q(14)))
        def resize(e):
            wrap.delete('plate')
            ui.rounded(wrap,1,1,e.width-1,e.height-1,self.q(15),CARD,'#232a3d',1,tags='plate')
        wrap.bind('<Configure>',resize)
        w=self.frame(wrap,color=CARD)
        w.pack(fill='both',expand=True,padx=self.q(max(7,pad)),pady=self.q(max(7,pad)))
        w.plate=wrap
        if kicker:self.label(w,kicker.upper(),11,VIOLET,True,bottom=5)
        if title:self.label(w,title,18,TEXT,True,bottom=11)
        return w
    def btn(self,p,title,cmd,primary=False,*,side=None,accent=None,size=14,compact=False,pady=4,icon=None):
        b=ui.SoftButton(p,self,title,lambda:self.call(cmd),primary,accent,size,compact,icon)
        if side:b.pack(side=side,padx=(0,self.q(7)),pady=self.q(pady))
        else:b.pack(fill='x',pady=self.q(pady))
        return b
    def buttons(self,p,*pairs,compact=False):
        result=[]
        for part,pair in zip(self.split(p,[1]*len(pairs),gap=7),pairs):
            result.append(self.btn(part,*pair,compact=compact))
        return result
    def title(self,p,msg):
        if msg:self.label(p,msg,13,SOFT,True,top=3,bottom=3)
    def choose(self,p,title,items,selected=None,on=None):
        self.title(p,title)
        return Choice(self,p,items,selected,on)
    def entry(self,p,name,value='',*,width=1):
        self.title(p,name)
        var=tk.StringVar(p,value)
        e=tk.Entry(p,textvariable=var,relief='flat',bd=0,insertbackground=GREEN,font=self.font(14),width=width,
                   bg=ENTRY,fg=TEXT,selectbackground='#376588',selectforeground=TEXT,highlightthickness=1,
                   highlightbackground=EDGE,highlightcolor=GREEN)
        e.pack(fill='x',ipady=self.q(5),pady=(0,self.q(5)))
        var.widget=e
        return var
    def check(self,p,title,value,on=None):
        v=tk.BooleanVar(p,bool(value))
        c=tk.Checkbutton(p,text=title,variable=v,bg=titled(p),fg=TEXT,activebackground=titled(p),
                         activeforeground=GREEN,selectcolor=ENTRY,highlightthickness=0,bd=0,
                         command=lambda:self.call(on) if on else None,anchor='w',justify='left',font=self.font(14),cursor='hand2')
        c.bind('<Configure>',lambda e:c.configure(wraplength=max(1,e.width-self.q(30))) if e.width>self.q(90) and int(c.cget('wraplength'))!=e.width-self.q(30) else None)
        c.pack(fill='x',pady=self.q(3))
        v.widget=c
        return v
    def color(self,p,name,value,on=None):
        self.title(p,name)
        var=tk.StringVar(p,value)
        def open_color():
            from .palette_popup import show
            show(self,var)
        b=self.btn(p,'',open_color,compact=True)
        def paint(*args):
            col=var.get()
            op.rgb(col);r,g,bl=bytes.fromhex(col[1:])
            b.configure(bg=col,fg=BG if r*.3+g*.6+bl*.1>145 else '#ffffff',text=col.upper(),activebackground=ui.lerp(col,'#ffffff',.08))
            if args and on:self.call(on)
        paint()
        var.trace_add('write',paint)
        var.widget=b
        return var
    def slider(self,p,name,value,lo=0,hi=100,unit='%',on=None):
        v=tk.IntVar(p,value)
        r=self.row(p)
        w=tk.Label(r,fg=SOFT,bg=titled(p),text=name,font=self.font(13,True),anchor='w',bd=0)
        w.pack(side='left')
        val=tk.Label(r,bg=titled(p),fg=GREEN,font=self.font(13,True),bd=0)
        val.pack(side='right')
        def change(*_):
            val.configure(text=str(v.get())+unit)
            if _ and on:self.call(on)
        change()
        x=tk.Scale(p,from_=lo,to=hi,variable=v,showvalue=False,sliderlength=self.q(14),width=self.q(10),
                   orient='horizontal',highlightthickness=0,bg=GREEN,troughcolor=EDGE,bd=0,activebackground=VIOLET,
                   relief='flat',sliderrelief='flat',cursor='hand2')
        x.pack(fill='x',pady=(self.q(4),self.q(9)))
        v.trace_add('write',change)
        return v
    def listbox(self,p,n=6,on=None):
        r=self.row(p,bottom=6)
        box=tk.Listbox(r,width=1,height=n,font=self.font(14),bg=BG,fg=TEXT,selectbackground='#285353',
                       selectforeground='#bcfff0',exportselection=False,relief='flat',highlightthickness=0,
                       activestyle='none',bd=4)
        scroll=ttk.Scrollbar(r,orient='vertical',command=box.yview)
        scroll.pack(side='right',fill='y')
        box.configure(yscrollcommand=scroll.set);box.pack(fill='x',expand=True)
        if on:box.bind('<<ListboxSelect>>',lambda _:self.call(on))
        return box
    def canvas(self,p,w,h,bg=BG):
        c=tk.Canvas(p,width=self.q(w),height=self.q(h),bg=bg,bd=0,highlightthickness=0)
        c.pack(pady=(0,self.q(6)))
        return c
    def picture(self,cv,im,size,*,round_lcd=True,guide=False,tag='frame'):
        n=self.q(size)
        if im.size!=(n,n):im=im.resize((n,n),Image.Resampling.LANCZOS)
        if round_lcd:
            mask=Image.new('L',(n,n));ImageDraw.Draw(mask).ellipse((0,0,n-1,n-1),fill=255)
            dst=Image.new('RGB',(n,n),cv.cget('bg'))
            dst.paste(im,(0,0),mask);im=dst
        photo=ImageTk.PhotoImage(im,master=cv)
        cv._frame=photo
        if not cv.find_withtag(tag):cv.create_image(0,0,image=photo,tags=tag,anchor='nw')
        else:cv.itemconfigure(tag,image=photo)
        cv.tag_lower(tag)
        if guide and not cv.find_withtag('margem'):
            p=self.q(17)
            cv.create_oval(p,p,n-p,n-p,outline='#83cbd2',dash=(3,5),tags='margem')
    def cards(self,*,only=None):
        return [(c.id,c.caption) for c in sorted(self.c.cards.values(),
              key=lambda k:(k.id not in self.c.stars,k.caption.casefold())) if only is None or only(c)]
    def tags(self):
        snapshot=self.d.watch.state
        owners={p.id:p.name for p in snapshot.items}
        tags=[('base','Geral')]
        tags.extend((p.id,idioma.verbatim(p.name+('   •' if p.active else ''))) for p in snapshot.items)
        for t in sorted(op.all_tags(self.conf)|self.c.links.keys()):
            p,_,app=t.partition('|')
            if p=='base' and not app or not app and p in owners:continue
            base='Geral' if p=='base' else owners.get(p,'Ausente  ·  '+p[:8])
            tags.append((t,idioma.join(idioma.verbatim(base) if p in owners else base,idioma.verbatim('  /  '+app if app else ''))))
        return tags
    def scope(self,p,on=None,key=None):
        current=key or self.last_scope or self.s.tag
        def change():
            self.last_scope=field.get()
            if on:on()
        field=self.choose(p,'Aplicar em',self.tags(),current,change)
        return field
