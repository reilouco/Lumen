"""Não chama o leitor elevado nem usa os dispositivos da SL."""
import sys
import time
import threading
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, Mock

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio.ryzen import Ryzen,_read_only
from slstudio import media
from slguard.protocol import Unsafe

def sample(k=10,degree=49.5,*,at=None):
    ms=100000+(k-10)*300 if at is None else at
    return dict(cpu='AMD Ryzen 5 5500',sensor='Core (Tctl/Tdie)',start=ms,end=ms+14,
                index=k,celsius=degree)


class Source:
    def __init__(self):
        self.opened=[]
        self.received=[]
        self.closed=False
        self.n=0
        self.time=100.07
        self.last=threading.Event()
        self.next=threading.Event()
        self.hold=False
        self.drop=False
        self.repeat=False
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def launch(self,mode):
        assert mode=='sensor'
        self.opened.append(mode)
    def send(self,key):
        assert key in ('G','K','D')
        self.received.append(key)
    def receive(self,timeout):
        self.n+=1
        if self.n==1:
            return dict(state='pronto',sample=sample())
        if self.n==2:
            return dict(state='ativo',sample=sample())
        if self.n>=3:
            self.last.set()
            if self.hold:
                assert self.next.wait(2)
            if self.drop:
                raise TimeoutError()
        if self.repeat:return dict(state='ativo',sample=sample())
        self.time+=.3
        return dict(state='ativo',sample=sample(8+self.n,50.5))


class Sensor(TestCase):
    def setUp(self):
        self.src=Source()
        self.value=media.Values(22,51,None,None)
        self.reader=Ryzen(factory=lambda:self.src,clock=lambda:self.src.time)
        self.addCleanup(self.end)
    def end(self):
        self.reader.stop()
        self.src.next.set()
        if self.reader._worker:
            self.reader._worker.join(3.)
        self.assertFalse(self.reader.busy())
    def start(self):
        self.src.hold=True
        self.reader.start()
        self.assertTrue(self.src.last.wait(1.0))
        self.assertTrue(self.reader.busy())
    def wait(self):
        self.reader._worker.join(2.)
        self.assertFalse(self.reader.busy())
        self.assertTrue(self.src.closed)
        self.assertIsNone(self.reader.value())
    def test_idle_without_process(self):
        self.assertIsNone(self.reader.value())
        self.assertIs(self.reader.apply(self.value),self.value)
        self.assertEqual(self.src.opened,[])
        self.reader.stop()
        self.assertEqual(self.src.received,[])
    def test_only_sensor_until_stop(self):
        self.start()
        self.assertEqual(self.reader.value(),49.5)
        self.assertEqual(self.reader.apply(self.value),media.Values(22,51,None,49.5))
        self.assertEqual(self.reader.apply(media.Values(25,60,1824,45)).rpm,1824)
        with self.assertRaises(Unsafe):self.reader.start()
        self.end()
        self.assertEqual(self.src.opened,['sensor'])
        self.assertEqual(self.src.received,['G','K','D'])
        self.assertTrue(self.src.closed)
        self.assertEqual(self.reader.apply(self.value),self.value)
    def test_clear_directly_on_stop(self):
        self.start()
        self.reader.stop()
        self.assertTrue(self.reader.busy())
        self.assertIsNone(self.reader.apply(self.value).temp)
        self.src.next.set()
        self.wait()
    def test_old_value_hidden_even_with_window_heartbeat(self):
        self.start()
        self.src.time+=1.75
        self.reader.mark()
        self.assertIsNone(self.reader.value())
        self.assertIsNone(self.reader.apply(media.Values(1,2,None,48)).temp)
    def test_clock_goes_backwards(self):
        self.start()
        self.src.time=90
        self.assertIsNone(self.reader.value())
    def test_lost_window_drops_data(self):
        self.start()
        self.src.time+=4.
        self.assertIsNone(self.reader.value())
        self.src.next.set()
        self.wait()
        self.assertIn('encerrada',self.reader.notice)
    def test_no_retry_after_error(self):
        self.src.drop=True
        self.reader.start()
        self.wait()
        self.assertEqual(self.src.opened,['sensor'])
        self.assertEqual(self.src.received,['G','K','D'])
    def test_cancelled_elevation(self):
        problem=OSError()
        problem.winerror=1223
        self.src.launch=Mock(side_effect=problem)
        self.reader.start()
        self.wait()
        self.src.launch.assert_called_once_with('sensor')
        self.assertIn('cancelada',self.reader.notice)
        self.assertEqual(self.src.received,[])
    def test_repeat_is_not_a_new_value(self):
        self.src.repeat=True
        self.reader.start()
        self.wait()
        self.assertEqual(self.src.received,['G','K','D'])
    def test_invalid_or_late_rejected(self):
        for part in (dict(celsius=0),dict(celsius=float('nan')),dict(cpu='outro'),
                     dict(sensor='CPU Package'),dict(index=5),dict(index=True),
                     dict(start=97000,end=97001),dict(start=100101,end=100150)):
            self.src=Source()
            self.src.receive=Mock(side_effect=[dict(state='pronto',sample=sample()),
                               dict(state='ativo',sample={**sample(),**part})])
            publish=Mock()
            with self.assertRaises(Unsafe):
                _read_only(self.src,threading.Event(),publish,lambda:True,lambda:self.src.time)
            publish.assert_not_called()
            self.assertEqual(self.src.received,['G','D'])
    def test_may_have_queued_another_ready_sample(self):
        out=[]
        e=threading.Event()
        self.src.receive=Mock(side_effect=[dict(state='pronto',sample=sample()),
                     dict(state='pronto',sample=sample(11)),dict(state='ativo',sample=sample(11)),
                     dict(state='ativo',sample=sample(12))])
        def on_value(x):
            out.append(x.index)
            if len(out)==2:e.set()
        _read_only(self.src,e,on_value,lambda:True,lambda:100.68)
        self.assertEqual(out,[11,12])
        self.assertEqual(self.src.received,['G','K','K','D'])
    def test_cpu_occupancy_only_if_rpm_unavailable(self):
        cfg=media.Screen(face=2)
        def labels(v):
            with patch.object(media,'label',wraps=media.label) as draw:
                im=media.face(cfg,v,None)
                self.assertEqual(im.size,(400,400))
                return [p.args[2] for p in draw.call_args_list]
        with_fan=labels(media.Values(21,51,1210,50))
        self.assertIn('SL   /   RPM',with_fan)
        self.assertNotIn('USO DA CPU',with_fan)
        no_fan=labels(media.Values(21,51,None,50))
        self.assertIn('USO DA CPU',no_fan)
        self.assertIn('21%',no_fan)
        self.assertNotIn('SL   /   RPM',no_fan)
        self.assertIn('—',labels(self.value))
    def test_error_clears_value_before_waiting_for_the_process(self):
        class Closing(Source):
            def __exit__(src,*args):
                src.last.set()
                src.next.wait(2.)
                src.closed=True
        self.src=Closing()
        self.src.receive=Mock(side_effect=[dict(state='pronto',sample=sample()),
                            dict(state='ativo',sample=sample()),TimeoutError()])
        self.reader.start()
        self.assertTrue(self.src.last.wait(1.))
        self.assertTrue(self.reader.busy())
        self.assertIsNone(self.reader.value())
        self.src.next.set()
        self.wait()
        self.assertIn('sem resposta',self.reader.notice)
    def test_brief_probe_with_fake_input(self):
        import runpy
        scenario=runpy.run_path(str(Path(__file__).with_name('check_ryzen_local.py')))
        short=scenario['Brief']
        counter=0
        def start(link,mode):
            self.assertEqual(mode,'sensor')
            link.began=scenario['tick']()
        def receive(link,timeout):
            nonlocal counter
            time.sleep(.045)
            counter+=1
            now=int(scenario['tick']()*1000)
            return dict(state='pronto' if counter==1 else 'ativo',
                        sample=sample(counter,45.,at=now-24))
        with patch.object(short,'interval',0.),patch.object(short,'launch',start),patch.object(short,'send') as send,patch.object(short,'receive',receive):
            result=scenario['check']()
            self.assertFalse(result['USB_físico'])
            self.assertEqual(result['quadros_em_memória'],16)
            self.assertEqual(send.call_args_list[0].args,('G',))
            self.assertEqual(send.call_args_list[-1].args,('D',))
    def test_no_radio_or_service_code_in_sensor(self):
        import ast
        tree=ast.parse((ROOT/'outputs/slstudio/ryzen.py').read_text('utf-8'))
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        self.assertEqual([ast.literal_eval(x.args[0]) for x in calls if x.func.attr=='launch'],['sensor'])
        self.assertFalse([x for x in calls if x.func.attr in ('_out','request','session','supervised','apply_to_fan')])
        self.assertEqual({ast.literal_eval(x.args[0]) for x in calls if x.func.attr=='send'},{'G','K','D'})

if __name__=='__main__':
    import unittest
    unittest.main()
