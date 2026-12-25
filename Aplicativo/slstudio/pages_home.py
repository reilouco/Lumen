"""Fluxos principais do Lumen. Seleção, prévia e alteração do visor têm ações distintas."""
from .widgets import *
from .cards import Tile,link
from .caseview import RigView
from . import presets as ps,measurements as measures,director,loops,faces
from .shelf import Shelf,plain

class Art:
    """Compartilha a leitura validada de miniaturas, sem criar outra janela nem iniciar vídeo."""
    def __init__(self,h):
        self.c=h.c;self.a=h.a;self.artwork={}
    panel_values=Shelf.panel_values
    artwork_for=Shelf.artwork_for

class HomePages:
    def _ensure_shelf(self):
        if not self.d.page:self.d.page=Shelf(self.d)
        return self.d.page
    def _import_media(self):
        if self.d.files.busy():return self.d.files.stop()
        paths=filedialog.askopenfilenames(title='Imagens, GIFs e vídeos',parent=self.top,
            filetypes=[('Todas as mídias',' '.join('*'+s for s in sorted(media.PICTURES|media.VIDEOS))),
                       ('Imagens e GIFs',' '.join('*'+s for s in sorted(media.PICTURES))),('Vídeos',' '.join('*'+s for s in sorted(media.VIDEOS)))])
        if paths:
            if self.page!='galeria':self.open('galeria')
            self._ensure_shelf().import_selection(paths)
    def lcd_message(self,message,ok):
        self.say(message,GREEN if ok else WARM)
    def _choose_lcd(self,card,*,only=False):
        ok=self.d.select(card,only_lcd=only)
        self.lcd_message(self.d.status or 'Escolha atualizada.',ok)
    def _profile_name(self,tag):
        if not isinstance(tag,str):
            if len(tag)==1:return self._profile_name(tag[0])
            return str(len(tag))+(' destinos' if any(k.startswith('@') for k in tag) else ' perfis')
        if tag.startswith('@'):return director.special(self.c).get(tag,'Evento ausente')
        pid,_,exe=tag.partition('|')
        name='Padrão geral' if pid=='base' else next((idioma.verbatim(p.name) for p in self.d.watch.state.items if p.id==pid),'Perfil ausente')
        return idioma.join(name,idioma.verbatim(' / '+exe if exe else ''))
    def _scene_output(self):
        """Nome e origem do conteúdo confirmado. Não enviar ou consultar outra vez."""
        a=self.a;d=self.d;lcd=a.lcd
        if lcd.sleep_mode:return None,'LCD em repouso'
        if d.pending_lcd:return None,idioma.join('Aguardando o LCD · ',d.pending_lcd[3].caption)
        if d.pending_start:return None,idioma.join('Preparando · ',d.pending_start[3].caption)
        if lcd.active():
            if lcd.simulation:return None,'Simulação em andamento'
            if lcd.user_stop or lcd.stop_event.is_set():return None,'Encerrando o LCD'
            if lcd.status=='LCD em espera':return None,'Aguardando o LCD'
            alert=getattr(a.renderer,'thermal',None)
            if alert:
                return None,('' if lcd.confirmed_scene==(a.pref.scene,a.renderer.revision) else 'Enviando · ')+alert.title
            if lcd.confirmed_scene!=(a.pref.scene,a.renderer.revision):
                return None,idioma.join('Aguardando o visor · ',self.c.cards[d.choice.card].caption)
            card=self.c.cards.get(d.choice.card)
            if not card or card.scene(self.c.root)!=a.pref.scene:return None,'LCD em uso pelos controles avançados'
        elif d.live.busy():return None,idioma.join('Envio pelo L-Connect · ',self.c.cards[d.choice.card].caption)
        else:
            if (getattr(self.s,'lcd_request',None) and not lcd.user_stop and self.s.g['recover'] and
                    (lcd.status=='Tela suspensa' or a.control.screen_pending)):
                return None,idioma.join('Reconectando o LCD · ',self.c.cards[d.choice.card].caption)
            if lcd.status=='Tela suspensa':return None,'LCD em pausa · '+(lcd.detail or 'Confira a conexão em Sistema.')
            return None,'Parado · Aplicar inicia o visor se estiver disponível.'
        if d.manual:source='Só agora'
        elif d.director.hold or d.director.running or (d.director.active and d.director.active.event):source=d.name()
        elif d.owner:source=idioma.verbatim(d.owner.name)
        elif self.c.cycling:source='Sequência'
        else:source='Padrão geral'
        return card.id,idioma.join(card.caption,'   ·   ',source)
    def _present_saved(self,force=None,only=False):
        d=self.d
        d.pending_lcd=d.pending_start=None
        issue=d.lcd_blocker()
        if issue:d.status=issue;return False
        if d.director.rest or self.a.lcd.sleep_mode:
            d.status='LCD em repouso. A cena entrará ao retomar.'
            return False
        d.director.user_selected()
        d.prepare_selection()
        # Uma exceção por jogo ou a preferência por não acompanhar o Artemis
        # continua guardada. O usuário pediu para ver a cena também nesta sessão.
        if force is not None and d.choice.card!=force.id and not d.director.rest:
            return d.select(force,only_lcd=only)
        return d.show_current()
    def _store_scene(self,tag,changes,*,force=None,activate=True,only=False):
        d=self.d;c=self.c
        before={k:getattr(c,k) for k,v in changes.items() if getattr(c,k)!=v}
        prior=director.destination(c,d.watch.state,d.director.exe,tag)[0]
        previous=(d.manual,d.director.hold,d.director.manual_only,d.director.hold_only)
        if before:
            c.change(**changes)
        show,decision=director.destination(c,d.watch.state,d.director.exe,tag)
        immediate=force is not None or ((prior or show or 'follow' in before) and activate)
        if before:self.lcd_undo=(c.revision,tag,before,previous if immediate else None)
        if before:self.publish(refresh=False)
        label=self._profile_name(tag)
        if not immediate:
            if all(t.startswith('@') for t in ((tag,) if isinstance(tag,str) else tag)):
                why='Gatilhos e horários mantidos.'
            elif not c.follow and tag!='base':why='O acompanhamento do Artemis está desligado.'
            elif tag=='base':why='O perfil atual mantém sua cena.'
            elif not d.watch.state.valid:why='Aguardando o Artemis.'
            else:why='A cena entra quando essa regra tiver prioridade.'
            self.say(idioma.join('Salvo em ',label,' · ',why))
            return
        try:ok=self._present_saved(force,only)
        except Exception as exc:
            self.say(idioma.join('Salvo em ',label,'. Falha ao exibir · ',str(exc)),WARM)
            return
        if not ok or d.pending_start or d.pending_lcd:self.say(idioma.join('Salvo em ',label,' · ',d.status),WARM if not ok else SOFT)
        elif force is not None and not show:self.say(idioma.join('Salvo em ',label,' · Escolha temporária no LCD. A outra regra foi mantida.'))
        else:self.say(idioma.join('Salvo em ',label,'   ·   ',c.cards[d.choice.card].caption))
    def _can_undo_lcd(self):
        last=getattr(self,'lcd_undo',None)
        return bool(last and last[0]==self.c.revision)
    def _undo_lcd(self):
        op.demand(self._can_undo_lcd(),'A coleção mudou. Confira a configuração atual em Perfis.')
        _,tag,values,previous=self.lcd_undo
        active,_=director.destination(self.c,self.d.watch.state,self.d.director.exe,tag)
        d=self.d
        was_manual=d.manual
        self.c.change(**values)
        self.lcd_undo=None
        self.publish(refresh=False)
        now,_=director.destination(self.c,self.d.watch.state,self.d.director.exe,tag)
        if active or now or 'follow' in values or (previous and was_manual):
            d.pending_lcd=d.pending_start=None
            if previous and not (d.director.rest or d.lcd_blocker() or self.a.lcd.sleep_mode):
                manual,d.director.hold,d.director.manual_only,d.director.hold_only=previous
                d.prepare_selection()
                if manual and manual.card in self.c.cards and not d.director.hold:
                    d.select(self.c.cards[manual.card],only_lcd=d.director.manual_only)
                elif d.native_lcd() or d._same_display():d.show_current()
            elif not previous and not (d.manual or d.director.hold or d.lcd_blocker()):
                d.prepare_selection()
                if d.native_lcd() or d._same_display():d.show_current()
        self.say('Alteração desfeita · '+self._profile_name(tag))
    def _automatic_lcd(self):
        self.d.pending_lcd=self.d.pending_start=None
        self.s.life.cancel()
        self.d.director.hold=None
        self.d.prepare_selection()
        if self.d.native_lcd() or self.d._same_display():self.d.show_current()
        self.say(idioma.join('Programação retomada · ',self.c.cards[self.d.choice.card].caption))
    def page_hoje(self,key):
        x,y=self.columns((11,12))
        left=self.panel(x,pad=14)
        top=self.row(left)
        self.label(top,'Meu gabinete',17,TEXT,True,top=1,bottom=0)
        rig=RigView(self,left,width=360)
        owner=self.label(left,'',13,SOFT,anchor='center',top=2,bottom=0)
        right=self.panel(y,pad=18)
        def block(icon,label,go,button):
            bar=self.row(right,bottom=3)
            self.btn(bar,button,go,icon=icon,side='right',size=13,compact=True,pady=0)
            return self.label(bar,label,12,VIOLET,True,top=6,bottom=0)
        tag=block('galeria','LCD',lambda:self.open('galeria',self.d.choice.card),'Trocar cena')
        scene=self.label(right,'',22,TEXT,True,bottom=2)
        why=self.label(right,'',13,SOFT,bottom=2,wrap=370)
        self.line(right,10,10)
        block('leds','LEDs',lambda:self.open('leds'),'Editar LEDs')
        lights=self.label(right,'',18,TEXT,True,bottom=2)
        output=self.label(right,'',13,SOFT,bottom=2,wrap=372)
        self.line(right,10,10)
        block('perfis','ARTEMIS',lambda:self.open('perfis'),'Ver vínculos')
        art=self.label(right,'',17,TEXT,True,bottom=2)
        screen=self.label(right,'',13,SOFT,bottom=9)
        self.buttons(right,('Controles rápidos',lambda:self.open('controles')),('Retomar LCD',self._automatic_lcd),compact=True)
        group=self.row(self.body,bottom=7)
        self.label(group,'Favoritos e sugestões' if self.c.stars else 'Explore o LCD',18,TEXT,True,top=6)
        artbook=Art(self)
        from .shelf import highlighted
        tiles=list(highlighted(self.c.cards,self.c.stars))
        for p,k in zip(self.split(self.body,(1,)*6,gap=9),[k for k in tiles if k in self.c.cards]):
            card=self.c.cards[k]
            t=Tile(self,p,88,lambda k=k:self.open('galeria',k));t.pack(fill='x')
            t.change(artbook.artwork_for(card),card.caption,star=k in self.c.stars)
        self.hint(self.body,'Escolha uma miniatura para ver as opções antes de enviar ao LCD.',695,top=10)
        old=[None];mix=self.s.mix
        def draw():
            now=time.monotonic()
            mix.observe_until=now+1.4
            d=self.d;a=self.a
            card=self.c.cards.get(d.choice.card,self.c.cards[self.c.base.card])
            im,_,seq,bad=a.renderer.snapshot
            active=a.lcd.active() or d.live.busy()
            preview=not active or im is None or bad or a.lcd.owns_video() or a.renderer.paused
            stamp=(card.id,self.c.revision,-1 if preview else seq)
            if old[0]!=stamp:
                rig.screen(artbook.artwork_for(card) if preview else im);old[0]=stamp
            current=mix.ack and mix.colors
            label='Cores do Artemis' if current else 'Simulação de cores'
            if not current and mix.local_ready:
                sample=mix.fan()
                if sample:
                    current=tuple('#'+bytes(v).hex() for v in sample.pixels)+('#111522',)*44
                    label='Lumen local   ·   só a fan'
            rig.paint(current or ps.gradient(ps.THEMES['Neon']))
            set_text(owner,label+('   ·   Miniatura do LCD' if preview else '   ·   Prévia do LCD'))
            displayed,summary=self._scene_output()
            set_text(tag,'LCD',VIOLET)
            set_text(scene,crop(card.caption,32) if displayed or not active else crop(summary,31))
            set_text(why,crop(summary.split('   ·   ',1)[-1] if displayed else summary if not active else d.name(),55))
            snapshot=d.watch.state
            current=snapshot.first()
            set_text(art,crop(idioma.verbatim(current.name),41) if current else 'Nenhum perfil ativo' if snapshot.valid else 'Aguardando Artemis')
            pin=self.conf['lumen']['pin']
            has_temp=bool(getattr(mix,'festival',None) or self.s.agenda.state.leds or getattr(a.src,'thermal',None))
            led_title=idioma.join('Luz fixa   ·   ',idioma.verbatim(pin)) if pin and not has_temp else mix.status or 'Automático'
            set_text(lights,crop(led_title,37))
            text='Só LCD' if d.director.only_lcd() else 'LCD + LEDs' if getattr(mix,'festival',None) else ''
            details=idioma.join(text,'   ·   ' if text else '',str(mix.ack.count)+' LEDs no mapa' if mix.ack else 'Aguardando plugin')
            set_text(output,details)
            set_text(screen,'Troca de cenas ligada' if self.c.follow else 'Troca de cenas desligada',GREEN if self.c.follow else SOFT)
        self.every(800 if self.general['reduce_motion'] else 240,draw)

    def page_criar(self,key):
        left,right=self.columns()
        groups=[
            (left,'CONTEÚDO',[
                ('listas','Sequências','Alterne cenas e escolha a duração de cada uma.','listas'),
                ('criar','Camadas','Combine imagens, relógio, texto e sensores.','camadas'),
                ('galeria','Cores e tipografia','Reutilize um estilo em vários modelos.','estilos')]),
            (right,'ANIMAÇÃO',[
                ('ambilight','Sharingan','Escolha formas e ajuste o movimento.','iris'),
                ('listas','Emenda de vídeo','Crie uma transição suave para o início.','video'),
                ('plus','Importar mídia','Adicione imagens, GIFs ou vídeos em lote.',self._import_media)])]
        for p,name,items in groups:
            self.label(p,name,12,VIOLET,True,bottom=10)
            for i,(icon,title,note,go) in enumerate(items):
                link(self,p,icon,title,note,go if callable(go) else lambda go=go:self.open(go),[GREEN,VIOLET,'#ffb49d'][i%3])
    def _editor_for(self,card):
        key=card.id
        if key in measures.INDEX:return 'Escolher indicadores',lambda:self.a.edit_palette(key=key)
        if key=='lumi':return 'Personalizar mascote',lambda:self.open('luna')
        if key=='musica':return 'Visual e cores',lambda:self.open('visual')
        if key=='spotify':return 'Ajustes do Spotify',lambda:self.open('spotify')
        if key=='sharingan' or key.startswith('sharingan_'):return 'Montar animação',lambda:self.open('iris',key)
        if key in faces.HOLIDAYS:return 'Personalizar festa',lambda:self.open('festas',key)
        if key=='recado':return 'Personalizar recados',lambda:self.open('eventos','festas')
        if key in ('singularidade','polar','planeta','brasa'):return 'Ajustar Ambilight',lambda:self.open('ambield',key)
        if card.user:return 'Organizar mídia…',lambda:self._organize(card)
        if isinstance(card,library.Composition):return 'Editar composição',lambda:self.open('camadas',key)
        return 'Usar em camadas',lambda:self.open('camadas',key)
    def _organize(self,card):
        view=self._ensure_shelf()
        view.selected=card.id;view.form(card)
        def later():
            if not view.dialog or not view.dialog.winfo_exists():
                self.open('galeria',card.id if card.id in self.c.cards else None)
                if view.feedback:self.say(view.feedback)
            else:self.later_on(250,later)
        self.later_on(250,later)

    def page_galeria(self,key=None):
        from .pages_daily import DURATION
        from . import repouso as rp,rituais
        from .pages_vida import describe
        art=Art(self)
        launch=key if isinstance(key,tuple) else ()
        requested_tag=''
        if launch:
            if launch[0]=='destino':
                _,requested_tag,key=launch
                op.scope(requested_tag)
            elif launch[0]=='@varios':key=launch[1]
            elif launch[0]=='musica':key='musica'
            else:key=None
        def is_queue(k):return bool(k and k.startswith(':') and k[1:] in self.conf['lists'])
        def first_id(k):
            return self.conf['lists'][k[1:]]['items'][0][0] if is_queue(k) else k
        def queue_name():return selection[0][1:] if is_queue(selection[0]) else None
        r=self.row(self.body,bottom=9)
        import_button=self.btn(r,'Importar mídia',self._import_media,side='right',icon='plus',pady=0)
        import_button.pack_configure(padx=(self.q(9),0))
        f1,f2,f3=self.split(r,(13,10,10),gap=8)
        self.label(f1,'Buscar',13,SOFT,True,bottom=0).pack_configure(side='left',padx=(0,self.q(9)),pady=(0,self.q(4)))
        query=self.entry(f1,'')
        theme=self.choose(f2,'',[('','Todos os temas'),*self.c.themes()],'',lambda:filter_items())
        kind=self.choose(f3,'',[('','Tudo'),('new','Novidades'),('stars','Favoritos'),('user','Minhas mídias'),('sensor','Dados e tempo real'),
                                   ('video','Vídeos e imagens'),('mix','Composições'),('lists','Sequências')],'',lambda:filter_items())
        bar=self.row(self.body,bottom=10)
        undo=self.btn(bar,'Desfazer',lambda:undo_change(),side='right',size=13,compact=True,pady=0)
        auto=self.btn(bar,'Voltar ao automático',lambda:automatic(),side='right',compact=True,size=13,pady=0)
        live_tag=self.label(bar,'LCD',12,GREEN,True,bottom=0)
        live_tag.pack_configure(side='left',padx=(0,self.q(9)))
        search_hint=self.label(bar,'',14,TEXT,bottom=0)
        search_hint.pack_configure(pady=self.q(5))
        a,b=self.columns((13,8))
        catalog=self.row(a)
        grid=self.row(catalog)
        empty=self.hint(catalog,'',395);empty.pack_forget()
        nav=self.row(catalog)
        prev=self.btn(nav,'‹   Anterior',lambda:page(-1),side='left',size=13,compact=True)
        nxt=self.btn(nav,'Próxima   ›',lambda:page(1),side='right',size=13,compact=True)
        counter=self.label(nav,'',13,SOFT,True,anchor='center',top=9)
        pane=self.panel(b,pad=14)
        tag=self.label(pane,'',11,VIOLET,True,anchor='center',bottom=5)
        size=130 if (self.top.winfo_height() if self.top.winfo_height()>1 else self.normal_size[1])>=self.q(780) else 108
        pics=self.canvas(pane,size,size,CARD)
        name=self.label(pane,'',18,TEXT,True,anchor='center',wrap=244)
        detail=self.label(pane,'',13,SOFT,anchor='center',wrap=241)
        if key=='@novidades':
            kind.put('new')
            key='glitch'
        requested=key if key==director.REST or key=='@eventos' else ''
        if requested:key=self.general['quiet_scene'] if requested==director.REST else ''
        if is_queue(key):kind.put('lists')
        selection=[key if key in self.c.cards or is_queue(key) else self.d.choice.card]
        selected=lambda:self.c.cards[first_id(selection[0])]
        state={'start':0,'items':[],'feedback':None,'revision':self.c.revision,'playing':None,'last':None}
        self.gallery_state=state
        state.update(query=query,theme=theme,kind=kind)
        per=12
        def rest_mascot():
            return bool(selection[0]=='lumi' and nap.get() and (where.get()=='quiet' or
                         where.get() in ('multi','all') and director.REST in state['ids']))
        def stop():
            if state['playing']:
                player=state['playing'];state['playing']=None
                if isinstance(player,media.Renderer):player.close()
            state['last']=None
        self.disposers.append(stop)
        def poster():
            if not selection[0]:return
            if rest_mascot():
                from .ambipanel import Preview
                if 'buddy' not in state:state['buddy']=Preview()
                im=state['buddy'].draw(self.c,selected(),self.life_settings,'base',((0,0,0),)*40,1.8,mood='sleep')
            else:im=art.artwork_for(selected())
            self.picture(pics,im,size)
        def preview():
            card=selected()
            if state['playing']:
                stop();poster();play.configure(text='Prévia')
                return
            if card.id=='glitch' and state.get('coupled') and output.get()=='both':
                from . import glitch
                state['playing']=token=object()
                play.configure(text='Pausar')
                start=time.monotonic()
                def paired():
                    if state['playing'] is not token:return
                    if self.top.state() not in ('normal','zoomed') or self.a.lcd.sleep_mode:
                        stop();play.configure(text='Prévia');poster();return
                    im=glitch.preview(time.monotonic()-start,self.life_settings['intensity'])
                    self.picture(pics,im,size,round_lcd=False)
                    self.later_on(64,paired)
                self.say('Prévia nesta janela. A luz do gabinete continua como está.')
                return paired()
            if rest_mascot():
                from .ambipanel import Preview
                sample=state.get('buddy') or Preview()
                state['playing']=sample
                play.configure(text='Pausar')
                start=time.monotonic()
                def sleepy():
                    if state['playing'] is not sample:return
                    if self.top.state() not in ('normal','zoomed'):
                        stop();play.configure(text='Prévia');return
                    im=sample.draw(self.c,card,self.life_settings,'base',((0,0,0),)*40,1.8+time.monotonic()-start,mood='sleep')
                    self.picture(pics,im,size)
                    self.later_on(120,sleepy)
                self.say('Prévia local do repouso. A rotina continua no horário configurado.')
                return sleepy()
            from .layers import Decorator
            scene=card.scene(self.c.root)
            renderer=media.Renderer(lambda:self.a.inputs(panel=scene.face),lambda:scene,
                                     still_media=self.c.still_media,checked_media=self.c.checked_media,
                                     values_only=lambda:self.a.input_values(panel=scene.face))
            state['playing']=renderer
            renderer.stylist=Decorator(self.a,preview=True)
            renderer.notify(restart=True)
            play.configure(text='Pausar')
            self.say('Prévia local em andamento. O LCD continua com a cena atual.')
            def render():
                if state['playing'] is not renderer:return
                if self.top.state() not in ('normal','zoomed') or self.a.lcd.sleep_mode:
                    stop();play.configure(text='Prévia');return
                im,stamp,seq,err=renderer.snapshot
                if err:
                    stop();play.configure(text='Prévia');self.say(err,BAD);return
                if im and seq!=state['last']:
                    state['last']=seq;self.picture(pics,im,size)
                self.later_on(82,render)
            render()
        def mark():
            k=selection[0]
            if is_queue(k):return self.open('listas',queue_name())
            self.c.change(stars=self.c.stars^{k})
            state['revision']=self.c.revision
            filter_items(k)
            self.say('Salvo nos favoritos.' if k in self.c.stars else 'Retirado dos favoritos.')
        play,star=self.buttons(pane,('Prévia',preview),('Favoritar',mark),compact=True)
        self.line(pane,6,6)
        def active_id():
            p=self.d.watch.state.first()
            return p.id if p else ''
        def profiles_here():
            snapshot=self.d.watch.state
            return snapshot.items if snapshot.valid else ()
        def period():
            return hhmm(self.general['quiet_start'])+'–'+hhmm(self.general['quiet_end'])
        def quiet_summary():
            g=self.general
            trigger=(str(g['quiet_mins'])+' min sem uso' if g['quiet_when']==rp.WHEN[0] else
                     'bloqueio ou '+str(g['quiet_mins'])+' min sem uso' if g['quiet_when']==rp.WHEN[4] else g['quiet_when'])
            if not g['quiet_on']:return 'Rotina desativada · só salva a cena.'
            if g['quiet_action']!=rp.ACTIONS[0]:return 'Só salva a cena. A rotina apaga o LCD.'
            return g['quiet_days']+' · '+trigger
        def destinations():
            return {p.id for p in profiles_here()} | director.special(self.c).keys()
        def options():
            current=state.get('active')
            name=idioma.join(crop(self._profile_name(current),27),'  ·  ativo') if current else 'Sem perfil ativo'
            single=[('target',self._profile_name(requested_tag))] if requested_tag and requested_tag!='base' else []
            choices=[] if requested_tag and requested_tag==current and state.get('where') and where.get()!='active' else [('active',name)]
            return [*single,*choices,('multi','Escolher perfis e regras…'),('all','Todos os perfis ('+str(len(profiles_here()))+')'),
                    ('base','Padrão geral'),('now','Só agora · sem salvar'),('timer','Por um tempo…'),
                    ('quiet','Repouso  ·  '+period()),('events','Eventos do Lumen…')]
        def display_tag():
            mode=where.get()
            if mode=='active':return state.get('active')
            if mode=='target':return requested_tag
            if mode=='base':return 'base'
            if mode in ('multi','all') and len(state['ids'])==1:return next(iter(state['ids']))
            return None
        def read_outputs():
            mode=where.get()
            if mode in ('multi','all'):return sorted(state['ids'])
            if mode=='quiet':return [director.REST]
            return [display_tag()] if display_tag() else []
        def scene_options():
            # A saída é determinada pelo conteúdo, pelo destino e pelos
            # controles da música. A luz independente não é reconfigurada.
            name=queue_name()
            ids=[k for k,_ in self.conf['lists'][name]['items']] if name else [selection[0]]
            keys={getattr(getattr(self.c.cards.get(k),'base',None),'id',k) for k in ids}
            targets=read_outputs()
            manual=where.get() in ('timer','now')
            rules=self.life_settings
            bars=self.conf['lumen']
            lights=rules['enabled'] and rules['lights'] and rules['intensity']
            pair=bool(lights and (keys.intersection(faces.HOLIDAYS) or 'glitch' in keys))
            if bars['bars'] and (('musica' in keys and bars['route'] in ps.ROUTES[:2]) or
                    ('spotify' in keys and bars['route']==ps.ROUTES[0] and rules['audio'])):
                pair=True
            if manual and lights and (('lumi' in keys and rules['sync_buddy']) or ('spotify' in keys and rules['sync_music'])):pair=True
            special=any(t.startswith('@') for t in targets)
            profiles=[t for t in targets if not t.startswith('@')]
            signature=(selection[0],where.get(),tuple(targets),self.c.revision)
            if state.get('output_key')!=signature:
                state['output_key']=signature
                seeded=[director.media_rule(self.c,t).get('only_lcd',False) for t in profiles]
                mixed=bool(seeded and any(seeded) and not all(seeded))
                # A escolha explícita permanece ao trocar o destino ou favoritar a cena.
                selected_output=state.get('selected_output')
                default='keep' if mixed else 'lcd' if any(seeded) else 'both'
                output.options(([('keep','Manter por perfil')] if mixed else [])+
                                [('lcd','Só LCD'),('both','LCD + LEDs')],selected_output or default)
            state['coupled']=bool(pair and (profiles or not special))
            show_music=not name and 'musica' in keys and (profiles or not special) and where.get()!='now' and bool(self.conf['named_music'])
            if show_music:
                if not score.widget.winfo_manager():score.widget.pack(fill='x',ipady=self.q(2),pady=(0,self.q(5)))
            else:score.widget.pack_forget()
            state['show_music']=show_music
            if state['coupled']:
                if not output.widget.winfo_manager():output.widget.pack(side='right',fill='x',expand=True,ipady=self.q(2))
                set_text(audience,'Saída',SOFT)
                pair_title='As luzes seguem o efeito da cena.' if 'glitch' in keys or keys.intersection(faces.HOLIDAYS) else 'As luzes seguem os ajustes de música ou mascote.'
                info='A cena mantém a iluminação independente.' if output.get()=='lcd' else 'Cada perfil mantém sua opção de luz.' if output.get()=='keep' else pair_title
                if special:info='A saída vale para os perfis. Eventos e repouso mantêm suas regras de luz.'
            else:
                output.widget.pack_forget()
                label='Só LCD'
                info=''
                if special:
                    if targets==[director.REST]:
                        label='Repouso   ·   LEDs apagados'
                    else:
                        label='Cena do LCD   ·   regras mantidas'
                        if pair:info='Glitch, música e festas podem acompanhar a cena nos LEDs.'
                set_text(audience,label,VIOLET)
            set_text(reason,info)
            if info:
                if not reason.winfo_manager():reason.pack(fill='x',pady=(0,self.q(2)))
            else:reason.pack_forget()
        def policy():
            if not state['coupled'] or output.get()=='keep':return None
            return output.get()=='lcd'
        def changes_for(tags):
            visual=score.get() if state.get('show_music') and score.get() is not None else None
            return director.gallery_edit(self.c,tags,selected(),nap=nap.get(),only=policy(),music=visual,playlist=queue_name())
        def select_mode():
            state['explicit']=True
            state['changed']=False
            mode=where.get()
            if mode in ('all','multi') and not state.get('group'):state['ids']=set()
            if mode=='all':state['ids']={p.id for p in profiles_here()}
            if mode=='events':
                where.put('multi');mode='multi'
                state['ids']=set()
                group.put('lumen')
            else:
                group.put('artemis' if mode=='all' else '')
                if mode=='multi' and not state.get('group'):state['ids']=set()
            if mode=='quiet':nap.set(self.general['quiet_nap'])
            if mode in ('multi','all'):
                state['group']=True
                if lookup.get():lookup.set('')
                else:open_list()
            else:
                state['group']=False
                state['ids']=set()
            redraw()
        def checked(key,var):
            if var.get():state['ids'].add(key)
            else:state['ids'].discard(key)
            where.put('multi')
            state['changed']=False
            redraw()
        def mark_all(value):
            state['ids']={p.id for p in profiles_here()} if value else set()
            where.put('all' if value else 'multi')
            for key,var in checks.items():var.set(key in state['ids'])
            state['changed']=False
            if value:group.put('artemis');lookup.set('')
            redraw()
        def open_list():
            if not state.get('group'):return
            for w in rows.winfo_children():w.destroy()
            checks.clear()
            needle=plain(lookup.get()).strip()
            people=[]
            if group.get()!='lumen':
                people.extend((p.id,idioma.verbatim(p.name),'Ativo' if p.active else idioma.verbatim(p.category),p.active,p.category)
                              for p in sorted(profiles_here(),key=lambda p:not p.active))
            if group.get()!='artemis':
                people.append((director.REST,'Repouso programado · '+period(),'Rotina' if self.general['quiet_on'] else 'Desativado',False,quiet_summary()))
                for r in self.life_settings['rules']:
                    status='Evento' if r['enabled'] and self.life_settings['enabled'] else 'Desativado'
                    people.append(('@'+r['id'],rituais.title(r),status,False,rituais.LABELS[r['when']]+' '+describe(r)))
            def wheel(e):
                if e.delta:
                    scroll.yview_scroll(-int(math.copysign(max(1,abs(e.delta)//24),e.delta)),'units')
                return 'break'
            for key,caption,kind_,is_active,hint in people:
                if group.get()=='selected' and key not in state['ids']:continue
                title=director.lcd_name(self.c,key)
                if needle not in plain(idioma.searchable(caption,kind_,title,hint)):continue
                row=self.row(rows,bottom=3)
                for i,k in enumerate((50,17,33)):row.columnconfigure(i,weight=k,uniform='profile')
                col=self.frame(row,color=PANE);col.grid(row=0,column=0,sticky='nsew')
                marked=self.check(col,crop(caption,40),key in state['ids'],lambda key=key:checked(key,checks[key]))
                checks[key]=marked
                if key.startswith('@'):
                    sub=self.label(col,crop(hint,40),12,SOFT,bottom=5)
                    sub.pack_configure(padx=(self.q(27),self.q(5)))
                    sub.bind('<Button-1>',lambda e,v=marked:v.widget.invoke())
                    sub.bind('<MouseWheel>',wheel)
                marked.widget.pack_configure(padx=(self.q(9),0),pady=self.q(7))
                for j,word in enumerate((crop(kind_,11),crop(title,24)),1):
                    tone=GREEN if j==1 and is_active else WARM if j==1 and kind_=='Desativado' else SOFT if j==1 else TEXT
                    title_label=tk.Label(row,text=word,font=self.font(13,j==1 and is_active),anchor='w',bg=PANE,
                             fg=tone,bd=0,padx=self.q(4),cursor='hand2')
                    title_label.grid(row=0,column=j,sticky='nsew')
                    title_label.bind('<Button-1>',lambda e,v=marked:v.widget.invoke())
                    title_label.bind('<MouseWheel>',wheel)
                marked.widget.bind('<MouseWheel>',wheel)
                def reveal(e):
                    off=e.widget.winfo_rooty()-scroll.winfo_rooty()
                    if off<0:scroll.yview_scroll((off-9)//self.q(8),'units')
                    elif off+e.widget.winfo_height()>scroll.winfo_height():
                        scroll.yview_scroll((off+e.widget.winfo_height()-scroll.winfo_height()+15)//self.q(8),'units')
                marked.widget.bind('<FocusIn>',reveal)
            if not checks:self.hint(rows,'Nenhum destino encontrado.' if people else 'Aguarde a conexão com o Artemis.')
            scroll.yview_moveto(0)
            for w in (scroll,rows):w.bind('<MouseWheel>',wheel)
            if group.get()=='artemis' and not lookup.get():
                if not all_button.winfo_manager():all_button.pack(side='right',before=count,padx=(0,self.q(7)))
            else:all_button.pack_forget()
            redraw()
        def return_to_cards():
            state['group']=False
            redraw()
        def review_list():
            group.put('selected')
            state['group']=True
            if lookup.get():lookup.set('')
            else:open_list()
        def redraw():
            mode=where.get()
            multi=mode in ('multi','all')
            valid=True
            if multi and state['group']:
                if not pool.winfo_manager():
                    r.pack_forget();catalog.pack_forget()
                    tools.pack(fill='x',before=bar,pady=(0,self.q(9)))
                    pool.pack(fill='x')
            else:
                if pool.winfo_manager():
                    pool.pack_forget();tools.pack_forget()
                    r.pack(fill='x',before=bar,pady=(0,self.q(9)));catalog.pack(fill='x')
            if mode=='timer':
                if not length.widget.winfo_manager():length.widget.pack(fill='x',ipady=self.q(3),pady=(0,self.q(5)))
            else:length.widget.pack_forget()
            if multi and not state['group']:
                if not review.winfo_manager():review.pack(fill='x')
            else:review.pack_forget()
            rest=mode=='quiet' or (multi and director.REST in state['ids'])
            if state.get('sleep')!=rest_mascot():
                state['sleep']=rest_mascot()
                stop();play.configure(text='Prévia');poster()
            if rest and selection[0]=='lumi':
                if not nap.widget.winfo_manager():nap.widget.pack(fill='x',pady=self.q(3))
            else:nap.widget.pack_forget()
            if multi:
                n=len(state['ids']);total=len(profiles_here())
                valid=bool(n and state['ids']<=destinations())
                only_profiles=not any(k.startswith('@') for k in state['ids'])
                hidden=len(state['ids']-checks.keys())
                summary=f'{n} de {total} perfis' if only_profiles and group.get()=='artemis' else f'{n} selecionados' if n!=1 else '1 selecionado'
                if hidden and state['group']:summary+=f' · {hidden} fora do filtro'
                set_text(count,summary)
                msg=('Substitui a cena de '+self._profile_name(tuple(state['ids']))+'.' if n>1 else
                     'Substitui '+crop(director.lcd_name(self.c,next(iter(state['ids']))),29)+'.') if n else 'Marque um ou mais destinos.'
                if valid and state['active'] in state['ids'] and not queue_name():msg+=' Exibe agora.'
                if valid and not self.c.follow and any(not k.startswith('@') for k in state['ids']):msg=idioma.join(msg,' Automático desligado.')
                if rest:msg+=' '+quiet_summary().rstrip('.')+'.'
                if not total and group.get()=='artemis' and not n:msg='Sem conexão com o Artemis.'
            elif mode=='quiet':
                msg='Substitui '+crop(director.lcd_name(self.c,director.REST),32)+' no repouso. '+quiet_summary()
            elif mode=='target':
                uid=requested_tag
                current=director.will_display(self.c,self.d.watch.state,self.d.director.exe,uid)
                msg=idioma.join('Substitui ',crop(director.lcd_name(self.c,uid),30),'. ',
                    'Exibe agora.' if current else 'Vale quando o perfil tiver prioridade.' if self.c.follow else 'Automático desligado.')
            elif mode=='active':
                uid=state['active']
                valid=bool(uid)
                if uid:
                    old=crop(director.lcd_name(self.c,uid),32)
                    msg=idioma.join('Substitui ',old,' e exibe agora.')
                    if selection[0] and self.conf['rules'].get(uid,{}).get('scene')==selection[0]:
                        msg='Já salva neste perfil. Aplicar exibe agora.'
                    if not self.c.follow:msg+=' Automático desligado.'
                else:msg='Nenhum perfil ativo. Use Só agora ou escolha um perfil.'
            elif mode=='now':
                msg='Mostra até trocar o perfil. Nada será salvo.' if self.c.follow else 'Mostra nesta sessão, sem mudar os perfis.'
            elif mode=='base':
                msg='Substitui '+crop(director.lcd_name(self.c,'base'),24)+' onde não há cena própria.'
                if self.c.cycling:msg='Substitui a sequência padrão. A lista fica guardada.'
            else:msg='Tem prioridade sobre os perfis. Depois volta ao automático.'
            if queue_name():
                valid=valid and mode in ('active','target','multi','all','base') and not any(t.startswith('@') for t in read_outputs())
                msg='A lista substitui a cena nos destinos escolhidos.' if valid else 'Sequências só podem ser usadas no padrão ou nos perfis.'
            scene_options()
            set_text(note,msg,SOFT if valid else WARM)
            label=('Exibir agora' if mode=='now' else 'Exibir por um tempo' if mode=='timer' else
                   'Salvar no repouso' if mode=='quiet' else 'Definir padrão' if mode=='base' else
                   'Aplicar seleção' if multi else 'Aplicar ao perfil')
            apply.configure(text=label,state='normal' if valid and selection[0] else 'disabled')
        def sync_profiles():
            snapshot=self.d.watch.state
            if state.get('snapshot')==snapshot and state.get('refreshed')==self.c.revision:return
            prev=state.get('active')
            state.update(snapshot=snapshot,active=active_id(),refreshed=self.c.revision)
            mode=where.get() if state.get('explicit') else ('active' if state['active'] else 'now')
            ids={p.id for p in profiles_here()}
            if mode in ('all','multi'):
                if state['ids']-destinations() or (mode=='all' and state['ids']!=ids):
                    state['ids']&=destinations()
                    mode='multi'
                    state['changed']=True
                if state['group']:open_list()
            if prev is not None and prev!=state['active'] and (mode=='active' or where.get()=='active' or state.get('ids')):
                state['changed']=True
            choices=options()
            if where.items!=choices:where.options(choices,mode)
            elif mode!=where.get():where.put(mode)
            redraw()
        def reset_scope():
            state.update(explicit=bool(requested_tag),changed=False,group=False,ids=set())
            where.put('target' if requested_tag and requested_tag!='base' else 'base' if requested_tag else 'active' if state['active'] else 'now')
            redraw()
        def automatic():
            self._automatic_lcd();live()
        def undo_change():
            self._undo_lcd();state['revision']=self.c.revision;live()
        def apply_choice():
            if not selection[0]:return
            card=selected()
            sync_profiles()
            mode=where.get()
            if state.pop('changed',False):
                return self.say('Os perfis mudaram. Confira o destino antes de aplicar.',WARM)
            if mode=='active' and not state['active']:return self.say('Selecione um destino disponível.',WARM)
            if state['playing']:
                stop();poster();play.configure(text='Prévia')
            if apply.cget('state')=='disabled':return
            only=policy()
            if mode=='now':self._choose_lcd(card,only=bool(only))
            elif mode=='timer':
                if self.d.lcd_blocker():return self.say(self.d.lcd_blocker(),WARM)
                if card.kind!='sensor':card.checked(self.c.root)
                self.s.pin(card.id,length.get(),only_lcd=bool(only))
                if state['show_music'] and score.get() is not None:
                    visual=self.conf['named_music'].get(score.get(),self.conf['music'])
                    self.s.audition=(self.s.direct.hold,visual)
                    self.s.saved_key=None
                ok=self.d.show_current()
                self.lcd_message(self.s.direct.until(time.monotonic()) if ok else self.d.status,ok)
            elif mode in ('multi','all'):
                ids=tuple(sorted(state['ids']))
                op.demand(ids and state['ids']<=destinations(),'Confira os destinos marcados antes de aplicar.')
                force=card if state['active'] in ids and not queue_name() else None
                solo=only if only is not None else director.media_rule(self.c,state['active']).get('only_lcd',False) if force else False
                self._store_scene(ids,changes_for(ids),force=force,only=solo)
                reset_scope()
            elif mode=='quiet':
                self._store_scene(director.REST,changes_for(director.REST))
            else:
                uid=display_tag()
                force=card if mode=='active' and not queue_name() else None
                solo=only if only is not None else director.media_rule(self.c,uid).get('only_lcd',False)
                self._store_scene(uid,changes_for(uid),force=force,only=solo)
            state['revision']=self.c.revision
            live()
        state.update(ids=set(),group=False)
        if requested_tag:state['explicit']=True
        where=self.choose(pane,'Aplicar em',options(),('base' if requested_tag=='base' else 'target') if requested_tag else 'active',select_mode)
        extra=self.row(pane)
        length=self.choose(extra,'',DURATION,600)
        review=self.btn(extra,'Conferir seleção',review_list,size=13,compact=True,pady=0)
        nap=self.check(extra,idioma.join('Repouso · ',crop(idioma.verbatim(self.life_settings['nickname']),17),' dormindo'),self.general['quiet_nap'],redraw)
        score=self.choose(extra,'',[(None,'Visual do perfil'),('','Padrão da música'),*personal(sorted(self.conf['named_music']))],
            launch[1] if launch and launch[0]=='musica' else None)
        line_out=self.row(pane,bottom=4)
        audience=self.label(line_out,'',13,VIOLET,True,bottom=0)
        audience.pack_configure(side='left',padx=(0,self.q(9)))
        output=self.choose(line_out,'',[('lcd','Só LCD'),('both','LCD + LEDs')],'both',lambda:change_output())
        output.widget.pack_forget()
        def change_output():
            if output.get()=='keep':state.pop('selected_output',None)
            else:state['selected_output']=output.get()
            if state['playing']:stop();play.configure(text='Prévia');poster()
            redraw()
        explanation=self.row(pane)
        reason=self.hint(explanation,'',254,bottom=2)
        note=self.hint(pane,'',254,bottom=4)
        apply=self.btn(pane,'Aplicar',apply_choice,True,icon='check',size=15,pady=3)
        editor=self.btn(pane,'Personalizar',lambda:self._editor_for(selected())[1](),size=13,compact=True)
        tools=self.frame(self.body)
        self.btn(tools,'‹   Voltar às cenas',return_to_cards,side='left',size=13,pady=0)
        self.label(tools,'Buscar',13,SOFT,True,bottom=0).pack_configure(side='left',padx=(self.q(9),self.q(7)))
        query_box,filter_box=self.split(tools,(5,3),gap=8)
        lookup=self.entry(query_box,'')
        group=self.choose(filter_box,'',[('','Todos os destinos'),('artemis','Perfis do Artemis'),('lumen','Repouso e eventos'),('selected','Só marcados')],'',open_list)
        lookup.trace_add('write',lambda *_:self.call(open_list))
        pool=self.frame(a)
        head=self.row(pool,bottom=8)
        self.btn(head,'Limpar',lambda:mark_all(False),side='right',compact=True,size=13,pady=0)
        all_button=self.btn(head,'Todos do Artemis',lambda:mark_all(True),side='right',compact=True,size=13,pady=0)
        count=self.label(head,'',16,TEXT,True,top=3)
        self.hint(pool,'Só a cena muda. Horários, luzes e exceções por aplicativo são mantidos.',495)
        line=self.row(pool,bottom=4)
        for i,(k,title) in enumerate(((50,'Destino'),(17,'Grupo'),(33,'Cena atual'))):
            line.columnconfigure(i,weight=k,uniform='profile')
            tk.Label(line,text=title,bg=BG,fg=SOFT,font=self.font(12,True),anchor='w').grid(row=0,column=i,sticky='ew',padx=self.q(6))
        wrap=self.row(pool)
        scroll=tk.Canvas(wrap,height=self.q(350 if size==130 else 325),width=1,bg=BG,highlightthickness=0,bd=0,yscrollincrement=self.q(8))
        rail=ttk.Scrollbar(wrap,orient='vertical',command=scroll.yview,style='Lumen.Vertical.TScrollbar')
        rail.pack(side='right',fill='y')
        scroll.configure(yscrollcommand=rail.set)
        scroll.pack(fill='both',expand=True)
        rows=self.frame(scroll)
        window=scroll.create_window(0,0,window=rows,anchor='nw')
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(window,width=e.width))
        rows.bind('<Configure>',lambda e:scroll.configure(scrollregion=scroll.bbox('all')))
        checks={}
        state.update(where=where,length=length,apply=apply,undo=undo,automatic=auto,note=note,back=return_to_cards,
                     checks=checks,lookup=lookup,review=review,group_filter=group,nap=nap,mark_all=mark_all,select_mode=select_mode)
        state.update(apply=apply,output=output,audience=audience,score=score,reason=reason)
        def shortcut(e):
            self.call(apply.invoke)
            return 'break'
        binding=self.top.bind('<Control-Return>',shortcut,add='+')
        self.disposers.append(lambda:self.top.unbind('<Control-Return>',binding))
        tiles=[]
        for i in range(per):
            def pick(ix=i):
                pos=state['start']+ix
                if pos<len(state['items']):choose(state['items'][pos])
            tile=Tile(self,grid,90 if size==130 else 77,pick,subtitle=True)
            tile.live=False
            grid.columnconfigure(i%4,uniform='t',weight=1)
            tile.grid(row=i//4,column=i%4,sticky='new',padx=(self.q(7) if i%4 else 0,0),pady=(0,self.q(9)))
            tiles.append(tile)
        def live():
            sync_profiles()
            displayed,summary=self._scene_output()
            set_text(live_tag,'NO LCD' if displayed else 'LCD',GREEN if displayed else WARM)
            if not self.d.files.busy():set_text(search_hint,crop(summary,67),TEXT)
            for button,visible in ((auto,bool(self.d.manual or self.d.director.hold)),
                                   (undo,self._can_undo_lcd())):
                if visible and not button.winfo_manager():button.pack(side='right',before=live_tag,padx=(0,self.q(6)))
                if not visible and button.winfo_manager():button.pack_forget()
            for i,tile in enumerate(tiles):
                pos=state['start']+i
                tile.state('live',bool(displayed and pos<len(state['items']) and state['items'][pos]==displayed))
            k=selection[0]
            if not k:return
            text='PRÉVIA   ·   REPOUSO' if rest_mascot() else 'NO LCD' if k==displayed else 'PRÉVIA'
            if k==self.c.base.card and not self.c.cycling and not director._media(self.conf['rules'].get('base')):
                text+='   ·   PADRÃO GERAL'
            set_text(tag,text,GREEN if k==displayed and not rest_mascot() else VIOLET)
        def choose(k):
            if selection[0]!=k:state.pop('selected_output',None)
            stop();selection[0]=k;play.configure(text='Prévia')
            if k:state['changed']=False
            for i,tile in enumerate(tiles):
                pos=state['start']+i
                tile.state('chosen',pos<len(state['items']) and state['items'][pos]==k)
            if not k:
                pane.plate.pack_forget()
                apply.configure(state='disabled')
                return
            if not pane.plate.winfo_manager():pane.plate.pack(fill='x')
            card=selected()
            state['sleep']=rest_mascot()
            poster()
            set_text(name,crop(idioma.verbatim(queue_name()) if queue_name() else card.caption,43))
            subtitle=(loops.ESTREIAS[k]+'   ·   '+str(loops.LOOPS[k][2])+' s' if k in loops.ESTREIAS else card.description)
            if queue_name():
                subtitle=idioma.join('Primeira cena   ·   ',card.caption)
                star.configure(text='Editar lista',fg=TEXT)
                editor.pack_forget()
            else:
                star.configure(text='★ Favorito' if k in self.c.stars else 'Favoritar',fg=WARM if k in self.c.stars else TEXT)
                editor.configure(text=self._editor_for(card)[0])
                if not editor.winfo_manager():editor.pack(fill='x',pady=self.q(2))
            set_text(detail,crop(subtitle,62))
            sync_profiles()
            redraw()
        def page(delta=0,focus=None):
            items=state['items'];count=len(items);pages=max(1,(count+per-1)//per)
            pos=items.index(focus)//per if focus in items else max(0,min(pages-1,state['start']//per+delta))
            start=state['start']=pos*per
            show=items[start:start+per]
            for i,t in enumerate(tiles):
                if i>=len(show):t.grid_remove();continue
                t.grid()
                uid=show[i];c=self.c.cards[first_id(uid)]
                if is_queue(uid):t.change(art.artwork_for(c),idioma.verbatim(uid[1:]),'Sequência')
                else:t.change(art.artwork_for(c),c.caption,loops.ESTREIAS.get(c.id,c.category),star=c.id in self.c.stars)
            prev.configure(state='normal' if pos>0 else 'disabled')
            nxt.configure(state='normal' if pos+1<pages else 'disabled')
            set_text(counter,f'{pos+1}  /  {pages}    ·    {count} cenas' if count else '0 resultados')
            if show:empty.pack_forget()
            else:
                set_text(empty,'Nenhuma cena encontrada. Limpe a busca ou escolha outro tema.')
                empty.pack(fill='x',before=nav)
            choose(focus if focus in show else show[0] if show else None)
            live()
        def filter_items(focus=None):
            fields=plain(query.get()).split();f=kind.get();t=theme.get()
            theme.widget.configure(state='disabled' if f=='lists' else 'readonly')
            if f=='lists':
                keys=[':'+name for name in sorted(self.conf['lists'],key=str.casefold) if all(word in plain(name) for word in fields)]
                state.update(start=0,items=keys);page(focus=focus)
                if not keys and not fields:set_text(empty,'Crie uma sequência em Criar no LCD.')
                return
            keys=[]
            from .shelf import highlighted
            keys_in_order=(dict.fromkeys(('glitch','arena_forja','necrose',*loops.ESTREIAS)) if f=='new' else highlighted(self.c.cards,self.c.stars))
            for k in keys_in_order:
                c=self.c.cards.get(k)
                if not c or (t and c.theme!=t):continue
                if f=='stars' and k not in self.c.stars or f=='user' and not c.user:continue
                if f=='mix' and not isinstance(c,library.Composition) or f in ('sensor','video') and c.kind!=f:continue
                if fields:
                    text=plain(idioma.searchable(c.name,c.theme,c.description,loops.keywords(c.id)))
                    if any(s not in text for s in fields):continue
                keys.append(k)
            state.update(start=0,items=keys);page(focus=focus)
        def check():
            live()
            import_title='Interromper' if self.d.files.busy() else 'Importar mídia'
            if import_button.cget('text')!=idioma.tr(import_title):import_button.configure(text=import_title)
            if self.d.files.busy():
                set_text(search_hint,'Importando arquivos… Use Importar mídia para interromper o lote.',WARM)
                return
            view=self.d.page
            info=view.feedback if view else ''
            if state['feedback']!=info and info:
                set_text(search_hint,info,GREEN)
            state['feedback']=info
            if self.c.revision!=state['revision']:
                state['revision']=self.c.revision
                theme.options([('','Todos os temas'),*self.c.themes()],theme.get())
                k=view.imported[0] if view and view.imported and view.imported[0] in self.c.cards else selection[0]
                if k!=selection[0]:theme.put('');kind.put('');query.set('')
                filter_items(k)
        token=[0]
        def edited(*args):
            token[0]+=1;n=token[0]
            self.later_on(140,lambda:filter_items() if n==token[0] else None)
        query.trace_add('write',edited)
        query.widget.bind('<Escape>',lambda e:(query.set(''),'break')[-1])
        self.gallery_fields=(query,theme,kind,selection,play,editor)
        state.update(filter_items=filter_items,tiles=tiles,choose=choose)
        # A galeria aberta pelo menu começa nos destaques. Um atalho
        # intencional ainda pode localizar a cena em outra página.
        filter_items(selection[0] if key else None);self.every(450,check,immediate=False)
        if launch and launch[0]=='@varios':
            where.put('multi');select_mode()
        if requested:
            where.put('quiet' if requested==director.REST else 'events');select_mode()

