"""Cenas executadas dentro da SL, com paleta do compositor e confirmação do serviço."""
from __future__ import annotations

from dataclasses import dataclass
import math
from .color import distance,verify,average
from . import ambient
from .service import old,commands

from .effects import LIT_ONLY,STATIC,EFFECTS,NAMES,CODES

def palette(mode,px,tune,screen=None):
    if mode in ambient.MODES:return (screen or ambient.ScreenPalette()).colors(mode,px,tune)
    if mode==LIT_ONLY:return tune.pair(px,lit_only=True)
    a,b=tune.pair(px)
    if mode==3:return a,b
    if mode not in EFFECTS:raise ValueError('Escolha um efeito da biblioteca.')
    if mode==5:
        # Branco uniforme também precisa de contraste para revelar o rastro.
        if distance((a,),(b,))<27:
            hi=max((a,b),key=sum)
            return (hi,tuple(round(x*.29) for x in hi))
        return a,b
    return tuple(average(px[i:i+10],tune.light) for i in range(0,40,10))

def build(base,mode,colors):
    if mode==ambient.TRAIL:
        if len(colors)!=4:raise ValueError('O Ambilight usa duas cores por faixa.')
        return [old.intended(base,1,5,colors[:2],3,False),old.intended(base,0,5,colors[2:],3,True)]
    if mode in STATIC:return commands(base,colors)
    if mode not in EFFECTS:raise ValueError('Efeito desconhecido.')
    return [old.intended(base,2,mode,colors,3,False)]

def band(row,outer):
    return row[12:20]+row[32:] if outer else row[:12]+row[20:32]

def tracks(md,period):
    """O arquivo pode repetir passos externos dentro dos quadros internos.

    Reconstrói os passos só se a expansão reproduzir cada cor do arquivo. Um
    efeito com outro formato continua disponível na linha de tempo completa.
    """
    frames=md['frames']
    n=md['n']
    secondary,step=md['sub'],md['subperiod']
    outside=not md['outer_main']
    if not (0<secondary<n and period>0 and step>period):return ()
    indexes=tuple(math.ceil(i*step/period) for i in range(secondary))
    if indexes[-1]>=n:return ()
    points=[band(row,outside) for row in frames]
    for i,point in enumerate(points):
        key=min(secondary-1,math.floor(i*period/step))
        if point!=points[indexes[key]]:return ()
    return indexes

@dataclass(frozen=True)
class Animation:
    mode:int
    data:dict
    indexes:tuple=()
    changes:tuple=()
    @property
    def fps(self):return self.data['rate']
    @property
    def length(self):return self.data['n']
    @property
    def rates(self):
        main=self.fps
        if self.indexes:
            aux=1600/self.data['subperiod']
            return (aux,main) if self.data['outer_main'] else (main,aux)
        return (main,main)
    @property
    def label(self):
        inside,outside=self.rates
        if inside==outside:return f'{inside:.1f} fps nominais'.replace('.',',')
        return f'Interna {inside:.1f}  /  externa {outside:.1f} fps nominais'.replace('.',',')
    def frame(self,now):
        md=self.data
        elapsed=max(0.,now-md['start'])
        # O serviço já intercalou as duas faixas no arquivo. Mantém também o
        # último quadro se os períodos arredondados não terminarem juntos.
        return md['frames'][int(elapsed*self.fps)%self.length]
    @classmethod
    def accepted(cls,mode,effect):
        if mode not in EFFECTS or mode in STATIC:raise ValueError('Não há animação.')
        md=old.metadata(effect)
        if md['n']>4096 or len(md['frames'])!=md['n']:raise ValueError('Efeito incompleto.')
        for frame in md['frames']:verify(frame)
        indexes=tracks(md,effect['interval'])
        animation=cls(mode,md,indexes)
        changes=[]
        for outer,rate in enumerate(animation.rates):
            steps=indexes if indexes and outer!=md['outer_main'] else range(md['n'])
            rows=[band(md['frames'][i],outer) for i in steps]
            variations=sum(row!=rows[i-1] for i,row in enumerate(rows))
            changes.append(rate*variations/len(rows))
        return cls(mode,md,indexes,tuple(changes))

class PaletteGate:
    """Prioriza o último quadro disponível. Nunca cria uma fila de cenas."""
    def __init__(self):
        self.mode=None
        self.colors=None
        self.last=0.
        self.pending=None
        self.stable=0.
        self.window=2.4
    def changed(self,mode,colors,now):
        if self.mode!=mode:return True
        if self.colors==colors:
            self.pending=None
            return False
        delta=distance(self.colors,colors)
        if delta<4:
            self.pending=None
            return False
        if mode in ambient.MODES:
            # Não atrasar os cortes até o final de um ciclo. Os tons próximos
            # precisam se manter ou se afastar o suficiente da paleta anterior.
            if self.pending is None or distance(colors,self.pending)>14:
                self.pending=colors
                self.stable=now
            age=now-self.last
            if age<self.window:return False
            if delta>=55:return True
            return age>=.60 and (now-self.stable>=(.18 if delta>=13 else .72)
                                 or (delta>=14 and age>=1.15))
        if self.pending is None or distance(colors,self.pending)>12:
            self.pending=colors
            self.stable=now
        if now-self.last<self.window:return False
        # Mudanças grandes entram na próxima janela. Conter pequenos ruídos
        # sem esperar um segundo adicional quando a cor já estabilizou.
        return delta>=45 or now-self.stable>=(.25 if delta>=12 else .65)
    def accept(self,mode,colors,now,animation=None,latency=0.):
        self.mode,self.colors,self.last=mode,colors,now
        self.pending=None
        self.window=2.4
        if mode in ambient.MODES:
            # Em cenas de jogo, o ciclo real dos dois rastros leva ~0,54 s.
            # Descontar o tempo que o serviço já gastou. Se estiver lento,
            # espaçar novos envios. Só há uma transação por vez.
            if mode==ambient.CINEMA:
                # Sem ciclo de animação. Não esperar um ciclo artificial.
                self.window=max(.06,.44-latency,min(.55,.14*latency))
            elif mode==ambient.TRAIL and animation and animation.fps>0:
                cycle=max(.54,min(.85,animation.length/animation.fps))
                self.window=max(.11,cycle-latency,min(.85,.24*latency))
            else:self.window=max(.22,.85-latency,min(.85,.28*latency))
            return
        if animation and animation.mode==mode and animation.fps>0:
            cycle=animation.length/animation.fps
            if animation.indexes:
                cycle=max(cycle,len(animation.indexes)*animation.data['subperiod']/1600.)
            # Respeita a passagem do efeito curto e reduz a frequência de
            # reprogramação se o serviço estiver demorando para liberá-lo.
            self.window=min(2.4,max(1.,cycle,latency*1.35))

