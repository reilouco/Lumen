"""Sessões completas com relógio virtual. Não abrem dispositivos nem o UAC."""
from pathlib import Path
import tempfile
import threading
import sys
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_handoff import FakeLink,FakeReader,FakePort,b,Unsafe
from slguard import session as live
from slguard.policy import curve,duty_byte


class ContinuousLink(FakeLink):
    def __init__(self,scenario):
        super().__init__()
        self.scenario=scenario
        self.n=0
        self.stop=threading.Event()
        self.given=False

    def launch(self,mode):
        assert mode in ('curva','livre','perfil','sensor')

    def send(self,s):
        super().send(s)
        # O caso normal encerra após confirmar N iterações completas.
        if s=='K' and self.n==self.cycles:self.stop.set()

    def receive(self,*a):
        if self.messages and self.messages[-1]=='D':
            return dict(state='fim',restored=True,failure=None)
        self.time+=.3
        self.i+=1
        if self.messages:
            self.n+=1
        if self.n>self.cycles:
            raise TimeoutError('Sessão sem parada')
        if self.scenario=='stop_on_read' and self.n==self.cycles:
            self.stop.set()
        if (self.scenario=='freeze' and 110<=self.n<=155 or
              self.scenario=='pre' and not self.messages):
            pass
        else:self.pulse.mark()
        if self.scenario=='missing' and self.n>=110:
            return dict(state='emergencia')
        if self.scenario=='dead' and self.n==110:
            raise BrokenPipeError('Simulação da desconexão do supervisor')
        if self.scenario=='radio' and self.n==110:
            FakePort.instance.fail=True
        temp=46.75+.125*(self.n%2)
        if self.scenario=='panico' and self.n==110:temp=80
        if self.scenario=='limite' and self.n==75:temp=65
        if self.scenario=='carga':
            temp=[40.,39.875,55.,54.875,70.,69.875,68.,67.875,65.,64.875,40.,39.875][2*((self.n//130)%6)+(self.n%2)] if self.n else 42.
        pts=int(self.time*1000)
        return dict(state='pronto' if not self.messages else 'ativo',
           sample=dict(cpu='AMD Ryzen 5 5500',sensor='Core (Tctl/Tdie)',index=self.i,
                       start=pts,end=pts,celsius=temp))


class TestContinuous(unittest.TestCase):
    def test_sensor_only_never_accesses_radio_or_services(self):
        dev=ContinuousLink('normal')
        dev.cycles=100
        out=[]
        forbidden=Mock(side_effect=AssertionError('Acesso indevido'))
        with patch.multiple(live,Broker=lambda:dev,tick=lambda:dev.time,preflight=forbidden,bring_back=forbidden,
                            get_binding=forbidden,ExclusiveRadio=forbidden,ensure_free=forbidden,atomic=forbidden):
            dev.pulse=live.PanelPulse()
            result=live.session('sensor',out.append,dev.stop,pulse=dev.pulse)
            self.assertEqual(result['count'],100)
            self.assertLessEqual(result['max_gap_cpu_ms'],301)
            self.assertEqual(len([s for s in out if s['kind']=='sensor']),100)
            forbidden.assert_not_called()

    def play(self,scenario,mode='curva',cycles=210):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            link=ContinuousLink(scenario)
            link.cycles=cycles
            pre=Mock(return_value=(FakeReader(),[{'rpm':1062}]))
            post=Mock(return_value={'rpm':1060})
            with patch.multiple(live,Broker=lambda:link, RESULT=p/'result.json',
                     save_trace=lambda *a:p/'trace.csv',get_binding=lambda:b,tick=lambda:link.time,
                     validate_live=lambda *a:True,ensure_free=lambda:None,observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),
                     ExclusiveRadio=FakePort,preflight=pre,bring_back=post,STATE=p,REGISTER=p/'placa.json',proven=lambda *_:True):
                link.pulse=live.PanelPulse()
                actions=[]
                if scenario in ('dead','radio','pre','limite'):
                    with self.assertRaises((Unsafe,OSError)):
                        live.session(mode,actions.append,link.stop,pulse=link.pulse)
                else:
                    res=live.session(mode,actions.append,link.stop,pulse=link.pulse)
                    self.assertEqual(res['restored'],True if mode!='livre' else None)
                    if mode=='perfil':
                        self.assertTrue(res['confirmed'],res)
                        self.assertFalse((p/'result.json').exists())
                        self.assertTrue((p/'perfil.json').exists())
                    elif scenario=='stop_on_read':self.assertEqual(res['count'],cycles-1)
                    else:self.assertEqual(res['count'],cycles)
                    self.assertLessEqual(res['saved_count'],7200)
                if mode=='livre':
                    pre.assert_not_called()
                    post.assert_not_called()
                else:
                    pre.assert_called_once()
                    if scenario!='pre':post.assert_called_once()
                self.assertTrue(link.closed)
                if scenario!='pre':
                    self.assertTrue(FakePort.instance.closed)
                    self.assertEqual(link.messages[-1],'D')
                    self.assertEqual(FakePort.instance.writes[-1],255)
                else:self.assertEqual(link.messages,[])
                return [e for e in actions if e['kind']=='radio']

    def test_stop_during_temperature_wait(self):
        for mode in ('curva','livre'):
            rows=self.play('stop_on_read',mode,110)
            self.assertEqual(len(rows),109)
            self.assertFalse(any(x['protecao'] for x in rows))
            self.assertEqual(rows[-1]['pedido'],67)
            self.assertEqual(FakePort.instance.writes[-3:],[255]*3)

    def test_control_original_and_absent_lconnect(self):
        for mode in ('curva','livre'):
            rows=self.play('normal',mode)
            self.assertTrue(all(not r['protecao'] for r in rows))
            self.assertEqual(rows[-1]['pedido'],67)
            self.assertEqual(rows[-1]['pwm_lido'],duty_byte(67))

    def test_bounded_profile(self):
        rows=self.play('normal','perfil')
        self.assertEqual(min(r['pedido'] for r in rows if r['pedido']),67)
        self.assertTrue(33<rows[-1]['segundos']<34)
        self.assertTrue(26.5<=next(r['segundos'] for r in rows if r['protecao'])<=27.5)
        self.assertEqual(rows[-1]['pwm_lido'],255)
        self.assertEqual(rows[-1]['estado'],'Painel sem resposta')

    def test_bounded_temperature(self):
        rows=self.play('limite','perfil')
        self.assertLess(rows[-1]['segundos'],23)
        self.assertTrue(all(r['tctl']<65 for r in rows))

    def test_long_thermal_cycles(self):
        for mode in ('curva','livre'):
            rows=self.play('carga',mode,7800)
            self.assertTrue(all(not r['protecao'] for r in rows))
            for r in rows:
                if r['pedido'] is not None:self.assertGreaterEqual(r['pedido'],curve(r['tctl']))
            for i in range(10):
                for idx,v in [(110,60),(230,75),(350,100),(450,100),(625,92),(755,60)]:
                    self.assertEqual(rows[780*i+idx]['pedido'],v)

    def test_ui_stall_raises_and_latches(self):
        for mode in ('livre','curva'):
            rows=self.play('freeze',mode)
            k=next(i for i,r in enumerate(rows) if r['protecao'])
            self.assertEqual(rows[k]['estado'],'Painel sem resposta')
            self.assertTrue(2<=rows[k]['segundos']-rows[108]['segundos']<=2.31)
            self.assertTrue(all(r['pedido']==100 and r['protecao'] for r in rows[k:]))

    def test_ui_dead_before_takeover(self):
        for m in ['livre','curva']:self.assertEqual(self.play('pre',m),[])

    def test_sensor_loss_and_hot(self):
        for mode in ('curva','livre'):
            for case in ('panico','missing'):
                rows=self.play(case,mode)
                self.assertTrue(all(r['pedido']==100 and r['protecao'] for r in rows[109:]))
                self.assertEqual(rows[108]['pedido'],67)

    def test_stalled_link_and_usb(self):
        for mode in ('livre','curva'):
            for case in ('dead','radio'):
                rows=self.play(case,mode)
                self.assertEqual(rows[-1]['pedido'],67)

if __name__=='__main__':unittest.main()
