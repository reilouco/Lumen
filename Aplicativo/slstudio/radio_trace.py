"""Telemetria do rádio da R6 à R10. Apenas dados da sessão local já em andamento."""
from __future__ import annotations
from dataclasses import dataclass
from collections import deque
import struct
from slguard.protocol import require

WIRE=struct.Struct('<4q20i')
DETAIL=struct.Struct('<16I2Ii'+'I4i'*3+'I5i')
PAGES=struct.Struct('<20I')
PULSE=struct.Struct('<8I')
REASONS=('Nenhuma','Contador recuou','Avanço fora da faixa','Resposta vazia',
         'Registro parcial','Marcador ausente','Contador inválido','Sem resposta USB',
         'Lista sem a SL','Contador repetido','Final de página sem início','Versão no lugar do PWM')
STATUS=('Nenhuma','Retorno validado','Fora das condições de recuperação',
        'Fora do prazo','Sem avanço coerente','Verificação interrompida','Proteção necessária')
STOPS=('Nenhuma','Tempo de resposta','Relógio do rádio','Identidade do receptor',
       'Pacote incompleto','Resposta longa','Confirmação ausente','Registro irregular',
       'Falha de comunicação USB','Falha de acesso','Outro erro','Relógio anterior',
       'Avanço do relógio','Lista vazia','Pacote parcial','Marcador ausente',
       'Contador inválido','Ligação direta detectada','Página sem início')

@dataclass(frozen=True,slots=True)
class Radio:
    accepted:int
    duplicates:int
    reads:int
    at:int
    sequence:int
    saved:int
    tries:int
    failures:int
    max_wait:int
    reason:int
    status:int
    retries:int
    size:int
    delta:int
    new_delta:int
    rpm0:int
    rpm1:int
    header:int
    pwm:int
    elapsed:int
    duty0:int
    header0:int
    packet:int
    halt:int
    detail:tuple=()
    pages:tuple=()
    pulse:tuple=()

    @classmethod
    def from_bytes(cls,data,offset,detail=False,pages=False,pulse=False):
        extra=DETAIL.unpack_from(data,offset+WIRE.size) if detail else ()
        require(not pages or detail,'Falta a descrição do transporte.')
        require(not pulse or pages,'Faltam os dados da página.')
        transport=PAGES.unpack_from(data,offset+WIRE.size+DETAIL.size) if pages else ()
        if transport:
            require(transport[8]<=15000 and max(transport[13],transport[15])<=4095 and
                    max(transport)<2**31,'Medição de transporte inválida.')
        timing=PULSE.unpack_from(data,offset+WIRE.size+DETAIL.size+PAGES.size) if pulse else ()
        if timing:require(max(timing)<2**31,'Contadores de sincronização inválidos.')
        x=cls(*WIRE.unpack_from(data,offset),extra,transport,timing)
        if extra:
            require(extra[18]>=0 and extra[36] in (0,1) and 0<=extra[37] and
                    0<=extra[38]<=512 and 0<=extra[39]<len(REASONS) and
                    all(0<=extra[i+1]<=4095 and 0<=extra[i+2]<=255 and
                        -1<=extra[i+3]<=255 and extra[i+4]>=0 for i in (19,24,29)) and
                    (not extra[36] or (x.status==1 and x.reason in (1,2) and
                     x.retries==2 and extra[34]>1 and
                     (x.header>0 or (pulse and x.header==-1 and extra[32]==-1 and extra[27]>0 and
                                     0<extra[28]<extra[33] and 0<extra[37]<=1200)) and
                     all(extra[i]>=5000 for i in (19,24,29)))),
                    'Detalhes de leitura do rádio inválidos.')
        require(0<=x.accepted<=x.reads and 0<=x.duplicates<=x.reads and x.at>=0
            and min(x.sequence,x.saved,x.tries,x.failures,x.max_wait)>=0 and
            x.saved+x.failures==x.sequence and x.tries<=x.sequence*2 and
            0<=x.reason<(len(REASONS) if detail else 10) and 0<=x.status<len(STATUS) and
            0<=x.retries<=2 and 0<=x.size<=512 and
            0<=x.rpm0<=4095 and 0<=x.rpm1<=4095 and 0<=x.elapsed<=x.max_wait and
            (-1 if detail else 0)<=x.header<=255 and 0<=x.header0<=255 and 0<=x.pwm<=255 and 0<=x.duty0<=100
            and 0<=x.halt<(len(STOPS) if detail else 18) and 0<=x.packet<3<<20 and
            (x.sequence>0 and x.reason and x.status and x.at>0 or
             not x.sequence and not (x.reason or x.status or x.at or x.retries)) and
            (x.status!=1 or (x.saved and x.retries and x.elapsed<=(520 if extra and extra[36] else 395) and
             0<x.new_delta<16000 and 600<=x.rpm1<=2250 and x.header and x.pwm)),
            'Contadores de rádio inconsistentes.')
        return x

    def event(self):
        if not self.sequence:return None
        event=dict(numero=self.sequence,instante_ms=self.at,motivo=REASONS[self.reason],
            resultado=STATUS[self.status],consultas_adicionais=self.retries,bytes_recebidos=self.size or None,
            desvio_ticks=self.delta,novo_avanco_ticks=self.new_delta,tempo_ms=self.elapsed,
            antes=dict(rpm=self.rpm0,comando_pct=self.duty0,pwm_placa=self.header0),
            resposta=dict(rpm=self.rpm1,pwm_placa=self.header if self.header>=0 else None,
                          pwm=self.pwm) if self.new_delta else None)
        if self.detail:
            z=self.detail
            def point(i):
                tick,rpm,pwm,board,ms=z[i:i+5]
                if not tick:return None
                return dict(tick=tick,rpm=rpm,pwm=pwm,placa=board if board>=0 else None,
                            versao=board==-1,desde_valido_ms=ms)
            event.update(tick_anterior=z[16],tick_transmissor=z[17],idade_referencia_ms=z[18],
                leituras=[point(i) for i in (19,24,29)],novo_tick_transmissor=z[34],
                erro_previsao_ticks=z[35],referencia_atualizada=bool(z[36]),
                idade_pwm_anterior_ms=z[37],ultima_falha_bytes=z[38],
                ultima_falha=REASONS[z[39]],versao_no_lugar_do_pwm=self.header==-1)
            if self.pulse and z[36] and self.header==-1:
                event.update(pwm_intermediario=z[27],idade_pwm_intermediario_ms=z[37])
        return event

    def totals(self):
        result=dict(consultas=self.reads,validas=self.accepted,repetidas=self.duplicates,
              ocorrencias=self.sequence,confirmadas=self.saved,sem_confirmacao_normal=self.failures,
              consultas_de_recuperacao=self.tries,maior_duracao_ms=self.max_wait,
              ultima_interrupcao_do_servico_de_radio=STOPS[self.halt],
              ultimo_registro_irregular=dict(bytes=self.packet&1023,tipo=(self.packet>>10)&3,
              dispositivos=(self.packet>>12)&255,marcador=self.packet>>20) if self.packet else None)
        if self.detail:
            z=self.detail
            result['transporte']=dict(
                tamanhos_validos={str((i+1)*64):n for i,n in enumerate(z[:8]) if n},
                outros_tamanhos=z[8],blocos_residuais=z[9],paginas_recusadas=z[10],
                leituras_versao=z[11],multiplos_registros=z[12],interrupcoes=z[13],
                novas_referencias=z[14],subidas_ao_maximo=z[15])
        if self.pages:
            z=self.pages
            result['paginas']=dict(pedidos_antecipados=z[0],inteiras=z[1],sem_resposta=z[2],
                sem_suporte=z[3],curtas=z[4],anteriores=z[5],por_blocos=z[6],
                maior_tempo_ms=z[7],maior_cpu_na_curva_c=z[8]/100,
                recuperadas_com_versao=z[9],recuperadas_imediatas=z[10],recuperadas_na_revalidacao=z[11],
                com_cabecalho_antecipado=z[12],maior_rpm_piso=z[13],leituras_piso=z[14],
                menor_rpm_piso=z[15],picos_temperatura=z[16],picos_placa=z[17],
                picos_protecao=z[18],retomadas_no_maximo=z[19])
        if self.pulse:
            z=self.pulse
            result['sincronizacao']=dict(pulsos=z[0],maior_intervalo_ms=z[1],
                intervalos_acima_de_1050_ms=z[2],intervalos_abaixo_de_880_ms=z[3],
                mudancas_detectadas=z[4],tempo_apos_pulso_no_ultimo_salto_ms=z[5],
                confirmacoes_com_pwm_intermediario=z[6],maior_intervalo_em_movimento_ms=z[7])
        return result

class RadioTrail:
    """Limite de 12 eventos e um resumo periódico. Sem criar leitores ou timers."""
    def __init__(self):
        self.events=deque(maxlen=12)
        self.recent=None
        self.last=None
        self.next=0.
        self.due=0.
        self.start=None
        self.frames=self.nmax=self.low_max=0
        self.peak=0
        self.last_when=0
        self.gaps=0
        self.phase=None
        self.lo=4096
        self.hi=0
        self.board_min=256
        self.board_max=self.floor_min=self.floor_max=self.echo=self.relay_count=0
        self.peak_note=None
        self.ready=False

    def note(self,r):
        note=dict(t_ms=r.when,pwm_placa=r.header,comando_pct=r.pct,retorno_pwm=r.pwm,
                  rpm=r.rpm,cpu_c=r.temp/100,fase=r.phase)
        if getattr(r,'guard',0):
            note.update(piso_termico_pct=r.guard,comando_pwm=r.aim,
                        contagens_cpu_fan=[r.cpu_low,r.cpu_high] if r.header else None)
        if getattr(r,'watch',None) is not None:note['supervisao']=r.watch.summary()
        return note

    def take(self,r,now):
        z=r.rx
        if z is None or r.mode!=0:return False
        if self.start is None:
            self.start=r.when
            self.last=z.sequence
            self.recent=z.totals()
            self.due=now+7.
            self.next=now+7.
        if self.phase!=r.phase:
            if r.phase==5:self.gaps+=1
            if self.phase is not None:self.due=min(self.due,now+.20)
            self.phase=r.phase
        if r.when and self.last_when!=r.when:
            self.last_when=r.when
            self.frames+=1
            self.peak=max(r.temp,self.peak)
            if r.pct==100:
                self.nmax+=1
                if 0<r.header<230 and 0<r.temp<6500:self.low_max+=1
            if r.ready:
                self.lo=min(self.lo,r.rpm)
                self.hi=max(self.hi,r.rpm)
                if getattr(r,'guard',0) and r.header>0:
                    self.board_min=min(self.board_min,r.header)
                    self.board_max=max(self.board_max,r.header)
                    self.floor_min=min(self.floor_min or r.guard,r.guard)
                    self.floor_max=max(self.floor_max,r.guard)
                    if self.peak_note is None or r.temp>self.peak_note['cpu_c']*100:
                        self.peak_note=self.note(r)
                    if r.aim==r.requested:
                        self.relay_count+=1
                        if r.confirmed_relay:self.echo+=1
        if z.sequence!=self.last:
            self.last=z.sequence
            event=z.event()
            if event:
                event.update(observado=self.note(r),depois=None)
                self.events.append(event)
            self.due=min(self.due,now+.25)
        if self.events and not self.events[-1]['depois'] and r.when-self.events[-1]['instante_ms']>=2500:
            self.events[-1]['depois']=self.note(r)
            self.due=min(self.due,now+.2)
        if now<self.next or now<self.due:return False
        self.due=now+60.
        self.next=now+1.
        return True

    def summary(self,r):
        return dict(inicio_ms=self.start,agora=self.note(r),ciclos_observados=self.frames,
              curva_ativa=(dict(entrada_min=self.board_min,entrada_max=self.board_max,
                      piso_min_pct=self.floor_min,piso_max_pct=self.floor_max,amostras=self.relay_count,
                      retornos=self.echo,maior_temperatura=self.peak_note) if self.board_max else None),
              segundos=round(max(0,r.when-self.start)/1000,2),falhas_de_radio_observadas=self.gaps,
              ciclos_em_100=self.nmax,ciclos_em_100_com_cpu_abaixo_65_e_placa_abaixo_90=self.low_max,
              menor_rpm_na_curva=self.lo if self.hi else None,maior_rpm_na_curva=self.hi,
              maior_cpu_c=self.peak/100,contadores_iniciais=self.recent,
              contadores_do_servico=r.rx.totals(),ultimo_no_servico=r.rx.event(),eventos=list(self.events))

