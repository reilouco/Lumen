"""Isolated test for pass-off. All hardware and service adapters are replaced."""
import sys
import threading
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_control import SimRadio,b,Unsafe
from slguard import session as live

class FakePort(SimRadio):
    closed=False
    def __init__(self,identity,full_only):
        super().__init__()
        assert identity==b and type(full_only) is bool
        type(self).instance=self
    def __enter__(self):
        return self
    def close(self):
        self.closed=True

class FakeLink:
    def __init__(self):
        self.messages=[]
        self.time=40.
        self.i=0
        self.mode=''
        self.closed=False
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def launch(self,mode):
        if self.mode=='permission':raise PermissionError('permissão recusada')
        assert mode in ('ensaio','prova')
    def send(self,s):
        self.messages.append(s)
    def receive(self,*a):
        if self.messages and self.messages[-1]=='D':
            return dict(state='fim',restored=True,failure=None)
        if self.mode=='no_pipe' and self.i==22:raise BrokenPipeError()
        if self.mode=='stale' and self.i==26:self.time+=2
        if self.mode=='stopped' and self.i==22:return dict(state='fim',restored=True,failure='volta')
        self.time+=.45
        self.i+=1
        if self.i>=60:raise Unsafe('timeout')
        pts=int(self.time*1000)
        return dict(state='pronto' if not self.messages else 'ativo',
           sample=dict(cpu='AMD Ryzen 5 5500',sensor='Core (Tctl/Tdie)',index=self.i,
                       start=pts,end=pts,celsius=66 if self.i==21 and self.mode=='hot' else 47))
class FakeReader:
    curve=[(0,1000),(70,1900),(90,1900)]

class Handoff(TestCase):
    def exercise(self,mode):
        with ExitStack() as stack:
            temp=Path(stack.enter_context(tempfile.TemporaryDirectory()))
            link=FakeLink()
            link.mode=mode
            stack.enter_context(patch.multiple(live,
                Broker=lambda:link, RESULT=temp/'result.json',REGISTER=temp/'placa.json',save_trace=lambda *a:temp/'trace.csv',
                get_binding=lambda:b, tick=lambda:link.time,validate_live=lambda *a:True,
                ensure_free=lambda:None,observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),ExclusiveRadio=FakePort,
                preflight=lambda q:(FakeReader(),[{'rpm':1062}])))
            finish=stack.enter_context(patch.object(live,'bring_back',return_value={'rpm':1068}))
            if mode=='bad_restore':finish.side_effect=Unsafe('falha no serviço')
            events=[]
            try:
                result=live.session('prova' if mode=='proof' else 'ensaio',events.append,threading.Event())
            except (OSError,ValueError) as exc:
                self.assertNotIn(mode,('ok','proof'),exc)
                self.assertFalse(events[-1]['confirmed'])
            else:
                self.assertIn(mode,('ok','proof'))
                self.assertTrue(result['confirmed'],result)
            if mode=='permission':
                self.assertEqual(link.messages,[])
                finish.assert_not_called()
            else:
                finish.assert_called_once()
                self.assertEqual(link.messages[0],'G')
                if mode!='stopped':self.assertEqual(link.messages[-1],'D')
                self.assertTrue(FakePort.instance.closed)
                if mode=='proof':
                    self.assertGreaterEqual(min(FakePort.instance.writes),204)
                    self.assertLess(min(FakePort.instance.writes),237)
                    self.assertEqual(FakePort.instance.writes[-1],255)
                else:self.assertEqual(set(FakePort.instance.writes),{255})
            self.assertTrue(link.closed)
    def test_full(self):self.exercise('ok')
    def test_proof(self):self.exercise('proof')
    def test_permission(self):self.exercise('permission')
    def test_bad_restore(self):self.exercise('bad_restore')
    def test_pipe_failure(self):self.exercise('no_pipe')
    def test_sensor_stale(self):self.exercise('stale')
    def test_high_temperature(self):self.exercise('hot')
    def test_supervisor_cancelled(self):self.exercise('stopped')

if __name__=='__main__':main()
