"""Leitura opcional da CPU para o LCD. Só o usuário inicia o leitor.

O LeitorCpuSL tem uma única função. Cada pedido devolve uma temperatura
para o painel. A janela não inicia nenhuma sessão de controle da fan.
"""
from __future__ import annotations

from dataclasses import replace
import threading
from .ryzen_pipe import SensorPipe
from slguard.engine import Temperature
from slguard.protocol import Unsafe,require
from slguard.windows import tick

VALID_SECONDS=1.6
UI_LIMIT=3.


def _read_only(link,done,publish,pulse,clock):
    """A janela solicita uma nova amostra apenas enquanto o leitor está em uso."""
    if done.is_set():
        return
    link.launch('sensor')
    previous=None
    started=False
    try:
        if done.is_set():
            return
        require(pulse(),'A janela não está respondendo.')
        period=getattr(link,'interval',0.)
        # A primeira amostra ativa pode repetir a amostra de prontidão.
        event=link.receive(6.)
        require(event.get('state')=='pronto','O leitor não ficou pronto.')
        sample=Temperature.from_json(event['sample'],clock())
        if done.is_set():
            return
        require(pulse(),'A janela não está respondendo.')
        link.send('G')
        started=True
        while not done.is_set():
            event=link.receive(1.7)
            if done.is_set():
                break
            now=clock()
            require(pulse(),'O Lumen não está respondendo.')
            if event.get('state')=='pronto':
                require(previous is None,'O leitor foi reiniciado.')
                sample=Temperature.from_json(event['sample'],now,sample)
                continue
            require(event.get('state')=='ativo','O leitor perdeu o sinal da CPU.')
            value=Temperature.from_json(event['sample'],now,previous)
            require(value.sensor==sample.sensor and value.trip==sample.trip and
                    0<=now-value.stamp<VALID_SECONDS and
                    (previous is not None or value==sample or
                     (value.stamp>sample.stamp and value.index>sample.index)),
                    'Amostra de temperatura antiga.')
            previous=value
            publish(value)
            if period:
                if done.wait(max(0.,value.stamp+period-clock())):
                    break
                require(pulse(),'O Lumen não está respondendo.')
            link.send('K')
    finally:
        if started or done.is_set():
            try:link.send('D')
            except (OSError,ValueError):pass


class Ryzen:
    def __init__(self,*,factory=SensorPipe,clock=tick):
        self._factory=factory
        self._clock=clock
        self._worker=None
        self._stop=threading.Event()
        self._stamp=None
        self._latest=None
        self.notice=''

    def busy(self):
        return bool(self._worker and self._worker.is_alive())

    def mark(self):
        if self._stamp is not None:
            self._stamp=self._clock()

    def start(self):
        require(not self.busy(),'A leitura da CPU já está aberta.')
        self._latest=None
        self._stop.clear()
        self._stamp=self._clock()
        self.notice='Aguardando o Windows…'
        self._worker=threading.Thread(target=self._run,name='SL · leitura da CPU',daemon=False)
        self._worker.start()

    def _recent(self):
        t=self._stamp
        return t is not None and 0<=self._clock()-t<UI_LIMIT

    def _accept(self,value):
        if not self._stop.is_set():
            self._latest=value
            self.notice=f'CPU  ·  {value.sensor}'

    def _run(self):
        problem=''
        try:
            with self._factory() as link:
                try:
                    _read_only(link,self._stop,self._accept,self._recent,self._clock)
                finally:
                    # O fim do processo auxiliar pode levar mais de um quadro.
                    # Retire o número da tela assim que o canal parar.
                    self._latest=None
        except TimeoutError:
            problem='Leitor sem resposta. Leitura encerrada.'
        except OSError as exc:
            problem=('Autorização cancelada.' if getattr(exc,'winerror',None)==1223
                     else 'Leitor da CPU indisponível.')
        except Unsafe:
            problem='Sem amostra válida. Leitura encerrada.'
        except Exception:
            problem='O leitor da CPU foi interrompido.'
        finally:
            self._latest=None
            self._stamp=None
            self.notice='' if self._stop.is_set() else problem

    def stop(self):
        self._stop.set()
        self._latest=None
        self.notice=''

    def value(self):
        value=self._latest
        if (value is not None and not self._stop.is_set() and self._recent() and
                0<=self._clock()-value.stamp<VALID_SECONDS):
            return value.degrees
        return None

    def apply(self,values):
        # Nenhuma estimativa de RPM a partir da temperatura da CPU ou da curva.
        return replace(values,temp=self.value()) if self.busy() else values

