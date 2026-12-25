"""Prazos locais da saída visual. Sem consulta de carga, espera ativa ou mudança global."""
import ctypes
from contextlib import contextmanager

@contextmanager
def worker_priority():
    """Preferência leve só para o trabalhador de entrega. Retornar ao nível original na saída."""
    restore=None
    try:
        lib=ctypes.WinDLL('kernel32',use_last_error=True)
        lib.GetCurrentThread.restype=ctypes.c_void_p
        lib.GetCurrentThread.argtypes=()
        lib.GetThreadPriority.argtypes=(ctypes.c_void_p,)
        lib.SetThreadPriority.argtypes=(ctypes.c_void_p,ctypes.c_int)
        thread=lib.GetCurrentThread()
        if lib.GetThreadPriority(thread)==0 and lib.SetThreadPriority(thread,1):
            restore=lib.SetThreadPriority
    except (AttributeError,OSError):pass
    try:yield
    finally:
        if restore is not None:restore(thread,0)

def fill(window,before,after,slots):
    """Completar até três instantes entre duas cores recentes do mesmo LED, sem extrapolar."""
    if before is not None and before!=after and 1<slots<=4:
        colors=tuple(zip(before,after))
        for i in range(1,slots):
            k=slots-i
            window.append(bytes((a*k+b*i+slots//2)//slots for a,b in colors))
    elif before==after and 1<slots<=4:
        window.extend([after]*(slots-1))
    window.append(after)

def distribute(window,count):
    """Repartir os instantes já observados, mantendo os extremos e a ordem de cada canal."""
    data=tuple(window)
    if not 4<=len(data)<count<=8:raise ValueError('Janela de cor inválida.')
    span=count-1
    result=[data[0]]
    for i in range(1,span):
        j,t=divmod(i*(len(data)-1),span)
        if not t:result.append(data[j])
        else:
            s=span-t
            result.append(bytes((a*s+b*t+span//2)//span for a,b in zip(data[j],data[j+1])))
    result.append(data[-1])
    return b''.join(result)
