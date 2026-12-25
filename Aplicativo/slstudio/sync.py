"""O Artemis é o compositor. Não captura janelas nem usa a rede para receber quadros."""
from __future__ import annotations
from dataclasses import dataclass
from contextlib import closing
from .readers import Loopback
import time,threading,collections
from .color import verify,zones,Tune,distance
from .artemis import Stream, Frame
from .selection import Selector
from .geometry import POINTS,palette
from . import motion,ambient
from .service import (old, commands, compare_effect, exclusive, levels, LightingOnlyFan,
                      check_services, singleton, MOTOR_LOCK)
from slguard.local import REGISTER
from slguard.board import read_report
from slguard.windows import tick_ms, service_state
from slguard.protocol import require

ORIGINS=('SL no Artemis','Faixa ASUS','ASUS + memórias','Gradiente de teste')
RESTORE=('Restaurar depois de 3 s','Manter o preto')
PROFILES=('L-Connect  •  2 zonas','Rádio  •  cabo 4+2','Rádio + curva  •  2 fios')
def sample40(src):
    n=len(src)
    if n not in (20,44):raise ValueError('Origem do OpenRGB incompatível.')
    return verify(tuple(tuple(src[round(i*(n-1)/39)]) for i in range(40)))


def fbytes(vals):return bytes(x for c in vals for x in c)

class Sources:
    def __init__(self):
        self.native=Stream().start()
        self.local=None
        self.lights_out=False
        self.thermal=None
        self.optics=None
        self.preview_cabinet=False
        self.index=0
        self.cabinet=False
        self.context=None
        self.extra=(None,0.,'')
        self.close_event=threading.Event()
        self.wake=threading.Event()
        self.reader=threading.Thread(target=self.worker,daemon=True,name='SL · leitura local')
        self.reader.start()
    def change(self,index):
        if index not in range(len(ORIGINS)):raise ValueError('Origem inválida.')
        if index!=self.index:
            self.extra=(None,0.,'Conectando…')
            self.index=index
            self.context=None
            self.wake.set()
    def set_cabinet(self,enabled):
        self.request_cabinet=enabled
        enabled=bool(enabled or self.preview_cabinet)
        if self.cabinet!=enabled:
            self.cabinet=enabled
            self.context=None
            self.wake.set()
    def cabinet_preview(self,enabled):
        self.preview_cabinet=enabled
        self.set_cabinet(getattr(self,'request_cabinet',False))
    def surroundings(self):
        snapshot=self.context
        if self.index or not self.cabinet or not snapshot:return None
        return snapshot[1] if 0<=time.monotonic()-snapshot[0]<1.1 else None
    def read_cabinet(self):
        # A mesma conexão de leitura que atende as fontes ASUS e Corsair.
        # Fora da tela cheia, esta tarefa fica adormecida, sem usar o SDK.
        try:
            with closing(old.Mirror()) as io:
                io.s.settimeout(.14)
                while self.cabinet and self.index==0 and not self.close_event.is_set():
                    extra=ambient.companions(io.sample(5))
                    if self.cabinet and not self.index:self.context=(time.monotonic(),extra)
                    if self.wake.wait(.46):break
        except Exception:
            self.context=None
            self.wake.wait(3.0)
        finally:self.context=None
    def worker(self):
        while not self.close_event.is_set():
            self.wake.clear()
            src=self.index
            if self.close_event.is_set():break
            if src==0 and self.cabinet:
                self.read_cabinet()
                continue
            if src not in (1,2):
                self.wake.wait()
                continue
            io=None
            try:
                io=old.Mirror()
                t0=time.monotonic();n=seq=0;fps=0.
                while self.index==src and not self.close_event.is_set():
                    px=sample40(io.sample(0 if src==1 else 5))
                    t=time.monotonic();seq+=2;n+=1
                    if t-t0>.8:
                        fps=n/(t-t0);n=0;t0=t
                    if self.index==src:self.extra=(Frame(-src,seq,tick_ms(),40,fbytes(px)),fps,'')
                    self.close_event.wait(.042)
            except Exception:
                if self.index==src:self.extra=(None,0.,'Confira a conexão do OpenRGB na porta 6742.')
                self.close_event.wait(1.3)
            finally:
                if io:io.close()
    def status(self):
        alert=getattr(self,'thermal',None)
        if alert is not None:
            # A fan pode acompanhar a mesma fase mesmo na ausência do Artemis.
            stamp=tick_ms()
            return Frame(-6,stamp,stamp,40,bytes(alert.color(time.monotonic()))*40),0.,''
        if getattr(self,'lights_out',False):
            return Frame(-5,0,tick_ms(),40,bytes(120)),0.,''
        if self.index==0:
            real=self.native.status()
            if getattr(self,'local',None) is not None and (not real[0] or real[0].age>1300):
                local=self.local()
                if local is not None:return local,0.,''
            return real
        if self.index==3:return Frame(-3,0,tick_ms(),40,fbytes(palette())),0.,''
        f,rate,err=self.extra
        if not f or f.pid!=-self.index or f.age>1500:return None,0.,err or 'Sem cores recentes do OpenRGB.'
        return f,rate,err
    def close(self):
        self.close_event.set()
        self.wake.set()
        self.native.close()


class Changes:
    """Suprime ruído só quando pequeno e transitório. Uma cor estável sempre converge."""
    def __init__(self):
        self.prev=None;self.since=None
    def changed(self,px,t):
        if px==self.prev:self.since=None;return False
        if self.prev is None or distance(px,self.prev)>=5 or not any(any(c) for c in px):return True
        if self.since is None:self.since=t
        return t-self.since>=.50
    def accept(self,px):self.prev=px;self.since=None

def service_output(source,options,emit,stop,*,recover_only=False,wait_source=False,style=None,allow_palette=None,observation=None):
    """Canal compatível para a montagem atual. Só a função de iluminação do fabricante."""
    with exclusive(),singleton(MOTOR_LOCK,'Feche o painel de verificação do cabo antes de usar a iluminação.'),closing(Loopback()) as reads:
        check_services()
        old.DATA.mkdir(exist_ok=True,parents=True)
        fan=LightingOnlyFan()
        fan.reads=reads
        status=fan.validate_route()
        sess=old.Session(fan)
        require(status.get('IsSyncMbLight') is False and status['Speeds'][0]>0,
                'Confirme a rotação e desative a sincronização ARGB da placa para esse grupo.')
        selected=3
        def settings():
            tune,black=options()
            return tune,1 if selected in ambient.MODES else black
        sel=Selector(source,settings)
        screen=ambient.ScreenPalette()
        changes=Changes()
        gate=motion.PaletteGate()
        try:
            if sess.active:
                emit(note='Recuperando a luz anterior…')
                sess.restore()
                if not recover_only:sess=old.Session(fan)
            if recover_only:return
            emit(note='Aguardando cores da origem…',brightness=levels(sess.base))
            after=time.monotonic()
            next_check=after+1.6
            next_send=0.
            last_request=last_style=colors=last_extra=None
            last_ack=None
            dark=False
            waiting=False
            while not stop.is_set():
                now=time.monotonic()
                if now>=next_check:
                    # Em repouso o painel já recebe o id da cena. A validação
                    # completa de cada escrita continua em LightingOnlyFan.
                    sess.guard()
                    if observation is None:
                        status=fan.validate_route()
                        require(status['Speeds'][0]>0 and not status.get('IsSyncMbLight'),
                                'Rotação ou modo de iluminação mudou. Confira o L-Connect.')
                        current=status['effect_index']
                    else:
                        hw=observation()
                        # Ignorar o pacote que começou antes da última confirmação.
                        current=hw.light_index if hw.updated>after else None
                        if hw.updated>after and current is None and not hw.warning:
                            require(hw.board=='2 fios' and hw.services and hw.devices[:2]==(1,1)
                                    and hw.vals.rpm,'Confira a ligação e o modo da SL no L-Connect.')
                    require(current is None or not sess.active or not sess.last_index or current==sess.last_index,
                            'O controle de luz mudou fora do Lumen.')
                    now=time.monotonic()
                    next_check=now+1.6
                selected=style() if style else 3
                try:request=sel.read()
                except ValueError:
                    # No Lumen, se o compositor sair, soltar a cena e esperar
                    # em leitura. Um erro de conexão com o receptor sempre encerra.
                    if not wait_source:raise
                    if not waiting:
                        sess.restore()
                        changes=Changes()
                        gate=motion.PaletteGate()
                        sel.black_since=None
                        last_request=None
                        screen=ambient.ScreenPalette()
                        last_ack=None
                        waiting=True
                        dark=False
                        emit(note='Sem sinal da origem. Cena original em uso. Aguardando novas cores.',pixels=None,rate=0,animation=None)
                    stop.wait(.27)
                    continue
                waiting=False
                nap=.18
                if request is None:
                    if not dark:
                        sess.restore()
                        changes=Changes()
                        gate=motion.PaletteGate()
                        emit(note='Origem em preto há 3 s. A cena anterior fica ativa até chegarem novas cores.',pixels=None,rate=0,animation=None)
                        dark=True
                        last_ack=None
                elif request!='escuro' and now>=next_send:
                    px,tune=request
                    extra=source.surroundings() if (selected in ambient.MODES and not tune.sampling
                            and isinstance(source,Sources)) else None
                    if request is not last_request or selected!=last_style or extra!=last_extra:
                        if selected!=last_style:screen=ambient.ScreenPalette()
                        style_id=selected if any(any(c) for c in px) or (extra and any(map(any,extra))) else 3
                        colors=(screen.colors(style_id,px,tune,extra) if style_id in ambient.MODES
                                else motion.palette(style_id,px,tune,screen))
                        last_extra=extra
                        mode=3 if style_id==motion.LIT_ONLY else style_id
                        if mode in ambient.MODES and not any(any(c) for c in colors):
                            mode,colors=3,(ambient.BLACK,ambient.BLACK)
                        last_request,last_style=request,selected
                        nap=.085
                    send=(gate.mode!=3 or changes.changed(colors,now)) if mode==3 else gate.changed(mode,colors,now)
                    if send and allow_palette is not None and not allow_palette():
                        # Não acumular pedidos de cor durante um alerta. Na volta,
                        # o seletor lê só a cena atual. Parar e restaurar continuam livres.
                        last_ack=None
                        stop.wait(.27)
                        continue
                    if send:
                        dark=False
                        if stop.is_set():break
                        t=time.monotonic()
                        cmds=motion.build(sess.base,mode,colors)
                        writes=cmds
                        if (mode==3 or mode in ambient.MODES) and gate.mode==mode and sess.active:
                            # Um pedido por escopo alterado. O perfil confirmado
                            # inclui também o brilho e a normalização de branco.
                            unchanged=old.fingerprint(sess.current)
                            writes=[c for c in cmds if unchanged.get(c['Scope'])!=old.signature(c)]
                            if not writes:
                                # Uma alteração de entrada pode resultar na mesma
                                # paleta. Não inventar nova confirmação ou renovar
                                # o instante da última resposta física.
                                if mode in motion.STATIC:changes.accept(colors)
                                gate.colors=colors
                                gate.pending=None
                                stop.wait(.18)
                                continue
                        emit(note='Aguardando confirmação da iluminação…')
                        ef=sess.commit(writes)
                        anim=None
                        if mode in motion.STATIC:
                            applied=compare_effect(ef,cmds)
                            note=('Ambilight · cinema. Duas cores confirmadas.' if mode==ambient.CINEMA else
                                  'Duas zonas confirmadas pelo receptor.')
                            changes.accept(colors)
                        else:
                            anim=motion.Animation.accepted(mode,ef)
                            applied=anim.data['first']
                            if mode==ambient.TRAIL:
                                ambient.check_tracks(anim.data['frames'],cmds)
                                note='Ambilight · dois rastros. Paletas interna e externa confirmadas.'
                            else:note=old.EFFECTS[mode][0]+' na SL com as cores do Artemis.'
                            if min(anim.rates)<30:note+=' Efeito abaixo de 30 fps.'
                            elif anim.changes and min(anim.changes)<30:
                                note+=' A paleta repete quadros em uma das faixas.'
                            changes=Changes()
                        t1=time.monotonic()
                        after=t1
                        gate.accept(mode,colors,t1,anim,t1-t)
                        next_send=max(t+.44,t1+.035)
                        cadence=1/(t1-last_ack) if last_ack is not None and t1>last_ack else 0.
                        last_ack=t1
                        emit(note=note,pixels=applied,count=sess.count,animation=anim,
                             delay=round(sess.rtt*1000),rate=cadence,light_stamp=t1)
                        if mode==3:nap=max(.035,next_send-t1)
                        elif mode==ambient.CINEMA:
                            # Acordar no primeiro horário permitido em vez de
                            # recalcular uma cor que ainda não pode sair.
                            nap=max(.035,next_send-t1,gate.window)
                    elif gate.pending:
                        remaining=gate.last+gate.window-now
                        nap=max(.04,min(.15,remaining)) if remaining>0 else .11
                # O intervalo de repouso é interrompido instantaneamente ao parar.
                stop.wait(nap)
        finally:
            if sess.active:
                emit(note='Restaurando o efeito do L-Connect…')
                sess.restore()
            emit(note='Luz original em uso.',pixels=None,rate=0,animation=None)

@dataclass(frozen=True)
class Snapshot:
    phase:str='idle'
    note:str='Saída desligada. As cores abaixo são uma prévia.'
    count:int=0
    brightness:tuple|None=None
    delay:int=0
    rate:float=0.
    light_stamp:float=0.
    pixels:tuple|None=None
    rpm:int|None=None
    temp:float|None=None
    cooling:str=''
    thermal:bool=False
    stamp:float=0.
    alarm:bool=False
    full_confirmed:bool=False
    interrupted:bool=False
    animation:motion.Animation|None=None
    direct_key:str=''

    def warning(self,now):
        # A telemetria antiga não comprova o estado atual do motor.
        if self.interrupted:return 'interrompida'
        if self.phase!='running' or not self.cooling:return ''
        if not 0<=now-self.stamp<=2.:return 'sem dados'
        if self.alarm:
            return 'confirmado' if self.full_confirmed and now-self.stamp<=1.2 else 'pedido'
        return ''

class Output:
    def __init__(self,source,options):
        self.source=source
        self.options=options
        self.state=Snapshot()
        self.thread=None
        self.stop_event=threading.Event()
        self.pulse=None
        self.mode=0
        self.offer=None
        self.return_light_until=None
    def busy(self):return self.thread and self.thread.is_alive()
    def publish(self,**kwargs):
        from dataclasses import replace
        self.state=replace(self.state,**kwargs)
    def start(self,mode,*,recover=False,authorized_mode=None):
        if mode==2 and authorized_mode not in ('curva','livre'):raise ValueError('Confirme o modo de controle antes de começar.')
        if self.busy():raise RuntimeError('Já há uma saída em uso.')
        if mode not in range(len(PROFILES)):raise ValueError('Saída incompatível.')
        self.mode=mode
        self.offer=None
        self.return_light_until=None
        self.authorized_mode=authorized_mode
        self.pulse=None
        self.state=Snapshot('running','Verificando a conexão…')
        self.stop_event=threading.Event()
        self.thread=threading.Thread(target=self.worker,args=(mode,recover),daemon=False,name='SL · saída')
        self.thread.start()
    def deliver(self,mode,recover):
        if mode==0:
            service_output(self.source,self.options,self.publish,self.stop_event,recover_only=recover)
        else:
            from .radio import board_output, coordinated_output
            if mode==1:board_output(self)
            else:coordinated_output(self)
    def worker(self,mode,recover):
        try:
            self.deliver(mode,recover)
            self.publish(phase='idle',rate=0.,pixels=None,thermal=False)
        except Exception as e:
            reason=old.fmt_error(e)
            if isinstance(e,(FileNotFoundError,PermissionError)):reason='Não foi possível acessar a configuração ou o dispositivo.'
            self.publish(phase='error',note=reason[:250],rate=0.,thermal=False,pixels=None,rpm=None,temp=None,
                         alarm=False,full_confirmed=False,cooling='')
    def mark(self):
        if self.pulse is not None:self.pulse.mark()
    def stop(self,*,return_light=False):
        if (return_light and self.mode==2 and self.busy() and self.state.thermal
                and not self.state.alarm and not self.stop_event.is_set()):
            # Só no botão de parada normal. O pulso e a curva continuam neste
            # intervalo curto. Parar tudo, fechar e erros de motor interrompem já.
            if self.return_light_until is None:self.return_light_until=time.monotonic()+1.65
        else:self.stop_event.set()

class LightingOutput(Output):
    """Saídas do Lumen. O laboratório de controle térmico não é uma rota da janela."""
    @staticmethod
    def validate(mode,recover,approval):
        require(type(mode) is int and mode in (0,1),'O Lumen não assume o motor.')
        if mode==0:
            require(approval is None and not REGISTER.exists(),'A instalação ou a autorização mudou.')
        else:
            from .radio import SceneConsent
            require(not recover and (approval is None or type(approval) is SceneConsent),
                    'Confirmação de cena inválida.')
            require(read_report(REGISTER).checked,'Confirme a ligação 4+2 na UEFI antes de usar a saída direta.')

    def start(self,mode,*,recover=False,authorized_mode=None,expected=None):
        from .resume import valid
        self.validate(mode,recover,authorized_mode)
        require(expected is None or (mode==1 and authorized_mode is None and valid(expected)),
                'A retomada exige a saída direta já confirmada.')
        if self.busy():raise RuntimeError('Já há uma saída em uso.')
        self.expected=expected
        super().start(mode,recover=recover,authorized_mode=authorized_mode)

    def deliver(self,mode,recover):
        self.validate(mode,recover,self.authorized_mode)
        if mode==0:
            service_output(self.source,self.options,self.publish,self.stop_event,recover_only=recover,
                           wait_source=True,style=getattr(self,'style',None),
                           allow_palette=getattr(self,'allow_palette',None),
                           observation=getattr(self,'observation',None))
        else:
            from .radio import board_output
            board_output(self)
