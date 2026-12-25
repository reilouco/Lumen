"""Custo do serviço sem administrador. Contadores públicos, lidos só com Diagnóstico visível.
https://learn.microsoft.com/windows/win32/api/pdh/nf-pdh-pdhaddenglishcounterw
https://learn.microsoft.com/windows/win32/api/pdh/nf-pdh-pdhgetrawcountervalue
"""
import ctypes as C,time,threading,os
from ctypes import wintypes as W
from contextlib import closing

P=C.c_void_p
D=W.DWORD
class Raw(C.Structure):
    _fields_=[('status',D),('time',W.FILETIME),('first',C.c_longlong),
              ('second',C.c_longlong),('count',D)]

class Counters:
    """Mesmo instantâneo para PID, criação, tempo CPU acumulado e conjunto de trabalho."""
    def __init__(self):
        dll=C.WinDLL('pdh.dll',winmode=0x800)
        def fn(name,*args):
            f=getattr(dll,name)
            f.argtypes=args;f.restype=W.LONG
            return f
        init=fn('PdhOpenQueryW',W.LPCWSTR,C.c_size_t,C.POINTER(P))
        add=fn('PdhAddEnglishCounterW',P,W.LPCWSTR,C.c_size_t,C.POINTER(P))
        self.collect=fn('PdhCollectQueryData',P)
        self.read=fn('PdhGetRawCounterValue',P,C.POINTER(D),C.POINTER(Raw))
        self.release=fn('PdhCloseQuery',P)
        self.handle=P()
        self.fields=[]
        if init(None,0,C.byref(self.handle)):raise OSError('Contadores do Windows indisponíveis.')
        try:
            for name in ('ID Process','Elapsed Time','% Processor Time','Working Set'):
                counter=P()
                if add(self.handle,'\\Process(NucleoSL)\\'+name,0,C.byref(counter)):
                    raise OSError('Métrica do serviço indisponível.')
                self.fields.append(counter)
        except BaseException:
            self.close()
            raise
    def close(self):
        if self.handle:
            self.release(self.handle)
            self.handle=None
    def snapshot(self,pid):
        if not self.handle or not pid or self.collect(self.handle):return
        values=[]
        for f in self.fields:
            data=Raw()
            if self.read(f,None,C.byref(data)) or data.status not in (0,1):return
            values.append(data.first)
        match,created,cpu,working=values
        if pid!=match or not created or cpu<0 or working<=0:return
        return created,cpu/10_000_000.,working/1048576.

class ServiceUsage:
    """A interface apenas sinaliza a próxima amostra. A consulta do Windows pode bloquear."""
    def __init__(self):
        self.closed=False
        self.job=None;self.pending=threading.Event()
        self.pid=None;self.latest=None;self.unavailable=None
    def close(self):
        self.closed=True
        self.pending.set()
    def fill(self,rows,pid,now):
        if self.closed or not pid or pid==self.unavailable:return
        for i,(name,used,ram) in enumerate(rows):
            if name!='Núcleo' or used is not None or ram is not None:continue
            self.pid=pid
            self.pending.set()
            if self.job is None:
                self.job=threading.Thread(target=self.worker,name='SL · custo do serviço',daemon=True)
                self.job.start()
            ready=self.latest
            if ready and ready[0]==pid and 0<=now-ready[1]<3.2:
                rows[i]=(name+' ¹',ready[2],ready[3])
            return
    def worker(self):
        previous=None;missing=0
        try:
            with closing(Counters()) as q:
                while self.pending.wait(4.):
                    self.pending.clear()
                    if self.closed:return
                    pid=self.pid
                    values=q.snapshot(pid)
                    now=time.monotonic()
                    if self.closed:return
                    if not values:
                        previous=self.latest=None
                        missing+=1
                        if missing>=3:
                            self.unavailable=pid
                            return
                        continue
                    missing=0
                    created,cpu,ram=values
                    used=None
                    if previous and previous[:2]==(pid,created):
                        delta=now-previous[2]
                        if .30<delta<=3.5 and cpu>=previous[3]:
                            used=(cpu-previous[3])*100/delta/(os.cpu_count() or 1)
                    self.latest=(pid,now,used,ram)
                    previous=(pid,created,now,cpu)
        except (OSError,AttributeError,ValueError):
            self.unavailable=self.pid
            self.latest=None
            return
        finally:
            # Ao minimizar, nenhuma consulta fica ativa. A próxima exibição pode recriá-la.
            if not self.closed:self.job=None
