"""Saídas do Núcleo. O painel fornece conteúdo, nunca decide o PWM do serviço."""
from __future__ import annotations
from collections import deque
from dataclasses import replace
import time,threading,struct
from slguard.local import REGISTER,STATE,atomic
from slguard.protocol import require
from .independent import DirectOutput,ManualSession
from . import native_link as link,rgbstream,fileiras
from .sync import Output,Snapshot
from .routing import Route
from . import lcscreen
from .service import old
from .session_stats import Transfers,StaticDelivery
from .light_recovery import LightRecovery
from .radio_trace import RadioTrail
from .cadencia import worker_priority,fill,distribute

class Cadence:
    """Usa o horário das respostas já recebidas. Não consulta o rádio nem espera."""
    def __init__(self,trial=False):
        self.rest=.295 if trial else .440
        self.period=self.rest
        self.at=self.burst=self.stamp=None
        self.synced=False
        self.feedback=False
    def ahead(self,now):
        if self.at is None:return .085
        return (self.at-now)%self.period
    def allows(self,now):
        # O Núcleo descarta lotes com mais de 175 ms. Reservar tempo
        # para o agendador e evitar uma escrita na borda do ciclo.
        left=self.ahead(now)
        return (.018<=left<=.107) if self.synced else (.024<=left<=.114)
    def step(self,now):
        # Repartir a correção de fase por oito amostras. Nunca girar em espera
        # ou reaproveitar um quadro já entregue para preencher o próximo lote.
        if not self.synced:return rgbstream.STEP
        drift=max(-.012,min(.012,self.ahead(now)-.0625))
        return rgbstream.STEP+drift/link.FRAMES
    def observe(self,now,report,data):
        if not report.ready or report.paused:
            self.at=self.burst=self.stamp=None
            self.period=self.rest
            self.synced=False
            self.feedback=False
            return
        if report.when!=self.stamp:
            self.stamp=report.when
            self.at=now-report.age
            plan=getattr(report,'motion',None)
            self.synced=bool(plan and 0<plan.next_at-report.when<=500)
            self.feedback=bool(self.synced and getattr(report,"feedback",None))
            if self.synced:
                # A próxima leitura, não o instante da resposta USB anterior.
                self.at+=(plan.next_at-report.when)/1000.
                moving=plan.next_at-report.when<=285
            else:
                moving=self.burst is not None and -.016<=self.at-self.burst<=.180
            self.period=rgbstream.SPAN if moving else self.rest
        if data:
            # A primeira entrega em movimento encurta o próximo ciclo.
            # A resposta que confirma o novo horário pode chegar após o USB.
            self.at=now+self.ahead(now)
            self.burst=now if len(data)>120 else None
            self.period=rgbstream.SPAN if self.burst is not None else self.rest

class Frames:
    """Uma história de 250 ms no máximo. Descartar a fila ao trocar de perfil."""
    def __init__(self):
        self.reset()
    def reset(self):
        self.window=deque(maxlen=link.FRAMES)
        self.profile=None
        self.last=0.
        self.raw=self.frame=self.sent=None
        self.next=0.
        self.moving=0.
        self.due=0.
        self.step=rgbstream.STEP
        self.grace=0.
        self.samples=0
        self.slot=None
    def take(self,now,source,options,profile,cadence=None):
        if now<self.due:return None
        f=source.status()[0]
        if f is None or not 0<=f.age<160:
            # Ao sair do Artemis, impedir que o último lote animado se
            # transforme em um efeito de repetição do receptor.
            freeze=self.raw if self.sent and len(self.sent)>120 else None
            self.reset()
            self.due=now+(.0625 if f is not None and 160<=f.age<500 else .25)
            return freeze
        tune=options()[0]
        fx=getattr(source,'optics',None)
        key=(source.index,f.pid,tune,profile())
        if fx is not None:key=(*key,fx)
        if self.profile!=key:
            # A notificação do LCD pode chegar depois da cor do novo perfil.
            # Descartar a janela velha, mas sem forçar uma cor fixa no meio
            # de uma cena que a própria fonte já mostra em movimento.
            moving=(self.profile is not None and key[:3]==self.profile[:3] and
                    now<self.moving and self.frame!=f.data and getattr(cadence,'feedback',False))
            self.reset()
            self.profile=key
            if moving:
                self.moving=now+.42
                self.next=now
        before=self.raw
        gap=now-self.last if self.last else 0.
        if self.last and (gap<0 or gap>rgbstream.STEP*4.25):
            self.window.clear()
            self.next=now
            before=None
            self.grace=0.
            self.samples=0
            self.slot=None
        sample=fx.input(f.data,now) if fx is not None else f.data
        if self.frame!=sample:
            if self.frame is not None:self.moving=now+.42
            self.raw=rgbstream.mapped(sample,tune)
            self.frame=sample
        self.last=now
        active=now<self.moving
        if active:
            slots=1
            if before is not None and self.next>0 and now-self.next>=self.step*.55:
                # Uma espera ocasional do Windows não deve invalidar os outros
                # sete quadros. Usar só duas amostras deste perfil e desta janela.
                slots=max(1,min(4,int(gap/self.step+.45),1+int((now-self.next)/self.step+.45)))
                self.grace=now+.55
            fill(self.window,before,self.raw,slots)
            self.samples=min(8,self.samples+1)
            self.next+=self.step*slots
            if self.next<=now or self.next>now+self.step*1.4:self.next=now+self.step
            self.due=self.next
            short=len(self.window)<link.FRAMES
            # Se o próximo despertar cair após o prazo conhecido do serviço, aproveitar
            # esta janela curta. Nunca copiar um lote, usar outra fileira, outra cena
            # ou antecipar o instante seguinte sem duas amostras novas.
            if short and (len(self.window)<4 or self.samples<2 or now>=self.grace or
                          not isinstance(cadence,Cadence) or not cadence.synced or
                          not .016<=cadence.ahead(now)<=min(.132,max(.086,gap*1.6+.032))):return None
            fixed=self.window.count(self.raw)==len(self.window)
            if short and fixed:return None
            if not fixed and cadence is not None and not cadence.allows(now):
                if not (now<self.grace and isinstance(cadence,Cadence) and cadence.synced and
                        .016<=cadence.ahead(now)<=.132):return None
            if not fixed and isinstance(cadence,Cadence) and cadence.synced:
                slot=now+cadence.ahead(now)
                if self.slot is not None and abs(slot-self.slot)<.110:return None
                self.slot=slot
            data=self.raw if fixed else distribute(self.window,link.FRAMES) if short else b''.join(self.window)
            if not fixed and cadence is not None and getattr(cadence,'synced',False):
                self.step=cadence.step(now)
                self.next=self.due=now+self.step
            # Cada amostra corresponde a uma única posição da animação.
            # Nenhum quadro já entregue entra de novo no início de outro lote.
            self.window.clear()
            self.samples=0
        else:
            self.window.clear()
            self.samples=0
            self.slot=None
            self.step=rgbstream.STEP
            self.due=self.next=now+.085
            if fx is not None and (fx.unstable or fx.delay and fx.last_data!=f.data):
                self.due=self.next=now+self.step
            data=self.raw
        if self.sent==data and len(data)==120:return None
        self.sent=data
        return data

class ResidentOutput(DirectOutput):
    """O único fluxo de saída daqui são até oito quadros brutos para o Núcleo."""
    native=True
    def __init__(self,app,action,*,pipe=None,lights=True):
        super().__init__(app,action=='testar')
        self.verb=action
        self.want_relay=False
        self.board_min=256
        self.board_max=self.board_echo=0
        self.start_saved=False
        self.trial=action=='testar'
        self.action=action in ('testar','ativar','voltar','retomar','placa')
        self.transport=pipe
        self.input_proofs=()
        self.session_pid=None
        self.radio_trail=RadioTrail()
        self.trial_rows=None
        self.enabled=bool(lights and action in ('testar','servico','simular'))
        self.resume_request=threading.Event()
        self.result=None
        self.latest=None
        self.cached=None
        self.cpu_start=0.
        self.profile=lambda:(getattr(getattr(app.daily,'last',None),'current',None),
                             getattr(app.daily.owner,'id',None),app.daily.choice)
        self.ready_at=0.
        self.total_us=0
        self.started=0.
        self.rate_at=0.
        self.prev_frames=0
        self.led_rate=0.
        self.usb_note=''
        self.last_note=''
        self.last_confirmed=None
        self.retained=False
        self.measure=0
        self.to_service=0
        self.pic_count=0
        self._tag=None
        self.peak=0
        self.slowest=101
        self.samples=0
        self.phases=[]
        self.last_phase=-1
        self.stats_begin=None
        self.recent_report=''
        self.cause=0
        self.loss=0
        self.started_on=time.strftime('%Y-%m-%dT%H:%M:%S%z')
        self.transfers=Transfers()
        self.reconnect=LightRecovery()
        self.changing=lambda:bool(getattr(getattr(app.daily,'catalog',None),'preparing_swap',False))
        self.screen_wait=None
        self.screen_radio=None
        self.screen_continuations=0
        self.resume_device=None
        self.screen_pauses=0
    def overview(self):
        r=self.latest
        if not r or not r.first_curve:
            return 'Aguardando a primeira confirmação da curva pelo receptor.'
        first='Curva antes da conexão' if r.before_studio else 'Curva após a conexão'
        wake=('Sem suspensão registrada','Retomada em verificação','Retomada confirmada')[r.wake]
        light=('RGB em pausa' if r.paused or not self.enabled else
               'Cena RGB mantida' if r.retained else f'{r.scenes} cenas RGB' if r.scenes else 'RGB sem nova confirmação')
        lcd=('LCD em pausa' if not self.screen_started or not self.screen.active()
             else f'{self.screen.replies} respostas USB' if self.screen.replies
             else f'LCD com {self.screen.sent} envios')
        info=('Última perda de retorno · '+link.LOSS[r.loss] if r.loss else
              'Sair do Lumen mantém a curva. Para voltar, use Gerir Núcleo.')
        return first+'   ·   '+wake+'\n'+light+'   ·   '+lcd+'\n'+info
    def summarize(self,r):
        if self.last_phase!=r.phase:
            self.last_phase=r.phase
            self.phases.append([round(self.elapsed,2),link.PHASE[r.phase]])
            if len(self.phases)>24:del self.phases[1]
        if self.stats_begin is None or r.scenes<self.stats_begin[0]:
            self.stats_begin=(r.scenes,r.frames)
        if r.relay and r.header and r.phase==3:
            self.board_min=min(self.board_min,r.header)
            self.board_max=max(self.board_max,r.header)
            if getattr(r,'confirmed_relay',None) is True:self.board_echo+=1
            elif not hasattr(r,'confirmed_relay'):
                duty=max(102,r.header)
                if r.pct==(100*duty+127)//255 and abs(r.pwm-duty)<=6:self.board_echo+=1
        if r.pct and r.phase in (2,3,4,5,6,7,14):
            self.peak=max(r.temp,self.peak)
            self.slowest=min(self.slowest,r.pct)
            self.samples+=1
    def begin(self,mode):
        require(mode==self.verb and self.verb in link.CHANNELS and
                (self.verb=='simular')==(self.transport is not None),'Sessão do Núcleo inválida.')
        if self.busy():raise RuntimeError('O Núcleo já está conectado.')
        self.mode=2
        self.started=time.monotonic()
        self.state=Snapshot('running','Aguardando o Núcleo…')
        self.thread=threading.Thread(target=self.worker,args=(2,False),daemon=False,name='SL · interface do Núcleo')
        self.thread.start()
    def stop(self,*,return_light=False):
        self.release()
        self.stop_event.set()
    def screen_ready(self):
        return bool(self.verb in ('testar','servico') and self.latest and self.latest.ready and
                    super().screen_ready())
    def _same_screen(self):
        # A sessão do visor tem USB e confirmação próprios. Esta permissão
        # só existe para o mesmo trabalhador já aberto, nunca para iniciar
        # outro, aplicar uma imagem de partida ou autorizar o rádio.
        hold=getattr(self,'screen_radio',None)
        if not hold:return False
        since,pid,worker=hold
        r=self.latest
        lcd=self.screen
        w=getattr(r,'watch',None)
        if not (w and r.mode==0 and r.relay and r.wake!=1 and
                not r.result and not r.cause and r.loss!=2 and
                (r.phase in (1,2,5) or r.phase==3 and r.ready or r.phase==4 and r.pct==100) and
                0<=r.temp<6500 and
                self.verb=='servico' and pid and self.session_pid==pid and
                self.screen_started and not self.ending and not self.stop_event.is_set() and
                not self.resume_device and worker is lcd.stop_event and not worker.is_set() and
                lcd.motor is self and lcd.last_device and lcd.validated==(self,lcd.last_device) and
                not lcd.user_stop and not lcd.simulation and lcd.replies and lcd.active()):return False
        now=time.monotonic()
        return bool(0<=now-since<18. and
                    0<=now-lcd.last_reply<8. and not REGISTER.exists())
    def continuing_screen(self):
        if not self._same_screen():return False
        r=self.latest
        w=r.watch
        # A confirmação da saída do LCD pertence ao seu USB. A reabertura
        # do rádio pode passar por partida e por eco de PWM. Nenhum destes
        # estados autoriza um novo trabalhador nem a tela persistente.
        if w.pending not in (0,1,2):return False
        cpu=w.cpu
        return bool(cpu is not None and 5<=cpu<65 and
                    (r.phase!=4 or 4<=r.gap<=10 and 500<=r.temp<6500))
    def holding_screen(self):
        # Apenas manter o processo do LCD ocioso numa lacuna térmica curta.
        # Nunca abrir a tela, enviar quadros ou alterar o PWM neste estado.
        hold=getattr(self,'screen_radio',None)
        if hold and self._same_screen():
            if self.continuing_screen():return False
            return bool(hold is self.screen_radio and self.latest.watch.pending in (0,1,2) and
                        0<=time.monotonic()-hold[0]<2.5)
        r=self.latest
        if not (self.verb=='servico' and self.session_pid and self.screen_started and
                self.screen_wait is not None and not self.ending and not self.stop_event.is_set()):
            return False
        if not (r and r.mode==0 and r.relay and r.header and r.wake!=1 and
                600<=r.rpm<=2250 and not r.result and not r.cause and
                0<=r.age<=1.2 and 0<=time.monotonic()-self.screen_wait<14. and not REGISTER.exists()):
            return False
        if r.ready:return bool(self.state.alarm)
        return bool(r.phase==4 and r.gap in (1,3,12) and r.pct==100 and
                    (r.temp==0 or 500<=r.temp<6500))

    def trial_scene(self,r):
        # O servidor do ensaio começa sem cenas. A retomada de uma cena
        # anterior e a simulação nunca entram no resumo como um novo envio.
        if (r.mode!=1 or not r.ready or not self.enabled or r.paused or r.retained or
                not r.scenes or r.scenes<=self.acknowledged or not self.cached):return
        for key,pixels,before in self.input_proofs:
            if key[0]!=0 or before>=r.scenes or pixels!=r.pixels:continue
            lit,pairs=fileiras.counts(fileiras.cabinet(self.cached,fileiras.order(key[2])))
            self.trial_rows=dict(cena=r.scenes,grupos=key[2].direct_groups,
                                 com_cor=lit,pares_diferentes=pairs,tempo_ms=r.delay)
            break
    def observe(self,r):
        now=time.monotonic()
        # A janela começa apenas na saída de uma curva confirmada. Novos
        # pacotes de identificação não prorrogam o prazo nem trocam o visor.
        radio_phase=r.phase in (1,2,5) or r.phase==4 and 4<=r.gap<=10
        opening=bool(radio_phase and self.latest and self.latest.ready and
                     self.verb=='servico' and self.screen_started and self.screen.active() and
                     getattr(self.screen,'stop_event',None) and getattr(r,'watch',None))
        if opening:self.screen_radio=(now,self.session_pid,self.screen.stop_event)
        elif not radio_phase and r.phase!=3:self.screen_radio=None
        if r.phase==4 and self.latest and self.latest.ready and self.screen_started:
            self.screen_wait=now
        elif r.phase not in (3,4):self.screen_wait=None
        self.latest=r
        if r.cause and not self.cause:self.cause=r.cause
        if r.loss:self.loss=r.loss
        self.elapsed=now-self.started
        self.had_control|=r.pct>0
        if r.result:self.result=r.result
        if r.phase==3:
            if not self.ready_at:self.ready_at=now
        elif r.phase in (1,2,4,5,6,7,8,9,13,14):
            if self.trial and r.phase in (4,5,6,7) or r.phase in (8,9,13):self.release()
            elif self.screen.active():
                if self.continuing_screen():
                    if opening:self.screen_continuations+=1
                elif self.holding_screen():
                    if self.last_phase!=4:self.screen_pauses+=1
                else:
                    # Guardar a sessão física anterior antes que a pausa interna
                    # encerre o trabalhador do LCD. Uma pausa manual limpa a marca.
                    if (self.verb=='servico' and getattr(r,'watch',None) is not None and
                            r.phase in (1,2,4,5,6,7,14) and self.screen_started and
                            not self.screen.user_stop and not self.screen.simulation and
                            self.screen.replies and self.screen.last_device):
                        self.resume_device=self.screen.last_device
                    self.screen.stop()
        key=r.when,r.phase,r.scenes,r.frames,r.result,r.cause,r.flags,r.loss
        if self._tag==key:return
        self._tag=key
        self.summarize(r)
        if self.verb=='servico':
            self.transfers.see(r,self.screen,self.elapsed,link.PHASE[r.phase])
        if r.frames<self.payload_frames or r.scenes<self.acknowledged:
            self.led_rate=self.rate_at=0.
            self.last_confirmed=None
        if not r.pixels or r.paused or r.phase in (1,2,5,7,10,14):
            # Depois de reabrir o rádio, a numeração de cenas recomeça.
            # Não atribuir ao receptor um mapa da conexão anterior.
            self.last_confirmed=self.cached=None
            self.lamp_last=self.led_rate=0.
        elif self.last_confirmed!=(r.scenes,r.frames,r.pixels,r.retained):
            self.last_confirmed=(r.scenes,r.frames,r.pixels,r.retained)
            self.retained|=r.retained
            self.lamp_last=now
            if not self.lamp_first:self.lamp_first=now
            self.cached=tuple(struct.iter_unpack('BBB',r.pixels))
            self.left_right |= self.cached[:20]!=self.cached[20:]
            self.max_colors=max(self.max_colors,r.colors)
            if self.trial:self.trial_scene(r)
            if r.frames>self.payload_frames+1:self.batches+=1
        self.acknowledged=r.scenes
        self.payload_frames=r.frames
        if not self.rate_at:
            self.prev_frames=r.frames
            self.rate_at=now
        elif now-self.rate_at>=1.2:
            self.led_rate=(r.frames-self.prev_frames)/(now-self.rate_at)
            self.prev_frames=r.frames
            self.rate_at=now
        # Um resumo por entrada no serviço, sem fotos, cores ou consultas extras.
        if (self.verb=='servico' and not self.start_saved and self.session_pid and self.ready_at and
                (now-self.ready_at>=35 or r.ready and r.first_curve and
                 (r.pixels and self.screen_started and self.screen.active() and self.screen.sent>=5 or
                  now-self.ready_at>=12 and (not self.screen_started or self.screen.active() and self.screen.replies>=1)))):
            self.start_saved=True
            try:
                atomic(STATE/'nucleo-partida.json',dict(
                    versao=link.DIGEST,pid=self.session_pid,inicio=self.started_on,instante_ms=r.when,
                    cena_mantida=bool(r.still and r.retained),pausas_sem_reabrir=self.screen_pauses,
                    leitor_dedicado=bool(r.focused),
                    temperatura=r.temp/100,rpm=r.rpm,cpu_fan_pwm=r.header if r.relay else None,
                    piso_termico_pct=getattr(r,'guard',0) or None,pedido_bruto=getattr(r,'aim',0) or None,
                    comando_pct=r.pct,retorno_pwm=r.pwm,pronto=r.ready,curva_antes_do_studio=r.before_studio,
                    inicio_curva_ms=r.first_curve,grupos=self.options()[0].direct_groups,
                    cenas=r.scenes,quadros=r.frames,tem_cor=bool(r.pixels and any(r.pixels)),lados_diferentes=bool(r.pixels and r.pixels[:60]!=r.pixels[60:]),
                    lados_trocados=self.options()[0].swap,
                    pontos_por_fileira=(fileiras.counts(fileiras.cabinet(self.cached,
                                         fileiras.order(self.options()[0])))[0] if self.cached else None),
                    retorno_da_selecao=bool(r.pixels and r.still and not r.retained and
                        any(ident==getattr(self,'selection_key',None) and px==r.pixels and seq<r.scenes
                            for ident,px,seq in self.input_proofs)),
                    ativo_lcd=self.screen_started,quadros_lcd=self.screen.sent if self.screen_started else 0,
                    respostas_lcd=self.screen.replies if self.screen_started else 0,
                    sem_resposta_lcd=self.screen.missed if self.screen_started else 0,
                    comandos_lcd_sem_resposta=getattr(self.screen,'other_missed',0),
                    respostas_comandos_lcd=getattr(self.screen,'other_seen',0)))
            except (OSError,ValueError,TypeError,AttributeError):pass
        health=link.PHASE[r.phase]
        if r.relay and r.phase==3:
            health='CPU_FAN via dongle' if r.pct<100 else 'CPU_FAN · proteção ou máximo'
            if getattr(r,'guard',0) and r.pct<100:
                health=f'CPU_FAN · mínimo térmico de {r.guard}%'
            if getattr(r,'cooling_stage',0)==2:health='Arrefecimento · aguardando temperatura e giro'
            elif getattr(r,'cooling_stage',0)==3:health='Retorno gradual à curva'
        if r.relay and r.phase==6 and getattr(r,'points',()):health='Pico térmico · retomada automática'
        if r.relay and r.phase==4:
            if not r.header:health='Sem sinal válido do CPU_FAN'
            elif r.temp:health='PWM e temperatura presentes · revalidando'
        if r.phase==5 and r.loss in (1,2,3):health=link.LOSS[r.loss]
        watch=getattr(r,'watch',None)
        if watch is not None:
            if r.phase==7 and watch.pending:
                health=f'{link.RECHECK[watch.pending]} · revalidando {watch.stable/1000:.0f}/{watch.need/1000:.0f} s'
            if r.phase in (1,4,5,7) and watch.cpu is not None:
                health+=f' · CPU {watch.hundredths/100:.1f} °C'.replace('.',',')
        if r.phase==10:
            self.release()
            health='Sinais de PWM e FG externos. Confira a curva na UEFI e registre o cabo 4+2.'
        if r.phase in (11,12,13):self.last_note=health
        if self.trial and r.phase==4 and self.ready_at:health='Conferindo retorno a 100%'
        if r.pct:health+=f' · {r.pct}%'
        paused='RGB em pausa. Aguardando a retomada do Artemis.'
        if r.paused and getattr(r,'motion',None) and r.motion.reason:
            hint=' Confira outros controladores antes de retomar.' if r.motion.reason in (2,3) else ''
            paused='RGB em pausa · '+r.motion.message+'.'+hint
        note=(health if r.phase in (5,7,10,11,12,13,14) else paused if r.paused else
              'Cena já presente no receptor. Identificador confirmado sem novo envio.' if r.retained else
              (str(r.scenes)+(' cena confirmada' if r.scenes==1 else ' cenas confirmadas')+
               f' · {r.colors} '+('cor' if r.colors==1 else 'cores')+f' · {r.delay} ms') if r.scenes else
              'Aguardando cores do Artemis.' if r.ready and self.enabled else
              'Retomada dos LEDs desligada.' if r.ready else health)
        alarm=r.phase in (5,6,7,10,14) or (r.phase==4 and not self.trial and bool(self.ready_at))
        if alarm:self.protection=True
        Output.publish(self,phase='running',cooling=health if r.when and r.phase not in (8,9,12,13) else '',note=note,
                       thermal=r.ready,rpm=r.rpm or None,temp=r.temp/100 if r.temp else None,
                       stamp=now-r.age if r.when else 0.,alarm=alarm,full_confirmed=r.full,
                       interrupted=r.phase in (5,10),rate=self.led_rate if self.lamp_last>now-1.6 else 0.,
                       pixels=self.cached,count=r.scenes,light_stamp=self.lamp_last,delay=r.delay)
        if r.phase==3:
            self.screen_wait=None
            self.screen_radio=None
    def can_resume_lights(self,now):
        # Usar a sessão já aberta. A mesma sinalização do botão de retomada
        # não transporta cor, comando do motor nem dados da tela.
        if (self.verb!='servico' or not self.enabled or not self.session_pid or self.ending or
                self.stop_event.is_set() or self.state.alarm or self.changing()):return False
        try:
            if not self.reconnect.wants(now,self.latest,self.source):return False
            from .radio import check_idle
            check_idle()
            return bool(link.service()==self.session_pid and self.enabled and not self.ending and
                        not self.changing() and not self.stop_event.is_set() and not REGISTER.exists())
        except (ValueError,TypeError,OSError,RuntimeError):
            self.reconnect.defer(now)
            self.transfers.new_event=True
            return False
    def exchange(self,pipe):
        frames=Frames()
        cadence=Cadence(self.trial)
        fixed=StaticDelivery()
        next_status=0.
        resume=False
        recent=0.
        while not self.stop_event.is_set():
            now=time.monotonic()
            if self.action and now-self.started>110:raise TimeoutError('Tempo da ação excedido.')
            ready=bool(self.enabled and self.latest and self.latest.ready and not self.latest.paused)
            if ready!=resume:
                frames.reset()
                resume=ready
            data=None
            if ready:
                try:data=frames.take(now,self.source,self.options,self.profile,cadence)
                except (ValueError,TypeError,OSError) as exc:
                    frames.reset()
                    frames.due=now+.5
                    self.usb_note=str(exc)[:155]
            if not ready:fixed.target=None
            elif self.verb=='servico':
                if data:
                    fixed.track(now,data)
                elif (frames.raw is not None and frames.last and 0<=now-frames.last<.125 and
                      now>=frames.moving):
                    data=fixed.repair(now,ready,frames.raw,frames.profile,self.latest)
                    if data is not None:self.transfers.resends+=1
            manual=self.resume_request.is_set() and self.verb=='servico'
            if manual:self.resume_request.clear()
            if not self.enabled:
                self.reconnect.inactive()
            retry=bool(not data and self.latest and self.latest.paused and
                       (manual or now>=next_status and self.can_resume_lights(now)))
            if data is not None or now>=next_status or retry:
                if now>=recent:
                    if self.verb=='placa':
                        require(link.board_ready(),'O registro da UEFI foi alterado. Confira a refrigeração.')
                    else:
                        require(not REGISTER.exists(),'A ligação da SL foi alterada. Confira a refrigeração.')
                    recent=now+1.
                r=pipe.exchange(data or b'',resume=bool(retry and not data),lcd=self.screen.sent if self.screen_started else 0,
                                responses=self.screen.replies if self.screen_started else 0)
                if retry:
                    self.reconnect.requested(now,not manual)
                    self.transfers.new_event=True
                    self.input_proofs=()
                    self.selection_key=None
                    frames.reset()
                    fixed.target=None
                self.to_service+=int(bool(data))
                self.pic_count+=len(data or b'')//120
                if self.enabled:cadence.observe(time.monotonic(),r,data)
                # No máximo seis fins de lote em memória. Uma cena anterior
                # ou mantida pelo receptor não comprova o envio deste Lumen.
                if not ready or frames.profile is None or r.paused or not r.ready:
                    self.input_proofs=()
                elif data and self.verb in ('servico','testar'):
                    self.selection_key=frames.profile
                    proof=(frames.profile,data[-120:],r.scenes)
                    self.input_proofs=(proof,)+self.input_proofs[:5]
                if self.verb=='servico' and self.reconnect.confirm(now,r,self.input_proofs,frames.profile):
                    self.transfers.new_event=True
                self.observe(r)
                if r.result or r.phase==8 or (self.verb=='servico' and r.phase==10):break
                next_status=now+(.165 if self.action else .34)
            due=min(next_status,frames.due) if ready else next_status
            self.stop_event.wait(min(.4,max(.002,due-time.monotonic())))
    def deliver(self,mode,recover):
        action=link.Action()
        pipe=None
        error=None
        try:
            if self.verb=='simular':pipe=self.transport
            elif self.verb=='servico':
                pipe=link.Pipe(link.service(),'servico')
            else:pipe=action.start(self.verb,relay=self.want_relay)
            self.started=time.monotonic()
            pipe.open(stopped=lambda:self.stop_event.is_set() or action.result() is not None)
            if self.verb=='servico':self.session_pid=pipe.pid
            if self.verb=='servico':
                with worker_priority():self.exchange(pipe)
            else:self.exchange(pipe)
        except Exception as exc:
            error=exc
        finally:
            # Uma resposta final inválida não deve abandonar os identificadores
            # do Windows nem substituir a falha que iniciou o encerramento.
            self.session_pid=None
            try:self.release()
            except Exception as exc:error=error or exc
            if pipe and pipe.handle is not None:
                try:pipe.exchange(done=True)
                except OSError:pass  # Canal já encerrado pelo processo.
                except Exception as exc:error=error or exc
                try:pipe.close()
                except Exception as exc:error=error or exc
            if self.action:
                self.result=None
                try:
                    value=action.result(55000)
                    self.result=link.confirm_result(self.verb,value)
                except Exception as exc:error=error or exc
            try:action.close()
            except OSError as exc:error=error or exc
            if self.screen_started and self.screen.worker:self.screen.worker.join(1.3)
            self.restored=self.result in (1,2,5,8,9)
            if self.verb!='simular':
                self.report={'operacao':self.verb,'resultado':self.result,'segundos':round(self.elapsed,2),
                             'via_cpu_fan':bool(self.want_relay or self.latest and self.latest.relay),
                             'pwm_placa_minimo':self.board_min if self.board_min<256 else None,
                             'pwm_placa_maximo':self.board_max or None,'retornos_placa':self.board_echo,
                             'motivo':link.ISSUE[self.cause] or None,'codigo_motivo':self.cause,
                             'retorno_do_radio':link.LOSS[self.loss] or None,'codigo_retorno':self.loss,
                             'inicio_local':self.started_on,'etapas':self.phases,'amostras_motor':self.samples,
                             'curva_antes_da_conexao':(self.latest.before_studio if self.latest and self.latest.first_curve else None),
                             'retomada':(('sem registro','em verificação','confirmada')[self.latest.wake] if self.latest else None),
                             'cpu_maxima':self.peak/100 if self.peak else None,
                             'menor_comando_pct':self.slowest if self.slowest<=100 else None,
                             'cenas_na_conexao':self.acknowledged-(self.stats_begin or (0,0))[0],
                             'quadros_na_conexao':self.payload_frames-(self.stats_begin or (0,0))[1],
                             'cenas_confirmadas':self.acknowledged,'quadros_nos_lotes':self.payload_frames,
                             'cena_mantida_sem_envio':self.retained,
                             'cores_maximas':self.max_colors,'lados_diferentes':self.left_right,
                             'quadros_usb':self.screen.sent if self.screen_started else 0,
                             'respostas_usb':self.screen.replies if self.screen_started else 0,
                             'falhas_usb':self.screen.missed if self.screen_started else 0,
                             'somente_quadros_usb':True,
                             'comandos_usb_sem_resposta':getattr(self.screen,'other_missed',0),
                             'tela':self.screen.status if self.screen_started else 'sem envio',
                             'protecao':self.protection,
                             'erro_de_sessao':type(error).__name__ if error is not None else None}
                if self.verb=='servico':
                    self.report.update(self.transfers.summary(),**self.reconnect.summary())
                if self.trial:
                    self.report.update(versao_nucleo=link.DIGEST,ultima_cena_artemis=self.trial_rows)
                try:
                    atomic(STATE/'nucleo-sessao.json',self.report)
                    if self.action:atomic(STATE/f'nucleo-{self.verb}.json',self.report)
                except OSError:pass
        if self.action:
            if self.result not in (1,2,4,5,6,10):
                if error and self.result is None:raise error
                raise RuntimeError(link.RESULT.get(self.result,'O Núcleo não confirmou o final da ação. Confira o giro.'))
            self.publish(note=link.RESULT[self.result],cooling='')
        elif error and not self.stop_event.is_set():raise error
        else:self.publish(note='Interface desconectada. A curva continua no serviço.',cooling='')


class Controller(ManualSession):
    """Coordena o aplicativo com o serviço. Abrir o Lumen nunca instala o serviço."""
    def __init__(self,app):
        super().__init__(app)
        self.native=False
        self.brief=False
        self.mode=''
        self.reverting=False
        self.installed=False
        self.parked=False
        self.launch=False
        self.next_try=0.
        self.attempt=0
        self.used_screen=False
        self.late_until=0.
        self.display_retry=0.
        self.display_delay=2.
        self.reopen=False
        self.last_service=None
        self.service_check=0.
        self.profile_limit=time.monotonic()+2.
        self.discovery=0.
        self.discovery_delay=1.
        if app.daily.enabled:self._detect_service()

    def _detect_service(self):
        # Só repetir se a consulta do Windows falhou. Não iniciar, parar
        # nem configurar serviços aqui. Uma ausência confirmada é definitiva.
        try:
            self.installed=link.service() is not None
        except (OSError,ValueError,RuntimeError):
            self.discovery=time.monotonic()+self.discovery_delay
            self.discovery_delay=min(30.,self.discovery_delay*2)
            return
        self.discovery=0.
        self.parked=bool(self.installed and link.parked())
        self.launch=self.installed and not self.parked and not REGISTER.exists()
        if self.launch and not link.proven():
            self.launch=False
            self.problem=True
            self.note='Abra Lumen · Conexões e escolha Núcleo já instalado para conferir o vínculo deste PC.'
        if self.installed:
            d=self.app.daily
            self.resume=(bool(d.auto_lights),bool(d.auto_lcd))
            d.auto_lights=d.auto_lcd=False

    @property
    def connected(self):return self.native and self.mode=='servico' and self.phase=='direct'
    @property
    def resident(self):return self.installed and not REGISTER.exists()
    @property
    def transferring(self):return self.active and self.native and self.mode in ('ativar','voltar','retomar','placa')
    @property
    def service_issue(self):
        if self.resident and not self.active and self.last_service is False:
            from .routing import Alert
            return Alert('Núcleo indisponível','O serviço do Núcleo não está respondendo.',
                         'Confira o giro da fan e a temperatura da CPU. Abra Proteção para gerenciar o Núcleo.',True)
    def detached_link(self):
        return Route(2,'Núcleo SL','O Lumen está desconectado. Confira a curva e retome as saídas em Gerir Núcleo.',
                     'Gerir Núcleo…',lights=False,show_lcd=True)
    def link(self):
        if not self.native:return super().link()
        connected=self.connected
        ok=self.phase=='direct' and self.driver.screen_ready()
        text=('Os 40 pontos seguem o Artemis. Pausar a luz ou sair do Lumen mantém a curva do Núcleo.' if connected
              else 'Controle em transição. O Lumen aguarda a confirmação do Núcleo.')
        if connected and self.driver and not self.driver.enabled:text='Luz em pausa. A curva do Núcleo continua ativa.'
        relay=bool(connected and self.driver and getattr(getattr(self.driver,'latest',None),'relay',False))
        if relay:text='O Núcleo combina o pedido do CPU_FAN com a proteção térmica, mesmo com o Lumen fechado.'
        return Route(2,('CPU_FAN · Núcleo SL' if relay else 'Núcleo SL') if connected else 'Transição da SL',text,'Aguarde…',
            lights=ok,lcd=bool(ok and self.app.observe.last.devices[-1]==1))

    def toggle(self):
        if self.transferring:return
        if self.active and not self.connected:return self.stop()
        from .nucleo_page import show
        show(self)
    @property
    def rgb_fault(self):
        return bool(self.connected and self.driver and self.driver.latest and self.driver.latest.paused)
    def toggle_lights(self):
        if self.transferring:return
        if not self.connected:return self.stop()
        if self.rgb_fault:
            self.driver.enabled=True
            self.driver.resume_request.set()
        else:self.driver.enabled=not self.driver.enabled
        self.app.actions_key=None
    def validate(self,mode,ready=False):
        a=self.app
        d=a.daily
        hw=a.observe.last
        require(d.enabled and a.loaded and d.catalog.loaded and not a.exit_after,
                'Aguarde o carregamento do Lumen e da biblioteca.')
        if mode=='placa':
            require(self.installed and link.service() is not None and not link.parked()
                    and link.proven() and hw.board=='4+2 validado' and link.board_ready(),
                    'Registre as medições na UEFI antes de pausar o Núcleo.')
            require(hw.devices[:2]==(0,0) and hw.services is False and
                    0<=time.monotonic()-hw.updated<=4.,
                    'Confira a curva na UEFI, o dongle desconectado e os serviços originais inativos.')
            require(a.quiet() and not d.swap_dialog,'Encerre as saídas do Lumen antes de pausar o Núcleo.')
            link.verified()
            return
        require(not REGISTER.exists() and hw.board=='2 fios' and not d.catalog.preparing_swap
                and not d.swap_dialog,'O Núcleo assume o giro apenas na SL de dois fios.')
        if mode!='servico':
            require(hw.devices[:2]==(1,1),'Confira o par de interfaces do rádio da SL.')
        require(not (a.ryzen.busy() or a.on_fan.busy() or a.lcd.active() or a.clip.busy()
                or d.files.busy() or (a.out.busy() and a.out.mode!=0)),
                'Encerre testes, leitor avulso, gravações ou importações antes de iniciar.')
        if mode in ('testar','ativar'):
            from .radio import require_unsynced,standalone_mode
            from .artemis import find_processes
            from .routing import cooling_alert
            require(not find_processes(('L-Connect 3.exe','LumaLi.exe','FanLCD.exe','SLStudioBridge.exe')),
                    'Saia do aplicativo L-Connect pela bandeja e deixe os serviços ativos.')
            require(link.service() is None and standalone_mode()=='curva',
                    'Para a primeira transferência, mantenha os dois serviços originais ativos.')
            alert=cooling_alert(hw)
            require(not alert,alert.advice if alert else '')
            require(hw.feedback is not None and not hw.feedback.sync_unknown,'Aguardando uma leitura do modo de giro.')
            relay=hw.feedback.relay
            if ready:require(relay is self.want_relay,'O modo de giro mudou. Confira o MB RPM Sync.')
            require(mode!='ativar' or link.proven(relay),'Conclua antes o teste com o modo de giro atual.')
            if ready:
                require_unsynced()
                require(not (old.PENDING.is_file() or lcscreen.pending()),
                        'Restaure o efeito e o GIF anteriores antes da transição.')
        elif mode=='retomar':
            require(link.service()==0 and link.proven() and hw.services is False,
                    'Confira a versão e se o L-Connect e o Núcleo estão parados.')
        elif mode=='voltar':
            require(link.service() is not None,'O Núcleo não está instalado.')
            require(link.originals(),'A devolução exige os dois serviços originais instalados e parados.')
        else:
            require(mode=='servico' and link.service(),'O serviço do Núcleo não está em execução.')
            require(link.proven(),'Confira o vínculo em Lumen · Conexões → Núcleo já instalado.')
            link.verified()
        if ready:require(not a.out.busy() and not d.live.busy(),'A sessão anterior ainda está em uso.')
        if mode!='servico':link.verified()

    def prepare_swap(self):
        """Suspende só a sessão do Lumen. O serviço de dois fios continua ligado."""
        a=self.app
        d=a.daily
        if d.swap_dialog or a.exit_after:return
        pause=not d.catalog.preparing_swap
        def snapshot():
            hw=a.observe.last
            require(self.installed and not REGISTER.exists() and hw.board=='2 fios' and
                    d.enabled and d.catalog.loaded and a.loaded and not a.exit_after and
                    d.catalog.preparing_swap!=pause,
                    'Confira a ligação de dois fios e a biblioteca antes da troca.')
            require(hw.devices[:2]==(1,1) and hw.services is False and not hw.warning and
                    0<=time.monotonic()-hw.updated<=4.,
                    'Confira o cabo original, o dongle e o controle pelo Núcleo. Nenhuma preferência foi alterada.')
            require(not (d.files.busy() or a.ryzen.busy() or a.on_fan.busy() or a.clip.busy()
                         or d.live.busy() or self.reverting or a.stopping),
                    'Conclua outras operações antes de mudar a pausa.')
            pid=link.service()
            require(pid is not None,'O serviço do Núcleo mudou. Confira a montagem.')
            if self.active:
                require(pause and self.connected and pid and self.driver is a.out and
                        self.driver.busy() and self.driver.screen_ready() and
                        (not a.lcd.active() or (a.lcd.motor is self.driver and not a.lcd.simulation)),
                        'Aguarde a curva confirmada do Núcleo e o fim de qualquer teste.')
            else:
                require(a.quiet() and (pid or not pause),
                        'Confira o serviço do Núcleo e encerre as outras saídas antes da troca.')
            return pid,self.driver
        d.swap_dialog=True
        try:
            state=snapshot()
            question=('Preparar a troca para o 4+2?\n\nVou desconectar só o Lumen e suspender a retomada da luz e do LCD. O último quadro pode permanecer. O serviço do Núcleo continua com a curva até desligar o PC. Mantenha o dongle conectado até lá.\n\nTroque o receptor com o PC desligado. Confira o CPU_FAN na UEFI sem o dongle e use Verificar 4+2. A biblioteca e os perfis serão mantidos.'
                      if pause else 'O cabo original de dois fios está instalado e o dongle conectado?\n\nVou liberar a retomada do Lumen. Os serviços não serão alterados. Use Gerir Núcleo para conferir a curva e reconectar o Lumen.')
            if not a.ask(question) or a.exit_after:return
            require(snapshot()==state,'O serviço ou a sessão mudou. A preferência foi mantida.')
            try:d.catalog.change(preparing_swap=pause)
            except Exception:return a.warn('Não consegui salvar a preferência de troca. Nenhuma saída foi alterada.')
            self.launch=d.auto_lights=d.auto_lcd=False
            d.direct.stop()
            if self.connected:self.stop()
            d.status=('Troca preparada. Desligue o PC antes de trocar o cabo e retirar o dongle.'
                      if pause else 'Pausa cancelada. Abra Gerir Núcleo para conferir a curva e reconectar o Lumen.')
            self.note=d.status
            a.actions_key=None
        except (OSError,ValueError,RuntimeError) as exc:a.warn(str(exc))
        finally:d.swap_dialog=False

    def pause_for_board(self):
        # A conferência em modo de leitura precede o aviso. O processo elevado
        # repete a validação antes de tocar somente no serviço que instalamos.
        a=self.app
        if self.active or a.exit_after:return
        try:
            self.validate('placa')
            if a.ask('O receptor 4+2 já está instalado e o CPU_FAN controla a fan sem o dongle?\n\nO Windows pedirá confirmação para parar o serviço do Núcleo e desativar sua abertura automática. As configurações do Lumen e da placa serão mantidas. Não exige o L-Connect.'):
                self.command('placa')
        except Exception as exc:a.warn(str(exc))

    def command(self,mode):
        if mode=='voltar' and self.connected:
            require(link.originals(),'O L-Connect precisa estar instalado e parado para receber a fan.')
            self.reverting=True
            self.stop()
            return
        require(not self.active,'Já há uma transição em andamento.')
        self.validate(mode)
        self.want_relay=bool(mode in ('testar','ativar') and self.app.observe.last.feedback.relay)
        self.native=True
        self.launch=False
        self.mode=mode
        self.problem=self.notified=False
        self.brief=mode=='testar'
        a=self.app
        d=a.daily
        self.resume=(bool(a.out.busy() or d.auto_lights or d.catalog.resume_leds),
                     bool(d.live.busy() or d.auto_lcd or d.catalog.resume_lcd))
        if mode=='servico':self.resume=(True,self.resume[1])
        if mode=='placa':self.resume=(False,False)
        d.auto_lights=d.auto_lcd=False
        d.direct.stop()
        self.phase='drain'
        self.note='Conferindo o serviço do Núcleo…' if mode=='placa' else 'Liberando a iluminação e a tela…'
        self.deadline=time.monotonic()+26.
        d.live.stop()
        if a.out.busy():a.out.stop(return_light=True)
        a.actions_key=None

    def start(self):
        if not self.native:return super().start()
        self.validate(self.mode,ready=True)
        driver=ResidentOutput(self.app,self.mode,lights=self.resume[0] or self.brief)
        driver.want_relay=self.mode in ('testar','ativar') and self.want_relay
        self.bind(driver)

    def bind(self,driver):
        a=self.app
        self.driver=driver
        self.phase='direct'
        self.assign(driver)
        a.pref=replace(a.pref,mode=1)
        a.row_header()
        a.src.set_cabinet(False)
        self.note=''
        want=(self.mode=='servico' and self.resume[1] or self.brief)
        self.screen_pending=bool(want and a.observe.last.devices[-1]==1)
        self.late_until=(time.monotonic()+80. if want and not self.screen_pending and self.mode=='servico' else 0.)
        self.screen_after=0.
        self.used_screen=False
        self.display_retry=0.
        self.display_delay=2.
        self.driver.begin(self.mode)

    def pause_screen(self):
        self.reopen=self.screen_pending=self.used_screen=False
        self.late_until=0.
        self.display_retry=0.
        self.display_delay=2.
        if self.driver:
            self.driver.screen_started=False
            self.driver.resume_device=None
    def stop(self,*,immediate=False):
        self.launch=False
        if immediate:self.reverting=False
        super().stop(immediate=immediate)

    def _resume_after_radio(self,r,now):
        # Usa apenas a tela com resposta nesta conexão do serviço. Uma nova
        # tentativa sempre exige o controle da fan recuperado e a cena atual.
        a=self.app
        driver=self.driver
        device=getattr(driver,'resume_device',None)
        lcd=a.lcd
        if not device:
            if getattr(driver,'screen_radio',None) and driver.continuing_screen():return False
            # O trabalhador USB também pode perceber a pausa antes da interface.
            if (getattr(r,'watch',None) is None or r.phase not in (1,2,4,5,6,7,14) or
                    not driver.screen_started or not self.used_screen or driver.holding_screen()):return False
            if (lcd.active() or lcd.user_stop or lcd.simulation or not lcd.replies or
                    not lcd.last_device or lcd.status!='Tela suspensa'):return True
            driver.resume_device=device=lcd.last_device
        if (a.exit_after or not driver.screen_started or driver.ending or
                lcd.motor is not driver or device!=lcd.last_device or lcd.simulation or
                a.daily.catalog.preparing_swap or not a.daily.catalog.studio['general']['recover']):
            self.pause_screen()
            return True
        self.reopen=False
        if not r.ready or not driver.screen_ready() or lcd.sleep_mode:
            self.screen_pending=False
            self.screen_after=0.
            return True
        if lcd.active():
            if not lcd.user_stop and lcd.replies:
                driver.resume_device=None
                self.display_retry=0.
                self.display_delay=2.
                self.used_screen=True
            return True
        if self.screen_pending or now<self.display_retry:return True
        if (a.observe.last.devices[-1]!=1 or a.clip.busy() or
                a.on_fan.busy() or a.daily.live.busy()):return True
        self.display_retry=now+self.display_delay
        self.display_delay=min(120.,self.display_delay*2)
        try:
            from slguard.windows import lcd_instance
            if device!=lcd_instance():return True
        except (OSError,ValueError,RuntimeError):return True
        self.screen_pending=True
        self.screen_after=0.
        return True

    def retry(self):
        self.attempt=min(5,self.attempt+1)
        self.next_try=time.monotonic()+(1.,2.,5.,12.,30.)[self.attempt-1]
        self.launch=True

    def tick(self):
        a=self.app
        d=a.daily
        now=time.monotonic()
        if (self.discovery and now>=self.discovery and not self.active and not a.exit_after
                and not d.swap_dialog and not a.out.busy() and not d.live.busy()):
            self._detect_service()
        if not self.active and self.resident and now>=self.service_check:
            try:self.last_service=bool(link.service())
            except (OSError,ValueError,RuntimeError):self.last_service=False
            self.service_check=now+4.
        if not self.active and not d.swap_dialog and self.launch and not a.exit_after and now>=self.next_try:
            if self.parked or REGISTER.exists() or d.catalog.preparing_swap:
                self.launch=False
                return
            if not (a.loaded and d.catalog.loaded and (d.initialized or now>=self.profile_limit)
                    and a.observe.last.board=='2 fios'):return
            self.native=True
            self.mode='servico'
            self.brief=False
            self.problem=self.notified=False
            try:
                self.validate(self.mode,ready=True)
                self.launch=False
                self.start()
            except Exception as exc:
                self.note=str(exc)[:155]
                self.problem=True
                self.native=False
                self.retry()
                return
        if self.connected and self.driver:
            r=self.driver.latest
            if r and self.mode=='servico' and getattr(r,'rx',None) and self.driver.session_pid:
                trace=self.driver.radio_trail
                if trace.take(r,now):
                    try:
                        atomic(STATE/'nucleo-radio.json',dict(inicio=self.driver.started_on,
                               pid=self.driver.session_pid,versao=link.DIGEST,**trace.summary(r)))
                    except (OSError,ValueError,TypeError):pass
            totals=getattr(self.driver,'transfers',None)
            if (r and self.mode=='servico' and self.driver.session_pid and isinstance(totals,Transfers)
                    and totals.changes(now)):
                # O cliente da bandeja grava apenas mudanças de estado. Nunca bloquear a via de controle.
                try:
                    atomic(STATE/'nucleo-eventos.json',dict(inicio=self.driver.started_on,
                           pid=self.driver.session_pid,versao=link.DIGEST,
                           pausas_sem_reabrir=self.driver.screen_pauses,continuidade_usb_em_recuperacao=self.driver.screen_continuations,
                           leitor_dedicado=bool(r.focused),**totals.summary(),**self.driver.reconnect.summary()))
                except (OSError,ValueError,TypeError):pass
            restoring=bool(r and self._resume_after_radio(r,now))
            if r and r.ready:
                self.attempt=0
                self.last_service=True
                if self.late_until:
                    if now>=self.late_until:self.late_until=0.
                    elif a.observe.last.devices[-1]==1:
                        self.reopen=True
                        self.late_until=0.
                if self.reopen and not restoring and not a.lcd.active() and a.observe.last.devices[-1]==1:
                    self.reopen=False
                    self.screen_pending=True
                    self.screen_after=0.
            elif (not restoring and r and r.phase in (1,2,4,5,6,7,14) and self.driver.screen_started and self.used_screen
                  and not self.driver.holding_screen() and not self.driver.continuing_screen()):
                self.reopen=True
                self.used_screen=False
            if a.lcd.active() and self.driver.screen_started:self.used_screen=True
        super().tick()

    def finish(self,reason=''):
        if not self.native:return super().finish(reason)
        a=self.app
        d=a.daily
        o=self.driver
        status=o.result if o else None
        stopped=self.phase=='ending'
        failed=bool(o and o.state.phase=='error')
        if failed:reason=o.state.note
        if o:
            d.detach_usb()
            self.assign(self.normal)
        try:self.installed=link.service() is not None
        except (OSError,ValueError,RuntimeError):pass
        self.parked=bool(self.installed and link.parked())
        board_detected=bool(o and self.mode=='servico' and o.latest and o.latest.phase==10)
        self.note=reason or link.RESULT.get(status,'O Núcleo mantém a curva no serviço.' if self.installed
                                           else 'Ação encerrada.')
        if o and o.cause:
            # O aviso de devolução incompleta tem prioridade sobre o motivo inicial.
            self.note=(self.note+' '+link.ISSUE[o.cause] if status in (3,8,9) else
                       link.ISSUE[o.cause]+' '+self.note)
        if o and o.brief and status==1:
            self.note+=f' RGB · {o.acknowledged} cenas. USB · {o.screen.replies if o.screen_started else 0} respostas.'
        if board_detected:
            self.note='PWM e FG externos detectados. Confira o giro na UEFI e use Verificar 4+2 em Proteção.'
        self.service_check=0.
        self.problem=bool(failed or status in (2,3,6,7,8,9) or reason and not o)
        self.phase=''
        self.native=False
        self.driver=None
        self.screen_pending=self.reopen=False
        a.stopping=False
        a.actions_key=None
        a.select_connection()
        a.src.set_cabinet(bool(not self.installed and not a.pref.mode and d.video_profile()))
        d.status=self.note
        if not a.exit_after:
            if self.mode=='placa' or board_detected or d.catalog.preparing_swap:
                self.launch=False
                return
            if self.reverting:
                self.reverting=False
                try:self.command('voltar')
                except Exception as exc:
                    self.problem=True
                    self.note=str(exc)[:160]
                    if self.installed:self.retry()
            elif self.installed and not stopped and status not in (3,8,9):
                if self.mode!='servico' or status in (4,6):
                    self.resume=(True,d.catalog.resume_lcd or self.resume[1])
                    self.next_try=0.
                    self.launch=True
                else:self.retry()
            elif not self.installed and not stopped and status!=3 and self.mode!='servico':
                d.auto_lights,d.auto_lcd=self.resume
                d.limit=time.monotonic()+75.

