"""Eventos do Lumen. A prévia desta página não abre nenhuma saída do gabinete."""
from __future__ import annotations
from uuid import uuid4
from .widgets import *
from . import aurora,rituais as rr,organismo,amostras,vida,optics
from .dials import Dial
from .paisagens import border

TABS=(('regras','Regras'),('festas','Modelos de eventos'),('historico','Atividade'))
TEMPLATES=(
    ('start','Boas-vindas','O mascote acena quando o Lumen abre.'),
    ('birthday','Aniversário','Um bolo, velas e confete na data escolhida.'),
    ('date','Dia especial','Uma mensagem sua no LCD a cada ano.'),
    ('christmas','Natal','Árvore iluminada em 25 de dezembro.'),
    ('year','Ano Novo','Estrelas e confete em 1º de janeiro.'),
    ('rare','Estrela cadente','Uma visita em intervalos de 45 a 135 min de uso.'),
    ('resume','De volta','Uma saudação ao retornar ao Windows.'),
    ('bye','Até logo','Despedida curta ao sair pela bandeja.'),
    ('medal','Conquista','Comemore os marcos da criatura.'),
    ('level','Novo nível','Uma coroa no LCD e confete no gabinete.'))
def new_rule(kind):
    for preset in rr.presets():
        if preset['when']==kind:return dict(preset,id=uuid4().hex,enabled=True)
    name=rr.LABELS[kind]
    arg=datetime.now().strftime('%d/%m') if kind in ('birthday','date') else ''
    if kind=='birthday':
        return rr.make(kind,'Aniversário',arg=arg,effect='Confete',palette='Sakura',seconds=12,priority=85)
    if kind=='resume':return rr.make(kind,'De volta',scene='lumi',effect='Amanhecer',scope=rr.POLICIES[1])
    return rr.make(kind,name,arg=arg)
def describe(r):
    k=r['when']
    if k in ('date','birthday') or k in (*rr.APPS,'signal'):return idioma.verbatim(r['arg'])
    if k in ('profile','leave'):return 'Vínculo por ID do Artemis'
    if k in ('idle','return'):return str(r['value'])+' min'
    if k in rr.SENSORS:return str(r['value'])+(' °C' if k in ('cpu','gpu') else '%')
    if k in ('time','window'):
        return hhmm(r['minute'])+(idioma.local(' a ',' to ',' à ')+hhmm(r['end']) if k=='window' else '')+'  ·  '+r['days']
    return ''
def display_time(sec):
    m=int(sec)//60
    return (str(m//60)+' h ' if m>=60 else '')+str(m%60)+' min'
def display_score(x):
    return str(x)+' XP'
def clear(p):
    for child in p.winfo_children():child.destroy()

class LifePages:
    @property
    def life_settings(self):return self.conf['life']
    def _save_life(self,prefs,msg='Configuração salva neste PC.'):
        self.commit(dict(self.conf,life=prefs),refresh=False,msg=msg)
        self.s.life.next=0.
    def _tab(self,key):
        self.open('eventos',key)
    def _rule_jump(self,kind):
        r=next((x for x in self.life_settings['rules'] if x['when']==kind),None)
        self._tab(('editar',deepcopy(r) if r else new_rule(kind)))
    def _try(self,r,seconds=7):
        r=rr.check_rule(r,self.c.cards)
        self.s.life.demo(r,seconds)
        if not self.a.lcd.active() and r['scene']:
            self.say('O LCD está parado. O teste não liga saídas desligadas.',WARM)
        elif r['effect']!='Sem efeito' and (not self.s.life.aurora.receipt or not self.life_settings['lights']):
            self.say('Prévia por '+str(seconds)+' s. Confira as luzes em Atividade.',WARM)
        else:self.say('Evento por '+str(seconds)+' s. Sua programação volta em seguida.')
    def _cancel_try(self):
        self.s.life.cancel()
        self.say('Teste encerrado. A programação automática voltou.')
    def page_spotify(self,key=None):
        self.life_form={}
        self._life_spotify(key)
    def page_eventos(self,key=None):
        sub=key[0] if isinstance(key,tuple) else key or 'regras'
        self.life_form={}
        row=self.row(self.body,bottom=9)
        for k,title in TABS:
            self.btn(row,title,lambda v=k:self._tab(v),k==sub or (sub=='editar' and k=='regras'),side='left',size=13)
        if sub=='editar':return self._rule_editor(key[1])
        return getattr(self,'_life_'+sub)(key[1] if isinstance(key,tuple) else None)
    def _life_regras(self,key):
        cfg=self.life_settings;rules=cfg['rules'];service=self.s.life
        left,right=self.columns((12,10))
        panel=self.panel(left,'Regras do gabinete','LCD  +  Artemis')
        bar=self.row(panel,bottom=8)
        self.btn(bar,'Nova regra',lambda:self._tab(('editar',rr.make('manual','Minha regra'))),True,side='left')

        box=self.listbox(panel,13,lambda:select())
        self.life_form={'box':box}
        for index_,r in enumerate(rules):
            state='●' if r['enabled'] else '○'
            box.insert('end',idioma.verbatim(f" {state}    {r['priority']:>3}     {crop(rr.title(r),35)}"))
            box.itemconfig(index_,fg=TEXT if r['enabled'] else FAINT)
        def selected():
            return box.curselection()[0] if box.curselection() else -1
        def row_():
            i=selected()
            if i<0:raise ValueError('Escolha uma regra.')
            return rules[i]
        def edit():self._tab(('editar',deepcopy(row_())))
        def change(what):
            r=row_();i=selected();ls=list(rules);focus=r['id']
            if what=='toggle':ls[i]=dict(r,enabled=not r['enabled'])
            elif what=='clone':
                item=dict(r,id=uuid4().hex,name=rr.title(r)[:29].strip()+idioma.tr(' · cópia'),enabled=False)
                ls.insert(i+1,item);focus=item['id']
            elif what=='remove':
                if not self.yes('Excluir a regra “'+r['name']+'”? A cena e os perfis serão mantidos.'):return
                del ls[i];focus=ls[min(i,len(ls)-1)]['id'] if ls else ''
            else:
                j=i+what
                if not 0<=j<len(ls):return
                ls[i],ls[j]=ls[j],ls[i]
            self._save_life(dict(cfg,rules=ls))
            self._tab(('regras',focus))
        self.btn(bar,'Duplicar',lambda:change('clone'),side='left')
        self.btn(bar,'Excluir',lambda:change('remove'),side='left',accent=BAD)
        self.buttons(panel,('Editar',edit,True),('Ligar / parar',lambda:change('toggle')),
                     ('↑',lambda:change(-1)),('↓',lambda:change(1)),compact=True)
        self.hint(panel,'O maior número vence. Em caso de empate, a primeira da lista tem preferência.',414)
        box.bind('<Double-Button-1>',lambda _:self.call(edit))
        box.bind('<Return>',lambda _:self.call(edit))
        detail=self.panel(right,'','Regra selecionada')
        name=self.label(detail,'',18,TEXT,True,wrap=335)
        trigger=self.hint(detail,'',345,tone=VIOLET)
        output=self.hint(detail,'',345)
        def select():
            if selected()<0:return
            r=row_()
            set_text(name,rr.title(r))
            arg=describe(r)
            if r['when'] in ('profile','leave'):
                arg=next((idioma.verbatim(p.name) for p in self.d.watch.state.items if p.id==r['arg']),arg)
            set_text(trigger,idioma.join(rr.LABELS[r['when']],'   ·   ' if arg else '',arg))
            dur=str(r['seconds'])+' s' if r['seconds'] else 'Enquanto durar'
            scene='Manter cena' if not r['scene'] else self.c.cards[r['scene']].caption
            set_text(output,idioma.join(scene,'   ·   ',dur,'\n'+r['effect']+('   /   '+r['palette'] if r['effect']!='Sem efeito' else '')+
                     '\n'+r['scope']+'    ·    '+('Ativa' if r['enabled'] else 'Pausada')))
        self.buttons(detail,('Testar 7 s',lambda:self._try(row_())),('Encerrar',self._cancel_try),compact=True)
        if rules:
            idx=next((i for i,r in enumerate(rules) if r['id']==key),0)
            box.selection_set(idx);box.see(idx);select()
        else:set_text(name,'Crie a primeira regra.')
        settings=self.panel(right,'Controles gerais')
        enabled=self.check(settings,'Ativar eventos do Lumen',cfg['enabled'])
        all_lights=self.check(settings,'Usar todas as luzes do Artemis',cfg['lights'])
        power=self.slider(settings,'Intensidade dos efeitos',cfg['intensity'])
        self.life_form.update(enabled=enabled,lights=all_lights,intensity=power)
        def save():
            self._save_life(dict(cfg,enabled=enabled.get(),lights=all_lights.get(),intensity=power.get()))
            if not enabled.get():self.say('Eventos e integrações pausados. Seus perfis continuam ativos.')
        self.btn(settings,'Salvar controles',save,True)
        status=self.hint(settings,'',340,top=6)
        def report():
            label=service.aurora.status() if service.cfg['lights'] and service.cfg['enabled'] else 'Efeitos do gabinete pausados'
            set_text(status,service.status or label, WARM if service.status else GREEN)
        self.every(950,report)
        self.hint(right,'Os efeitos usam o mapa ativo do Artemis por alguns instantes. Uma cena aplicada manualmente tem prioridade.',383)
    def _profiles(self,current):
        items=[('','Qualquer perfil')]+[(p.id,idioma.verbatim(p.name)) for p in self.d.watch.state.items]
        if current and current not in dict(items):items.append((current,'Ausente  ·  '+current[:8]))
        return items
    def _rule_editor(self,original):
        editing=any(x['id']==original['id'] for x in self.life_settings['rules'])
        head=self.row(self.body,bottom=8)
        self.btn(head,'Salvar regra',lambda:save(),True,side='left')
        self.btn(head,'Testar 7 s',lambda:self._try(read()),side='left')
        self.btn(head,'Encerrar teste',self._cancel_try,side='left')
        self.btn(head,'Cancelar',lambda:self._tab(('regras',original['id'])),side='left')
        left,right=self.columns((1,1))
        first=self.panel(left,'Quando acontecer','Editar regra' if editing else 'Nova regra')
        initial_name=rr.title(original) if editing else idioma.tr(original['name'])
        name=self.entry(first,'Nome',initial_name)
        active=self.check(first,'Regra ativa',original['enabled'])
        kind=self.choose(first,'Gatilho',list(rr.LABELS.items()),original['when'],lambda:fill())
        fields=self.row(first)
        opts={}
        hint=self.hint(first,'',385)
        scope=self.choose(first,'Tela cheia',rr.POLICIES,original['scope'])
        must=self.choose(first,'Exigir também este perfil do Artemis',self._profiles(original['require']),original['require'])
        timing=self.panel(left,'Duração e prioridade')
        u,w=self.split(timing)
        secs=self.entry(u,'Exibir por (s)',original['seconds'])
        priority=self.entry(w,'Prioridade de 1 a 100',original['priority'])
        u,w=self.split(timing)
        delay=self.entry(u,'Esperar antes (s)',original['delay'])
        cooldown=self.entry(w,'Intervalo mínimo (s)',original['cooldown'])
        duration_help=self.hint(timing,'',379,top=4)
        second=self.panel(right,'O que exibir','LCD')
        cards=[('','Manter a cena atual')]+self.cards()
        scene=self.choose(second,'Cena ou mídia',cards,original['scene'],lambda:message_help())
        msg=self.entry(second,'Mensagem opcional',original['message'])
        subtitle=self.hint(second,'',374)
        def message_help():
            applies=scene.get() in ('lumi','recado')
            msg.widget.configure(state='normal' if applies else 'disabled')
            set_text(subtitle,'Deixe vazio para usar a legenda automática. Até 46 caracteres.' if applies else
                     'Use Celebrações ou Mascote para incluir uma mensagem.')
        message_help()
        rgb=self.panel(right,'Efeito temporário','Todas as luzes do Artemis')
        effect=self.choose(rgb,'Movimento',aurora.EFFECTS,original['effect'])
        palette=self.choose(rgb,'Paleta',rr.LIGHT_NAMES,original['palette'],lambda:change_colors())
        custom=self.row(rgb)
        colors=[self.color(p,'',original['colors'][i]) for i,p in enumerate(self.split(custom,(1,1,1)))]
        def change_colors():
            spec=palette.get()
            palette_values=self.s.life.current.colors(spec,original['colors'])
            for i,var in enumerate(colors):
                if spec!='Personalizada':var.set(palette_values[i])
                var.widget.configure(state='normal' if spec=='Personalizada' else 'disabled',disabledforeground='#d9e7ef')
        change_colors()
        amount=self.slider(rgb,'Mistura com o perfil',original['amount'])
        self.hint(rgb,'Use Sem efeito para manter a luz do perfil. O teste usa os valores do editor. O brilho geral continua valendo.',382)
        self.life_form=dict(kind=kind,opts=opts,name=name,enabled=active,scene=scene,message=msg,
                            seconds=secs,priority=priority,delay=delay,cooldown=cooldown,effect=effect,palette=palette,
                            colors=colors,amount=amount,scope=scope,require=must)
        def fill():
            clear(fields);opts.clear()
            k=kind.get();same=k==original['when']
            arg=original['arg'] if same else ''
            help_text=''
            if k in rr.APPS:
                opts['arg']=self.entry(fields,'Nome do executável',arg)
                help_text='Exemplo  jogo.exe. '+('Apenas o programa que está na frente.' if k in ('focus','blur') else
                                                'Vale mesmo com a janela minimizada. A saída ocorre quando a última instância fecha.')
            elif k in ('profile','leave'):
                opts['arg']=self.choose(fields,'Perfil do Artemis',self._profiles(arg)[1:],arg)
                help_text='O vínculo continua válido quando você renomeia o perfil no Artemis.'
            elif k in ('date','birthday'):
                opts['arg']=self.entry(fields,'Dia e mês',arg or datetime.now().strftime('%d/%m'))
                help_text='Use DD/MM. A regra se repete uma vez por ano.'
            elif k=='signal':
                opts['arg']=self.entry(fields,'Nome do sinal local',arg or 'terminou')
                help_text='Exemplo de chamada na pasta do Lumen\npython "Sinal SL.py" terminou'
            elif k in ('idle','return',*rr.SENSORS):
                unit_='Minutos sem atividade' if k in ('idle','return') else 'Limite em %' if 'load' in k else 'Limite em °C'
                opts['value']=self.entry(fields,unit_,original['value'] if same else 5 if k in ('idle','return') else 80)
                help_text='Uso ou temperatura já disponíveis no Lumen. Este aviso é visual.' if k in rr.SENSORS else 'Apenas o tempo sem entrada do mouse e do teclado.'
            elif k in ('time','window'):
                a,b=self.split(fields)
                opts['minute']=self.entry(a,'Horário',hhmm(original['minute']))
                if k=='window':opts['end']=self.entry(b,'Até',hhmm(original['end']))
                opts['days']=self.choose(fields,'Repetir',rr.DAYS,original['days'])
                help_text='Horário local do Windows. Intervalos podem atravessar a meia-noite.'
            elif k=='manual':help_text='Use o botão Testar na lista ou Acionar em Atividade.'
            elif k in rr.SPOTIFY:help_text='Só a sessão do Spotify para Windows. Ative o leitor na aba Spotify.'
            elif k=='bye':help_text='De 1 a 5 s ao sair pela bandeja. O encerramento do Windows segue normal.'
            elif k in ('game','endgame'):help_text='Vale para qualquer aplicativo em tela cheia, incluindo o perfil DisplayLED.'
            else:help_text=next((tip for event,_,tip in TEMPLATES if event==k),'')
            set_text(hint,help_text)
            if k not in rr.PERSIST:
                delay.widget.configure(state='normal');delay.set('0');delay.widget.configure(state='disabled')
                if secs.get() in ('','0') or k=='bye':secs.set('3' if k=='bye' else '7')
                set_text(duration_help,'Evento pontual. Use de 1 a 5 s.' if k=='bye' else 'Evento pontual. Use de 1 a 3600 s. O intervalo evita repetições em sequência.')
            else:
                delay.widget.configure(state='normal')
                set_text(duration_help,'Use 0 s para manter a cena enquanto a condição durar. A espera exige que a condição permaneça ativa.')
        fill()
        def read():
            k=kind.get()
            rule=dict(original,name=original['name'] if editing and name.get()==initial_name else clean(name.get()),enabled=active.get(),when=k,scope=scope.get(),require=must.get(),
                      arg='',message=clean(msg.get()) if scene.get() in ('lumi','recado') else '',scene=scene.get(),
                      seconds=integer(secs,'duração'),priority=integer(priority,'prioridade'),delay=integer(delay,'espera'),
                      cooldown=integer(cooldown,'intervalo'),effect=effect.get(),amount=amount.get(),palette=palette.get(),
                      colors=[c.get() for c in colors] if palette.get()=='Personalizada' else original['colors'])
            for tag,control in opts.items():
                rule[tag]=minutes(control.get()) if tag in ('minute','end') else integer(control,'limite') if tag=='value' else clean(control.get())
            return rr.check_rule(rule,self.c.cards)
        def save():
            rule=read();cfg=self.life_settings
            data=list(cfg['rules'])
            index_=next((i for i,q in enumerate(data) if q['id']==rule['id']),None)
            if index_ is None:data.append(rule)
            else:data[index_]=rule
            self._save_life(dict(cfg,rules=data))
            self._tab(('regras',rule['id']))
            self.say(idioma.join('Regra salva. ',rr.title(rule)))
        self.life_form.update(read=read,save=save,fill=fill)



    def page_ambield(self,key=None):
        self.life_form={}
        self._life_paisagem(key)
    def _life_paisagem(self,key):
        from . import ambipanel as ab,measurements
        cfg=self.life_settings
        existing=next((x for x in cfg['rules'] if x['id']==ab.RULE_ID),None)
        active=bool(existing and existing['enabled'])
        old=existing or rr.presets()[10]
        chosen=old['scene'] if old['scene'] in self.c.cards else cfg['sky']
        from . import director
        linked=self.c.links.get(ab.DISPLAY)
        media=director.media_rule(self.c,ab.DISPLAY)
        normal=media.get('scene') or (self.conf['lists'][media['playlist']]['items'][0][0] if media.get('playlist') else
                 linked.card if linked else self.c.base.card)
        main=self.page=='ambield'
        if main and old==rr.presets()[10]:chosen=normal
        if key in self.c.cards:chosen=key
        source=old['arg'] if old['when']=='profile' else ''
        if main and old==rr.presets()[10]:source=ab.DISPLAY
        left,right=self.columns((10,11))
        live=self.panel(left,'No visor','Prévia  /  Dados de exemplo')
        canvas=self.canvas(live,254,254,CARD)
        desc=self.hint(live,'',340,tone=TEXT)
        real=self.check(live,'Usar as cores atuais do Artemis',False)
        sample=self.check(live,'Comparar a borda na Paleta do jogo',False)
        status=self.hint(live,'',347)
        def demo():
            self._try(rr.make('manual','Prévia do LCD',scene=selected(),effect='Sem efeito'),10)
        self.buttons(live,('Testar no LCD  ·  10 s',demo),('Encerrar',self._cancel_try),compact=True)
        edit=self.panel(right,'Cena de referência','Prévia  /  LCD')
        self.hint(edit,'Escolha uma cena para testar a borda. A Galeria permite aplicá-la ao perfil.',376)
        all_items=ab.items(self.c)
        x,y=self.split(edit,(11,10))
        part=self.choose(x,'Categoria',[ab.ALL,*ab.PARTS],ab.ALL,lambda:refilter())
        query=self.entry(y,'Buscar cena ou dado')
        choice=self.choose(edit,'Cena do LCD',ab.listing(all_items),chosen)
        def selected():
            tag=choice.get()
            op.demand(tag in self.c.cards,'Selecione uma cena. Limpe a busca para ver a lista inteira.')
            return tag
        def refilter(*args):
            items=ab.listing(all_items,part.get(),query.get())
            choice.options(items,choice.get())
            if not items:choice.widget.set(idioma.tr('Nenhuma cena encontrada'))
        query.trace_add('write',refilter)
        def pick(tag):
            part.put(ab.ALL);query.set('')
            choice.put(tag);sample.set(False)
        self.buttons(edit,('FPS',lambda:pick('fluidez')),('Paleta do jogo',lambda:pick('paleta')),('Sistema',lambda:pick('sistema')),compact=True)
        def in_gallery():
            tag=selected()
            dest=ab.DISPLAY
            known=dest in self.c.links or dest in self.conf['rules'] or any(p.id==dest for p in self.d.watch.state.items)
            self.open('galeria',('destino',dest,tag) if known else tag)
        def configure_data():
            tag=selected()
            k=ab.base(self.c.cards[tag]).id
            if k in measurements.INDEX:self.a.edit_palette(trigger.get() or ab.DISPLAY,k)
            elif tag in self.conf['mix']:self.open('camadas',tag)
            elif k=='fluidez':self.open('jogo')
            else:self.gallery(tag)
        def read():
            tag=selected()
            # Uma prévia local não altera uma exceção que estava desligada.
            state=ab.settings(cfg,tag,trigger.get(),automatic.get()) if automatic.get() or active else cfg
            return dict(state,depth=amount.get(),rate=speed.get(),gravity=influence.get(),expansion=expansion.get())
        def save():
            tag=selected()
            self._save_life(read())
            if main:self.open('ambield',tag)
            else:self._tab('paisagem')
            self.say('Ambilight salvo. Os vínculos e as cores dos perfis do Artemis foram preservados.')
        gallery,detail=self.buttons(edit,('Abrir na Galeria',in_gallery),('Configurar dados',configure_data),compact=True)
        border_box=self.panel(right,'Borda de luz','Cores da fan  /  40 pontos')
        expansion=self.choose(border_box,'Aplicar nas demais cenas',rr.EXPANSIONS,cfg['expansion'])
        amount=self.slider(border_box,'Intensidade na borda',cfg['depth'],0,60)
        automatic=self.check(border_box,'Criar exceção de tela cheia',active)
        extra=self.frame(border_box)
        choices=[(ab.DISPLAY,'Artemis   /   DisplayLED - Fullscreen'),('','Qualquer tela cheia ou DisplayLED')]
        choices.extend((i,'Artemis   /   '+name) for i,name in self._profiles(source) if i and i!=ab.DISPLAY)
        trigger=self.choose(extra,'Quando',choices,source)
        if not cfg['enabled']:
            self.hint(extra,'Os eventos estão pausados. Ative-os em Eventos para a troca funcionar.',385,tone=WARM)
            self.btn(extra,'Abrir Eventos',lambda:self._tab('regras'),compact=True)
        note=self.hint(border_box,'',378)
        def toggle(*_):
            if automatic.get():
                extra.pack(fill='x',before=note)
            else:extra.pack_forget()
        automatic.trace_add('write',toggle)
        toggle()
        self.btn(border_box,'Salvar Ambilight',save,True)
        sky=self.panel(left,'Paisagens animadas')
        speed=self.slider(sky,'Velocidade da paisagem',cfg['rate'],35,180)
        influence=self.slider(sky,'Buraco negro  ·  cor do Artemis',cfg['gravity'])
        self.hint(sky,'Em 0%, o disco fica dourado e só o brilho reage. Aumente para tingi-lo com as cores do Artemis.',340)
        self.life_form=dict(read=read,save=save,choice=choice,automatic=automatic,influence=influence,
                            sample=sample,amount=amount,speed=speed,real=real,part=part,query=query,
                            trigger=trigger,pick=pick,filter=refilter,gallery=gallery,extra=extra)
        preview=ab.Preview()
        start=time.monotonic()
        last=[None]
        def render():
            tag=choice.get()
            if tag not in self.c.cards:
                set_text(desc,'Limpe a busca ou escolha outra categoria.',WARM)
                set_text(status,'Sem cena selecionada.')
                canvas.delete('all');last[0]=None
                return
            card=self.c.cards[tag]
            k=ab.base(card).id
            t=time.monotonic()-start
            src=self.a.src.native.latest if real.get() else None
            if src and 0<=src.age<1200:
                px=optics.logical(self.a.mapped(src),self.a.pref.tune)
                info='Cores atuais dos LEDs do Artemis'
            else:
                px=amostras.pixels(t)
                info='Cores de exemplo' if not real.get() else 'Sem leitura recente. Cores de exemplo.'
            if sample.get():info+='   ·   Comparando a borda'
            elif ab.base(card).kind!='sensor':info+='   ·   Miniatura da mídia'
            if last[0]!=(tag,automatic.get(),trigger.get()):
                last[0]=(tag,automatic.get(),trigger.get())
                set_text(desc,idioma.join(crop(card.caption,35),'   /   ',crop(card.description,69)),TEXT)
                action='Editar indicadores' if k in measurements.INDEX else 'Editar camadas' if tag in self.conf['mix'] else 'Ajustes de jogo' if k=='fluidez' else ''
                if action:
                    detail.configure(text=action)
                    if not detail.winfo_manager():detail.pack(side='left',expand=True,fill='x')
                else:detail.pack_forget()
                msg='Ao salvar, a cena de referência terá prioridade sobre o perfil enquanto a regra estiver ativa.' if automatic.get() else 'Salvar ajusta a borda e a paisagem. Os perfis mantêm suas cenas.'
                if k in ('fluidez','paleta'):msg+=' Sem quadros recentes do jogo, o FPS aparece como um traço.'
                set_text(note,msg)
            v=self.c.cards['paleta'] if sample.get() else card
            im=preview.draw(self.c,v,read(),trigger.get() or ab.DISPLAY,px,t)
            self.picture(canvas,im,254)
            set_text(status,info)
        self.every(110,render)
    def _life_criatura(self,key):
        cfg=self.life_settings;s=self.s.life
        left,right=self.columns((10,11))
        card=self.panel(left,'Seu companheiro','Prévia  /  Comportamento')
        canvas=self.canvas(card,236,236,CARD)
        mood=self.choose(card,'Simular na prévia',[('live','Estado atual')]+list(organismo.MOODS.items()),'live')
        cnt=self.label(card,'',15,GREEN,True)
        xp=self.hint(card,'',350)
        self.buttons(card,('Testar 7 s',lambda:self._try(rr.make('manual',self.life_settings['nickname'][:38],scene='lumi',arg=mood.get() if mood.get() in organismo.MOODS else '',effect='Sem efeito'))),
                     ('Ver na Galeria',lambda:self.open('galeria','lumi')),compact=True)
        options=self.panel(right,'Personalidade')
        name=tk.StringVar(options,cfg['nickname'])
        mode=self.choose(options,'Personalidade',rr.PERSONAS,cfg['persona'])
        self.hint(options,'Sereno flutua devagar. Brincalhão é mais ágil. Noturno fica acordado à noite até o PC entrar em repouso.',394)
        a,b=self.split(options)
        rank=s.current.buddy.level
        costume=self.choose(a,'Acessório',[(k,k if j<=rank else k+' · nível '+str(j)) for j,k in enumerate(rr.COSTUMES)],cfg['costume'])
        tint=self.color(b,'Cor principal',cfg['tint'])
        auto=self.check(options,'Reagir ao uso, aos jogos e ao Spotify',cfg['automatic'])
        grow=self.check(options,'Ganhar experiência e liberar itens',cfg['creature'])
        level=self.check(options,'Mostrar nível e progresso no LCD',cfg['level'])
        sync=self.check(options,'Usar as cores do mascote nos LEDs ao aplicar',cfg['sync_buddy'])
        self.hint(options,'O efeito suave pausa durante a tela cheia.',390)
        a,b,c=self.split(options,(1,1,1),gap=8)
        night=self.entry(a,'Anoitecer',hhmm(cfg['night']))
        morning=self.entry(b,'Amanhecer',hhmm(cfg['morning']))
        rest=self.entry(c,'Repouso (min)',cfg['rest'])
        def read():
            return dict(cfg,persona=mode.get(),costume=costume.get(),tint=tint.get(),automatic=auto.get(),
                        creature=grow.get(),nickname=clean(name.get()),level=level.get(),sync_buddy=sync.get(),night=minutes(night.get()),
                        morning=minutes(morning.get()),rest=integer(rest,'repouso'))
        def save():
            data=read()
            if rr.COSTUMES.index(data['costume'])>s.current.buddy.level:raise ValueError('Este item ainda está bloqueado. Experimente na prévia ou escolha Automático.')
            self._save_life(data,'Personalidade salva. A prévia do gabinete usa os ajustes salvos.')
        self.btn(options,'Salvar personalidade',save,True)
        self.btn(options,'Reação à inatividade',lambda:self._rule_jump('idle'),compact=True)
        block=self.panel(right,'Conquistas')
        self.hint(block,'Cada minuto ativo vale 1 XP. Jogar acrescenta 50% e ouvir Spotify acrescenta 35%. O progresso fica neste PC.',394)
        for k,(title,reason,_,_) in organismo.MEDALS.items():
            won=k in s.growth.earned
            self.label(block,('●   ' if won else '○   ')+title+'   ·   '+reason,13,GREEN if won else SOFT,wrap=390)
        def render():
            t=time.monotonic()-start if not self.general['reduce_motion'] else 1.1
            selected=mood.get()
            buddy=s.current.buddy
            if selected=='live':selected=buddy.mood
            nickname=clean(name.get())[:48] or 'Luna'
            tmp=dict(cfg,persona=mode.get(),costume=costume.get(),tint=tint.get(),nickname=nickname,level=level.get())
            outfit=rr.COSTUMES.index(costume.get())
            data=amostras.values(tmp,t,selected,level=buddy.level,fraction=buddy.fraction,
                                 outfit=outfit-1 if outfit else min(buddy.level-1,4))
            self.picture(canvas,dial.draw(data,amostras.pixels(t),t=t),236)
            next_xp=organismo.RANKS[buddy.level] if buddy.level<len(organismo.RANKS) else None
            set_text(cnt,f'Nível {buddy.level}    ·    {buddy.xp} XP'+(f' de {next_xp}' if next_xp else '    ·    Máximo'))
            set_text(xp,'Ativo '+display_time(buddy.active)+'    /    Jogo '+display_time(buddy.game)+'    /    Spotify '+display_time(buddy.music))
        self.life_form=dict(save=save,read=read,mood=mood,mode=mode,name=name,costume=costume,sync=sync)
        dial=Dial('lumi');start=time.monotonic()
        self.every(83 if not self.general['reduce_motion'] else 1200,render)
    def _life_spotify(self,key):
        cfg=self.life_settings;service=self.s.life
        left,right=self.columns((10,11))
        live=self.panel(left,'Spotify para Windows','Prévia  /  Sessão local')
        cv=self.canvas(live,240,240,CARD)
        state=self.label(live,'',15,GREEN,True,anchor='center')
        detail=self.hint(live,'',346)
        example=self.check(live,'Simular uma faixa na prévia',False)
        self.buttons(live,('Testar 7 s',lambda:self._try(new_rule('song'))),
                     ('Ver na Galeria',lambda:self.open('galeria','spotify')),compact=True)
        self.hint(live,'A prévia usa uma faixa fictícia quando o Spotify está fechado. No visor, o Lumen aguarda a sessão real.',345)
        spec=self.panel(right,'Ao ouvir música')
        enabled=self.check(spec,'Ler a sessão do Spotify',cfg['spotify'])
        style=self.choose(spec,'Desenho do visor',rr.SPOTIFY_STYLES,cfg['style'])
        art=self.check(spec,'Exibir a capa e aplicar as cores dela',cfg['cover'])
        artist=self.check(spec,'Mostrar artista',cfg['artist'])
        bar=self.check(spec,'Mostrar progresso se estiver disponível',cfg['progress'])
        sound=self.check(spec,'Usar as bandas da saída de áudio',cfg['audio'])
        sync=self.check(spec,'Sincronizar os LEDs com a música ao aplicar o Spotify',cfg['sync_music'])
        self.hint(spec,'Título e capa vêm do Spotify para Windows. As barras usam a saída do PC enquanto a música toca. Outros sons podem influenciar as barras.',385)
        self.line(spec)
        self.label(spec,'Regras do Spotify',15,TEXT,True)
        slots={}
        for ident,tag in [(4,'Avisar quando mudar de faixa'),(12,'Exibir enquanto tocar'),(5,'Mostrar mudanças de volume'),(6,'Mostrar troca de saída')]:
            found=next((q for q in cfg['rules'] if q['id']==f'{ident:032x}'),None)
            slots[ident]=self.check(spec,tag,bool(found and found['enabled']))
        def read():
            ls=list(cfg['rules'])
            for ident,var in slots.items():
                target=next((q for q in ls if q['id']==f'{ident:032x}'),None)
                if target:ls[ls.index(target)]=dict(target,enabled=var.get())
                elif var.get():ls.append(dict(rr.presets()[ident-1],enabled=True))
            return dict(cfg,style=style.get(),sync_music=sync.get(),audio=sound.get(),spotify=enabled.get(),progress=bar.get(),cover=art.get(),
                        artist=artist.get(),rules=ls)
        def save():
            self._save_life(read())
            self._tab('spotify')
            self.say('Spotify salvo. Os horários e a prioridade ficam em Regras.')
        self.btn(spec,'Salvar Spotify',save,True)
        self.hint(spec,'A iluminação do Spotify e as regras sugeridas respeitam a tela cheia. O Lumen apenas lê os dados de reprodução.',391)
        self.life_form=dict(read=read,save=save,style=style,enabled=enabled,slots=slots,example=example,sync=sync)
        start=time.monotonic();dial=Dial('spotify')
        def render():
            t=time.monotonic()-start
            data=read()
            s=service.player.item
            if example.get() or s.state not in (1,2):
                info=amostras.values(dict(data,enabled=True,spotify=True),t)
                extra='Demonstração com capa e dados fictícios.'
            else:
                ctx=replace(service.current,config=data,song=s)
                audio=self.s.sound() if s.playing and sound.get() else None
                info=media.Values(life=ctx,music=audio)
                extra=crop(s.title or 'Aguardando título',46)
                if s.device:extra+='\n'+crop(s.device,43)
            set_text(state,service.player.status())
            set_text(detail,extra)
            self.picture(cv,dial.draw(info,t=t),240)
        self.every(124,render)



    def _life_festas(self,key):
        x,y=self.columns((10,11))
        live=self.panel(x,'Reação temporária','Nesta janela')
        cv=self.canvas(live,254,254,CARD)
        desc=self.hint(live,'',340)
        box_panel=self.panel(y,'Escolha uma ocasião')
        self.btn(box_panel,'Abrir festas de dia inteiro',lambda:self.open('festas'),compact=True,icon='festas')
        box=self.listbox(box_panel,len(TEMPLATES),lambda:show())
        rows=[]
        for i,(tag,label,tip) in enumerate(TEMPLATES):
            matching=[q for q in self.life_settings['rules'] if q['when']==tag]
            item=next((q for q in matching if q['enabled']),matching[0] if matching else new_rule(tag))
            rows.append(item)
            active=matching and item['enabled']
            box.insert('end',('●   ' if active else '○   ')+label+('   ·   '+item['arg'] if item['arg'] else ''))
            box.itemconfig(i,fg=TEXT if active else FAINT)
        def selected():return box.curselection()[0] if box.curselection() else 0
        def show():
            r=rows[selected()]
            tag,label,tip=TEMPLATES[selected()]
            set_text(desc,label+'\n'+tip+'\n'+r['effect']+'   /   '+r['palette'])
        idx=next((i for i,x in enumerate(TEMPLATES) if x[0]==key),0)
        box.selection_set(idx);show()
        self.buttons(live,('Testar 7 s',lambda:self._try(rows[selected()])),('Encerrar',self._cancel_try),compact=True)
        self.btn(box_panel,'Editar ocasião',lambda:self._tab(('editar',deepcopy(rows[selected()]))),True)
        self.buttons(box_panel,('Novo aniversário',lambda:self._tab(('editar',new_rule('birthday')))),
                     ('Outra data',lambda:self._tab(('editar',new_rule('date')))),compact=True)
        self.hint(box_panel,'O círculo cheio indica uma regra ativa. Personalize a data, a mensagem, as cores e a duração. Para várias datas, crie uma regra para cada uma.',397)
        self.hint(x,'O cartão usa uma data de exemplo. Uma cena personalizada substitui o cartão no teste real. Os efeitos de luz usam a camada do Artemis.',382)
        dial=Dial('recado');buddy=Dial('lumi');start=time.monotonic()
        def render():
            r=rows[selected()];t=time.monotonic()-start
            data=amostras.values(self.life_settings,t,rule=r)
            when=datetime.now()
            if r['when'] in ('date','birthday') and r['arg']:
                day,month=map(int,r['arg'].split('/'))
                try:when=when.replace(day=day,month=month)
                except ValueError:
                    import calendar
                    leap=next(y for y in range(when.year,when.year+9) if calendar.isleap(y))
                    when=when.replace(day=day,month=month,year=leap)
            im=(buddy if r['scene']=='lumi' else dial).draw(data,amostras.pixels(t),when,t)
            self.picture(cv,im,254)
        self.life_form=dict(box=box,show=show)
        self.every(118,render)
    def _life_historico(self,key):
        s=self.s.life;x,y=self.columns((11,10))
        panel=self.panel(x,'Atividade recente','Somente nesta sessão')
        current=self.label(panel,'',18,GREEN,True,wrap=390)
        note=self.hint(panel,'',380)
        self.btn(panel,'Encerrar o evento e voltar',self._cancel_try,compact=True)
        hist=self.listbox(panel,10)
        self.hint(panel,'O registro mostra a hora e o nome da regra que venceu. Ao fechar o Lumen, a lista é apagada.',386)
        status=self.panel(y,'Estado das integrações')
        lights=self.hint(status,'',343)
        display=self.hint(status,'',343)
        audio=self.hint(status,'',343)
        creature=self.hint(status,'',343)
        manual=self.panel(y,'Acionar uma regra')
        actions=[(r['id'],rr.title(r)) for r in s.engine.rules if r['when']=='manual']
        choice=self.choose(manual,'Regra manual',actions)
        def send():
            row=next((r for r in s.engine.rules if r['id']==choice.get()),None)
            if not row:raise ValueError('Crie e ative uma regra manual.')
            if not s.engine.prev or not s.engine.prev.in_scope(row):raise ValueError('A condição de tela ou perfil não foi atendida.')
            s.fire(row)
            self.say('Solicitação recebida. A prioridade da regra continua valendo.')
        if actions:self.btn(manual,'Acionar',send,True)
        else:self.hint(manual,'Crie uma regra com o gatilho Ao acionar manualmente para vê-la aqui.',349)
        self.btn(manual,'Nova regra manual',lambda:self._tab(('editar',new_rule('manual'))))
        self.hint(manual,'Para integrar outro programa, escolha Sinal local. Ele recebe apenas o nome do evento.',343)
        self.btn(manual,'Novo sinal local',lambda:self._tab(('editar',rr.make('signal','Processo concluído',arg='terminou'))),compact=True)
        saved=[None]
        def update():
            action=s.engine.current
            set_text(current,idioma.join('Teste   ·   ' if action.demo else '',rr.title(action.rule)) if action else 'Programação normal')
            message='Sem evento temporário.'
            if action:
                end=max(0,math.ceil(action.end-time.monotonic()))
                message=('Restam '+str(end)+' s' if action.end else 'Enquanto durar a condição')+'   ·   '+action.rule['effect']
            if s.plus.direct.hold:message='Cena aplicada manualmente. Use Voltar ao automático em Controles rápidos.'
            set_text(note,s.status or message)
            latest=tuple(s.engine.log)
            if saved[0]!=latest:
                saved[0]=latest
                hist.delete(0,'end')
                for stamp,name,demo in latest:
                    hist.insert('end',stamp+'    '+('Teste  ·  ' if demo else '')+crop(name,32))
            ack=s.aurora.receipt
            text=s.aurora.status()
            if ack:text+='\n'+str(ack.count)+' quadros com efeito no Artemis'
            set_text(lights,text,GREEN if ack else WARM)
            lcd=self.a.lcd
            text='LCD   /   '+lcd.status
            if lcd.active() and not lcd.simulation:
                text+='\n'+str(lcd.sent)+' quadros enviados   ·   '+str(lcd.replies)+' respostas USB'
            set_text(display,text)
            set_text(audio,'Spotify    /    '+s.player.status())
            set_text(creature,idioma.join(idioma.verbatim(s.current.buddy.name),'    /    ',organismo.MOODS[s.current.buddy.mood],
                     '    /    Nível '+str(s.current.buddy.level)))
        self.life_form=dict(manual=choice,fire=send,hist=hist)
        self.every(650,update)

