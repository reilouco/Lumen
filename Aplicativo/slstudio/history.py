"""Últimos instantes observados pelo Lumen. Não lê sensores ou portas por conta própria."""
from __future__ import annotations

from collections import deque
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
import threading
import time
from typing import NamedTuple

from slguard.telemetry import MAX_READ

PATH=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'ultimas-leituras.json'
SPAN=120
LIMIT=82
PERIOD=12
SIZE=16384
SOURCES=('Indisponível','L-Connect','4+2 · serviço','4+2 · rádio','4+2 · sem rádio',
         'Núcleo SL','Núcleo · sensor em espera','Núcleo · perda de rádio','Núcleo · alerta térmico',
         'Núcleo · sem confirmação','Núcleo · dados ausentes','Núcleo · LCD em espera','Núcleo · pausa de proteção')
_PHASE_SOURCE={3:5,4:6,5:7,6:8,7:9,14:12}

class Point(NamedTuple):
    at:int                    # ms UTC da consulta, não da última mensagem do rádio
    source:int
    temp:float|None
    rpm:int|None
    target:int|None           # 255 = 100%. Nunca arredondar 254 para 100%.
    echo:int|None
    gap:bool

def _valid(n,top):
    return n is None or (type(n) is int and 0<=n<=top)

def _temp(n):
    return round(n,1) if type(n) in (float,int) and 5<=n<=115 else None

def _decode(raw):
    if type(raw) is not list or len(raw)>LIMIT:raise ValueError()
    items=[]
    for row in raw:
        if type(row) is not list or len(row)!=7:raise ValueError()
        p=Point(*row)
        if not (type(p.at) is int and 946684800000<=p.at<4102444800000 and
                type(p.source) is int and 0<=p.source<len(SOURCES) and
                (p.temp is None or _temp(p.temp) is not None) and
                _valid(p.rpm,3000) and _valid(p.target,255) and _valid(p.echo,255)
                and type(p.gap) is bool and
                (p.source in (1,5,11) or (p.target is None and p.echo is None)) and
                (p.source not in (0,4,6,7,8,9,10,12) or p.rpm is None) and
                (p.source!=0 or p.temp is None) and
                (p.source<6 or p.gap) and
                (not items or items[-1].at<p.at<=items[0].at+SPAN*1000)):
            raise ValueError()
        items.append(p)
    return tuple(items)

def _nucleus(output,wall):
    # Apenas a sessão real do serviço. Não registrar simulações ou ensaios.
    if getattr(output,'verb',None)!='servico' or not getattr(output,'session_pid',None):return None
    r=getattr(output,'latest',None)
    if r is None or r.mode!=0:return Point(wall,10,None,None,None,None,True)
    watch=getattr(r,'watch',None)
    cpu=_temp(watch.cpu) if watch is not None else None
    if not 0<=r.age<=1.2:
        # Só a temperatura tem referência de tempo independente. Manter a lacuna
        # de telemetria, mesmo quando o Ryzen continua publicando normalmente.
        return Point(wall,7 if r.phase==5 and cpu is not None else 10,cpu,None,None,None,True)
    source=_PHASE_SOURCE.get(r.phase,10)
    if source!=5 or not r.ready or r.cause:
        # Não repetir a última rotação durante uma lacuna de telemetria.
        temp=cpu if watch is not None else _temp(r.temp/100) if source==8 else None
        return Point(wall,source if source!=5 else 9,temp,None,None,None,True)
    waiting=getattr(getattr(output,'screen',None),'status','')=='LCD em espera'
    # aim inclui uma eventual rampa acima do mínimo calculado.
    target=(r.aim or r.requested) if r.relay else None
    echo=r.pwm if r.relay and 0<r.pwm<=255 else None
    temp=cpu if watch is not None else _temp(r.temp/100)
    return Point(wall,11 if waiting else 5,temp,r.rpm,target,echo,
                 waiting or echo is None or target is None or temp is None)

def capture(state,output,now,wall,local_temp=None):
    """Só lê objetos publicados. Nenhum contato novo com L-Connect, firmware ou USB."""
    if output.mode==2:return _nucleus(output,wall)
    age=now-state.updated
    if state.board=='consultando':return None
    missing=Point(wall,0,None,None,None,None,True)
    if not 0<=age<MAX_READ:return missing
    at=wall-round(age*1000)
    if state.board=='4+2 validado' and state.services is False:
        temp=_temp(local_temp)
        if output.mode==1 and output.busy():
            wire=output.state
            if (wire.direct_key and not wire.thermal and state.devices[:2]==(1,1) and
                    0<=now-wire.stamp<=1.25 and type(wire.rpm) is int and 0<=wire.rpm<=3000):
                return Point(wall,3,temp,wire.rpm,None,None,False)
        return Point(wall,4,temp,None,None,None,True)
    if (state.board not in ('2 fios','4+2 validado') or state.services is not True
            or state.devices[:2]!=(1,1)):return missing
    fb=state.feedback
    if fb and fb.stale:return missing
    temp=_temp(state.vals.temp)
    rpm=state.vals.rpm
    if type(rpm) is not int or not 0<=rpm<3000:rpm=None
    source=1 if state.board=='2 fios' else 2
    pwm=source==1 and fb and not fb.sync_unknown
    requested,reported=(fb.requested,fb.reported) if pwm else (None,None)
    gap=bool(state.warning or temp is None or rpm is None or
             (source==1 and (not pwm or reported is None or requested is None)))
    return Point(at,source,temp,rpm,requested,reported,gap)

def percent(duty):
    if duty is None:return '—'
    return '100%' if duty==255 else f'{min(99,round(100*duty/255))}%'

def local_time(p,day=False):
    return datetime.fromtimestamp(p.at/1000).strftime('%d/%m  %H:%M:%S' if day else '%H:%M:%S')

class History:
    """Uma amostra por publicação do observador. Até dois minutos por sessão.

    Uma saída normal descarta os dados atuais. Se não houver a marca de fim,
    guarda a última janela interrompida. Isso também pode ocorrer se o usuário
    encerrar o processo. A ausência da marca não diagnostica uma pane.
    """
    def __init__(self,path=None):
        self.path=path
        self.lock=threading.Lock()
        self.revision=0
        self.current=deque(maxlen=LIMIT)
        self.previous=()
        self.enabled=True
        self.error=''
        self.closed=False
        self.saved=None
        if path is not None and path.exists():
            try:
                if path.is_symlink() or path.stat().st_size>SIZE:raise ValueError()
                with path.open('rb') as f:raw=f.read(SIZE+1)
                if len(raw)>SIZE:raise ValueError()
                data=json.loads(raw)
                if (type(data) is not dict or set(data)!={'version','enabled','current','previous'} or
                        data['version']!=1 or type(data['enabled']) is not bool):raise ValueError()
                recent,prior=_decode(data['current']),_decode(data['previous'])
                self.enabled=data['enabled']
                if self.enabled:self.previous=recent or prior
            except (OSError,ValueError,TypeError,OverflowError,RecursionError):
                self.enabled=False
                self.error='Arquivo de histórico indisponível. A leitura ao vivo continua.'
    def _save(self):
        if self.path is None:return
        payload=json.dumps(dict(version=1,enabled=self.enabled,current=list(self.current),
                                previous=self.previous),allow_nan=False,separators=(',',':')).encode('ascii')
        if len(payload)>SIZE:raise ValueError()
        folder=self.path.parent
        folder.mkdir(parents=True,exist_ok=True)
        if self.path.is_symlink() or folder.is_symlink() or folder.is_junction():raise OSError()
        # O observador grava em segundo plano. Persistir o temporário antes da
        # troca para reduzir a janela de perda numa interrupção do Windows.
        with tempfile.NamedTemporaryFile(dir=folder,prefix='leituras-',suffix='.tmp',delete=False) as f:
            tmp=Path(f.name)
            try:
                if f.write(payload)!=len(payload):raise OSError('Histórico incompleto.')
                f.flush();os.fsync(f.fileno())
            except OSError:
                f.close()
                tmp.unlink(missing_ok=True)
                raise
        try:tmp.replace(self.path)
        finally:tmp.unlink(missing_ok=True)
    def _commit(self,now):
        try:
            self._save()
            self.error=''
            self.saved=now
        except (OSError,ValueError,TypeError):
            self.error='Não foi possível salvar. O histórico atual fica só na memória.'
            self.saved=now
    def add(self,p,now):
        if self.closed or not self.enabled or p is None:return
        with self.lock:
            if self.closed or not self.enabled:return
            if self.current and p.at==self.current[-1].at:return
            if self.current and p.at<self.current[-1].at:self.current.clear()
            while self.current and p.at-self.current[0].at>SPAN*1000:self.current.popleft()
            last=self.current[-1] if self.current else None
            self.current.append(p)
            self.revision+=1
            incident=(not last or (p.gap and (not last.gap or p.source!=last.source)) or
                      (p.echo==255 and last.echo!=255) or (p.rpm==0 and last.rpm!=0))
            if self.saved is None or now-self.saved>=PERIOD or (
                    incident and not self.error and now-self.saved>=2.):
                self._commit(now)
    def snapshot(self):
        with self.lock:return self.enabled,tuple(self.current),self.previous,self.error
    def enable(self,enabled):
        with self.lock:
            if self.closed or type(enabled) is not bool:return False
            self.revision+=1
            before=(self.enabled,self.current,self.previous)
            self.enabled=enabled
            self.current=deque(maxlen=LIMIT)
            self.previous=()
            try:self._save()
            except (OSError,ValueError,TypeError):
                self.enabled,self.current,self.previous=before
                self.error='Falha ao alterar o histórico. A opção anterior foi mantida.'
                return False
            self.error=''
            self.saved=None
            return True
    def close(self):
        with self.lock:
            if self.closed:return
            self.closed=True
            if self.enabled and self.current:
                self.current.clear()
                self._commit(time.monotonic())
