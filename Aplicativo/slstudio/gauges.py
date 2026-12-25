"""Estatísticas locais opcionais do mostrador. Não há thread, serviço ou consulta por quadro."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as C
from functools import lru_cache
import os,shutil,time
from pathlib import Path

U32=C.c_uint32
U64=C.c_uint64
class Perf(C.Structure):
    _fields_=[('size',U32)]+[(s,C.c_size_t) for s in
        'commit limit peak total available cache kernel paged nonpaged page'.split()]+[
        ('handles',U32),('processes',U32),('threads',U32)]

class NetRow(C.Structure):
    # NET_LUID, índice, GUID, dois textos UTF-16, dois endereços.
    _fields_=[('luid',U64),('index',U32),('guid',C.c_byte*16),
        ('names',C.c_uint16*514),('addr_size',U32),('addr',C.c_byte*64),
        ('mtu',U32),('type',U32),('ndis',U32*5),('flags',C.c_ubyte),
        ('status',U32),('admin',U32),('connect',U32),('netid',C.c_byte*16),
        ('mode',U32),('speeds',U64*2),('rx',U64),('incoming',U64*8),
        ('tx',U64),('outgoing',U64*8)]
class NetTable(C.Structure):
    _fields_=[('count',U32),('first',NetRow)]

@lru_cache(1)
def _apis():
    lib=C.WinDLL('iphlpapi.dll',winmode=0x800)
    get=lib.GetIfTable2
    get.argtypes=[C.POINTER(C.c_void_p)];get.restype=U32
    free=lib.FreeMibTable
    free.argtypes=[C.c_void_p];free.restype=None
    return get,free

def io_bytes():
    if (C.sizeof(NetRow),NetRow.rx.offset,NetRow.tx.offset,NetTable.first.offset)!=(1352,1208,1280,8):
        raise OSError('Estrutura de rede indisponível.')
    get,free=_apis()
    buf=C.c_void_p()
    if get(C.byref(buf)) or not buf.value:raise OSError('Contadores indisponíveis.')
    try:
        n=U32.from_address(buf.value).value
        if not 0<n<=4096:raise OSError('Tabela de rede inválida.')
        rows=(NetRow*n).from_address(buf.value+NetTable.first.offset)
        # Descarta loopback, filtros e túneis. Só os totais passam para o painel.
        return {r.index:(r.rx,r.tx) for r in rows if r.status==1 and r.flags&3==1 and r.type in (6,71)}
    finally:free(buf)

def perf():
    data=Perf();data.size=C.sizeof(data)
    if not C.windll.kernel32.K32GetPerformanceInfo(C.byref(data),data.size) or not data.page:
        raise OSError('Contadores indisponíveis.')
    total=data.total*data.page/2**30
    available=data.available*data.page/2**30
    if not 0<=available<=total:raise OSError('Memória inválida.')
    return total,available,data.processes

def uptime():
    f=C.windll.kernel32.GetTickCount64
    f.restype=U64
    return f()/1000
@dataclass(frozen=True)
class Stats:
    total:float|None=None
    available:float|None=None
    processes:int|None=None
    uptime:float|None=None
    disk_total:float|None=None
    free:float|None=None
    down:float|None=None
    up:float|None=None
    volume:str='C:'

class Gauges:
    def __init__(self):
        self.refresh=0.
        self.last=Stats()
        self.prev=None
        self.mode=None
    def read(self,mode,now):
        if mode not in ('mem','sys','disk','net'):return self.last
        if mode==self.mode and now<self.refresh:return self.last
        self.mode=mode
        self.refresh=now+(30. if mode=='disk' else 1.)
        try:
            if mode=='disk':
                drive=Path(os.environ.get('SystemRoot','C:/Windows')).drive
                vol=shutil.disk_usage(drive+'/')
                self.last=Stats(disk_total=vol.total/2**30,free=vol.free/2**30,volume=drive)
            elif mode=='net':
                data=io_bytes()
                prev=self.prev
                self.prev=now,data
                self.last=Stats()
                if prev and data and data.keys()==prev[1].keys() and .5<=now-prev[0]<=4:
                    delta=[sum(v[i]-prev[1][k][i] for k,v in data.items()) for i in (0,1)]
                    if all(v[i]>=prev[1][k][i] for k,v in data.items() for i in (0,1)):
                        scale=1/((now-prev[0])*1024**2)
                        self.last=Stats(down=delta[0]*scale,up=delta[1]*scale)
            else:
                self.last=Stats(*perf(),uptime())
        except (OSError,ValueError,AttributeError,C.ArgumentError,OverflowError):
            self.last=Stats()
            self.prev=None
        return self.last
