"""Seletor quadrado do boot. Somente arquivos locais, nunca o transporte USB."""
from .widgets import *
from . import recorte_boot as rc
from PIL import ImageEnhance
T=idioma.local

class CropWindow:
    def __init__(self,h,source,name,selected,accept,done):
        self.h=h
        self.source=source
        self.accept=accept
        self.done=done
        self.closed=False
        self.pending=None
        self.busy=False
        self.drag=None
        self.layout=None
        self.writing_slider=False
        self.box=selected or rc.Square.full(*source.original.size)
        self.bg=None
        self.sc=1.
        t=self.win=tk.Toplevel(h.top)
        t.withdraw()
        h.picker=t
        q=h.q
        t.transient(h.top)
        t.configure(bg=BG)
        if not h.s.enabled:t.attributes('-alpha',0)
        t.title(T('Lumen  ·  Recortar imagem','Lumen  ·  Crop image','Lumen  ·  Recadrer l’image'))
        t.protocol('WM_DELETE_WINDOW',self.cancel)
        t.bind('<Escape>',lambda e:self.cancel())
        w=min(q(990),t.winfo_screenwidth()-40)
        height=min(q(660),t.winfo_screenheight()-88)
        px=h.top.winfo_rootx()+(h.top.winfo_width()-w)//2
        py=h.top.winfo_rooty()+(h.top.winfo_height()-height)//2
        if not h.s.enabled:px=py=4200
        t.geometry(f'{w}x{height}{px:+d}{py:+d}')
        t.minsize(min(w,q(798)),min(height,q(580)))
        bar=h.frame(t)
        bar.pack(fill='x',padx=q(20),pady=(q(13),q(7)))
        original=source.original
        h.label(bar,T('Recortar para o boot','Crop for startup','Recadrer pour le démarrage'),22,TEXT,True,bottom=2)
        h.label(bar,idioma.join(crop(name,63),idioma.verbatim(f'    ·    {original.width} × {original.height} px')),
                13,SOFT)
        foot=h.frame(t)
        foot.pack(side='bottom',fill='x',padx=q(20),pady=(q(6),q(12)))
        self.save_btn=h.btn(foot,T('Salvar recorte','Save crop','Enregistrer le cadrage'),self.commit,True,side='right')
        self.back_btn=h.btn(foot,T('Cancelar','Cancel','Annuler'),self.cancel,side='right')
        self.note=h.label(foot,T('Salva neste PC. A imagem da fan só muda ao aplicar no boot.',
                            'Saved on this PC. Apply separately to change the fan’s startup image.',
                            'Copie locale. Appliquez-la séparément pour modifier le démarrage du LCD.'),
                         13,SOFT,wrap=430,top=5)
        body=h.frame(t)
        body.pack(fill='both',expand=True,padx=q(20))
        side=h.frame(body,color=CARD)
        side.configure(width=q(275))
        side.pack(fill='y',side='right',padx=(q(14),0))
        side.pack_propagate(False)
        controls=h.frame(side,color=CARD)
        controls.pack(fill='both',expand=True,padx=q(16),pady=q(13))
        h.label(controls,T('PRÉVIA DO LCD','LCD PREVIEW','APERÇU DU LCD'),12,VIOLET,True,anchor='center',bottom=8)
        self.n=min(204,max(145,round(height*100/q(100))-426))
        self.view=h.canvas(controls,self.n,self.n,bg=CARD)
        h.label(controls,'400 × 400 px',17,TEXT,True,anchor='center',bottom=3)
        self.ratio=h.label(controls,'',13,SOFT,anchor='center',bottom=2)
        h.line(controls,8,7)
        r=h.row(controls,bottom=4)
        self.percent=tk.Label(r,fg=GREEN,bg=CARD,font=h.font(13,True),bd=0)
        self.percent.pack(side='right')
        h.label(r,T('Área selecionada','Selection size','Zone sélectionnée'),13,TEXT,True,bottom=0)
        self.var=tk.IntVar(controls,self.box.side)
        self.slider=tk.Scale(controls,from_=1,to=min(self.box.w,self.box.h),
                        variable=self.var,orient='horizontal',showvalue=False,sliderlength=q(16),width=q(10),
                        highlightthickness=0,bg=GREEN,troughcolor=EDGE,bd=0,activebackground=VIOLET,
                        relief='flat',sliderrelief='flat',cursor='hand2')
        self.slider.pack(fill='x',pady=(q(3),q(8)))
        self.trace=self.var.trace_add('write',self.resized)
        self.rotate_btn,self.reset_btn=h.buttons(controls,
                (T('Girar 90°','Rotate 90°','Tourner 90°'),self.rotate),
                (T('Redefinir','Reset','Réinitialiser'),self.reset),compact=True)
        self.guide=h.check(controls,T('Guia circular','Circle guide','Guide circulaire'),True,self.request)
        pane=h.frame(body)
        pane.pack(fill='both',expand=True)
        tip=h.frame(pane)
        tip.pack(side='bottom',fill='x',pady=(q(6),0))
        self.tip=h.hint(tip,T('Arraste a área ou os cantos. Use a roda para ajustar o tamanho e as setas para mover.',
                       'Drag the selection or its corners. Use the wheel to resize and the arrow keys to move.',
                       'Déplacez la sélection ou ses coins. Utilisez la molette pour redimensionner et les flèches pour déplacer.'),
                         574,bottom=0)
        self.cv=cv=tk.Canvas(pane,bg='#070b14',borderwidth=0,highlightthickness=1,
                        highlightbackground=EDGE,highlightcolor=VIOLET,takefocus=True,width=q(200),height=q(150))
        cv.pack(fill='both',expand=True)
        cv.bind('<Configure>',self.reflow)
        cv.bind('<ButtonPress-1>',self.press)
        cv.bind('<B1-Motion>',self.move)
        cv.bind('<ButtonRelease-1>',self.release)
        cv.bind('<MouseWheel>',self.wheel)
        cv.bind('<Motion>',self.hover)
        for key,x,y in [('Up',0,-1),('Down',0,1),('Left',-1,0),('Right',1,0)]:
            cv.bind('<'+key+'>',lambda e,u=x,v=y:self.nudge(e,u,v))
        for key,z in [('plus',.9),('equal',.9),('minus',1/.9),('KP_Add',.9),('KP_Subtract',1/.9)]:
            cv.bind('<'+key+'>',lambda e,k=z:self.scale(k))
        t.deiconify()
        if h.s.enabled:
            t.lift()
            t.grab_set()
            cv.focus_set()
        self.request()
    def reflow(self,e):
        if e.width<=12 or self.closed:return
        self.tip.configure(wraplength=max(100,e.width-4))
        self.note.configure(wraplength=max(180,self.win.winfo_width()-self.h.q(365)))
        self.request()
    def request(self):
        if not self.closed and self.pending is None:self.pending=self.win.after(14,self.paint)
    def paint(self):
        self.pending=None
        if self.closed:return
        cv=self.cv
        w,h=cv.winfo_width(),cv.winfo_height()
        if min(w,h)<24:return
        box=self.box
        q=self.h.q
        page=(w,h,box.turn)
        if self.layout!=page:
            self.layout=page
            scale=min((w-q(32))/box.w,(h-q(32))/box.h)
            self.sc=scale
            self.sw,self.sh=max(1,round(box.w*scale)),max(1,round(box.h*scale))
            self.ox,self.oy=(w-self.sw)//2,(h-self.sh)//2
            proxy=self.source.small
            if box.turn:proxy=proxy.transpose(rc.ROTATE[box.turn])
            self.bg=proxy.resize((self.sw,self.sh),Image.Resampling.LANCZOS)
            self.dim=ImageEnhance.Brightness(self.bg).enhance(.32)
        a,b,c,d=self.rect()
        left,top=round(a)-self.ox,round(b)-self.oy
        right,bottom=round(c)-self.ox,round(d)-self.oy
        layer=self.dim.copy()
        layer.paste(self.bg.crop((left,top,right,bottom)),(left,top))
        self.photo=ImageTk.PhotoImage(layer,master=cv)
        if cv.find_withtag('source'):
            cv.itemconfigure('source',image=self.photo)
            cv.coords('source',self.ox,self.oy)
        else:cv.create_image(self.ox,self.oy,image=self.photo,anchor='nw',tags='source')
        cv.delete('guide')
        if self.guide.get() and c-a>=q(30):
            cv.create_oval(a+1,b+1,c-1,d-1,outline='#f4f8ff',width=max(1,q(1)),dash=(4,4),tags='guide')
        if self.drag and c-a>=q(72):
            for u in (1/3,2/3):
                x,y=a+(c-a)*u,b+(d-b)*u
                cv.create_line(x,b,x,d,fill='#d3e6ee',dash=(1,3),tags='guide')
                cv.create_line(a,y,c,y,fill='#d3e6ee',dash=(1,3),tags='guide')
        cv.create_rectangle(a-1,b-1,c+1,d+1,outline='#081921',width=max(1,q(3)),tags='guide')
        cv.create_rectangle(a,b,c,d,outline=GREEN,width=max(1,q(2)),tags='guide')
        r=min(q(5),max(2,(c-a)/8))
        for x,y in ((a,b),(c,b),(a,d),(c,d)):
            cv.create_rectangle(x-r,y-r,x+r,y+r,fill='#ecfffe',outline='#24544e',tags='guide')
        self.h.picture(self.view,self.source.preview(box,q(self.n)),self.n)
        set_text(self.percent,idioma.verbatim(f'{box.side} px'))
        caption=T('A área será ampliada','Selection will be enlarged','La zone sera agrandie') if box.side<400 else T('Formato quadrado','Square format','Format carré')
        set_text(self.ratio,caption,WARM if box.side<400 else SOFT)
        if self.var.get()!=box.side:
            self.writing_slider=True
            try:self.var.set(box.side)
            finally:self.writing_slider=False
    def rect(self):
        b=self.box
        x=self.ox+b.x*self.sc
        y=self.oy+b.y*self.sc
        return x,y,x+b.side*self.sc,y+b.side*self.sc
    def hit(self,x,y):
        if not self.layout:return ''
        a,b,c,d=self.rect()
        near=min(self.h.q(13),max(3,(c-a)/3))
        if min(abs(a-x),abs(c-x))<=near and min(abs(b-y),abs(d-y))<=near:
            return ('n' if abs(b-y)<abs(d-y) else 's')+('w' if abs(a-x)<abs(c-x) else 'e')
        if a<=x<=c and b<=y<=d:return 'move'
        if self.ox<=x<=self.ox+self.sw and self.oy<=y<=self.oy+self.sh:return 'center'
        return ''
    def hover(self,e):
        if self.busy or self.drag:return
        zone=self.hit(e.x,e.y)
        cursor={'move':'fleur','center':'crosshair','nw':'size_nw_se','se':'size_nw_se',
                'ne':'size_ne_sw','sw':'size_ne_sw'}.get(zone,'arrow')
        if self.cv.cget('cursor')!=cursor:self.cv.configure(cursor=cursor)
    def set(self,box):
        if not self.closed and not self.busy:
            self.box=box
            self.request()
    def press(self,e):
        if self.busy:return
        self.cv.focus_set()
        key=self.hit(e.x,e.y)
        if not key:return
        if key=='center':
            half=self.box.side/2
            self.set(self.box.move((e.x-self.ox)/self.sc-half,(e.y-self.oy)/self.sc-half))
            key='move'
        self.drag=(key,self.box,e.x,e.y)
        self.request()
    def move(self,e):
        if self.busy or not self.drag:return
        key,box,x,y=self.drag
        dx,dy=(e.x-x)/self.sc,(e.y-y)/self.sc
        if key=='move':self.set(box.move(box.x+dx,box.y+dy))
        else:self.set(box.corner(key,dx,dy))
    def release(self,e):
        if self.drag:self.move(e)
        self.drag=None
        self.request()
    def nudge(self,e,x,y):
        step=10 if e.state&1 else 1
        self.set(self.box.move(self.box.x+x*step,self.box.y+y*step))
        return 'break'
    def wheel(self,e):
        if self.drag or not self.layout or not e.delta:return 'break'
        a,b,c,d=self.rect()
        at=((e.x-a)/(c-a),(e.y-b)/(d-b)) if a<=e.x<=c and b<=e.y<=d else None
        return self.scale(.9**max(-6,min(6,e.delta/120)),at)
    def scale(self,k,at=None):
        n=self.box.side
        self.set(self.box.resize(min(n-1,n*k) if k<1 else max(n+1,n*k),at))
        return 'break'
    def resized(self,*_):
        if not self.writing_slider:self.set(self.box.resize(self.var.get()))
    def rotate(self):
        self.drag=None
        self.set(self.box.rotate())
    def reset(self):
        self.drag=None
        self.set(rc.Square.full(*self.source.original.size))

    def commit(self):
        if self.busy or self.closed or self.h.job:return
        self.busy=True
        box,source=self.box,self.source
        self.save_btn.configure(state='disabled')
        self.back_btn.configure(state='disabled')
        self.slider.configure(state='disabled')
        set_text(self.note,T('Salvando em 400 × 400…','Saving at 400 × 400…','Enregistrement en 400 × 400…'),GREEN)
        def save(stop,progress):
            try:
                result=box.extract(source.original)
                if stop.is_set():return None
                rc.save_image(result,original=source.path)
                return result
            except (OSError,ValueError,RuntimeError,MemoryError):
                return None
        def finish(result):
            if self.closed:return
            if result is None:
                set_text(self.note,T('Falha ao salvar o recorte. Verifique a pasta local.',
                    'Could not save this crop. Check the local folder.',
                    'Enregistrement impossible. Vérifiez le dossier local.'),BAD)
                return
            callback=self.accept
            self.close()
            callback(result,source,box)
        def unlock():
            if self.closed:return
            self.busy=False
            self.save_btn.configure(state='normal')
            self.back_btn.configure(state='normal')
            self.slider.configure(state='normal')
        self.h.work(T('Salvando recorte…','Saving crop…','Enregistrement…'),save,finish,cleanup=unlock)
    def cancel(self):
        if not self.busy:self.close()
        return 'break'
    def close(self):
        if self.closed:return
        self.closed=True
        if self.pending is not None:self.win.after_cancel(self.pending)
        if self.h.picker is self.win:self.h.picker=None
        self.var.trace_remove('write',self.trace)
        if self.win.grab_current()==self.win:self.win.grab_release()
        self.win.destroy()
        self.source=self.photo=self.bg=self.dim=None
        self.done()
