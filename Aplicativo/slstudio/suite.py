"""Extensões do cliente SL. As saídas físicas continuam com os proprietários originais."""
from __future__ import annotations
from dataclasses import replace
from datetime import datetime
import os,time
from . import options as op,insights,layers,optics,paleta,performance,game_fps,win_events
from .repouso import Schedule,overlay
from . import termico

def day_at(g,minute):
    return (minute-g['day'])%1440<(g['night']-g['day'])%1440
def period(g,wall):
    t=time.localtime(wall)
    minute=60*t.tm_hour+t.tm_min
    diff=min((g[x]-minute)%1440 or 1440 for x in ('day','night'))
    return day_at(g,minute),max(1,diff*60-t.tm_sec)
def light_plan(g,rule,configured,day,dark,led=None,lcd=None):
    slot='day' if day else 'night'
    timed=g['schedule'] and rule['hours']
    scale=g[slot+'_led'] if timed else 100
    value=g[slot+'_lcd'] if timed else configured
    if rule['lcd']>=0:value=rule['lcd']
    if led is not None:scale=led
    if lcd is not None:value=lcd
    mode=g['sleep'] if dark else 'Manter'
    if mode=='Escurecer':scale=min(scale,15);value=25
    return scale,value,mode if mode in ('Pausar LCD','Apagar LCD') else ''
def later(hold,now):
    if not hold:return 'Voltar ao automático'
    end=hold[1]
    if end<0:return 'Voltar ao automático'
    if not end:return 'Encerrar cena antes do fim do jogo'
    return 'Encerrar cena antes das '+time.strftime('%H:%M',time.localtime(time.time()+max(0.,end-now)))

class Suite:
    def __init__(self,a,enabled):
        self.a=a;self.enabled=enabled;self.closed=False
        self.d=a.daily;self.direct=self.d.director
        from .sound import Listener
        self.hub=self.events=None
        self.agenda=Schedule()
        self.heat=termico.Watch()
        self.music=Listener(a.renderer.wake)
        from .lumen_music import Mix
        self.mix=Mix(realtime=enabled)
        if enabled:self.a.src.local=self.mix.fan
        self.music.on_levels=self.mix.levels
        self.notes=''
        self.revision=0;self.rule=op.RULE;self.tag='base'
        self.scores=op.MUSIC;self.audition=None
        self.previous=None;self.day=True;self.slot=0.
        self.manual_led=self.manual_lcd=None;self.level=100;self.target=100;self.fade=None
        self.lcd_fade=None;self.last_day=None
        self.look_key=None;self.saved_key=None
        self.alarms=insights.Alerts();self.extra=paleta.Extras()
        self.report_image=self.notice=None;self.next_sample=self.until=self.expires=0.
        self.sessions=insights.SessionSummary()
        self.meter=performance.Meter()
        self.apps=False;self.track=False;self.next_focus=0.;self.full=0;self.last_game=0;self.last_seen=0.
        self._focus_pid=0;self._focus_at=-1e9;self._empty_focus=None
        self.party_full=None;self._party_pending=None
        self.lost=0.;self.device_notice=-1e9;self.pending=0.;self.tries=0;self.stable=0.
        self.position=self.radio_resume=None
        self.lcd_request=None
        self.lcd_attempts=0
        self.lcd_recovered=0
        self.old_hold=None;self.first=True;self.studio_revision=-1
        if enabled:
            try:self.events=win_events.Events()
            except Exception:self.notes='Eventos indisponíveis. Use o menu da bandeja.'
        a.renderer.stylist=layers.Decorator(a)
        from .vida import Life
        self.life=Life(self)
        from .vata import Controller
        self.keyboard=Controller(self)
        self.configure()
        from .casa import Home
        self.home=Home(self,enabled)
    @property
    def c(self):return self.d.catalog
    @property
    def g(self):return self.c.studio['general']
    def configure(self):
        studio=self.c.studio;g=self.g
        from . import idioma,ui_local
        if idioma.use(g.get('language','auto')):
            ui_local.refresh(self.a.root)
            self.d.tray.refresh_language()
            self.a.renderer.notify()
        self.agenda.due=-1.
        self.life.configure()
        self.keyboard.configure()
        self.apps=(bool(studio.get('applications')) or self.life.apps or
                   bool(self.keyboard.enabled and self.keyboard.config['apps']) or any('|' in tag for tag in op.all_tags(studio)))
        self.track=self.keyboard.enabled or self.apps or g['summary'] or self.life.cfg['enabled']
        self.next_focus=0.
        if self.events:
            self.events.configure(g['keys'],True)
            if self.events.conflicts:self.notes='Atalhos ocupados    '+', '.join(self.events.conflicts)
        if not self.apps:self.direct.exe='';self._focus_pid=0;self._empty_focus=None
        if not g['summary']:self.sessions.clear();self.report_image=None
        if not g['alerts']:self.notice=None
        self.alarms.level=None;self.previous=studio
        self.shortcuts(time.monotonic())
        self.slot=0.;self.saved_key=None
    def shortcuts(self,now):
        self.studio_revision=self.c.revision
        items=tuple(self.c.cards[k].caption if k and k in self.c.cards else '' for k in self.g['quick'])
        self.old_hold=self.direct.hold
        self.d.tray.update_choices(items,later(self.old_hold,now))
    def event(self,key):
        if self.closed or self.a.exit_after:return
        try:
            if key=='hub':return self.open()
            if key=='eventos':return self.open('eventos')
            if key=='automatic':
                self.life.cancel()
                self.direct.resume()
            if key in ('back','forward'):
                if self.direct.hold:self.direct.resume()
                self.d.apply_program(step=1 if key=='forward' else -1)
            if key.startswith('quick'):
                idx=int(key[-1])
                keys=self.g['quick']
                if idx<len(keys) and keys[idx]:self.pin(keys[idx],-1)
            if key in ('lcd+','lcd-'):
                value=self.a.lcd.light or 100
                self.manual_lcd=max(25,min(100,value+(25 if key=='lcd+' else -25)))
            if key in ('led+','led-'):self.manual_led=max(0,min(100,self.target+(10 if key=='led+' else -10)))
            if key=='normal':self.manual_lcd=self.manual_led=None
            self.saved_key=None
        except Exception as exc:self.notes=str(exc)[:152]
    def pin(self,key,seconds,*,only_lcd=False):
        self.life.cancel()
        self.direct.event=None
        if seconds==0:
            current=game_fps.full_screen() or self.last_game
            self.direct.full=current if win_events.alive(current) else 0
        self.direct.schedule(key,seconds,only_lcd=only_lcd)
        self.shortcuts(time.monotonic())
    def before(self,now):
        if self.closed:return
        if self.previous is not self.c.studio:self.configure()
        ev=self.events
        while ev and ev.items:
            code=ev.items.popleft()
            if code in ('resume','device'):
                self.device_notice=now
                if code=='resume':
                    self.slot=0.;self.next_focus=0.;self.life.resuming=True
                    self.agenda.due=-1.
            elif code=='clock':
                self.slot=0.
                self.agenda.due=-1.
            else:self.event(code)
        d=self.direct
        if (ev and ev.dirty) or (now>=self.next_focus and (self.track or self.apps and not (ev and ev.foreground)
                                                   or d.hold and d.hold[2])):
            self.next_focus=now+(1. if self.track or d.hold else 2.)
            if ev:ev.dirty=False
            if self.apps:
                pid,exe=win_events.current()
                # Uma única amostra para as três saídas, sem guardar caminhos.
                # Um processo diferente, inclusive o editor, encerra a regra.
                if pid==os.getpid():exe=''
                # O Windows pode retornar uma janela nula entre duas janelas
                # do mesmo jogo. Dar um único intervalo para confirmar o foco.
                if pid:self._empty_focus=None
                elif d.exe and self._empty_focus is None:self._empty_focus=now+.10
                if not pid and self._empty_focus and now<self._empty_focus:
                    self.next_focus=self._empty_focus
                elif pid and not exe and pid==self._focus_pid and now-self._focus_at<1.4:
                    self.next_focus=now+.2
                else:
                    if d.exe!=exe.casefold():self.life.next=0.
                    d.exe=exe.casefold()
                    self._focus_pid=pid if exe else 0
                    self._focus_at=now
            if (ev and ev.foreground) or self.track or self.hub or d.hold:
                # Identificador só em memória. Não pedir o nome sem regra por aplicativo.
                self.full=game_fps.full_screen()
                self._party_focus(bool(self.full),now)
                if self.full:self.last_game=self.full;self.last_seen=now
                if d.hold and d.hold[2]:
                    d.full=d.hold[2] if win_events.alive(d.hold[2]) else 0
                else:d.full=self.full
    def _party_focus(self,full,now):
        # Ignorar janelas transitórias e perfis DisplayLED ainda marcados
        # depois da saída do jogo. A regra direta do .exe é imediata.
        if self.party_full is None or self.party_full==full:
            self.party_full=full;self._party_pending=None
        elif self._party_pending is None:
            self._party_pending=now+.30
        elif now>=self._party_pending:
            self.party_full=full;self._party_pending=None;self.life.next=0.
        if self._party_pending is not None:self.next_focus=min(self.next_focus,self._party_pending)
    def update_rest(self,now,force=False):
        state=self.agenda.refresh(self.g,now,self.events,force=force,scheduled=self.life.scheduled(now))
        # A mesma fonte do Núcleo continua dona da fan. O preto é um
        # quadro comum de cor, sem trocar de dono, gravar cena ou mudar PWM.
        self.a.src.lights_out=state.leds and self.enabled and not self.closed
        self.direct.rest=overlay(self.direct.rest,self.g,now,self.a.src.lights_out and not state.lcd)
        return state
    def plan(self,now):
        c=self.c;a=self.a
        rest=self.update_rest(now)
        d=self.direct;g=self.g
        tag=d.active.tag if d.active else self.d.owner.id if self.d.owner else 'base'
        dark=bool(self.events and (self.events.locked or self.events.dark))
        alert=self.heat.current if not a.exit_after else None
        # A rotina e os perfis continuam a escolher a cena subjacente.
        # Nunca abrir uma saída que o usuário tenha encerrado.
        respect=alert is not None and not alert.wake
        light_alert=None if respect and (rest.leds or dark) else alert
        screen_alert=None if respect and (rest.lcd or dark and g['sleep'] in ('Apagar LCD','Pausar LCD')) else alert
        a.src.thermal=light_alert
        render=a.renderer
        transition=bool(render.thermal)!=bool(screen_alert)
        render.thermal=screen_alert
        if now>=self.slot:
            if g['schedule']:
                self.day,seconds=period(g,time.time())
                self.slot=now+seconds
            else:self.slot=float('inf');self.day=True
        key=(tag,id(c.studio),self.d.choice.card,a.pref.lcd_light,self.day,dark,self.manual_led,self.manual_lcd,
             bool(self.notice),self.report_image is not None,self.life.current.full,rest.leds,rest.lcd,
             bool(screen_alert),bool(light_alert),d.app_lcd)
        if key!=self.saved_key:
            self.tag=tag;self.saved_key=key
            self.rule=op.pick(c.studio,'rules',tag,op.RULE)
            if d.app_lcd and not d.rest:
                self.rule=dict(self.rule,beat=False,ring=False,style='')
            self.scores=c.studio['named_music'].get(self.rule['score'],c.studio['music'])
            if self.audition:
                if self.audition[0]==self.direct.hold:self.scores=self.audition[1]
                else:self.audition=None
            self.revision+=1
            goal,level,mode=light_plan(g,self.rule,a.pref.lcd_light,self.day,dark,self.manual_led,self.manual_lcd)
            if self.target!=goal:
                self.target=goal
                if self.first:self.level=goal
                else:self.fade=(now,self.level)
            # A opção explícita de manter o visor tem prioridade sobre a pausa
            # por monitor desligado. Não inicia uma sessão que o usuário parou.
            a.lcd.sleep_mode='Apagar LCD' if rest.lcd else '' if rest.leds else mode
            if screen_alert:a.lcd.sleep_mode=''
            # 0 indica conservar o brilho já aplicado ao equipamento.
            self.lcd_fade=None
            if (self.last_day is not None and self.last_day!=self.day and g['schedule'] and self.rule['hours']
                    and not dark and a.lcd.light and level and abs(a.lcd.light-level)>25):
                self.lcd_fade=(now,a.lcd.light,level)
            else:a.lcd.light=level
            self.last_day=self.day
            rate=c.studio['rates'].get(self.d.choice.card,g['fps'])
            dynamic=bool(screen_alert or self.rule['beat'] or self.rule['ring'] or self.report_image or self.notice or
                         self.life.current.expand(self.d.choice.card))
            if screen_alert:rate=15
            changed=transition or render.rate!=rate or render.dynamic!=dynamic
            render.rate=rate;render.dynamic=dynamic
            render.notify(restart=changed)
            self.first=False
        if self.lcd_fade:
            start,old,end=self.lcd_fade
            step=min(abs(end-old),25*int((now-start)/.30))
            a.lcd.light=old+step*(1 if end>old else -1)
            if step==abs(end-old):self.lcd_fade=None
        if self.fade:
            start,old=self.fade
            f=max(0.,min(1.,(now-start)/.85))
            self.level=round(old+(self.target-old)*(f*f*(3-2*f)))
            if f>=1:self.fade=None
        look_tag=(d.active.look_tag if d.active else '') or tag
        look_key=(look_tag,id(c.studio),self.level,rest.leds,bool(light_alert))
        if self.look_key!=look_key:
            look=op.pick(c.studio,'looks',look_tag,op.LOOK)
            a.src.optics=None if rest.leds or light_alert else optics.build(look,c.studio['masks'].get(look['mask']),self.level)
            self.look_key=look_key
    def collect(self,now):
        g=self.g;a=self.a
        if self.notice and now>=self.until:self.notice=None
        if self.report_image is not None and (now>=self.expires or self.full):self.report_image=None
        if not (g['summary'] or g['alerts']) or now<self.next_sample or not self.enabled:return
        self.next_sample=now+.46
        if g['summary'] and (self.full or self.sessions.pid):
            enable=g['report_fps'] and self.full
            v=a.input_values(panel=0,fields=('gpu',) if self.full and g['report_gpu'] else ())
            if not g['report_cpu']:v=replace(v,temp=None)
            if not g['report_gpu']:v=replace(v,gpu_temp=None)
            sample=a.game_meter.details() if enable else None
            current=a.game_meter.running
            if not current or current.pid!=self.full:sample=None
            report=self.sessions.update(now,self.full,v,sample,current,max(5.,g['leave']*.001+.4))
            if report and not self.full:
                self.report_image=layers.report_view(report,g)
                self.expires=now+g['summary_time']
        if g['alerts']:
            metric=g['metric']
            data=a.input_values(panel=0,fields=(metric,))
            val=layers.number(metric,data,self.extra.read((metric,),now),datetime.now())
            notice=self.alarms.update(now,g,val)
            if notice:
                name,value,duration=notice
                self.notice=(name,value,g['alert_color']);self.until=now+duration
            elif self.notice and g['clear_early'] and not self.alarms.level[0]:self.notice=None
    def recovery(self,now):
        a=self.a;lcd=a.lcd
        # A volta do rádio não gera um evento de conexão USB. Só armar
        # a recuperação se o cliente pediu a reabertura de um visor que
        # já respondeu nesta mesma sessão. Um pedido manual cancela a marca.
        ctrl=a.control
        if getattr(ctrl.driver,'resume_device',None):
            # O controlador da R12 já aguarda o mesmo dispositivo. Não abrir
            # uma corrida entre os dois caminhos de retomada.
            self.radio_resume=None
            self.pending=0.
            return
        if self.radio_resume is not None:
            owner,device,until=self.radio_resume
            if (not self.g['recover'] or now>until or ctrl.driver is not owner or
                    not owner.screen_started or owner is not lcd.motor or device!=lcd.last_device or
                    lcd.simulation or not ctrl.connected):
                self.radio_resume=None
                self.pending=0.
        if (self.enabled and self.g['recover'] and not lcd.simulation and lcd.last_device and
                lcd.replies and ctrl.screen_pending and ctrl.connected and ctrl.driver is lcd.motor and
                getattr(ctrl.driver,'verb',None)=='servico' and ctrl.driver.screen_started and not lcd.active()):
            self.radio_resume=(ctrl.driver,lcd.last_device,now+25.)
        if lcd.user_stop or lcd.simulation:
            self.position=self.d.bookmark=None
            self.pending=self.lost=self.tries=self.stable=0.
            self.lcd_request=None
            return
        if lcd.active() and lcd.replies:
            scene=a.pref.scene
            if self.d.bookmark:
                previous,offset=self.d.bookmark
                if previous==scene:self.d.playhead=(scene,now-offset)
                self.d.bookmark=None
            # Usar a posição em memória antes de perder o USB. Nunca registrar mídia ou imagem no disco.
            if self.d.playhead and self.d.playhead[0]==scene:
                self.position=(scene,max(0.,now-self.d.playhead[1]),lcd.last_device)
            elif not self.position or self.position[0]!=scene or self.position[2]!=lcd.last_device:
                self.position=(scene,0.,lcd.last_device)
                self.d.playhead=(scene,now)
            if not self.stable:
                self.stable=now
                if self.lcd_request is not None:
                    self.lcd_recovered+=1
                    self.lcd_request=None
                    self.pending=0.
            if self.notes=='Retomando o LCD na conexão original.':self.notes=''
            if now-self.stable>8:
                self.lost=self.pending=self.tries=0
                self.radio_resume=None
            return
        self.stable=0.
        if (not self.enabled or not self.g['recover'] or lcd.user_stop or lcd.simulation
                or a.exit_after or lcd.status!='Tela suspensa' or not lcd.last_device):
            self.pending=0.
            return
        if not self.lost:self.lost=now
        # A morte do auxiliar, uma resposta truncada e uma falha do leitor
        # não geram necessariamente WM_DEVICECHANGE. Limitar a reconexão
        # ao visor identificado e autorizado nesta mesma sessão.
        proof=lcd.validated or lcd.opening
        if proof and proof[0] is ctrl.driver and proof[1]==lcd.last_device:
            owner,device=proof
            if (owner is not lcd.motor or getattr(owner,'verb',None)!='servico' or
                not getattr(owner,'screen_started',False) or getattr(owner,'ending',False) or
                not ctrl.connected or ctrl.screen_pending or lcd.active() or lcd.sleep_mode or
                self.d.pending_start or self.c.preparing_swap or a.stopping or self.closed):
                return
            # Mudar a escolha deve poder destravar uma mídia inválida. Um
            # mesmo erro repetido custa no máximo uma tentativa por minuto.
            request=(device,self.d.choice.card,self.device_notice)
            delays=(.8,2.,5.,12.,30.,60.)
            if self.lcd_request!=request:
                # Uma resposta isolada seguida de nova queda não anula
                # a espera gradual. Só oito segundos estáveis a zeram.
                if self.lcd_request is not None:self.tries=0
                self.pending=now+delays[min(int(self.tries),5)]
                self.lcd_request=request
            if not self.pending:self.pending=now+delays[min(int(self.tries),5)]
            if now<self.pending:return
            delay=delays[min(int(self.tries)+1,5)]
            self.pending=now+delay
            if (a.observe.last.devices[-1]!=1 or a.clip.busy() or a.on_fan.busy() or
                    self.d.live.busy() or not owner.screen_ready()):
                self.pending=now+2.
                return
            self.tries+=1
            try:
                self.retry()
                self.lcd_attempts+=1
            except (OSError,ValueError,RuntimeError,KeyError):
                pass
            self.pending=now+delay
            return
        if self.tries>=2 or a.control.screen_pending or lcd.active():return
        if not self.pending and (self.device_notice>=self.lost-12 or self.radio_resume):
            self.pending=now+(5. if self.tries else 1.6)
        if self.pending and now>=self.pending and not lcd.sleep_mode:
            self.tries+=1;self.pending=now+5
            try:self.retry()
            except Exception:
                if self.tries==2:self.notes='LCD em pausa. Confira a conexão e use Retomar LCD.'
    def retry(self):
        a=self.a;lcd=a.lcd
        ctrl=a.control
        op.demand(self.enabled and not self.closed and not a.exit_after and not lcd.active() and not
                  (a.on_fan.busy() or a.clip.busy() or self.d.live.busy() or lcd.simulation or lcd.sleep_mode),
                  'O LCD já está em uso ou indisponível.')
        op.demand(ctrl.connected and not ctrl.screen_pending and ctrl.driver is lcd.motor and ctrl.driver.screen_ready() and
                  getattr(ctrl.driver,'verb',None)=='servico' and a.observe.last.devices[-1]==1,
                  'Aguarde a conexão independente e um único visor USB.')
        from slguard.windows import lcd_instance
        op.demand(lcd.last_device and lcd_instance()==lcd.last_device,'Conexão diferente ou sem sessão anterior. Confira o USB no painel principal.')
        op.demand(not lcd.user_stop,'Foi você quem parou a tela. Use Iniciar LCD.')
        # Reutilizar o mesmo auxiliar, com a mesma validação e a posição atual.
        self.d.bookmark=None
        if self.position:
            scene,offset,device=self.position
            if scene==self.c.cards[self.d.choice.card].scene(self.c.root) and device==lcd.last_device:
                self.d.bookmark=(scene,offset)
                self.d.playhead=None
        # Desbloquear também um compositor que recebeu erro logo no
        # primeiro quadro de uma outra seleção, sem restaurar a anterior.
        a.renderer.notify(restart=True)
        lcd.reconnecting=(ctrl.driver,lcd.last_device)
        ctrl.screen_pending=True;ctrl.screen_after=0.
        self.pending=0.
        self.notes='Retomando o LCD na conexão original.'
    def tick(self,now):
        if self.closed:return
        if self.previous is not self.c.studio:self.configure()
        if self.old_hold!=self.direct.hold or self.studio_revision!=self.c.revision:
            self.shortcuts(now);self.saved_key=None
        if self.enabled:self.heat.tick(self.a,termico.config(self.g),now)
        else:self.heat.select(now)
        self.safe(self.collect,now)
        self.plan(now)
        self.safe(lambda t:self.mix.tick(self,t),now)
        self.safe(self.keyboard.tick,now)
        self.safe(lambda t:self.meter.event(self.a,t),now)
        self.safe(self.recovery,now)
        if self.home.live:self.home.tick(now)
        if getattr(self,'exporting',None) and self.mix.done:self.safe(self.complete_export,now)
        if self.music.until or self.music.process:self.music.tick(now)
    def complete_export(self,now):
        preset=self.exporting
        self.exporting=None
        title,reason,uid=self.mix.done
        if not reason and uid and title==preset.name and preset.mode==1:
            from . import presets
            from copy import deepcopy
            doc=deepcopy(self.c.studio)
            cfg=doc['lumen']
            if cfg['book'].get(title)==presets.as_dict(preset):
                cfg['bindings'][uid]=title
                try:self.c.change(studio=doc)
                except Exception:reason='Perfil criado. Selecione a paleta de luz na página Perfis para completar o vínculo.'
        self.notes=reason or 'Cópia criada e desativada no Artemis   /   Lumen   /   '+title
        if self.hub:
            from .identity import WARM,GREEN
            self.hub.say(self.notes,WARM if reason else GREEN)
    def safe(self,step,now):
        if self.closed:return
        try:step(now)
        except Exception as exc:
            self.notes='Ajuste visual em pausa. '+str(exc)[:108]
            # Uma falha periférica não interrompe os relógios, a proteção ou o programa principal.
            self.next_sample=now+5.
    def sound(self,config=None):
        config=config or self.scores
        if not self.enabled or self.closed or self.a.lcd.sleep_mode:return 0.,(0.,)*32,config
        sound=self.music.request(config)
        from .lumen_music import choose_palette
        cfg=self.c.studio['lumen']
        if cfg['lcd_source']=='Como no modelo':return sound
        palette=choose_palette(cfg,self.life.current,config,kick=sound[0],lcd=True)
        if cfg['lcd_source']=='Mesmas cores dos LEDs' and self.mix.active.flags&4:
            palette=self.mix.active.tones(time.monotonic(),self.mix.kick)
        return sound[0],sound[1],dict(config,artemis=False,color=palette[0],accent=palette[2],tones=palette)
    def reopen(self):
        if self.closed or self.a.exit_after:return
        self.d.background=False
        if self.hub and self.hub.page and self.hub.top:
            self.hub.top.deiconify();self.hub.top.lift();self.hub.top.focus_set()
            if self.hub.zoom:self.hub.top.state('zoomed')
            return
        first=self.g['welcome']
        if first=='avancado':return self.d.restore()
        self.open(first)
    def open(self,section='hoje',key=None):
        if self.a.exit_after:return
        from .hub import Hub
        if not self.hub:self.hub=Hub(self)
        self.d.background=False
        self.hub.open(section,key)
    def close_window(self):
        if self.g['close'] and self.d.tray.ready:
            if self.hub:self.hub.hide()
            if self.d.open:self.d.page.hide()
            self.a.root.withdraw()
        else:self.a.on_close()
    def stop(self):
        if self.closed:return
        self.closed=True
        self.keyboard.close()
        self.home.shutdown()
        self.a.src.thermal=None
        self.a.renderer.thermal=None
        self.music.on_levels=None
        self.mix.close()
        self.life.close()
        if self.hub:self.hub.close()
        if self.music:self.music.close()
        if self.events:self.events.close()
