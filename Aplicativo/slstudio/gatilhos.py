"""Motor de bordas e condições. Puro para permitir simular as regras sem tocar no PC."""
from __future__ import annotations
from dataclasses import dataclass,field
from datetime import datetime,date
from collections import deque
from .rituais import DAYS,POLICIES,SENSORS,PERSIST,SPOTIFY
from .spotify import Track
from . import arquivo as ar

DATED=('date','birthday','year','christmas','time')
SCHEDULED=DATED+('window',)
class Calendar:
    """Um dia por regra de calendário para não repetir a festa após reiniciar."""
    def __init__(self,root):
        self.path=root/'dias-de-eventos.json' if root else None
        self.stamps={}
        self.error=''
        if self.path:
            try:
                if self.path.resolve()!=self.path or self.path.is_symlink():raise ValueError()
                data=ar.auxiliary(self.path.parent,ar.DAYS)
                self.stamps={k:date.fromisoformat(v) for k,v in data.items()
                             if isinstance(k,str) and len(k)==32 and isinstance(v,str)}
            except Exception:
                self.error='Não foi possível ler a data do último evento.'
    def mark(self,keys,changes):
        if not changes:return
        self.stamps.update(changes)
        if not self.path:return
        try:
            if self.path.resolve()!=self.path or self.path.is_symlink():raise ValueError()
            self.stamps={k:v for k,v in self.stamps.items() if k in keys}
            ar.save_aux(self.path.parent,ar.DAYS,{k:v.isoformat() for k,v in self.stamps.items()})
            self.error=''
        except Exception:self.error='Não foi possível salvar a data do último evento.'

@dataclass(frozen=True)
class Moment:
    now:float
    local:datetime
    playing:bool=False   # aplicativo em tela cheia
    profiles:frozenset|None=None
    exe:str=''
    running:frozenset|None=None
    idle:float=0.
    song:Track=Track()
    values:dict=field(default_factory=dict)
    pulses:frozenset=frozenset()
    signals:frozenset=frozenset()
    quiet:bool=False
    def in_scope(self,r):
        return ((not r['require'] or self.profiles and r['require'] in self.profiles)
            and (r['scope']==POLICIES[0] or (r['scope']==POLICIES[2])==self.playing))

@dataclass(frozen=True)
class Action:
    rule:dict
    start:float
    end:float
    demo:bool=False
    @property
    def key(self):return self.rule['id'],self.start,self.demo
    def alive(self,now):return not self.end or now<self.end
    def seconds(self):return self.end-self.start if self.end else 0.

def day_ok(key,weekday):
    day=DAYS.index(key)
    return day==0 or (day==1 and weekday<5) or (day==2 and weekday>=5) or day-3==weekday

def in_window(start,end,minute):
    return (minute-start)%1440<(end-start)%1440

def match(r,m,prev,was=False):
    """Sinais pontuais são bordas. Falta de dados não é encerramento."""
    k=r['when'];arg=r['arg'];local=m.local
    if k=='manual':return r['id'] in m.pulses
    if k in ('start','bye','resume','level','medal','rare'):return k in m.pulses
    if k=='signal':return arg.casefold() in m.signals
    if k=='game':return m.playing
    if k=='endgame':return bool(prev and prev.playing and not m.playing)
    if k=='idle':return m.idle>=60*r['value'] and not m.playing and not m.song.playing
    if k=='return':return bool(prev and prev.idle>=60*r['value'] and m.idle<2)
    if k=='focus':return m.exe==arg
    if k=='blur':return bool(prev and prev.exe==arg and m.exe and m.exe!=arg)
    if k=='profile':return bool(m.profiles and arg in m.profiles)
    if k=='leave':return bool(prev and prev.profiles and arg in prev.profiles and m.profiles is not None and arg not in m.profiles)
    if k=='running':return bool(m.running and arg in m.running)
    if k=='quit':return bool(prev and prev.running and arg in prev.running and m.running is not None and arg not in m.running)
    if k in ('time','window'):
        minute=local.hour*60+local.minute
        day=local.weekday()
        if k=='window':
            if not in_window(r['minute'],r['end'],minute):return False
            if minute<r['minute']:day=(day-1)%7
            return day_ok(r['days'],day)
        return minute==r['minute'] and day_ok(r['days'],day)
    if k in ('birthday','date','year','christmas'):
        expected={'christmas':'25/12','year':'01/01'}.get(k,arg)
        return local.strftime('%d/%m')==expected
    if k in SENSORS:
        reading=m.values.get(k)
        return reading is not None and reading>=r['value']-(2 if was and r['value']>2 else 0)
    if k in SPOTIFY:
        s=m.song;old=prev.song if prev else Track()
        if k=='play':return s.playing
        if k=='song':return bool(s.playing and s.title and (not old.playing or old.id!=s.id))
        if k=='pause':return old.playing and s.state==1
        if not (old.playing and s.playing):return False
        if k=='volume':return min(old.volume,s.volume)>=0 and old.volume!=s.volume
        if k=='device':return bool(old.device and s.device and old.device!=s.device)
    return False

class Engine:
    def __init__(self,root=None):
        self.rules=()
        self.prev=self.current=self.demo=self.screen=None
        self.since={};self.seen=set();self.active={};self.next={}
        self.calendar=Calendar(root)
        self.dated=set()
        self.log=deque(maxlen=16)
    def configure(self,cfg):
        choices=tuple(r for r in cfg['rules'] if r['enabled']) if cfg['enabled'] else ()
        original={r['id']:r for r in self.rules}
        keep={r['id'] for r in choices if original.get(r['id'])==r}
        self.dated={v['id'] for v in cfg['rules'] if v['when'] in DATED}
        for d in (self.since,self.active,self.next):
            for key in tuple(d):
                if key not in keep:d.pop(key,None)
        self.seen.intersection_update(keep)
        self.rules=choices
        if self.demo and not cfg['enabled']:self.demo=None
    def try_rule(self,rule,now,seconds=7):
        self.demo=Action(rule,now,now+min(15,max(2,seconds)),True)
    def clear(self):
        self.active.clear();self.demo=self.current=self.screen=None
    def decide(self,m,*,scheduled_only=False):
        now=m.now;prev=self.prev
        picks=[];dates={}
        if m.quiet:self.clear()
        elif scheduled_only:
            # Com "Manter" e a sessão bloqueada, só o calendário continua.
            self.demo=None
            self.active={key:a for key,a in self.active.items() if a.rule['when'] in SCHEDULED}
        if self.demo and not self.demo.alive(now):self.demo=None
        for index,r in enumerate(self.rules):
            key=r['id'];k=r['when']
            sustained=k in PERSIST
            allowed=bool(m.in_scope(r))
            was=key in self.since
            yes=bool(match(r,m,prev,was))
            # Uma regra contínua pode iniciar ao entrar no escopo. Um evento
            # pontual suprimido no jogo nunca dispara com atraso ao sair dele.
            condition=yes and (allowed or not sustained)
            if not condition:
                self.seen.discard(key)
                self.since.pop(key,None)
            else:self.since.setdefault(key,now)
            if key in self.active and (not self.active[key].alive(now) or not allowed or
                                       (r['seconds']==0 and not yes)):
                self.active.pop(key,None)
            edge=not sustained and k not in DATED
            ready=condition and (key not in self.seen or edge) and now-self.since[key]>=r['delay']
            if m.quiet or (scheduled_only and k not in SCHEDULED):
                if ready and edge:self.seen.add(key)
                if not edge:self.seen.discard(key)
                continue
            if ready:
                stamp=None
                if k in DATED:
                    stamp=m.local.date()
                    if self.calendar.stamps.get(key)==stamp:ready=False
                if not allowed or now<self.next.get(key,0) or not ready:
                    if edge or not ready:self.seen.add(key)
                else:
                    self.seen.add(key)
                    if stamp:dates[key]=stamp
                    end=now+r['seconds'] if r['seconds'] else 0.
                    old=self.active.get(key)
                    start=old.start if old and k=='volume' else now
                    self.active[key]=Action(r,start,end)
                    self.next[key]=now+r['cooldown']
            if key in self.active:
                picks.append((r['priority'],-index,self.active[key]))
        self.calendar.mark(self.dated,dates)
        self.prev=m
        best=self.demo or (max(picks,key=lambda row:row[:2])[2] if picks else None)
        # "Manter a cena" em uma regra de luz preserva inclusive o evento de
        # LCD que já estava ativo. Sua duração original continua valendo.
        self.screen=best if best and best.rule['scene'] else max(
            (row for row in picks if row[2].rule['scene']),key=lambda row:row[:2],default=(0,0,None))[2]
        if best and (not self.current or self.current.key!=best.key):
            self.log.appendleft((m.local.strftime('%H:%M:%S'),best.rule['name'],best.demo))
        self.current=best
        return best
