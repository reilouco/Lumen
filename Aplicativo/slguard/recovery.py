"""Último pedido de máximo se o processo da curva encerrar de forma abrupta.

Só a sessão livre explicitamente aceita pode armar esta tentativa. A janela
continua com o bloqueio de instância até o fim. Nada fica em segundo plano.
Não retoma a curva, o relógio do rádio ou a cor. Não inicia serviços.
"""
from __future__ import annotations

from dataclasses import dataclass
from . import session as live
from .policy import START_RPM, valid
from .protocol import Unsafe, speed, require
from .windows import tick

WINDOW=5.
PRIOR_AGE=2.
GAP=1.2
REPEAT=.75

@dataclass(frozen=True)
class ExitReport:
    requests:int=0
    confirmed:bool=False
    rpm:int|None=None
    issue:str=''

    def message(self):
        if self.confirmed:
            return f'Curva interrompida. A SL confirmou 100% e {self.rpm} RPM na saída. Confira o giro. Não há curva ativa.'
        detail='Sem confirmação de 100%.' if self.requests else 'Não foi possível pedir 100% com segurança.'
        return f'Curva interrompida. {detail} Confira a refrigeração imediatamente. {self.issue}'[:200]


def _advance(a,b):
    require(type(b) is int and 2<=b<=0xffffffff,'Relógio da SL inválido.')
    step=(b-a)&0xffffffff
    require(step<16000,'O receptor reiniciou ou o relógio mudou.')
    return step!=0


class ExitGuard:
    """Uma autorização na memória do painel, válida para um único filho."""

    def __init__(self):
        self.target=live.get_binding()
        self.fingerprint=live.approval_id(self.target)
        require(live.proven(self.target) and not live.REGISTER.exists(),
                'Só use o cabo original já conferido.')
        self.paths=live.radio_inventory()
        require(tuple(map(len,self.paths))==(1,1),'Confira o par de interfaces do dongle V1.')
        live.check_owner(self.target)
        self.closed=False
        self.last=self.last_tick=None

    def observe(self,at,event,proof):
        if self.closed:return
        if event.get('kind') in ('devolvendo','volta','resultado'):
            self.closed=True
            return
        if event.get('kind')=='sem_radio':
            # Uma queda do filho durante a espera não pode reaproveitar a
            # última leitura anterior à perda de comunicação como autorização.
            self.last=None
            return
        if event.get('kind')!='radio' or event.get('pedido') is None:return
        try:
            name,stamp=proof
            age=event['novo_dado_ms']
            pct=event['pedido']
            require(name==self.fingerprint and type(age) is int and 0<=age<=1200 and
                    type(pct) is int and 60<=pct<=100 and valid(at,0,1e12) and
                    type(stamp) is int and 2<=stamp<=0xffffffff,'Histórico de controle inválido.')
            if self.last_tick is None or _advance(self.last_tick,stamp):
                self.last_tick=stamp
                self.last=at-age/1000
        except (ValueError,TypeError,KeyError,OverflowError):
            self.closed=True

    def _identity(self):
        require(live.radio_inventory()==self.paths,'Mudança na instalação da SL.')
        live.check_owner(self.target)

    def after_exit(self,process,stop,pulse,notify,*,clock=tick):
        # O chamador já fez join e conferiu que não há resultado. Nunca
        # disputar a porta em caso de atraso do controle, parada ou saída limpa.
        if self.closed:return None
        self.closed=True
        started=clock()
        if (self.last is None or type(process.exitcode) is not int or process.exitcode==0
                or process.is_alive() or not 0<=started-self.last<=PRIOR_AGE
                or stop.is_set() or not pulse.recent()):return None
        count=high=distinct=0
        previous=self.last_tick
        fresh=started
        last_command=None
        def in_time():
            now=clock()
            require(not stop.is_set() and pulse.recent(),'Parada solicitada ou painel sem resposta.')
            require(0<=now-started<WINDOW and 0<=now-fresh<=GAP,'Tempo de confirmação esgotado.')
            return now
        try:
            notify(dict(kind='recuperando'))
            self._identity()
            require(live.proven(self.target),'Validação do cabo indisponível.')
            in_time()
            with live.ExclusiveRadio(self.target,full_only=True) as radio:
                for _ in range(70):
                    before=in_time()
                    r=radio.read()
                    now=in_time()
                    require(0<=now-before<=.6 and r.who==self.target and r.old_wiring and
                            type(r.rpm) is int and 0<=r.rpm<=2400 and type(r.pwm) is int and 0<=r.pwm<=255,
                            'Retorno incompatível com a SL original.')
                    if _advance(previous,r.tick):
                        previous=r.tick
                        fresh=before
                        distinct+=1
                        if count:
                            high=high+1 if r.pwm==255 and r.rpm>=START_RPM else 0
                            if high>=3:
                                self._identity()
                                in_time()
                                return ExitReport(count,True,r.rpm)
                        if distinct>=3 and count<3 and (not count or now-last_command>=REPEAT):
                            self._identity()
                            radio.confirm()
                            # A consulta do TX pode ter liberado o processador. Conferir
                            # outra vez o vínculo, o cabo e quem controla o dongle.
                            require(live.proven(self.target),'Validação do cabo indisponível.')
                            self._identity()
                            require(0<=in_time()-before<=.6,'Verificação do dongle demorada.')
                            radio.send(speed(self.target,100))
                            count+=1
                            last_command=clock()
                    stop.wait(.075)
                return ExitReport(count,issue='Sem três retornos válidos.')
        except Unsafe as e:
            return ExitReport(count,issue=str(e)[:95])
        except Exception:
            return ExitReport(count,issue='Não foi possível verificar o controle da fan.')
