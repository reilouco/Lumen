"""Ponte visual do Lumen. Nenhum acesso a PWM, rádio, captura de vídeo ou API externa."""
from __future__ import annotations
from dataclasses import dataclass,replace
from datetime import datetime
import time
from . import aurora,rituais as rules,gatilhos as triggers,sinais,spotify,organismo,ambient,faces,festas
from slguard.windows import tick_ms

@dataclass(frozen=True)
class Snapshot:
    config:dict
    buddy:organismo.Buddy
    song:spotify.Track
    action:object=None
    full:bool=False
    def colors(self,palette,colors=None):
        if palette=='Personalizada' and colors:return tuple(colors)
        if palette=='Criatura':return self.buddy.colors
        if palette=='Capa do Spotify':return self.song.palette if self.config['cover'] else spotify.FALLBACK
        return aurora.PALETTES.get(palette,aurora.PALETTES['Boreal'])
    @property
    def palette(self):
        if not self.action:return self.buddy.colors
        r=self.action.rule
        return self.colors(r['palette'],r['colors'])
    @property
    def kind(self):return self.action.rule['when'] if self.action else ''
    def expand(self,key):
        cfg=self.config
        if (not cfg['enabled'] or not cfg['depth'] or key in rules.SCENES or key in festas.DAYS or key=='glitch' or
            cfg['expansion']==rules.EXPANSIONS[0]):return False
        return self.full or cfg['expansion']==rules.EXPANSIONS[2]

def default_snapshot():
    return Snapshot(rules.fresh(),organismo.Buddy(),spotify.Track())
def shown_buddy(buddy,action):
    if not action:return buddy
    k=action.rule['when']
    mood={'start':'hello','bye':'bye','resume':'hello','return':'hello','level':'prize',
          'medal':'prize','rare':'sky','idle':'sleep','game':'play','play':'music','song':'music',
          'birthday':'prize','christmas':'prize','year':'prize','date':'prize'}.get(k)
    if action.demo and k=='manual' and action.rule.get('arg') in organismo.MOODS:
        mood=action.rule['arg']
    return replace(buddy,mood=mood) if mood else buddy
def panel(conf):
    return faces.KEYS[conf.face-faces.NATIVE] if faces.model(conf.face) else ''

class Life:
    def __init__(self,plus):
        self.plus=plus
        self.active=plus.enabled
        self.engine=triggers.Engine(plus.c.root if self.active else None)
        self.festive=festas.Calendar()
        self.player=spotify.Spotify()
        self.aurora=aurora.Aurora();self.keyboard_light=None
        self.signals=sinais.Signals()
        self.growth=organismo.Growth(plus.c.root if self.active else None)
        self.since=self.next=self.apps_due=self.inputs_due=self.start_wait=0.
        self.idle=0.;self.running=None;self.closing=0.
        self.values={};self.load=None
        self.started=False;self.retry=False;self.resuming=False
        self.pending=set()
        self.current=default_snapshot();self.status='';self.calendar_full=False
        self._failures=0;self._first_failure=0.
        self.cfg=None;self.next_full=0.;self.auto_full=False
        self.on_screen=False
        self.light_key=self.light_start=None
        self.fixed=None
        self.report=None
        if self.active:
            import os
            token=os.environ.pop('SLSTUDIO_CONFERIR_SESSAO','')
            if len(token)==32 and all(x in '0123456789abcdef' for x in token):
                try:
                    import mmap
                    self.with_keys=os.environ.pop('LUMEN_CONFERIR_TECLADO','')==token
                    self.report=mmap.mmap(-1,192 if self.with_keys else 160,tagname='Local\\SLStudio.Conferencia.'+token)
                    self.timeout=time.monotonic()+35
                except OSError:pass
    def configure(self):
        cfg=self.plus.c.studio['life']
        changed=self.cfg is None or self.cfg['enabled']!=cfg['enabled']
        self.cfg=cfg
        self.festive.configure(cfg)
        # Os cartões rápidos originais não devem duplicar o calendário.
        # Mantê-los salvos preserva a escolha se o usuário desligar a agenda.
        reserved={f'{i:032x}' for i,key in ((2,festas.XMAS),(3,festas.NEWYEAR))
                  if self.festive.book.get(key,{}).get('on')}
        self.engine.configure(cfg if not reserved else dict(cfg,rules=[
            r for r in cfg['rules'] if r['id'] not in reserved or r['when'] not in ('year','christmas')]))
        self.apps=any(r['when'] in ('focus','blur') for r in self.engine.rules)
        self.processes=frozenset(r['arg'] for r in self.engine.rules if r['when'] in ('running','quit'))
        self.fields=frozenset(r['when'] for r in self.engine.rules if r['when'] in rules.SENSORS)
        names={r['arg'].casefold() for r in self.engine.rules if r['when']=='signal'}
        if self.active:self.signals.configure(names)
        self.apps_due=self.inputs_due=self.next=0.
        if changed and not cfg['enabled']:
            self.engine.clear();self.plus.direct.event=None;self.aurora.close()
        self.current=replace(self.current,config=cfg)
    def demo(self,rule,seconds=7):
        if not self.cfg['enabled']:raise ValueError('Ative os eventos para experimentar no gabinete.')
        if not self.active:raise ValueError('Abra o Lumen normal para enviar ao gabinete.')
        if self.closing:return
        self.festive.cancel()
        self.engine.try_rule(rule,time.monotonic(),seconds)
        self.next=0.
    def party(self,uid,entry,seconds=0,*,keyboard=None):
        if not self.cfg['enabled']:raise ValueError('Ative os eventos para experimentar no gabinete.')
        if not self.active:raise ValueError('Abra o Lumen normal para enviar ao gabinete.')
        if self.closing:return
        self.festive.start(uid,entry,time.monotonic(),seconds)
        # A opção ainda não salva pertence só a esta execução. Não incluir
        # a preferência no calendário, nos dados da festa ou no perfil fixo.
        if keyboard is not None:self.festive.manual.rule['party_keyboard']=keyboard
        self.engine.demo=None
        self.next=0.
    def end_party(self,pause=False):
        self.festive.cancel(pause)
        event=self.plus.direct.event
        if event and event.rule.get('holiday'):self.plus.direct.event=None
        self.next=0.
    def cancel(self):
        self.festive.cancel()
        self.engine.clear()
        self.plus.direct.event=None
        self.next=0.
    def fire(self,rule):
        if self.plus.direct.hold or self.plus.d.manual:raise ValueError('Volte ao automático em Agora antes de acionar.')
        if self.engine.next.get(rule['id'],0.)>time.monotonic():raise ValueError('Aguarde o intervalo mínimo da regra.')
        self.pending.add(rule['id'])
        self.next=0.
    def goodbye(self):
        """Somente o Sair explícito da bandeja. Fechamento do Windows nunca espera a cena."""
        p=self.plus
        if self.closing or not self.active or p.closed or not self.cfg['enabled']:return False
        if p.events and (p.events.locked or p.events.dark):return False
        eligible=[r for r in self.engine.rules if r['when']=='bye'
                  and self.engine.prev and self.engine.prev.in_scope(r)]
        if not eligible:return False
        r=max(eligible,key=lambda v:v['priority'])
        duration=min(5,max(1,r['seconds']))
        now=time.monotonic()
        self.engine.demo=triggers.Action(r,now,now+duration,True)
        self.closing=now+duration
        self.next=0.
        p.a.root.after(int(duration*1000),p.a.on_close)
        return True
    def inputs(self,now,quiet):
        if now>=self.apps_due:
            self.apps_due=now+1.6
            self.running=sinais.running(self.processes) if not quiet else None
        if now<self.inputs_due:return
        self.inputs_due=now+.8
        self.idle=sinais.idle()
        if quiet or not self.cfg['enabled']:
            self.values={};self.load=None;return
        a=self.plus.a
        # O uso da CPU já existe no painel. Solicitar GPU apenas para um limiar explícito.
        if self.fields:
            z=a.input_values(panel=0,fields=tuple(self.fields))
            self.load=z.load
            self.values={'load':z.load,'gload':z.gpu_load,'cpu':z.temp,'gpu':z.gpu_temp}
        else:
            self.load=a.observe.last.vals.load
            self.values={}
    def fixed_lights(self,now):
        p=self.plus;cfg=self.cfg
        key=p.direct.hold[0] if p.direct.hold else getattr(p.d.manual,'card','')
        if getattr(p.direct,'only_lcd',None) and p.direct.only_lcd():key=''
        music=key=='spotify' and cfg['sync_music'] and self.player.item.playing
        buddy=key=='lumi' and cfg['sync_buddy']
        if (not music and not buddy) or not p.a.lcd.active() or self.on_screen:
            self.fixed=None
            return None
        kind='Vinil' if music else 'Vaga-lumes' if self.current.buddy.mood=='sky' else 'Fôlego'
        if not self.fixed or self.fixed.rule['effect']!=kind:
            rule=rules.seed(101,'manual','Luz da cena aplicada',scene='',seconds=0,
                            effect=kind,palette='Capa do Spotify' if music else 'Criatura',amount=42)
            self.fixed=triggers.Action(rule,now,0.)
        return self.fixed
    def _lights(self,selected,quiet,now):
        self.keyboard_light=None
        p=self.plus;a=p.a
        ctrl=a.control
        enabled=(ctrl.connected and getattr(ctrl.driver,'enabled',False)) if ctrl.resident else a.out.busy()
        override=getattr(p.direct,'app_led','')
        allowed=self.cfg['enabled'] and self.cfg['lights'] and not quiet and a.src.index==0 and not override
        if not allowed or not enabled or getattr(a.src,'lights_out',False):
            if self.aurora.pid:self.aurora.close()
            self.light_key=None
            return
        from .artemis import current
        frame=current(a.src.native)
        pid=frame.pid if frame else None
        if not selected:selected=self.fixed_lights(now)
        if not selected or selected.rule['effect']==aurora.EFFECTS[0]:
            self.light_key=None
            self.aurora.update(pid)
            return
        if self.light_key!=selected.key:
            self.light_key=selected.key
            self.light_start=max(1,tick_ms()-round((now-selected.start)*1000))
        effect=aurora.EFFECTS.index(selected.rule['effect'])
        amount=selected.rule['amount']*self.cfg['intensity']*.01
        # O brilho da SL continuará a passar pela calibração óptica do perfil.
        if p.level==0:amount=0
        kick=0.
        if effect==7 and self.cfg['audio'] and self.player.item.playing:
            kick=p.sound()[0]
        self.keyboard_light=(selected.rule['effect'],effect,selected.start,amount,
                             tuple(self.current.colors(selected.rule['palette'],selected.rule['colors'])))
        self.aurora.update(pid,effect,amount,self.light_start,min(3600000,round(selected.seconds()*1000)),
                           self.current.colors(selected.rule['palette'],selected.rule['colors']),kick)
    def scheduled(self,now):
        if not self.cfg or not self.cfg['enabled']:return False
        # A regra que mantém o LCD pode ganhar somente a saída de luz.
        # Verificar os dois vencedores, sem contar disparos de inatividade.
        return any(a and a.alive(now) and (a.rule.get('holiday') or a.rule.get('when') in triggers.SCHEDULED)
                   for a in (self.current.action,self.engine.current))
    def tick(self,now):
        if not self.active or now<self.next:return
        self.next=now+.12
        p=self.plus;d=p.d;a=p.a;cfg=self.cfg
        visible=p.events
        dark=bool(visible and (visible.locked or visible.dark))
        snap=d.watch.state
        profiles=frozenset(v.id for v in snap.items if v.active) if snap.valid else None
        full=bool(p.full or profiles and ambient.DISPLAY_PROFILE in profiles)
        self.on_screen=full
        kb=getattr(p,'keyboard',None)
        keyboard_song=bool(kb and kb.enabled and kb.attached and kb.config.get('music'))
        self.player.tick(bool((cfg['enabled'] and cfg['spotify'] or keyboard_song) and not dark),now)
        if not cfg['enabled']:
            self.keyboard_light=None
            self.current=Snapshot(cfg,self.current.buddy,spotify.Track(),None,full)
            p.direct.event=None;self.growth.last=None
            return
        self.inputs(now,dark)
        if not self.since:self.since=now
        events=self.pending
        self.pending=set()
        if not self.started and not dark and (a.lcd.active() or now-self.since>5.):
            self.started=True;events.add('start')
        if self.resuming and not dark:
            self.resuming=False;events.add('resume')
        moment=triggers.Moment(now,datetime.now(),full,profiles,p.direct.exe,self.running,self.idle,
                              self.player.item,self.values,signals=self.signals.read(),quiet=dark)
        buddy,awards=self.growth.step(cfg,moment,self.load)
        events.update(awards)
        keep=bool(dark and p.g['sleep']=='Manter')
        suppress=bool((dark and not keep) or not self.engine.demo and
                      (p.direct.hold or d.manual or getattr(p.direct,'sleep_manual',None)))
        selected=self.engine.decide(replace(moment,pulses=frozenset(events),quiet=suppress),scheduled_only=keep)
        if self.engine.screen and self.engine.screen.rule['scene'] not in p.c.cards:
            self.engine.clear();selected=None
        screen=self.engine.screen
        self.calendar_full=False if keep else (p.party_full if getattr(p,'_party_pending',None) is not None else bool(p.full))
        calendar=replace(moment,playing=self.calendar_full,quiet=dark and not keep)
        party=self.festive.choose(calendar,selected,not self.engine.demo and
                      not self.closing and (self.festive.manual is not None or not suppress))
        if party:selected=screen=party
        if not p.closed:p.direct.event=screen
        self.current=Snapshot(cfg,shown_buddy(buddy,screen),self.player.item,screen,full)
        self._lights(selected,dark and not (keep and self.scheduled(now)),now)
        self.status=self.growth.error or self.aurora.error or self.engine.calendar.error
    def run(self,now):
        try:
            due=now>=self.next
            self.tick(now)
            if due:self._failures=0
        except Exception as exc:
            if not self._failures:self._first_failure=now
            self.next=now+(.16,.35,.7,1.4,3.)[min(self._failures,4)]
            self._failures=min(self._failures+1,4)
            # Uma falha pontual de uma entrada não encerra a festa. A
            # retenção é curta e nunca prolonga uma demonstração vencida.
            action=self.current.action
            if now-self._first_failure>=1.2 or not (action and action.alive(now)):
                self.plus.direct.event=None
                self.current=replace(self.current,action=None)
                self.engine.clear()
                self.keyboard_light=None
                self.aurora.close()
            self.status='Eventos pausados. '+str(exc)[:108]
        if self.report is not None:
            try:
                # Conferência curta solicitada pelo instalador. Apenas contadores
                # e estados, sem texto, imagens, nomes ou comandos de entrada.
                import struct
                a=self.plus.a;lcd=a.lcd;ack=self.aurora.receipt;track=self.player.item
                self.report[:80]=struct.pack('<20I',1,int(now*1000)&0xffffffff,
                    a.pref.scene.face,self.engine.current is not None,lcd.active(),lcd.sent,lcd.replies,
                    lcd.missed,bool(self.status),bool(a.renderer.snapshot[3]),track.state,
                    bool(track.title),bool(track.artist),track.cover is not None,track.duration>0,
                    ack.devices if ack else 0,ack.leds if ack else 0,ack.count if ack else 0,
                    ack.effect if ack else 0,bool(a.daily.watch.state.valid))
                mix=self.plus.mix
                light=mix.ack
                self.report[80:128]=struct.pack('<12I',
                    light.count if light else 0,mix.active.flags,light.frames if light else 0,
                    light.native if light else 0,light.editing if light else 0,
                    light.in_artemis if light else 0,light.serial if light else 0,
                    bool(any(mix.level)),int(mix.kick*1000),self.plus.music.pid or 0,
                    bool(self.plus.music.error),bool(mix.error))
                from .performance import processes
                ids=processes(a)
                self.report[128:160]=struct.pack('<8I',*(ids.get(k) or 0 for k in ('LCD','Vídeo','FPS')),
                      getattr(self.player.process,'pid',0) or 0,bool(a.daily.tray.ready),
                      bool(a.control.connected),bool(getattr(a.control.driver,'enabled',False)),mix.orientation)
                if self.with_keys:
                    kb=self.plus.keyboard
                    mode=0
                    if kb.intent:
                        mode=1 if kb.intent.alert else 2 if kb.intent.quiet else 3 if kb.intent.shared else {'solid':4,'paint':5,'spectrum':6,'artemis':7}.get(kb.intent.scene.get('mode'),8)
                    self.report[160:192]=struct.pack('<8I',kb.enabled,kb.attached,kb.art_ready,kb.count,kb.changes,
                        mode, bool(kb.profiles and not kb.profile_error and kb.snapshot and kb.snapshot.grid==kb.latest and kb.status=='2,4 GHz · mapa gravado'),
                        bool(kb.latest and kb.latest==bytes((38,))*312))
                if now>=self.timeout:self.report.close();self.report=None
            except Exception:
                self.report.close();self.report=None
    def close(self):
        self.active=False
        if self.report is not None:self.report.close();self.report=None
        self.plus.direct.event=None
        self.aurora.close();self.player.close();self.signals.close()
        self.growth.flush()
