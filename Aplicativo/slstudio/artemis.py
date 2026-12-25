"""Leitura sem elevação. O plugin grava um único quadro RGB em memória da sessão."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as C
from ctypes import wintypes as W
import struct
import threading
import time
from slguard.windows import KERNEL, P, D, fn, PTR, checked, close_file, tick_ms, _Process

open_map = fn(KERNEL,'OpenFileMappingW',P,D,W.BOOL,W.LPCWSTR)
map_view = fn(KERNEL,'MapViewOfFile',P,P,D,D,D,C.c_size_t)
unmap_view = fn(KERNEL,'UnmapViewOfFile',W.BOOL,P)
SIZE=160
HEADER=struct.Struct('<4sIIIQII')
READ=4
from .geometry import ORDER, POINTS
BLACK=bytes(120)

def pids(name='artemis.ui.windows.exe'):
    return find_processes((name,))

def find_processes(names):
    """Um único inventário por decisão, sem reutilizar resultados antigos."""
    allowed=frozenset(n.casefold() for n in names)
    if not allowed:raise ValueError('Informe ao menos um processo para conferir.')
    snapshot = fn(KERNEL, 'CreateToolhelp32Snapshot', P, D, D)
    first = fn(KERNEL, 'Process32FirstW', W.BOOL, P, PTR(_Process))
    more = fn(KERNEL, 'Process32NextW', W.BOOL, P, PTR(_Process))
    h=snapshot(2,0)
    checked(h and h!=P(-1).value)
    found=[]
    try:
        ent=_Process()
        ent.size=C.sizeof(ent)
        checked(first(h,C.byref(ent)))
        while True:
            if ent.exe.casefold() in allowed:found.append(ent.pid)
            if not more(h,C.byref(ent)):
                if C.get_last_error()!=18:checked(False)
                break
        return found
    finally:close_file(h)

@dataclass(frozen=True)
class Frame:
    pid:int
    seq:int
    tick:int
    changed:int
    data:bytes

    @property
    def age(self):return tick_ms()-self.tick

    @property
    def pixels(self):
        return tuple(struct.iter_unpack('BBB', self.data))

    @property
    def distinct(self):
        return len(set(self.pixels))

def decode(blob,pid,now):
    if len(blob)!=SIZE:raise ValueError('Tamanho de quadro inválido.')
    magic,src,seq,n,ms,changes,reserved=HEADER.unpack_from(blob)
    if magic!=b'ASL1' or src!=pid or n!=40 or seq%2 or changes>40 or reserved!=0:
        raise ValueError('O quadro do Artemis está incompleto.')
    if ms==0 or not 0<=now-ms<=1500:raise ValueError('Artemis pausado ou sem quadros recentes.')
    return Frame(pid,seq,ms,changes,blob[32:152])

class View:
    """Mapeamento somente leitura durante a vida do compositor."""
    def __init__(self,pid):
        self.pid=pid
        self.handle=open_map(READ,False,'Local\\SLStudio.RGB40.v1.'+str(int(pid)))
        if not self.handle:
            if C.get_last_error()==2:raise ValueError('O plugin SL LCD 120 ainda não está ativo.')
            checked(self.handle)
        try:self.ptr=checked(map_view(self.handle,READ,0,0,SIZE))
        except BaseException:
            close_file(self.handle)
            raise
    def close(self):
        if self.handle:
            unmap_view(self.ptr)
            close_file(self.handle)
            self.handle=None
    def snapshot(self,last=None):
        p=self.ptr
        recent=last is not None and last.pid==self.pid and 0<=last.age<175
        tries=2 if recent else 5
        for attempt in range(tries):
            seq=C.c_uint32.from_address(p+8).value
            if seq%2==0:
                if last and last.pid==self.pid and last.seq==seq and 0<=last.age<350:return last
                blob=C.string_at(p,SIZE)
                if seq==C.c_uint32.from_address(p+8).value==HEADER.unpack_from(blob)[2]:
                    return decode(blob,self.pid,tick_ms())
            if not recent and attempt+1<tries:time.sleep(.001)
        # A escrita do compositor é transitória. Não invalidar o vínculo
        # nem prolongar a validade de um quadro cuja sequência não fechou.
        if recent and 0<=last.age<175:return last
        raise ValueError('Quadro em transição.')

def read(pid):
    view=View(pid)
    try:return view.snapshot()
    finally:view.close()

def current(stream):
    """Reusar a amostra da fan ou consultar a mesma memória durante pausa do rádio."""
    frame=stream.latest
    if (frame is None or frame.age>=550) and hasattr(stream,'status'):
        frame=stream.status()[0]
    return frame if frame and 0<=frame.age<1300 else None

class Stream:
    """Lê a versão atual sob demanda. Só a descoberta do Artemis usa um worker.

    A cadência vem do contador do plugin, não da quantidade de consultas.
    Depois que o mapa é aberto não há temporizador exclusivo de leitura.
    """
    def __init__(self):
        self.lock=threading.Lock()
        self.stop=threading.Event()
        self.discover=threading.Event()
        self.latest=self.base=self.view=None
        self.error='Procurando o Artemis…'
        self.fps=0.
        self.retry=0.
        self.failures=0
        self.thread=threading.Thread(target=self.worker,name='SL · vínculo com o Artemis',daemon=True)

    def start(self):
        self.thread.start()
        self.discover.set()
        return self

    def close(self):
        self.stop.set()
        self.discover.set()
        if self.thread.is_alive():self.thread.join(1.)
        with self.lock:
            self._detach('Leitura encerrada.')

    def _detach(self,message):
        if self.view:self.view.close()
        self.view=self.latest=self.base=None
        self.error=message
        self.fps=0.

    def _failed(self,exc):
        self._detach(str(exc))
        # Descoberta só se alguém pedir uma cor. Sem varrer processos na ausência
        # de consumidores, com intervalo crescente enquanto o Artemis estiver fora.
        self.retry=time.monotonic()+min(.8*2**self.failures,6.)
        self.failures=min(self.failures+1,3)

    def _record(self,f):
        base=self.base
        if not base or base.pid!=f.pid or f.tick<base.tick or f.tick-base.tick>5000:
            self.base=f
            self.fps=0.
        elif f.tick-base.tick>=700:
            self.fps=min(1000.,((f.seq-base.seq)&0xffffffff)*500/(f.tick-base.tick))
            self.base=f
        self.latest=f
        self.error=''
        self.failures=0

    def status(self):
        with self.lock:
            if self.view is not None:
                try:
                    f=self.view.snapshot(self.latest)
                    if f is not self.latest:self._record(f)
                except (OSError,ValueError) as exc:self._failed(exc)
            elif not self.stop.is_set() and time.monotonic()>=self.retry:
                self.discover.set()
            return self.latest,self.fps,self.error

    def worker(self):
        while self.discover.wait():
            if self.stop.is_set():return
            view=None
            try:
                ids=pids()
                if len(ids)!=1:raise ValueError('Abra uma única instância do Artemis 2.')
                view=View(ids[0])
                f=view.snapshot()
                with self.lock:
                    if self.stop.is_set():return
                    self.view=view
                    view=None
                    self._record(f)
            except (OSError,ValueError) as exc:
                with self.lock:self._failed(exc)
            finally:
                if view:view.close()
                with self.lock:
                    if not self.stop.is_set():self.discover.clear()
