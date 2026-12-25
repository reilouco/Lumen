"""Preferências do Windows e diagnóstico. Participam da mesma sessão da bandeja."""
from .widgets import *
from . import desktop,CREDIT
from .cards import toggle,link

WELCOME=(('hoje','Início'),('galeria','Galeria do LCD'),('perfis','Perfis do Artemis'),('leds','Editor de LEDs'),('musica','Música e Spotify'),('luna','Mascote'),('avancado','Painel técnico'))

def save_preferences(h,g,values,original,requested,auto,offline):
    # O Windows e a coleção são independentes. Desfaça só uma alteração feita por esta sessão.
    options=op.validate(dict(h.conf,general=g,lumen=dict(h.conf['lumen'],auto=auto,offline=offline)),h.c.cards)
    changed=requested!=original
    if changed:
        if not h.s.enabled:raise ValueError('Inicialização indisponível nesta prévia.')
        if desktop.startup()!=original:raise ValueError('O início com o Windows mudou. Abra Configurações de novo.')
        desktop.startup(requested)
    try:h.c.change(studio=options,**values)
    except Exception as exc:
        if changed:
            try:desktop.startup(original)
            except Exception:
                raise RuntimeError('O Windows aceitou a mudança de logon, mas não salvou a coleção. Confira o início com o Windows.') from exc
        raise
    h.publish(refresh=False)

class SettingsPages:
    def page_ajustes(self,key):
        x,y=self.columns()
        g=self.general
        language_box=self.panel(x,'Idioma do Lumen',pad=13)
        language=self.choose(language_box,'',idioma.options(),g.get('language','auto'))
        self.hint(language_box,'No automático, o Lumen segue o idioma do Windows. Se não houver tradução, usa inglês.',391,bottom=0)
        left=self.panel(x,'Inicialização')
        check=[False]
        error=''
        try:check[0]=desktop.startup()
        except (OSError,ValueError,RuntimeError) as e:error=str(e)
        logon=toggle(self,left,'Iniciar com o Windows',check[0],'Ao entrar nesta conta do Windows.')
        if error:self.hint(left,error,350,tone=WARM)
        self.line(left)
        start=toggle(self,left,'Iniciar na bandeja com o Windows',g['start_tray'],'Oculta a janela no início da sessão.')
        manual=toggle(self,left,'Abrir na bandeja pelo atalho',g['manual_tray'],'Se o Lumen já estiver ativo, o atalho mostra a janela.')
        first=self.choose(left,'Página inicial',WELCOME,g['welcome'])
        win=self.panel(x,'Janela')
        mini=toggle(self,win,'Minimizar para a bandeja',self.c.tray,'Oculta o ícone da barra de tarefas ao minimizar.')
        close=toggle(self,win,'Manter ativo ao fechar com o X',g['close'],'O LCD, os LEDs e os perfis continuam ativos. Para encerrar, use Sair na bandeja.')
        size=toggle(self,win,'Lembrar tamanho da janela',g['remember_size'])
        reduce=toggle(self,win,'Reduzir movimento nas prévias',g['reduce_motion'],'Os efeitos no gabinete mantêm a velocidade.')
        right=self.panel(y,'Ao abrir o Lumen')
        led=toggle(self,right,'Retomar luzes pelo Artemis',self.c.resume_leds,'Usa a integração atual quando estiver disponível.')
        lcd=toggle(self,right,'Retomar o LCD',self.c.resume_lcd,'Carrega a cena escolhida para o perfil.')
        self.btn(right,'Ajustar vínculos do Artemis',lambda:self.open('perfis','@auto'),compact=True)
        offline=toggle(self,right,'Manter a fan sem o Artemis',self.conf['lumen']['offline'],'Com o Núcleo ativo, os 40 LEDs mantêm a música ou a luz aplicada. A RAM e a fita usam o Artemis.')
        self.line(right)
        def save():
            status=logon.get()
            different=language.get()!=self.general.get('language','auto')
            pref=dict(self.general,language=language.get(),close=close.get(),manual_tray=manual.get(),start_tray=start.get(),
                      remember_size=size.get(),reduce_motion=reduce.get(),welcome=first.get())
            save_preferences(self,pref,dict(tray=mini.get(),resume_leds=led.get(),resume_lcd=lcd.get()),check[0],status,self.conf['lumen']['auto'],offline.get())
            check[0]=status
            if different:self.open('ajustes')
            self.say('Preferências salvas. Os ajustes de inicialização valem na próxima abertura.')
        self.btn(right,'Salvar preferências',save,True,icon='check')
        self.settings_form=dict(language=language,logon=logon,manual=manual,start=start,tray=mini,close=close,welcome=first,
                                remember=size,reduce=reduce,leds=led,lcd=lcd,offline=offline,save=save)
        link(self,y,'sistema','Consumo e taxa do LCD','Ajuste global ou por cena',lambda:self.open('diagnostico'))
        if self.c.direct_leds or self.c.direct_lcd or getattr(self.a.observe.last,'board','')=='4+2 validado':
            p=self.panel(y,'Retomada direta  ·  4+2')
            self.hint(p,'Exige a validação do cabo e da saída em uso. A luz continua usando o dongle.',355)
            for channel,title in (('direct_leds','Retomar LEDs'),('direct_lcd','Retomar LCD')):
                def changed(k=channel):
                    self.d.remember_direct(k,not bool(getattr(self.c,k)))
                    self.open('ajustes')
                self.btn(p,('Desativar  ·  ' if getattr(self.c,channel) else 'Ativar  ·  ')+title,changed,compact=True)

    def page_sistema(self,key):
        a,b=self.columns()
        case=self.panel(a,'Seu gabinete','Dispositivos')
        light=self.label(case,'',17,GREEN,True)
        note=self.hint(case,'',365)
        self.btn(case,'Abrir editor de LEDs',lambda:self.open('leds'),True,icon='leds')
        self.line(case)
        screen=self.label(case,'',16,TEXT,True)
        mini=self.hint(case,'',370)
        self.btn(case,'Ver galeria',lambda:self.open('galeria'),icon='galeria')
        self.line(case)
        engine=self.label(case,'',16,TEXT,True)
        self.hint(case,'O Núcleo mantém a refrigeração mesmo se você sair do Lumen. Na bandeja, o Lumen continua personalizando a luz e o LCD.',365)
        atm=self.panel(b,'Perfis do Artemis')
        profiles_label=self.label(atm,'',15,VIOLET,True,wrap=360)
        route=self.hint(atm,'',365)
        self.btn(atm,'Perfis do Artemis',lambda:self.open('perfis'),icon='perfis')
        cmd=self.panel(b,'Controles dos dispositivos')
        self.hint(cmd,'Use estes botões para iniciar ou parar apenas as saídas de luz e imagem.',366)
        btn1=self.btn(cmd,'LEDs',self.a.start_stop)
        btn2=self.btn(cmd,'LCD',self.d.toggle)
        kb_button=self.btn(cmd,'Teclado',lambda:self.open('teclado'),icon='teclado')
        self.line(cmd)
        self.label(cmd,'Painel técnico',15,TEXT,True,bottom=2)
        self.hint(cmd,'Ajustes detalhados de conexão, calibração, mídia e proteção. Use Ctrl + P para voltar ao Lumen.',364)
        self.buttons(cmd,('Luzes',lambda:self.go_home(0)),('LCD e USB',lambda:self.go_home(1)),compact=True)
        self.buttons(cmd,('Calibração',lambda:self.go_home(2)),('Proteção',lambda:self.go_home(3)),compact=True)
        footer=self.panel(a,pad=13)
        self.label(footer,'Lumen     /     '+CREDIT,16,VIOLET,True,bottom=2)
        self.hint(footer,'Os efeitos e as configurações ficam neste computador. O Lumen usa o áudio de saída enquanto houver um recurso de música ativo.',357)
        self.btn(footer,'Sair do Lumen',self.a.on_close,compact=True,icon='power')
        def refresh():
            a=self.a;d=self.d;m=self.s.mix
            connected=a.control.connected
            enabled=(connected and getattr(a.control.driver,'enabled',False)) if a.control.resident else a.out.busy()
            active=a.lcd.active() or d.live.busy()
            set_text(light,'Artemis   ·   '+(f'{m.ack.count} de 84 LEDs' if m.ack else 'Aguardando conexão'),GREEN if m.ack else WARM)
            set_text(note,'Lian Li SL   40    /    Memórias   24    /    Fita   20\n'+(m.status or 'Aguardando dados do plugin.'))
            set_text(screen,'LCD   ·   '+crop(str(a.lcd.status),32))
            set_text(mini,crop(a.lcd.detail or d.status or 'Resolução de 400 × 400 pixels.',120))
            set_text(engine,'Núcleo   ·   '+('Conectado' if connected else 'Sem sessão'),GREEN if connected else SOFT)
            set_text(btn1,'Pausar iluminação da fan' if enabled else 'Iniciar iluminação da fan')
            set_text(btn2,'Parar LCD' if active else 'Iniciar LCD')
            kb=self.s.keyboard
            kb_info=('104 LEDs   ·   '+('Artemis' if kb.art_ready else 'USB')) if kb.attached else crop(str(idioma.tr(kb.status)),32)
            set_text(kb_button,idioma.join('Teclado','   /   ',idioma.verbatim(kb_info)))
            pw=d.watch.state
            set_text(profiles_label,(idioma.verbatim('   /   '.join(p.name for p in pw.items if p.active)) or 'Nenhum perfil ativo') if pw.valid else 'Aguardando Artemis')
            set_text(route,('Acompanhamento de cenas ligado' if self.c.follow else 'Acompanhamento de cenas desligado')+
                     ('   ·   '+str(len(pw.items))+' perfis encontrados' if pw.valid else ''))
        self.every(820,refresh)
