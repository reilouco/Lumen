"""Importação local em lote. O círculo recorta a prévia, nunca o arquivo original."""
from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from pathlib import Path
from queue import SimpleQueue
import io,subprocess,threading,time
from . import ui_local as tk
from .ui_local import ttk,messagebox
from PIL import Image,ImageTk,ImageDraw
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,GREEN,WARM,set_text
from . import media,library as lib,framing,preview

def sample(path,start=0.):
    """Decodifica uma amostra orientada do arquivo local. Não abre dispositivos."""
    p=media.validate_file(path)
    if not 0<p.stat().st_size<=lib.SOURCE_LIMIT:raise ValueError('Escolha um arquivo de até 300 MB.')
    if p.suffix.lower() in media.PICTURES:
        with closing(media.Picture(p,0)) as infile:
            elapsed=0.
            limit=time.monotonic()+7
            while True:
                if time.monotonic()>limit:raise ValueError('Escolha um início mais próximo.')
                try:infile.im.seek(infile.index)
                except EOFError:raise ValueError('O início ultrapassa a duração do GIF.') from None
                if infile.im.width*infile.im.height>40_000_000:raise ValueError('Imagem muito grande.')
                elapsed+=max(.012,min(60.,float(infile.im.info.get('duration',100) or 100)/1000))
                if infile.still or elapsed>start:break
                infile.index+=1
            base=framing.source_rgb(infile.im)
            base.thumbnail((1200,1200),Image.Resampling.LANCZOS)
            return base,not infile.still
    args=[media.ffmpeg(),'-nostdin','-hide_banner','-loglevel','error','-threads','2','-filter_threads','1',
          '-protocol_whitelist','file,pipe','-format_whitelist','mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi',
          '-ss',f'{start:.6f}','-i',str(p),'-map','0:v:0','-an','-sn','-dn','-frames:v','1',
          '-vf','scale=1100:1100:force_original_aspect_ratio=decrease:reset_sar=1:flags=bicubic',
          '-f','image2pipe','-vcodec','png','-threads','1','pipe:1']
    res=subprocess.run(args,timeout=10,stdin=subprocess.DEVNULL,capture_output=True,creationflags=media.HIDDEN)
    if res.returncode or not res.stdout:raise ValueError('Sem quadro nesse instante. Confira o início do vídeo.')
    with Image.open(io.BytesIO(res.stdout),formats=['PNG']) as im:return im.convert('RGB'),True

def lookup(q,token,path,seconds):
    try:
        im,animated=sample(path,seconds)
        result=token,im,animated,''
    except Exception as e:
        result=token,None,True,str(e)[:100] if isinstance(e,ValueError) else 'Não consegui abrir esta prévia.'
    q.put(result)

def number(text):
    try:return float(text.strip().replace(',','.'))
    except ValueError:raise ValueError('Digite o tempo em segundos, por exemplo 2,5.') from None

class Cutter:
    def __init__(self,shelf,files):
        if not 1<=len(files)<=150:raise ValueError('Escolha de 1 a 150 arquivos por vez.')
        self.s=shelf
        self.a=a=shelf.a
        self.paths=tuple(files)
        self.index=0
        self.cuts=[framing.Crop() for _ in files]
        self.queue=SimpleQueue()
        self.token=0
        self.pending=None
        self.task=None
        self.base=None
        self.drag=None
        self.loop=None
        self.paint_id=None
        self.changing=False
        self.animated=True
        self.error=''
        t=self.win=shelf.dialog=tk.Toplevel(a.root)
        t.withdraw()
        t.configure(bg=BG)
        parent=a.parent() if hasattr(a,'parent') else a.root
        t.transient(parent)
        t.title('Lumen    •    Importar e recortar')
        x=parent.winfo_rootx()+max(0,(parent.winfo_width()-a.q(876))//2)
        y=parent.winfo_rooty()+max(0,(parent.winfo_height()-a.q(575))//2)
        t.geometry(f'{a.q(872)}x{a.q(570)}{x:+d}{y:+d}')
        t.resizable(False,False)
        t.protocol('WM_DELETE_WINDOW',self.cancel)
        t.bind('<Escape>',lambda e:self.cancel())
        self.name=a.txt(t,'',21,9,599,45,20,TEXT,True)
        self.prev=a.btn(t,'‹',lambda:self.go(-1),660,15,41,33)
        self.page=a.txt(t,'',704,13,99,37,14,SOFT,True,'center')
        self.next=a.btn(t,'›',lambda:self.go(1),807,15,41,33)
        left=a.box(t,20,63,413,420,CARD)
        right=a.box(t,447,63,405,420,CARD)
        self.pixels=a.q(354)
        self.view=a.place(tk.Label(left,bg=BG,fg=SOFT,font=a.font(15),bd=0,cursor='fleur',
                                   wraplength=a.q(312),text='Abrindo prévia…'),29,16,354,354)
        self.view.bind('<ButtonPress-1>',self.press)
        self.view.bind('<B1-Motion>',self.move)
        self.view.bind('<ButtonRelease-1>',lambda e:setattr(self,'drag',None))
        self.view.bind('<MouseWheel>',self.wheel)
        self.view.bind('<Double-Button-1>',lambda e:self.reset())
        self.info=a.txt(left,'',15,376,383,37,13,SOFT,False,'center',True)
        a.txt(right,'Tema do lote',18,12,370,23,14,SOFT,True)
        self.theme=ttk.Combobox(right,style='SL.TCombobox',font=a.font(15),values=shelf.c.themes())
        current=shelf.themes.original()
        self.theme.choose(lib.DEFAULT_THEME if current==lib.ALL else current)
        a.place(self.theme,18,40,369,36)
        self.fill=a.btn(right,'Preencher',lambda:self.fit(0),18,93,119,35)
        self.pad=a.btn(right,'Encaixar',lambda:self.fit(1),143,93,109,35)
        self.angle=a.btn(right,'Girar   0°',self.rotate,258,93,129,35)
        self.level=a.txt(right,'Zoom',18,139,220,24,14,SOFT,True)
        self.zero=a.btn(right,'Centralizar',self.reset,258,137,129,28)
        self.scale=tk.Scale(right,from_=1,to=8,resolution=.01,orient='horizontal',highlightthickness=0,bd=0,
                            width=max(5,a.q(7)),sliderlength=a.q(17),bg=GREEN,activebackground=TEXT,
                            troughcolor=ENTRY,showvalue=False,command=self.zoom,relief='flat',sliderrelief='flat')
        a.place(self.scale,18,172,369,25)
        a.line(right,18,209,369)
        a.txt(right,'Trecho de vídeo ou GIF',18,218,360,26,15,TEXT,True)
        self.before=tk.StringVar()
        self.length=tk.StringVar()
        def field(x,caption,var):
            a.txt(right,caption,x,246,117,24,13,SOFT)
            w=tk.Entry(right,textvariable=var,bg=ENTRY,fg=TEXT,insertbackground=GREEN,font=a.font(15),bd=0,justify='center',
                       disabledbackground=PANE,disabledforeground=EDGE)
            w.bind('<Return>',lambda e:self.still())
            return a.place(w,x,272,107,34)
        self.start_box=field(18,'Início (s)',self.before)
        self.length_box=field(137,'Duração (s)',self.length)
        self.peek=a.btn(right,'Ver início',self.still,257,272,130,34)
        a.txt(right,'Até 90 s ou até o fim do arquivo. O original é preservado.',18,310,370,41,13,SOFT,False,'w',True)
        self.duplicate=a.btn(right,'Copiar enquadramento para o lote',self.copy_all,18,361,369,39)
        self.duplicate.configure(state='normal' if len(files)>1 else 'disabled')
        self.note=a.txt(t,'Cópia local  ·  400 × 400 px  ·  sem áudio',21,499,435,51,14,SOFT,False,'w',True)
        a.btn(t,'Cancelar',self.cancel,490,502,124,44)
        self.submit=a.btn(t,'Salvar e importar',self.save,627,502,225,44,primary=True)
        self.submit.configure(disabledforeground=BG)
        self.load()
        t.deiconify()
        t.grab_set()
        self.poll()

    @property
    def plan(self):return self.cuts[self.index]

    def assign(self,plan):
        self.cuts[self.index]=plan
        self.refresh()

    def cancel(self):
        for token in (self.loop,self.paint_id):
            if token is not None:self.win.after_cancel(token)
        self.pending=self.loop=self.paint_id=None
        self.win.destroy()

    def load(self):
        i=self.index
        name=Path(self.paths[i]).name
        set_text(self.name,name[:51]+'…'+name[-7:] if len(name)>59 else name)
        set_text(self.page,f'{i+1} / {len(self.paths)}')
        self.prev.configure(state='normal' if i else 'disabled')
        self.next.configure(state='normal' if i+1<len(self.paths) else 'disabled')
        self.before.set(f'{self.plan.start:g}'.replace('.',','))
        self.length.set(f'{self.plan.length:g}'.replace('.',','))
        self.base=self.drag=None
        self.animated=True
        self.request()
        self.refresh()

    def request(self):
        self.token+=1
        self.pending=(self.token,self.paths[self.index],self.plan.start)
        self.error=''
        self.view.configure(image='',text='Abrindo prévia…')
        self.base=None
        self.submit.configure(state='disabled')
        self.dispatch()

    def dispatch(self):
        if self.pending and not (self.task and self.task.is_alive()):
            self.task=threading.Thread(target=lookup,args=(self.queue,*self.pending),daemon=True,name='SL · recorte')
            self.pending=None
            self.task.start()

    def poll(self):
        self.loop=None
        while not self.queue.empty():
            key,im,animated,error=self.queue.get_nowait()
            if key!=self.token:continue
            self.base=im
            self.animated=animated
            self.error=error
            self.submit.configure(state='normal' if im is not None else 'disabled')
            if error or im is None:self.view.configure(image='',text=error)
            self.refresh()
        self.dispatch()
        if self.pending or (self.task and self.task.is_alive()) or not self.queue.empty():
            self.loop=self.win.after(42,self.poll)
        else:self.task=None

    def begin_poll(self):
        if self.loop is None:self.poll()

    def refresh(self):
        p=self.plan
        self.changing=True
        self.scale.configure(state='normal')
        self.scale.set(p.zoom)
        self.scale.configure(state='disabled' if p.fit else 'normal')
        self.changing=False
        for i,b in enumerate((self.fill,self.pad)):
            b.configure(bg='#16423f' if i==p.fit else ENTRY,fg=GREEN if i==p.fit else TEXT)
        for w in (self.start_box,self.length_box,self.peek):w.configure(state='normal' if self.animated else 'disabled')
        set_text(self.level,'Imagem inteira' if p.fit else f'Zoom   ·   {p.zoom:.2f}×'.replace('.',','))
        set_text(self.angle,f'Girar   ·   {p.angle*90}°')
        set_text(self.info,'Encaixe mantém as proporções da imagem.' if p.fit else 'Arraste para reposicionar. A roda do mouse ajusta o zoom.')
        if not self.paint_id and self.base:self.paint_id=self.win.after(15,self.paint)

    def paint(self):
        self.paint_id=None
        if self.base is None:return
        side=self.pixels
        image=self.plan.picture(self.base,side)
        layer=Image.new('RGB',(side,side),BG)
        dim=Image.blend(layer,image,.22)
        dim.paste(image,(0,0),preview.mask(side))
        ImageDraw.Draw(dim).ellipse((0,0,side-1,side-1),outline='#73cfc2',width=max(1,self.a.q(1)))
        self.view.photo=ImageTk.PhotoImage(dim)
        self.view.configure(text='',image=self.view.photo)

    def press(self,e):
        if self.base:self.drag=(e.x,e.y,self.plan)

    def move(self,e):
        if not self.base or not self.drag:return
        x,y,p=self.drag
        self.assign(p.move(self.base.size,(e.x-x)/self.pixels,(e.y-y)/self.pixels))

    def wheel(self,e):
        if e.delta and not self.plan.fit:self.zoom(self.plan.zoom+(.12 if e.delta>0 else -.12))
        return 'break'

    def zoom(self,z):
        if self.changing or not self.base or self.plan.fit:return
        if abs(float(z)-self.plan.zoom)<.0001:return
        self.assign(self.plan.magnify(self.base.size,round(float(z),2)))

    def fit(self,i):self.assign(replace(self.plan,fit=i))
    def rotate(self):self.assign(replace(self.plan,angle=(self.plan.angle+1)%4))
    def reset(self):self.assign(replace(self.plan,x=.5,y=.5,zoom=1.))

    def times(self):
        try:
            self.cuts[self.index]=replace(self.plan,start=number(self.before.get()) if self.animated else 0.,
                                          length=number(self.length.get()) if self.animated else lib.SECONDS)
            return True
        except ValueError as exc:
            set_text(self.note,str(exc),WARM)
            return False

    def still(self):
        if self.times():
            self.request()
            self.begin_poll()

    def go(self,step):
        if 0<=self.index+step<len(self.paths) and self.times():
            self.index+=step
            self.load()
            self.begin_poll()

    def copy_all(self):
        p=self.plan
        self.cuts=[replace(p,start=v.start,length=v.length) for v in self.cuts]
        set_text(self.note,'Enquadramento copiado. Os tempos de cada arquivo foram mantidos.',GREEN)

    def save(self):
        if not self.base or not self.times():return
        try:
            group=lib.clean_theme(self.theme.original())
            s=self.s
            s.imported=[]
            s.feedback=''
            s.daily.files.start(self.paths,group,0,0,((c.source,c.theme) for c in s.c.cards.values() if c.user),plans=self.cuts)
            self.cancel()
        except Exception as exc:messagebox.showwarning('Lumen',str(exc),parent=self.win)
