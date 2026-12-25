"""Painel diário, perfis, programação e hábitos de uso."""
from .widgets import *
from . import director,measurements,ambient

DURATION=[(600,'Por 10 minutos'),(3600,'Por 1 hora'),(0,'Até fechar o jogo'),(-1,'Até voltar ao automático')]
def clock_text(value):
    return str(value)+'%' if value else 'mantido'

class DailyPages:
    def page_controles(self,key):
        x,y=self.columns((10,11))
        live=self.panel(x,'Cena atual','LCD  /  400 × 400')
        display=self.canvas(live,223,223,CARD)
        view=self.label(live,'',18,TEXT,True,anchor='center')
        owner=self.label(live,'',14,GREEN,True,anchor='center')
        why=self.hint(live,'',355,top=6)
        self.buttons(live,('‹   Anterior',lambda:self.s.event('back')),('Próxima   ›',lambda:self.s.event('forward')))
        auto=self.btn(live,'Voltar ao automático',self._automatic_lcd)
        pick=self.panel(y,'Nesta sessão')
        self.btn(pick,'Trocar cena na Galeria',lambda:self.open('galeria',self.d.choice.card),True,icon='galeria')
        self.line(pick)
        self.label(pick,'Brilho temporário',15,TEXT,True)
        led,lcd=self.split(pick)
        ledval=self.label(led,'',13,SOFT)
        lcdval=self.label(lcd,'',13,SOFT)
        for col,what in ((led,'led'),(lcd,'lcd')):
            self.buttons(col,('−',lambda k=what:self.s.event(k+'-')),('+',lambda k=what:self.s.event(k+'+')),compact=True)
        self.btn(pick,'Usar brilho do perfil',lambda:self.s.event('normal'),compact=True)
        health=self.panel(y,'Conexão e proteção')
        state=self.label(health,'',14,GREEN,True)
        note=self.hint(health,'',395)
        self.buttons(health,('Diagnóstico',lambda:self.open('diagnostico')),('Proteção',lambda:self.go_home(3)))
        previous=[None]
        def refresh():
            a=self.a;d=self.d;s=self.s
            im,_,seq,bad=a.renderer.snapshot
            name=self.c.cards.get(d.choice.card)
            if name and (a.lcd.owns_video() or im is None and a.renderer.paused):
                thumb=('miniatura',name.id,self.c.revision)
                if previous[0]!=thumb:
                    from .pages_editor import design,DEMO,EXAMPLE_PX,EXAMPLE_STATS
                    from .layers import draw
                    from datetime import datetime
                    comp=isinstance(name,library.Composition)
                    pic=design(self.c,name.base if comp else name)
                    if comp:pic=draw(pic,self.conf['mix'][name.id]['layers'],DEMO,EXAMPLE_PX,datetime.now(),EXAMPLE_STATS)
                    self.picture(display,pic,223);previous[0]=thumb
            elif im is not None and previous[0]!=seq:
                self.picture(display,im,223);previous[0]=seq
            elif im is None and previous[0]!=-1:
                if previous[0] is not None:display.delete('frame')
                waiting=Image.new('RGB',(223,223),PANE)
                self.picture(display,waiting,223)
                previous[0]=-1
            set_text(view,crop(name.caption if name else 'Escolha manual',34))
            set_text(owner,crop(d.name(),50))
            explanation=director.resolve(self.c,d.watch.state,s.direct.exe).reason
            if s.direct.hold:explanation='Ao voltar ao automático    '+explanation
            elif d.manual:explanation='Escolha manual. No automático    '+explanation
            if s.direct.pending:explanation='Aguardando a troca de perfil. '+explanation
            if isinstance(previous[0],tuple):explanation='Miniatura    ·    '+explanation
            set_text(why,bad or explanation,WARM if bad else SOFT)
            set_text(ledval,'SL   '+str(s.target)+'%')
            set_text(lcdval,'LCD   '+clock_text(a.lcd.light))
            set_text(state,crop(a.lcd.status,34)+'    ·    '+('Núcleo' if a.control.connected else 'Lumen'))
            msg=getattr(a.control,'service_issue','') or getattr(a.control,'note','') or a.lcd.detail or 'Abra Proteção para consultar o estado do controlador.'
            alert=getattr(d.notices,'active',None)
            if getattr(alert,'advice',None):msg=alert.advice
            set_text(note,crop(str(msg),129),WARM if alert or a.lcd.status=='Tela suspensa' or getattr(a.control,'service_issue','') else SOFT)
        self.every(220,refresh)
    def page_perfis(self,key):
        """Uma linha por origem. O conteúdo é escolhido e aplicado somente na Galeria."""
        from tkinter import ttk as native
        from .pages_home import Art
        from .shelf import plain
        from .cards import fit
        from tkinter.font import Font
        art=Art(self)
        first=self.d.watch.state.first()
        target=key if isinstance(key,str) and not key.startswith('@') else first.id if first else 'base'
        scope=tk.StringVar(self.body,target)
        state={'context':None,'rows':(), 'loading':False,'more':False, 'active':set()}
        x,y=self.columns((13,10))
        panel=self.panel(x,pad=14)
        head=self.row(panel,bottom=6)
        self.btn(head,'Vários perfis…',lambda:self.open('galeria',('@varios',self.d.choice.card)),side='right',size=13,compact=True,pady=0)
        title=self.label(head,'Vínculos',18,TEXT,True,top=3)
        query=self.entry(panel,'')
        self.hint(panel,'Busque por perfil, aplicativo, cena ou efeito.',393,bottom=7)
        host=self.row(panel)
        style=native.Style(self.top)
        sty='LumenLinks.Treeview'
        ft=Font(self.top,font=self.font(13))
        style.configure(sty,background=CARD,fieldbackground=CARD,foreground=TEXT,font=self.font(13),rowheight=self.q(35),borderwidth=0,relief='flat')
        style.layout(sty,[('Treeview.treearea',{'sticky':'nswe'})])
        style.configure(sty+'.Heading',font=self.font(12,True),foreground=SOFT,background=PANE,borderwidth=0,padding=(self.q(4),self.q(6)))
        style.map(sty+'.Heading',background=[('active',PANE)])
        style.map(sty,background=[('selected','#39325c')],foreground=[('selected','#f5efff')])
        short=self.normal_size[1]<self.q(780)
        table=native.Treeview(host,columns=('profile','lcd','led'),show='headings',selectmode='browse',
                              height=8 if short else 10,style=sty,takefocus=True)
        for k,title_ in zip(('profile','lcd','led'),('Perfil ou aplicativo','Cena do LCD','LEDs')):
            table.heading(k,text=idioma.tr(title_),anchor='w')
            table.column(k,stretch=False,width=self.q(90),minwidth=self.q(25),anchor='w')
        rail=ttk.Scrollbar(host,orient='vertical',command=table.yview,style='Lumen.Vertical.TScrollbar')
        rail.pack(side='right',fill='y')
        table.configure(yscrollcommand=rail.set)
        table.pack(fill='both',expand=True)
        table.tag_configure('active',foreground=GREEN)
        table.tag_configure('muted',foreground=FAINT)
        desc=self.hint(panel,'',415,top=8,bottom=0)
        bar=self.row(panel,top=7)
        undo=self.btn(bar,'Desfazer',lambda:undo_change(),side='right',size=13,compact=True,pady=0)
        self.btn(bar,'Automático e atrasos',lambda:toggle_auto(),side='left',size=13,compact=True,pady=0)
        auto_box=self.panel(x,'Troca automática')
        follow=self.check(auto_box,'Acompanhar perfis do Artemis',self.c.follow)
        auto=self.check(auto_box,'Usar vínculos de iluminação',self.conf['lumen']['auto'])
        self.hint(auto_box,'Essas opções valem para todos os perfis. Uma luz fixa tem prioridade sobre os vínculos.',382)
        u,v=self.split(auto_box)
        enter=self.entry(u,'Entrada  ·  ms',self.general['enter'])
        leave=self.entry(v,'Saída  ·  ms',self.general['leave'])
        self.btn(auto_box,'Salvar troca automática',lambda:save_auto(),True)
        auto_box.plate.pack_forget()
        def toggle_auto():
            if auto_box.plate.winfo_manager():auto_box.plate.pack_forget()
            else:
                auto_box.plate.pack(fill='x')
                self.later_on(12,lambda:self.canvas_area.yview_moveto(1))
        right=self.panel(y,pad=15)
        flag=self.label(right,'',12,GREEN,True,anchor='center',bottom=4)
        caption=self.label(right,'',18,TEXT,True,wrap=319,anchor='center',bottom=8)
        size=128 if short else 152
        pics=self.canvas(right,size,size,CARD)
        target_label=self.label(right,'',17,TEXT,True,anchor='center',wrap=306,bottom=3)
        note=self.hint(right,'',324,bottom=6)
        choose=self.btn(right,'Trocar cena na Galeria',lambda:select_scene(),True,icon='galeria')
        self.line(right,6,6)
        status=self.label(right,'',13,SOFT,wrap=320,bottom=5)
        more=self.btn(right,'Ajustar perfil',lambda:expand(),size=13,compact=True)
        extras=self.panel(y,'Ajustes do perfil')
        light=self.choose(extras,'Efeito de LED salvo',[('','Automático'),*personal(sorted(self.conf['lumen']['book'],key=str.casefold))])
        self.hint(extras,'Automático mantém a iluminação que já acompanha o Artemis. Crie efeitos no editor de LEDs.',316)
        app=self.entry(extras,'Exceção por aplicativo  ·  opcional','')
        self.hint(extras,'Esta exceção depende do perfil do Artemis. Para configurar um jogo independentemente do perfil, use Por aplicativo.',318)
        self.btn(extras,'Por aplicativo',lambda:self.open('aplicativos',app.get().strip().casefold()),compact=True)
        u,v=self.split(extras)
        bright=self.choose(u,'Brilho do LCD',brightness(op.LIGHTS))
        style_box=self.choose(v,'Estilo dos dados',[('','Do modelo'),*personal(self.conf['styles'])])
        hours=self.check(extras,'Aplicar brilho por horário',True)
        align=self.check(extras,'Alinhar o anel do LCD com a SL',False)
        pulse=self.check(extras,'Pulsar a borda ao som da música',False)
        save_button=self.btn(extras,'Salvar ajustes do perfil',lambda:save(),True)
        self.buttons(extras,('Editar dados',lambda:data()),('Calibrar a SL',lambda:self.open('ambilight',scope.get())),compact=True)
        inherit=self.btn(extras,'Herdar cena',lambda:original(),compact=True)
        remove_button=self.btn(extras,'Remover ajustes',lambda:remove(),compact=True,accent=WARM)
        extras.plate.pack_forget()
        def expand(show=None):
            state['more']=not state['more'] if show is None else show
            if state['more']:
                extras.plate.pack(fill='x',pady=(0,self.q(14)))
                self.later_on(12,lambda:self.canvas_area.yview_moveto(1))
            else:extras.plate.pack_forget()
            more.configure(text='Ocultar ajustes' if state['more'] else 'Ajustar perfil')
        def item(tag):
            pid=tag.partition('|')[0]
            rule=director.media_rule(self.c,tag)
            if rule.get('playlist'):return ':'+rule['playlist']
            if rule.get('scene'):return rule['scene']
            if pid in self.c.links:return self.c.links[pid].card
            if self.c.cycling and self.c.slots:return self.c.slots[0].card
            return self.c.base.card
        def name_of(tag):
            name=self._profile_name(tag)
            if tag not in state['known'] and tag!='base' and '|' not in tag:
                return idioma.join(name,'  ·  ',idioma.verbatim(tag[:8]))
            return name
        def effects(tag):
            binds=self.conf['lumen']['bindings']
            for k in (tag,tag.partition('|')[0],'base'):
                if k in binds:return idioma.verbatim(binds[k])
            return idioma.tr('Automático')
        def active(tag):
            parent,_,exe=tag.partition('|')
            return parent in state['active'] and (not exe or exe==self.d.director.exe.casefold())
        def refresh_rows(*_):
            people=list(dict(self.tags()))
            if scope.get() not in people and scope.get() in state['known']:people.append(scope.get())
            people.sort(key=lambda t:(not active(t),t!='base'))
            words=plain(query.get()).split()
            rows=[]
            for tag in people:
                name=name_of(tag);lcd=director.lcd_name(self.c,tag);led=effects(tag)
                if words and not all(s in plain(idioma.searchable(name,lcd,led,state['known'].get(tag,''))) for s in words):continue
                rows.append((tag,('●  ' if active(tag) else '')+str(name),lcd,led))
            state['rows']=rows
            set_text(title,idioma.join('Vínculos','   ·   ',str(len(rows))))
            set_text(desc,'Nenhum destino encontrado.' if not rows else '●  Perfil ativo no Artemis' if self.d.watch.state.valid else 'Artemis desconectado. Vínculos salvos neste PC.')
            fit_rows()
        def fit_rows(e=None):
            w=max(self.q(255),table.winfo_width()-2)
            widths=(int(w*.425),int(w*.33),w-int(w*.425)-int(w*.33))
            data=state['rows']
            stamp=(widths,tuple(data),scope.get())
            if stamp==state.get('table'):return
            state['table']=stamp
            for k,col in zip(('profile','lcd','led'),widths):table.column(k,width=col)
            if table.get_children():table.delete(*table.get_children())
            for tag,*labels in data:
                tone='active' if active(tag) else 'muted' if '|' in tag else 'normal'
                args=[fit(ft,idioma.verbatim(label),col-self.q(12)) for col,label in zip(widths,labels)]
                table.insert('','end',iid=tag,values=args,tags=(tone,))
            if table.exists(scope.get()):
                table.selection_set(scope.get());table.focus(scope.get());table.see(scope.get())
        def values():
            return (app.get(),light.get(),bright.get(),style_box.get(),hours.get(),align.get(),pulse.get())
        def load(tag=None):
            tag=tag or scope.get()
            scope.set(tag);self.last_scope=self.last_key=tag
            pid,_,exe=tag.partition('|')
            rule=op.pick(self.conf,'rules',tag,op.RULE)
            app.set(exe);app.widget.configure(state='readonly' if exe else 'normal')
            light.put(self.conf['lumen']['bindings'].get(tag,''))
            bright.put(rule['lcd']);style_box.put(rule['style'])
            hours.set(rule['hours']);align.set(rule['ring']);pulse.set(rule['beat'])
            state['initial']=values()
            label=director.lcd_name(self.c,tag)
            set_text(caption,name_of(tag))
            set_text(target_label,label)
            key=item(tag)
            preview=self.conf['lists'][key[1:]]['items'][0][0] if key.startswith(':') else key
            state['key']=preview
            self.picture(pics,art.artwork_for(self.c.cards[preview],pid if pid!='base' else paleta.BASE),size)
            override=director._media(self.conf['rules'].get(tag))
            legacy=tag in self.c.links
            own=override or legacy or tag=='base'
            why='Primeira cena da sequência' if key.startswith(':') else 'Cena própria' if own else 'Herda a escolha do perfil' if exe else 'Usa o padrão geral'
            if director.media_rule(self.c,tag).get('only_lcd'):why=idioma.join(why,'   ·   ','Só LCD')
            set_text(note,why)
            pin=self.conf['lumen']['pin']
            text=idioma.join('LEDs','   ·   ',effects(tag))
            if pin:text=idioma.join(text,'\n','Luz fixa   ·   ',idioma.verbatim(pin))
            if not self.conf['lumen']['auto']:text=idioma.join(text,'\n','Vínculos de iluminação desligados.')
            if not self.c.follow:text=idioma.join(text,'\n','Acompanhamento de cenas desligado')
            set_text(status,text)
            has_rule=tag in self.conf['rules'] or tag in self.conf['lumen']['bindings']
            remove_button.configure(state='normal' if has_rule else 'disabled')
            inherit.configure(text='Restaurar vínculo anterior' if legacy and override else 'Herdar cena',
                state='normal' if (tag!='base' and own or tag=='base' and override) else 'disabled')
            fresh_flag()
        def fresh_flag():
            tag=scope.get()
            live=director.destination(self.c,self.d.watch.state,self.d.director.exe,tag)[0]
            set_text(flag,'NO LCD' if live and not (self.d.manual or self.d.director.hold or self.d.director.event or self.d.director.rest) and (self.a.lcd.active() or self.d.live.busy()) else 'Ativo no Artemis' if active(tag) else 'PRÉVIA',GREEN if live else VIOLET)
        def select_scene():
            tag=scope.get()
            if values()!=state['initial']:
                if not self.yes('Salvar os ajustes deste perfil antes de escolher a cena?'):return
                save()
                tag=scope.get()
            self.open('galeria',('destino',tag,item(tag)))
        def chosen(e=None):
            ids=table.selection()
            if not ids or ids[0]==scope.get():return
            if values()!=state['initial'] and not self.yes('Descartar as alterações não salvas deste perfil?'):
                if table.exists(scope.get()):table.selection_set(scope.get())
                return
            load(ids[0])
        def changed(tag):
            state['context']=None
            if tag not in dict(self.tags()):tag=tag.partition('|')[0]
            if tag not in dict(self.tags()):tag='base'
            scope.set(tag)
            current()
            load()
        def save_auto():
            changed_follow=follow.get()!=self.c.follow
            g=dict(self.general,enter=integer(enter,'Entrada'),leave=integer(leave,'Saída'))
            changes=dict(studio=dict(self.conf,general=g,lumen=dict(self.conf['lumen'],auto=auto.get())),follow=follow.get())
            self._store_scene('base',changes,activate=changed_follow)
            self.say('Troca automática salva.')
            changed(scope.get())
        def save():
            pid,sep,_=scope.get().partition('|')
            exe=clean(app.get()).casefold()
            tag=pid+('|'+exe if exe else '')
            op.scope(tag)
            if tag!=scope.get() and (tag in self.conf['rules'] or tag in self.conf['lumen']['bindings']):
                raise ValueError('Esta exceção já existe. Selecione a linha correspondente.')
            if sep and tag!=scope.get():raise ValueError('Escolha o perfil principal para criar uma exceção.')
            rule=dict(op.pick(self.conf,'rules',tag,op.RULE))
            if tag not in self.conf['rules']:
                rule.update(scene='',playlist='')
                rule.pop('only_lcd',None)
            rule.update(lcd=bright.get(),style=style_box.get(),ring=align.get(),beat=pulse.get(),hours=hours.get())
            bindings=dict(self.conf['lumen']['bindings'])
            if light.get():bindings[tag]=light.get()
            else:bindings.pop(tag,None)
            rules=dict(self.conf['rules']);rules[tag]=rule
            config=dict(self.conf,rules=rules,lumen=dict(self.conf['lumen'],bindings=bindings))
            self._store_scene(tag,dict(studio=config),activate=False)
            self.say('Ajustes do perfil salvos. A cena foi mantida.')
            query.set('')
            changed(tag)
        def undo_change():
            self._undo_lcd()
            follow.set(self.c.follow);auto.set(self.conf['lumen']['auto'])
            enter.set(self.general['enter']);leave.set(self.general['leave'])
            changed(scope.get())
        def original():
            tag=scope.get()
            changes={}
            rule=self.conf['rules'].get(tag)
            if director._media(rule):
                val=dict(rule,scene='',playlist='');val.pop('only_lcd',None)
                changes['studio']=op.tweak(self.conf,'rules',tag,None if val==op.RULE else val)
            elif tag in self.c.links:
                if not self.yes('Remover o vínculo anterior e voltar a usar a cena geral?'):return
                bindings=dict(self.c.links);bindings.pop(tag)
                changes['links']=bindings
            if changes:self._store_scene(tag,changes);changed(tag)
        def remove():
            tag=scope.get()
            if not self.yes('Retirar os ajustes de LCD e o vínculo de luz de '+self._profile_name(tag)+'? A escolha original da biblioteca será preservada.'):return
            data=op.tweak(self.conf,'rules',tag,None)
            data['lumen']['bindings'].pop(tag,None)
            self._store_scene(tag,dict(studio=data));changed(tag)
        def data():
            pid=scope.get().partition('|')[0]
            k=state['key'];card=self.c.cards.get(k)
            if isinstance(card,library.Composition):k=card.base.id
            op.demand(k in measurements.INDEX,'Selecione um painel com dados editáveis, como Paleta do jogo.')
            self.a.edit_palette(paleta.BASE if pid=='base' else pid,k)
        def current():
            snap=self.d.watch.state
            stamp=(snap,self.d.director.exe,self.c.revision)
            if stamp!=state['context']:
                state['context']=stamp
                state['active']={p.id for p in snap.items if p.active and snap.valid}
                state['known']={p.id:p.category for p in snap.items}
                refresh_rows()
            fresh_flag()
            available='normal' if self._can_undo_lcd() else 'disabled'
            if undo.cget('state')!=available:undo.configure(state=available)
        self.profile_form=dict(scope=scope,app=app,light=light,save=save,load=load,remove=remove,
                               follow=follow,enter=enter,leave=leave,bright=bright,style=style_box,hours=hours,
                               align=align,pulse=pulse,undo=undo,notice=note,target=target_label,button=save_button,choose=choose,
                               table=table,query=query,expand=expand,auto=auto,save_auto=save_auto,inherit=inherit)
        query.trace_add('write',lambda *_:self.call(refresh_rows))
        table.bind('<Configure>',lambda e:self.call(fit_rows))
        table.bind('<<TreeviewSelect>>',lambda e:self.call(chosen))
        table.bind('<Return>',lambda e:self.call(select_scene))
        table.bind('<Double-Button-1>',lambda e:self.call(select_scene) if table.identify_row(e.y) else None)
        self.every(700,current)
        load()
        if key=='@auto':toggle_auto()
        if key=='@extras':expand(True)

    def page_listas(self,key):
        from . import loops
        x,y=self.columns()
        left=self.panel(x,'Minha sequência')
        items=[]
        def names():return [('','＋   Nova sequência'),*personal(sorted(self.conf['lists']))]
        which=self.choose(left,'Editar',names(),key,lambda:load())
        name=self.entry(left,'Nome da sequência')
        box=self.listbox(left,9,on=lambda:selected())
        details=self.label(left,'',13,GREEN)
        def position():
            row=box.curselection()
            return row[0] if row else -1
        def display(i=0):
            box.delete(0,'end')
            for n,(k,t) in enumerate(items):
                box.insert('end',idioma.join(f'{n+1:02d}    {program.duration(t)}    ',crop(self.c.cards[k].caption,31)))
            if items:
                i=max(0,min(i,len(items)-1));box.selection_set(i);box.see(i)
            set_text(details,str(len(items))+' cenas    ·    '+program.duration(sum(t for k,t in items))+' por ciclo')
        def selected():
            i=position()
            if i>=0:
                card.put(items[i][0]);value.set(str(items[i][1]));units.put(1)
        def move(inc):
            i=position()
            if i<0:return
            if inc==0:items.pop(i)
            elif 0<=i+inc<len(items):items.insert(i+inc,items.pop(i))
            display(i+inc)
        self.buttons(left,('Subir',lambda:move(-1)),('Descer',lambda:move(1)),('Remover',lambda:move(0)),compact=True)
        shuffle=self.check(left,'Embaralhar sem repetir na volta',False)
        remember=self.check(left,'Retomar a posição ao reabrir',True)
        packs={'jogos':('Jogos',loops.JOGOS_NOVOS),'cinema':('Cinema e séries',loops.CINEMA),
               'novas':('Novidades',tuple(loops.ESTREIAS)),'todos':('Todos os jogos',tuple(loops.ARENA))}
        left2=self.panel(x,'Coleções')
        collection=self.choose(left2,'',[(k,f'{label}   ·   {len(ids)} cenas') for k,(label,ids) in packs.items()],'jogos')
        def append_pack():
            label,ids=packs[collection.get()]
            used={k for k,_ in items}
            new=[[k,loops.LOOPS[k][2]] for k in ids if k not in used]
            if not new:return self.say('Todas as cenas desta coleção já estão na lista.',SOFT)
            op.demand(len(items)+len(new)<=150,'A lista comporta até 150 cenas. Remova alguns itens ou crie outra lista.')
            if not items and not name.get().strip() and label not in self.conf['lists']:name.set(idioma.tr(label))
            start=len(items)
            items.extend(new)
            display(start)
            self.say(str(len(new))+' cenas incluídas no rascunho. Use Salvar lista para guardar.',GREEN)
        self.btn(left2,'Adicionar à lista',append_pack,compact=True)
        self.hint(left2,'Uma volta por vídeo. Cenas já incluídas mantêm a duração escolhida.',354)
        right=self.panel(y,'Duração de cada cena')
        card=self.choose(right,'Cena',self.cards(),self.d.choice.card)
        a,b=self.split(right)
        value=self.entry(a,'Duração','30')
        units=self.choose(b,'Unidade',[(1,'Segundos'),(60,'Minutos'),(-1,'Voltas do vídeo')],1)
        def append(update=False):
            k=card.get();scale=units.get();n=integer(value,'duração')
            op.demand(n>0,'Escolha uma duração positiva.')
            if scale<0:
                art=self.c.cards[k]
                op.demand(art.kind in ('video','gif'),'Use voltas com uma animação ou um vídeo.')
                scale=media.clip_length(art.path(self.c.root))
                op.demand(scale>0,'Duração indisponível. Use segundos.')
            sec=round(n*scale)
            op.number(sec,3,86400)
            i=position()
            if update and i>=0:items[i]=[k,sec];display(i)
            else:items.append([k,sec]);display(len(items)-1)
        self.buttons(right,('Adicionar',append,True),('Substituir',lambda:append(True)))
        self.hint(right,'Cada item dura de 3 segundos a 24 horas. O tempo de uma volta é arredondado para o segundo mais próximo.',367)
        dest=self.panel(y,'Salvar sequência')
        self.hint(dest,'Na Galeria, use o filtro Sequências para vincular uma lista ao padrão ou aos perfis.',367)
        def load():
            k=which.get()
            original=self.conf['lists'].get(k,dict(items=[],shuffle=False,remember=True))
            name.set(k)
            items[:]=deepcopy(original['items'])
            shuffle.set(original['shuffle']);remember.set(original['remember'])
            display()
        def save():
            k=clean(name.get())
            op.name(k)
            if k!=which.get() and k in self.conf['lists']:raise ValueError('Escolha outro nome ou abra a lista existente.')
            data=op.tweak(self.conf,'lists',k,dict(items=deepcopy(items),shuffle=shuffle.get(),remember=remember.get()))
            self.commit(data,msg='Sequência salva.')
            which.options(names(),k)
        def remove():
            k=which.get()
            op.demand(k in self.conf['lists'],'Escolha uma sequência salva.')
            used=[t for t,r in self.conf['rules'].items() if r['playlist']==k]
            if not self.yes('Excluir “'+k+'” e retirar '+str(len(used))+' vínculo(s) dessa lista? As cenas continuarão na biblioteca.'):return
            data=op.tweak(self.conf,'lists',k,None)
            for tag in used:data['rules'][tag]['playlist']=''
            self.commit(data)
            which.options(names());load()
        self.buttons(dest,('Salvar lista',save,True),('Excluir lista',remove))
        self.hint(dest,'Digite outro nome para salvar uma cópia.',367)
        def browse():
            save()
            self.open('galeria',':'+which.get())
        self.btn(dest,'Salvar e ir à Galeria',browse,compact=True,icon='galeria')
        if self.c.slots:
            def recover():
                if items and not self.yes('Substituir o rascunho pela sequência anterior?'):return
                which.put('');name.set('')
                shuffle.set(False);remember.set(True)
                items[:]=[[v.card,v.seconds] for v in self.c.slots]
                display()
            self.btn(dest,'Copiar sequência anterior',recover,compact=True)
            def forget():
                if not self.yes('Remover a sequência anterior e liberar suas mídias? As sequências salvas serão mantidas.'):return
                self.d.set_slots([],False)
                self.open('listas')
            self.btn(dest,'Remover sequência anterior',forget,compact=True,accent=WARM)
        self.sequence_form=dict(which=which,items=items,title=name,browse=browse,save=save,load=load,add=append,card=card)
        load()
    def page_rotina(self,key):
        x,y=self.columns()
        g=self.general
        day=self.panel(x,'Brilho por horário')
        schedule=self.check(day,'Usar a hora local do Windows',g['schedule'])
        u,v=self.split(day,top=6)
        slots={}
        for prefix,p,title in [('day',u,'Dia'),('night',v,'Noite')]:
            self.label(p,title,16,GREEN,True)
            slots[prefix]=self.entry(p,'Início  ·  24 h',hhmm(g[prefix]))
            slots[prefix+'_led']=self.entry(p,'SL  ·  %',g[prefix+'_led'])
            slots[prefix+'_lcd']=self.choose(p,'LCD',brightness(op.LIGHTS[2:]),g[prefix+'_lcd'])
        self.hint(day,'O brilho da SL multiplica a calibração. Para uma exceção, desative o horário na regra do jogo.',366)
        screen=self.panel(x,'Tela desligada ou bloqueada')
        sleep=self.choose(screen,'Quando o Windows avisar',['Manter','Escurecer','Pausar LCD','Apagar LCD'],g['sleep'])
        self.hint(screen,'Pausar mantém o último quadro. Apagar envia um quadro preto. Escurecer limita a SL a 15% e o visor a 25%.',366)
        recover=self.check(screen,'Retomar o LCD após falhas, inclusive de USB ou rádio',g['recover'])
        start=self.panel(y,'Bandeja e teclado')
        quick=[]
        for i,k in enumerate((g['quick']+['']*3)[:3]):
            quick.append(self.choose(start,'Favorito '+str(i+1),[('','Sem atalho'),*self.cards()],k))
        keys=self.check(start,'Atalhos globais com Ctrl + Alt',g['keys'])
        self.hint(start,'1, 2 e 3 escolhem uma cena. N e P navegam pela sequência. 0 devolve o controle ao automático.',366)
        self.hint(start,'Para encerrar, use Sair na bandeja. Escolha como abrir e fechar a janela em Preferências.',366)
        def save():
            changes=dict(schedule=schedule.get(),sleep=sleep.get(),keys=keys.get(),
                         recover=recover.get(),quick=[k.get() for k in quick])
            for code,v in slots.items():
                changes[code]=minutes(v.get()) if '_' not in code else integer(v) if code.endswith('led') else v.get()
            self.update_general(changes)
            ev=self.s.events
            if ev and ev.conflicts:self.say('Salvo. Atalhos já em uso    '+', '.join(ev.conflicts),WARM)
            elif ev and not (ev.session and ev.power):self.say('Salvo. O Windows não registrou todos os avisos de energia.',WARM)
        self.btn(start,'Salvar rotina e atalhos',save,True)
        self.btn(start,'Inicialização com o Windows',lambda:self.gallery(section=2),compact=True)

    def page_repouso(self,key):
        from . import repouso as rp,ambipanel as ab
        from .cards import toggle
        from .caseview import RigView
        from .presets import gradient
        from datetime import timedelta
        q=self.q;g=self.general
        x,y=self.columns((11,10))
        plan=self.panel(x,'Horário de repouso','Hora local do Windows')
        enabled=toggle(self,plan,'Usar a rotina de repouso',g['quiet_on'])
        days=self.choose(plan,'Repetir',rp.DAYS,g['quiet_days'])
        a,b=self.split(plan,(1,1))
        start=self.entry(a,'Início',hhmm(g['quiet_start']))
        end=self.entry(b,'Fim',hhmm(g['quiet_end']))
        bar=tk.Canvas(plan,width=1,height=q(49),bd=0,highlightthickness=0,bg=CARD)
        bar.pack(fill='x')
        when=self.choose(plan,'Quando apagar',rp.WHEN,g['quiet_when'])
        mins=self.entry(plan,'Minutos sem usar o mouse ou teclado',g['quiet_mins'])
        prior=self.check(plan,'Contar também o tempo sem uso antes do início',g['quiet_prior'])
        action=self.choose(plan,'O que fazer',rp.ACTIONS,g['quiet_action'])
        note=self.hint(plan,'',368,top=5)
        def read():
            waiting=when.get() in rp.IDLE
            data=dict(quiet_on=enabled.get(),quiet_start=minutes(start.get()),quiet_end=minutes(end.get()),
                      quiet_days=days.get(),quiet_when=when.get(),quiet_action=action.get(),quiet_prior=prior.get(),
                      quiet_scene=scene.get(),quiet_nap=nap.get(),
                      quiet_mins=integer(mins,'minutos') if waiting else self.general['quiet_mins'])
            rp.validate(data)
            return data
        def save():
            data=read()
            self.update_general(data,'Repouso salvo.' if data['quiet_on'] else 'Rotina desativada. Horários guardados.')
        self.btn(plan,'Salvar rotina',save,True)
        self.hint(plan,'Festas e eventos de data ou horário suspendem o repouso enquanto estiverem ativos. Ao terminar, o Lumen reavalia a rotina.')
        actual=self.panel(x,'Agora',pad=13)
        status=self.label(actual,'',14,GREEN,True,wrap=376,bottom=0)
        visor=self.panel(y,'LCD durante o repouso',pad=13)
        cfg=self.conf['life']
        scene=tk.StringVar(visor,g['quiet_scene'])
        stored=self.label(visor,'',15,VIOLET,True,wrap=336)
        def browse():
            data=read()
            if any(self.general[k]!=v for k,v in data.items()):
                if not self.yes('Salvar a rotina antes de escolher a cena do repouso?'):return
                save()
            self.open('galeria',director.REST)
        def reset():
            scene.set('')
            refresh()
        select_scene,reset_scene=self.buttons(visor,('Trocar na Galeria',browse),('Manter cena atual',reset),compact=True)
        nap=self.check(visor,'Mostrar o mascote dormindo',g['quiet_nap'])
        preview=ab.Preview()
        show=self.panel(y,'Simulação','Sem alterar o gabinete')
        rig=RigView(self,show,width=235)
        a,b=self.split(show,(1,1))
        at=self.entry(a,'Hora simulada',hhmm((g['quiet_start']+g['quiet_mins'])%1440))
        idle=self.entry(b,'Sem uso  ·  min',g['quiet_mins'])
        condition=self.check(show,'Simular bloqueio e monitor apagado',False)
        summary=self.label(show,'',14,TEXT,True,wrap=355,top=5)
        def simulate(awake):
            at.set(hhmm((minutes(start.get())+(integer(mins) if when.get() in rp.IDLE and not prior.get() else 0))%1440))
            idle.set('0' if awake else mins.get() if when.get() in rp.IDLE else '0')
            condition.set(not awake)
            refresh()
        self.buttons(show,('Sem atividade',lambda:simulate(False)),('Mover o mouse',lambda:simulate(True)),compact=True)
        self.hint(show,'A prévia usa um dia da faixa escolhida. O horário de fim já fica fora da rotina.',358,top=6)
        self.hint(y,'O Lumen precisa estar aberto, mesmo na bandeja. A fan, as memórias e a fita usam o mapa do Artemis. Apagar o LCD envia preto e pode manter a luz de fundo do visor.',360)
        prev=[None]
        from .pages_home import Art
        art=Art(self)
        colors=gradient(('#981609','#FF610C','#FFCA58'))
        def timeline(d):
            bar.delete('all')
            w=max(100,bar.winfo_width()-q(32))
            def mark(n):return q(16)+round(w*n/1440)
            bar.create_line(mark(0),q(13),mark(1440),q(13),width=q(8),fill=EDGE,capstyle='round')
            for n in range(0,1441,360):
                x0=mark(n)
                bar.create_text(x0,q(32),text=f'{n//60:02d}h',font=self.font(12),fill=SOFT)
            if d:
                u,v=d['quiet_start'],d['quiet_end']
                for s,e in ([(u,v)] if v>=u else [(u,1440),(0,v)]):
                    if e>s:bar.create_line(mark(s),q(13),mark(e),q(13),width=q(8),fill=VIOLET,capstyle='round')
                for k in (u,v):
                    x0=mark(k)
                    bar.create_oval(x0-q(5),q(8),x0+q(5),q(18),fill=GREEN,outline='')
        def refresh():
            live=self.s.agenda.state
            if not self.general['quiet_on']:text='Rotina desativada'
            elif live.event and live.inside:text='Repouso suspenso pelo evento em exibição'
            elif live.active:text=self.general['quiet_action']
            elif not live.inside:text='Fora do horário de repouso'
            elif live.wait:text='Dentro da faixa   ·   aguardando inatividade'
            else:text='Dentro da faixa   ·   aguardando o gatilho'
            set_text(status,text)
            val=(bar.winfo_width(),self.d.choice.card,*(v.get() for v in (enabled,days,start,end,when,mins,prior,action,scene,nap,at,idle,condition)))
            if prev[0]==val:return
            prev[0]=val
            waiting=when.get() in rp.IDLE
            keep=action.get()==rp.ACTIONS[0]
            picked=self.c.cards.get(scene.get())
            buddy=bool(picked and ab.base(picked).id=='lumi')
            set_text(stored,crop(picked.caption,35) if picked else 'Manter a cena atual',VIOLET if keep else SOFT)
            select_scene.configure(state='normal' if keep else 'disabled')
            reset_scene.configure(state='normal' if keep and picked else 'disabled')
            nap.widget.configure(state='normal' if keep and buddy else 'disabled')
            for var in (mins,prior):var.widget.configure(state='normal' if waiting else 'disabled')
            try:data=read()
            except ValueError as exc:
                timeline(None);set_text(note,str(exc),WARM);set_text(summary,'Confira o horário ou o intervalo.',WARM);return
            timeline(data)
            msg=('Ao mexer no mouse ou teclado, a cena volta. ' if when.get()==rp.WHEN[0] else
                 'Ao terminar a condição, a cena volta. ' if when.get()!=rp.WHEN[1] else 'A atividade não interrompe este modo. ')
            msg+='Ao fim da faixa, vale o perfil atual.'
            set_text(note,msg,SOFT)
            try:
                minute=minutes(at.get());span=integer(idle,'minutos sem uso')
                op.number(span,0,10080)
            except ValueError as exc:set_text(summary,str(exc),WARM);return
            # A segunda-feira de referência não depende do relógio do PC.
            target=(0,0,5,0,1,2,3,4,5,6)[rp.DAYS.index(days.get())]
            if minute<data['quiet_start'] and data['quiet_start']>data['quiet_end']:target+=1
            fake=datetime(2024,1,1)+timedelta(days=target,minutes=minute)
            res=rp.decide(data,fake,span*60,condition.get(),condition.get())
            rig.paint(['#000000']*84 if res.leds else colors)
            if res.lcd:rig.screen(Image.new('RGB',(140,140),'black'))
            elif res.leds and picked:
                rig.screen(preview.draw(self.c,picked,cfg,'base',((0,0,0),)*40,1.8,
                                        mood='sleep' if buddy and nap.get() else 'calm'))
            else:rig.screen(art.artwork_for(self.c.cards[self.d.choice.card]))
            desc='LEDs '+('apagados' if res.leds else 'ativos')+'   ·   LCD '+('apagado' if res.lcd else 'ligado')
            if res.leds and not res.lcd and picked:
                label=idioma.join(idioma.verbatim(cfg['nickname']),idioma.local(' dormindo',' sleeping',' dort')) if buddy and nap.get() else crop(picked.caption,36)
                desc=idioma.join(desc,'\n',label)
            elif not data['quiet_on']:desc+='\nRotina desativada'
            elif not res.inside:desc+='\nFora da faixa'
            elif res.wait:desc+=f'\nFaltam {math.ceil(res.wait/60)} min sem uso'
            set_text(summary,desc,GREEN if res.active else TEXT)
        self.rest_form=dict(on=enabled,days=days,start=start,end=end,when=when,mins=mins,prior=prior,action=action,
                            scene=scene,pick=select_scene,reset=reset_scene,nap=nap,save=save,at=at,idle=idle,condition=condition,preview=simulate,summary=summary,read=read)
        # A própria tela de ajustes deve funcionar mesmo com o LCD apagado.
        def update():
            if self.top.state() in ('normal','zoomed'):refresh()
            self.later_on(250,update)
        update()

