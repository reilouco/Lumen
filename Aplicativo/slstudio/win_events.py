"""Sinais da própria sessão na fila do Tk. Nenhum gancho de teclado.
https://learn.microsoft.com/windows/win32/power/power-setting-guids
https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-registerhotkey
"""
import ctypes as C,os,uuid,time
from ctypes import wintypes as W
from collections import deque
from . import game_fps

P=C.c_void_p
D=W.DWORD
L=C.c_ssize_t
U=C.c_size_t
I=C.c_int
USER=C.WinDLL('user32.dll',winmode=0x800,use_last_error=True)
KER=C.WinDLL('kernel32.dll',winmode=0x800)
WTS=C.WinDLL('wtsapi32.dll',winmode=0x800)
def fn(lib,key,ret,*args):
    f=getattr(lib,key)
    f.argtypes=args;f.restype=ret
    return f
PROC=C.WINFUNCTYPE(L,P,D,U,L)
WINCALL=C.WINFUNCTYPE(None,P,D,P,I,I,D,D)
class Class(C.Structure):
    _fields_=[('style',D),('callback',PROC),('extra',I),('extra2',I),('instance',P),('icon',P),
              ('cursor',P),('background',P),('menu',W.LPCWSTR),('name',W.LPCWSTR)]
default=fn(USER,'DefWindowProcW',L,P,D,U,L)
register=fn(USER,'RegisterClassW',W.ATOM,C.POINTER(Class))
unregister=fn(USER,'UnregisterClassW',I,W.LPCWSTR,P)
create=fn(USER,'CreateWindowExW',P,D,W.LPCWSTR,W.LPCWSTR,D,I,I,I,I,P,P,P,P)
destroy=fn(USER,'DestroyWindow',I,P)
connect=fn(USER,'RegisterPowerSettingNotification',P,P,P,D)
disconnect=fn(USER,'UnregisterPowerSettingNotification',I,P)
add=fn(WTS,'WTSRegisterSessionNotification',I,P,D)
remove=fn(WTS,'WTSUnRegisterSessionNotification',I,P)
hotkey=fn(USER,'RegisterHotKey',I,P,I,D,D)
release=fn(USER,'UnregisterHotKey',I,P,I)
hook=fn(USER,'SetWinEventHook',P,D,D,P,WINCALL,D,D,D)
unhook=fn(USER,'UnhookWinEvent',I,P)
module=fn(KER,'GetModuleHandleW',P,W.LPCWSTR)
opening=fn(KER,'OpenProcess',P,D,I,D)
query=fn(KER,'QueryFullProcessImageNameW',I,P,D,W.LPWSTR,C.POINTER(D))
close=fn(KER,'CloseHandle',I,P)
wait=fn(KER,'WaitForSingleObject',D,P,D)
GUID=uuid.UUID('2b84c20e-ad23-4ddf-93db-05ffbd7efca5').bytes_le
KEYS={'1':'quick0','2':'quick1','3':'quick2','0':'automatic','N':'forward','P':'back'}
def alive(process):
    if not process:return False
    h=opening(0x100000,False,process)
    if not h:return False
    try:return wait(h,0)==258
    finally:close(h)
def current():
    hwnd=game_fps.foreground()
    pid=D()
    if not hwnd or not game_fps.owner(hwnd,C.byref(pid)):return 0,''
    if pid.value==os.getpid():return pid.value,''
    p=opening(0x1000,False,pid)
    if not p:return pid.value,''
    try:
        cap=D(4096);v=C.create_unicode_buffer(cap.value)
        if query(p,0,v,C.byref(cap)) and hwnd==game_fps.foreground():
            return pid.value,os.path.basename(v.value).casefold()
        return 0,''
    finally:close(p)

class _Activity(C.Structure):
    _fields_=[('page',W.USHORT),('usage',W.USHORT),('flags',D),('target',P)]
_register_activity=fn(USER,'RegisterRawInputDevices',I,C.POINTER(_Activity),D,D)
class Events:
    _timing=False;_last_activity=0.
    def __init__(self):
        self.items=deque(maxlen=32)
        self.locked=self.dark=False
        self.dirty=True
        self.keymap={};self.macro_callback=None;self.stop_pulse=None
        self.conflicts=[]
        self.power=self.foreground=None
        self.session=False
        self.hwnd=None;self.registered=False
        self.instance=module(None)
        self.cls='SLStudio.'+str(uuid.uuid4())
        self.callback=PROC(self.handle)
        self.activity=WINCALL(self.mark)
        wc=Class(callback=self.callback,instance=self.instance,name=self.cls)
        self.registered=register(C.byref(wc))
        if not self.registered:raise OSError('A sessão do Windows não pôde ser observada.')
        try:
            self.hwnd=create(0x80,self.cls,'',0x80000000,0,0,0,0,None,None,self.instance,None)
            if not self.hwnd:raise OSError('Janela de eventos indisponível.')
            self.session=add(self.hwnd,0)
            self.power=connect(self.hwnd,C.c_char_p(GUID),0)
        except Exception:
            self.close()
            raise
    def mark(self,*_):self.dirty=True
    def configure(self,keys,apps):
        for i in self.keymap:release(self.hwnd,i)
        self.keymap.clear();self.conflicts.clear()
        if keys:
            for i,(name,code) in enumerate(KEYS.items(),0x341):
                if hotkey(self.hwnd,i,0x4003,ord(name)):self.keymap[i]=code
                else:self.conflicts.append(name)
        if not self.foreground and apps:
            self.foreground=hook(3,3,None,self.activity,0,0,0)
            self.dirty=True
        elif self.foreground and not apps:
            unhook(self.foreground);self.foreground=None
    def _activity(self,stop,timing):
        # O Windows já entrega um pulso sem que o Lumen precise consultar
        # o conteúdo de WM_INPUT. Não lê, registra ou armazena as teclas.
        if (self.stop_pulse is not None or self._timing)==(stop is not None or timing):
            self.stop_pulse=stop;self._timing=timing
            return True
        if stop is None and not timing:
            target=None;flags=1
        else:
            if not self.hwnd:return False
            target=self.hwnd;flags=0x100
        arg=_Activity(1,6,flags,target)
        if not _register_activity(C.byref(arg),1,C.sizeof(arg)):return False
        self.stop_pulse=stop;self._timing=timing
        return True
    def activity_stop(self,stop=None):
        return self._activity(stop,self._timing)
    def keyboard_idle(self,on,now):
        if self._timing!=on:
            if not self._activity(self.stop_pulse,on):return None
            self._last_activity=now if on else 0.
        return max(0.,now-self._last_activity) if on else None
    def handle(self,h,msg,w,l):
        try:
            if msg==0xff and self._timing:self._last_activity=time.monotonic()
            if msg==0xff and self.stop_pulse is not None:
                self.stop_pulse.set()
                self.activity_stop()
            if msg==0x312 and self.macro_callback and self.macro_callback(w,l):return 0
            if msg==0x312 and w in self.keymap:
                self.items.append(self.keymap[w])
                return 0
            if msg==0x2b1 and w in (7,8):
                self.locked=w==7
                if w==8:self.items.append('resume');self.dirty=True
                return 0
            if msg==0x218:
                if w==0x8013 and l and C.string_at(l,16)==GUID and D.from_address(l+16).value>=4:
                    self.dark=D.from_address(l+20).value==0
                elif w in (7,18):
                    self.items.append('resume');self.dirty=True
                return 1
            if msg==0x219 and w in (7,0x8000,0x8004):self.items.append('device')
            if msg==0x1e:self.items.append('clock')
        except Exception:pass
        return default(h,msg,w,l)
    def close(self):
        if self.hwnd:
            self._activity(None,False)
            self.configure(False,False)
            if self.power:disconnect(self.power)
            if self.session:remove(self.hwnd)
            destroy(self.hwnd);self.hwnd=None
        if self.registered:unregister(self.cls,self.instance);self.registered=False
