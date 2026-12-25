"""Editor dos pontos do Artemis e biblioteca local de iluminação."""
from .widgets import *
from . import presets as ps,aurora,visualizer,lumen_music
from .caseview import RigView,lit
from .cards import toggle

def active_tones(h,source,colors):
    return lumen_music.base_palette(source,colors,h.s.life.current,h.s.scores)

def suggested(title,items):
    title=str(idioma.tr(title))
    if title not in items:return title
    return next(f'{title} {i}' for i in range(2,len(items)+3) if f'{title} {i}' not in items)

def music_preset(cfg,name='Minha música',split=False):
    colors=tuple(cfg['colors'])
    return ps.Preset(name,1,cfg['mask'],ps.gradient(colors),colors,intensity=cfg['amount'],
                     speed=cfg['rate'],source=cfg['source'],split=split,tuning=ps.capture(cfg))

def _illustration(p,t,level=0.,orientation=0):
    from .solo import effect
    data=effect(84,p.mask,p.colors,p.effect,t*p.speed*.01,p.intensity,level,orientation)
    return ['#'+data[i:i+3].hex() for i in range(0,len(data),3)]

class CabinetPages:
    def _save_preset(self,p,*,notify=True,keyboard=None):
        name=p.name
        cfg=deepcopy(self.conf)
        book=cfg['lumen']['book']
        if name in book and book[name]!=ps.as_dict(p):
            if not self.yes('Atualizar “'+name+'” no Lumen? Os vínculos locais passarão a usar a nova versão. As cópias no Artemis ficam como estão.'):return False
        if keyboard is not None:self.kb_include(cfg,'models',name,keyboard)
        if book.get(name)!=ps.as_dict(p) or cfg.get('keyboard')!=self.conf.get('keyboard'):
            book[name]=ps.as_dict(p)
            self.commit(cfg,refresh=False,msg=idioma.join('Efeito salvo no Lumen   ·   ',idioma.verbatim(name)))
        elif notify:self.say(idioma.join('Efeito salvo   ·   ',idioma.verbatim(name)))
        return True
    def _pin_preset(self,p,keyboard=None):
        if not self._save_preset(p,keyboard=keyboard):return False
        cfg=deepcopy(self.conf)
        cfg['lumen']['pin']=p.name
        self.s.mix.cancel()
        self.commit(cfg,refresh=False,msg=idioma.join('Luz aplicada   ·   ',idioma.verbatim(p.name),'    /    Use Retomar automático no editor de LEDs.'))
        return True
    def _free_preset(self):
        self.s.mix.cancel()
        cfg=deepcopy(self.conf);cfg['lumen']['pin']=''
        self.commit(cfg,refresh=False,msg='A iluminação voltou a seguir os perfis.')
    def _send_preset(self,p):
        if not self.s.enabled:raise ValueError('O envio ao Artemis está desativado nesta prévia.')
        if p.mode==1 and not self._save_preset(p):return
        self.s.mix.transfer(p)
        self.s.exporting=p
        self.say('Enviando “'+p.name+'” para a categoria Lumen do Artemis…',SOFT)
    def _save_zip(self,p):
        path=filedialog.asksaveasfilename(title='Perfil para importar no Artemis',parent=self.top,defaultextension='.zip',
                filetypes=[('Perfil do Artemis','*.zip')],initialfile=p.name+'.zip')
        if not path:return
        p.save(path)
        self.say('ZIP salvo. Use Importar perfil no Artemis.'+(' As barras acompanham a paleta do Lumen.' if p.mode==1 else ''))
    def _trial_light(self,p,settings=None,*,keyboard=None):
        self.s.mix.show(p,settings=settings,keyboard=keyboard)
        initial='Prévia local apenas na fan' if self.s.mix.local_ready else 'Prévia no gabinete'
        self.say(initial+' por 8 s. Ao sair desta página, a prévia será interrompida.')
    def _rig_bars(self,cfg,p,t,bars):
        m=self.s.mix
        now=time.monotonic()
        cfg=ps.response(cfg,p)
        data=self.s.music.latest
        real=bool(data and now-data[0]<.35)
        if real:
            _,kick,bands=data
            levels,peaks=bars.step(now,kick,max(bands),bands,cfg['sensitivity'],cfg['fall'],cfg['trail'])
        else:
            kick,bands,_=visualizer.sample(t)
            levels,peaks=bars.step(now,kick,.65,bands,cfg['sensitivity'],cfg['fall'],cfg['trail'])
        colors=lumen_music.vary(p.source,active_tones(self,p.source,p.colors),p.speed,now,kick)
        pix=lit(colors,levels,p.mask,ps.STRIPS.index(cfg['style']),cfg['flip'],m.orientation,cfg['background'],
                peaks if p.source!='Cor fixa' else None,p.intensity)
        return pix,real,levels
    def _export_buttons(self,p,read):
        row=self.split(p,(13,7),gap=7)
        self.btn(row[0],'Enviar ao Artemis',lambda:self._send_preset(read()),icon='external')
        self.btn(row[1],'Salvar ZIP',lambda:self._save_zip(read()))
    def _restore_collection(self):
        data=deepcopy(self.conf);cfg=data['lumen']
        updated=ps.with_collection(cfg)
        if len(updated['book'])==len(cfg['book']):
            self.say('Os efeitos de fábrica já estão disponíveis ou a biblioteca está cheia.')
            return False
        data['lumen']=updated
        self.commit(data,refresh=False,msg='Efeitos de fábrica adicionados. As suas edições foram mantidas.')
        return True
    def page_leds(self,key):
        m=self.s.mix
        cfg=self.conf['lumen']
        # Só sugestões ainda intactas acompanham o idioma. Nunca renomear um perfil salvo.
        seed=None
        if key is None and not getattr(self,'led_draft',None):
            key=cfg['pin'] or next(iter(cfg['book']),None)
        if isinstance(key,ps.Preset) or (key is None and getattr(self,'led_draft',None)):
            p=key if isinstance(key,ps.Preset) else self.led_draft
            previous,source=getattr(self,'led_suggestion',(None,None))
            if source and p.name==previous and p.name not in cfg['book']:
                seed=source
                p=replace(p,title=suggested(seed,cfg['book']))
        elif key in cfg['book']:p=ps.get(key,cfg['book'][key])
        elif key=='@music':
            seed='Minha música'
            p=music_preset(cfg,suggested(seed,cfg['book']))
        else:
            c=ps.THEMES['Neon']
            seed='Minha luz'
            p=ps.Preset(suggested(seed,cfg['book']),0,ps.ALL,ps.gradient(c,orientation=m.orientation),c)
        pix=list(p.pixels);mask=list(p.mask)
        def options():
            return ([] if loaded[0] else [('', 'Rascunho')])+personal(sorted(self.conf['lumen']['book'],key=str.casefold))
        loaded=[p.name if p.name in cfg['book'] else '']
        def jump(target):
            if target=='':
                selector.put(loaded[0])
                return
            # Rascunhos só podem ser substituídos explicitamente.
            if changed() and not self.yes('Descartar as alterações não salvas deste efeito?'):
                selector.put(loaded[0])
                return
            self.open('leds',target)
        def remove():
            current=loaded[0]
            if not current or current not in self.conf['lumen']['book']:return
            text=idioma.join('Excluir o efeito ',idioma.verbatim('“'+current+'”'),' e seus vínculos locais? O LCD e as cópias no Artemis serão mantidos.')
            if not self.yes(text):return
            pending=changed()
            data=deepcopy(self.conf);item=data['lumen']
            if current==item['pin']:item['pin']=''
            item['bindings']={tag:k for tag,k in item['bindings'].items() if k!=current}
            apps=data.get('applications',{})
            for exe,rule in list(apps.items()):
                if rule['led']!=current:continue
                if rule['lcd']:rule['led']=''
                else:del apps[exe]
            if not apps:data.pop('applications',None)
            del item['book'][current]
            if data.get('keyboard'):data['keyboard']['overrides'].pop('models/'+current,None)
            self.commit(data,refresh=False)
            if pending:
                loaded[0]='';sync_book()
            else:
                self.open('leds',next(iter(item['book']),'@new'))
                self.say('Efeito excluído do Lumen.')
        def sync_book():
            selector.options(options(),loaded[0])
            have={k.casefold() for k in self.conf['lumen']['book']}
            restore_button.configure(state='normal' if len(have)<120 and any(k.casefold() not in have for k in ps.collection()) else 'disabled')
            delete.configure(state='normal' if loaded[0] else 'disabled')
            pin=self.conf['lumen']['pin']
            resume.configure(state='normal' if pin else 'disabled')
            set_text(owner,idioma.join('Luz fixa   ·   ',crop(idioma.verbatim(pin),27)) if pin else 'Iluminação automática',WARM if pin else GREEN)
        def free():
            self._free_preset()
            sync_book()
        def save(pin=False):
            val=read()
            saved=self._pin_preset(val,join.get()) if pin else self._save_preset(val,keyboard=join.get())
            if saved:
                initial[0]=val;joining[0]=join.get()
                self.led_draft=val
                loaded[0]=val.name
                sync_book()
        bar=self.row(self.body,bottom=9)
        delete=self.btn(bar,'Excluir',remove,side='right',size=13,pady=0,compact=True)
        self.btn(bar,'Das barras musicais',lambda:jump('@music'),side='right',size=13,pady=0,compact=True,icon='musica')
        def restore():
            if self._restore_collection():sync_book()
        restore_button=self.btn(bar,'Repor ausentes',restore,side='right',size=13,pady=0,compact=True)
        self.btn(bar,'Novo',lambda:jump('@new'),side='right',size=13,pady=0,compact=True,icon='plus')
        self.label(bar,'Efeitos salvos',14,VIOLET,True,bottom=0).pack_configure(side='left',padx=(0,self.q(9)),pady=(0,self.q(5)))
        selector=self.choose(bar,'',options(),loaded[0],lambda:jump(selector.get()))
        selector.widget.pack_configure(padx=(0,self.q(11)))

        left,right=self.columns((11,11))
        body=self.panel(left,pad=13)
        top=self.row(body)
        resume=self.btn(top,'Retomar automático',free,side='right',size=12,compact=True,pady=0)
        owner=self.label(top,'',14,TEXT,True,top=5)
        sync_book()
        rig=RigView(self,body,width=365,edit=True)
        help_line=self.label(body,'',13,GREEN,True,anchor='center',bottom=7)
        state={'before':[],'after':[],'last':None,'drag':None,'waiting':0.,'blank':None,'mode':None}
        start=time.monotonic();bars=lumen_music.Bars()
        left_buttons=self.buttons(body,('Ler cores atuais',lambda:sample()),('Desfazer',lambda:undo(-1)),('Refazer',lambda:undo(1)),compact=True)
        self.line(body)
        self.buttons(body,('Testar por 8 s',lambda:self._trial_light(read(),keyboard=join.get())),('Encerrar prévia',lambda:m.cancel()),compact=True)
        join=self.kb_option(body,'models',p.name)
        joining=[join.get()]
        status=self.hint(body,'',348)
        self.disposers.append(m.cancel)
        box=self.panel(right,pad=14)
        title=self.entry(box,'Nome do efeito',p.name)
        actions=self.row(box,bottom=3)
        store,pin=self.buttons(actions,('Salvar',lambda:save()),('Salvar e usar nos LEDs',lambda:save(True),True))
        self.hint(box,'“Salvar e usar” mantém o efeito até você retomar o automático. Para vinculá-lo, abra Perfis do Artemis.',369,bottom=3)
        self.line(box,6,6)
        if seed:
            def typed(*args):
                nonlocal seed
                seed=None
            title.trace_add('write',typed)
        mode=self.choose(box,'Tipo de efeito',list(enumerate(ps.MODES)),p.mode,lambda:rebuild())
        opts=self.frame(box);opts.pack(fill='x')
        source=tk.StringVar(box,p.source);effect=tk.IntVar(box,p.effect)
        speed=tk.IntVar(box,p.speed);intensity=tk.IntVar(box,p.intensity)
        pen=tk.StringVar(box,p.colors[0]);act=tk.StringVar(box,'Pintar')
        common={}
        tuning=[p.tuning]
        def get_item(name,fallback):
            return common[name].get() if name in common else fallback.get()
        def rebuild():
            for n,var in [('source',source),('effect',effect),('speed',speed),('intensity',intensity),('pen',pen),('act',act)]:
                if n in common:var.set(common[n].get())
            for w in opts.winfo_children():w.destroy()
            common.clear()
            k=state['mode']=mode.get()
            if k==0:
                x,y=self.split(opts,(13,9))
                common['act']=self.choose(x,'Ao arrastar',['Pintar','Apagar','Herdar do Artemis','Pegar cor','Incluir na seleção'],act.get())
                common['pen']=self.color(y,'Pincel',pen.get())
                self.hint(opts,'Pinte ponto a ponto. Apagar usa preto. Herdar deixa o LED livre para o Artemis.',359,bottom=3)
            elif k==1:
                common['source']=self.choose(opts,'Origem das cores',ps.SOURCES,source.get())
                def inherit():
                    tuning[0]=()
                    rebuild()
                if tuning[0]:
                    sens,fall,trail,bg,style,direct=tuning[0]
                    self.hint(opts,f'Este perfil    ·    {sens}%    /    {fall} ms    /    {style}',363,bottom=4)
                else:self.hint(opts,'Usa a resposta e a direção definidas em Música.',363,bottom=4)
                self.buttons(opts,('Ajustar barras',lambda:self.open('musica',read(draft=True))),
                             ('Usar padrão',inherit),compact=True)
            else:
                def select_motion():
                    before=effect.get()
                    effect.set(common['effect'].get())
                    if tuple(c.get().lower() for c in colorvars)==ps.standard(before):
                        apply_palette('original')
                    else:identify()
                def apply_palette(value=None):
                    v=value or common['palette'].get()
                    if v=='custom':
                        identify()
                        self.say('Clique em Base, Meio ou Topo para escolher as cores.')
                        return
                    colors=ps.standard(common['effect'].get()) if v=='original' else palettes[v]
                    for item,c in zip(colorvars,colors):item.set(c)
                    identify()
                x,y=self.split(opts,(13,10),gap=8)
                common['effect']=self.choose(x,'Movimento',list(enumerate(aurora.EFFECTS+ps.fx.NAMES))[1:],effect.get(),select_motion)
                palettes={**aurora.PALETTES,**ps.THEMES}
                common['palette']=self.choose(y,'Paleta',[('original','Cores originais'),*palettes,('custom','Personalizada')],'original',apply_palette)
                if state.get('ready'):identify()
                self.hint(opts,'Clique ou arraste para incluir ou retirar pontos. A prévia usa as proporções do gabinete.',359,bottom=4)
            if k:
                x,y=self.split(opts)
                common['speed']=self.slider(x,'Velocidade',speed.get(),0,400)
                common['intensity']=self.slider(y,'Intensidade',intensity.get())
            state['last']=None
            if 'split' in state:
                if k==0:split.set(True)
                split.widget.configure(state='disabled' if k==0 else 'normal')
        def identify(*unused):
            if 'palette' not in common:return
            colors=tuple(c.get().lower() for c in colorvars)
            k='original' if colors==ps.standard(common['effect'].get()) else next(
                (k for book in (aurora.PALETTES,ps.THEMES) for k,v in book.items() if v==colors),'custom')
            common['palette'].put(k)
        rebuild()
        colorvars=[self.color(host,n,c) for host,n,c in zip(self.split(box,(1,1,1),gap=7),('Base','Meio','Topo'),p.colors)]
        state['ready']=True
        for color in colorvars:color.trace_add('write',identify)
        identify()
        self.title(box,'Grupo de LEDs')
        group=self.choose(box,'',[(0,'Mapa inteiro'),(1,'Só nos LEDs marcados'),(2,'Fan inteira'),(3,'Duas memórias')]+[(i+4,n) for i,n in enumerate(ps.LANES)],0)
        def capture():
            snap=(tuple(pix),tuple(mask))
            if not state['before'] or state['before'][-1]!=snap:state['before'].append(snap)
            state['before']=state['before'][-60:];state['after'].clear()
        def undo(direction):
            a,b=(state['before'],state['after']) if direction<0 else (state['after'],state['before'])
            if a:
                b.append((tuple(pix),tuple(mask)));pix[:],mask[:]=a.pop()
                refresh()
        def point(i,first):
            tool=get_item('act',act) if mode.get()==0 else 'Inverter'
            if tool=='Pegar cor':
                common['pen'].set(pix[i]);common['act'].put('Pintar')
                return
            if first:
                capture();state['drag']='0' if mask[i]=='1' else '1'
            if tool=='Inverter':mask[i]=state['drag']
            elif tool=='Herdar do Artemis':mask[i]='0'
            else:
                mask[i]='1'
                if tool!='Incluir na seleção':pix[i]='#000000' if tool=='Apagar' else get_item('pen',pen)
            refresh()
        def targets():
            g=group.get()
            if g==0:return list(range(84))
            if g==1:return [i for i in range(84) if mask[i]=='1']
            if g==2:return list(range(40))
            if g==3:return list(range(40,64))
            return [i for i in range(84) if ps.lane(i)==g-4]
        def fill(action):
            ids=targets();capture()
            if action=='only':
                mask[:]=['1' if i in ids else '0' for i in range(84)]
            elif action in ('add','sub'):
                for i in ids:mask[i]='1' if action=='add' else '0'
            else:
                tone=get_item('pen',pen) if mode.get()==0 else colorvars[0].get()
                arr=ps.gradient(tuple(c.get() for c in colorvars),orientation=m.orientation)
                if mode.get()!=0:mode.put(0);rebuild()
                for i in ids:
                    pix[i]=arr[i] if action=='fade' else tone;mask[i]='1'
            refresh()
        self.buttons(box,('Incluir',lambda:fill('add')),('Retirar',lambda:fill('sub')),('Só este grupo',lambda:fill('only')),compact=True)
        self.buttons(box,('Pintar grupo',lambda:fill('solid')),('Aplicar degradê',lambda:fill('fade')),compact=True)
        split=self.check(box,'Exportar uma camada por LED',p.mode==0 or p.split)
        state['split']=split
        if p.mode==0:split.widget.configure(state='disabled')
        def read(*,draft=False):
            name=title.get()
            if draft and not ps.safe_title(name):name=str(idioma.tr('Minha luz'))
            k=mode.get()
            if not draft:op.demand(ps.safe_title(name)==clean(name),'Escolha um nome de até 48 caracteres, sem símbolos de caminho.')
            return ps.Preset(name,k,''.join(mask),tuple(pix),tuple(c.get() for c in colorvars),get_item('effect',effect),
                             get_item('intensity',intensity) if k else 100,get_item('speed',speed),split.get() or k==0,get_item('source',source),
                             tuning[0] if k==1 else ())
        initial=[read(draft=True)]
        def changed():
            return joining[0]!=join.get() or not any(mask_i=='1' for mask_i in mask) or read(draft=True)!=initial[0] or (
                bool(loaded[0]) and ps.as_dict(initial[0])!=self.conf['lumen']['book'].get(loaded[0]))
        export=self.panel(left,'Cópia para o Artemis',pad=13)
        self._export_buttons(export,read)
        self.hint(export,'Enviar cria uma cópia editável e desativada na categoria Lumen do Artemis. As próximas edições ficam separadas.',368,bottom=6)
        self.btn(export,'Ver perfis do Artemis',lambda:self.open('perfis'),compact=True,icon='perfis')
        self.hint(box,'O desenho ponto a ponto sempre exporta uma camada por LED. Efeitos podem agrupar camadas.',365)
        def sample():
            op.demand(m.ack,'Abra o Artemis e aguarde a conexão com o Lumen.')
            m.cancel();m.sample();state['waiting']=time.monotonic()+1.95
            self.say('Lendo somente as cores dos LEDs no Artemis…',SOFT)
        def hover(i):
            state['hover']=i
            tone=state.get('shown',pix)[i] if i>=0 else None
            set_text(help_line,(ps.label(i)+'   /   '+(tone.upper() if mask[i]=='1' and tone else 'Herdado')) if i>=0 else 'Clique ou arraste nos LEDs do mapa.')
        rig.hit=point;rig.hover=hover;hover(-1)
        def refresh():
            now=time.monotonic()
            if state['waiting']:
                if m.snapshot is not None and any(m.snapshot):
                    capture();pix[:]=[c or '#000000' for c in m.snapshot]
                    mask[:]=['1' if c else '0' for c in m.snapshot]
                    mode.put(0);rebuild()
                    self.say(f'Cores do Artemis copiadas para o editor   ·   {mask.count("1")} LEDs')
                    state['waiting']=0.
                elif now>state['waiting']:
                    state['waiting']=0.;self.say('O Artemis não forneceu as cores. O mapa anterior foi mantido.',WARM)
            k=mode.get()
            count=mask.count('1')
            note=f'{count} / 84'
            colors=pix
            if count:
                draft=read(draft=True)
                self.led_draft=draft
                t=1.5 if self.general['reduce_motion'] else now-start
                if k==1:
                    colors,real,_=self._rig_bars(self.conf['lumen'],draft,t,bars)
                    note='Som do PC' if real else 'Simulação'
                if k==2:
                    if draft.effect==9 and draft.speed==100 and not self.general['reduce_motion']:t=now
                    colors=_illustration(draft,t,m.level[6]*.001,m.orientation)
            label=('SELEÇÃO',str(count),'de 84 LEDs') if k==0 else ('MÚSICA' if k==1 else 'EFEITO',str(count)+' LEDs',note)
            if state['last']!=label:rig.mark(*label);state['last']=label
            state['shown']=colors
            rig.paint(colors,mask)
            if state.get('hover',-1)>=0:hover(state['hover'])
            left_buttons[1].configure(state='normal' if state['before'] else 'disabled')
            left_buttons[2].configure(state='normal' if state['after'] else 'disabled')
            for b in (store,pin):
                pending='normal' if count else 'disabled'
                if b.cget('state')!=pending:b.configure(state=pending)
            msg=m.status
            if not count:msg='Inclua pelo menos um LED para salvar ou enviar.'
            elif m.preview_preset:msg=('Só a fan' if m.local_ready else 'Prévia no gabinete')+'   ·   '+str(max(0,math.ceil(m.preview_until-now)))+' s'
            elif m.ack and m.ack.editing:msg='O editor do Artemis tem prioridade. Saia da edição para ver os perfis locais.'
            elif m.ack and m.ack.in_artemis:msg='Um perfil da categoria Lumen está ativo no Artemis e tem prioridade.'
            elif self.conf['lumen']['pin']:msg=idioma.join('Perfil aplicado   ·   ',idioma.verbatim(self.conf['lumen']['pin']))
            set_text(status,msg or 'Rascunho local. Clique em Testar para ver no gabinete.',SOFT if count else WARM)
        self.led_form=dict(read=read,rig=rig,pix=pix,mask=mask,point=point,mode=mode,change=rebuild,undo=undo,group=group,fill=fill,
                           name=title,sample=sample,items=common,split=split,colors=colorvars,
                           saved=selector,save=store,pin=pin,delete=delete,resume=resume,restore=restore_button,changed=changed)
        def save_draft():
            if '1' in mask:
                self.led_draft=read(draft=True)
                self.led_suggestion=(self.led_draft.name,seed)
        self.disposers.append(save_draft)
        self.every(450 if self.general['reduce_motion'] else 50,refresh)

