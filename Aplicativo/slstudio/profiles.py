"""Observação compartilhada da API local e fila de seleção por GUID."""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from .readers import Loopback
from slguard.local import unique_keys
import json
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit
from uuid import UUID

PORT_FILE=Path(os.environ['PROGRAMDATA'])/'Artemis'/'webserver.txt'

@dataclass(frozen=True)
class Profile:
    id:str
    name:str
    category:str
    active:bool
    rank:tuple
    category_id:str=''
    suspended:bool=False
    category_suspended:bool=False
    missing:bool=False
    @property
    def label(self):
        return f'{self.name}   /   {self.category}'

@dataclass(frozen=True)
class Profiles:
    items:tuple=()
    valid:bool=False
    def owner(self,links):
        """Primeira regra ativa na prioridade do Artemis. Sobreposições sem regra passam."""
        if self.valid:
            return next((p for p in self.items if p.active and p.id in links),None)
    def first(self):
        if self.valid:return next((p for p in self.items if p.active),None)

class ProfileReader(Loopback):
    def __init__(self):
        super().__init__()
        self.raw=None
        self.items=()

    def read(self):
        with PORT_FILE.open('rb') as f:raw_url=f.read(1025)
        if len(raw_url)>1024:raise ValueError('Endereço do Artemis muito grande.')
        url=urlsplit(raw_url.decode('utf-8-sig').strip())
        raw=self.profiles(url)
        if raw!=self.raw:
            self.items=parse_profiles(raw)
            self.raw=raw
        return self.items


def read_profiles():
    with closing(ProfileReader()) as reader:return reader.read()


def parse_profiles(raw):
    entries=json.loads(raw,object_pairs_hook=unique_keys)
    if type(entries)!=list or len(entries)>2000:raise ValueError('Perfis inválidos.')
    result={}
    for entry in entries:
        cat=entry['Category']
        pid=str(UUID(entry['Id']))
        if pid in result or type(entry['IsActive'])!=bool:raise ValueError('Perfil ambíguo.')
        result[pid]=Profile(pid,str(entry['Name'])[:110],str(cat['Name'])[:80],
            entry['IsActive'] and not any((entry.get('IsSuspended'),entry.get('IsMissingModule'),cat.get('IsSuspended'))),
            (int(cat['Order']),int(entry['Order'])),str(UUID(cat['Id'])) if cat.get('Id') else '',
            bool(entry.get('IsSuspended')),bool(cat.get('IsSuspended')),bool(entry.get('IsMissingModule')))
    return tuple(sorted(result.values(),key=lambda x:x.rank))

class Watch:
    """Uma consulta por segundo em repouso. Reconfirma uma troca antes de aplicá-la."""
    def __init__(self,enabled=True):
        self.state=Profiles()
        self.stop=threading.Event()
        self._wake=threading.Event()
        self._selection=None
        self._worker=None
        if enabled:
            self._worker=threading.Thread(target=self._loop,daemon=True,name='SL · perfis ativos')
            self._worker.start()
    def close(self):
        self.stop.set()
        self._wake.set()
    def request(self,selection):
        if self.stop.is_set() or self._worker is None or self._selection is not None:return False
        self._selection=selection
        self._wake.set()
        return True
    def _loop(self):
        delay=1
        reader=None
        def close_reader():
            nonlocal reader
            if reader is not None:
                try:reader.close()
                except Exception:pass
                reader=None
        try:
            while not self.stop.is_set():
                self._wake.clear()
                job=self._selection
                try:
                    if reader is None:reader=ProfileReader()
                    if job:job.run(reader,self.stop)
                    items=reader.read()
                    changed=self.state.valid and self.state.items!=items
                    if changed or not self.state.valid:self.state=Profiles(items,True)
                    delay=.45 if changed else 1
                except Exception:
                    # Recriar também a conexão persistente se o Artemis reiniciar.
                    close_reader()
                    if self.state.valid:self.state=Profiles(self.state.items,False)
                    delay=min(20,delay*2)
                finally:
                    if job:
                        self._selection=None
                        job.done=True
                self._wake.wait(delay)
        finally:close_reader()

class Switch:
    """Uma seleção por mudança estável, mesmo que cada LED mude 60 vezes/s."""
    def __init__(self,delay=.65):
        self.delay=delay
        self.pending=self.current=None
        self.when=0
    def accept(self,key,now):
        if key is None:
            self.pending=None
            return False
        if key!=self.pending:
            self.pending=key
            self.when=now+self.delay
        if key!=self.current and now>=self.when:
            self.current=key
            return True
        return False

