"""Um único relógio de reprodução. A troca de perfil nunca consome tempo da fila."""
from __future__ import annotations

from dataclasses import dataclass
from slguard.protocol import require

LIMIT=150
MIN=3
MAX=86400

@dataclass(frozen=True)
class Slot:
    card:str
    seconds:int=30

def validate(slots,cycling,cards):
    require(type(cycling) is bool and type(slots) is tuple and len(slots)<=LIMIT,
            'Use até 150 itens na sequência.')
    require(slots or not cycling,'Adicione pelo menos um item antes de iniciar.')
    for item in slots:
        require(type(item) is Slot and type(item.card) is str and item.card in cards,
                'Item da sequência não encontrado.')
        require(type(item.seconds) is int and MIN<=item.seconds<=MAX,
                'Escolha de 3 a 86.400 segundos por item.')

def duration(seconds):
    m,s=divmod(max(0,int(seconds)),60)
    if m<60:return f'{m:02d}:{s:02d}'
    h,m=divmod(m,60)
    return f'{h:d}:{m:02d}:{s:02d}'

class Position:
    """Avança apenas durante a saída normal, inclusive com a janela na bandeja."""
    def __init__(self):
        self.items=()
        self.fixed=''
        self.index=0
        self.saved=0.
        self.since=None
        self.period=0

    @property
    def current(self):
        return self.items[self.index].card if self.items else self.fixed

    def elapsed(self,now):
        return self.saved+(max(0.,now-self.since) if self.since is not None else 0.)

    def remaining(self,now):
        if not self.items:return None
        return max(0.,self.items[self.index].seconds-self.elapsed(now))

    def configure(self,items,fixed,*,restart=False):
        if not restart and self.items==items and (items or self.fixed==fixed):return
        self.items=items
        self.fixed=fixed
        self.index=0
        self.saved=0.
        self.since=None
        self.period=sum(item.seconds for item in items)

    def advance(self,now,playing,step=0):
        before=self.index
        elapsed=self.elapsed(now)
        if self.items and step:
            self.index=(self.index+step)%len(self.items)
            elapsed=0.
        elif self.items and elapsed>=self.items[self.index].seconds:
            # Sair da suspensão do Windows não pode causar dezenas de trocas no LCD.
            elapsed%=self.period
            while elapsed>=self.items[self.index].seconds:
                elapsed-=self.items[self.index].seconds
                self.index=(self.index+1)%len(self.items)
        self.saved=elapsed
        self.since=now if playing else None
        return before!=self.index
