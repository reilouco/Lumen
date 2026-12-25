"""Festas do Lumen. A edição e a reprodução usam o mesmo par de desenhos."""
from __future__ import annotations
from datetime import date,timedelta
from uuid import uuid4
from .widgets import *
from . import festas as f,festa_luz as luz,festa_arte as art,retrato
from .caseview import RigView

def day_label(k,d,now=None):
    today=now or date.today()
    if not d['day'] and not d['moving']:return idioma.tr('Sem data')
    following=f.upcoming(k,d,today)
    pairs=f.occasions(k,d,today)
    main,other=next((pair for pair in pairs if following and following in pair),
                    f.dates(k,d,today.year))
    if not main:return d['day']
    return '  ·  '.join(v.strftime('%d/%m') for v in sorted(x for x in (main,other) if x))

def chip(h,parent,key,selected,detail,on,active):
    # A ilustração usa o mesmo atlas do LCD. As nove miniaturas ficam paradas.
    q=h.q
    c=tk.Canvas(parent,bg=CARD,bd=0,width=1,height=q(58),highlightthickness=0,cursor='hand2',takefocus=True)
    c.pack(fill='x',pady=q(2))
    spec=f.DAYS[key]
    c.logo=ImageTk.PhotoImage(art.piece(spec.art,q(44)),master=c)
    c.hot=False
    def paint(e=None):
        w=c.winfo_width();y=c.winfo_height()/2
        if w<7:return
        c.delete('all')
        edge=VIOLET if selected else '#4c5370' if c.hot else CARD
        ui.rounded(c,1,1,w-2,y*2-2,q(11),'#292440' if selected else PANE if c.hot else CARD,edge,1)
        c.create_image(q(28),y,image=c.logo)
        c.create_text(q(57),y-q(10),anchor='w',text=spec.title,font=h.font(14,True),fill=TEXT)
        c.create_text(q(57),y+q(11),anchor='w',text=detail,font=h.font(12),fill=GREEN if active else SOFT)
        if active:c.create_oval(w-q(20),y+q(8),w-q(13),y+q(15),fill=GREEN,outline='')
    def hover(hot):c.hot=hot;paint()
    c.bind('<Configure>',paint)
    for ev,hot in (('<Enter>',True),('<Leave>',False),('<FocusIn>',True),('<FocusOut>',False)):
        c.bind(ev,lambda e,v=hot:hover(v))
    for ev in ('<Button-1>','<Return>','<space>'):
        c.bind(ev,lambda e:h.call(on,key))
    return c

class FestivalPages:
    def page_festas(self,key=None):
        self.festa=Editor(self,key)
        self.disposers.append(lambda:setattr(self,'festa',None))

class Editor:
    def __init__(self,h,uid):
        self.h=h
        self.life=h.s.life
        self.book=h.life_settings.get('festas',{})
        self.today=date.today()
        self.start=time.monotonic()
        self.next_info=self.next_sim=0.
        self.simulation=None
        if not uid:
            current=self.life.festive.selected
            uid=current.rule.get('holiday') if current else f.scheduled(self.book,self.today,False)
        if not isinstance(uid,str) or not (uid in self.book or uid in f.DAYS or
                                            uid.startswith('aniv_') and len(uid)==37):uid=f.XMAS
        self.uid=uid;self.key=k=f.face(uid);self.spec=f.DAYS[k]
        self.birth=k==f.BIRTH
        self.guest_ids=f.guests(self.book)
        if self.birth and uid not in self.guest_ids:self.guest_ids.append(uid)
        self.saved=d=f.get(self.book,uid)
        self.photo=d['photo']
        self.values={};self.tab=0
        self.previous_dates={};self.guessed=set()
        left,center,right=h.columns((27,32,41))
        p=h.panel(left,pad=10)
        h.label(p,'Ocasiões',17,TEXT,True,bottom=8)
        self.chips={}
        for name,spec in f.DAYS.items():
            entry=f.get(self.book,name)
            if name==f.BIRTH:
                people=[f.get(self.book,person) for person in f.guests(self.book)]
                entry=next((person for person in people if person['on']),entry)
            if name==f.BIRTH and self.birth:entry=d
            summary=day_label(name,entry,self.today)
            self.chips[name]=chip(h,p,name,k==name,summary,self.change,entry['on'])
        h.label(p,'●  Agendamento ativo',12,GREEN,top=6,bottom=2,anchor='center')
        preview=h.panel(center,pad=10)
        h.label(preview,'LCD + LEDs' if h.life_settings['lights'] and h.life_settings['intensity'] else 'Só LCD',11,VIOLET,True,anchor='center',bottom=8)
        self.screen=h.canvas(preview,224,224,CARD)
        self.rig=RigView(h,preview,242)
        self.output=h.label(preview,'',13,GREEN,True,anchor='center',wrap=235,top=2,bottom=5)
        self.trial,self.go=h.buttons(preview,('Testar 12 s',lambda:self.play(12)),('Iniciar festa',lambda:self.play(0),True),compact=True)
        self.stop=h.btn(preview,'Encerrar festa',self.end,compact=True,size=13)
        self.caption=h.hint(preview,'',224,bottom=0)
        edit=h.panel(right,pad=16);self.edit=edit
        h.label(edit,self.spec.title,21,TEXT,True,bottom=4)
        h.hint(edit,self.spec.detail,312,top=0,bottom=10)
        if self.birth:
            self.guests(edit)
            self.tabs(edit,d)
        else:
            self.schedule(edit,d)
            h.line(edit,6,6)
            self.basic(edit,d)
            if k==f.NEWYEAR:
                self.year_text=h.label(edit,'',14,GREEN,True,wrap=268,bottom=2)
                h.hint(edit,'O ano muda sozinho pelo calendário do Windows. Em dezembro já aparece o ano seguinte.',270,bottom=6)
                self.flip=h.btn(edit,'Simular a virada na prévia',self.simulate,compact=True,accent=WARM)
            if k=='f_amor':
                opts=h.row(edit)
                for text in ('14/02','12/06'):
                    h.btn(opts,text,lambda v=text:self.values['day'].set(v),side='left',size=13,compact=True)
        self.keyboard=h.kb_option(edit,'party',k)
        self.initial_join=self.keyboard.get()
        self.keyboard_state=h.hint(edit,'',310,bottom=2)
        self.save_btn=h.btn(edit,'Salvar ajustes',self.save,True,icon='festas',pady=8)
        self.status=h.hint(edit,'',310,bottom=0)
        if not h.life_settings['enabled'] or not h.life_settings['lights']:
            h.btn(edit,'Revisar eventos e LEDs',lambda:h.open('eventos'),compact=True)
        self.begin=self.read(False)
        self.summary()
        h.every(76,self.render)
    def guests(self,p):
        h=self.h
        line,add=h.split(p,(68,32),gap=7)
        items=[]
        for i,k in enumerate(self.guest_ids):
            member=f.get(self.book,k)
            name=member['who'] or idioma.tr('Aniversário')+' '+str(i+1)
            items.append((k,idioma.verbatim(name+('  ·  '+member['day'] if member['day'] else ''))))
        self.chooser=h.choose(line,'',items,self.uid,self.pick)
        self.add_btn=h.btn(add,'+ Pessoa',self.add,compact=True,pady=0,size=13)
        if len(items)>=16:self.add_btn.configure(state='disabled')
    def tabs(self,p,d):
        h=self.h
        labels=('Dados','Agenda','Retrato')
        self.pills=[]
        for j,part in enumerate(h.split(p,(1,1,1),gap=6,bottom=4)):
            self.pills.append(h.btn(part,labels[j],lambda i=j:self.show_tab(i),size=13,compact=True))
        self.frames=[h.frame(p) for _ in labels]
        who,calendar,photo=self.frames
        name,year=h.split(who,(63,37),gap=9)
        self.values['who']=h.entry(name,'Nome',d['who'])
        self.values['year']=h.entry(year,'Ano',str(d['year']) if d['year'] else '')
        self.values['note']=h.entry(who,'Mensagem curta',d['note'])
        self.values['color']=h.choose(who,'Cores do LCD e dos LEDs',list(enumerate(f.PARTY_NAMES)),d['color'])
        h.hint(who,'O ano de nascimento é opcional. A idade muda a cada aniversário. Configure as datas em Agenda.',306,top=7)
        if self.uid!=f.BIRTH and self.uid in self.book:
            h.btn(who,'Remover aniversariante',self.remove,compact=True,accent=BAD,size=13)
        elif self.uid==f.BIRTH:
            h.hint(who,'O primeiro cadastro também é o modelo da Galeria.',305,tone=VIOLET)
        self.schedule(calendar,d)
        self.level(calendar,d)
        self.values['pet']=h.check(photo,'Usar a skin atual do mascote',d['pet'],self.pet_choice)
        h.buttons(photo,('Escolher foto',self.choose_photo),('Sem foto',lambda:self.set_photo('')),compact=True)
        self.pet_tip=h.hint(photo,'O mascote salta com os confetes. Para retirar uma foto salva, use Sem foto.',301,tone=VIOLET,top=6)
        self.photo_controls=h.row(photo)
        photo=self.photo_controls
        h.hint(photo,'Fotos ganham moldura redonda. Um PNG ou WebP recortado mantém o fundo transparente.',305)
        self.values['round']=h.check(photo,'Sempre usar o círculo',d['round'])
        for key,label in (('zoom','Zoom'),('x','Posição horizontal'),('y','Posição vertical')):
            self.values[key]=h.slider(photo,label,d[key],100 if key=='zoom' else 0,300 if key=='zoom' else 100)
        h.hint(photo,'A cópia reduzida integra os backups e a exportação das preferências.',302,top=0,bottom=0)
        self.pet_choice()
        self.show_tab(0)
    def pet_choice(self):
        if self.values['pet'].get():
            self.photo_controls.pack_forget();self.pet_tip.pack(fill='x',pady=self.h.q(6))
        else:
            self.pet_tip.pack_forget();self.photo_controls.pack(fill='x')
    def show_tab(self,i):
        self.tab=i
        for j,btn in enumerate(self.pills):
            btn.configure(bg=ui.PURPLE if j==i else ENTRY)
            self.frames[j].pack_forget()
        kwargs={'before':self.save_btn} if hasattr(self,'save_btn') else {}
        self.frames[i].pack(fill='x',**kwargs)
    def choose_photo(self):
        path=filedialog.askopenfilename(parent=self.h.top,title='Escolher foto de aniversário',
                     filetypes=[('Imagens','*.png *.jpg *.jpeg *.bmp *.webp')])
        if path:self.set_photo(retrato.load(path))
    def set_photo(self,value):
        self.photo=value
        self.values['pet'].set(False)
        self.pet_choice()
        for k,v in (('zoom',100),('x',50),('y',50),('round',False)):self.values[k].set(v)
    def basic(self,p,d):
        self.values['note']=self.h.entry(p,'Mensagem opcional',d['note'])
        self.level(p,d)
    def level(self,p,d):
        self.values['amount']=self.h.slider(p,'Brilho dos LEDs',d['amount'],1)
    def schedule(self,p,d):
        h=self.h;v=self.values
        v['on']=h.check(p,'Ativar automaticamente todo ano',d['on'])
        if self.key in f.MOVING:
            v['moving']=h.check(p,'Calcular a data a cada ano',d['moving'],self.switch_dates)
        a,b=h.split(p,gap=9)
        v['day']=h.entry(a,'Dia  ·  DD/MM',d['day'])
        v['second']=h.entry(b,'2ª data opcional',d['second'])
        v['eve']=h.check(p,'Incluir a véspera',d['eve'],self.switch_dates)
        v['full']=h.check(p,'Manter a festa em tela cheia',d['full'])
        self.next_date=h.hint(p,'',310,tone=GREEN,top=6)
        self.switch_dates()
    def switch_dates(self):
        v=self.values
        for tag,flag in (('day','moving'),('second','eve')):
            on=flag in v and v[flag].get()
            if on and tag not in self.guessed:
                self.previous_dates[tag]=v[tag].get()
                self.guessed.add(tag)
            elif not on and tag in self.guessed:
                if tag=='second':v[tag].set(self.previous_dates[tag])
                self.guessed.discard(tag)
            v[tag].widget.configure(state='disabled' if on else 'normal',disabledbackground=PANE,disabledforeground=SOFT)
        self.next_info=0.
    def read(self,verify=True):
        d=dict(self.saved,photo=self.photo)
        for k,v in self.values.items():
            value=v.get()
            if isinstance(value,str):value=clean(value)
            d[k]=value
        if d['moving']:d['day']=''
        if d['eve']:d['second']=''
        if self.birth:
            y=d['year']
            if not y:d['year']=0
            elif len(y)==4 and y.isascii() and y.isdecimal():d['year']=int(y)
            elif verify:raise ValueError('Informe o ano de nascimento com quatro dígitos ou deixe em branco.')
            else:d['year']=0
        return f.check(self.uid,d) if verify else d
    def add(self):
        if len(self.guest_ids)>=16:raise ValueError('Guarde até 16 aniversários.')
        self.change('aniv_'+uuid4().hex)
    def pick(self):
        dest=self.chooser.get()
        self.chooser.put(self.uid)
        self.change(dest)
    def change(self,uid):
        if self.uid==uid:return
        if self.changed() and not self.h.yes('Trocar de ocasião e descartar as alterações não salvas?'):return
        self.h.open('festas',uid,back=True)
    def changed(self):
        d=self.read(False)
        return self.initial_join!=self.keyboard.get() or d!=self.begin or bool(self.birth and self.values['year'].get().strip() and not d['year'])
    def _commit(self,book,focus,msg):
        if self.book!=self.h.life_settings.get('festas',{}):raise ValueError('As datas mudaram. Abra Festas novamente.')
        cfg=dict(self.h.life_settings,festas=f.validate(book))
        doc=dict(self.h.conf,life=cfg)
        if self.uid==focus and self.uid in book:self.h.kb_include(doc,'party',self.key,self.keyboard.get())
        self.h.commit(doc,refresh=False,msg=msg)
        active=self.life.festive.manual
        if active and active.rule.get('scene')==self.key and self.uid==focus:
            active.rule.pop('party_keyboard',None)
        self.h.open('festas',focus,back=True)
        self.h.say(msg)
    def save(self):
        updated={**self.book,self.uid:self.read()}
        if len(f.guests(updated))>16:raise ValueError('Guarde até 16 aniversários.')
        self._commit(updated,self.uid,'Ajustes da festa salvos neste PC.')
    def remove(self):
        if self.uid==f.BIRTH or self.uid not in self.book:return
        if not self.h.yes('Remover esta pessoa, o retrato e as datas da agenda?'):return
        updated=dict(self.book);updated.pop(self.uid)
        self._commit(updated,f.BIRTH,'Aniversariante removido da agenda.')
    def simulate(self):
        self.simulation=None if self.simulation else time.monotonic()
        if self.simulation:self.simulation_year=min(9999,datetime.now().year+1)
        self.next_info=0.
        self.flip.configure(text='Voltar ao horário atual' if self.simulation else 'Simular a virada na prévia')
    def play(self,seconds):
        # O teste usa o rascunho e não grava datas nem configurações.
        d=self.read()
        if getattr(self.h.a.src,'thermal',None):raise ValueError('O alerta térmico está ativo.')
        if self.simulation:self.simulate()
        choice=self.keyboard.get()
        self.life.party(self.uid,d,seconds,keyboard=choice if choice!=self.initial_join else None)
        self.h.s.mix.cancel()
        self.start=self.life.festive.manual.start
        self.next_info=0.
        self.h.say('Teste iniciado. A cena anterior volta em 12 segundos.' if seconds else
                   'Festa em exibição. Use Encerrar festa para retomar o perfil.')
    def end(self):
        calendar=self.life.festive
        if calendar.manual:self.life.end_party()
        elif calendar.skip==date.today():calendar.resume();self.life.next=0.
        elif calendar.selected:self.life.end_party(True)
        self.next_info=0.
    def summary(self):
        h=self.h;now=datetime.now();v=self.values;k=self.key
        try:
            d=self.read()
            if k==f.NEWYEAR:
                year=self.simulation_year if self.simulation else f.edition(k,d,now.date())
                set_text(self.year_text,idioma.join('Simulação' if self.simulation else 'Ano automático','   ·   ',str(year)))
            next_date=f.upcoming(k,d,now.date())
            main,second=f.dates(k,d,(next_date or now).year)
            if d['moving']:
                if next_date:
                    main,second=next((x for x in f.occasions(k,d,now.date()) if next_date in x),(main,second))
                v['day'].set(main.strftime('%d/%m'))
            if d['eve']:
                if next_date:
                    main,second=next((x for x in f.occasions(k,d,now.date()) if next_date in x),(main,second))
                v['second'].set(second.strftime('%d/%m') if second else '')
            if d['on'] and next_date:
                upcoming=idioma.join('Próxima ativação','  ·  ',next_date.strftime('%d/%m/%Y'))
            else:upcoming=idioma.join('Manual','  ·  ',day_label(k,d))
            set_text(self.next_date,upcoming,GREEN if d['on'] else SOFT)
            if d['on'] and next_date:
                test={**self.book,self.uid:d}
                if f.scheduled(test,next_date,False)!=self.uid:
                    set_text(self.next_date,'Outra ocasião tem prioridade na próxima data.',WARM)
            if not h.life_settings['enabled']:msg='Os eventos do Lumen estão desativados.'
            elif not h.life_settings['lights']:msg='Os LEDs das festas estão desativados em Eventos.'
            elif self.changed():msg='Ajustes ainda não salvos.'
            elif d['on']:msg='Todo o dia, pelo horário local do PC.' if d['full'] else 'Todo o dia, com pausa em tela cheia.'
            else:msg='A ativação automática está desligada.'
            set_text(self.status,msg,WARM if self.changed() or not h.life_settings['enabled'] else SOFT)
        except ValueError as exc:
            set_text(self.status,str(exc),BAD)
            set_text(self.next_date,'Revise as datas.',WARM)
        self.running()
    def running(self):
        c=self.life.festive;act=c.manual or c.selected
        if act:
            if act.demo:
                status='Festa em exibição'
                if act.end:status=idioma.join('Teste no gabinete','  ·  ',str(max(0,math.ceil(act.end-time.monotonic())))+' s')
                label='Encerrar festa'
            else:status='Agenda em exibição';label='Pausar por hoje'
            title=idioma.join('Agora','  ·  ',f.DAYS[act.rule['scene']].title)
        elif c.skip==date.today():
            status='Agenda pausada hoje';label='Retomar agenda';title='A agenda volta à meia-noite.'
        else:
            status='Prévia nesta janela';label='Encerrar festa'
            title='Iniciar festa mantém a cena e suas luzes até você encerrar ou sair do Lumen.'
        if getattr(self.h.a.src,'thermal',None):status='Alerta térmico'
        elif self.h.s.agenda.state.leds:status='Repouso programado'
        set_text(self.output,status,GREEN if act else VIOLET)
        set_text(self.caption,title)
        kb=self.h.s.keyboard
        plan=kb.intent
        shared=plan.shared if plan else None
        showing=bool(shared and shared.kind=='party' and shared.value[0]==self.key)
        choice=self.keyboard.get()
        on=choice is True or (choice==-1 and kb.config and kb.config['scope']['party'])
        if not kb.enabled:note='Controle do teclado desativado.'
        elif not kb.attached:note='Aguardando o teclado.'
        elif kb.sleeping:note='Teclado em repouso. Toque em uma tecla.'
        elif plan and plan.alert:note='Alerta térmico'
        elif plan and plan.quiet:note='LEDs apagados'
        elif choice!=self.initial_join and not (act and act.rule.get('scene')==self.key and act.rule.get('party_keyboard')==choice):
            note='Use Testar para experimentar ou Salvar ajustes para aplicar.'
        elif showing:note='Teclado acompanhando a festa.'
        elif not on:note='Esta festa não controla o teclado.'
        elif act and act.rule.get('scene')==self.key and kb.why=='Aplicativo':
            note='O teclado está usando a regra do aplicativo em primeiro plano.'
        elif act and act.rule.get('scene')==self.key and choice==-1 and kb.why in ('Manual','Perfil do Artemis','Tela cheia'):
            note='Selecione “Incluir o teclado” para sobrepor o perfil atual.'
        elif not act and self.life.calendar_full and not self.values['full'].get():note='A festa automática está pausada em tela cheia.'
        else:note='O teclado acompanhará a festa quando ela estiver em exibição.'
        set_text(self.keyboard_state,note,GREEN if showing else SOFT)
        state='normal' if act or c.skip==date.today() else 'disabled'
        if label!=self.stop.title or self.stop.cget('state')!=state:self.stop.configure(text=label,state=state)
    def render(self):
        now=time.monotonic();wall=datetime.now()
        if now>=self.next_info:
            self.summary();self.next_info=now+.36
        d=self.read(False)
        t=now-self.start
        if self.simulation:
            diff=now-self.simulation
            if diff>=14:self.simulate()
            else:
                d['day']='01/01'
                wall=datetime(self.simulation_year,1,1)+timedelta(seconds=diff-10)
        if self.birth or self.key==f.NEWYEAR:
            try:d['day']=f.canonical(d['day']);d['second']=f.canonical(d['second'])
            except ValueError:d['day']=d['second']=''
        d['who']=d['who'][:24];d['note']=d['note'][:42]
        if self.birth and not 1800<=d['year']<=wall.year:d['year']=0
        im=art.render(self.key,d,t,wall,self.h.life_settings.get('skin'))
        self.h.picture(self.screen,im,224)
        self.rig.screen(im)
        self.rig.paint(luz.hexes(luz.frame(self.key,t,d['amount'],d['color'],0,
                    f.midnight(d,wall) if self.key==f.NEWYEAR else 0)))
