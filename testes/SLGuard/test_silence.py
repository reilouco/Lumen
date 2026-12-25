"""Supervisão da curva, falhas simultâneas e saída. Sem usar equipamentos."""
from pathlib import Path
from unittest.mock import Mock,patch
import csv,sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_continuous import ContinuousLink,live,b,FakeReader,FakePort,Unsafe
from slguard import local
from slguard.protocol import TelemetryGap

class SilenceSession(unittest.TestCase):
    def simulate(self,case,mode='livre'):
        link=ContinuousLink('missing' if case=='sensor' else 'normal')
        link.cycles=125
        pre=Mock(return_value=(FakeReader(),[{'rpm':1062}]))
        restore=Mock(return_value=dict(rpm=1062))
        ui=[]
        tx=[]
        reads=[]
        lamp=Mock()
        lamp.after_motor.side_effect=lambda *a:reads.append(link.n)
        class LinkPort(FakePort):
            suspended=False
            repeated=False
            def check_paths(self):
                assert self.suspended
            def suspend(self):
                self.confirmed=False
                self.suspended=True
            def read(self):
                if 108<=link.n<=111 or (case=='late' and link.n>=108):
                    self.confirmed=False
                    raise TelemetryGap('Sem bytes')
                if link.n==120 and case=='again' and not self.repeated:
                    self.repeated=True
                    self.confirmed=False
                    raise TelemetryGap('Consulta sem retorno')
                return super().read()
            def send(self,frames):
                if link.n>=108:
                    tx.append((link.n,frames[0][5],frames[0][21]))
                super().send(frames)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            def emit(row):
                ui.append(row)
                if row['kind']=='sem_radio' and link.n==110:
                    if case=='stop':link.stop.set()
                    if case=='board':(base/'placa.json').write_text('{}',encoding='utf-8')
            failure=case in ('stop','late','board') or mode!='livre'
            with patch.object(local,'STATE',base),patch.multiple(live,STATE=base,REGISTER=base/'placa.json',
                     RESULT=base/'result.json',preflight=pre,bring_back=restore,ExclusiveRadio=LinkPort,
                     proven=lambda _:True,get_binding=lambda:b,ensure_free=lambda:None,Broker=lambda:link,
                     validate_live=lambda *a:True,observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),
                     tick=lambda:link.time):
                link.pulse=live.PanelPulse()
                if failure:
                    with self.assertRaises(Unsafe):
                        live.session(mode,emit,link.stop,pulse=link.pulse,lighting=lamp)
                else:
                    live.session(mode,emit,link.stop,pulse=link.pulse,lighting=lamp)
            self.assertTrue(link.closed and LinkPort.instance.closed)
            self.assertEqual(link.messages[-1],'D')
            self.assertEqual(pre.call_count,int(mode=='curva'))
            self.assertEqual(restore.call_count,int(mode=='curva'))
            self.assertTrue(reads and max(reads)<108)
            self.assertEqual(ui[-1]['kind'],'resultado')
            self.assertTrue(ui[-1]['supervisor'])
            trace=(base/'sessoes'/ui[-1]['file']).read_text('utf-8-sig')
            exported=list(csv.DictReader(trace.splitlines(),delimiter=';'))
            self.assertEqual(len(exported),ui[-1]['count'])
            self.assertNotIn('_origem',trace)
            blanks=[q for q in exported if q['rpm']=='']
            self.assertEqual(len(blanks),sum(q['kind']=='sem_radio' for q in ui))
            self.assertTrue(all(q['pedido']==q['pwm_lido']=='' and q['maximo_conferido']=='False' for q in blanks))
            if failure:
                self.assertEqual(tx,[])
                self.assertFalse(ui[-1]['confirmed'])
                if mode=='curva':self.assertFalse(blanks)
                else:self.assertGreaterEqual(len(blanks),3)
            else:
                self.assertEqual(len(blanks),6)
                self.assertEqual(tx[0],(114,16,255))
                self.assertTrue(all(duty==255 for _,cmd,duty in tx if cmd==16))
                reports=[q for q in ui if q['kind']=='radio' and q.get('protecao')]
                self.assertTrue(all(q['pedido']==100 for q in reports))
                self.assertEqual([q['maximo_conferido'] for q in reports[:4]],[False,False,False,True])
                if case=='again':
                    self.assertTrue(reports[5]['maximo_conferido'])
                    self.assertTrue(reports[6]['vinculo_reconfirmado'])
                    self.assertEqual([q['maximo_conferido'] for q in reports[6:10]],[False,False,False,True])
                if case=='sensor':self.assertTrue(all(q['tctl'] is None for q in reports))
    def test_sensor_lost_during_radio_loss(self):self.simulate('sensor')
    def test_new_dropout_after_full(self):self.simulate('again')
    def test_return_services_without_waiting(self):self.simulate('late','curva')
    def test_stop_during_silence_suppresses_exit_writes(self):self.simulate('stop')
    def test_board_change_during_silence(self):self.simulate('board')
    def test_permanent_loss_ends_without_writes(self):self.simulate('late')
