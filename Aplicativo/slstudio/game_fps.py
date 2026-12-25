"""FPS do aplicativo em tela cheia. A sessão existe só quando esse dado está em uso.

Leitura voluntária de apresentações pelo PresentMon já distribuído com o driver AMD.
Sem injeção, vídeo, monitoramento de entrada, elevação ou arquivo de captura.
O relógio dos LEDs nunca alimenta este contador.
"""
from __future__ import annotations
from collections import deque
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import math, msvcrt, os, subprocess, threading, time, uuid, _winapi
from .assets import checksum

# Versão instalada pela AMD, com assinatura Advanced Micro Devices conferida na integração.
TOOL=Path(r'C:\Program Files\AMD\CNext\CNext\PresentMon-x64.exe')
DIGEST='df2f30ecd51301276b29c625c0a1085d6aa6610d8ff8ab90e5cfaa9386bd7e01'
WINDOW=1.
MAX_AGE=3.25
HIDDEN=subprocess.CREATE_NO_WINDOW
U=C.WinDLL('user32.dll',winmode=0x800)

class Monitor(C.Structure):
    _fields_=[('size',W.DWORD),('whole',W.RECT),('work',W.RECT),('flags',W.DWORD)]

def api(name,ret,*args):
    f=getattr(U,name)
    f.argtypes=args
    f.restype=ret
    return f

foreground=api('GetForegroundWindow',W.HWND)
shell=api('GetShellWindow',W.HWND)
desktop=api('GetDesktopWindow',W.HWND)
visible=api('IsWindowVisible',W.BOOL,W.HWND)
iconic=api('IsIconic',W.BOOL,W.HWND)
owner=api('GetWindowThreadProcessId',W.DWORD,W.HWND,C.POINTER(W.DWORD))
classname=api('GetClassNameW',C.c_int,W.HWND,W.LPWSTR,C.c_int)
monitor=api('MonitorFromWindow',W.HANDLE,W.HWND,W.DWORD)
info=api('GetMonitorInfoW',W.BOOL,W.HANDLE,C.POINTER(Monitor))
client=api('GetClientRect',W.BOOL,W.HWND,C.POINTER(W.RECT))
to_screen=api('ClientToScreen',W.BOOL,W.HWND,C.POINTER(W.POINT))

def covers(window,screen):
    return all(abs(a-b)<=2 for a,b in zip(window,screen)) and screen[2]>screen[0] and screen[3]>screen[1]

def full_screen():
    """A área do cliente precisa cobrir o monitor, inclusive na janela sem bordas."""
    h=foreground()
    if not h or h in (shell(),desktop()) or not visible(h) or iconic(h):return 0
    pid=W.DWORD()
    if not owner(h,C.byref(pid)) or pid.value in (0,os.getpid()):return 0
    name=C.create_unicode_buffer(128)
    if not classname(h,name,len(name)) or name.value in ('WorkerW','Progman','Shell_TrayWnd','Shell_SecondaryTrayWnd'):return 0
    m=Monitor()
    m.size=C.sizeof(m)
    area=W.RECT()
    origin=W.POINT()
    if not info(monitor(h,0),C.byref(m)) or not client(h,C.byref(area)) or not to_screen(h,C.byref(origin)):return 0
    test=(origin.x,origin.y,origin.x+area.right,origin.y+area.bottom)
    bounds=m.whole
    if not covers(test,(bounds.left,bounds.top,bounds.right,bounds.bottom)):return 0
    return pid.value if foreground()==h else 0

def check_tool():
    if (not TOOL.is_file() or TOOL.is_symlink() or TOOL.resolve()!=TOOL or
            checksum(TOOL,16_777_216)!=DIGEST):
        raise OSError('Versão do PresentMon indisponível.')
    return str(TOOL)

class Rate:
    """Usa os instantes de apresentação da cadeia principal, inclusive em leituras em lote."""
    def __init__(self,pid,frequency):
        self.target=str(pid).encode('ascii')
        self.scale=frequency
        self.partial=b''
        self.chains={}
        self.details=False
        self.summary=None
        self.header=False
    def push(self,block,now):
        lines=(self.partial+block).split(b'\n')
        self.partial=lines.pop()
        if len(self.partial)>2048:self.partial=b''
        for line in lines:
            if not line or len(line)>2048:continue
            if not self.header:
                self.header=(line.strip().split(b',')==[b'Application',b'ProcessID',b'SwapChainAddress',
                    b'Runtime',b'SyncInterval',b'PresentFlags',b'Dropped',b'TimeInSeconds',b'msInPresentAPI',
                    b'msBetweenPresents',b'QPCTime'])
                continue
            # O nome do executável pode ter vírgula e é descartado.
            row=line.rsplit(b',',10)
            if len(row)!=11 or row[1]!=self.target:continue
            try:
                chain=int(row[2],16)
                stamp=int(row[-1])/self.scale
                if not 0<chain<2**64 or not -.05<=now-stamp<=MAX_AGE+WINDOW:continue
            except (ValueError,OverflowError):continue
            if chain not in self.chains:
                if len(self.chains)>=12:
                    del self.chains[min(self.chains,key=lambda x:self.chains[x][-1])]
                self.chains[chain]=deque(maxlen=4096)
            q=self.chains[chain]
            if q and stamp<=q[-1]:continue
            q.append(stamp)
            while q and stamp-q[0]>WINDOW:q.popleft()
        if not self.chains:return None
        end=max(q[-1] for q in self.chains.values())
        if not -.05<=now-end<=MAX_AGE:return None
        # Não somar sobreposições e swap chains secundárias aos quadros do jogo.
        candidates=[q for q in self.chains.values() if q[-1]>=end-.5 and len(q)>2 and q[-1]-q[0]>=.2]
        if not candidates:return None
        q=max(candidates,key=lambda a:(len(a),a[-1]))
        if self.details:
            if self.summary is None:
                from .insights import FrameStats
                self.summary=FrameStats()
            self.summary.push(id(q),q)
        else:self.summary=None
        fps=(len(q)-1)/(q[-1]-q[0])
        return (q[-1],fps) if math.isfinite(fps) and .5<=fps<=4000 else None

class Session:
    def __init__(self,pid):
        self.pid=pid
        self.name='SLStudioLCD_'+uuid.uuid4().hex
        self.stop=threading.Event()
        self.thread=threading.Thread(target=self.worker,name='SL · quadros do jogo',daemon=True)
        self.latest=None
        self.stats=None
        self.process=None
        self.detail_until=0.
        self.error=''
    def start(self):
        self.thread.start()
    def halt(self):
        self.stop.set()
    def read(self,now):
        last=self.latest
        if last and not self.stop.is_set() and -.05<=now-last[0]<=MAX_AGE:return last[1]
    def worker(self):
        process=None
        try:
            app=check_tool()
            frequency=C.c_longlong()
            if not C.windll.kernel32.QueryPerformanceFrequency(C.byref(frequency)) or frequency.value<=0:
                raise OSError('Contador indisponível.')
            track=Rate(self.pid,frequency.value)
            if self.stop.is_set():return
            process=subprocess.Popen([app,'--process_id',str(self.pid),'--session_name',self.name,
                '--no_track_input','--no_track_display','--no_track_gpu','--output_stdout','--no_console_stats',
                '--v1_metrics','--qpc_time','--terminate_on_proc_exit','--timed','14400','--terminate_after_timed'],
                stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdout=subprocess.PIPE,bufsize=0,
                cwd=str(TOOL.parent),creationflags=HIDDEN)
            self.process=process
            fd=process.stdout.fileno()
            handle=msvcrt.get_osfhandle(fd)
            while not self.stop.wait(.12):
                if process.poll() is not None:break
                size=_winapi.PeekNamedPipe(handle,0)[0]
                if not size:continue
                data=os.read(fd,min(size,262144))
                if not data:break
                now=time.perf_counter()
                track.details=now<self.detail_until
                self.latest=track.push(data,now)
                self.stats=track.summary.result if track.summary and self.latest else None
            if not self.stop.is_set() and process.poll() not in (0,None):
                self.error='O contador de FPS não iniciou.'
        except (OSError,ValueError,subprocess.SubprocessError):
            if not self.stop.is_set():self.error='FPS indisponível. Confira o PresentMon da AMD.'
        finally:
            self.latest=None
            if process is not None:
                if process.poll() is None:
                    # Somente a sessão com identificador aleatório criada por esta instância.
                    try:
                        subprocess.run([app,'--session_name',self.name,'--terminate_existing_session'],
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            cwd=str(TOOL.parent),creationflags=HIDDEN,timeout=1.5)
                        process.wait(timeout=1.)
                    except (OSError,subprocess.SubprocessError):
                        if process.poll() is None:
                            try:process.terminate();process.wait(timeout=1.)
                            except (OSError,subprocess.SubprocessError):pass
                process.stdout.close()
            self.process=None

class Meter:
    """O relógio já usado pela janela administra o início e o encerramento sob demanda."""
    def __init__(self,enabled=True,target=full_screen,session=Session,clock=time.perf_counter):
        self.enabled=enabled
        self.target=target
        self.session=session
        self.clock=clock
        self.until=self.next_check=self.since=self.retry=0.
        self.pending=0
        self.running=None
        self.error=''
    def request(self):
        if not self.enabled:return None
        now=self.clock()
        self.until=now+.9
        current=self.running
        if current:return current.read(now)
    def details(self):
        if not self.enabled:return None
        now=self.clock()
        self.until=now+.9
        current=self.running
        if current:
            current.detail_until=now+1.1
            latest=getattr(current,'stats',None)
            if latest and not current.stop.is_set() and -.05<=now-latest.at<=MAX_AGE:return latest
    def tick(self):
        now=self.clock()
        if not self.enabled or now<self.next_check:return
        current=self.running
        if now>=self.until and not (self.pending or current):return
        self.next_check=now+.28
        try:pid=self.target() if now<self.until else 0
        except (OSError,C.ArgumentError):pid=0
        if pid!=self.pending:
            self.pending=pid
            self.since=now
            self.retry=0.
            self.error=''
        if current:
            if current.pid!=pid:current.halt()
            if current.thread.is_alive():return
            if not current.stop.is_set() and current.pid==pid:
                self.error=current.error
                self.retry=math.inf if current.error else now+2.
            self.running=None
        if pid and now-self.since>=.35 and now>=self.retry:
            self.error=''
            self.running=self.session(pid)
            self.running.start()
    def close(self):
        self.enabled=False
        if self.running:
            self.running.halt()
            self.running.thread.join(3.7)
            self.running=None
