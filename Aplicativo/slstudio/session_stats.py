"""Indicadores locais a partir das respostas existentes. Nenhuma consulta ao hardware."""
from collections import deque

GAPS=('', 'Sem leitura do sensor', 'Valor de temperatura inválido', 'Leitura térmica expirada',
      'CPU_FAN ausente', 'Tempo do rádio esgotado', 'Vínculo do rádio', 'Relógio do rádio',
      'Resposta irregular do rádio', 'Transação USB', 'Acesso ao rádio', 'Interrupção do serviço',
      'Intervalo entre amostras térmicas', 'Temperatura sem variação')

class StaticDelivery:
    """Uma única reposição se uma cor fixa ficou atrás do último lote móvel."""
    def __init__(self):
        self.target=None
        self.until=0.
        self.repaired=False

    def track(self,now,data):
        self.target=data if len(data)==120 else None
        self.until=now+2.35
        self.repaired=False

    def repair(self,now,ready,frame,profile,report):
        if not ready or not profile or self.repaired or self.target is None:
            return
        if self.target!=frame or not report or report.paused or not report.ready:
            self.target=None
            return
        if report.still and report.pixels==self.target:
            self.target=None
        elif now>=self.until and report.pixels!=self.target:
            self.repaired=True
            return self.target


class Transfers:
    """Mudanças de estado e contagem de lotes, sem pixels ou nomes de aplicativos."""
    def __init__(self):
        self.last=None
        self.events=deque(maxlen=12)
        self.worker=None
        self.openings=0
        self.old=[0,0,0]
        self.last_usb=(0,0,0)
        self.start=None
        self.rate=None
        self.hold=None
        self.was_ready=False
        self.recheck=None
        self.last_recheck=None
        self.last_good=None
        self.recheck_count=0
        self.recent_rechecks=deque(maxlen=6)
        self.dynamic=0
        self.new_event=False
        self.next_write=0.
        self.reason=''
        self.resends=0
        self.tx=self.prev=self.previous_retries=None
        self.total_recovered=0
        self.usb_rate=None
        self.rate_stamp=0.
        self.last_gap=0
        self.light=None
        self.feedback=None
        self.settled=False
        self.last_static=None
        self.last_batch_ack=None
        self.max_motion_ack_gap=0
        self.last_light_stop=None
        self.motion_history=deque(maxlen=4)
        self.recent_motion=None

    def track_motion(self,r,elapsed):
        m=getattr(r,'motion',None)
        fb=getattr(r,'feedback',None)
        if fb and self.feedback and (fb.recoveries>self.feedback.recoveries or
                                    fb.gated>0==self.feedback.gated or
                                    fb.zero+fb.one>0==self.feedback.zero+self.feedback.one):
            self.new_event=True
        if fb and m:
            # Registrar a confirmação da cor final mesmo se o USB já terminou.
            # A última gravação durante a corrida pode preceder esse retorno.
            settled=bool(not m.active and not m.waiting and not m.pending and
                         not fb.attempts and r.still and r.ready and not r.paused)
            if settled and not self.settled:
                self.last_static=dict(s=round(elapsed,2),cena=r.scenes,mantida=bool(r.retained),
                                      pontos=len(r.pixels)//3,apos_lotes=fb.batches)
                self.new_event=True
            self.settled=settled
            if m.active and (not self.light or m.run!=self.light.run or not self.light.active):
                self.last_batch_ack=None
                self.max_motion_ack_gap=0
            if m.active and self.feedback and fb.echoes>self.feedback.echoes:
                if self.last_batch_ack is not None and r.when>self.last_batch_ack:
                    self.max_motion_ack_gap=max(self.max_motion_ack_gap,r.when-self.last_batch_ack)
                self.last_batch_ack=r.when
        else:self.settled=False
        self.feedback=fb
        prior=self.light
        self.light=m
        if not m:return
        if m.reason and (not prior or m.reason!=prior.reason or m.pauses!=prior.pauses):
            self.last_light_stop=dict(s=round(elapsed,2),codigo=m.reason,motivo=m.message)
            self.new_event=True
        if prior and (m.run!=prior.run or m.reordered>prior.reordered and not prior.reordered
                     or m.active!=prior.active or m.resyncs!=prior.resyncs
                     or m.unexpected>prior.unexpected and not prior.unexpected
                     or m.max_gap>=390>prior.max_gap):
            self.new_event=True
        if not m.batches:
            if prior and prior.active and self.recent_motion:
                self.motion_history.append(dict(self.recent_motion,encerrado='Interrupção do rádio'))
                self.recent_motion=None
            return
        if prior and prior.active and m.run!=prior.run and self.recent_motion:
            self.motion_history.append(dict(self.recent_motion,encerrado='Nova sequência'))
        if prior and prior.batches==m.batches and m.run==prior.run and prior.active==m.active and prior.echoes==m.echoes:
            return
        # Primeira e última conclusões USB. A duração inclui a reprodução dos
        # oito quadros do último lote. Não atribuir ao RX os lotes sem eco.
        ms=m.last-m.first+250
        self.recent_motion=dict(sequencia=m.run,ativo=bool(m.active),duracao_ms=ms,
                lotes=m.batches,quadros=m.batches*8,quadros_com_mudanca=m.changes,
                fps_usb=round(m.batches*8000/ms,2),fps_com_mudanca=round(m.changes*1000/ms,2),
                lotes_com_eco=m.echoes,maior_intervalo_ms=m.max_gap,
                pior_media_16_intervalos=round(128000/m.worst16,2) if m.worst16 else None,
                maior_escrita_ms=m.max_write,idade_maxima_lote_ms=m.max_age)
        if prior and prior.active and not m.active:
            self.motion_history.append(dict(self.recent_motion,encerrado=m.message or 'Fim do movimento'))
        if not prior or prior.batches<16<=m.batches:self.new_event=True

    def rates(self,now):
        m=self.light
        if m and m.active and not m.reason and m.batches>=8 and self.recent_motion:
            fps=self.recent_motion['fps_usb']
            changed=self.recent_motion['fps_com_mudanca']
            return (f'USB {fps:.1f} q/s   ·   {changed:.1f} mudanças/s   ·   {m.echoes} lotes com eco').replace('.',',')
        if not self.rate_stamp or self.usb_rate is None or not 0<=now-self.rate_stamp<5.25:return None
        return (f'Envio {self.usb_rate:.1f} q/s   ·   Lotes confirmados {self.rate:.1f} q/s').replace('.',',')

    @staticmethod
    def relay_sample(sample):
        if sample is None:return None
        result=dict(pwm_placa=sample.header,comando_pct=getattr(sample,'pct',0),
                    retorno_pwm=getattr(sample,'pwm',0),rpm=getattr(sample,'rpm',0))
        if getattr(sample,'guard',0):result['piso_pct']=sample.guard
        return result
    def relay_step(self,r,elapsed,phase):
        # O estado "curva" pode coincidir com o período de máximo pós-falha.
        # Só contar a volta ao sinal da placa após o eco compatível com ele.
        if self.was_ready and r.phase in (1,2,4,5,6,7,14):
            if self.recheck is None:
                self.recheck_count+=1
                self.recheck=dict(inicio_s=round(elapsed,2),motivo=phase,maximo_confirmado=False,
                                  curva_s=None,repasse_s=None,antes=self.relay_sample(self.last_good),
                                  ultimo_aviso_no_inicio=GAPS[self.last_gap] or None)
        if r.phase==3 and r.ready and getattr(r,'relay',False):
            self.was_ready=True
            self.last_good=r
        event=self.recheck
        if not event:return None
        if getattr(r,'full',False) and getattr(r,'pct',0)==100 and not event['maximo_confirmado']:
            event=self.recheck=dict(event,maximo_confirmado=True)
        if r.phase!=3 or not r.ready or not getattr(r,'relay',False):
            if event['curva_s'] is not None:self.recheck=dict(event,curva_s=None)
            return 'revalidando'
        if event['curva_s'] is None:
            event=self.recheck=dict(event,curva_s=round(elapsed,2))
        duty=max(102,r.header,(getattr(r,'guard',0)*255+50)//100)
        if (r.header>0 and getattr(r,'aim',0) in (0,duty) and getattr(r,'pct',0)==(100*duty+127)//255
                and abs(getattr(r,'pwm',-1)-duty)<=6):
            self.last_recheck=dict(event,repasse_s=round(elapsed,2),depois=self.relay_sample(r))
            self.recent_rechecks.append(self.last_recheck)
            self.recheck=None
            self.new_event=True
            return None
        return 'aguardando eco do repasse'

    def see(self,r,lcd,elapsed,phase):
        self.track_motion(r,elapsed)
        sent=getattr(r,'submitted',None)
        if sent is not None:
            # Bytes circulares, sempre no canal já aberto. Não transformar
            # uma reinicialização do rádio num pico de 256 imagens.
            if self.previous_retries is not None:
                saved=(r.recovered-self.previous_retries)%16
                if saved and not self.total_recovered:self.new_event=True
                self.total_recovered+=saved
            self.previous_retries=r.recovered
            self.last_gap=r.gap
            delta=(sent-self.prev[0])%256 if self.prev else 0
            if (not self.prev or r.updates<self.prev[1] or r.when-self.prev[2] not in range(0,2001)
                    or delta>8*(r.updates-self.prev[1])):
                self.start=None
                self.tx=0
                self.rate_stamp=0.
            else:self.tx+=delta
            self.prev=(sent,r.updates,r.when)
        worker=getattr(lcd,'worker',None)
        if worker is not None and worker is not self.worker:
            if self.worker is not None:
                self.old=[n+m for n,m in zip(self.old,self.last_usb)]
            self.worker=worker
            self.openings+=1
        self.last_usb=tuple(getattr(lcd,k,0) for k in ('sent','replies','missed'))
        on=bool(worker and lcd.active())
        if r.phase==4:
            phase=('Temperatura e PWM ausentes' if r.relay and not r.header and not r.temp else
                   'Sinal do CPU_FAN ausente' if r.relay and not r.header else
                   'Temperatura indisponível' if not r.temp else 'Revalidação dos sinais')
            if self.hold is None:self.hold=phase
        else:self.hold=None
        step=self.relay_step(r,elapsed,phase)
        state=(r.phase,r.paused,on,self.openings,r.wake,
               bool(getattr(r,"full",False)) if r.phase==4 else False,phase if r.phase==4 else None,step)
        if state!=self.last:
            if self.last and self.last[2] and (not on or self.last[3]!=self.openings):
                if self.recheck:self.reason=self.recheck['motivo']
                elif not r.ready:self.reason=self.hold or phase
                elif self.last[0]!=3:self.reason=self.events[-1]['estado']
                else:self.reason='Saída solicitada' if lcd.stop_event.is_set() else 'Sessão USB encerrada'
            self.events.append(dict(s=round(elapsed,2),estado=phase,pausa_rgb=r.paused,
                                    validacao_cpu_fan=step,
                                    ultima_ocorrencia=GAPS[self.last_gap] or None,
                                    motivo_rgb=(self.light.message if self.light else 'Sem diagnóstico nesta versão') if r.paused else None,
                                    temperatura_valida=bool(getattr(r,'temp',0)),
                                    pwm_presente=bool(getattr(r,'header',0)) if getattr(r,'relay',False) else None,
                                    pedido_maximo=getattr(r,'pct',0)==100,eco_maximo=bool(getattr(r,'full',False)),
                                    lcd=on,aberturas=self.openings,retomada=r.wake,
                                    quadros=self.last_usb[0],respostas=self.last_usb[1]))
            self.last=state
            self.new_event=True
        if not r.ready or r.paused or r.still:
            self.start=None
            self.rate_stamp=0.
        elif self.start is None or r.frames<self.start[1]:
            self.start=(r.when,r.frames,self.tx)
        else:
            ms=r.when-self.start[0]
            count=r.frames-self.start[1]
            if ms>=4000:
                if count>=16:
                    self.rate=round(count*1000/ms,2)
                    if self.tx is not None and self.start[2] is not None:
                        self.usb_rate=round((self.tx-self.start[2])*1000/ms,2)
                        self.rate_stamp=elapsed
                    self.dynamic+=1
                    if self.dynamic==1:self.new_event=True
                self.start=(r.when,r.frames,self.tx)

    def changes(self,t):
        if not self.new_event or t<self.next_write:return False
        self.next_write=t+5
        self.new_event=False
        return True

    def summary(self):
        cumulative=[n+m for n,m in zip(self.old,self.last_usb)]
        return dict(aberturas_lcd=self.openings,ultima_pausa_lcd=self.reason or None,
                    quadros_usb_sessao=cumulative[0],respostas_usb_sessao=cumulative[1],
                    falhas_usb_sessao=cumulative[2],reposicoes_fixas=self.resends,
                    fps_usb_ultima_janela=self.usb_rate,leituras_recuperadas=self.total_recovered,
                    ultima_ocorrencia=GAPS[self.last_gap] or None,
                    revalidacao_em_curso=self.recheck,ultimo_repasse_recuperado=self.last_recheck,
                    verificacoes_de_repasse=self.recheck_count,repasses_recentes=list(self.recent_rechecks),
                    fps_lotes_ultima_janela=self.rate,janelas_moveis=self.dynamic,
                    eventos=list(self.events),ultima_pausa_rgb=self.last_light_stop,
                    movimento_rgb=self.recent_motion,historico_rgb=list(self.motion_history),
                    cor_fixa_confirmada=self.settled,ultimo_retorno_fixo=self.last_static,
                    maior_intervalo_entre_ecos_observados_em_movimento_ms=self.max_motion_ack_gap or None,
                    retorno_rgb=self.feedback.summary() if self.feedback else None,
                    diagnostico_rgb=(dict(respostas_antigas=self.light.reordered,
                         respostas_desconhecidas=self.light.unexpected,ressincronizacoes=self.light.resyncs,
                         lotes_descartados=self.light.skipped,pausas=self.light.pauses)
                         if self.light else None))
