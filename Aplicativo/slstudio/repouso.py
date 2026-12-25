"""Agenda local da luz e do visor. Usa somente o tempo da última entrada da sessão."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
import math
from .rituais import DAYS
from .gatilhos import day_ok
from . import sinais

WHEN=('Após inatividade','No início da faixa','Ao bloquear o Windows','Ao desligar o monitor','Ao bloquear ou ficar inativo')
ACTIONS=('Apagar os LEDs e manter o LCD','Apagar os LEDs e o LCD','Apagar apenas o LCD')
IDLE=(WHEN[0],WHEN[4])
DEFAULTS=dict(quiet_on=False,quiet_start=23*60,quiet_end=8*60,quiet_days=DAYS[0],
              quiet_when=WHEN[0],quiet_mins=30,quiet_prior=False,quiet_action=ACTIONS[0],
              quiet_scene='',quiet_nap=True)
def validate(g):
    from .options import demand,number
    for k in ('quiet_start','quiet_end'):number(g[k],0,1439)
    number(g['quiet_mins'],1,1440)
    demand(g['quiet_days'] in DAYS and g['quiet_action'] in ACTIONS and g['quiet_when'] in WHEN,
           'Selecione os dias, a condição e o que apagar.')
    span=(g['quiet_end']-g['quiet_start'])%1440
    demand(span or not g['quiet_on'],'Use horários diferentes para o início e o fim.')
    if g['quiet_on'] and g['quiet_when'] in IDLE and not g['quiet_prior']:
        demand(g['quiet_mins']<span,'O tempo sem uso deve ser menor que a faixa. Você também pode contar a inatividade anterior.')

@dataclass(frozen=True)
class State:
    inside:bool=False
    leds:bool=False
    lcd:bool=False
    wait:int=0
    event:bool=False
    @property
    def active(self):return self.leds or self.lcd

OFF=State()
def elapsed(g,local):
    minutes=(local.hour*60+local.minute-g['quiet_start'])%1440
    if minutes>=(g['quiet_end']-g['quiet_start'])%1440:return -1
    # No trecho depois da meia-noite vale o dia em que a faixa começou.
    day=(local.weekday()-(local.hour*60+local.minute<g['quiet_start']))%7
    if not day_ok(g['quiet_days'],day):return -1
    return minutes*60+local.second+local.microsecond*.000001

def decide(g,local,idle=0.,locked=False,dark=False):
    if not g['quiet_on']:return OFF
    age=elapsed(g,local)
    if age<0:return OFF
    when=g['quiet_when']
    wait=0
    if when in IDLE:
        used=max(0.,idle) if math.isfinite(idle) else 0.
        if not g['quiet_prior']:used=min(used,age)
        wait=max(0,math.ceil(g['quiet_mins']*60-used))
        trigger=wait==0 or (when==WHEN[4] and locked)
    else:
        trigger=when==WHEN[1] or (when==WHEN[2] and locked) or (when==WHEN[3] and dark)
    if not trigger:return State(inside=True,wait=wait)
    return State(True,g['quiet_action']!=ACTIONS[2],g['quiet_action']!=ACTIONS[0])

def overlay(prev,g,now,enabled):
    """Não gravar vínculos. Uma identidade estável durante todo o repouso."""
    card=g['quiet_scene'] if enabled else ''
    if not card:return None
    arg='sleep' if g['quiet_nap'] else ''
    if prev and prev.rule['scene']==card and prev.rule['arg']==arg:return prev
    from .gatilhos import Action
    from .rituais import seed
    return Action(seed(132,'manual','Repouso programado',scene=card,arg=arg,
                       effect='Sem efeito',seconds=0),now,0.)

class Schedule:
    """Roda no relógio existente do Lumen. Sem temporizador independente ou ganchos."""
    def __init__(self):
        self.state=OFF
        self.due=-1.;self.key=None
    def refresh(self,g,now,events,*,force=False,scheduled=False):
        locked=bool(events and events.locked);dark=bool(events and events.dark)
        key=id(g),locked,dark,scheduled
        if not force and key==self.key and now<self.due:return self.state
        self.key=key
        if not g['quiet_on']:
            self.state=State(event=True) if scheduled else OFF
            self.due=float('inf')
            return self.state
        local=datetime.now()
        age=elapsed(g,local)
        watch=age>=0 and not scheduled and g['quiet_when'] in IDLE
        if scheduled:
            # A saída da festa invalida a chave. Reavaliar a inatividade
            # corrente, inclusive quando a faixa cruza a meia-noite.
            self.state=State(inside=age>=0,event=True)
        else:
            self.state=decide(g,local,sinais.idle() if watch else 0.,locked,dark)
        # Reagir na próxima passagem ao receber entrada. Fora da faixa não
        # consultar a sessão. O Windows também avisa ao mudar a hora ou retomar.
        left=60-local.second-local.microsecond*.000001
        seconds=.13 if self.state.active else min(5.,self.state.wait or 30.)
        self.due=now+min(left,seconds if watch else 30.)
        return self.state
