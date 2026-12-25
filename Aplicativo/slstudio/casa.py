"""A sessão principal só consulta referências e aplica as escolhas do Home Assistant."""
from __future__ import annotations
import time
from . import casa_artemis as catalog,casa_config as config,casa_mqtt as wire,idioma

def screen(s,expected):
    a=s.a;d=s.d;lcd=a.lcd
    if a.renderer.thermal or s.heat.current:return 'Alerta térmico',False,False
    if lcd.sleep_mode:return 'Em repouso',False,False
    if not lcd.active():return 'Parado',False,False
    if lcd.simulation:return 'Simulação',False,False
    if lcd.user_stop or lcd.stop_event.is_set():return 'Encerrando',False,False
    if lcd.status=='LCD em espera':return 'Aguardando o visor',False,False
    if d.pending_lcd or d.pending_start or lcd.confirmed_scene!=(a.pref.scene,a.renderer.revision):
        return 'Aguardando o visor',False,False
    if expected is None or expected!=a.pref.scene:return 'Controles avançados',True,False
    if d.director.rest:return 'Repouso programado',False,True
    if d.director.active and d.director.active.event:
        if d.director.active.event==('mqtt',d.choice.card):return 'Home Assistant',True,True
        return 'Evento',True,True
    if d.manual or d.director.hold:return 'Escolha manual',True,True
    if d.owner:return 'Perfil do Artemis',True,True
    if d.director.running or d.catalog.cycling:return 'Sequência',True,True
    return 'Cena padrão',True,True

class Home:
    def __init__(self,suite,live):
        self.s=suite
        self.live=live
        self.link=None
        self.view=None
        self.last=''
        self.signals=0
        self.cpu_ns=0
        self._job=None
        self._lcd=None
        self._next=0.
        self._defer=0.
        self._replace=False
        self._reset()
        self.cfg=config.Settings()
        if live:
            try:self.cfg=config.read()
            except Exception:
                self.last='stored'
                return
            if self.cfg.enabled:self._open()
    def _reset(self):
        self._state=None
        self._cards=None
        self._revision=-1
        self._lang=None
        self._last_id=None
        self._confirmed=None
        self._profiles=None
        self._scenes=None
        self._foreground=''
        self._base=''
        self._transition=None
        self._lcd=None
        self._pending_profile=None
        self.view=None
    def _open(self):
        self._reset()
        self._replace=False
        try:self.link=wire.Link(self.cfg)
        except Exception:
            self.link=None
            self.last='network'
    def configure(self,cfg,forget=False):
        if not self.live:raise ValueError('Conexão indisponível nesta prévia.')
        if self._job and not self._job.done:raise ValueError('Aguarde a troca de perfil em andamento.')
        if self.link and self.link.thread.is_alive() and self.link._stop.is_set():
            raise ValueError('Aguarde o encerramento da conexão anterior.')
        if forget and (not self.link or not self.link.online):
            raise ValueError('Conecte-se ao servidor atual para remover as entidades.')
        if cfg.node!=self.cfg.node:raise ValueError('Configuração MQTT inválida.')
        if cfg.enabled and self.cfg.enabled and self.link and self.link.online and self.cfg==cfg:
            return
        config.write(cfg)
        self.cfg=cfg
        self.last=''
        self._lcd=None
        self._pending_profile=None
        self._replace=cfg.enabled
        if self.link:self.link.close(forget=forget)
        if not self.link and self._replace:self._open()
    def shutdown(self):
        self._replace=False
        self._lcd=None
        self._pending_profile=None
        if self.link:self.link.close()
    def finish(self):
        self.shutdown()
        if self.link:self.link.thread.join(.45)
    def tick(self,now):
        if not self.live or not (self.link or self._replace):return
        if now<self._next:return
        self._next=now+.14
        start=time.thread_time_ns()
        try:
            if self._replace and (not self.link or not self.link.thread.is_alive()):
                self._open()
            link=self.link
            if not link:return
            if link._stop.is_set() or not self.cfg.enabled:
                if not link.thread.is_alive():
                    if link._forget:self.last='removed' if link.removed else 'remove_failed'
                    self.link=None
                return
            if self._job and self._job.done:
                self.last=self._job.result
                self._job=None
                if self.last=='ok':
                    self._defer=now+.35+max(self.s.g['enter'],self.s.g['leave'])/1000
                elif not self._pending_profile:self._lcd=None
            self._observe(now)
            if link.online:self._commands(link,now)
            else:self._lcd=self._pending_profile=None
        except Exception:
            # Não registrar as credenciais nem interromper a proteção ou a composição.
            self.last='error'
        finally:self.cpu_ns+=time.thread_time_ns()-start
    def _observe(self,now):
        s=self.s
        d=s.d
        c=d.catalog
        state=d.watch.state
        if self._state is not state:
            self._state=state
            if state.valid:
                old=self._profiles
                fresh=catalog.profile_options(state.items,self.cfg)
                if old!=fresh:self._profiles=fresh
                self._base=catalog.device_state(state.items,self.cfg)
                active=state.first()
                self._foreground=(self._profiles.labels.get(active.id) or catalog.text(active.name)) if active else ''
        if self._cards is not c.cards or self._revision!=c.revision or self._lang!=idioma.CURRENT:
            fresh=catalog.lcd_options(c.cards)
            if self._scenes!=fresh:self._scenes=fresh
            self._last_id=None
            self._cards=c.cards;self._revision=c.revision;self._lang=idioma.CURRENT
        current=d.choice.card
        if current!=self._last_id:
            self._last_id=current
            try:self._confirmed=c.cards[current].scene(c.root)
            except Exception:self._confirmed=None
        status,ready,match=screen(s,self._confirmed)
        scene=self._scenes.labels.get(current,'') if match else ''
        if status=='Aguardando o visor':
            if self._transition is None:self._transition=now
            # Manter a última confirmação durante a troca. O novo valor só sai após o USB.
            if now-self._transition<1.6 and self.view and self.view.scene in self._scenes.keys:
                scene,ready,status=self.view.scene,self.view.display,self.view.status
        else:self._transition=None
        art_ok=bool(state.valid and self._profiles and self._profiles.keys)
        profile=self._profiles.labels.get(self._base,'') if art_ok else ''
        foreground=self._foreground if state.valid else ''
        snap=wire.Snapshot(self._profiles,self._scenes,profile,scene,foreground,status,art_ok,ready)
        if self.view!=snap:
            self.view=snap
            self.signals+=1
            self.link.offer(snap)
    def local(self,channel,key):
        if not self.view or not self.link or not self.link.online or self.link._stop.is_set():
            raise ValueError('Conecte o Lumen ao servidor primeiro.')
        if channel=='resume':payload=b'PRESS'
        else:
            names=self.view.profiles if channel=='profile' else self.view.scenes
            payload=(names.labels.get(key,'') if names else '').encode()
        if not wire.unpack_command(channel,payload,self.view):
            raise ValueError('Aguarde a confirmação do dispositivo.')
        now=time.monotonic()
        self._commands(self.link,now,{channel:wire.Request(channel,key,payload.decode(),now+8.,self.link.session)})
    def _commands(self,link,now,commands=None):
        s=self.s
        d=s.d
        if commands is None:
            if not link._input and not self._pending_profile and not self._lcd:return
            commands=link.requests() if link._input else {}
        # Se o usuário mudar de ideia durante uma transação, só a última
        # escolha fica na fila. O LCD desse pedido espera a troca concluir.
        profile=commands.get('profile')
        queued=commands.get('scene') or commands.get('resume')
        if profile:
            if profile.session!=link.session or profile.until<=now:
                self.last='expired'
                return
            self._pending_profile=profile
            self._lcd=None
        if queued:self._lcd=queued
        if self._pending_profile:
            if self._job:return
            profile=self._pending_profile
            self._pending_profile=None
            if profile.session!=link.session or profile.until<=now:self.last='expired'
            elif not self.view.artemis or self._profiles.keys.get(profile.label)!=profile.key:
                self.last='stale'
            else:
                job=catalog.Swap(self.cfg,profile.key,profile.label,profile.until)
                if d.watch.request(job):
                    self.last='pending'
                    self._job=job
                    return
                self.last='busy'
            self._lcd=None
            return
        q=self._lcd
        if not q:return
        if q.until<=now or link.session!=q.session:
            self._lcd=None
            self.last='expired'
            return
        if self._job or now<self._defer or d.director.pending is not None:return
        if (d.director.rest or s.a.lcd.sleep_mode or s.heat.current or s.a.renderer.thermal
                or s.a.exit_after or d.lcd_blocker()):
            self.last='blocked';self._lcd=None;return
        if not d.native_lcd() or d.pending_lcd or d.pending_start:return
        self._lcd=None
        if q.channel=='resume':
            d.director.resume()
            self.last='resume'
        elif self._scenes.keys.get(q.label)==q.key and q.key in d.catalog.cards:
            self.last='scene' if d.director.from_home(q.key,now) else 'blocked'
        else:self.last='stale'
