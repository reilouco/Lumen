"""Ponte visual do Lumen. Sem acesso a PCM, tela, serviços, rotação ou rádio."""
from __future__ import annotations
from dataclasses import dataclass
import math,mmap,struct,time,threading,uuid,secrets,colorsys
from slguard.windows import tick_ms
from . import presets as ps,partituras as fx

ZERO=(0,)*7
BLACK=(0,0,0)
NEON=ps.THEMES['Neon']
HEAD=struct.Struct('<4sIQ4I7I3I2I7I4I')
SEQ=struct.Struct('<I')
ACK=struct.Struct('<4sIQ10I')
COLLECT=struct.Struct('<ii16s')
# As seis colunas recebem regiões independentes. A posição é espacial, não o número do LED.
SLICES=((4,10),(0,5),(10,15),(15,21),(21,26),(26,32))
ATTACK=(.22,.39,.17,.13,.11,.08)
def units(a):return tuple(max(0,min(1000,int(v*1000+.5))) for v in a)
class Bars:
    """Ataque de uma amostra e queda temporal. O analisador nativo já remove o ganho global."""
    def __init__(self):
        self.last=0.
        self.height=[0.]*7;self.top=[0.]*7;self.ref=[.18]*6;self.base=[0.]*6
        self.crest=[.89]*6;self.release=[0.]*6
    def step(self,now,kick,energy,bands,sensitivity=100,fall=335,trail=True):
        dt=now-self.last if self.last else 1/30
        if dt>.42 or dt<0:self.__init__();dt=1/30
        self.last=now
        dt=max(.003,min(.16,dt))
        decay=math.exp(-dt*.28)
        last_peak=math.exp(-dt*.09)
        drift=1.-math.exp(-dt*1.3)
        f=sensitivity*.01
        total=0.
        for i,(l,r) in enumerate(SLICES):
            group=bands[l:r]
            mag=.66*max(group)+.34*sum(group)/len(group)
            # Guardar a diferença entre graves, voz e pratos até em mixagens comprimidas.
            self.ref[i]=max(.13,mag,self.ref[i]*decay)
            self.base[i]+=drift*(mag-self.base[i])
            floor=min(.94*self.base[i],.80*self.ref[i])
            relative=max(0.,(mag-floor)/(self.ref[i]-floor))
            amount=.76*relative+.20*mag+kick*ATTACK[i] if energy else 0.
            # Normalizar por coluna depois da mistura do ataque. Impede que
            # apenas os graves alcancem o topo, preservando o silêncio real.
            self.crest[i]=max(.89,self.crest[i]*last_peak,amount)
            amount/=self.crest[i]
            total+=amount
            previous=self.height[i]
            target=amount*f
            # Um ataque isolado de 33 ms não deve sumir na interpolação a
            # 60 Hz. Segurar só a crista, por um pacote, antes da queda.
            if energy and target>=.94 and target>previous+.12:self.release[i]=now+.042
            tail=previous if energy and now<self.release[i] else previous-dt*1000/fall
            self.height[i]=min(1.,max(target,tail))
        self.height[6]=min(1.,max(((total/6)*.61+.28*energy+.44*kick)*f if energy else 0.,
                                  self.height[6]-dt*1000/fall))
        for i,h in enumerate(self.height):
            self.top[i]=max(h,self.top[i]-dt*465/fall) if trail else 0.
        return units(self.height),units(self.top)

@dataclass(frozen=True)
class Report:
    tick:int
    count:int
    orientation:int
    frames:int
    previews:int
    native:int
    missed:int
    flags:int
    serial:int
    editing:int
    in_artemis:int

@dataclass(frozen=True)
class Plan:
    flags:int=0
    strength:int=100
    flip:int=0
    style:int=0
    palette:tuple=NEON
    bg:int=0
    sensitivity:int=100
    fall:int=335
    trail:bool=True
    pixels:bytes=b'\0\0\0\xff'*84
    effect:int=1
    speed:int=100
    title:str=''
    source:str=''
    rate:int=100
    def tones(self,now,kick):
        return vary(self.source,self.palette,self.rate,now,kick)

# No protocolo LMU2, 2 substitui a cor final por pixels opacos, inclusive
# durante edição, perfis nativos e eventos. O bloco expira se o Lumen sair.
BLACKOUT=Plan(flags=2,title='Repouso programado')

def thermal_plan(alert,now,observe=False):
    flags=2|(8 if observe or alert.demo else 0)
    return Plan(flags=flags,pixels=bytes((*alert.color(now),255))*84,title=alert.title)

class Mix:
    """O relógio de áudio só publica o último quadro. Nunca chama Tk nem produz uma fila."""
    def __init__(self,*,realtime=False):
        self.lock=threading.RLock()
        self.pid=self.seq=self.token=self.last=self.retry=self.poll_at=0
        self.ask=self.preview=self.error=self.status=''
        self.preview_settings=self.preview_keyboard=None
        self.ack=self.mm=self.preview_preset=self.snapshot=self.done=None
        self.bars=Bars();self.active=Plan()
        self.level=self.peak=ZERO
        self.audio_at=self.preview_until=self.deadline=self.want_until=self.test_until=0.
        self.request_title='';self.orientation=0
        self.cfg_key=None;self.solo=None;self.closed=False;self.meter_time=0.;self.local_ready=False
        self.current='';self.from_book=None;self.kick=0.;self.observe_until=0.;self.colors=None
        self.extended=False;self._profiles=();self._profile_until=0.;self._profile_pid=None
        self.continuity=None
        self.pulse_id=None;self.pulse_root=None
        self.festival_id=self.festival=None
        self.realtime=realtime
        self._wake=threading.Event()
        self._task=None
        self.clock_failures=0
        self.last_good=0.
        from .solo import Local
        self.local=Local()
    def fan(self):
        if self.closed or self.mm is not None:return
        return self.local.sample(time.monotonic(),self.level,self.peak,self.kick)
    def _write(self,stamp,plan):
        m=self.mm
        if m is None:return
        self.seq=(self.seq+2)&0x7ffffffe or 2
        when=time.monotonic()
        palette=plan.tones(when,self.kick)
        header=HEAD.pack(b'LMU2',self.seq,stamp,plan.flags,plan.strength,plan.flip,plan.style,
                         *self.level,*(int(c[1:],16) for c in palette),plan.bg,plan.effect,
                         *self.peak,self.token,plan.speed,int(when*1000)%12000 if plan.effect==9 else 0,0)
        # Preparar tudo antes de sinalizar escrita. Uma falha de cálculo
        # jamais deixa o contador ímpar ou um pedaço do quadro no canal.
        if len(plan.pixels)!=336:raise ValueError('Quadro de iluminação inválido.')
        packet=header.ljust(128,b'\0')+plan.pixels
        SEQ.pack_into(m,4,self.seq-1)
        m[0:4]=packet[:4]
        m[8:464]=packet[8:]
        SEQ.pack_into(m,4,self.seq)
        self.last=stamp
    def _clear(self):
        if self.mm is not None:
            try:
                self.token=0
                self._write(tick_ms(),Plan())
            except (OSError,ValueError):pass
            self.mm.close()
        if self.request_title:self._result('A conexão mudou. Confira a categoria Lumen antes de enviar de novo.')
        self.extended=False
        self.mm=self.ack=self.snapshot=None
        self.continuity=None
        self.colors=None
        self.pid=self.last=self.poll_at=0;self.audio_at=0.;self.retry=0
        self.level=self.peak=ZERO
        self.cancel()
    def close(self):
        self._stop_festival()
        self._stop_pulse()
        with self.lock:
            self.closed=True
            self._clear()
            self._wake.set()
        if self._task and self._task is not threading.current_thread():self._task.join(.35)
    def levels(self,now,kick,energy,bands):
        try:
            with self.lock:
                plan=self.active
                if self.closed or not plan.flags&4 or now-self.meter_time>1.1:return
                if not energy and not any(self.level) and not any(self.peak):return
                self.level,self.peak=self.bars.step(now,kick,energy,bands,plan.sensitivity,plan.fall,plan.trail)
                self.kick=kick
                self.audio_at=now
                self._write(tick_ms(),plan)
        except (OSError,ValueError,TypeError,struct.error,ArithmeticError):
            self.error='O quadro musical foi descartado. A próxima leitura será usada.'
    def _result(self,reason,uid=''):
        self.done=(self.request_title,reason,uid)
        self.request_title='';self.token=0;self.deadline=0
    def transfer(self,preset):
        with self.lock:
            if self.token:raise ValueError('Aguarde o envio anterior.')
            if not self.ack or tick_ms()-self.ack.tick>1300:raise ValueError('Abra o Artemis com o plugin Lumen ativo ou salve uma cópia em ZIP.')
            if preset.mode==2 and preset.effect>=fx.FIRST and not self.extended:
                raise ValueError('Atualize o plugin Lumen do Artemis para a versão 1.3. O ZIP pode ser salvo agora.')
            token=secrets.randbelow(0x7ffffffe)+1;now=tick_ms()
            packet=preset.packet(token,now)
            self.mm[1024:1600]=packet
            self.token=token;self.request_title=preset.name;self.deadline=time.monotonic()+7.5
            self.done=None
            self._write(now,self.active)
    def show(self,preset,seconds=8,settings=None,*,keyboard=None):
        if not self.ack:
            if not self.local_ready:raise ValueError('Ative a iluminação e a fonte Artemis. Para a fan local, confira Configurações.')
            if '1' not in preset.mask[:40]:raise ValueError('Sem o Artemis, a prévia pode testar apenas os pontos da fan.')
        self.preview_settings=dict(settings) if settings is not None else None
        self.preview_keyboard=keyboard
        self.preview_preset=preset;self.preview_until=time.monotonic()+min(12,max(.5,seconds))
    def cancel(self):
        self.preview_settings=self.preview_preset=self.preview_keyboard=None;self.preview_until=self.test_until=self.want_until=0.
    def sample(self):
        self.snapshot=None;self.want_until=time.monotonic()+1.75;self.sample_after=tick_ms()+90
    def _read(self,stamp,now):
        if not self.mm:return
        if self.ack and stamp-self.ack.tick>1300:self.ack=None
        if self.token and now>self.deadline:self._result('O Artemis não confirmou o envio. Confira a categoria Lumen antes de repetir.')
        if stamp<self.poll_at:return
        self.poll_at=stamp+115
        raw=self.mm[512:960]
        magic,pid,t,*items=ACK.unpack_from(raw)
        if magic!=b'LMR2' or pid!=self.pid or not -90<=stamp-t<1250 or self.mm[512:528]!=raw[:16]:return
        if self.ack and t==self.ack.tick:return
        a=self.ack=Report(t,*items);self.orientation=a.orientation
        self.continuity=struct.unpack_from('<III',raw,432) if raw[444:448]==b'LCM1' else None
        self.extended=struct.unpack_from('<I',raw,428)[0]==fx.CAPABILITY
        if self.observe_until>now and a.flags&8:
            data=raw[64:400]
            self.colors=tuple('#'+data[k:k+3].hex() if data[k+3]==255 else '#141624' for k in range(0,336,4))
        if self.want_until>now and a.flags&8 and t>=self.sample_after:
            rgb=raw[64:400]
            self.snapshot=tuple('#'+rgb[k:k+3].hex() if rgb[k+3]==255 else None for k in range(0,336,4))
            self.want_until=0.
        if self.token:
            token,state,uid=COLLECT.unpack_from(raw,400)
            if token==self.token:
                if state==2:self._result('',str(uuid.UUID(bytes_le=uid)))
                elif state<0:self._result({-2:'O pedido expirou. Aguarde um instante e envie de novo.',
                    -3:'Já existe uma cópia com esse nome no Artemis. Escolha um novo nome.'}.get(state,
                    'O Artemis não confirmou a importação. Confira a categoria Lumen ou salve um ZIP.'))
    def update(self,pid,plan,now):
        with self.lock:
            if self.closed:return
            if pid!=self.pid:
                if self.pid:self._clear()
                if not pid or now<self.retry:return
                try:self.mm=mmap.mmap(-1,2048,tagname='Local\\Lumen.Mix2.'+str(int(pid)))
                except OSError:
                    self.retry=now+3.;self.error='Não foi possível abrir o canal do Artemis.';return
                self.pid=pid;self.error=''
            if not pid:return
            self.meter_time=now
            stamp=tick_ms()
            self._read(stamp,now)
            if not plan.flags&4 or now-self.audio_at>.45:
                if any(self.level) or any(self.peak):self.bars=Bars()
                self.level=self.peak=ZERO;self.kick=0.
            if self.active!=plan or stamp-self.last>325:
                self.active=plan;self._write(stamp,plan)


    def _stop_pulse(self):
        if self.pulse_id is not None:
            try:self.pulse_root.after_cancel(self.pulse_id)
            except Exception:pass
        self.pulse_id=self.pulse_root=None
    def _pulse(self,p):
        # A janela oculta atualiza em ritmo lento. Só o pacote de cores
        # acompanha a animação, sem consultas adicionais a sensores ou USB.
        self.pulse_id=None
        now=time.monotonic()
        alert=getattr(p.a.src,'thermal',None)
        if self.closed or not alert or self.mm is None or alert.effect=='solid' or p.a.exit_after:return
        if now-self.meter_time>1.3 or (alert.demo and now-alert.start>=6.):return
        with self.lock:
            plan=thermal_plan(alert,now,max(self.want_until,self.observe_until)>now)
            if self.active!=plan:
                self.active=plan
                self._write(tick_ms(),plan)
        self.pulse_id=p.a.root.after(25,self._pulse,p)
    def _temperature(self,p,alert,now):
        frame=p.a.src.native.status()[0]
        pid=frame.pid if frame and 0<=frame.age<1300 else None
        self.local.update(None,now)
        self.local_ready=False
        if alert.demo:self.observe_until=max(self.observe_until,now+.30)
        plan=thermal_plan(alert,now,max(self.want_until,self.observe_until)>now)
        self.update(pid,plan,now)
        if self.mm is not None and alert.effect!='solid':
            if self.pulse_id is None:
                self.pulse_root=p.a.root
                self.pulse_id=p.a.root.after(25,self._pulse,p)
        else:self._stop_pulse()
        count=self.ack.count if self.ack and self.ack.flags&2 else 0
        self.status=alert.title+(' · '+str(count)+' LEDs' if count else ' · aguardando o Artemis')
    def _stop_festival(self):
        with self.lock:
            self.festival_id=self.festival=None
            self._wake.set()
    def _party_frame(self,now):
        from . import festa_luz,festas
        key,d,epoch,amount,local,until=self.festival
        flags=2|(8 if max(self.want_until,self.observe_until)>now else 0)
        if key=='@track':
            # Fan sem o Artemis ou plugin 1.2. A prioridade de edição pertence ao Artemis.
            preset,explicit=d
            elapsed=now if preset.effect==9 and preset.speed==100 else max(0.,now-epoch)
            rgba=fx.rgba(preset.effect,preset.colors,elapsed*preset.speed*.01,amount,self.orientation if not local else 0,preset.mask)
            mode=(2|64) if explicit else 32
            return Plan(flags=mode|(flags&8),pixels=rgba,title=preset.name)
        if key=='glitch':
            from . import glitch
            return Plan(flags=flags,pixels=glitch.frame(now,amount,self.orientation),title='Glitch')
        countdown=festas.midnight(d,festas.datetime.now()) if key==festas.NEWYEAR else 0
        data=festa_luz.frame(key,max(0.,now-epoch),amount,d['color'],self.orientation,countdown)
        return Plan(flags=flags,pixels=data,title=festas.DAYS[key].title)
    def _festival_step(self,p):
        with self.lock:
            now=time.monotonic()
            if (self.closed or not self.festival or p.a.exit_after or getattr(p.a.src,'lights_out',False) or
                    getattr(p.a.src,'thermal',None) or now>=self.festival[-1]):return False
            plan=self._party_frame(now)
            if self.festival[-2]:self.local.update(plan,now)
            elif self.mm is None:return False
            if self.active!=plan or tick_ms()-self.last>325:
                self.active=plan
                self._write(tick_ms(),plan)
            self.last_good=now
            return True
    def _clock(self,p):
        # Só produz cor em memória. Não chama Tk, não consulta sensores
        # e não tem fila. Uma pausa da janela não congela o relógio de luz.
        while True:
            with self.lock:
                if self.closed:return
                self._wake.clear()
                job=self.festival_id
                epoch=self.festival[2] if job is not None else 0.
            if job is None:
                self._wake.wait()
                continue
            now=time.monotonic()
            delay=.025-(now-epoch)%.025
            if self._wake.wait(max(.001,delay)):continue
            try:
                with self.lock:
                    if job is not self.festival_id:continue
                    if not self._festival_step(p):self.festival_id=None
            except Exception:
                # Só uma nova passagem do compositor pode rearmar o relógio.
                with self.lock:
                    if job is self.festival_id:self.festival_id=None
                    self.clock_failures+=1
    def _publish_animation(self,p,record,pid,now):
        with self.lock:
            same=bool(self.festival_id is not None and self.festival and self.festival[:-1]==record[:-1]
                      and (pid or 0)==self.pid and (not pid or self.mm is not None))
            self.festival=record
            # A janela renova o prazo e lê o retorno. Só o relógio produz os
            # quadros intermediários. Uma nova seleção começa imediatamente.
            plan=self.active if same else self._party_frame(now)
            if not same:self.local.update(None if pid else plan,now)
            if pid:self.update(pid,plan,now)
            else:
                if self.pid:self._clear()
                self.active=plan;self.meter_time=now
                self.level=self.peak=ZERO;self.kick=0.
            if self.realtime and (not pid or self.mm is not None) and not self.closed:
                if not same:
                    self.festival_id=object()
                    self._wake.set()
                if self._task is None or not self._task.is_alive():
                    self._task=threading.Thread(target=self._clock,args=(p,),daemon=True,name='Lumen · luz do gabinete')
                    self._task.start()
            return plan
    def _celebrate(self,p,key,pid,now):
        from . import festas
        life=p.life
        action=getattr(life.current,'action',None)
        festive=bool(action and action.rule.get('holiday'))
        if festive:
            if not action.alive(now):return False
            key=action.rule['scene']
        elif (key!='glitch' and key not in festas.DAYS) or not p.a.lcd.active():return False
        cfg=life.cfg
        if not cfg['enabled'] or not cfg['lights'] or not cfg['intensity']:return False
        d={'amount':100} if key=='glitch' else festas.details(cfg,key,action)
        until=now+3.5
        if key=='glitch' and getattr(life,'report',None) is not None:
            # Durante a conferência curta, solicitar também o retorno das cores
            # já aplicadas pelo Artemis. Sem leituras extras no uso normal.
            self.observe_until=max(self.observe_until,until)
        if festive and action.end:
            until=min(until,action.end)
            self.observe_until=max(self.observe_until,until)
        record=(key,d,action.start if festive else 0.,d['amount']*cfg['intensity']*.01,not pid,until)
        plan=self._publish_animation(p,record,pid,now)
        if not pid:self.status=plan.title+' · '+festas.idioma.tr('Só a fan')
        elif self.ack and self.ack.flags&2:self.status=plan.title+' · '+str(self.ack.count)+' LEDs'
        else:self.status=plan.title+' · '+festas.idioma.tr('Aguardando o plugin Lumen')
        return True
    def _track(self,p,preset,pid,now,explicit):
        data=(preset,explicit)
        record=self.festival
        epoch=record[2] if record and record[0]=='@track' and record[1]==data else now
        until=min(now+3.5,self.preview_until) if explicit and self.preview_preset is not None else now+3.5
        self._publish_animation(p,('@track',data,epoch,preset.intensity,not pid,until),pid,now)
        self.status=preset.name+(' · Só a fan' if not pid else ' · Artemis')
    def tick(self,p,now):
        if not p.enabled or self.closed:return
        a=p.a
        alert=getattr(a.src,'thermal',None)
        if alert:
            if self.festival:self._stop_festival()
            self._temperature(p,alert,now)
            return
        if self.pulse_id is not None:self._stop_pulse()
        rest=getattr(getattr(p,'agenda',None),'state',None)
        if rest and rest.leds:
            if self.festival:self._stop_festival()
            # A fonte local já fornece preto. Manter a leitura comum do
            # plugin para reencontrar o Artemis se ele reiniciar na faixa.
            frame=a.src.native.status()[0]
            pid=frame.pid if frame and 0<=frame.age<1300 else None
            self.local.update(None,now)
            self.local_ready=False
            self.update(pid,BLACKOUT,now)
            self.status='Repouso  ·  LEDs apagados' if pid and self.ack else 'Repouso  ·  fan local'
            return
        from .artemis import current
        frame=current(a.src.native)
        pid=frame.pid if frame else None
        if not pid and self.pid:self.update(None,Plan(),now)
        ctrl=a.control
        enabled=(ctrl.connected and getattr(ctrl.driver,'enabled',False)) if ctrl.resident else a.out.busy()
        keep_event=bool(rest and getattr(rest,'event',False) and p.g['sleep']=='Manter')
        quiet=bool((a.lcd.sleep_mode and not (rest and rest.lcd)) or
                   not keep_event and p.events and (p.events.locked or p.events.dark))
        can=bool(enabled and a.src.index==0 and not quiet and p.level and not a.exit_after)
        cfg=p.c.studio['lumen']
        can=can and bool(pid or (cfg['offline'] and ctrl.connected and ctrl.resident))
        self.local_ready=bool(can and not pid)
        if self.preview_until<=now:self.preview_settings=self.preview_preset=self.preview_keyboard=None
        if not can and self.preview_preset is not None:self.cancel()
        state=p.d.watch.state
        if state.valid and pid:
            self._profiles=tuple(v.id for v in state.items if v.active)
            self._profile_until=now+2.6;self._profile_pid=pid
        elif not pid or self._profile_pid!=pid or now>=self._profile_until:self._profiles=()
        app=getattr(p.direct,'app_led','')
        # A passagem direta deixa o Artemis compor os LEDs, mesmo em festa.
        # A seleção anterior fica intacta e volta pelo mesmo resolvedor.
        if app and self.preview_preset is not None:self.cancel()
        choice=('' if app=='@artemis' else app) if app else ps.find(cfg,p.tag,self._profiles,p.direct.exe)
        key=(id(cfg),choice)
        if key!=self.cfg_key:
            self.cfg_key=key
            self.from_book=ps.get(choice,cfg['book'][choice]) if choice else None
        self.current=choice
        preset=self.preview_preset or self.from_book
        player=p.life.current.song
        native=bool(self.ack and self.ack.native)
        explicit=self.preview_preset is not None
        cfg=ps.response(cfg,preset)
        if explicit and self.preview_settings is not None:cfg=self.preview_settings
        from .vida import panel
        key=panel(a.pref.scene)
        # Só o efeito acionado pelo conteúdo do visor é opcional. Acima
        # continuam valendo a proteção térmica, a agenda e as prévias de LED.
        if getattr(p.direct,'only_lcd',None) and p.direct.only_lcd():key=''
        # Mantenha alertas e repouso em primeiro lugar. Um vínculo de luz ou uma
        # escolha explícita no editor vale mais que a luz embutida na cena do LCD.
        action=getattr(p.life.current,'action',None)
        festive=bool(action and action.rule.get('holiday'))
        if can and not app and not explicit and (not preset or (festive and not cfg['pin'])) and self._celebrate(p,key,pid,now):return
        if can and preset and preset.mode==2 and preset.effect>=fx.FIRST and not (pid and self.extended):
            self._track(p,preset,pid,now,explicit or bool(app))
            return
        if self.festival:self._stop_festival()
        has_music=key=='musica' or p.rule['beat']
        spotify=key=='spotify' and player.playing and p.life.cfg['audio']
        pref=cfg['route']
        route=(pref==ps.ROUTES[0] and (has_music or spotify) or pref==ps.ROUTES[1] and key=='musica' or pref==ps.ROUTES[2])
        full=p.life.current.full and not (cfg['full'] or key=='musica')
        requested=bool(cfg['bars'] and route and not full)
        if app=='@artemis':requested=False
        if preset:requested=bool(preset.mode==1 and (cfg['bars'] or explicit or app))
        if not can:requested=False
        allow_native=bool(can and native and cfg['bars'])
        audio=requested or allow_native
        source=cfg['source']
        palette=base_palette(source,cfg['colors'],p.life.current,p.scores)
        mask=cfg['mask'];strength=cfg['amount'];effect=1;speed=100
        pixels=None
        # 1 música automática, 2 prévia, 4 dados de música, 8 amostra,
        # 16 cena local, 32 imagem fixa, 64 prévia deliberada mesmo na edição.
        flags=0
        if preset and can:
            effect=preset.effect if preset.mode==2 else 1;speed=preset.speed;strength=preset.intensity;palette=preset.colors
            source=preset.source if preset.mode==1 else ''
            if source:palette=base_palette(source,palette,p.life.current,p.scores)
            mask=preset.mask;pixels=preset.rgba()
            if preset.mode==0:flags|=2 if explicit else 32
            if preset.mode==2:
                flags|=16
                if effect==7 and player.playing and p.life.cfg['audio']:audio=True
            if explicit or app:flags|=64
        if audio:
            p.music.request(p.scores,now)
            flags|=4
            if requested:flags|=1
        if pid and max(self.want_until,self.observe_until)>now and not quiet:flags|=8
        if pixels is None:pixels=_alpha(mask)
        plan=Plan(flags,strength,cfg['flip'],ps.STRIPS.index(cfg['style']),palette,cfg['background'],
                  cfg['sensitivity'],cfg['fall'],cfg['trail'] and source!='Cor fixa',pixels,effect,speed,self.current,
                  source,preset.speed if preset and preset.mode==1 else cfg['rate'])
        offline=bool(not pid and can and flags&(1|2|16|32) and '1' in mask[:40])
        self.local.update(plan if offline else None,now)
        if not pid:
            with self.lock:
                self.active=plan if offline else Plan()
                self.meter_time=now
                if not offline or now-self.audio_at>.45 and any(self.level):
                    self.level=self.peak=ZERO;self.kick=0.
            self.status=('Prévia local  ·  só a fan' if explicit else 'Lumen local  ·  só a fan') if offline else 'Aguardando Artemis'
            return
        self.update(pid,plan,now)
        a=self.ack
        if not a:self.status='Aguardando o plugin Lumen'
        elif quiet:self.status='Luzes em pausa'
        elif explicit:self.status='Prévia no gabinete'
        elif not can:self.status='Ative os LEDs com a fonte Artemis'
        elif app:self.status='Aplicativo · '+(choice or 'Artemis')
        elif native:self.status='Pincel musical do Artemis' if allow_native else 'Barras desativadas'
        elif a.editing:self.status='Editando no Artemis'
        elif a.in_artemis:self.status='Perfil nativo do Artemis'
        elif preset and preset.mode==1 and not cfg['bars']:self.status='Barras desativadas'
        elif choice:self.status=choice
        elif audio:self.status='Barras ativas' if any(self.level) else 'Aguardando som'
        elif full:self.status='Tela cheia · Artemis'
        else:self.status='Cores do Artemis'

from functools import lru_cache

@lru_cache(maxsize=12)
def _alpha(mask):
    return b''.join(b'\0\0\0\xff' if m=='1' else b'\0\0\0\0' for m in mask)

def base_palette(source,custom,snap,score):
    if source=='Cores da capa':
        return tuple(snap.colors('Capa do Spotify')) if snap and snap.config['cover'] and snap.song.cover is not None else tuple(custom)
    if source=='Cores do modelo':return score['color'],score['accent'],'#fff2d6'
    if source=='Cor fixa':return (custom[0],)*3
    return ps.THEMES.get(source,tuple(custom))

def vary(source,base,rate,now,kick=0.):
    if source not in ('Espectro','Ciclo de cores','No ritmo'):return base
    t=(now*rate/1400.)%1.
    def hue(h):
        return '#'+bytes(round(x*255) for x in colorsys.hsv_to_rgb(h%1.,.84,1.)).hex()
    if source=='Espectro':return (hue(t),hue(t+.32),hue(t+.64))
    if source=='Ciclo de cores':return (hue(t),)*3
    from .identity import lerp
    phase=t*3.;k=int(phase)%3;v=phase-k
    def tone(j):
        a,b,c=(base[(j+k+x)%3] for x in range(3))
        return lerp(lerp(a,b,v),lerp(b,c,v),min(1.,kick*.86))
    return tuple(tone(i) for i in range(3))

def choose_palette(cfg,snap,score,now=None,kick=0.,lcd=False):
    separate=lcd and cfg['lcd_source']!='Mesmas cores dos LEDs'
    source=cfg['lcd_source'] if separate else cfg['source']
    if source=='Como no modelo':return None
    base=base_palette(source,cfg['lcd_colors'] if separate else cfg['colors'],snap,score)
    return vary(source,base,cfg['lcd_rate'] if separate else cfg['rate'],time.monotonic() if now is None else now,kick)

