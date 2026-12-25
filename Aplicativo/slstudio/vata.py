"""Controlador independente do teclado. A janela só publica a intenção atual."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass
import threading,time
from . import vata_cenas as scenes,vata_sync as sync,vata_eventos as events,vata_macro as macro
from .vata_usb import Keyboard,idle,find
from . import vata_memoria as memory
from .sinais import idle as inactive
from .vata_ponte import Bridge

# O prazo de renovação se aplica apenas à iluminação temporária.
RADIO_REFRESH=.24
PROFILE_STABLE=.65
PROFILE_INTERVAL=4.
FIXED_MODES=('solid','paint','gradient','off')

@dataclass(frozen=True)
class Plan:
    name:str
    reason:str
    scene:dict
    rate:int
    pid:int
    alert:object
    quiet:bool
    album:tuple
    fallback:dict
    shared:object=None
    notice:object=None
    sleep:bool=False
    wireless:bool=False
    store:bool=False
    paused:bool=False
    fallback_paused:bool=False

class Controller:
    """Uma única tarefa de iluminação do teclado. Repousa entre quadros, descarta atrasos, nunca acumula uma fila de cores."""
    def __init__(self,suite,device_factory=Keyboard,bridge_factory=Bridge,clock=time.monotonic):
        self.s=suite;self.device_factory=device_factory;self.bridge_factory=bridge_factory;self.clock=clock
        self.task=None;self.closed=False;self.wake=threading.Event()
        self.status='Controle desativado';self.attached=False;self.snapshot=None
        self.reconnections=0;self._seen_connection=False
        self.latest=None;self.art=None;self.art_ready=False;self.title='';self.why=''
        self.wireless=False;self.sleeping=False;self._input_check=0.;self._inactive=False
        self.intent=None;self.fps=0.;self.latency=0.;self.count=0;self.changes=0;self.rate_note=''
        self.config=None;self._preset=None;self._preview_name='';self._until=0.;self._stamp=0.
        self.alerts=events.Events(suite.c.root);self.macros=macro.Engine(suite.c.root)
        self._op=None;self.outcome=None;self.retry=False
        self.guard=threading.Lock();self._notice=-1.
        self.profiles=bool(memory.permitted_maps(suite.c.root))
        self._saving=False;self.profile_error='';self.profile_writes=0;self._failed=None
        self._active=();self._profiles_until=-1.;self._macro_until=0.;self._notify_until=0.
    @property
    def enabled(self):return bool(self.config and self.config['enabled'])
    @property
    def preview(self):return self._preset is not None and self.clock()<self._until
    @property
    def busy(self):return self._op is not None or self._saving
    def set_profiles(self,on):
        with self.guard:
            if self.busy:raise ValueError('Aguarde a conclusão da gravação.')
            if on and not (self.attached and self.wireless and self.snapshot):
                raise ValueError('Conecte o teclado em 2,4 GHz para ativar a troca de perfis.')
            memory.enable_profiles(self.s.c.root,self.snapshot if on else None)
            self.profiles=bool(on);self.profile_error='';self._failed=None
        self.wake.set()
    def configure(self):
        self.config=self.s.c.studio.get('keyboard')
        self.macros.configure(self.config)
        if not self.enabled:
            self.cancel();self.macros.release();self.alerts.windows.stop()
            self.alerts.seen=self.alerts.notice=None
            if self.intent:self.intent=None;self.wake.set()
    def show(self,info,seconds=8,*,scene_name=''):
        if not self.enabled or not self.s.enabled:raise ValueError('Ative o controle do teclado no Lumen.')
        if self.busy:raise ValueError('Aguarde a leitura ou gravação em andamento.')
        self._preset=deepcopy(scenes.checked(info));self._preview_name=scene_name
        self._until=self.clock()+max(2,min(seconds,20))
        self.tick(self.clock())
    def cancel(self):
        self._preset=None;self._preview_name='';self._until=0.
        if self.s.enabled and not self.closed and self.intent:self.wake.set()
    def reconnect(self):
        if self.busy:raise ValueError('Aguarde a conclusão da gravação.')
        self.profile_error='';self._failed=None;self.retry=True;self.wake.set()
    def submit(self,request=None):
        with self.guard:
            if self.busy:raise ValueError('O teclado já tem um pedido em andamento.')
            if self.closed or not self.attached or not self.enabled:raise ValueError('Conecte o K580PRO por USB ou 2,4 GHz.')
            self.outcome=None;self._op=(request,self.clock(),self.snapshot)
        self.wake.set()
    def _idle_time(self,on,now):
        hook=getattr(self.s.events,'keyboard_idle',None)
        if hook:return hook(on,now)
    def tick(self,now):
        s=self.s
        if self.closed:return
        cfg=self.config
        if not s.enabled or not self.enabled or s.a.exit_after:
            self._idle_time(False,now)
            self._active=();self._profiles_until=-1.
            if self.intent:self.intent=None;self.wake.set()
            if self.macros.handle:self.macros.release()
            return
        state=s.d.watch.state
        if state.valid:
            self._active=tuple(p.id for p in state.items if p.active)
            self._profiles_until=now+2.6
        elif now>=self._profiles_until:self._active=()
        active=self._active
        song=s.life.player.item
        # Um perfil do Artemis pode permanecer ativo enquanto a condição
        # das camadas está inativa. Uma regra explícita usa o perfil. Somente
        # a área da janela em primeiro plano liga o padrão automático de jogo.
        full=bool(s.full)
        name,why=scenes.choose(cfg,s.direct.exe,active,full,song.playing)
        if self._preset is not None and (now>=self._until or why=='Aplicativo'):self.cancel()
        info=cfg['scenes'][name]
        ev=s.events
        dark=bool(ev and (ev.locked or ev.dark))
        rest=bool(getattr(s.agenda,'state',None) and s.agenda.state.leds)
        # Só o rádio usa repouso e suspensão automática. O cabo respeita
        # comandos explícitos de apagar luz e continua bloqueando macros na trava.
        snapshot=self.snapshot
        timer=snapshot.settings[24]*30 if self.wireless and snapshot else 0
        elapsed=self._idle_time(bool(timer),now)
        if not timer:
            self._inactive=False;self._input_check=0.
        elif elapsed is not None:self._inactive=elapsed>=timer
        elif now>=self._input_check:
            self._inactive=inactive()>=timer
            self._input_check=now+(.15 if self._inactive else .55)
        asleep=self.wireless and self._inactive and not self.preview
        muted=(self.wireless and (dark or rest and cfg['scope']['rest'] or asleep)) or (
            s.level==0 and (self.wireless or getattr(s,'manual_led',None)==0))
        alert=s.a.src.thermal if cfg['scope']['thermal'] else None
        fired=False
        if now>=self._macro_until:
            try:
                fired=self.macros.tick(self,name,self.attached and not dark and not self.busy and not self.preview)
            except Exception:
                self.macros.release()
                self._macro_until=now+3.
        shared=None
        if alert:name='Alerta térmico';why='Prioridade'
        elif muted:name='Repouso';why='LEDs apagados'
        elif self._preset is not None:name='Prévia';why='Temporária';info=self._preset
        else:
            shared=sync.select(s,cfg,now,why)
            if shared:
                name=shared.title;why=events.SCOPE[shared.group]
                if shared.musical:
                    p=shared.value
                    info=scenes.scene('spectrum',p.strength,p.palette,gain=min(250,max(20,p.sensitivity)),fall=min(900,max(80,p.fall)))
        source_name=self._preview_name if self._preset is not None else name
        paused=bool(not shared and not song.playing and scenes.spotify_scene(cfg,source_name,info))
        if not muted and not alert and not paused and self.attached and (shared.musical if shared else info['mode'] in scenes.MUSICAL):
            s.music.request(s.scores,now)
        album=tuple(song.palette) if song.playing and song.cover is not None and s.life.cfg['cover'] else ()
        self.title=name;self.why=why
        notice=None
        if now>=self._notify_until:
            try:
                notice=self.alerts.step(self,now,full,active,muted,alert)
                if fired and not (alert or muted) and self.alerts.send(cfg,'macro',now):notice=self.alerts.notice
            except Exception:
                self.alerts.notice=None;self.alerts.blocked=True
                self._notify_until=now+3.
        # A ponte do teclado não depende da recuperação do rádio da fan.
        from .artemis import current
        raw=current(s.a.src.native)
        pid=raw.pid if raw else 0
        store=bool(self.profiles and self.wireless and not self.profile_error and info['mode'] in FIXED_MODES
                   and not (muted or alert or shared or notice or self._preset or asleep))
        fallback=cfg['scenes'][cfg['normal']]
        fallback_paused=not song.playing and scenes.spotify_scene(cfg,cfg['normal'],fallback)
        plan=Plan(name,why,info,cfg['rate'],pid,alert,muted,album,fallback,shared,notice,
                  asleep and (not alert or not getattr(alert,'wake',False)),self.wireless,store,paused,fallback_paused)
        self._stamp=now
        if self.intent!=plan:self.intent=plan;self.wake.set()
        if self._notice!=s.device_notice:
            self._notice=s.device_notice
            self.wake.set()
        if self.task is None or not self.task.is_alive():
            self.task=threading.Thread(target=self._worker,name='Lumen · K580PRO',daemon=True)
            self.task.start()
    def close(self):
        self._idle_time(False,self.clock())
        self.closed=True;self.wake.set()
        self.macros.close();self.alerts.windows.stop()
        if self.task and self.task.is_alive():self.task.join((16. if self.wireless else 2.4) if self.busy else .7)
    def _result(self,good,reason):
        with self.guard:self.outcome=(good,reason);self._op=None
    def _operation(self,k):
        pending=self._op
        if not pending:return
        request,when,stamp=pending
        try:
            if self.closed or not self.enabled or self.clock()-when>4 or stamp is not k.snapshot:
                raise ValueError('Conexão alterada. O pedido expirou.')
            if request is None:
                k.refresh();msg='Configuração lida do teclado.'
            else:msg=k.apply(request,self.s.c.root)
            self.snapshot=k.snapshot
            self._result(True,msg)
        except Exception as exc:
            self._result(False,str(exc))
            raise
        finally:self.snapshot=k.snapshot
    def _worker(self):
        k=None;b=self.bridge_factory()
        def release(restore=True):
            nonlocal k
            self.attached=False;self.latest=None;self.fps=0.;self.snapshot=None
            self.sleeping=False;self.wireless=False;self._input_check=0.;self._inactive=False
            if k is not None:
                try:k.close(restore)
                except Exception:pass
                k=None
            try:b.close()
            except OSError:pass
            self.art_ready=False;self.art=None
        meter=self.clock();total=0;sample=0.;later=0.;conflict=0.;probe=0.;stale=0.
        sent=None;written=0.;last_plan=None;eq=scenes.Equalizer();reopen=0.;notice=None
        native=None;route=None;candidate=None;due=0.;allowed=0.;failures=0;bridge_retry=0.
        try:
            while not self.closed:
                self.wake.clear()
                if self.closed:break
                plan=self.intent
                if plan is None:
                    if self.busy:self._result(False,'Controle desativado antes da gravação.')
                    release();self.status='Controle desativado'
                    self.wake.wait();continue
                try:
                    now=self.clock()
                    manual=self.retry
                    if manual:self.retry=False;release();failures=0
                    if k is None:
                        if self.busy:self._result(False,'Teclado reconectado. Confira a leitura e tente novamente.')
                        if now<reopen and self._notice==notice and not manual:
                            self.wake.wait(max(.01,reopen-now));continue
                        self.status='Identificando o teclado…'
                        k=self.device_factory()
                        if self._seen_connection:self.reconnections+=1
                        self._seen_connection=True
                        self.wireless=bool(getattr(k,'wireless',False))
                        self.snapshot=k.snapshot;self.attached=True
                        native=memory.active_grid(k.snapshot) if self.wireless else None
                        route=None;candidate=None
                        checked_notice=self._notice;check_due=now+20.;link_due=now+4.
                        if self.outcome and self.outcome[0]:self.outcome=None
                        sent=None;last_plan=None;meter=now=self.clock();conflict=now+5;probe=0.
                        total=0;sample=0.;written=0.;later=now
                        if self.closed or plan is not self.intent:continue
                    if self._notice!=checked_notice or now>=check_due:
                        checked_notice=self._notice;check_due=now+20.;link_due=now+2.
                        if getattr(k,'path',None) and find()!=k.path:
                            release(False);reopen=0.;continue
                    if self.wireless and not self.busy and not plan.sleep and not self.sleeping and now>=link_due:
                        k.check_link();link_due=now+5.
                    if now>=conflict:
                        conflict=now+5
                        try:idle()
                        except ValueError:release(False);raise
                    if self.busy:
                        self._operation(k);sent=None;written=0.;route=None
                        native=memory.active_grid(k.snapshot) if self.wireless else None
                        candidate=None
                        continue
                    if plan.wireless!=self.wireless:
                        # A troca de conexão também muda a regra de repouso.
                        # Esperar o plano da nova conexão antes de acender a luz.
                        self.wake.wait(.12);continue
                    if self.wireless and plan.sleep:
                        if not self.sleeping:
                            self.sleeping=True;sent=None;self.fps=0.;self.latest=scenes.ZERO
                            k.live=False;candidate=None;route=None
                        self.status='Repouso em 2,4 GHz';self.rate_note=''
                        self.wake.wait(1.);continue
                    if self.sleeping:
                        self.sleeping=False;sent=None;later=now
                        if self.wireless:
                            # Um toque pode chegar ligeiramente antes de o receptor
                            # confirmar o vínculo depois do repouso profundo.
                            try:k.check_link()
                            except ValueError:
                                self.wake.wait(.15)
                                if self.closed:continue
                                k.check_link()
                            link_due=now+5.
                    # Interrupção do compositor: libertar a memória nativa, sem manter
                    # indefinidamente o último quadro de prévia/alarme.
                    if now-self._stamp>3.5:
                        if not stale:k.release();stale=now
                        sent=None;candidate=None;route=None;self.status='Aguardando o Lumen';self.fps=0.
                        self.wake.wait(.4);continue
                    stale=0.
                    if plan is not last_plan:
                        if last_plan is None or plan.scene!=last_plan.scene or plan.name!=last_plan.name or plan.paused!=last_plan.paused:
                            later=now;eq=scenes.Equalizer();probe=0.
                        last_plan=plan
                    info=plan.scene
                    need=not (plan.shared or plan.quiet or plan.alert) and info['mode']=='artemis'
                    if (need or now>=probe) and now>=bridge_retry:
                        try:
                            self.art=b.poll(now,plan.pid);self.art_ready=b.valid;probe=now+1.
                        except (OSError,ValueError):
                            # Um erro na fonte de cores não é uma desconexão USB.
                            self.art=None;self.art_ready=False;bridge_retry=now+.65
                            try:b.close()
                            except OSError:pass
                    self.rate_note=''
                    if plan.alert:
                        frame=bytes(plan.alert.color(now))*104;fast=True
                    elif plan.quiet:
                        frame=scenes.ZERO;fast=False
                    else:
                        if need and self.art is None:
                            info=plan.fallback;self.rate_note='Artemis indisponível · usando a cena normal'
                        mode=info['mode'];levels=();kick=0.
                        paused=plan.fallback_paused if need and self.art is None else plan.paused
                        if mode in scenes.MUSICAL and (not plan.shared or plan.shared.musical):
                            levels,kick=eq.step(now,scenes.music_sample(self.s.music,now,paused),info)
                        if plan.shared:
                            frame=sync.render(plan.shared,now,levels,kick if plan.shared.musical else self.s.mix.kick)
                            fast=plan.shared.moving
                        else:
                            frame=scenes.rendered(info,now,levels=levels,kick=kick,album=plan.album,art=self.art)
                            fast=not paused and (mode in scenes.DYNAMIC or mode.startswith('fx') or need and self.art_ready)
                        if plan.notice and now<plan.notice.end:
                            frame=plan.notice.draw(frame,now);fast=True
                    if self.closed or plan is not self.intent or self.busy:continue
                    refresh=None
                    if (self.profile_error and self._failed is not None and self.wireless and
                        native is not None and not fast and not plan.quiet and not plan.shared and
                        not need and plan.name in self.config['scenes'] and
                        (self._failed!=frame or native==frame)):
                        # A troca anterior não prende os outros perfis. Uma falha
                        # repetida na mesma cena exige um novo pedido explícito.
                        self.profile_error='';self._failed=None
                    # Autorizar somente a imagem final de um perfil local fixo.
                    # Mesmo um quadro imóvel vindo do Artemis continua temporário.
                    persist=(plan.store and self.profiles and not self.profile_error and self.wireless and
                             not fast and frame is not None and frame!=native and not need and
                             info['mode'] in FIXED_MODES)
                    if not persist:candidate=None
                    elif native is None:
                        self.profile_error=memory.SLOT_ERROR
                    else:
                        if candidate!=frame:
                            candidate=frame;due=max(allowed,now+PROFILE_STABLE)
                        if now<due:
                            self.status='Aguardando a troca de perfil';self.fps=0.
                            self.wake.wait(min(.65,due-now));continue
                        with self.guard:
                            if self.busy or not self.profiles or self.closed or plan is not self.intent:continue
                            self._saving=True
                        self.status='Gravando o perfil no teclado…'
                        def ready():
                            return (self.profiles and not self.closed and self.enabled and
                                    self.intent is plan and self.clock()-self._stamp<3.5)
                        try:
                            if k.apply_profile(frame,self.s.c.root,ready):
                                self.profile_writes+=1;allowed=self.clock()+PROFILE_INTERVAL
                                self.snapshot=k.snapshot;native=memory.active_grid(k.snapshot)
                                self.outcome=None;candidate=None;route=None
                                if native!=frame:raise ValueError(memory.SLOT_ERROR)
                            else:candidate=None
                        except Exception as exc:
                            self._failed=frame
                            self.profile_error=str(exc) if isinstance(exc,ValueError) else 'Confira a conexão e releia o teclado.'
                            raise
                        finally:self._saving=False
                        continue
                    if frame is None:
                        k.release();sent=None;route=None
                        self.status='Memória do teclado';self.latest=None
                    elif self.wireless and not fast and frame==native:
                        # O teclado já conhece esta cena. Liberar a sobreposição uma
                        # única vez, inclusive ao sair de uma notificação ou da música.
                        if route!='native':
                            had_live=bool(getattr(k,'live',False))
                            k.release()
                            if had_live:self.count+=1
                            if sent!=frame:self.changes+=1
                        route='native';sent=frame;self.latest=frame
                        self.status='2,4 GHz · mapa gravado'
                    else:
                        self.status='2,4 GHz ativo' if self.wireless else 'USB ativo'
                        self.latest=frame
                        refresh=RADIO_REFRESH if self.wireless else .86
                        if frame!=sent or route!='keys' or now-written>=refresh:
                            start=self.clock()
                            k.display(frame)
                            sample+=self.clock()-start
                            written=self.clock();total+=1;self.count+=1
                            if frame!=sent:self.changes+=1
                            sent=frame;route='keys'
                        if self.wireless and getattr(getattr(k,'radio',None),'reduced',False) and not self.rate_note:
                            self.rate_note='2,4 GHz · paleta ajustada para manter as 104 teclas'
                    failures=0
                    if self.profile_error and self.wireless:self.rate_note=self.profile_error
                    elif now<self._macro_until:self.rate_note='Atalhos indisponíveis'
                    elif now<self._notify_until:self.rate_note='Avisos indisponíveis'
                    if now-meter>=1.:
                        self.fps=total/(now-meter) if fast else 0.
                        if total:self.latency=sample*1000/total
                        total=0;sample=0.;meter=now
                    if fast:
                        later+=1./plan.rate
                        if later<self.clock():later=self.clock()+.001
                        self.wake.wait(max(.001,later-self.clock()))
                    else:
                        self.fps=0.
                        delay=.45 if need else .88
                        if self.wireless and refresh is not None:
                            delay=min(delay,max(.001,written+refresh-self.clock()))
                        self.wake.wait(delay)
                except Exception as exc:
                    if self.busy:self._result(False,str(exc))
                    release(False)
                    self.status=str(exc) if isinstance(exc,ValueError) else 'Conexão interrompida. Tentando reconectar…'
                    self.rate_note=''
                    pause=(.35,.8,1.6,3.,6.,10.)[min(failures,5)]
                    failures=min(failures+1,5)
                    reopen=self.clock()+pause;notice=self._notice
                    self.wake.wait(pause)
        finally:release()
