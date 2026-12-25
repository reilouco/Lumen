"""Métricas de exibição da RX 6600 local. ADL2, apenas leitura e sem registros de log.

O contexto pertence à thread de observação. Não há assinatura de eventos nem
captura contínua no driver. A DLL do Windows só é carregada sob demanda.
"""
from __future__ import annotations

import ctypes as C
import time

# AMD Display Library v18.1, adl_structures.h e adl_defines.h.
# https://gpuopen-librariesandsdks.github.io/adl/structADLPMLogDataOutput.html
_EDGE = 8
_GFX = 19
_ASIC = 23
_HOT = 27
_I = C.c_int
_P = C.c_void_p
_Text = C.c_char * 256
_Alloc = C.WINFUNCTYPE(_P, _I)
EMPTY = (None, None)


class _Info(C.Structure):
    _fields_ = [('size', _I), ('index', _I), ('udid', _Text), ('bus', _I),
                ('device', _I), ('function', _I), ('vendor', _I), ('name', _Text),
                ('display', _Text), ('present', _I), ('exists', _I),
                ('path', _Text), ('ext', _Text), ('pnp', _Text), ('number', _I)]


class _Metrics(C.Structure):
    _fields_ = [('size', _I), ('sensors', (_I * 2) * 256)]


def values(data):
    """Descarta leituras ausentes. Zero de carga é válido, zero de temperatura não."""
    ok, edge = data.sensors[_EDGE]
    active, usage = data.sensors[_GFX]
    return (edge if ok == 1 and 1 <= edge <= 120 else None,
            usage if active == 1 and 0 <= usage <= 100 else None)


def adapter(cards):
    active = {(r.bus, r.device, r.function): r.index for r in cards
              if r.present == 1 and r.index >= 0 and
              r.name.strip().lower() == b'amd radeon rx 6600'}
    if len(active) != 1:
        raise OSError('Nenhuma RX 6600 ativa ou adaptadores ambíguos.')
    return next(iter(active.values()))


class RX6600:
    """Contexto local. O único método chamado em cada amostra é um getter."""
    def __init__(self):
        if C.sizeof(_P) != 8 or C.sizeof(_Info) != 1572 or C.sizeof(_Metrics) != 2052:
            raise OSError('Interface ADL incompatível.')
        self.lib = C.WinDLL('atiadlxx.dll', winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        alloc = C.WinDLL('ole32.dll', winmode=0x800).CoTaskMemAlloc
        alloc.argtypes = (C.c_size_t,)
        alloc.restype = _P
        self.allocate = _Alloc(alloc)
        self.ctx = _P()
        create = self._api('Main_Control_Create', _Alloc, _I, C.POINTER(_P))
        self._destroy = self._api('Main_Control_Destroy', _P)
        count = self._api('Adapter_NumberOfAdapters_Get', _P, C.POINTER(_I))
        info = self._api('Adapter_AdapterInfo_Get', _P, C.POINTER(_Info), _I)
        self._sample = self._api('New_QueryPMLogData_Get', _P, _I, C.POINTER(_Metrics))
        if create(self.allocate, 1, C.byref(self.ctx)) != 0 or not self.ctx.value:
            raise OSError('Leitura AMD indisponível.')
        try:
            n = _I()
            if count(self.ctx, C.byref(n)) != 0 or not 1 <= n.value <= 64:
                raise OSError('Inventário AMD indisponível.')
            devices = (_Info * n.value)()
            for row in devices:
                row.size = C.sizeof(_Info)
            if info(self.ctx, devices, C.sizeof(devices)) != 0:
                raise OSError('Adaptadores AMD indisponíveis.')
            self.index = adapter(devices)
        except BaseException:
            self.close()
            raise

    def _api(self, name, *args):
        f = getattr(self.lib, 'ADL2_' + name)
        f.argtypes = args
        f.restype = _I
        return f

    def read(self,details=False):
        data = _Metrics(C.sizeof(_Metrics))
        if not self.ctx.value or self._sample(self.ctx, self.index, C.byref(data)) != 0:
            raise OSError('A Radeon não respondeu.')
        self.details=(None,None,None)
        if details:
            hot_ok,hot=data.sensors[_HOT]
            power_ok,watts=data.sensors[_ASIC]
            vram=None
            try:
                # AMD ADL, uso de memória dedicada em MB, nunca orçamento de reserva.
                value=_I(-1)
                getter=self._api('Adapter_DedicatedVRAMUsage_Get',_P,_I,C.POINTER(_I))
                if getter(self.ctx,self.index,C.byref(value))==0 and 0<=value.value<=8192:vram=value.value
            except (OSError,ValueError,AttributeError,C.ArgumentError):pass
            self.details=(vram,hot if hot_ok==1 and 1<=hot<=150 else None,
                          watts if power_ok==1 and 0<=watts<=250 else None)
        return values(data)

    def close(self):
        if self.ctx.value:
            ctx, self.ctx = self.ctx, _P()
            self._destroy(ctx)


class Demand:
    """Reutiliza a observação do Lumen. Nenhum temporizador próprio."""
    def __init__(self, factory=RX6600, clock=time.monotonic):
        self.factory = factory
        self.clock = clock
        self.until = self.retry = 0.
        self.reader = None
        self.details=(None,None,None)
        self.extra_until=0.

    def request(self,extra=False):
        self.until = self.clock() + 2.8
        if extra:self.extra_until=self.until

    def close(self):
        if self.reader is not None:
            current, self.reader = self.reader, None
            try:
                current.close()
            except (OSError, ValueError):
                pass

    def sample(self, enabled):
        self.details=(None,None,None)
        now = self.clock()
        if not enabled or now >= self.until:
            self.close()
            return EMPTY
        if now < self.retry:
            return EMPTY
        try:
            if self.reader is None:
                self.reader = self.factory()
            detailed=now<self.extra_until
            data = self.reader.read(True) if detailed else self.reader.read()
            if data == EMPTY:
                raise OSError('Amostra de GPU vazia.')
            if 0 <= self.clock()-now <= 1.0:
                if detailed:self.details=getattr(self.reader,'details',(None,None,None))
                return data
        except (OSError, ValueError, AttributeError, C.ArgumentError):
            pass
        self.close()
        self.retry = self.clock() + 60.
        return EMPTY
