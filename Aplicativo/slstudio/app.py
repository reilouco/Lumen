"""Lumen · painel local para Artemis, receptor sem fio e tela USB."""
from __future__ import annotations
from dataclasses import replace
from pathlib import Path
from . import ui_local as tk
from .ui_local import ttk,messagebox,filedialog
from PIL import ImageTk, Image, ImageDraw
import os,subprocess,sys,threading,time
from .color import Tune,css,SAMPLINGS
from .service import old,predicted,distribution
from .wire import physical
from .media import Renderer,Screen,FACES,FITS,ANGLES,PICTURES,VIDEOS,dash
from .display import LCD,export
from .clip import Clip
from .sync import Sources,LightingOutput,RESTORE,ORIGINS
from .routing import route,cooling_alert
from .state import Preferences,Observe
from .ryzen import Ryzen
from . import lcscreen,motion,desktop,ambient,fileiras,fan_status,faces,paleta,game_fps
from . import measurements as measures
from . import idioma
from .daily import Daily,PAUSE_REASON
from .independent import manual
from .resident import Controller
from .preview import Surface,badge,nearest
from slguard.local import REGISTER,OUT
from slguard.board import read_report

from slguard.policy import curve
from slguard.xpert import inspect as inspect_xpert,Calibration,calibration

from .identity import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,FAINT,GREEN,VIOLET,WARM,BAD
W,H=1080,728
NAMES=('Iluminação','LCD','Calibração','Proteção')

def set_text(w,value,color=None):
    if (w._source if hasattr(w,'_source') else w.cget('text'))!=value:w.configure(text=value)
    if color and w.cget('fg')!=color:w.configure(fg=color)
class App:
    def __init__(self,root,*,ratio=None,observe=True,config=None,save=True,background=False):
        self.finished=False
        self.last_header=0.
        self.root=root
        self.save_on_close=save
        self.exit_after=False
        self.tab=-1
        self.after_id=None
        self.stopping=False
        self.live_index=None
        self.orientation_panel=None
        self.palette_editor=None
        self.game_meter=game_fps.Meter(enabled=bool(observe and save))
        self.view=0
        self.actions_key=None
        self.alarm_seen=False
        self.warning=''
        self.large=False
        self.last_canvas=None
        self.last_lights=None
        self.last_input=None
        self.last_rows=None
        self.preview_count=16
        self.ambience=ambient.ScreenPalette()
        self.ambient_key=self.ambient_lights=None
        self.last_preview_change=0.
        self.combos=[]
        self.loaded=True
        self.resume_preferences=save
        self._retry_after={}
        try:self.pref=config or Preferences.load()
        except (ValueError,OSError,TypeError,KeyError,AttributeError):
            self.pref=Preferences();self.resume_preferences=False
            from .arquivo import Archive,LIB,PREF
            Archive(LIB).note(PREF,'Não foi possível ler as preferências. O arquivo original foi mantido.')
        # Uma preferência da edição de teste nunca reativa o controle térmico.
        self.pref=replace(self.pref,mode=int(REGISTER.exists()))
        root.title('Lumen   •   Controles avançados')
        root.configure(bg=BG);root.resizable(False,False)
        self.ratio=ratio or min(max(1.,root.winfo_fpixels('1i')/96),(root.winfo_screenwidth()-40)/W,(root.winfo_screenheight()-90)/H,1.8)
        q=self.q
        root.geometry(f'{q(W)}x{q(H)}')
        self.surface=Surface(q(385))
        self.showing=False
        style=ttk.Style(root)
        style.theme_use('clam')
        style.configure('SL.TCombobox',fieldbackground=ENTRY,background=ENTRY,bordercolor=EDGE,
                        selectbackground=ENTRY,foreground=TEXT,selectforeground=TEXT,arrowcolor=SOFT,
                        padding=(q(9),q(4)),arrowsize=q(17),darkcolor=EDGE,lightcolor=EDGE)
        style.map('SL.TCombobox',fieldbackground=[('readonly',ENTRY)],foreground=[('disabled',FAINT),('readonly',TEXT)],
                  bordercolor=[('focus',GREEN),('active','#507897')],arrowcolor=[('active',GREEN)])
        for k,v in (('background',ENTRY),('foreground',TEXT),('selectBackground','#295563'),
                    ('selectForeground',TEXT),('font',self.font(14))):
            root.option_add('*TCombobox*Listbox.'+k,v)
        self.icon=ImageTk.PhotoImage(badge().resize((q(39),q(39)),Image.Resampling.LANCZOS),master=root)
        root.iconphoto(True,self.icon)
        self.place(tk.Label(root,image=self.icon,bg=BG,bd=0),25,17,40,40)
        self.txt(root,'Lumen',76,12,164,34,25,TEXT,True)
        from . import CREDIT
        self.txt(root,CREDIT,77,43,184,20,12,SOFT)
        self.feedbadge=self.txt(root,'•   Buscando o Artemis',272,20,198,34,14,SOFT,True,'center')
        self.linkbadge=self.txt(root,'Prévia',471,20,172,34,13,SOFT,True,'center')
        self.plus_btn=self.btn(root,'Início',lambda:self.plus.open(),648,19,128,35,primary=True)
        self.library_btn=self.btn(root,'Galeria',lambda:self.plus.open('galeria'),785,19,109,35)
        self.btn(root,'Guia',self.help,905,19,68,35)
        self.savebtn=self.btn(root,'Salvar',self.save,980,19,76,35)
        self.line(root,24,71,W-48)
        self.left=self.box(root,24,88,446,555)
        self.body=self.box(root,488,88,568,555)
        self.pages=[self.box(self.body,0,58,568,497) for _ in NAMES]
        self.tabs=[]
        starts=(15,162,271,414);widths=(147,109,143,139)
        for i,k in enumerate(NAMES):
            self.tabs.append(self.btn(self.body,k,lambda j=i:self.show(j),starts[i],6,widths[i],46,tab=True))
        self.line(self.body,18,53,532)
        self.tabline=tk.Frame(self.body,bg=GREEN)
        self.previewhead=self.txt(self.left,'Prévia da SL',20,11,140,35,18,TEXT,True)
        self.compare_leds=self.btn(self.left,'Comparar LEDs',self.compare_led_map,163,12,120,32)
        self.center_btn=self.btn(self.left,'Editar dados',self.edit_palette,163,12,120,32)
        self.center_btn.place_forget()
        self.zoom=self.btn(self.left,'Ampliar LCD',self.toggle_zoom,296,12,130,32)
        self.preview=self.place(tk.Label(self.left,bg=CARD,bd=0,highlightthickness=0,cursor='crosshair'),30,52,385,385)
        self.preview.bind('<Motion>',self.hover)
        self.preview.bind('<Leave>',lambda _:self.select_dot(None))
        self.preview.bind('<Button-1>',lambda e:self.toggle_zoom() if self.large or
                          ((e.x-self.q(192))**2+(e.y-self.q(192))**2<self.q(90)**2) else self.hover(e))
        self.caption=self.txt(self.left,'',15,442,415,31,13,SOFT,False,'center')
        self.views=[self.btn(self.left,text,lambda i=i:self.select_view(i),13+105*i,486,101,43)
                    for i,text in enumerate(('Origem','Previsto','Confirmado','Fileiras'))]
        self.row_size=self.combo(self.left,fileiras.OPTIONS,2,self.change_rows,144,12,134,32)
        self.race=self.btn(self.left,'Ver corrida',lambda:self.open_doc('Ambilight da SL.html'),20,12,112,32)
        self.row_header()
        self.build_lights()
        self.build_lcd()
        self.build_cal()
        self.build_protection()
        self.bottom=self.box(root,24,657,1032,52)
        self.info=self.txt(self.bottom,'Consultando…',14,8,689,36,14,SOFT,True)
        self.screen_status=self.txt(self.bottom,'',661,8,200,36,13,SOFT,True,'center')
        self.kill=self.btn(self.bottom,'Parar saídas',self.stop_all,870,8,147,36)
        self.src=Sources()
        self.src.change(self.pref.source)
        self.out=LightingOutput(self.src,lambda:(self.pref.tune,self.pref.black))
        self.ryzen=Ryzen()
        self.observe=Observe(self.out,start=observe,record=save,local_temp=self.ryzen.value)
        if observe:
            self.out.allow_palette=self.palette_ready
            self.out.observation=lambda:self.observe.last
        self.renderer=Renderer(self.inputs,lambda:self.pref.scene,paused=True,values_only=self.input_values,
                               checked_media=lambda file:self.daily.catalog.checked_media(file),
                               still_media=lambda file:self.daily.catalog.still_media(file))
        self.lcd=LCD(self.renderer,self.out)
        self.lcd.light=self.pref.lcd_light
        self.clip=Clip(self.renderer)
        self.on_fan=lcscreen.Preview(self.renderer,lambda:self.pref.scene)
        self.daily=Daily(self,enabled=bool(observe and save),background=background)
        self.control=Controller(self)
        from .suite import Suite
        self.plus=Suite(self,enabled=bool(observe and save))
        self.select_view(0)
        self.show(0)
        self.change_mode()
        root.protocol('WM_DELETE_WINDOW',self.plus.close_window)
        root.bind('<Control-p>',lambda _:self.plus.open())
        for k in range(4):root.bind('<Control-Key-'+str(k+1)+'>',lambda e,i=k:self.show(i))
        root.bind('<Control-s>',lambda _:self.save())
        root.bind('<Control-i>',lambda _:self.edit_palette())
        root.bind('<Control-I>',lambda _:self.edit_palette())
        root.bind('<F1>',lambda _:self.help())
        root.bind('<Control-Escape>',lambda _:self.stop_all())
        self.refresh()

    def q(self,v):return round(self.ratio*v)
    def font(self,size,bold=False):return ('Segoe UI' if not bold else 'Segoe UI Semibold',-max(9,self.q(size)))
    def place(self,w,x,y,width,height):
        w.place(x=self.q(x),y=self.q(y),width=self.q(width),height=self.q(height))
        return w
    def box(self,parent,x,y,w,h,color=CARD):return self.place(tk.Frame(parent,bg=color,bd=0),x,y,w,h)
    def line(self,p,x,y,w):return self.box(p,x,y,w,max(1,1/self.ratio),EDGE)
    def txt(self,p,text,x,y,w,h,sz=14,color=TEXT,bold=False,anchor='w',wrap=False):
        return self.place(tk.Label(p,text=text,bg=p['bg'],fg=color,bd=0,padx=0,pady=0,anchor=anchor,justify='left' if anchor!='center' else 'center',
                                   font=self.font(sz,bold),wraplength=self.q(w-3) if wrap else 0),x,y,w,h)
    def btn(self,p,text,cmd,x,y,w,h,*,primary=False,tab=False):
        bt=tk.Button(p,text=text,cursor='hand2',relief='flat',bd=0,highlightthickness=0,padx=0,pady=0,
                     command=cmd,fg=BG if primary else TEXT,bg=GREEN if primary else CARD if tab else ENTRY,
                     activeforeground=TEXT,activebackground='#315365',font=self.font(15 if h>=42 else 13,True),disabledforeground=FAINT)
        self.place(bt,x,y,w,h)
        bt.bind('<Enter>',lambda _e:bt.configure(relief='solid',bd=1) if bt['state']!='disabled' else None)
        bt.bind('<Leave>',lambda _e:bt.configure(relief='flat',bd=0))
        return bt
    def combo(self,p,items,value,cmd,x,y,w,h=38):
        cb=ttk.Combobox(p,values=items,state='readonly',style='SL.TCombobox',font=self.font(14))
        cb.current(value); cb.bind('<<ComboboxSelected>>',lambda _: (cb.selection_clear(),cmd()))
        cb.bind('<MouseWheel>',lambda e:'break')
        self.combos.append(cb)
        return self.place(cb,x,y,w,h)
    def toggle(self,p,text,checked,cmd,x,y,w):
        v=tk.BooleanVar(value=checked)
        ck=tk.Checkbutton(p,text='  '+text,variable=v,bg=p['bg'],fg=TEXT,selectcolor=ENTRY,anchor='w',
                          activebackground=p['bg'],activeforeground=GREEN,font=self.font(14),cursor='hand2',
                          bd=0,highlightthickness=0,padx=0,pady=0,command=cmd)
        self.place(ck,x,y,w,28)
        return v

    def build_lights(self):
        p=self.pages[0]
        self.txt(p,'Origem das cores',23,6,475,25,14,SOFT,True)
        self.origin=self.combo(p,ORIGINS,self.pref.source,self.change_source,23,35,522)
        self.txt(p,'Saída de luz pela ligação detectada',23,84,480,26,14,SOFT,True)
        self.mode=self.txt(p,'Verificando…',23,113,522,38,18,GREEN,True)
        self.modeinfo=self.txt(p,'',23,157,521,54,14,SOFT,False,'w',True)
        self.txt(p,'Quando a origem fica preta',23,220,245,24,14,SOFT,True)
        self.black=self.combo(p,RESTORE,self.pref.black,self.change_black,23,248,233)
        self.effect_label=self.txt(p,'Efeito do perfil',268,220,275,24,14,SOFT,True)
        self.effect=self.combo(p,motion.NAMES,0,lambda:self.daily.update_effect(motion.CODES[self.effect.current()]),268,248,277)
        self.direct_size=self.combo(p,fileiras.OPTIONS,fileiras.COUNTS.index(self.pref.tune.direct_groups),
                                    self.change_direct_size,268,248,277)
        self.direct_size.place_forget()
        panel=self.box(p,23,305,522,103,PANE)
        self.lightstatus=self.txt(panel,'',15,8,491,51,14,TEXT,True,'w',True)
        self.stats=self.txt(panel,'',15,58,482,33,13,SOFT)
        self.go=self.btn(p,'Iniciar iluminação',self.start_stop,23,424,522,48,primary=True)
        self.recover=self.btn(p,'Restaurar',self.repair,401,424,144,48)
        self.recover.place_forget()

    def build_lcd(self):
        p=self.pages[1]
        self.txt(p,'Conteúdo da tela',23,6,182,25,14,SOFT,True)
        self.stop_linked=self.btn(p,'Parar leitura da CPU',self.toggle_sensor,211,3,162,28)
        self.stop_linked.configure(bg=WARM,fg=BG)
        self.stop_linked.place_forget()
        self.btn(p,'Galeria do LCD  ›',lambda:self.plus.open('galeria'),382,3,163,28)
        self.face=self.combo(p,FACES,self.pref.scene.face,self.change_lcd,23,35,522)
        self.fileinfo=self.txt(p,'',23,79,328,40,13,SOFT)
        self.open_file=self.btn(p,'Abrir arquivo…',self.open_media,367,81,178,38)
        self.cpu_button=self.btn(p,'Ler CPU',self.toggle_sensor,367,81,178,38)
        self.data_button=self.btn(p,'Escolher dados…',self.edit_palette,367,81,178,38,primary=True)
        self.data_button.place_forget()
        self.fit_label=self.txt(p,'Enquadramento',23,131,249,24,14,SOFT,True)
        self.readout=self.txt(p,'',23,158,246,38,14,GREEN,True)
        self.readout.place_forget()
        self.txt(p,'Rotação',298,131,225,24,14,SOFT,True)
        self.fit=self.combo(p,FITS,self.pref.scene.fit,self.change_lcd,23,158,246)
        self.angle=self.combo(p,ANGLES,self.pref.scene.angle,self.change_lcd,298,158,247)
        self.caption_label=self.txt(p,'Legenda do painel',23,207,290,24,14,SOFT,True)
        self.data_tip=self.txt(p,'',23,232,333,39,13,SOFT,False,'w',True)
        self.data_tip.place_forget()
        self.txt(p,'Brilho no USB direto',370,207,175,24,14,SOFT,True)
        self.lcd_light=self.combo(p,('Manter atual','25%','50%','75%','100%'),self.pref.lcd_light//25,self.change_light,370,234,175,34)
        self.title=tk.StringVar(value=self.pref.scene.title)
        self.titleinput=tk.Entry(p,textvariable=self.title,bg=ENTRY,fg=TEXT,relief='flat',insertbackground=GREEN,
                                 font=self.font(14),highlightthickness=1,highlightcolor=GREEN,highlightbackground=EDGE)
        self.place(self.titleinput,23,234,332,34)
        self.ring=self.toggle(p,'Contorno com 40 pontos',self.pref.scene.ring,self.change_lcd,24,279,256)
        self.keep=self.toggle(p,'Lembrar arquivo neste PC',self.pref.keep,self.change_lcd,288,279,258)
        self.loading_scene=False
        self.title.trace_add('write',lambda *_:None if self.loading_scene else self.change_lcd())
        area=self.box(p,23,319,522,89,PANE)
        self.lcdnote=self.txt(area,'',15,5,493,78,14,SOFT,False,'w',True)
        self.try_button=self.btn(area,'Órbita na fan',self.play_on_fan,343,21,166,47)
        self.try_button.place_forget()
        self.send=self.btn(p,'Enviar ao LCD',self.toggle_screen,23,424,188,48,primary=True)
        self.btn(p,'Salvar quadro…',self.save_frame,222,424,158,48)
        self.encode=self.btn(p,'Salvar 6 s…',self.record,391,424,154,48)
        self.change_lcd()
    def build_cal(self):
        p=self.pages[2]
        self.txt(p,'Ajuste da fan',23,6,340,36,18,TEXT,True)
        self.btn(p,'Zerar ajustes',self.reset_colors,408,8,136,35)
        self.txt(p,'O ajuste vale só para a SL. Arraste ou use as setas.',23,46,523,29,14,SOFT)
        self.sliders=[];self.reads=[]
        for i,(name,field,color) in enumerate(zip(('Intensidade','Vermelho','Verde','Azul','Gama'),('level','red','green','blue','gamma'),
                                                (TEXT,'#ff999f',GREEN,'#9cc5ff',VIOLET))):
            y=78+i*40
            self.txt(p,name,23,y,132,34,14,color,True)
            gamma=i==4
            var=tk.IntVar(value=round(getattr(self.pref.tune,field)*(100 if gamma else 1)))
            sc=tk.Scale(p,from_=50 if gamma else 0,to=250 if gamma else 100,resolution=1,
                        showvalue=False,orient='horizontal',variable=var,bg=CARD,troughcolor=ENTRY,activebackground=GREEN,
                        highlightthickness=0,sliderrelief='flat',bd=1,sliderlength=self.q(14),width=self.q(14),
                        cursor='hand2',command=lambda _v:self.change_tune())
            sc.configure(bg=color,activebackground=TEXT,bd=0,highlightthickness=0,troughcolor='#344762')
            self.place(sc,159,y+10,299,15)
            self.sliders.append(var)
            self.reads.append(self.txt(p,'',466,y,76,35,14,color,True,'e'))
        self.swaps=[]
        for i,(label,name) in enumerate([('Trocar esquerda e direita','swap'),('Inverter alto e baixo','flip'),
                                          ('Inverter só a direita','opposite'),('Média em luz linear','light')]):
            self.swaps.append(self.toggle(p,label,getattr(self.pref.tune,name),self.change_tune,24+(i%2)*276,284+(i//2)*32,246))
        self.line(p,24,355,520)
        self.map_title=self.txt(p,'Como distribuir as duas cores do L-Connect',23,365,520,26,14,SOFT,True)
        self.samples=self.combo(p,SAMPLINGS,self.pref.tune.sampling,self.change_tune,23,396,522)
        self.map_detail=self.txt(p,'',23,396,522,38,14,TEXT,False,'w',True)
        self.map_detail.place_forget()
        self.orientation_label=self.txt(p,'',23,442,338,41,13,FAINT,False,'w',True)
        self.orientation_button=self.btn(p,'Orientar fileiras',self.orient,377,442,168,39)
        self.change_tune()
    def orient(self):
        if self.orientation_panel is None:
            from .orientation import Panel
            self.orientation_panel=Panel(self)

    def build_protection(self):
        p=self.pages[3]
        self.txt(p,'Resfriamento do processador',23,8,345,36,18,TEXT,True)
        self.history_panel=None
        self.curve_editor=None
        self.curve_view_key=None
        self.btn(p,'Últimas leituras  ›',self.show_history,375,10,170,32)
        self.powerstatus=self.txt(p,'',23,48,524,62,14,SOFT,False,'w',True)
        cv=self.place(tk.Canvas(p,bg=PANE,bd=0,highlightthickness=0,keep_captions=True),23,123,522,152)
        q=self.q
        cv.create_text(q(17),q(19),text='Curva de referência   •   AMD ou Intel',font=self.font(14,True),fill=TEXT,anchor='w')
        for x,t in ((24,40),(250,55),(475,70)):
            y=109-(curve(t)-60)*1.3
            cv.create_line(q(x),q(y),q(x),q(118),fill=EDGE)
            cv.create_text(q(x),q(132),text=f'{t}°C',fill=SOFT,font=self.font(13))
        cv.create_line(*[q(v) for v in (10,109,24,109,250,89.5,475,57,514,57)],width=q(3),fill=GREEN)
        for x,t in ((24,40),(250,55),(475,70)):
            y=109-(curve(t)-60)*1.3
            cv.create_oval(q(x-4),q(y-4),q(x+4),q(y+4),fill=GREEN,outline=PANE)
            cv.create_text(q(x+5),q(y+17 if t==55 else y-17),text=f'{curve(t)}%',fill=GREEN,font=self.font(13,True))
        self.power_graph=cv
        # A curva de referência não é a curva ativa no modo CPU_FAN via dongle.
        self.fan_table=Calibration()
        self.relay_visible=False
        self.relay_last=None
        self.relay_panel=panel=tk.Frame(p,bg=PANE,bd=0)
        self.relay_values=[]
        for i,title in enumerate(('Dongle · PWM','Pedido SL','Retorno PWM','SL · RPM')):
            x=8+127*i
            self.txt(panel,title,x,9,125,22,13,SOFT,True,'center')
            self.relay_values.append(self.txt(panel,'—',x,31,125,34,23,GREEN,True,'center'))
            if i:self.box(panel,x-1,15,max(1,1/self.ratio),44,EDGE)
        self.relay_note=self.txt(panel,'',14,68,494,25,13,SOFT,False,'center')
        self.line(panel,15,99,492)
        self.table_note=self.txt(panel,'',15,107,388,37,13,SOFT,True,'w',True)
        self.edit_curve=None
        self.btn(panel,'Detalhes',self.fan_details,410,108,97,34)
        self.compare_info=self.txt(p,'',23,286,522,77,14,SOFT,False,'w',True)
        self.hint=self.txt(p,'',23,364,523,51,13,WARM,True,'w',True)
        self.prepare=self.btn(p,'Preparar troca',self.prepare_cable,23,424,151,48)
        self.cable=self.btn(p,'Verificar 4+2',self.open_guard,184,424,152,48)
        self.session_button=self.btn(p,'Núcleo SL…',lambda:self.control.toggle(),346,424,199,48,primary=True)
        self.guide_button=self.btn(p,'Guia do cabo',self.cable_help,346,424,199,48)
        self.guide_button.place_forget()

    def fan_details(self):
        driver=self.control.driver if self.control.connected else None
        messagebox.showinfo('Núcleo SL  ·  Proteção e sinal da placa',fan_status.details(self.fan_table,driver),parent=self.root)

    def show_curve(self):
        if self.curve_editor is not None:
            self.curve_editor.window.lift()
            return
        from .curve_editor import Editor
        d=self.control.driver if self.control.connected else None
        r=getattr(d,'latest',None)
        if not (r and getattr(r,'points',()) and r.mode==0 and r.relay and
                d.session_pid and 0<=r.age<=1.2 and not self.exit_after):
            return self.warn('Aguarde uma leitura recente do Núcleo com o CPU_FAN conectado.')
        self.curve_editor=Editor(self,d)

    def show_relay(self):
        driver=self.control.driver if self.control.connected else None
        r=getattr(driver,'latest',None)
        enabled=bool(r and r.relay and r.mode==0)
        if self.relay_visible!=enabled:
            if enabled:
                self.place(self.relay_panel,23,123,522,152)
                self.relay_panel.lift()
            else:self.relay_panel.place_forget()
            self.relay_visible=enabled
            self.relay_last=None
        if not enabled:return
        points=getattr(r,'points',())
        key=(points,getattr(r,'curve_fallback',False))
        if key!=self.curve_view_key:
            self.curve_view_key=key
            if points:
                from .fan_curve import DEFAULT
                self.place(self.table_note,15,107,248,37)
                if self.edit_curve is None:
                    self.edit_curve=self.btn(self.relay_panel,'Editar curva',self.show_curve,269,108,130,34,primary=True)
                name='Curva padrão' if points==DEFAULT else 'Curva personalizada'
                set_text(self.table_note,'Padrão de reserva · revisar curva' if key[1] else f'{name}   ·   {len(points)} pontos',
                         WARM if key[1] else SOFT)
            else:
                if self.edit_curve is not None:
                    self.edit_curve.destroy()
                    self.edit_curve=None
                self.place(self.table_note,15,107,388,37)
                set_text(self.table_note,self.fan_table.summary,GREEN if self.fan_table.status=='variável' else WARM)
        info=fan_status.view(r)
        if self.relay_last==info:return
        for w,value in zip(self.relay_values,info.fields,strict=True):
            set_text(w,value,WARM if info.stale or value=='—' else GREEN)
        set_text(self.relay_note,info.note,WARM if info.stale else SOFT)
        self.relay_last=info

    def show_history(self):
        if self.history_panel is None:
            from .history_view import HistoryPanel
            self.history_panel=HistoryPanel(self)
        self.history_panel.show()

    def compare_xpert(self,profile):
        # O traço representa só os pontos do arquivo, nunca RPM ou PWM medidos.
        cv=self.power_graph
        cv.delete('asus')
        info=('O Lumen não comanda o motor. Com o 4+2, configure o Q-Fan na UEFI. '
              'Em Verificar 4+2, use Conferir controle para revisar os programas que iniciam com o Windows.')
        if profile and profile.kind=='máximo salvo' and profile.service=='ativo':
            q=self.q
            cv.create_line(q(10),q(57),q(468),q(57),fill=WARM,width=q(2),dash=(q(6),q(5)),tags='asus')
            cv.create_text(q(504),q(19),text='Fan Xpert   ·   100% salvo',fill=WARM,
                           font=self.font(13,True),anchor='e',tags='asus')
            info=('O Fan Xpert está ativo com 100% fixo salvo. O arquivo não confirma o giro atual. '
                  'Após a troca, compare as RPM na UEFI e no Windows em temperaturas parecidas.')
        elif profile and profile.caution:
            info=profile.advice
        set_text(self.compare_info,info)
    def mapped(self,f):
        if f is None:return None
        # Publicação atômica para o editor e o compositor. Não armazena imagens da tela.
        tune=self.pref.tune
        old=self.last_input
        fx=getattr(self.src,'optics',None)
        data=fx.preview(f.data) if fx else f.data
        if old is not None and old[0]==data and old[1]==tune:return old[2]
        if fx:
            from struct import iter_unpack
            px=tune.map(tuple(iter_unpack('BBB',data)))
        else:px=tune.map(f.pixels)
        self.last_input=(data,tune,px)
        return px
    def input_values(self,*,gpu=False,panel=None,selection=None,fields=()):
        index=self.pref.scene.face if panel is None else panel
        order=()
        if index==faces.PALETTE:
            order=selection or paleta.current(self.daily)
        needs=tuple(dict.fromkeys((*order,*fields))) if fields else order
        if any(k in needs for k in ('watts','hot','vram')):
            self.observe.gpu.request(extra=True)
        elif gpu or faces.wants_gpu(index) or 'gpu' in needs or 'gload' in needs:
            self.observe.gpu.request()
        data=self.ryzen.apply(self.observe.values())
        model=measures.BY_FACE.get(index)
        if model in measures.DEVICES:
            data=measures.apply(data,model,selection or measures.current(self.daily,model))
        # Reutilizar o relatório do Núcleo e o último quadro já lido do Artemis.
        # Estes mostradores nunca abrem a porta USB nem consultam o rádio.
        if index>=faces.NATIVE or fields:
            key=faces.KEYS[index-faces.NATIVE] if index>=faces.NATIVE else ''
            if key in ('nautica','hangar') or 'pwm' in needs:
                power=self.out.state
                report=getattr(self.out,'latest',None)
                pct=getattr(report,'pct',0)
                if 0<=time.monotonic()-power.stamp<=1.25 and pct and 0<pct<=100:
                    data=replace(data,pwm=pct)
            if key=='espectro' or 'leds' in needs:
                stream=self.src.native
                frame=stream.latest
                fps=stream.fps if frame and 0<=frame.age<=1200 and stream.fps>0 else None
                data=replace(data,fps=fps)
            if order:data=replace(data,palette=order)
            if key=='fluidez' or 'fps' in needs:data=replace(data,game_fps=self.game_meter.request())
            if key=='fluidez' or 'p99' in needs or 'ms' in needs:
                sample=self.game_meter.details()
                if sample:data=replace(data,p99=sample.p99,ms=sample.ms,times=sample.trace)
        return data
    def inputs(self,*,gpu=False,panel=None,selection=None):
        f,_,_=self.src.status()
        return self.mapped(f),self.input_values(gpu=gpu,panel=panel,selection=selection)
    def edit_palette(self,scope=None,key=None):
        if self.exit_after:return
        if self.palette_editor:
            self.palette_editor.win.lift()
            return
        from .palette_editor import PaletteEditor
        if not key and self.daily.open:
            page=self.daily.page
            if page.section==0:key=page.selected
            elif page.section==1 and page.scene.current()>=0:
                key=list(self.daily.catalog.cards)[page.scene.current()]
                scope=page.edit_id or paleta.BASE
        if key not in measures.INDEX:key=measures.BY_FACE.get(self.pref.scene.face,'paleta')
        self.palette_editor=PaletteEditor(self,scope,key)
    def palette_controls(self):
        key=measures.BY_FACE.get(self.pref.scene.face)
        if self.large and key:self.place(self.center_btn,163,12,120,32)
        else:self.center_btn.place_forget()
        if not key:
            self.readout.place_forget()
            self.data_tip.place_forget()
            self.data_button.place_forget()
            set_text(self.fit_label,'Enquadramento')
            set_text(self.caption_label,'Legenda do painel')
            self.place(self.fit,23,158,246,38)
            self.place(self.titleinput,23,234,332,34)
            return
        if not hasattr(self,'daily'):return
        self.fit.place_forget()
        self.open_file.place_forget()
        set_text(self.fit_label,'Dados no centro' if key=='paleta' else 'Leituras do painel')
        self.place(self.readout,23,158,246,38)
        if key=='paleta':
            order=paleta.current(self.daily)
            text=paleta.summary(order)
            if self.root.tk.call('font','measure',self.fileinfo.cget('font'),text)>self.q(322):
                text=str(len(order))+' leituras  ·  Centro personalizável'
            set_text(self.fileinfo,text,SOFT)
            set_text(self.readout,('Número central','Duas linhas','Destaque e dois valores','Quatro leituras')[len(order)-1])
            hint=('O FPS mede o aplicativo em tela cheia. Sem quadros recentes, aparece um traço.' if 'fps' in order else
                  'A primeira leitura ganha destaque quando você escolhe três dados.')
        else:
            modes=measures.current(self.daily,key)
            set_text(self.readout,measures.description(key,modes))
            set_text(self.fileinfo,measures.title(key),SOFT)
            hint=('Você pode escolher uma unidade diferente para a CPU e a GPU.' if len(modes)==2 else
                  'Escolha temperatura e uso juntos ou exiba apenas uma das leituras.' if key in measures.PAIR else
                  'Escolha entre temperatura em °C e uso em porcentagem.')
        if key=='cpu-rpm':
            self.data_tip.place_forget()
            set_text(self.caption_label,'Legenda do painel')
            self.place(self.titleinput,23,234,332,34)
        else:
            self.titleinput.place_forget()
            set_text(self.caption_label,'Sobre os dados')
            self.place(self.data_tip,23,232,333,39)
            set_text(self.data_tip,hint)
        if key in ('cpu-rpm','cpu') and modes[0]=='temp':
            self.place(self.cpu_button,190,81,158,38)
            self.place(self.fileinfo,23,79,165,40)
        else:
            self.cpu_button.place_forget()
            self.place(self.fileinfo,23,79,328,40)
        self.place(self.data_button,367,81,178,38)
    def change_source(self):
        i=self.origin.current()
        self.pref=replace(self.pref,source=i)
        self.src.change(i)
        self.select_view(0)
        self.renderer.notify()
    def change_mode(self):
        self.refresh_actions()
    def change_black(self):
        if manual(self):
            if self.control.driver:self.control.driver.black=self.black.current()
            return
        self.pref=replace(self.pref,black=self.black.current())
    def change_tune(self):
        if not hasattr(self,'samples'):return
        vals=[x.get() for x in self.sliders]
        for i,k in enumerate(vals):
            set_text(self.reads[i],(str(k)+'%') if i<4 else f'{k/100:.2f}'.replace('.',','))
        self.pref=replace(self.pref,tune=Tune(*vals[:4],vals[4]*.01,*(b.get() for b in self.swaps),
                                             self.samples.current(),direct_groups=self.pref.tune.direct_groups,
                                             outer_xor=self.pref.tune.outer_xor))
        self.describe_map()
        if hasattr(self,'renderer'):self.renderer.notify()
    def describe_map(self):
        direct=self.pref.mode==1
        if direct:
            self.samples.place_forget()
            self.place(self.map_detail,23,396,522,38)
            set_text(self.map_title,'Quatro fileiras independentes')
            set_text(self.map_detail,'A orientação define onde cada ponto aparece. Apenas os grupos da mesma fileira compartilham uma cor.'
                     if self.pref.tune.direct_groups!=40 else
                     'Cada ponto recebe sua própria cor. A orientação define onde cada endereço aparece no gabinete.')
            set_text(self.orientation_label,'Fileiras externas com orientação própria.' if self.pref.tune.outer_xor
                     else 'Ajuste os lados e o sentido de cada fileira.')
        else:
            self.map_detail.place_forget()
            self.place(self.samples,23,396,522,38)
            set_text(self.map_title,'Como distribuir as duas cores do L-Connect')
            set_text(self.orientation_label,'Com duas zonas, os lados repetem as cores.')
    def reset_colors(self):
        for v in self.sliders:v.set(100)
        for v in self.swaps:v.set(False)
        self.samples.current(0)
        self.pref=replace(self.pref,tune=replace(self.pref.tune,direct_groups=40,outer_xor=0))
        self.preview_count=16
        self.row_header()
        self.change_tune()
    def change_light(self):
        step=self.lcd_light.current()
        if 0<=step<=4:
            self.pref=replace(self.pref,lcd_light=step*25)
            self.lcd.light=self.pref.lcd_light
    def change_lcd(self,file=None,*,layout=''):
        title=self.title.get()
        if len(title)>22:
            title=title[:22];self.title.set(title)
        target=self.pref.scene.file if file is None else file
        conf=Screen(self.face.current(),target,self.fit.current(),self.angle.current(),self.ring.get(),title,layout)
        self.pref=replace(self.pref,scene=conf,keep=self.keep.get())
        name='Órbita SL.mp4  ·  400 × 400  /  6 s' if conf.face==6 else Path(target).name if target else 'JPG, PNG, GIF, WebP, MP4, MOV…'
        if (model:=faces.model(conf.face)):name=model.detail
        elif conf.face==4 and target and hasattr(self,'daily'):
            card=self.daily.catalog.cards.get(Path(target).stem)
            if card and card.kind!='sensor' and Path(target)==card.path(self.daily.catalog.root):name=card.name+'  ·  400 × 400'
        font=self.fileinfo.cget('font')
        available=self.q(320)
        if self.root.tk.call('font','measure',font,name)>available:
            # Preserva a extensão e leva em conta a largura real dos caracteres.
            for keep in range(min(38,len(name)-1),0,-1):
                cut=name[:keep//2]+'…'+name[-((keep+1)//2):]
                if self.root.tk.call('font','measure',font,cut)<=available:
                    name=cut
                    break
        self.data_button.place_forget()
        self.place(self.fileinfo,23,79,328,40)
        if conf.face in (2,7):
            self.open_file.place_forget()
            self.place(self.cpu_button,367,81,178,38)
            set_text(self.fileinfo,'Sensor opcional  ·  CPU',SOFT)
        else:
            if hasattr(self,'ryzen') and self.ryzen.busy() and not (
                    self.daily.applying_link and self.daily.ryzen_session is not None
                    and self.daily.ryzen_session is self.lcd.worker):
                self.daily.ryzen_session=None
                self.ryzen.stop()
            self.cpu_button.place_forget()
            if conf.face in measures.BY_FACE:
                self.open_file.place_forget()
                self.place(self.data_button,367,81,178,38)
            else:self.place(self.open_file,367,81,178,38)
            set_text(self.fileinfo,name,SOFT)
        self.palette_controls()
        if hasattr(self,'on_fan'):
            if self.on_fan.busy():self.on_fan.stop()
            else:self.on_fan.status=''
        if hasattr(self,'renderer'):self.renderer.notify(restart=file is not None)
        if hasattr(self,'clip') and not self.clip.busy():self.clip.status=''
    def toggle_sensor(self):
        if manual(self):return
        if self.ryzen.busy():
            self.daily.ryzen_session=None
            self.ryzen.stop()
            return
        scene=self.pref.scene
        if self.exit_after or scene.face not in (2,7):return
        session=self.daily.sensor_session()
        duration=('A leitura continua nas trocas automáticas de perfil, inclusive durante vídeos. '
                  'Termina ao parar o LCD, editar a cena, parar o leitor ou sair do Lumen. '
                  if session is not None else
                  'A leitura termina ao sair do painel de CPU, parar o leitor ou sair do Lumen. ')
        msg=('Ler a temperatura da CPU? O Windows pedirá autorização para o LeitorCpuSL. '
             'Ele lê apenas a CPU, uma vez por segundo. '+duration+'A rotação, a BIOS e os serviços ficam como estão.')
        if self.observe.last.board=='2 fios':
            msg+=' No cabo atual, o valor do leitor aparece na prévia. O painel da fan continua recebendo os dados do L-Connect.'
        if self.observe.history.enabled and self.observe.last.board=='4+2 validado' and self.observe.last.services is False:
            msg+=' O histórico local inclui a temperatura dos últimos dois minutos.'
        if not self.ask(msg) or self.exit_after or self.ryzen.busy():return
        if self.pref.scene!=scene or session is not self.daily.sensor_session():
            return self.warn('O painel ou a sessão mudou. Confira a tela antes de iniciar a leitura.')
        try:
            self.ryzen.start()
            self.daily.ryzen_session=session
        except (RuntimeError,ValueError,OSError) as exc:self.warn(str(exc))

    def open_media(self):
        self.daily.direct.cancel_lcd()
        pick=filedialog.askopenfilename(parent=self.root,title='Escolher arquivo para a SL',filetypes=[
            ('Imagens e vídeos',' '.join('*'+s for s in sorted(PICTURES|VIDEOS))),
            ('Imagens',' '.join('*'+s for s in sorted(PICTURES))),('Vídeos',' '.join('*'+s for s in sorted(VIDEOS)))])
        if pick:
            self.face.current(4)
            self.change_lcd(pick)
            if not self.large:self.toggle_zoom()
    def play_on_fan(self):
        if manual(self):return
        if self.daily.live.busy():return self.daily.toggle()
        if self.on_fan.busy():
            self.on_fan.stop()
            return
        if self.exit_after or self.lcd.active() or self.clip.busy():return
        if self.daily.swap_paused():return self.warn(PAUSE_REASON)
        if not lcscreen.available(self.observe.last):return self.warn('Confira o LCD e os serviços do L-Connect.')
        recover=lcscreen.pending()
        chosen=self.pref.scene
        scene=None
        if recover:
            question='Conferir a prévia anterior e restaurar o GIF pelo L-Connect? Se você escolheu outra mídia depois, ela será mantida.'
        else:
            if chosen.face in (4,6):
                if chosen.face==4 and not chosen.file:return self.warn('Abra um arquivo local primeiro.')
                image,stamp,_,error=self.renderer.snapshot
                if error or image is None or not 0<=time.monotonic()-stamp<1.6:
                    return self.warn('Espere a prévia ou confira a mídia escolhida.')
                scene=chosen
                intro='Gravar 6 segundos da prévia em um MP4 local, sem som, e exibir esse trecho em repetição por 12 segundos na fan?'
            else:
                intro='Mostrar o vídeo de exemplo Órbita SL por 12 segundos na fan? O conteúdo da prévia atual não será enviado.'
            question=(intro+'\n\nO L-Connect trocará só a mídia do LCD. O Lumen tentará restaurar o GIF no fim. '
                      'Se houver uma falha, o clipe pode permanecer. O L-Connect pode guardar uma cópia local. '
                      'A curva e a iluminação ficam como estão.')
        if not self.ask(question) or self.exit_after:return
        if self.pref.scene!=chosen or self.lcd.active() or self.clip.busy():return
        if self.daily.swap_paused():return self.warn(PAUSE_REASON)
        if not lcscreen.available(self.observe.last):return self.warn('As conexões mudaram. Confira a SL.')
        try:
            self.clip.status=''
            self.lcd.detail=''
            self.on_fan.start(scene=scene,recover=recover)
            self.refresh_actions()
        except (RuntimeError,ValueError,OSError) as exc:self.warn(str(exc))

    def record(self):
        if self.on_fan.busy():return
        if self.clip.busy():
            self.clip.stop()
            return
        if self.renderer.snapshot[0] is None or self.pref.scene.face==4 and not self.pref.scene.file:
            return self.warn('Escolha um conteúdo válido para o clipe.')
        name=filedialog.asksaveasfilename(parent=self.root,title='Salvar 6 segundos da prévia do LCD',
                initialfile='SL '+time.strftime('%Y%m%d %H%M%S')+'.mp4',defaultextension='.mp4',
                filetypes=(('MP4   •   400 × 400 pixels','*.mp4'),))
        if name:
            try:self.clip.start(name,self.pref.scene.file)
            except ValueError as e:self.warn(str(e))
            except OSError:self.warn('Escolha uma pasta local com permissão de gravação.')
    def save_frame(self):
        im=self.renderer.snapshot[0]
        if im is None:return self.warn('Ainda não há uma prévia para exportar.')
        name=filedialog.asksaveasfilename(parent=self.root,title='Salvar o quadro atual',initialfile='SL 400x400.png',
                                           defaultextension='.png',filetypes=(('PNG','*.png'),('JPEG','*.jpg')))
        if name:
            try:
                if self.pref.scene.file and Path(self.pref.scene.file).resolve()==Path(name).resolve():
                    return self.warn('Use outro nome para preservar a mídia de origem.')
                export(name,im)
            except Exception:self.warn('Não consegui salvar a imagem. Confira a pasta e a extensão.')
    def show(self,i):
        if self.orientation_panel is not None:self.orientation_panel.hide()
        if self.daily.open:self.daily.page.hide()
        if self.tab>=0:self.pages[self.tab].place_forget()
        if self.history_panel is not None:self.history_panel.hide()
        for j,p in enumerate(self.pages):
            if j!=i:p.place_forget()
        self.place(self.pages[i],0,58,568,497)
        self.tab=i
        for j,bt in enumerate(self.tabs):bt.configure(fg=GREEN if i==j else SOFT)
        self.place(self.tabline,(29,178,278,433)[i],52,(118,77,129,103)[i],3)
        if self.large!=(i==1):self.toggle_zoom()
        if i==3:
            # Na ligação original, o arquivo é consultado só ao abrir a aba.
            self.compare_xpert(inspect_xpert() if self.daily.enabled else self.observe.last.xpert)
            self.fan_table=calibration() if self.daily.enabled else Calibration()
            self.curve_view_key=None
            set_text(self.table_note,self.fan_table.summary,GREEN if self.fan_table.status=='variável' else WARM)
            self.show_relay()
    def row_count(self):
        return self.pref.tune.direct_groups if self.pref.mode==1 else self.preview_count
    def row_header(self):
        if hasattr(self,'data_button'):self.palette_controls()
        if hasattr(self,'direct_size'):
            self.direct_size.current(fileiras.COUNTS.index(self.pref.tune.direct_groups))
        if self.large or self.view==3:self.compare_leds.place_forget()
        else:self.place(self.compare_leds,163,12,120,32)
        if self.view==3 and not self.large:
            self.previewhead.place_forget()
            self.place(self.race,20,12,112,32)
            self.place(self.row_size,144,12,134,32)
            self.row_size.current(fileiras.COUNTS.index(self.row_count()))
        else:
            self.row_size.place_forget()
            self.race.place_forget()
            self.place(self.previewhead,20,11,140,35)
    def change_direct_size(self):
        if self.pref.mode!=1 or self.direct_size.current()<0:return
        self.row_size.current(self.direct_size.current())
        self.change_rows()
    def change_rows(self):
        n=fileiras.COUNTS[self.row_size.current()]
        if self.pref.mode==1:
            self.pref=replace(self.pref,tune=replace(self.pref.tune,direct_groups=n))
            self.direct_size.current(self.row_size.current())
            self.describe_map()
            self.actions_key=None
        else:
            # Com o L-Connect a divisão serve apenas para visualizar a entrada.
            self.preview_count=n
        self.last_canvas=None
    def rows(self,px):
        if px is None or self.row_count()==40:return px
        config=(px,self.row_count(),self.pref.tune.light)
        if self.last_rows is None or self.last_rows[0]!=config:
            self.last_rows=(config,fileiras.project(px,config[1],light=config[2]))
        return self.last_rows[1]
    def select_view(self,index):
        self.view=index
        self.row_header()
        for i,w in enumerate(self.views):
            w.configure(fg=GREEN if i==index else SOFT,bg='#1a3b40' if i==index else ENTRY)
        self.last_canvas=None
    def select_dot(self,i):self.live_index=i
    def hover(self,e):
        if self.large:return
        self.select_dot(nearest(e.x*400/self.q(385),e.y*400/self.q(385)))
    def toggle_zoom(self):
        self.large=not self.large;self.live_index=None
        self.row_header()
        set_text(self.zoom,'Ver mapa' if self.large else 'Ampliar LCD')
        set_text(self.previewhead,'Prévia do LCD' if self.large else 'Prévia da SL')
        self.last_canvas=None
        for b in self.views:
            b.configure(state='disabled' if self.large else 'normal')
    def parent(self):
        hub=getattr(getattr(self,'plus',None),'hub',None)
        return hub.top if hub and hub.top and hub.top.winfo_viewable() else self.root
    def warn(self,s):messagebox.showwarning('Lumen',s,parent=self.parent())
    def ask(self,s):return messagebox.askyesno('Lumen',s,parent=self.parent(),default='no')
    def open_doc(self,name):
        p=idioma.url(OUT/name)
        if p.is_file():os.startfile(str(p))
        else:self.warn('Não encontrei esse guia na pasta do Lumen.')
    def compare_led_map(self):
        from .comparacao import show
        return show(self)
    def help(self):self.open_doc('Guia Lumen.html')
    def cable_help(self):self.open_doc('Guia SL LCD Controle.html')
    def prepare_cable(self):
        if self.control.installed and self.observe.last.board=='4+2 validado':
            if not self.control.parked:self.control.pause_for_board()
            return
        self.daily.prepare_swap()
    def open_guard(self):
        if not self.quiet():return self.warn('Pare as saídas e o leitor da CPU antes de abrir o controle térmico.')
        subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')),'-X','utf8','-I','-B',str(OUT/'SL LCD Controle.pyw')],
                         cwd=OUT,creationflags=subprocess.CREATE_NO_WINDOW)
    def save(self):
        try:
            self.daily.director.to_save(self.pref).save()
            self.loaded=True
            set_text(self.savebtn,'Salvo',GREEN)
            self.root.after(1350,lambda:set_text(self.savebtn,'Salvar',TEXT))
        except Exception:self.warn('Não consegui salvar as preferências locais.')
    def repair(self):
        if manual(self):return
        if self.out.busy() or REGISTER.exists():return
        alert=cooling_alert(self.observe.last)
        if alert:return self.warn(alert.advice)
        if self.daily.swap_paused():return self.warn(PAUSE_REASON)
        if self.ask('Restaurar o efeito guardado pelo Sync ou pelo Lumen e encerrar o envio de cores?'):
            try:self.out.start(0,recover=True)
            except (RuntimeError,ValueError) as e:self.warn(str(e))
    def palette_ready(self):
        hw=self.observe.last
        return hw.board=='2 fios' and cooling_alert(hw) is None
    def start_stop(self):
        if manual(self):return self.control.toggle_lights()
        if not self.out.busy() and self.control.resident is True:
            if self.daily.swap_paused():return self.warn(PAUSE_REASON)
            return self.control.toggle()
        self.daily.auto_lights=False
        self.daily.direct.leds=''
        if self.out.busy():
            # Uma saída nunca assume o controle da outra.
            self.out.stop(return_light=True)
            self.stopping=True
            return
        hw=self.observe.last
        alert=cooling_alert(hw)
        if alert:return self.warn(alert.advice)
        link=route(hw)
        if not link.mode and self.daily.swap_paused():return self.warn(PAUSE_REASON)
        if link.show_lcd:
            self.show(1)
            return
        if not link.lights:return self.warn(link.detail)
        f,_,err=self.src.status()
        if f is None:return self.warn(err or 'Confira a origem das cores.')
        mode=link.mode
        confirm=None
        if mode==1:
            if self.control.installed is True and not self.control.parked:
                return self.warn('Abra Proteção e use Pausar Núcleo antes de iniciar as cores pelo 4+2.')
            if not read_report(REGISTER).checked:return self.warn('Registre primeiro a ligação 4+2 e a resposta da fan sem o dongle, na aba Proteção.')
            if not self.ask('A curva da UEFI já está no controle da SL? O Lumen não envia comandos de velocidade.\n\nNo Ambilight, o dongle transmite as cores e sincroniza o tempo da animação. Os lotes experimentais têm 4 a 8 quadros a 32 fps nominais. Pode haver atraso ou repetição. Confira o giro no primeiro uso.'):return
            offer=self.out.offer
            if offer:
                self.out.offer=None
                if time.monotonic()>=offer.expires:
                    return self.warn('A confirmação expirou. Inicie novamente para conferir a cena atual.')
                if not self.ask('O efeito atual no 4+2 não tem cópia. Para iniciar, o Lumen precisará substituí-lo pela cena estática guardada do cabo anterior.\n\nO efeito desconhecido será perdido. Ao parar, tentarei restaurar a cena estática guardada. Nenhum comando de rotação será enviado.\n\nSubstituir a iluminação e iniciar?'):return
                confirm=offer
        self.stopping=False
        try:self.out.start(mode,authorized_mode=confirm)
        except (RuntimeError,ValueError) as e:return self.warn(str(e))
        self.refresh_actions()
    def toggle_screen(self):
        self.daily.direct.cancel_lcd()
        if self.on_fan.busy():return
        if self.lcd.active():
            if self.control.connected:self.control.pause_screen()
            self.daily.detach_usb()
            self.lcd.stop()
            return
        if not self.renderer.snapshot[0] or (self.pref.scene.face==4 and not self.pref.scene.file):
            return self.warn('Escolha uma mídia válida ou outro conteúdo.')
        if manual(self):
            if not self.control.link().lcd:return self.warn('Aguarde a partida do controle independente e confira o USB.')
            self.control.pause_screen()
            self.lcd.opening=self.lcd.validated=self.lcd.reconnecting=None
            self.lcd.start()
            self.control.driver.screen_started=True
            self.daily.usb_scene=self.pref.scene if self.daily.match_usb() else None
            return
        if not route(self.observe.last).lcd:
            self.lcd.start(simulate=True)
            return
        if not read_report(REGISTER).checked:
            return self.warn('Confirme primeiro o 4+2 no CPU_FAN pela UEFI.')
        if self.daily.live.busy():return self.warn('Pause o LCD pelo serviço antes de usar a saída direta.')
        scene=self.pref.scene
        follow=self.daily.match_usb()
        msg=('Usar a tela física USB da SL? A última imagem pode permanecer no visor. '
             'O Lumen não grava no firmware.')
        if follow:msg+='\n\nA cena da biblioteca acompanhará os perfis do Artemis até você editar a prévia ou parar o LCD.'
        if not self.ask(msg) or self.exit_after:return
        if (self.pref.scene!=scene or self.on_fan.busy() or self.daily.live.busy() or self.lcd.active()
                or not route(self.observe.last).lcd or not read_report(REGISTER).checked):
            return self.warn('A cena ou a ligação mudou. Confira a tela antes de iniciar.')
        self.lcd.start()
        self.daily.usb_scene=scene if follow and self.daily.match_usb() else None
    def stop_all(self):
        if manual(self):self.control.stop(immediate=True)
        self.daily.stop()
        self.on_fan.stop();self.ryzen.stop();self.lcd.stop();self.out.stop();self.clip.stop()
        self.stopping=True
    def on_close(self):
        if self.exit_after:return
        self.exit_after=True
        if hasattr(self,'plus'):self.plus.stop()
        self.stop_all()
        if self.quiet():self.finish()
    def quiet(self):
        return not any((self.out.busy(),self.lcd.active(),self.clip.busy(),self.ryzen.busy(),self.on_fan.busy(),
                        self.daily.live.busy(),self.daily.files.busy()))
    def finish(self):
        if self.finished:return
        self.finished=True
        if hasattr(self,'plus'):self.plus.stop()
        if self.palette_editor:self.palette_editor.close()
        self.daily.close()
        if self.after_id:
            try:self.root.after_cancel(self.after_id)
            except tk.TclError:pass
        if self.save_on_close and self.loaded and self.resume_preferences:
            try:self.daily.director.to_save(self.pref).save()
            except (OSError,ValueError,TypeError,KeyError):pass
        self.ryzen.stop();self.observe.close();self.renderer.close();self.src.close()
        self.game_meter.close()
        if hasattr(self,'plus'):self.plus.home.finish()
        self.root.destroy()
    def select_connection(self):
        if manual(self):return
        # A janela oculta não executa refresh_actions. Manter a interpretação
        # das cores alinhada ao cabo mesmo na abertura pela bandeja.
        state=self.observe.last.board
        if state not in ('2 fios','4+2 pendente','4+2 validado'):return
        mode=int(state!='2 fios' or self.control.resident is True)
        if not self.out.busy() and self.pref.mode!=mode:
            self.pref=replace(self.pref,mode=mode)
            self.row_header()
            self.out.offer=None
            self.src.set_cabinet(bool(not mode and self.daily.video_profile()))
    def refresh_actions(self):
        busy=bool(self.out.busy())
        hw=self.observe.last
        changing=self.control.active
        detached=self.control.resident is True and not changing
        transferring=self.control.transferring is True
        link=self.control.link() if changing else self.control.detached_link() if detached else route(hw)
        if not changing and hw.board=='4+2 validado' and self.control.installed is True and not self.control.parked:
            link=replace(link,title='Aguardando pausa do Núcleo',lights=False,show_lcd=False,button='Confira a aba Proteção',
                         detail='Com a placa no controle e o dongle fora, escolha Pausar Núcleo em Proteção antes de usar as cores.')
        alert=self.control.service_issue if detached else cooling_alert(hw) if not changing and self.out.mode!=2 else None
        mode=link.mode
        self.select_connection()
        paused=self.daily.swap_paused()
        if paused:
            link=replace(link,title='Troca preparada',detail=PAUSE_REASON,button='Saídas do cabo original em pausa',lights=False,lcd=False,show_lcd=False)
        fixing=not busy and not alert and link.lights and not mode and old.PENDING.is_file()
        demo=self.on_fan.busy()
        allowed=not (paused or changing or detached) and lcscreen.available(hw)
        live=self.daily.live
        recover=not (paused or changing or detached) and lcscreen.pending() and not live.busy()
        key=(busy,self.out.mode,link,fixing,self.lcd.active(),self.clip.busy(),self.ryzen.busy(),self.daily.ryzen_session is not None,
             live.busy(),live.phase,self.daily.choice.mode,self.daily.name(),bool(self.daily.files.busy()),
             demo,self.on_fan.phase,allowed,recover,self.pref.scene.face,bool(self.stopping and busy),
             self.exit_after,self.warning,alert,bool(self.out.offer),self.control.phase,hw.board,transferring,self.control.rgb_fault,
             self.pref.mode,self.pref.tune.direct_groups,self.control.installed,self.control.parked)
        if self.actions_key==key:return
        self.actions_key=key
        board_action=self.control.installed and hw.board=='4+2 validado'
        if board_action:
            set_text(self.prepare,'Núcleo em pausa' if self.control.parked else 'Pausar Núcleo')
            self.prepare.configure(state='disabled' if self.control.parked or changing or self.exit_after else 'normal')
        else:
            set_text(self.prepare,'Desfazer pausa' if paused else 'Preparar troca')
            original=self.control.resident is True and hw.board=='2 fios' and (not changing or self.control.connected)
            self.prepare.configure(state='disabled' if self.exit_after or (mode and not original) or
                                   (original and (self.stopping or (self.control.parked and not paused))) else 'normal')
        self.cable.configure(state='disabled' if changing or self.exit_after else 'normal')
        if changing or (hw.board=='2 fios' and not paused):
            self.guide_button.place_forget()
            self.place(self.session_button,346,424,199,48)
            set_text(self.session_button,'Transferindo…' if transferring else 'Gerir Núcleo…' if self.control.connected or (self.control.resident and not changing) else
                     'Encerrar sessão' if changing else 'Núcleo SL…')
            self.session_button.configure(bg=WARM if changing else GREEN,state='disabled' if transferring or self.exit_after or self.control.phase=='ending' else 'normal')
        else:
            self.session_button.place_forget()
            self.place(self.guide_button,346,424,199,48)
        native=not mode and self.daily.choice.mode not in motion.STATIC and link.lights
        name='Animação local · L-Connect' if native else link.title
        set_text(self.mode,alert.badge if alert else name,BAD if alert else GREEN if link.lights or link.lcd else WARM)
        self.describe_map()
        if mode:
            self.effect.place_forget()
            self.direct_size.current(fileiras.COUNTS.index(self.pref.tune.direct_groups))
            self.place(self.direct_size,268,248,277,38)
            self.direct_size.configure(state='readonly' if self.pref.mode==1 and (mode==1 or self.control.connected)
                                       and not transferring and not self.exit_after else 'disabled')
        else:
            self.direct_size.place_forget()
            self.place(self.effect,268,248,277,38)
            self.effect.configure(state='readonly')
        movie=not mode and self.daily.choice.mode in ambient.MODES
        self.black.configure(state='disabled' if movie or self.control.native else 'readonly')
        self.black.current(1 if self.control.native or movie else self.control.driver.black if self.control.driver else self.pref.black)
        label=self.daily.name()
        if len(label)>24:label=label[:23].rstrip()+'…'
        set_text(self.effect_label,'Perfil  ·  '+label if not mode else 'Divisão das fileiras')
        if fixing:
            self.place(self.go,23,424,367,48);self.place(self.recover,401,424,144,48)
        else:
            self.recover.place_forget();self.place(self.go,23,424,522,48)
        if busy:
            set_text(self.go,'Encerrando…' if self.stopping else
                     'Tentar novamente só os LEDs' if self.control.rgb_fault else
                     ('Pausar LEDs do Artemis' if self.control.driver.enabled else 'Retomar LEDs do Artemis') if self.control.connected else
                     'Transferindo o controle da fan…' if transferring else 'Encerrar sessão independente' if changing else 'Parar e restaurar')
            self.go.configure(bg=WARM,state='disabled' if transferring or self.stopping else 'normal')
        else:
            self.stopping=False
            set_text(self.go,'Aguardando confirmação do giro' if alert else
                     'Revisar a cena de saída…' if link.lights and mode==1 and self.out.offer else link.button)
            available=(link.lights or link.show_lcd) and not alert
            self.go.configure(bg=GREEN if available else ENTRY,disabledforeground=SOFT,state='normal' if available else 'disabled')
        detail=('O Artemis fornece a paleta. A animação da SL escolhe as posições e o movimento. Só o L-Connect controla o giro.' if native else link.detail)
        if self.control.connected and self.control.driver.enabled and link.lights and not self.control.rgb_fault:
            detail=('Cada LED recebe a sua cor. Esquerda e direita são independentes. A curva continua ao sair do Lumen.'
                    if self.pref.tune.direct_groups==40 else
                    'Cada grupo reúne LEDs de uma única fileira. Os lados ficam separados. A curva continua ao sair do Lumen.')
        elif self.control.rgb_fault:
            detail='LEDs em pausa. A curva do Núcleo continua ativa. Confira a conexão antes de retomar a luz.'
        elif movie and link.lights:
            detail=('Dois rastros com até quatro cores. Em tela cheia, o Lumen busca mais contraste na fita e nas memórias.' if self.daily.choice.mode==ambient.TRAIL else
                    'Duas cores sem rastro. A faixa interna e a externa acompanham a cena. Cada faixa repete a mesma cor nos dois lados.')
        elif not mode and link.lights and self.daily.choice.mode==motion.LIT_ONLY:
            detail='Só os pontos com cor entram na média de cada zona. Uma zona sem cor fica apagada. Os dois lados continuam juntos.'
        set_text(self.modeinfo,alert.advice if alert else detail,BAD if alert else SOFT if link.lights else WARM)
        self.kill.configure(state='normal' if not transferring and (changing or not self.quiet()) else 'disabled')
        if live.busy() or allowed or demo or (recover and hw.board=='2 fios'):
            self.place(self.lcdnote,13,3,314,83)
            self.lcdnote.configure(wraplength=self.q(310))
            self.place(self.try_button,343,21,166,47)
            action='Ver na fan · 12 s' if self.pref.scene.face in (4,6) else 'Órbita na fan'
            if recover:action='Restaurar GIF'
            if demo:action='Restaurando…' if self.on_fan.phase=='restoring' else 'Parar teste'
            deny=(not allowed or self.lcd.active() or self.clip.busy()) if not demo else self.on_fan.phase=='restoring'
            if live.busy():
                action='Pausar LCD'
                deny=live.phase=='restoring'
            set_text(self.try_button,action)
            self.try_button.configure(bg=WARM if demo or recover else GREEN,fg=BG,
                                      disabledforeground=BG,state='disabled' if deny or self.exit_after else 'normal')
        else:
            self.try_button.place_forget()
            self.place(self.lcdnote,15,5,493,78)
            self.lcdnote.configure(wraplength=self.q(489))
        if self.daily.ryzen_session is not None and self.ryzen.busy() and self.pref.scene.face not in (2,7):
            self.place(self.stop_linked,211,3,162,28)
        else:self.stop_linked.place_forget()
        self.lcd_light.configure(state='readonly' if (link.lcd or self.control.resident or mode==1) else 'disabled')
        set_text(self.cpu_button,'Parar leitura' if self.ryzen.busy() else 'Ler CPU')
        self.cpu_button.configure(state='disabled' if self.exit_after or changing else 'normal',bg=WARM if self.ryzen.busy() else ENTRY,fg=BG if self.ryzen.busy() else TEXT)
        if changing:set_text(self.cpu_button,'Via curva')
        set_text(self.encode,'Cancelar clipe' if self.clip.busy() else 'Salvar 6 s…')
        if self.lcd.active():
            caption='Parar simulação' if self.lcd.simulation else 'Liberar LCD'
        else:caption='Enviar ao LCD' if link.lcd else 'Simular LCD'
        set_text(self.send,caption)
        self.send.configure(bg=WARM if self.lcd.active() else ENTRY if demo or allowed else GREEN,
                            fg=TEXT if demo or allowed and not self.lcd.active() else BG,
                            state='disabled' if demo or self.exit_after or (changing and not link.lcd and not self.lcd.active()) else 'normal')
        self.encode.configure(state='disabled' if demo or self.exit_after or changing else 'normal')
        active='Luz ligada' if busy else 'Só prévia'
        if self.lcd.active():active=(active+'   /   ' if busy else '')+('LCD simulado' if self.lcd.simulation else 'LCD em uso')
        if demo:active=('Luz ligada   /   ' if busy else '')+'Teste no LCD'
        if live.busy():active=('Luz ligada   /   ' if busy else '')+'LCD ativo'
        if changing:active='SL independente' if self.out.state.thermal else 'Transição da SL'
        if self.exit_after or self.stopping:active='Encerrando com segurança…'
        if self.warning and not self.exit_after:
            active={'sem dados':'RPM sem atualização','pedido':'100% solicitado',
                    'confirmado':'100% confirmado','interrompida':'Curva interrompida'}[self.warning]
        if alert and not self.exit_after:active=alert.badge
        set_text(self.linkbadge,active,BAD if self.warning or alert else GREEN if busy or self.lcd.active() else SOFT)

    def draw_frame(self,shown,im,seq,bad):
        if not self.large:self.last_lights=(shown,self.live_index)
        key=(seq,self.large,self.last_lights,bad,im is None)
        if key!=self.last_canvas:
            picture=self.surface.draw(shown,self.live_index,im,self.large)
            if getattr(self,'pic',None) is None:
                self.pic=ImageTk.PhotoImage(picture,master=self.root)
                self.preview.configure(image=self.pic)
            else:self.pic.paste(picture)
            self.last_canvas=key
            self.last_preview_change=time.monotonic()

    def paint(self,only_status=False):
        f,rate,err=self.src.status();state=self.out.state;hw=self.observe.last
        self.warning=state.warning(time.monotonic()) if self.out.mode==2 and (self.out.busy() or state.interrupted) else ''
        if not self.warning:self.alarm_seen=False
        if self.warning and not self.exit_after and not self.alarm_seen:
            self.alarm_seen=True
            self.root.bell()
        im,_,seq,bad=self.renderer.snapshot
        pixels=self.mapped(f)
        brightness=(state.brightness if self.out.busy() and self.out.mode==0 else None) or hw.brightness
        style=self.daily.choice.mode
        movie=not self.pref.mode and style in ambient.MODES
        if movie and pixels:
            extra=self.src.surroundings() if not self.pref.tune.sampling else None
            key=(pixels,self.pref.tune,extra,style)
            if self.ambient_key!=key:
                if self.ambient_key is None or self.ambient_key[-1]!=style:
                    self.ambience=ambient.ScreenPalette()
                self.ambient_lights=self.ambience.choose(pixels,self.pref.tune,extra)
                self.ambient_key=key
            base,trail=self.ambient_lights
            pair=base if style==ambient.CINEMA else (trail[1],trail[3])
        else:
            self.ambient_key=None
            pair=self.pref.tune.pair(pixels,lit_only=style==motion.LIT_ONLY) if pixels and not self.pref.mode else None
        shown=pixels
        anim=state.animation if self.out.busy() and state.phase=='running' else None
        if self.view==2:shown=None if self.warning else anim.frame(time.monotonic()) if anim else state.pixels
        elif self.view==3:shown=self.rows(pixels)
        elif self.view==1 and pixels is not None:
            shown=predicted(pair,brightness or (64,64)) if pair else physical(self.rows(pixels) if self.pref.mode==1 else pixels)
        # Na janela usamos a posição do Artemis. O rádio e a conferência
        # de orientação continuam recebendo o quadro em ordem elétrica.
        if shown is not None and (self.pref.mode==1 or self.view in (0,3)):
            shown=fileiras.cabinet(shown,fileiras.order(self.pref.tune))
        if not only_status:self.draw_frame(shown,im,seq,bad)
        if self.large:
            key=measures.BY_FACE.get(self.pref.scene.face)
            caption='400 × 400 px    /    '+(measures.title(key)+'  ·  '+measures.description(key,measures.current(self.daily,key))
                    if key in measures.DEVICES else FACES[self.pref.scene.face])
        elif shown is None:caption='Sem confirmação de luz ativa' if self.view==2 else 'Origem sem dados'
        elif self.view==3:
            if self.live_index is not None:
                caption=fileiras.label(self.live_index,self.row_count())+'  ·  '+css(shown[self.live_index]).upper()
            elif self.pref.mode==1:
                caption='Saída direta    /    '+fileiras.OPTIONS[fileiras.COUNTS.index(self.row_count())]+'    /    lados independentes'
            else:
                caption='Prévia da entrada    /    L-Connect envia 2 zonas espelhadas'
        elif self.view==1 and not self.control.native and not movie and self.pref.black==0 and f and not any(f.data):
            caption='Preto por 3 s devolve a luz ao efeito inicial'
        elif self.live_index is not None:
            i=self.live_index
            caption=f'Fan{i+1}     ·     '+('interna' if i%20<12 else 'externa')+'    /    '+('esquerda' if i<20 else 'direita')+'     ·     '+css(shown[i]).upper()
        else:
            distinct=len(set(shown))
            descr=('origem calibrada','estimativa a 25%' if pair and not brightness else 'saída estimada','última cena confirmada')[self.view]
            if anim and self.view==2:descr='fase estimada'
            if anim and self.view==1:descr='paleta das zonas'
            caption=f'40 LEDs    /    {distinct} '+('cores' if distinct!=1 else 'cor')+'    /    '+descr
            if self.view==2 and self.pref.mode and not anim:
                count=sum(map(any,shown))
                if 0<count<5:
                    caption='Cena confirmada    ·    '+', '.join('Fan'+str(i+1) for i,c in enumerate(shown) if any(c))
                else:
                    caption=f'Cena confirmada    ·    {count}/40 com cor    ·    {distinct} '+('cores' if distinct!=1 else 'cor')
            if movie and self.view==1:
                zone='Gabinete · 84 pontos' if self.ambience.wide else 'SL · 40 pontos'
                caption=zone+('   /   rastros em Confirmado' if style==ambient.TRAIL else '   /   2 zonas espelhadas')
            elif movie and self.view==0:caption='Artemis    /    '+str(distinct)+' '+('cores' if distinct!=1 else 'cor')+'    /    '+('esquerda e direita' if self.ambience.axis==0 else 'alto e baixo')
            elif not movie and not self.pref.mode and self.daily.choice.mode in motion.STATIC and not anim:
                caption=distribution(pixels,pair,brightness,self.view,shown) or caption
        set_text(self.caption,caption)
        tag='Artemis' if self.pref.source==0 else 'Teste' if self.pref.source==3 else 'OpenRGB'
        set_text(self.feedbadge,('●   Entrada · '+tag+'    '+(f'{rate:.0f} fps' if rate else '')) if f else '●   '+tag+' sem dados',GREEN if f else WARM)
        note=state.note
        if state.phase=='idle' and not self.exit_after:
            if old.PENDING.exists():note='Uma sessão de cor não terminou. Restaure a iluminação antes de continuar.'
            elif hw.board_only:note='4+2 registrado. O Lumen não envia comandos ao motor. Para usar os LEDs com o Artemis, é preciso o dongle pareado.'
            elif hw.board=='Verificar cabo':note='O receptor informa uma ligação diferente da registrada. Confira a fiação e o giro antes de continuar.'
            elif err:note=err
            elif hw.lock and self.pref.source==0:note='Reative o Ambilight no Artemis em Settings › Plugins. A captura automática está bloqueada.'
            elif f and not any(f.data) and self.pref.source==0:note='A SL está em preto. Abra um vídeo em tela cheia ou adicione a fan às camadas do seu perfil.'
            elif self.control.resident:note='Abra Proteção para conectar o Lumen ao Núcleo.'
            elif self.pref.mode==1 and not read_report(REGISTER).checked:note='Aguardando a verificação do novo cabo na UEFI.'
            elif not state.count:note='Pronto para sincronizar. A luz física continua com o efeito anterior até você iniciar.'
        risk=(self.control.service_issue if self.control.resident else cooling_alert(hw)) if self.out.mode!=2 else None
        if risk and state.phase!='error':
            note=('Novas cores em espera. ' if self.out.busy() and self.out.mode==0 else '')+risk.summary
        if self.warning=='sem dados':
            note=state.note if state.cooling=='Sem retorno da SL' else 'Sem telemetria recente. Confira a rotação e a temperatura da CPU. O pedido de 100% não pode ser verificado.'
        elif self.warning in ('pedido','confirmado'):note='Proteção ativa. '+state.cooling+'. Confira o giro da fan e a temperatura da CPU.'
        if self.exit_after:note='Encerrando as saídas e conferindo o controle da fan…'
        set_text(self.lightstatus,note[:148],BAD if risk or state.phase=='error' or self.warning else TEXT)
        if self.warning:
            detail={'sem dados':'Retorno indisponível. Confira a refrigeração.',
                    'pedido':'Aguardando três retornos de PWM e RPM.',
                    'confirmado':'Máximo em três retornos. Luz suspensa.',
                    'interrompida':'Curva fora de uso. Verifique a refrigeração.'}[self.warning]
        elif self.view==3 and shown and not self.large:
            detail=fileiras.compare(shown)
        elif anim:
            detail=anim.label+f'    ·    paleta em {state.delay} ms'
        elif (state.count and self.out.busy() and self.view!=1 and state.pixels
              and state.rate>0 and 0<=time.monotonic()-state.light_stamp<2.5):
            unit='paletas/s' if self.out.mode==0 else 'quadros/s em lotes' if self.control.native else 'confirmações/s'
            detail=(f'{state.rate:.1f} {unit}   ·   último retorno em {state.delay} ms').replace('.',',')
            if self.control.native and getattr(self.out,'transfers',None):
                detail=self.out.transfers.rates(self.out.elapsed) or detail
        elif state.count and self.out.busy() and self.view!=1:
            detail=f'{state.count} '+('confirmações' if state.count!=1 else 'confirmação')+f'    ·    última em {state.delay} ms'
        elif self.view==2 and shown is None:detail='A confirmação só aparece durante a sincronização.'
        elif pixels:
            if pair and shown:
                inner,outer=(shown[0],shown[12]) if self.view else pair
                detail='Interna    '+css(inner).upper()+'        Externa    '+css(outer).upper()
            else:detail='40 canais RGB    ·    brilho de referência em 25%'
        else:detail='Confira a origem das cores.'
        set_text(self.stats,detail,BAD if self.warning else SOFT)
        if self.lcd.active() or self.lcd.detail:message=self.lcd.status+'.  '+self.lcd.detail
        elif self.control.active:message='O LCD usa o USB próprio e acompanha a biblioteca do Lumen quando a curva é confirmada.'
        elif hw.devices[-1]!=1:message='A tela da SL precisa do próprio USB. A prévia e a exportação funcionam sem ele.'
        elif self.control.resident:message='Conecte o Lumen ao Núcleo em Proteção para enviar as cenas da biblioteca pelo USB.'
        elif hw.board!='4+2 validado':message='Simular LCD mantém a prévia no PC. Para exibir na fan, use o L-Connect ou configure o Núcleo SL em Proteção.'
        elif hw.services is None:message='Aguarde a verificação dos serviços. A saída para o LCD permanece bloqueada até confirmar que o USB está livre.'
        elif hw.services:message='O L-Connect está ativo. A tela USB precisa estar livre antes de iniciar. A prévia e a exportação continuam disponíveis.'
        elif hw.board_only:message='O LCD usa o USB próprio. Pode exibir no contorno as 40 cores do Artemis sem o dongle. As barras externas ficam fora da sincronização.'
        elif self.pref.scene.face==4 and not self.pref.scene.file:message='Escolha uma foto, um GIF ou um vídeo local. A reprodução é silenciosa e em repetição.'
        else:message='USB separado do dongle. Reprodução local até 15 quadros/s. O último quadro pode continuar no LCD quando a sessão terminar.'
        vals=self.ryzen.apply(self.observe.values())
        source=measures.BY_FACE.get(self.pref.scene.face)
        cpu_as_load=source in ('cpu','cpu-rpm') and measures.current(self.daily,source)==('uso',)
        if cpu_as_load:
            set_text(self.fileinfo,'Uso da CPU  ·  Windows',SOFT)
        elif self.pref.scene.face in (2,7):
            sensor=self.ryzen.busy()
            origin=('CPU  ·  Núcleo SL' if self.control.active and vals.temp is not None else
                    'CPU  ·  sensor local' if sensor and vals.temp is not None else
                    'CPU  ·  L-Connect' if vals.temp is not None else 'Aguardando a CPU')
            set_text(self.fileinfo,origin,GREEN if sensor and vals.temp is not None else WARM if self.ryzen.notice and not sensor else SOFT)
            if not bad and not self.lcd.detail and not self.lcd.active():
                if self.ryzen.notice and not sensor:message=self.ryzen.notice
                elif hw.board_only and hw.services is False:
                    message='Ler CPU usa o sensor da CPU, sem L-Connect. Sem RPM disponíveis, o LCD mostra o uso da CPU. A tela usa o USB próprio.'
        elif self.pref.scene.face in (10,11):
            direct=self.out.mode==2 or hw.board=='4+2 validado' and hw.services is False
            use_temp=self.pref.scene.face==10 and measures.current(self.daily,'gpu')==('temp',)
            available=(vals.gpu_temp if use_temp else vals.gpu_load) is not None
            origin='Radeon RX 6600  ·  ADL' if direct else 'GPU via L-Connect'
            if not available:origin='Aguardando dados da GPU'
            set_text(self.fileinfo,origin,GREEN if available else SOFT)
        if not self.control.active and not self.daily.swap_paused() and lcscreen.available(hw) and not self.lcd.active() and not self.lcd.detail:
            if self.pref.scene.face in (4,6):
                message='O L-Connect repete 6 s da prévia na fan. Após 12 s, o Lumen tenta voltar ao GIF.'
            else:
                message='Teste o vídeo Órbita SL por 12 s via L-Connect. Para mostrar sua mídia, selecione Foto, GIF ou vídeo.'
        if (self.pref.scene.face in (2,7) and not cpu_as_load and not self.ryzen.busy() and self.ryzen.notice
                and vals.temp is not None and not self.control.active and not self.lcd.active() and not self.lcd.detail):
            message=self.ryzen.notice+' O L-Connect voltou a fornecer a temperatura.'
        if self.on_fan.status and not self.lcd.active() and not self.lcd.detail:message=self.on_fan.status
        if self.clip.status and (self.clip.busy() or not self.lcd.active() and self.lcd.status!='Tela suspensa'):message=self.clip.status
        if risk and not self.lcd.active() and not self.clip.busy():
            message='Somente a prévia local está disponível. Confira o giro da fan na aba Proteção antes do teste no visor.'
        live=self.daily.live
        if live.busy():message=live.status+'  ·  O Lumen escolhe a cena e o L-Connect envia ao LCD. O editor mostra a prévia.'
        if not self.daily.swap_paused() and lcscreen.pending() and not self.on_fan.busy() and not live.busy():
            message='Há um teste pendente. Confira o LCD e use Restaurar GIF com a ligação original e o L-Connect ativo.'
        if bad:message=bad
        if self.on_fan.busy():message=self.on_fan.status
        set_text(self.lcdnote,message[:167],WARM if bad or self.lcd.status=='Tela suspensa' or self.on_fan.phase=='error' else SOFT)
        lc=('Núcleo SL' if self.control.connected else 'Transferência' if self.control.native
            else 'Núcleo desconectado' if self.control.resident else 'L-Connect ativo' if hw.services
            else 'L-Connect inativo' if hw.services==False else 'Consultando serviços')
        info=f'SL   {dash(vals.rpm," RPM")}      /      CPU   {dash(vals.temp," °C")}      /      {hw.board}      /      {lc}'
        if hw.board_only:
            temp='CPU   '+dash(vals.temp,' °C')+'     /     ' if vals.temp is not None else ''
            info=temp+'4+2 registrado     /     Sem dongle     /     Confira as RPM na UEFI'
        if risk:info=risk.summary
        if self.warning=='sem dados':info='Sem telemetria recente. Confira a fan da CPU imediatamente.'
        set_text(self.info,info,BAD if risk or self.warning else SOFT)
        set_text(self.screen_status,self.lcd.status if self.lcd.active() else ('LCD USB detectado' if hw.devices[-1]==1 else 'LCD indisponível'))
        if live.playing:set_text(self.screen_status,'LCD  ·  '+live.playing.name[:16],GREEN)
        elif live.phase=='error':set_text(self.screen_status,'Revisar LCD',WARM)
        else:self.screen_status.configure(fg=SOFT)
        line=state.cooling or ('O L-Connect cuida da rotação com o cabo original. O gráfico é uma referência para o Q-Fan depois da troca.' if hw.services
                              else 'Verifique o controle na UEFI. O gráfico mostra apenas uma sugestão para o Q-Fan.')
        if not state.cooling and hw.board=='2 fios' and hw.feedback and hw.feedback.detail:
            line=hw.feedback.detail+'\n'+('O L-Connect repassa o comando da placa. O Lumen só observa.' if hw.feedback.relay
                    else 'A curva fica com o L-Connect. O Lumen só observa a rotação.')
        board_notice=False
        if not state.cooling and hw.board in ('4+2 validado','4+2 pendente'):
            if hw.board=='4+2 pendente':
                line='Teste do 4+2 pendente. Confira a rotação e a resposta ao PWM na UEFI antes de confiar na curva.'
                board_notice=True
            elif hw.xpert is not None and 0<=time.monotonic()-hw.updated<=4.:
                line=hw.xpert.advice
                board_notice=hw.xpert.caution
            else:
                line='Medições da UEFI registradas. Verifique qual curva está ativa na placa. O gráfico é a referência do Lumen.'
        if hw.warning and not state.cooling:
            line=hw.warning
            board_notice=True
        if hw.board=='Verificar cabo':
            line='O sinal do receptor difere do registro. Confira a fiação e a rotação real na UEFI antes de usar a SL.'
            board_notice=True
        if self.control.resident and not self.control.active:line='Lumen desconectado. Abra Gerir Núcleo para conferir a curva e retomar as saídas.'
        if self.control.resident and self.daily.swap_paused() and not self.control.active:
            line='Saídas do Lumen em pausa. Mantenha o dongle ligado até desligar o PC. A pausa não altera o serviço do Núcleo.'
        if risk:line=risk.advice
        if self.control.active:
            line=self.control.note or state.cooling or state.note
            if self.control.driver and self.control.driver.brief and state.cooling:
                line+='    ·    Ensaio    ·    '+str(round(self.control.driver.elapsed))+' s'
            set_text(self.compare_info,self.control.driver.overview() if self.control.connected and self.control.driver else
                     'O Windows está confirmando a pausa do serviço. As saídas permanecem desligadas.' if self.control.mode=='placa' else
                     'O Windows está transferindo o controle da SL. Aguarde a confirmação do serviço.' if self.control.transferring else
                     'O teste usa a curva da CPU com limite de tempo e retorno ao L-Connect.' if self.control.native else
                     'O Lumen usa a curva acima durante a sessão. Parar tudo também encerra a curva.')
        elif self.control.note and (hw.board=='2 fios' or self.control.mode=='placa'):
            set_text(self.compare_info,self.control.note,WARM if self.control.problem else SOFT)
        if self.warning:line=note
        set_text(self.powerstatus,line,BAD if risk or self.warning else WARM if board_notice else SOFT)
        if self.tab==3 and not only_status:self.show_relay()
        hint='Depois de receber o 4+2, registre as medições no controle térmico. A iluminação por rádio continua usando o dongle.'
        if hw.board=='2 fios':hint='Após formatar, abra Lumen · Conexões e escolha Configurar a SL. Se já usa o L-Connect, a migração assistida continua disponível.'
        if self.control.resident:hint='O Núcleo assume o giro antes do login. Gerir Núcleo permite conectar o Lumen ou voltar ao L-Connect enquanto ele estiver instalado.'
        if self.control.active:hint='A curva depende do Windows e do dongle. Um travamento total pode impedir o pedido de 100%.'
        if hw.board=='4+2 validado':hint='No controle térmico, use Após a troca para comparar o CPU_FAN na UEFI, no Windows e após a suspensão.'
        if hw.board_only:hint='Sem o dongle, a luz pelo Artemis fica na prévia. O USB do LCD é separado. Confira as RPM pelo CPU_FAN.'
        if hw.board=='4+2 validado' and self.control.installed is True and not self.control.parked:
            hint='Após verificar a curva da placa sem o dongle, pare as saídas e use Pausar Núcleo. Reconecte o rádio só depois da confirmação.'
        if hw.board=='Verificar cabo':hint='O sinal do receptor difere do cadastro. Confira a ligação e as RPM reais na UEFI.'
        if self.daily.swap_paused():
            hint=('Aguarde a parada das saídas do Lumen antes de desligar o PC.' if not self.quiet() else
                  'Com o PC desligado, troque o receptor e retire o dongle. Confira o CPU_FAN na UEFI e use Verificar 4+2.')
        set_text(self.hint,hint)
    def _visual(self,part,callback,now):
        # Erros de mídia, eventos, jogos ou rede não interrompem as outras saídas.
        # Tentar de novo com espera crescente. Nenhum trabalho em outra thread.
        state=self._retry_after.get(part)
        if state and state[0]>now:return
        try:callback()
        except Exception:
            delay=min(30.,state[1]*2 if state else 1.)
            self._retry_after[part]=(now+delay,delay)
            self.plus.notes=part+' em pausa. O Lumen tentará reconectar.'
        else:
            if state:
                self._retry_after.pop(part,None)
                if self.plus.notes.startswith(part+' em pausa.'):self.plus.notes=''
    def refresh(self):
        if self.exit_after and self.quiet():
            self.finish();return
        started=time.monotonic()
        try:
            self.control.tick()
            self.select_connection()
            self.plus.safe(self.plus.before,started)
            self.plus.life.run(started)
            # Primeiro decidir o evento. O repouso precisa estar resolvido
            # antes da seleção do LCD e do envio das cores, no mesmo ciclo.
            self.plus.safe(self.plus.update_rest,started)
            self._visual('Perfis e mídia',self.daily.tick,started)
            if self.finished:return
            self.plus.safe(self.plus.tick,started)
            self._visual('Dados do jogo',self.game_meter.tick,started)
            visible=self.root.state()=='normal' and not self.lcd.sleep_mode
            if visible and self.curve_editor is not None:self.curve_editor.refresh(started)
            self.observe.background=not visible
            self.lcd.hidden=not visible
            if visible and self.history_panel is not None and self.history_panel.open and not self.daily.open:
                self.history_panel.render()
            if self.showing and not visible:
                self.surface.release()
                self.last_canvas=None
            self.showing=visible
            aligning=self.orientation_panel is not None
            self.renderer.pause(bool((not visible or self.daily.open or aligning) and not
                                (self.clip.busy() or (self.lcd.active() and not self.lcd.owns_video() and not self.lcd.sleep_mode) or self.on_fan.busy()
                                 or self.daily.direct.warming or self.control.warming or self.daily.pending_start)))
            if visible and not self.daily.open and not aligning:
                current=self.out.state
                if (self.view==2 and not self.large and self.out.mode==0
                        and current.phase=='running' and current.animation
                        and not self.exit_after and started-self.last_header<.15):
                    # Só a imagem acompanha o efeito. Consultas de arquivos,
                    # controles e rótulos ficam no ritmo do painel.
                    im,_,seq,bad=self.renderer.snapshot
                    self.draw_frame(current.animation.frame(started),im,seq,bad)
                elif (self.view==3 and not self.large and not self.exit_after
                      and started-self.last_header<.13):
                    # A entrada já está na memória do Lumen. Só a imagem acompanha
                    # o movimento. Os textos e a conexão mantêm o ritmo anterior.
                    f,_,_=self.src.status()
                    im,_,seq,bad=self.renderer.snapshot
                    self.draw_frame(self.rows(self.mapped(f)),im,seq,bad)
                else:
                    self.paint()
                    self.refresh_actions()
                    self.last_header=started
            elif visible and started-self.last_header>.55:
                if aligning and not self.daily.open:self.orientation_panel.refresh()
                self.paint(only_status=True)
                self.refresh_actions()
                self.last_header=started
            elif not visible and self.stopping and not self.out.busy():
                self.stopping=False
                self.actions_key=None
            self.out.mark()
            self.ryzen.mark()
        finally:
            if not self.finished:
                visible=self.root.state()=='normal' and not self.lcd.sleep_mode
                if not visible or (self.orientation_panel is not None and not self.daily.open):delay=260
                elif self.daily.open:delay=66
                else:
                    moving=not self.large and ((self.view==2 and self.out.state.animation)
                                or (self.view==3 and started-self.last_preview_change<.55))
                    # A prévia acompanha o quadro mais recente. Evita desenhar
                    # a mesma cena trinta vezes por segundo com a janela parada.
                    budget=27 if moving else 66 if started-self.last_preview_change<.55 else 138
                    delay=max(8,budget-round((time.monotonic()-started)*1000))
                self.after_id=self.root.after(delay,self.refresh)

def run(background=False,*,login=False,manual=False,gallery=False,novelties=False,thermal=False,transfer=False,languages=False,festivals=False):
    from .locking import singleton
    if desktop.raise_open():return
    with singleton('SL_Studio_SL40_JMR_v1','O Lumen já está aberto.'):
        root=tk.Tk()
        root.withdraw()
        app=App(root,background=background)
        hidden=background or login and app.plus.g['start_tray'] or manual and app.plus.g['manual_tray']
        app.daily.background=bool(hidden)
        if hidden:
            root.after(7000,lambda:app.plus.reopen() if not app.daily.tray.ready and not app.finished else None)
        elif festivals:app.plus.open('festas')
        elif languages:app.plus.open('ajustes')
        elif transfer:app.plus.open('backup')
        elif thermal:app.plus.open('termico')
        elif novelties:app.plus.open('galeria','@novidades')
        elif gallery:app.plus.open('galeria')
        else:app.plus.reopen()
        root.mainloop()
