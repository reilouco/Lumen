"""Reprodução determinística dos intervalos de agendamento sem estressar a CPU."""
from pathlib import Path
import sys,threading,ctypes
from types import SimpleNamespace as Obj
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/'Aplicativo'))
from slstudio import resident as mod,display,cadencia
from slstudio.resident import Frames,Cadence,ResidentOutput

def older():
    file=ROOT/'originais/slstudio/resident.py'
    raw=file.read_text("utf-8-sig")
    env={'__name__':'slstudio.controle_antigo','__package__':'slstudio'}
    exec(compile(raw,str(file),'exec'),env)
    return env['Frames']

def playback(kind,pattern):
    f=kind()
    snap=Obj(data=bytes(120),pid=18,age=6)
    source=Obj(status=lambda:(snap,0,''),index=0)
    profile='jogo'
    c=Cadence()
    c.synced=c.feedback=True
    c.period=.25
    c.at=1.179
    now=1.
    delivered=[]
    with patch.object(mod.rgbstream,'mapped',lambda data,tune:data):
        for i in range(1200):
            t=pattern[i%len(pattern)]/1000
            now=max(f.due,now+t)
            snap.data=bytes([i%60+1,0,0])*20+bytes([0,0,60-i%60])*20
            val=f.take(now,source,lambda:(None,),lambda:profile,c)
            if val and len(val)==960:
                for pos in range(0,960,120):
                    front=val[pos:pos+60]
                    back=val[pos+60:pos+120]
                    assert min(front[::3])>0 and not any(front[1::3]+front[2::3])
                    assert min(back[2::3])>0 and not any(back[::3]+back[1::3])
                delivered.append(now)
        snap.pid=100;profile='jogo2'
        snap.data=bytes([0,30,0])*40
        result=f.take(now+.1,source,lambda:(None,),lambda:profile,c)
        assert not f.window and result==snap.data
        snap.age=999
        assert f.take(now+.5,source,lambda:(None,),lambda:profile,c)==None and not f.window
    return len(delivered),max((b-a for a,b in zip(delivered,delivered[1:])),default=999)

def screens():
    owner=object.__new__(ResidentOutput)
    now=mod.time.monotonic()
    work=threading.Event()
    lcd=Obj(stop_event=work,motor=owner,last_device='usb',validated=(owner,'usb'),user_stop=False,simulation=False,
            active=lambda:True,replies=17,last_reply=now)
    w=Obj(cpu=42,pending=0)
    r=Obj(phase=5,mode=0,relay=True,wake=0,watch=w,result=0,cause=0,loss=0,temp=4200,ready=False,age=.2,pct=100,gap=5)
    owner.__dict__.update(verb='servico',session_pid=900,screen_started=True,stop_event=threading.Event(),
                          ending=False,resume_device=None,screen=lcd,screen_radio=(now,900,work),screen_wait=None,latest=r)
    with patch.object(mod,'REGISTER',Obj(exists=lambda:False)):
        for phase in (5,1,2,4,3):
            r.phase=phase;r.ready=phase==3
            for w.pending in (0,1,2):
                assert owner.continuing_screen() and not owner.holding_screen()
                w.cpu=None
                assert not owner.continuing_screen() and owner.holding_screen()
                w.cpu=42
        for obj,key,new in ((lcd,'user_stop',True),(lcd,'last_device','troca'),(r,'phase',10),(r,'cause',5),(r,'wake',1),
                             (w,'pending',3),(r,'loss',2),(owner,'ending',True),(owner,'session_pid',188),
                             (owner,'screen_radio',(now-19,900,work)),(lcd,'stop_event',threading.Event())):
            old=getattr(obj,key);setattr(obj,key,new)
            assert not owner.continuing_screen() and not owner.holding_screen(),key
            setattr(obj,key,old)
    loop=display.VideoLoop(('jogo',1,'teste'))
    loop.fps=20;loop.size=100;loop.position=97
    assert loop.advance(1)==0
    loop.repeating=True
    assert loop.advance(.27)==5 and loop.position==2 and loop.advance(9)==0

def check_priority():
    lib=ctypes.WinDLL('kernel32')
    lib.GetCurrentThread.restype=ctypes.c_void_p
    lib.GetThreadPriority.argtypes=(ctypes.c_void_p,)
    def get():return lib.GetThreadPriority(lib.GetCurrentThread())
    base=get()
    try:
        with cadencia.worker_priority():
            assert get()==(1 if base==0 else base)
            raise RuntimeError()
    except RuntimeError:pass
    assert get()==base

if __name__=='__main__':
    check_priority()
    old=older()
    for pattern in ([31.25],[31.25,32,31.25,86,32,49,32,32,31.25],[70,72,65,68],[48,52,47,51],[100,95,113,102]):
        a=playback(old,pattern);b=playback(Frames,pattern)
        print(f'{pattern!s:42s} lotes {a[0]} -> {b[0]}  maior intervalo novo {b[1]:.3f}s')
        assert b[0]>=a[0]*.98 and b[0]>65 and b[1]<.85
    screens()
    print('LCD, separação dos lados, pausa, retomada, mudança de seleção e preferência de agendamento OK')
