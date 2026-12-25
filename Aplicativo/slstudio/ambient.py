"""Duas faixas derivadas do quadro RGB do Artemis. Sem capturar a tela outra vez."""
from __future__ import annotations

from .color import SIDES,HALVES,verify,average,rgb

TRAIL=105
CINEMA=106
MODES=(TRAIL,CINEMA)
BLACK=(0,0,0)
DISPLAY_PROFILE='7c6cffb8-9c2a-4c44-b06b-2514bf96fd6c'

# Mapa do gabinete no Artemis, visto pelo vidro. A SL fica em x=0..172,
# a fita em x=0..399, os pentes em x=180..199 e x=200..219.
# A ordem do SDK local é fita de 20 pontos, DRAM de 12, DRAM de 12.
CABINET_SIDES=((*range(50),*range(60,72)),(*range(50,60),*range(72,84)))
CABINET_HALVES=((*HALVES[0],*range(60,66),*range(72,78)),
                (*HALVES[1],*range(40,60),*range(66,72),*range(78,84)))

def companions(values):
    if len(values)!=44:raise ValueError('Mapa complementar incompleto.')
    return tuple(rgb(p) for p in values)



def gap(a,b):
    return max(abs(a[0]-b[0]),abs(a[1]-b[1]),abs(a[2]-b[2]))


def scale(c,k):
    return tuple(round(v*k) for v in c)


def _tone(group,linear):
    # Ignorar o preto no matiz, conservando sua contribuição para a luz total.
    # Um reflexo ou uma legenda de um ponto não deve ganhar a faixa inteira.
    lit=[p for p in group if max(p)>3]
    if not lit:return BLACK,None
    gain=(len(lit)/len(group))**.62
    mean=average(lit,linear)
    if len(lit)<4 or all(p==lit[0] for p in lit):
        return scale(mean,gain),None
    # Dois núcleos no máximo por região. Não inventar outra tonalidade
    # ao misturar extremos de uma divisão de cores ou uma cena de jogo.
    a=max(lit,key=lambda p:gap(p,mean))
    b=max(lit,key=lambda p:gap(p,a))
    if gap(a,b)<35:return scale(mean,gain),None
    for _ in range(2):
        left=[];right=[]
        for p in lit:
            (left if gap(p,a)<=gap(p,b) else right).append(p)
        if not left or not right:return scale(mean,gain),None
        a,b=average(left,linear),average(right,linear)
    if len(left)<len(right):a,b,left,right=b,a,right,left
    # Evitar que dois pontos de texto branco provoquem um clarão.
    # Na metade esquerda do gabinete há 62 endereços. Os dez da fita
    # precisam poder definir um destaque, sem dar esse peso a uma legenda.
    minimum=max(3,len(lit)//(7 if len(group)>40 else 5))
    accent=b if len(right)>=minimum and gap(a,b)>=35 else None
    if accent is None:
        return scale(a if len(right)<=2 else mean,gain),None
    return scale(a,gain),scale(accent,gain)


def _regions(px,banks):
    parts=tuple(tuple(px[i] for i in bank) for bank in banks)
    a,b=(average(group) for group in parts)
    return gap(a,b),parts


class ScreenPalette:
    """A direção só muda se o outro eixo separar melhor as cores."""
    def __init__(self):
        self.axis=None
        self.wide=False

    def choose(self,px,tune,extra=None):
        px=verify(px)
        if tune.sampling in (1,2):
            self.wide=False
            self.axis=tune.sampling-1
            groups=_regions(px,(SIDES,HALVES)[self.axis])[1]
        else:
            horizontal,vertical=_regions(px,SIDES),_regions(px,HALVES)
            local=max(horizontal[0],vertical[0])
            if extra is not None:
                full=px+tune.adjust_rgb(companions(extra))
                across,down=_regions(full,CABINET_SIDES),_regions(full,CABINET_HALVES)
                # O gabinete só substitui a amostra da fan se acrescentar
                # contraste. Evita ficar alternando entre leituras parecidas.
                score=max(across[0],down[0])
                self.wide=score>local+(5 if self.wide else 17)
                if self.wide:horizontal,vertical=across,down
            else:self.wide=False
            if self.axis is None:self.axis=int(vertical[0]>=horizontal[0])
            elif horizontal[0]>vertical[0]*1.18+11:self.axis=0
            elif vertical[0]>horizontal[0]*1.18+11:self.axis=1
            groups=(horizontal,vertical)[self.axis][1]
        (inner,a),(outer,b)=(_tone(group,tune.light) for group in groups)
        # Nos desenhos em quadrantes pode haver o mesmo tom dominante
        # nas duas metades. Guardar o contraste na segunda faixa.
        if gap(inner,outer)<24 and b is not None and gap(inner,b)>=35:
            outer,b=b,outer
        def rail(base,accent,other):
            if base==BLACK:return BLACK,BLACK
            if accent is not None and gap(accent,base)>=28:return accent,base
            if other!=BLACK and gap(base,other)>=28:return other,base
            # Se a cena for lisa, preserve a tonalidade e revele o ponto
            # por contraste, sem aumentar o brilho máximo configurado.
            return base,scale(base,.28 if extra is not None and not tune.sampling else .72)
        return (inner,outer),(*rail(inner,a,outer),*rail(outer,b,inner))

    def colors(self,style,px,tune,extra=None):
        base,trail=self.choose(px,tune,extra)
        if style==CINEMA:return base
        if style==TRAIL:return trail
        raise ValueError('Perfil de tela desconhecido.')


def check_tracks(frames,cmds):
    """Aceitar só se o efeito contém as duas cores calculadas em cada faixa."""
    if len(cmds)!=2 or [c['Scope'] for c in cmds]!=[1,0] or not 1<=len(frames)<=256:
        raise ValueError('Composição inesperada do Ambilight.')
    for cmd in cmds:
        track=(lambda f:f[:12]+f[20:32]) if cmd['Scope'] else (lambda f:f[12:20]+f[32:])
        actual={point for frame in frames for point in track(frame)}
        wanted={tuple((c[ch]*cmd['Brightness'])>>8 for ch in 'RGB') for c in cmd['Color'][:2]}
        if (not actual or any(min(gap(c,t) for t in actual)>2 for c in wanted)
                or any(min(gap(c,t) for t in wanted)>2 for c in actual)):
            raise ValueError('O L-Connect não confirmou as duas paletas. Escolha Ambilight · cinema.')

