"""Eventos da sessão. Sem ler o conteúdo das janelas ou instalar ganchos."""
import ctypes as C
from ctypes import wintypes as W
from .win_events import fn
from .rituais import SIGNAL
from slguard.windows import tick_ms,_Process
K=C.WinDLL('kernel32.dll',winmode=0x800,use_last_error=True)
U=C.WinDLL('user32.dll',winmode=0x800,use_last_error=True)
handle=W.HANDLE;dword=W.DWORD
class Input(C.Structure):
    _fields_=[('size',W.UINT),('stamp',dword)]
last=fn(U,'GetLastInputInfo',W.BOOL,C.POINTER(Input))
snapshot=fn(K,'CreateToolhelp32Snapshot',handle,dword,dword)
first=fn(K,'Process32FirstW',W.BOOL,handle,C.POINTER(_Process))
more=fn(K,'Process32NextW',W.BOOL,handle,C.POINTER(_Process))
close=fn(K,'CloseHandle',W.BOOL,handle)
create=fn(K,'CreateEventW',handle,C.c_void_p,W.BOOL,W.BOOL,W.LPCWSTR)
opening=fn(K,'OpenEventW',handle,dword,W.BOOL,W.LPCWSTR)
pulse=fn(K,'SetEvent',W.BOOL,handle)
waiting=fn(K,'WaitForSingleObject',dword,handle,dword)

def idle():
    v=Input(C.sizeof(Input),0)
    if not last(C.byref(v)):return 0.
    age=(tick_ms()-v.stamp)&0xffffffff
    return age/1000 if age<0xffff0000 else 0.

def running(names):
    """Um inventário compartilhado. Guardar somente os nomes pedidos."""
    if not names:return frozenset()
    h=snapshot(2,0)
    if not h or h==handle(-1).value:return None
    try:
        p=_Process()
        p.size=C.sizeof(p)
        if not first(h,C.byref(p)):return None
        found=set()
        while True:
            k=p.exe.casefold()
            if k in names:found.add(k)
            if len(found)==len(names):break
            if not more(h,C.byref(p)):
                if C.get_last_error()!=18:return None
                break
        return frozenset(found)
    finally:close(h)

def channel(key):
    if not SIGNAL.fullmatch(key):raise ValueError('Nome de sinal inválido.')
    return 'Local\\SLStudio.Evento.'+key.casefold()

def send(key):
    h=opening(2,False,channel(key))
    if not h:return False
    try:return bool(pulse(h))
    finally:close(h)

class Signals:
    def __init__(self):self.handlers={}
    def configure(self,names):
        for k in tuple(self.handlers):
            if k not in names:close(self.handlers.pop(k))
        for k in names:
            if k in self.handlers:continue
            h=create(None,False,False,channel(k))
            if h:self.handlers[k]=h
    def read(self):
        return frozenset(k for k,h in self.handlers.items() if waiting(h,0)==0)
    def close(self):self.configure(set())
