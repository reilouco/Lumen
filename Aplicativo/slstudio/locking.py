"""Travas da sessão local do Lumen. Não carregam o programa da fan."""
from contextlib import contextmanager, ExitStack
import ctypes as C
from ctypes import wintypes as W
from slguard.windows import KERNEL, P, fn, close_file

@contextmanager
def singleton(name,why):
    create=fn(KERNEL,'CreateMutexW',P,P,W.BOOL,W.LPCWSTR)
    C.set_last_error(0)
    h=create(None,False,'Local\\'+name)
    if not h:raise C.WinError(C.get_last_error())
    try:
        if C.get_last_error()==183:raise RuntimeError(why)
        yield
    finally:close_file(h)

@contextmanager
def exclusive():
    with ExitStack() as stack:
        for i in (1,2):
            stack.enter_context(singleton(f'SL_LCD_Sync_Artemis_v{i}',f'Feche o SL LCD Sync {i} antes de iniciar.'))
        yield
