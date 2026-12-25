"""Fluxo RGB da SL de dois fios. Apenas os pixels cruzam a fronteira do motor.

O ponto de coleta é a memória do plugin do Artemis. Não há captura de tela,
consulta de hardware ou relógio de rádio secundário. A caixa de entrada
retém somente o lote mais recente, inclusive quando o receptor atrasa.
"""
from collections import deque
import time
from functools import partial
from slguard.protocol import require
from . import rgbstream as video


class Sampler:
    """Chamado pelo pulso existente do painel. Sem thread ou espera adicionais."""
    def __init__(self,sel,profile,clock=time.monotonic):
        self.selector=sel
        self.profile=profile
        self.clock=clock
        self.frames=deque(maxlen=video.SHARED)
        self.reset()

    def reset(self):
        self.frames.clear()
        self.previous=self.tag=self.last=self.raw=self.due=None
        self.until=0.

    def delay(self,default):
        return default if self.due is None else min(default,max(.002,self.due-self.clock()))

    def read(self):
        s=self.selector
        if s.source.index!=0:
            self.reset()
            return None
        f=s.source.status()[0]
        if f is None or not 0<=f.age<=125:
            self.reset()
            return None
        tune,black=s.options()
        tag=self.profile(),f.pid,tune,black
        now=self.clock()
        if tag!=self.tag:
            self.reset()
            self.tag=tag
        # Quando a SL está em preto, respeitar a preferência de restauração.
        # Um quadro com um único ponto aceso continua tendo 39 pontos apagados.
        if self.previous!=f.data:
            if self.previous is not None:self.until=now+.65
            self.previous=f.data
            self.raw=video.mapped(f.data,tune)
        if now>=self.until:
            self.due=self.last=None
            self.frames.clear()
            return None
        if self.last is None or not 0 < now-self.last < video.STEP*1.9:
            self.frames.clear()
            self.due=now
        self.frames.append(self.raw)
        self.last=now
        self.due+=video.STEP
        if self.due<=now:self.due=now+video.STEP
        if len(self.frames)<video.SHARED:return None
        # Lote em ordem temporal. O processo dono do TX calcula a fase e
        # revalida o brilho e a estrutura. Não aceitar pacotes montados pelo painel.
        return [now,b''.join(self.frames).hex()]


class Receiver:
    """Constrói no processo térmico apenas cenas voláteis de 10 × 40 pixels."""
    def __init__(self,watch,clock=time.monotonic):
        self.watch=watch
        self.clock=clock
        self.reference=self.issued=None
        self.active=False
        self.lead=video.LEAD

    def attach(self,radio):
        if self.reference is None:
            stamps=getattr(radio,'samples_tx',())
            if len(stamps)==2:self.reference=video.Anchor.from_queries(*stamps)

    def confirmed(self,size,seconds):
        # O retorno é amostrado pelo sensor. Não confundir o instante
        # desse retorno com o momento em que a primeira cor apareceu.
        pass

    def valid(self):
        if self.issued is None or not self.watch.recent():return False
        frame=self.watch.frame
        return (type(frame) is list and len(frame)==2 and type(frame[0]) in (int,float)
                and self.issued<=frame[0] and 0<=self.clock()-self.issued<2*video.STEP
                and self.watch.lamp is not None and not self.watch.lamp.closing)

    def next(self):
        self.issued=None
        if not self.watch.recent():return video.HOLD
        frame=self.watch.frame
        self.active=type(frame) is list
        if not self.active:return None
        require(len(frame)==2 and type(frame[0]) in (int,float) and type(frame[1]) is str and
                len(frame[1])==2*video.SHARED*video.WIDTH,'Lote de cor incompleto.')
        at,raw=frame
        if self.reference is None or not 0<=self.clock()-at<2*video.STEP:return video.HOLD
        values=bytes.fromhex(raw)
        require(len(values)==video.SHARED*video.WIDTH and max(values)<=video.codec.MAX_RGB,
                'Lote fora do limite de brilho.')
        frames=tuple(values[k:k+video.WIDTH] for k in range(0,len(values),video.WIDTH))
        batch=video.Batch(frames,at,None)
        self.issued=at
        return batch.command(self.reference,self.clock(),self.lead,shared=True)


def attach(lamp,watch):
    from .radio import send_board
    lamp.feed=Receiver(watch)
    lamp.writer=partial(send_board,shared=True)
