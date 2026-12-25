"""Medição local solicitada pelo painel. Sem sondagem de portas e sem tarefas agendadas."""
import ctypes as C,time,os
from ctypes import wintypes as W
from collections import OrderedDict

P=C.c_void_p
D=W.DWORD
Q=C.c_ulonglong
S=C.c_size_t
class Usage(C.Structure):
    _fields_=[('size',D),('faults',D),('peak',S),('work',S),('extra',S*6)]
def api(name,ret,*args):
    f=getattr(K,name)
    f.argtypes=args;f.restype=ret
    return f
K=C.WinDLL('kernel32.dll',winmode=0x800)
opening=api('OpenProcess',P,D,W.BOOL,D)
close=api('CloseHandle',W.BOOL,P)
times=api('GetProcessTimes',W.BOOL,P,*([C.POINTER(Q)]*4))
memory=api('K32GetProcessMemoryInfo',W.BOOL,P,C.POINTER(Usage),D)
CORES=os.cpu_count() or 1
def read(pid):
    if not pid:return
    h=opening(0x1000,False,pid)
    if not h:return
    try:
        start,end,kernel,user=Q(),Q(),Q(),Q()
        if not times(h,C.byref(start),C.byref(end),C.byref(kernel),C.byref(user)) or end.value:return
        m=Usage(C.sizeof(Usage))
        ram=m.work/1048576 if memory(h,C.byref(m),m.size) else None
        return start.value,(kernel.value+user.value)/1e7,ram
    finally:close(h)
def child(obj,*names):
    for name in names:obj=getattr(obj,name,None)
    return obj
def processes(a):
    lcd=a.lcd
    return {'Lumen':os.getpid(),'LCD':child(lcd,'pipe','proc','pid'),
            'Núcleo':getattr(a.out,'session_pid',None),
            'Vídeo':child(a.renderer,'running','p','pid') or child(lcd,'cycle','reader','p','pid'),
            'Áudio':child(a,'plus','music','pid'),'FPS':child(a.game_meter,'running','process','pid')}
class Meter:
    def __init__(self):
        self.reset()
        self.rows=OrderedDict()
        self.pause=self.last_pause=None
    def reset(self):
        self.at=0.
        self.last={}
        self.counters=()
        self.index=None
    def event(self,a,now):
        out=a.out
        driver=getattr(out,'latest',None)
        fault=getattr(driver,'paused',False) or a.lcd.status=='Tela suspensa'
        if fault and not self.pause:
            reason=a.lcd.detail if a.lcd.status=='Tela suspensa' else getattr(out,'usb_note','') or 'RGB em espera'
            self.pause=(now,str(reason)[:130])
        if not fault and self.pause:
            self.last_pause=(now-self.pause[0],self.pause[1]);self.pause=None
    def sample(self,a,now):
        d=a.daily
        lcd=a.lcd
        out=a.out
        f,rate,error=a.src.status()
        gap=now-self.at if self.at else 0
        changes=0.
        pids=processes(a)
        rows=[]
        total=ram=0.
        for key,pid in pids.items():
            val=read(pid)
            old=self.last.get(key)
            self.last[key]=val
            if not val:
                if pid:rows.append((key,None,None))
                continue
            start,cpu,working=val
            used=max(0.,(cpu-old[1])*100/(gap*CORES)) if gap>=.3 and old and old[0]==start else None
            if used is not None:total+=used
            ram+=working or 0
            rows.append((key,used,working))
        count=(getattr(out,'pic_count',0),getattr(out,'acknowledged',0),getattr(out,'payload_frames',0),lcd.sent,lcd.replies)
        speeds=tuple((v-w)/gap if v>=w else None for v,w in zip(count,self.counters)) if gap>.3 else ()
        self.counters=count
        cycle=lcd.cycle
        cache='Ciclo em memória' if cycle and cycle.repeating else 'Preparando cache' if cycle and not cycle.long else 'Decodificação' if pids['Vídeo'] else 'Quadros ao vivo'
        if cycle:cache+=f'  ·  {cycle.size} quadros  /  {cycle.cached_bytes/1048576:.1f} MiB'
        index=(d.choice.card,cache.split('  ·  ')[0],a.renderer.rate)
        if self.index==index and .3<=gap<=5:
            n,seconds,area,high=self.rows.pop(index,(0,0.,0.,0.))
            self.rows[index]=(n+1,seconds+gap,area+total*gap,max(high,ram))
            if len(self.rows)>48:self.rows.popitem(last=False)
        self.at=now;self.index=index
        pause=(now-self.pause[0],self.pause[1]) if self.pause else self.last_pause
        if not pause:
            item=child(out,'transfers','last_light_stop')
            if item:pause=(None,item.get('motivo','Sem motivo informado'))
        return rows,speeds,cache,rate if f and f.age<=1200 else None,pause
