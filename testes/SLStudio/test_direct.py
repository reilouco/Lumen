"""Falsos dispositivos para o ensaio de cores a 100%."""
import tempfile,unittest,threading,sys
from unittest.mock import patch,Mock
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parent))
import direct_trial as sample
from test_light import TX,b,FakeReader,FakePort,original
from test_handoff import FakeLink
from slguard import session as live
from slstudio import radio as r
from slguard.protocol import Unsafe

class Pulse(FakeLink):
    def launch(self,mode):
        assert mode=='ensaio'
        super().launch(mode)
    def receive(self,*args):
        self.pulse.mark()
        return super().receive(*args)

class Direct(unittest.TestCase):
    def play(self,mode):
        port=TX()
        link=Pulse()
        link.mode=mode
        class Fans(FakePort):
            def __init__(self,id,full_only):
                assert full_only
                super().__init__(id,full_only)
                self._tx=port;self._full_only=full_only
                self._confirmed=False
            def confirm(self):
                super().confirm();self._confirmed=True
            def read(self):
                return replace(super().read(),effect=port.key)
        counts=[]
        def write(*args):
            counts.append((link.i,link.messages[-1],Fans.instance.pwm))
            if mode=='semack':return
            if mode=='lento':raise TimeoutError()
            r.send(*args,clock=lambda:link.time,sleep=lambda _:None)
        screen=Mock(status={})
        lamp=sample.Ramp(b,original,screen,clock=lambda:link.time,writer=write)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            with patch.multiple(live,Broker=lambda:link, RESULT=base/'result.json',save_trace=lambda *a:base/'s.csv',
                get_binding=lambda:b,tick=lambda:link.time,validate_live=lambda *a:True,ensure_free=lambda:None,
                observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),ExclusiveRadio=Fans,
                preflight=lambda b:(FakeReader(),[{'rpm':1062}]),bring_back=lambda *a:dict(rpm=1063),
                STATE=base,REGISTER=base/'placa.json',proven=lambda *_:True):
                link.pulse=live.PanelPulse()
                rows=[]
                if mode in ('hot','stopped','stale'):
                    with self.assertRaises((Unsafe,OSError)):
                        live.session('luz',rows.append,threading.Event(),pulse=link.pulse,lighting=lamp)
                    self.assertFalse(rows[-1]['confirmed'])
                    if mode=='hot':self.assertFalse(screen.start.called)
                    else:
                        # Nessas duas sequências a falha acontece depois do primeiro quadro.
                        self.assertTrue(screen.start.called)
                        self.assertTrue(all(i<=(22 if mode=='stopped' else 26) for i,_,_ in counts))
                        self.assertEqual(screen.mock_calls[-1][0],'halt')
                else:
                    live.session('luz',rows.append,threading.Event(),pulse=link.pulse,lighting=lamp)
                    self.assertTrue(rows[-1]['confirmed'])
                    self.assertTrue(rows[-1]['restored'])
                    self.assertTrue(screen.start.called)
                    self.assertGreater(len(counts),0)
                    self.assertTrue(all(k=='K' and p==255 for i,k,p in counts))
                    self.assertEqual(set(Fans.instance.writes),{255})
                    self.assertLess(max(v['segundos'] for v in rows if v['kind']=='radio'),10)
                    res=lamp.report()
                    if mode=='normal':
                        self.assertTrue(res['restauração_direta'])
                        self.assertEqual(res['cenas'],2)
                        self.assertEqual([x['cores'] for x in res['confirmações']],[40,40,0])
                        self.assertEqual(port.key,original.key)
                    elif mode=='semack':self.assertFalse(any(x['cores'] for x in res['confirmações']))
                    elif mode=='lento':self.assertEqual(res['erro_de_luz'],'TimeoutError')
                self.assertTrue(screen.halt.called)
                self.assertFalse((base/'result.json').exists())
    def test_limit(self):self.play('normal')
    def test_hot(self):self.play('hot')
    def test_stop(self):self.play('stopped')
    def test_stale(self):self.play('stale')
    def test_no_ack(self):self.play('semack')
    def test_slow_led(self):self.play('lento')
    def test_reject(self):
        for pulse,lamp in ((None,None),(Mock(),None),(None,Mock())):
            with self.assertRaises(Unsafe):
                live.session('luz',Mock(),threading.Event(),pulse=pulse,lighting=lamp)
    def test_simulated_lcd(self):
        import time
        sc=sample.ShortScreen()
        with patch.object(sample,'check_idle'),patch.object(sample,'Pipe',side_effect=lambda **kw:real(simulate=True)):
            real=__import__('slstudio.display',fromlist=['Pipe']).Pipe
            start=time.monotonic()
            sc.start(4.0)
            sc.join()
            self.assertFalse(sc.thread.is_alive())
            self.assertLess(time.monotonic()-start,2.7)
            self.assertGreater(sc.status['envios'],3)
            self.assertEqual(sc.status['respostas'],0)
