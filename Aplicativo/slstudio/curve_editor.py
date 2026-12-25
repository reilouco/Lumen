"""Editor da proteção. O rascunho é local e apenas Aplicar transmite a tabela."""
from __future__ import annotations
import queue,threading,time
from . import ui_local as tk
from .ui_local import messagebox
from PIL import Image,ImageDraw,ImageTk
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,FAINT,GREEN,WARM,BAD,VIOLET,set_text
from . import fan_curve as fc

W,H=904,622
AX,BX,AY,BY=54,514,28,209

class Editor:
    def __init__(self,a,driver):
        self.a=a
        self.driver=driver
        self.pid=driver.session_pid
        r=driver.latest
        self.saved=self.nodes=r.points
        self.fallback=r.curve_fallback
        self.current=None
        self.pending=False
        self.busy=False
        self.problem=''
        self.message=''
        self.responses=queue.SimpleQueue()
        self.drag=self.hover=None
        self.next=0.
        self.silent=False
        self.window=w=tk.Toplevel(a.root)
        w.withdraw()
        w.title('Lumen    •    Curva da fan')
        w.configure(bg=BG)
        w.resizable(False,False)
        w.transient(a.root)
        q=a.q
        x=a.root.winfo_rootx()+(a.root.winfo_width()-q(W))//2
        y=a.root.winfo_rooty()+(a.root.winfo_height()-q(H))//2
        w.geometry(f'{q(W)}x{q(H)}+{max(0,x)}+{max(0,y)}')
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Control-s>',lambda e:self.commit())
        w.bind('<Return>',lambda e:self.check())
        a.txt(w,'NÚCLEO SL     /     AMD E INTEL',24,14,350,21,12,GREEN,True)
        a.txt(w,'Curva da fan',23,33,340,40,27,TEXT,True)
        self.live=[]
        for i,label in enumerate(('CPU AGORA','PEDIDO SL','ROTAÇÃO')):
            col=447+i*148
            a.txt(w,label,col,15,134,20,11,FAINT,True,'e')
            self.live.append(a.txt(w,'—',col,35,134,32,20,TEXT,True,'e'))
        chart=a.box(w,24,88,548,337)
        a.txt(chart,'PWM mínimo',18,12,168,28,16,TEXT,True)
        self.peek=a.txt(chart,'',196,12,332,28,15,GREEN,True,'e')
        self.cv=cv=a.place(tk.Canvas(chart,bg=CARD,bd=0,highlightthickness=0,cursor='crosshair'),
                             0,46,548,249)
        cv.bind('<Motion>',self.track)
        cv.bind('<Leave>',lambda _:self.inspect(None))
        cv.bind('<ButtonPress-1>',self.press)
        cv.bind('<B1-Motion>',self.move)
        cv.bind('<ButtonRelease-1>',self.drop)
        cv.bind('<Double-Button-1>',self.double)
        self.legend=a.txt(chart,'',18,297,511,28,13,SOFT)
        info=a.box(w,24,437,548,90)
        limit=getattr(r,'trip',80) or 80
        a.txt(info,f'Proteção da CPU a {limit} °C',18,7,510,25,15,WARM,True)
        a.txt(info,f'A fan vai a 100%. Com o giro confirmado e a CPU a {limit-2} °C ou menos por 3 s, '
              'o mínimo cai até 3 pontos por segundo. Um pedido maior da placa sempre prevalece.',
              18,33,511,49,13,SOFT,False,'w',True)
        right=self.right=a.box(w,586,88,294,439)
        a.txt(right,'Pontos da curva',16,10,160,29,16,TEXT,True)
        self.add_btn=a.btn(right,'+  Ponto',self.add,186,10,92,29)
        self.headers=[]
        for label,x,width in (('Nº',13,31),('CPU  (°C)',50,88),('PWM  (%)',148,88)):
            self.headers.append(a.txt(right,label,x,49,width,22,12,SOFT,True,'center'))
        self.rows=[]
        for i in range(fc.MAX_COUNT):
            row=tk.Frame(right,bg=CARD,bd=0)
            num=a.txt(row,str(i+1).zfill(2),13,0,31,29,12,FAINT,True,'center')
            fields=[]
            for j in range(2):
                var=tk.StringVar(master=w)
                entry=tk.Entry(row,textvariable=var,justify='center',relief='flat',bd=0,
                    bg=ENTRY,fg=TEXT,selectbackground='#376b75',selectforeground=TEXT,
                    readonlybackground=CARD,disabledbackground=CARD,disabledforeground=WARM,
                    highlightthickness=1,highlightbackground=EDGE,highlightcolor=GREEN,
                    insertbackground=TEXT,font=a.font(15,True))
                a.place(entry,50+j*98,0,88,29)
                var.trace_add('write',lambda *args:self.change())
                entry.bind('<FocusIn>',lambda e,k=i:self.focus(k,e.widget))
                entry.bind('<Up>',lambda e,k=i,col=j:self.nudge(k,col,1))
                entry.bind('<Down>',lambda e,k=i,col=j:self.nudge(k,col,-1))
                fields.append((entry,var))
            remove=a.btn(row,'−',lambda k=i:self.remove(k),245,0,32,29)
            remove.configure(fg=SOFT)
            fixed=a.txt(row,'fixo',238,0,44,29,12,WARM,True,'center')
            self.rows.append((row,num,fields,remove,fixed))
        self.right_note=a.txt(right,'',15,392,264,39,12,SOFT,False,'w',True)
        self.status=a.txt(w,'',24,531,854,30,13,SOFT,True)
        self.reset=a.btn(w,'Restaurar padrão',lambda:self.replace(fc.DEFAULT),24,565,163,40)
        self.undo=a.btn(w,'Desfazer',lambda:self.replace(self.saved),198,565,110,40)
        self.close_btn=a.btn(w,'Fechar',self.close,582,565,114,40)
        self.apply=a.btn(w,'Aplicar curva',self.commit,708,565,172,40,primary=True)
        self.render_rows()
        self.draw()
        self.refresh(time.monotonic())
        w.deiconify()
        w.grab_set()

    @staticmethod
    def x(c):return AX+(c-fc.MIN_C)*(BX-AX)/(80-fc.MIN_C)
    @staticmethod
    def y(p):return BY-(p-40)*(BY-AY)/60
    def coords(self,e):
        x,y=e.x/self.a.ratio,e.y/self.a.ratio
        return (min(80,max(fc.MIN_C,round(fc.MIN_C+(x-AX)*(80-fc.MIN_C)/(BX-AX)))),
                min(100,max(40,round(40+(BY-y)*60/(BY-AY)))))
    def nearest(self,e):
        x,y=e.x/self.a.ratio,e.y/self.a.ratio
        d,i=min((((self.x(c)-x)**2+(self.y(p)-y)**2),i) for i,(c,p) in enumerate(self.nodes))
        return i if d<=13**2 else None
    def track(self,e):
        hit=self.nearest(e)
        self.cv.configure(cursor='hand2' if hit is not None and hit<len(self.nodes)-1 else 'crosshair')
        self.inspect(self.nodes[hit][0] if hit is not None else self.coords(e)[0])
    def press(self,e):
        if self.busy or self.problem:return
        i=self.nearest(e)
        if i is not None and i<len(self.nodes)-1:
            self.drag=i
            self.window.focus_set()
            self.inspect(self.nodes[i][0])
    def move(self,e):
        if self.drag is None or self.busy:return
        c,p=self.coords(e)
        updated=fc.adjust(self.nodes,self.drag,c,p)
        if updated!=self.nodes:
            self.replace(updated)
            self.inspect(updated[self.drag][0])
    def drop(self,e):
        self.drag=None
        self.track(e)
    def double(self,e):
        if self.nearest(e) is None:self.add(self.coords(e)[0])
    def focus(self,i,entry):
        entry.selection_range(0,tk.END)
        if i<len(self.nodes):self.inspect(self.nodes[i][0])
    def nudge(self,i,col,d):
        if not self.busy and not self.problem and i<len(self.nodes)-1:
            pair=list(self.nodes[i]);pair[col]+=d
            self.replace(fc.adjust(self.nodes,i,*pair))
            self.inspect(self.nodes[i][0])
        return 'break'
    def add(self,c=None):
        if self.busy or self.problem or len(self.nodes)>=fc.MAX_COUNT:return
        new=fc.insert(self.nodes,c)
        i=next(i for i,node in enumerate(new) if node not in self.nodes)
        self.replace(new)
        self.rows[i][2][0][0].focus_set()
    def remove(self,i):
        if not self.busy and len(self.nodes)>2 and 0<=i<len(self.nodes)-1:
            self.replace(self.nodes[:i]+self.nodes[i+1:])
    def replace(self,nodes):
        if self.busy:return
        self.nodes=fc.validate(nodes)
        self.problem=self.message=''
        self.render_rows()
        self.draw()
    def render_rows(self):
        self.silent=True
        try:
            for i,(row,num,fields,remove,fixed) in enumerate(self.rows):
                if i>=len(self.nodes):
                    row.place_forget()
                    continue
                self.a.place(row,0,76+i*31,294,30)
                final=i==len(self.nodes)-1
                for (entry,var),v in zip(fields,self.nodes[i]):
                    if var.get()!=str(v):var.set(str(v))
                    entry.configure(state='disabled' if final else 'readonly' if self.busy else 'normal',
                                    highlightbackground=CARD if final else EDGE,takefocus=not final)
                if final:
                    remove.place_forget()
                    self.a.place(fixed,238,0,44,29)
                else:
                    fixed.place_forget()
                    self.a.place(remove,245,0,32,29)
                    remove.configure(state='disabled' if self.busy or len(self.nodes)==2 else 'normal')
            self.display_status()
        finally:self.silent=False
    def change(self):
        if self.silent or self.busy:return
        self.message=self.problem=''
        data=[]
        try:
            for i,row in enumerate(self.rows[:len(self.nodes)]):
                vals=[v.get().strip() for _,v in row[2]]
                if not all(s.isascii() and s.isdigit() and len(s)<=3 for s in vals):
                    raise ValueError(f'Complete os dois números do ponto {i+1}.')
                data.append(tuple(map(int,vals)))
            self.nodes=fc.validate(tuple(data))
        except ValueError as exc:self.problem=str(exc)
        self.display_status()
        self.draw()
    def check(self):
        if not self.problem and not self.busy:self.render_rows()
        self.window.focus_set()
    def display_status(self):
        valid=not self.problem
        dirty=self.saved!=self.nodes or not valid
        allowed=valid and not self.busy and (dirty or self.fallback)
        self.apply.configure(state='normal' if allowed else 'disabled',bg=GREEN if allowed else PANE,
                            text='Gravando…' if self.busy else 'Aplicar curva')
        self.add_btn.configure(state='normal' if valid and not self.busy and len(self.nodes)<fc.MAX_COUNT else 'disabled')
        self.undo.configure(state='normal' if dirty and not self.busy else 'disabled')
        self.reset.configure(state='disabled' if self.busy else 'normal')
        self.close_btn.configure(state='disabled' if self.busy else 'normal')
        note=('Gravando a curva no Núcleo…' if self.busy else self.problem or self.message or
              ('Alterações na prévia. Clique em Aplicar curva para salvar e ativar.' if dirty else
               'A curva salva estava ilegível. Revise e aplique o padrão de reserva.' if self.fallback else
               'Curva em uso. O Núcleo mantém os ajustes mesmo com o Lumen fechado.'))
        set_text(self.status,note[:116],BAD if self.problem else WARM if dirty or self.fallback else GREEN)
        set_text(self.right_note,'Mínimo de 40% até 65 °C. Depois, o limite mínimo sobe 4 pontos a cada grau.')
    def draw(self):
        cv=self.cv;a=self.a;q=a.q
        cv.delete('all')
        dirty=self.saved!=self.nodes
        # Desenho suavizado só durante a edição. O indicador ao vivo é separado.
        k=2*a.ratio
        xy=lambda c,p:(round(self.x(c)*k),round(self.y(p)*k))
        image=Image.new('RGB',(q(548)*2,q(249)*2),CARD)
        d=ImageDraw.Draw(image)
        path=[xy(fc.MIN_C,self.nodes[0][1])]+[xy(c,p) for c,p in self.nodes]
        d.polygon(path+[xy(80,40),xy(fc.MIN_C,40)],fill='#153339')
        d.polygon([xy(65,40),xy(80,100),xy(80,40)],fill='#302a2b')
        for p in (40,55,70,85,100):
            d.line([xy(fc.MIN_C,p),xy(80,p)],fill=EDGE,width=max(1,round(k*.8)))
        for c in (25,35,45,55,65,75,80):
            d.line([xy(c,40),xy(c,100)],fill=EDGE,width=max(1,round(k*.8)))
        d.line([xy(65,40),xy(80,100)],fill='#91694e',width=round(k))
        if dirty:
            old=[xy(fc.MIN_C,self.saved[0][1])]+[xy(c,p) for c,p in self.saved]
            d.line(old,fill=VIOLET,width=round(k*1.7),joint='curve')
        d.line(path,fill=GREEN,width=round(k*2.7),joint='curve')
        for c,p in self.nodes:
            x,y=xy(c,p)
            b=round(k*5.5)
            d.ellipse((x-b,y-b,x+b,y+b),fill=CARD,outline=GREEN if c<80 else WARM,width=round(k*2.5))
        self.canvas_image=ImageTk.PhotoImage(image.resize((q(548),q(249)),Image.Resampling.LANCZOS),master=cv)
        cv.create_image(0,0,image=self.canvas_image,anchor='nw')
        for p in (40,55,70,85,100):
            cv.create_text(q(40),q(self.y(p)),text=f'{p}%',anchor='e',fill=SOFT,font=a.font(12))
        for c in (25,35,45,55,65,75,80):
            cv.create_text(q(self.x(c)),q(230),text=f'{c} °C',fill=WARM if c==80 else SOFT,font=a.font(12))
        set_text(self.legend,'Corrija os campos para atualizar a prévia.' if self.problem else
                 'Verde · prévia      Violeta · curva ativa      Âmbar · limite de proteção' if dirty else
                 'Arraste os pontos ou clique duas vezes no gráfico para adicionar um.')
        self.inspect(self.hover)
    def inspect(self,c):
        self.hover=c
        a=self.a;q=a.q
        self.cv.delete('guide')
        temp=c if c is not None else self.current
        if temp is None:
            set_text(self.peek,'Passe o mouse sobre a curva',SOFT)
            return
        pct=fc.percent(self.nodes,temp)
        color=GREEN if c is not None else VIOLET
        prefix='Prévia' if self.nodes!=self.saved or c is not None else 'Curva'
        val=(str(temp) if type(temp) is int else f'{temp:.1f}'.replace('.',','))
        set_text(self.peek,f'{prefix}    {val} °C   →   {pct}%',color)
        x=q(self.x(max(fc.MIN_C,min(80,temp))));y=q(self.y(pct))
        self.cv.create_line(x,q(AY),x,q(BY),dash=(3,4),fill=color,tags='guide')
        b=q(8)
        self.cv.create_oval(x-b,y-b,x+b,y+b,outline=color,width=q(2),tags='guide')
    def commit(self):
        if self.busy or self.problem or (self.saved==self.nodes and not self.fallback):return
        if self.a.control.driver is not self.driver or self.driver.session_pid!=self.pid or self.a.exit_after:
            self.message='A conexão mudou. Feche e abra o editor de novo.'
            self.display_status()
            return
        self.busy=True
        self.drag=None
        self.render_rows()
        before,after=self.saved,self.nodes
        def send():
            try:result=fc.exchange(self.pid,before,after)
            except Exception as exc:result=exc
            self.responses.put(result)
        threading.Thread(target=send,name='SL · salvar curva',daemon=True).start()
        self.window.after(60,self.complete)
    def complete(self):
        try:result=self.responses.get_nowait()
        except queue.Empty:
            self.window.after(80,self.complete)
            return
        self.busy=False
        if isinstance(result,Exception):
            self.message=str(result)[:112] or 'Confira a curva ativa antes de tentar novamente.'
            self.render_rows()
            set_text(self.status,self.message,BAD)
            return
        self.saved=result.points
        self.fallback=False
        self.pending=True
        self.next=0.
        self.message='Curva salva. Aguardando a leitura do Núcleo.'
        self.render_rows()
        self.draw()
    def refresh(self,now):
        if now<self.next or self.window.state()!='normal':return
        self.next=now+.65
        r=self.driver.latest if self.a.control.driver is self.driver else None
        valid=r and r.relay and r.mode==0 and 0<=r.age<=1.2 and r.when
        self.current=r.temp/100 if valid and r.temp else None
        vals=(f'{self.current:.1f} °C'.replace('.',',') if self.current else '—',
              f'{r.pct}%' if valid and r.pct else '—',f'{r.rpm} RPM' if valid and r.rpm else '—')
        for label,value in zip(self.live,vals):set_text(label,value)
        if self.hover is None:self.inspect(None)
        if self.pending and valid and r.points==self.saved and r.phase in (3,6) and not r.curve_fallback:
            self.pending=False
            if self.nodes==self.saved and not self.problem:
                self.message='Curva aplicada e salva. A retomada após resfriamento continua automática.'
                self.display_status()
    def close(self):
        if self.busy:return
        if (self.problem or self.nodes!=self.saved) and not messagebox.askyesno(
                'Curva da fan','Descartar as alterações da prévia?',parent=self.window,default='no'):return
        self.a.curve_editor=None
        self.window.grab_release()
        self.window.destroy()
