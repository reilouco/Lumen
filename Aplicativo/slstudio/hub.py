"""Janela principal. O painel técnico continua acessível sem duplicar controladores."""
from .widgets import *
from .pages_daily import DailyPages
from .pages_light import LightPages
from .pages_editor import EditorPages
from .pages_film import FilmPages
from .pages_tools import ToolPages
from .pages_termico import ThermalPages
from .pages_resgate import RescuePages
from .pages_music import MusicPages
from .pages_vida import LifePages
from .pages_home import HomePages
from .pages_cabinet import CabinetPages
from .pages_settings import SettingsPages
from .pages_luna import LunaPages
from .pages_sound import SoundPages
from .pages_festas import FestivalPages
from .pages_casa import HomeAssistantPages
from .pages_partida import BootPages
from .pages_teclado import KeyboardPages
from .pages_teclas_luz import KeyboardLights
from .pages_teclas_macros import KeyboardMacros
from .pages_teclas_usb import KeyboardUsb
from .pages_teclas_avisos import KeyboardAlerts

from . import CREDIT

MENU=(
    ('',(('hoje','Início'),)),
    ('IMAGEM E LUZ',(('galeria','Galeria do LCD'),('leds','Editor de LEDs'),('teclado','Teclado'),('perfis','Perfis do Artemis'))),
    ('PERSONALIZAR',(('criar','Criar no LCD'),('musica','Música e Spotify'),('ambilight','Ambilight'),('luna','Mascote'))),
    ('PROGRAMAÇÃO',(('aplicativos','Por aplicativo'),('repouso','Rotinas'),('festas','Festas e datas'),('eventos','Eventos'))),
    ('',(('sistema','Sistema'),('ajustes','Configurações'))))
PAGES={
    'teclado':('Teclado','Acompanhe as 104 teclas do K580PRO e escolha quando mudar de cena.'),
    'teclas_luz':('Iluminação do teclado','Pinte teclas individuais ou combine efeitos com cores fixas. A prévia fica nesta janela.'),
    'teclas_auto':('Jogos e perfis','Vincule o teclado a um perfil do Artemis ou abra as regras por aplicativo.'),
    'aplicativos':('Por aplicativo','Escolha o que muda enquanto um jogo ou programa estiver em primeiro plano.'),
    'teclas_sync':('Efeitos compartilhados','Escolha quais luzes do gabinete se estendem ao teclado.'),
    'teclas_funcoes':('Funções das teclas','Prepare alterações por camada e confira a lista antes de gravar no teclado.'),
    'teclas_macros':('Macros','Grave e edite sequências de teclado e mouse. A execução depende de um atalho autorizado.'),
    'teclas_atalhos':('Atalhos de macro','Use combinações de teclas ou associe os botões G às macros do Lumen.'),
    'teclas_avisos':('Notificações do teclado','Use animações breves para acompanhar mudanças sem perder a cena atual.'),
    'teclas_usb':('Memória do teclado','Leia e ajuste as preferências que o K580PRO guarda mesmo com o Lumen fechado.'),
    'hoje':('Início','Veja o que está em uso no gabinete.'),
    'galeria':('Galeria do LCD','Escolha uma cena, confira o destino e aplique. A prévia fica nesta janela.'),
    'perfis':('Perfis do Artemis','Consulte a cena e a iluminação de cada perfil. Selecionar uma linha não ativa o perfil.'),
    'leds':('Editor de LEDs','Abra um efeito salvo ou crie o seu no mapa. O LCD mantém a cena atual.'),
    'spotify':('Spotify','Personalize a capa, as informações da faixa e as reações à reprodução.'),
    'musica':('Música e Spotify','Barras independentes para a fan, as memórias e a fita, mesmo em volume baixo.'),
    'cores':('Cores da música','Combine os LEDs com o LCD ou escolha uma paleta para cada um.'),
    'visual':('Música no LCD','Escolha o visual e salve versões para usar nos seus perfis.'),
    'ambilight':('Ambilight','Calibre os quatro filetes da fan. A fita e as memórias mantêm o mapa do Artemis.'),
    'ambield':('LCD no Ambilight','Ajuste a borda do LCD e as paisagens que reagem às cores da fan.'),
    'gabinete':('Gabinete e máscaras','Vista pelo vidro. Os números indicam a ordem lógica no Artemis.'),
    'luna':('Mascote','Escolha o nome e o visual do seu companheiro. Experimente cada skin na prévia.'),
    'criatura':('Personalidade do mascote','Ajuste o comportamento, os acessórios e os horários de descanso.'),
    'festas':('Festas e datas','Combine o LCD com os LEDs do gabinete. Agende a festa ou experimente agora.'),
    'eventos':('Eventos','Faça o LCD e as luzes reagirem a um jogo, horário ou momento especial.'),
    'listas':('Sequências','Reúna cenas e defina por quanto tempo cada uma fica no visor.'),
    'criar':('Criar no LCD','Monte uma sequência, edite o visual ou prepare uma animação.'),
    'camadas':('Compositor do LCD','Arraste os elementos da prévia para ajustar a posição. O traço marca a margem.'),
    'estilos':('Cores e tipografia','Salve um conjunto visual e reutilize-o em várias cenas.'),
    'iris':('Sharingan','Escolha as formas e prepare uma animação contínua.'),
    'video':('Emenda de vídeo','Acerte o começo e o fim de uma cópia da biblioteca. O original é preservado.'),
    'jogo':('Jogo e avisos','Acompanhe a fluidez, os picos e as leituras que importam para você.'),
    'termico':('Alerta térmico','Defina quando as luzes e o visor devem avisar que a CPU ou a GPU atingiu seu limite.'),
    'sistema':('Sistema','Confira a conexão dos dispositivos e acesse os controles avançados.'),
    'controles':('Controles rápidos','Navegue pela sequência e ajuste o brilho da sessão.'),
    'diagnostico':('Desempenho e conexão','Consumo medido durante a visita. Os dados ficam só nesta sessão.'),
    'ajustes':('Configurações','Defina como o Lumen inicia, se comporta e retoma suas escolhas.'),
    'inicio_lcd':('Tela de inicialização','Escolha a imagem que aparece ao ligar o PC, antes de o Lumen assumir o LCD.'),
    'casa':('Home Assistant','Conecte este PC ao MQTT e controle os perfis do Artemis e as cenas do LCD.'),
    'repouso':('Repouso programado','Apague as luzes por horário, inatividade, bloqueio ou suspensão do monitor.'),
    'rotina':('Rotina e atalhos','Dia, noite, economia de energia e acesso pela bandeja.'),
    'recuperacao':('Recuperação','Confira as cópias automáticas, recupere uma versão ou repare o aplicativo.'),
    'backup':('Exportar e importar','Transfira ajustes, perfis, modelos de LCD e o progresso do mascote em um único arquivo .slpack.')}
GROUPS=(
    (('teclado','Visão geral'),('teclas_luz','Iluminação'),('teclas_auto','Jogos e perfis'),('teclas_sync','Integrações'),
     ('teclas_funcoes','Funções'),('teclas_macros','Macros'),('teclas_atalhos','Atalhos'),('teclas_avisos','Avisos'),('teclas_usb','Memória')),
    (('musica','Barras nos LEDs'),('cores','Cores'),('visual','Visual do LCD'),('spotify','Spotify')),
    (('ambilight','Fan'),('gabinete','Máscaras'),('ambield','Borda e tela cheia')),
    (('luna','Aparência'),('criatura','Personalidade e conquistas')),
    (('criar','Ferramentas'),('listas','Sequências'),('camadas','Camadas'),('estilos','Estilos'),('iris','Sharingan'),('video','Emenda de vídeo')),
    (('repouso','Repouso programado'),('rotina','Brilho e atalhos')),
    (('sistema','Dispositivos'),('controles','Controles rápidos'),('termico','Alerta térmico'),('jogo','Jogo e avisos'),('diagnostico','Diagnóstico')),
    (('ajustes','Preferências'),('inicio_lcd','Boot do LCD'),('casa','Home Assistant'),('recuperacao','Recuperação'),('backup','Exportar e importar')))
INDEX={i:g for g in GROUPS for i,_ in g}
class Hub(KeyboardPages,KeyboardLights,KeyboardMacros,KeyboardUsb,KeyboardAlerts,BootPages,HomeAssistantPages,FestivalPages,HomePages,CabinetPages,SoundPages,LunaPages,SettingsPages,DailyPages,LightPages,EditorPages,FilmPages,ToolPages,ThermalPages,RescuePages,MusicPages,LifePages,Controls):
    def create(self):
        w=self.top=tk.Toplevel(self.a.root)
        w.withdraw()
        if not self.s.enabled:w.attributes('-alpha',0)
        q=self.q
        w.title('Lumen')
        w.configure(bg=BG)
        w.protocol('WM_DELETE_WINDOW',self.window_close)
        w.bind('<Escape>',self.escape)
        w.bind('<Control-k>',lambda _:self.search())
        w.bind('<Control-b>',lambda _:self.open('galeria'))
        w.bind('<Control-comma>',lambda _:self.open('ajustes'))
        w.bind('<F1>',lambda _:self.a.help())
        w.bind('<MouseWheel>',self.wheel)
        self._geometry()
        self.history=[]
        self.dropdown=None
        self.last_key=None
        self.page='';self.nav={};self.nav_icons={}
        side=self.side=self.frame(w,color=ui.SIDE)
        side.configure(width=q(209));side.pack(side='left',fill='y')
        side.pack_propagate(False)
        brand=self.frame(side);brand.pack(fill='x',padx=q(20),pady=(q(21),q(14)))
        self.symbol=ImageTk.PhotoImage(ui.mark(q(40)),master=w)
        tk.Label(brand,image=self.symbol,bg=ui.SIDE,bd=0).pack(side='left')
        tk.Label(brand,text='Lumen',font=('Segoe UI Variable Display Semib',-q(25)),bg=ui.SIDE,fg=TEXT,bd=0).pack(side='left',padx=q(10))
        bottom=self.frame(side)
        bottom.pack(side='bottom',fill='x',pady=(0,q(10)))
        self.line(bottom,6,9)
        self.label(bottom,CREDIT,13,VIOLET,True,anchor='center',bottom=0)
        for group,items in MENU:
            p=bottom if items[0][0]=='sistema' else side
            if group:
                label=tk.Label(p,text=group,font=self.font(11,True),fg=FAINT,bg=ui.SIDE,anchor='w',bd=0)
                label.pack(fill='x',padx=q(23),pady=(q(10),q(3)))
            for code,title in items:
                cv=tk.Canvas(p,height=q(41),bd=0,highlightthickness=0,bg=ui.SIDE,cursor='hand2',takefocus=True)
                if p is bottom:cv.pack(before=bottom.winfo_children()[0],fill='x',padx=q(11))
                else:cv.pack(fill='x',padx=q(11))
                cv.hot=False;cv.title=title
                self.nav[code]=cv
                for event in ('<Button-1>','<Return>','<space>'):
                    cv.bind(event,lambda e,c=code:self.open(c))
                for event,v in (('<Enter>',True),('<Leave>',False),('<FocusIn>',True),('<FocusOut>',False)):
                    cv.bind(event,lambda e,c=code,k=v:self._nav(c,k))
                cv.bind('<Configure>',lambda e,c=code:self._nav(c))
        self.selected='hoje'
        def compact(e):
            rows=len(self.nav)
            h=max(q(25),min(q(45),(e.height-q(216))//rows))
            if int(self.nav['hoje'].cget('height'))!=h:
                for c in self.nav.values():c.configure(height=h)
        side.bind('<Configure>',compact)
        tk.Frame(w,width=1,bg='#23273a').pack(side='left',fill='y')
        main=self.frame(w);main.pack(fill='both',expand=True)
        foot=self.frame(main,color='#111521');foot.pack(fill='x',side='bottom')
        self.cancel_btn=tk.Button(foot,text='Cancelar',fg=TEXT,bg=ENTRY,bd=0,command=self.cancel,font=self.font(13))
        self.status=tk.Label(foot,fg=SOFT,bg=titled(foot),bd=0,height=2,anchor='w',font=self.font(13))
        self.status.pack(fill='x',padx=q(24),pady=q(2))
        top=self.frame(main);top.pack(fill='x',padx=q(24),pady=(q(19),q(15)))
        self.btn(top,'Guia',self.a.help,side='right',size=13,icon='ajuda')
        self.btn(top,'Buscar   Ctrl K',self.search,side='right',size=13,icon='buscar')
        self.back_btn=self.btn(top,'‹   Voltar',self.escape,side='right',size=13)
        self.head=self.label(top,'',27,TEXT,True,bottom=3)
        self.subhead=self.label(top,'',14,SOFT,bottom=0,wrap=700)
        cv=self.canvas_area=tk.Canvas(main,bd=0,bg=BG,highlightthickness=0,yscrollincrement=q(16))
        style=ttk.Style(w)
        style.configure('Lumen.Vertical.TScrollbar',background=EDGE,arrowcolor=FAINT,troughcolor=BG,
                        bordercolor=BG,lightcolor=EDGE,darkcolor=EDGE,arrowsize=q(10),borderwidth=0)
        style.map('Lumen.Vertical.TScrollbar',background=[('active',FAINT)])
        bar=ttk.Scrollbar(main,orient='vertical',command=cv.yview,style='Lumen.Vertical.TScrollbar')
        bar.pack(side='right',fill='y')
        cv.configure(yscrollcommand=bar.set)
        cv.pack(fill='both',expand=True)
        body=self.surface=self.frame(cv);wid=cv.create_window(0,0,anchor='nw',window=body)
        def size(_=None):
            if cv.winfo_exists():
                cv.itemconfigure(wid,width=cv.winfo_width())
                h=max(body.winfo_reqheight()+q(8),cv.winfo_height())
                cv.configure(scrollregion=(0,0,cv.winfo_width(),h))
        cv.bind('<Configure>',size)
        body.bind('<Configure>',size)
        w.bind('<Unmap>',self.minimized,add='+')
        w.bind('<FocusIn>',self.focus_visible,add='+')
    def _nav(self,k,hot=None):
        cv=self.nav[k];q=self.q
        if hot is not None:cv.hot=hot
        w,h=cv.winfo_width(),cv.winfo_height()
        if w<10:return
        sel=k==self.selected
        fg='#d7cbff' if sel else TEXT if cv.hot else SOFT
        bg=ui.SELECT if sel else PANE if cv.hot else ui.SIDE
        cv.delete('all')
        ui.rounded(cv,1,1,w-1,h-1,q(10),bg)
        if (k,fg) not in self.nav_icons:self.nav_icons[k,fg]=ui.picture(cv,k,fg,q(19))
        cv.create_image(q(23),h/2,image=self.nav_icons[k,fg])
        cv.create_text(q(43),h/2,anchor='w',font=self.font(14,sel),fill=fg,text=cv.title)
        if sel:cv.create_oval(w-q(16),h/2-q(3),w-q(10),h/2+q(3),fill=VIOLET,outline='')
    def _geometry(self):
        w=self.top;q=self.q
        mx,my=w.winfo_screenwidth()-36,w.winfo_screenheight()-84
        low=(min(mx,q(1108)),min(my,q(716)))
        width,height=min(mx,q(1240)),min(my,q(842))
        self.normal_size=(width,height);self.zoom=False
        if self.s.enabled and self.general['remember_size']:
            try:
                from . import arquivo as ar
                path=self.c.root/'janela-lumen.json'
                if path.resolve()==path:
                    doc=ar.auxiliary(path.parent,ar.WINDOW)
                    width=max(low[0],min(mx,int(doc['w'])))
                    height=max(low[1],min(my,int(doc['h'])))
                    self.zoom=doc['max'] is True
            except Exception:pass
        x,y=max(0,(w.winfo_screenwidth()-width)//2),max(0,(w.winfo_screenheight()-height)//2-18)
        if not self.s.enabled:x=y=4400
        w.geometry(f'{width}x{height}+{x}+{y}');w.minsize(*low)
        self.normal_size=(width,height)
        def changed(e):
            if e.widget!=w or e.width<low[0]:return
            if w.state()=='normal':self.normal_size=(e.width,e.height);self.zoom=False
            elif w.state()=='zoomed':self.zoom=True
        w.bind('<Configure>',changed)
    def remember(self):
        if self.s.enabled and self.general['remember_size'] and self.top:
            try:
                from . import arquivo as ar
                path=self.c.root/'janela-lumen.json'
                if path.resolve()==path and path.parent.is_dir():
                    ar.save_aux(path.parent,ar.WINDOW,dict(w=self.normal_size[0],h=self.normal_size[1],max=self.zoom))
            except (OSError,ValueError):pass
    def window_close(self):
        if self.job:return self.say('Conclua ou cancele a operação na barra inferior.',WARM)
        self.remember()
        self.s.close_window()
    def minimized(self,event):
        if event.widget is not self.top:return
        self.preview_audio=False
        self.s.mix.cancel()
        if not self.closed and self.c.tray and self.d.tray.ready:
            self.top.after_idle(lambda:self.top.withdraw() if not self.closed and self.top.state()=='iconic' else None)
    def wheel(self,e):
        if not isinstance(e.widget,(tk.Listbox,tk.Text,ttk.Treeview)) and e.delta:
            self.canvas_area.yview_scroll(-int(math.copysign(max(1,abs(e.delta)//40),e.delta)),'units')
            return 'break'
    def focus_visible(self,event):
        widget=event.widget
        if not str(widget).startswith(str(self.surface)+'.'):return
        cv=self.canvas_area
        y=widget.winfo_rooty()-cv.winfo_rooty()
        h=widget.winfo_height()
        if h>cv.winfo_height():return
        if y<0 or y+h>cv.winfo_height():
            off=y-12 if y<0 else y+h-cv.winfo_height()+14
            cv.yview_scroll(int(math.copysign(math.ceil(abs(off)/self.q(16)),off)),'units')
    def escape(self,e=None):
        if self.dropdown and self.dropdown.winfo_exists():self.dropdown.destroy();return 'break'
        if self.page=='galeria' and self.gallery_state.get('cancel'):
            self.call(self.gallery_state['cancel']);return 'break'
        if self.page=='galeria' and self.gallery_state.get('group'):
            self.call(self.gallery_state['back']);return 'break'
        if self.page!='hoje':
            if self.history:
                page,k=self.history.pop()
                self.open(page,k,back=True)
            else:self.open('hoje',back=True)
            return 'break'
        if self.d.tray.ready:self.top.withdraw()
        else:self.top.iconify()
    def search(self):
        if self.dropdown and self.dropdown.winfo_exists():self.dropdown.lift();return
        from .shelf import plain
        q=self.q
        dlg=self.dropdown=tk.Toplevel(self.top)
        if not self.s.enabled:dlg.attributes('-alpha',0)
        dlg.configure(bg=CARD);dlg.title('Buscar no Lumen')
        dlg.transient(self.top)
        dlg.geometry(f'{q(520)}x{q(426)}+{max(0,self.top.winfo_rootx()+(self.top.winfo_width()-q(520))//2)}+{max(0,self.top.winfo_rooty()+q(90))}')
        p=self.frame(dlg,pad=18);p.pack(fill='both',expand=True)
        self.label(p,'Encontrar recurso ou cena',19,TEXT,True,bottom=10)
        value=self.entry(p,'')
        listing=self.listbox(p,12)
        # A busca começa na mesma ordem da barra lateral. As páginas de
        # detalhe e atalhos vêm abaixo, sem duplicar o destino principal.
        order=list(dict.fromkeys([code for _,group in MENU for code,_ in group]+list(PAGES)))
        items=[(PAGES[k][0]+'   ·   '+PAGES[k][1],k,None) for k in order]
        apps=set(self.conf.get('applications',{}))|set(self.conf.get('keyboard',{}).get('apps',{}))
        items.extend((idioma.join(idioma.verbatim(name),'   ·   ','Por aplicativo'),'aplicativos',name)
                     for name in sorted(apps))
        items.extend([('FPS no Ambilight   ·   LCD e dados','ambield','fluidez'),
                      ('Escolha de idioma · Português, inglês e francês','ajustes',None),
                      ('Apagar LEDs e LCD de madrugada · mouse, teclado e inatividade','repouso',None),
                      ('Importar GIFs, imagens e vídeos','galeria','+'),('Inicialização do Windows e bandeja','ajustes',None),
                      ('Efeitos salvos   ·   Perfis de luz','leds',None),('Exportar para o Artemis','leds',None),('Spotify   ·   Capa da música','spotify',None),
                      ('Brilho temporário','controles',None),('Mudar cena por perfil','perfis',None),('Boot do LCD','inicio_lcd',None),
                      ('Jogo por .exe   ·   LCD, LEDs e teclado','aplicativos',None),
                      ('Exceção por aplicativo','perfis','@extras'),('Horário de repouso','repouso',None),
                      ('Luna, Eclipse e nome personalizado   ·   Mascote','luna',None),
                      ('Paleta, espectro e cores da capa   ·   Música','cores',None),
                      ('Curva e velocidade da fan','sistema',None),('Jogos   ·   FPS e alertas','jogo',None),
                      ('Transferir para outro PC   ·   Exportar, importar, nível e XP','backup',None),
                      ('Alerta térmico   ·   Temperatura da CPU e GPU nos LEDs e LCD','termico',None)])
        items.extend((idioma.join(idioma.verbatim(name),'   ·   ','Editor de LEDs'),'leds',name)
                     for name in self.conf['lumen']['book'])
        items.extend((idioma.join(idioma.verbatim(p.name),'   ·   ','Perfis do Artemis'),'perfis',p.id)
                     for p in self.d.watch.state.items)
        items.extend((idioma.join(idioma.verbatim(name),'   ·   ','Sequências'),'listas',name)
                     for name in self.conf['lists'])
        # Primeiro os comandos, depois os acessos específicos. Para as festas,
        # o agendamento e a cena avulsa precisam indicar destinos distintos.
        from . import festas
        items.extend((idioma.join(v.title,'   ·   ','Festas e datas'),'festas',k)
                     for k,v in festas.DAYS.items())
        items.extend((idioma.join(card.caption,'   ·   ','Galeria do LCD' if card.id in festas.DAYS else card.category),
                      'galeria',card.id) for card in self.c.cards.values())
        results=[]
        def update(*_):
            listing.delete(0,'end');results.clear()
            query=plain(value.get()).split();seen=set()
            for title,section,k in items:
                if (section,k) in seen:continue
                if all(t in plain(title)+' '+plain(idioma.tr(title)) for t in query):
                    seen.add((section,k));listing.insert('end',idioma.join('  ',crop(title,61)));results.append((section,k))
            if results:listing.selection_set(0)
        def select(e=None):
            idx=listing.curselection()
            if idx:
                dlg.destroy()
                section,k=results[idx[0]]
                extra=section=='galeria' and k=='+'
                self.open(section,None if extra else k)
                if extra:self.call(self._import_media)
        value.trace_add('write',update);update()
        listing.bind('<Double-Button-1>',select);dlg.bind('<Return>',select)
        value.widget.bind('<Down>',lambda _:listing.focus_set())
        dlg.bind('<Escape>',lambda _:dlg.destroy())
        value.widget.focus_set();dlg.grab_set()
    def open(self,section='hoje',key=None,*,back=False):
        if not self.top:self.create()
        if self.s.enabled:self.a.root.withdraw()
        if self.top.state() not in ('normal','zoomed'):
            self.top.deiconify()
            if self.zoom:self.top.state('zoomed')
        if self.s.enabled:self.top.lift();self.top.focus_set()
        if self.job:return self.say('Aguarde a conclusão ou cancele a operação na barra inferior.',WARM)
        if getattr(self,'picker',None) and self.picker.winfo_exists():
            self.picker.lift();return
        # Permalinks anteriores apontam para o único editor de cada recurso.
        if section=='meus':
            section='leds'
            if key is None:
                cfg=self.conf['lumen']
                key=cfg['pin'] or next(iter(cfg['book']),None)
        if section.startswith('@'):key=section[1:];section='eventos'
        if section=='eventos':
            code=key[0] if isinstance(key,tuple) else key
            if code in ('spotify','criatura','paisagem'):
                section='ambield' if code=='paisagem' else code
                key=key[1] if isinstance(key,tuple) else None
        if section not in PAGES:section='hoje'
        if not back and self.page and (self.page!=section or self.last_key!=key):
            self.history=(self.history+[(self.page,self.last_key)])[-16:]
        if section=='hoje':self.history.clear()
        self.release()
        if self.d.open:self.d.page.hide()
        for w in self.surface.winfo_children():w.destroy()
        self.page=section;self.last_key=key
        self.last_error=''
        self.body=self.frame(self.surface);self.body.pack(fill='both',expand=True,padx=(self.q(24),self.q(16)))
        self.canvas_area.yview_moveto(0)
        group=INDEX.get(section)
        self.selected=group[0][0] if group else section
        name,sub=PAGES[section]
        if section=='luna':name=idioma.join('Mascote   ·   ',crop(idioma.verbatim(self.life_settings['nickname']),22))
        set_text(self.head,name);set_text(self.subhead,sub)
        for k in self.nav:self._nav(k)
        if section=='hoje':self.back_btn.pack_forget()
        elif not self.back_btn.winfo_manager():self.back_btn.pack(side='right',before=self.head,padx=(0,self.q(7)),pady=self.q(4))
        if group and section!='criar':
            row=self.row(self.body,bottom=11)
            tabs=[self.btn(row,t,lambda v=k:self.open(v),k==section,side='left',size=13,compact=True,pady=0)
                  for k,t in group]
            if len(group)>=4:
                # Sete atalhos podem exceder a largura da janela em francês.
                widths=[int(tab.cget('width'))+self.q(7) for tab in tabs]
                def fit_tabs(event):
                    start=0
                    line=0
                    for i,(tab,width) in enumerate(zip(tabs,widths)):
                        if start and start+width-self.q(7)>event.width:line+=1;start=0
                        tab.place(x=start,y=line*self.q(35))
                        start+=width
                    row.configure(height=self.q(30+line*35))
                for tab in tabs:tab.pack_forget()
                row.configure(height=self.q(30))
                row.bind('<Configure>',fit_tabs)
        self.say(self.s.notes or idioma.verbatim('Lumen   /   '+idioma.tr(name)+'       ·       '+idioma.tr('Ctrl + K para buscar')),SOFT)
        self.call(getattr(self,'page_'+section),key)
        if section=='hoje' and self.c.archive.notes and not self.last_error:
            self.say('Confira a recuperação dos arquivos em Configurações  ›  Recuperação.',WARM)
    def hide(self):
        if self.job:return self.say('Conclua ou cancele a operação antes de fechar.',WARM)
        self.release()
        for dlg in (getattr(self,'picker',None),getattr(self,'dropdown',None)):
            if dlg and dlg.winfo_exists():dlg.destroy()
        if self.top:
            self.remember()
            self.top.withdraw()
            for w in self.surface.winfo_children():w.destroy()
        self.page=''
    def close(self):
        if self.closed:return
        self.closed=True
        if self.job:
            self.job[0].set()
            if self.drop_job:self.drop_job()
        if self.poll_id:self.top.after_cancel(self.poll_id)
        self.release()
        if self.top:self.remember();self.top.destroy()
