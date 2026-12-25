"""Métricas da apresentação dominante e avisos visuais. Só dados em memória."""
from __future__ import annotations
from collections import Counter,deque
from dataclasses import dataclass
from math import ceil,isfinite
from datetime import datetime
import time,os
from . import paleta

@dataclass(frozen=True)
class Sample:
    at:float=0.
    ms:float|None=None
    p99:float|None=None
    trace:tuple=()
    count:int=0
    elapsed:float=0.
    worst:float=0.

class FrameStats:
    def __init__(self):
        self.raw=deque()
        self.seen=0.
        self.chain=None
        self.n=0
        self.duration=self.worst=self.published=0.
        self.result=Sample()
    def push(self,chain,points):
        if not points:return self.result
        if self.chain!=chain or points[-1]-self.seen>1.5:
            self.raw.clear()
            self.chain=chain
            self.seen=0.
            self.result=Sample()
            self.published=0.
        tail=[]
        for t in reversed(points):
            if t<=self.seen:break
            tail.append(t)
        for t in reversed(tail):
            dt=t-self.seen
            if self.seen and .00025<=dt<=1.:
                ms=round(1000*dt,2)
                self.raw.append((t,ms))
                self.n+=1;self.duration+=dt;self.worst=max(self.worst,ms)
            self.seen=t
        while self.raw and (self.seen-self.raw[0][0]>30. or len(self.raw)>120000):self.raw.popleft()
        if self.raw and self.seen-self.published>=.25:
            self.published=self.seen
            vals=[v for _,v in self.raw]
            p99=sorted(vals)[ceil(len(vals)*.99)-1] if len(vals)>=100 else None
            self.result=Sample(self.seen,vals[-1],p99,tuple(vals[-84:]),self.n,self.duration,self.worst)
        return self.result

@dataclass(frozen=True)
class Report:
    seconds:int
    fps:float|None
    peak_cpu:float|None
    peak_gpu:float|None
    worst:float|None
    p99:float|None
    frames:int
    def text(self):
        def n(v,u):return '—' if v is None else str(round(v,1)).replace('.',',')+u
        m,s=divmod(self.seconds,60)
        return '\n'.join(('Lumen    •    Última sessão',f'Tempo em jogo    {m} min {s} s',
               'FPS médio    '+n(self.fps,' fps'),'Amostras de tempo de quadro    '+str(self.frames),
               'Quadro mais longo    '+n(self.worst,' ms'),'Maior P99 móvel    '+n(self.p99,' ms'),
               'Pico de CPU    '+n(self.peak_cpu,' °C'),'Pico de GPU    '+n(self.peak_gpu,' °C')))

class SessionSummary:
    def __init__(self):
        self.report=None
        self.clear()
    def clear(self):
        self.pid=0
        self.last=None
        self.duration=self.frame_time=self.gap=0.
        self.count=0
        self.stats=None
        self.cpu=self.gpu=self.p99=self.worst=None
        self.sample_time=0.
    def update(self,now,pid,v,stats=None,stream=None,grace=5.):
        result=None
        if self.pid and self.pid!=pid:
            if not self.gap:self.gap=now
            if pid or now-self.gap>=grace:
                if self.duration>=4:
                    self.report=result=Report(int(self.duration),self.count/self.frame_time if self.frame_time else None,
                            self.cpu,self.gpu,self.worst,self.p99,self.count)
                self.clear()
            else:self.last=None
        if not pid:return result
        self.gap=0.
        self.pid=pid
        if self.last is not None:self.duration+=max(0.,min(2.,now-self.last))
        self.last=now
        for key,x in [('cpu',v.temp),('gpu',v.gpu_temp)]:
            if x is not None and 0<x<151:setattr(self,key,max(getattr(self,key) or 0,x))
        if stats and stats.at>self.sample_time:
            self.sample_time=stats.at
            old=self.stats if self.stats and self.stats[0] is stream else None
            self.stats=(stream,stats.count,stats.elapsed)
            self.count+=max(0,stats.count-(old[1] if old else 0))
            self.frame_time+=max(0.,stats.elapsed-(old[2] if old else 0))
            if stats.worst:self.worst=max(self.worst or 0,stats.worst)
            if stats.p99:self.p99=max(self.p99 or 0,stats.p99)
        return result

class Alerts:
    def __init__(self):
        self.level=None
        self.since=0.
        self.sent=False
        self.next=0.
    def update(self,now,g,value):
        if not g['alerts']:
            self.level=None;return
        missing=value is None or not isfinite(value)
        exceeds=not missing and value>=g['threshold']
        kind='missing' if missing and g['missing'] else 'high' if exceeds else ''
        level=(kind,g['metric'],g['threshold'])
        if level!=self.level:
            self.level=level;self.since=now;self.sent=False
        if kind and not self.sent and now>=self.next and now-self.since>=g['hold']:
            self.sent=True;self.next=now+g['duration']+12.
            spec=paleta.FIELDS[g['metric']]
            return spec.label,('Sem leitura' if missing else str(round(value))+' '+spec.unit),g['duration']
