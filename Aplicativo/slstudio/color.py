"""Projeção de LEDs. RGB do Artemis permanece byte a byte com os ajustes padrão."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite
from functools import lru_cache
from .geometry import ORDER, SECTION_COUNTS
INNER=tuple(i for i,(_,inside,_,_) in enumerate(ORDER) if inside)
OUTER=tuple(i for i,(_,inside,_,_) in enumerate(ORDER) if not inside)
ZONES=(INNER,OUTER)
# O controle do fabricante aceita duas cores. Projetamos pares no espaço
# do layout, sem alterar a sequência física usada no modo de 40 LEDs.
SIDES=tuple(tuple(i for i,(s,_,_,_) in enumerate(ORDER) if s==sign) for sign in (-1,1))
HALVES=tuple(tuple(i for i,(_,_,j,n) in enumerate(ORDER) if (j>=n//2)==lower) for lower in (False,True))
BANKS=(ZONES,SIDES,HALVES)
SAMPLINGS=('Zonas físicas  ·  interna e externa','Esquerda → interna  /  direita → externa',
           'Cima → interna  /  baixo → externa')
def rgb(p):
    if len(p)!=3 or any(type(c)!=int or not 0<=c<256 for c in p):raise ValueError('Cor fora da faixa RGB.')
    return tuple(p)
def verify(colors):
    if not isinstance(colors,(list,tuple)) or len(colors)!=40:raise ValueError('São necessários 40 pontos da SL.')
    return tuple(rgb(v) for v in colors)
def css(c):return '#%02x%02x%02x'%tuple(c)
def spread(pair):
    return tuple(pair[int(not inner)] for s,inner,p,n in ORDER)
def _linear(x):return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def _srgb(x):return x*12.92 if x<=.0031308 else (1.055*(x**(1/2.4))-.055)
LUT=tuple(_linear(i/255.) for i in range(256))
def average(colors,light=False):
    if not colors:raise ValueError('Grupo de LEDs vazio.')
    if light:return tuple(round(255*_srgb(sum(LUT[x] for x in channel)/len(channel))) for channel in zip(*colors))
    return tuple(round(sum(channel)/len(channel)) for channel in zip(*colors))
def zones(colors,light=False):
    px=verify(colors)
    return tuple(average(tuple(px[i] for i in bank),light) for bank in ZONES)
def distance(a,b):
    return max(abs(c-d) for u,v in zip(a,b,strict=True) for c,d in zip(u,v,strict=True))
@lru_cache(maxsize=64)
def index_map(swap=False,flip=False,opposite=False,outer_xor=0):
    # A faixa externa pode ter lado ou sentido elétrico diferentes da interna.
    # O valor zero preserva o mapa de três opções das instalações anteriores.
    if type(outer_xor) is not int or outer_xor not in range(8):raise ValueError('Orientação externa inválida.')
    base=int(swap) | (int(flip)<<1) | (int(opposite)<<2)
    result=[]
    for sign,inner,p,n in ORDER:
        code=base if inner else base^outer_xor
        right=(sign==1)
        reverse=bool(code&2)!=(right and bool(code&4))
        result.append(20*int(right!=bool(code&1))+(0 if inner else 12)+(n-p-1 if reverse else p))
    return tuple(result)
@lru_cache(maxsize=6)
def calibration(level,gain,gamma):
    return tuple(round(255*(v/255.)**gamma*gain*level/10000.) for v in range(256))

@dataclass(frozen=True)
class Tune:
    level:int=100
    red:int=100
    green:int=100
    blue:int=100
    gamma:float=1.
    swap:bool=False
    flip:bool=False
    opposite:bool=False
    light:bool=False
    sampling:int=0
    direct_groups:int=40
    outer_xor:int=0
    def __post_init__(self):
        if any(type(x)!=int or not 0<=x<=100 for x in (self.level,self.red,self.green,self.blue)) or not isinstance(self.gamma,(int,float)) or not isfinite(self.gamma) or not .5<=self.gamma<=2.5:
            raise ValueError('Ajuste RGB inválido.')
        if any(type(x)!=bool for x in (self.swap,self.flip,self.opposite,self.light)):raise ValueError('Opção de mapeamento inválida.')
        if type(self.sampling)!=int or self.sampling not in range(len(BANKS)):raise ValueError('Divisão de cores inválida.')
        if type(self.direct_groups)!=int or self.direct_groups not in SECTION_COUNTS:raise ValueError('Divisão de fileiras inválida.')
        if type(self.outer_xor) is not int or self.outer_xor not in range(8):raise ValueError('Orientação externa inválida.')
    def pair(self,mapped,*,lit_only=False):
        px=verify(mapped)
        def shade(bank):
            values=tuple(px[i] for i in bank if not lit_only or any(px[i]))
            return average(values,self.light) if values else (0,0,0)
        return tuple(shade(bank) for bank in BANKS[self.sampling])
    def adjust_rgb(self,px):
        # A fita e os pentes recebem a mesma calibração, sem permutar seus endereços.
        if self.level==self.red==self.green==self.blue==100 and self.gamma==1.:return px
        r,g,b=(calibration(self.level,k,self.gamma) for k in (self.red,self.green,self.blue))
        return tuple((r[v[0]],g[v[1]],b[v[2]]) for v in px)
    def map(self,colors):
        px=verify(colors)
        if self.swap or self.flip or self.opposite or self.outer_xor:
            px=tuple(px[i] for i in index_map(self.swap,self.flip,self.opposite,self.outer_xor))
        return self.adjust_rgb(px)
