"""Teclado · perfis locais e regras do K580PRO."""
from __future__ import annotations
from .widgets import *
from . import vata_cenas as sc,vata_eventos as ev,vata_arquivo as files
from .vata_mapa import INDEX,GROUPS,KEYS,ZERO
from .vata_painel import Board

AUTO='Automático'
def unique_name(d,title):
    title=clean(title)[:42].strip() or 'Nova cena'
    if title not in d:return title
    for i in range(2,1000):
        name=title[:37].rstrip()+' '+str(i)
        if name not in d:return name
    raise ValueError('Escolha outro nome.')

class KeyboardPages:
    @property
    def kb(self):return self.s.keyboard
    def kb_copy(self):
        val=self.conf.get('keyboard')
        if val:return deepcopy(val)
        return sc.fresh(self.kb.snapshot.grid if self.kb.snapshot else None)
    def kb_save(self,cfg,note='Ajustes do teclado salvos.'):
        sc.validate(cfg)
        # Começar pela versão atual do restante do Studio, inclusive se o
        # usuário trocou de cena pelo Home Assistant enquanto a página estava aberta.
        doc=dict(self.conf,keyboard=deepcopy(cfg))
        self.commit(doc,refresh=False,msg=note)
    def kb_option(self,parent,group,title):
        cfg=self.kb_copy()
        initial=cfg['overrides'].get(group+'/'+title,-1)
        default='Herdar do grupo · incluído' if cfg['scope'][group] else 'Herdar do grupo · desligado'
        return self.choose(parent,'Iluminação do teclado',[(-1,default),(True,'Incluir o teclado'),(False,'Ignorar no teclado')],initial)
    def kb_include(self,doc,group,title,setting):
        if setting==-1 and 'keyboard' not in doc:return
        cfg=deepcopy(doc['keyboard']) if doc.get('keyboard') else self.kb_copy()
        tag=group+'/'+title
        if setting==-1:cfg['overrides'].pop(tag,None)
        else:cfg['overrides'][tag]=setting
        doc['keyboard']=sc.validate(cfg)
    def kb_set(self,**values):
        cfg=self.kb_copy();cfg.update(values);self.kb_save(cfg)
    def kb_need(self):
        if not self.kb.attached or not self.kb.snapshot:raise ValueError('Ative o controle e conecte o K580PRO por USB ou 2,4 GHz.')
        if self.kb.busy:raise ValueError('Aguarde a leitura ou gravação em andamento.')
        return self.kb.snapshot
    def kb_manual(self,name):
        self.kb.cancel();self.kb_set(pin=name)
        self.say('Perfil fixo até voltar ao automático.' if name else 'Seleção automática retomada.')
    def kb_monitor(self,p):
        lab=self.hint(p,'',850,bottom=3)
        seen=[None]
        def update():
            k=self.kb
            status=k.profile_error or k.status
            text=('Gravando ou conferindo…' if k.busy else (k.outcome[1] if k.outcome and not k.sleeping else status))
            if seen[0]!=text:
                seen[0]=text
                set_text(lab,text,GREEN if k.attached and (not k.outcome or k.outcome[0] or k.sleeping) else WARM)
        self.every(400,update)
        return lab
    def kb_write(self,title,request):
        k=self.kb
        if not any(a!=b for _,a,b in request.changes):
            self.say('O teclado já usa esses valores.');return
        lighting=k.profiles and any((part=='colors' and a!=b) or
                  (part=='settings' and (a[9:12]!=b[9:12] or a[94:96]!=b[94:96]))
                  for part,a,b in request.changes)
        if lighting:title+='\n\nA gravação manual vai desativar a troca de mapas na memória em 2,4 GHz.'
        if not self.yes(title+'\n\nA alteração permanece no teclado. Salvo uma cópia antes e confiro a leitura depois. Mantenha o teclado ligado e não troque de conexão.'):return
        if lighting:k.set_profiles(False)
        k.submit(request)
        self.say('Aguarde a confirmação do teclado.',WARM)
    def page_teclado(self,key):
        cfg=self.kb_copy();k=self.kb
        p=self.panel(self.body,pad=14)
        a,b=self.split(p,(4,3))
        status=self.label(a,'K580PRO VATA',18,TEXT,True,bottom=1)
        scene=self.label(a,'',13,GREEN,True,wrap=440,bottom=6)
        art=self.label(b,'',13,SOFT,True,anchor='e',bottom=1)
        pace=self.label(b,'ANSI US   ·   104 LEDs',12,FAINT,anchor='e')
        info=self.label(p,'',12,SOFT,wrap=920,bottom=1)
        def pick(name,*_):
            self.open('teclas_luz',(k.title if k.title in cfg['scenes'] else cfg['normal'],name))
        board=Board(self,p,pick=pick)
        def show():
            state=k.snapshot
            raw=k.latest or (state.grid if state and state.settings[10]==21 else None)
            if raw is None:raw=sc.rendered(cfg['scenes'][cfg['normal']],time.monotonic()) or ZERO
            board.paint(raw)
            set_text(scene,idioma.join(idioma.verbatim(k.title) if k.title in cfg['scenes'] else k.title,'   /   ',k.why) if k.enabled and k.title else 'Prévia local',GREEN if k.attached else WARM)
            set_text(art,('●  Artemis conectado' if k.art_ready else '○  Aguardando o Artemis'),GREEN if k.art_ready else FAINT)
            link=('2,4 GHz' if k.wireless else 'USB') if k.attached else 'K580PRO'
            desc=link+'   /   104 LEDs   ·   '+(f'{k.fps:.0f} fps' if k.fps>1 else 'ANSI US')
            set_text(pace,desc)
            note=k.rate_note or (k.status if k.attached else k.status+'   ·   Prévia da cena normal')
            if k.alerts.notice and not k.sleeping:note=ev.EVENTS[k.alerts.notice.name]
            set_text(info,note,SOFT if k.attached and not k.profile_error else WARM)
        self.every(95,show)
        a,b,c=self.split(p,(4,2,2),gap=8)
        pin=self.choose(a,'',[('',AUTO)]+personal(cfg['scenes']),cfg['pin'])
        self.btn(b,'Usar agora',lambda:self.kb_manual(pin.get()),True,compact=True,pady=0)
        def resume():
            pin.put('');self.kb_manual('')
        self.btn(c,'Automático',resume,compact=True,pady=0)
        x,y=self.columns()
        p=self.panel(x,'Troca automática','PERFIS')
        values=personal(cfg['scenes'])
        base=self.choose(p,'Uso normal',values,cfg['normal'])
        full=self.choose(p,'Jogo ou tela cheia',[('','Continuar nas outras regras')]+values,cfg['full'])
        music=self.choose(p,'Spotify tocando',[('','Sem troca')]+values,cfg['music'])
        def apply_auto():
            k.cancel();pin.put('')
            self.kb_set(normal=base.get(),full=full.get(),music=music.get(),pin='')
            self.say('Automático ativo. Aplicativos e vínculos do Artemis têm prioridade.')
        self.btn(p,'Salvar e usar automático',apply_auto,True)
        self.btn(p,'Vincular jogos e perfis',lambda:self.open('teclas_auto'),compact=True)
        p=self.panel(y,'Conexão e desempenho','USB   /   2,4 GHz')
        def enabled():
            self.kb_set(enabled=check.get())
        check=self.check(p,'Controlar o teclado pelo Lumen',cfg['enabled'],enabled)
        self.hint(p,'O cabo tem prioridade. Ao desconectá-lo, selecione 2,4 GHz no teclado. Mantenha o utilitário da Redragon fechado.')
        fps=self.choose(p,'Alvo para animações',[(i,f'{i} fps') for i in sc.FPS],cfg['rate'],lambda:self.kb_set(rate=fps.get()))
        self.hint(p,'A taxa real depende da conexão e das cores. Cenas estáticas reduzem os envios.')
        self.line(p)
        def persist():
            try:
                use=slot.get()
                if use and not self.yes('Gravar os perfis fixos no teclado em 2,4 GHz?\n\nO último mapa permanece ao sair do Lumen. Cada troca substitui o mapa de 104 cores. O Lumen salva uma cópia e confere a gravação.'):return
                k.set_profiles(use)
                self.say('Troca de mapas ativada neste PC.' if use else 'Envio temporário ativo. O último mapa permanece no teclado.')
            finally:slot.set(k.profiles)
        slot=self.check(p,'Gravar perfis fixos em 2,4 GHz',k.profiles,persist)
        self.hint(p,'O último perfil fixo fica no teclado. Música, Artemis ao vivo, alertas e prévias usam luz temporária.')
        self.buttons(p,('Reconectar',k.reconnect),('Memória',lambda:self.open('teclas_usb')),compact=True)
        self.line(p)
        self.hint(p,'Selecione Artemis e use “Usar agora” para receber as cores do mapa K580PRO VATA. Uma camada sem teclas selecionadas pode enviar preto.')
        self.buttons(p,('Editar luz',lambda:self.open('teclas_luz',pin.get() or k.title)),('Integrações',lambda:self.open('teclas_sync')),compact=True)
    def page_aplicativos(self,key):
        """Uma edição atômica. Mantém os vínculos de jogos da versão anterior."""
        cfg=self.kb_copy()
        entries=self.conf.get('applications',{})
        names=sorted(set(entries)|set(cfg['apps']),key=str.casefold)
        default=('','Seguir programação')
        x,y=self.columns((10,13))
        p=self.panel(x,'Aplicativos','EM PRIMEIRO PLANO')
        q=self.panel(y,'O que muda','REGRA DO APLICATIVO')
        app=self.entry(p,'Nome do executável','')
        from .running_apps import ProgramPicker,SavedPrograms
        hint=None
        def picked(name,source,rgba):
            nonlocal hint
            hint=(name,source,rgba)
            app.set(name)
        def browse():
            f=filedialog.askopenfilename(parent=self.top,title='Localizar o executável',filetypes=[('Aplicativo','*.exe')])
            if f:picked(sc.exe(Path(f).name),f,None)
        def running():
            if getattr(self,'picker',None) and self.picker.winfo_exists():
                self.picker.lift()
                return
            self.picker=ProgramPicker(self,app,picked)
        self.buttons(p,('Em execução…',running),('Localizar .exe…',browse),compact=True)
        self.hint(p,'Escolha o .exe que abre a janela do jogo. Só o nome do arquivo será salvo.',318)
        self.line(p,5,4)
        row=self.row(p,bottom=4)
        self.btn(row,'Novo',lambda:new(),side='right',compact=True,pady=0)
        self.label(row,'Regras salvas',13,SOFT,True,top=5)
        def select(name):
            if app.get().strip().casefold()!=name:app.set(name)
        box=SavedPrograms(self,p,names,select,getattr(self,'_icon_source',None))
        if not names:self.hint(p,'Nenhuma regra cadastrada.',318)
        selected=self.label(q,'',17,GREEN,True,wrap=390,bottom=5)
        cards=sorted(self.c.cards.values(),key=lambda c:idioma.tr(c.caption).casefold())
        lcd=self.choose(q,'Cena do LCD',[default]+[(card.id,card.caption) for card in cards])
        cabinet=self.choose(q,'LEDs do gabinete e da fan',
            [default,('@artemis','Usar diretamente o Artemis')]+personal(sorted(self.conf['lumen']['book'],key=str.casefold)))
        keyboard=self.choose(q,'Teclado',[default]+personal(sorted(cfg['scenes'],key=str.casefold)))
        if not cfg['enabled']:
            self.hint(q,'O controle do teclado está desativado. A regra fica salva para quando for ativado.',395,tone=WARM)
        self.hint(q,'Altere só as saídas desejadas. Ao trocar de janela, a festa, o perfil manual ou a programação em vigor volta a valer. O alerta térmico tem prioridade.',399)
        shown=[None]
        def new():
            nonlocal hint
            hint=None
            shown[0]=None
            app.set('')
        def typed(*_):
            name=app.get().strip().casefold()
            if shown[0]==name:return
            if name in names or shown[0] in names or not name:
                rule=entries.get(name,{})
                lcd.put(rule.get('lcd',''));cabinet.put(rule.get('led',''));keyboard.put(cfg['apps'].get(name,''))
                box.show_key(name)
            shown[0]=name
            set_text(selected,crop(idioma.verbatim(name),48) if name else 'Nova regra')
        def commit(remove=False):
            exe=sc.exe(app.get().strip())
            l,g,k=('','','') if remove else (lcd.get(),cabinet.get(),keyboard.get())
            sc.valid(remove or l or g or k,'Escolha pelo menos uma saída para esta regra.')
            sc.valid(not remove or exe in names,'Escolha uma regra salva.')
            doc=deepcopy(self.conf)
            rules=doc.setdefault('applications',{})
            if l or g:rules[exe]=dict(lcd=l,led=g)
            else:rules.pop(exe,None)
            if not rules:doc.pop('applications',None)
            if k or 'keyboard' in doc:
                data=doc.setdefault('keyboard',self.kb_copy())
                if k:data['apps'][exe]=k
                else:data['apps'].pop(exe,None)
                sc.validate(data)
            self.commit(doc,refresh=False)
            self._icon_source=hint if hint and hint[0]==exe and not remove else None
            try:self.open('aplicativos','' if remove else exe)
            finally:self._icon_source=None
            self.say('Regra removida.' if remove else 'Regra salva. Ela entra em ação quando o aplicativo recebe o foco.')
        row=self.row(q,top=4)
        self.btn(row,'Salvar regra',commit,True,side='left')
        if names:self.btn(row,'Remover regra',lambda:commit(True),side='right',compact=True)
        self.app_fields=(app,lcd,cabinet,keyboard,box,commit)
        trace=app.trace_add('write',typed)
        def detach():
            nonlocal hint
            hint=None
            self.app_fields=None
            app.trace_remove('write',trace)
        self.disposers.append(detach)
        app.set(key if isinstance(key,str) else '')
    def page_teclas_auto(self,key):
        cfg=self.kb_copy()
        x,y=self.columns()
        p=self.panel(x,'Perfil de jogo','APLICATIVO ATIVO')
        self.hint(p,'Ajuste o teclado, o LCD e os LEDs em uma única regra. O aplicativo em primeiro plano tem prioridade sobre a tela cheia e as festas.')
        self.btn(p,'Por aplicativo',lambda:self.open('aplicativos'),True)
        for exe,scene in sorted(cfg['apps'].items())[:5]:
            self.btn(p,crop(idioma.verbatim(exe+'   →   '+scene),35),lambda k=exe:self.open('aplicativos',k),compact=True)
        q=self.panel(y,'Perfil de iluminação','ARTEMIS 2')
        state=self.d.watch.state
        labels={e.id:e.name for e in state.items}
        tags=[(e.id,idioma.verbatim(e.name+('   •' if e.active else ''))) for e in state.items]
        initial=key if key in labels else next((e.id for e in state.items if e.active),None)
        box=None
        def sync_selection():
            tag=pid.get()
            preset.put(self.kb_copy()['bindings'].get(tag,''))
            if box is None:return
            box.selection_clear(0,'end')
            if ('bindings',tag) in rows:
                pos=rows.index(('bindings',tag))
                box.selection_set(pos);box.see(pos)
        pid=self.choose(q,'Perfil no Artemis',tags,initial,sync_selection)
        self.hint(q,'O ponto identifica o perfil ativo. Com “Artemis”, as 104 teclas recebem a cor definida pelas camadas desse mapa.')
        preset=self.choose(q,'Cena quando o perfil estiver ativo',[('','Sem vínculo')]+personal(cfg['scenes']),
                           cfg['bindings'].get(pid.get(),''))
        def bind():
            tag=pid.get();scene=preset.get()
            sc.valid(bool(tag),'Abra o Artemis e aguarde os perfis.')
            sc.valid(bool(scene),'Escolha uma cena para vincular.')
            fresh=self.kb_copy()
            fresh['bindings'][tag]=scene
            self.kb_save(fresh);self.open('teclas_auto',tag,back=True);self.say('Perfil vinculado.')
        self.btn(q,'Vincular perfil',bind,True)
        p=self.panel(self.body,'Regras salvas','PRIORIDADE')
        self.hint(p,'Aplicativo  →  efeito com inclusão explícita  →  manual  →  perfil do Artemis  →  tela cheia  →  Spotify  →  uso normal.',900)
        rows=[('bindings',e) for e in cfg['bindings']]
        if rows:
            def select():
                if not box.curselection():return
                group,tag=rows[box.curselection()[0]]
                if tag in labels:pid.put(tag);preset.put(self.kb_copy()[group].get(tag,''))
            box=self.listbox(p,min(len(rows)+1,7),select)
            for group,tag in rows:
                box.insert('end',idioma.verbatim('Artemis    ·    '+labels.get(tag,tag[:8])+'     →     '+cfg[group][tag]))
            def remove():
                sc.valid(bool(box.curselection()),'Escolha uma regra.')
                group,tag=rows[box.curselection()[0]]
                fresh=self.kb_copy();fresh[group].pop(tag,None)
                self.kb_save(fresh);self.open('teclas_auto',tag,back=True);self.say('Vínculo removido.')
            self.btn(p,'Remover vínculo selecionado',remove,compact=True)
        else:self.hint(p,'Sem exceções. Valem as três escolhas da página Teclado.',800)
        sync_selection()
        if cfg['pin']:self.btn(p,'Retomar automático',lambda:self.kb_manual(''),True)
    def page_teclas_sync(self,key):
        from . import festas,aurora
        cfg=self.kb_copy();x,y=self.columns()
        p=self.panel(x,'Usar o teclado nos efeitos','PARTICIPAÇÃO')
        checks={}
        for group,label in ev.SCOPE.items():
            checks[group]=self.check(p,label,cfg['scope'][group])
        self.hint(p,'Uma regra do aplicativo em primeiro plano vence os efeitos compartilhados. “Incluir o teclado” tem prioridade sobre a seleção manual e o Artemis. Ao herdar do grupo, o perfil manual, o Artemis e a tela cheia têm prioridade. O repouso sem fio e o alerta térmico continuam valendo.')
        def save():
            cfg['scope']={k:v.get() for k,v in checks.items()}
            self.kb_save(cfg)
        self.btn(p,'Salvar participação',save,True)
        q=self.panel(y,'Por modelo ou data','EXCEÇÕES')
        groups={'models':list(dict.fromkeys([*self.conf['lumen']['book'],'Glitch'])),
                'party':list(festas.DAYS),'events':list(aurora.EFFECTS[1:])}
        def choices(group):
            return [(k,idioma.verbatim(festas.DAYS[k].title if group=='party' else k)) for k in groups[group]]
        def key_now():return category.get()+'/'+model.get()
        def sync():opt.put(cfg['overrides'].get(key_now(),-1))
        def reload():
            model.options(choices(category.get()));sync()
        category=self.choose(q,'Grupo',[(k,ev.SCOPE[k]) for k in groups],'models',reload)
        model=self.choose(q,'Modelo ou data',choices('models'),None,sync)
        opt=self.choose(q,'Participação',[(-1,'Usar o ajuste do grupo'),(True,'Incluir o teclado'),(False,'Ignorar no teclado')],-1)
        sync()
        def apply():
            sc.valid(bool(model.get()),'Escolha um modelo ou data.')
            tag=key_now()
            if opt.get()==-1:cfg['overrides'].pop(tag,None)
            else:cfg['overrides'][tag]=opt.get()
            save();self.open('teclas_sync');self.say('Preferência do modelo salva.')
        self.btn(q,'Salvar exceção',apply,True)
        if cfg['overrides']:
            self.line(q)
            def display(tag):
                g,_,t=tag.partition('/')
                return festas.DAYS[t].title if g=='party' and t in festas.DAYS else t
            saved=self.choose(q,'Exceções ativas',[(t,idioma.verbatim(display(t)+' · '+('Sim' if v else 'Não'))) for t,v in cfg['overrides'].items()])
            def reset():
                cfg['overrides'].pop(saved.get(),None);save();self.open('teclas_sync')
            self.btn(q,'Remover exceção',reset,compact=True)
        self.hint(q,'As exceções prevalecem sobre o grupo. Os perfis feitos diretamente no Artemis continuam livres.')
        self.btn(q,'Abrir editor do gabinete',lambda:self.open('leds'),compact=True)
