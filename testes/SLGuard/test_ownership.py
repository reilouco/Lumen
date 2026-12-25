"""Sessões simuladas. Um concorrente pode aparecer até entre os pedidos de saída."""
import sys,tempfile,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_continuous import ContinuousLink,live,b,FakeReader,FakePort,Unsafe
from test_control import SimRadio,Controller,Temperature


class Ownership(unittest.TestCase):
    def interrupt(self,mode,case):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            link=ContinuousLink('normal')
            link.cycles=110
            record=p/'placa.json'
            busy=denied=changed=shutdown=False
            after=[]
            before=[]
            events=[]
            def exclusive():
                nonlocal denied
                if busy and not denied:
                    denied=True
                    raise Unsafe('Outro programa apareceu')
            def identity():
                return replace(b,channel=1) if changed else b
            class ValidRadio(FakePort):
                def read(self):
                    nonlocal busy
                    r=super().read()
                    if link.n==109 and case=='read':busy=True
                    return r
                def send(self,frames):
                    nonlocal busy
                    if busy or changed or record.exists():
                        raise AssertionError('Tentativa após perda do controle')
                    if shutdown:
                        if case=='fail':raise OSError('Transmissor desligado')
                        after.append(frames[0][21])
                        super().send(frames)
                        if case=='second':busy=True
                    else:super().send(frames)
            def emit(row):
                nonlocal busy,changed,shutdown
                events.append(row)
                if row['kind']!='radio':return
                before.append(row['pedido'])
                if link.n==108 and case=='poll':busy=True
                if link.n==110:
                    shutdown=True
                    if case=='service':busy=True
                    if case=='binding':changed=True
                    if case=='cable':record.write_text('incompleto',encoding='utf-8')
            pre=Mock(return_value=(FakeReader(),[{'rpm':1062}]))
            post=Mock(return_value={'rpm':1060})
            with patch.multiple(live,Broker=lambda:link, RESULT=p/'result.json',
                     save_trace=lambda *a:p/'trace.csv',get_binding=identity,tick=lambda:link.time,
                     validate_live=lambda *a:True,ensure_free=exclusive,observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),
                     ExclusiveRadio=ValidRadio,preflight=pre,bring_back=post,STATE=p,REGISTER=record,proven=lambda *_:True):
                link.pulse=live.PanelPulse()
                with self.assertRaises(Unsafe):
                    live.session(mode,emit,link.stop,pulse=link.pulse)
                self.assertEqual(before[-1],67)
                self.assertEqual(after,[255] if case=='second' else [])
                self.assertTrue(link.closed and ValidRadio.instance.closed)
                self.assertEqual(link.messages[-1],'D')
                self.assertEqual(events[-1]['kind'],'resultado')
                self.assertFalse(events[-1]['confirmed'])
                self.assertEqual(post.call_count,int(mode=='curva'))
                if case in ('read','poll','service','second'):self.assertTrue(denied)
                if case=='fail':self.assertIn('Falha ao pedir máximo',events[-1]['details'])
    def test_conflict_detected_on_poll_or_after_read(self):
        for mode in ('livre','curva'):
            for case in ('read','poll'):
                with self.subTest(mode=mode,case=case):self.interrupt(mode,case)
    def test_new_owner_cable_or_binding_cancels_exit_writes(self):
        for mode in ('livre','curva'):
            for case in ('service','cable','binding','second'):
                with self.subTest(mode=mode,case=case):self.interrupt(mode,case)
    def test_cannot_report_regular_exit_if_max_send_failed(self):
        for mode in ('livre','curva'):self.interrupt(mode,'fail')

    def test_fault_always_requests_new_max_even_at_100_percent(self):
        radio=SimRadio()
        engine=Controller(radio,full_only=False,recover=True)
        for i in range(10):
            t=10+i*.2
            engine.read_step(Temperature(47.,t,i),lambda:t)
        self.assertEqual(set(radio.writes),{255})
        radio.writes.clear()
        _,d=engine.read_step(None,lambda:t+.05)
        self.assertTrue(d.fault)
        self.assertEqual(radio.writes,[255])
        engine.read_step(None,lambda:t+.1)
        self.assertEqual(radio.writes,[255])

    def test_slow_permission_check_never_lowers_duty(self):
        now=0.
        slow=False
        def verify():
            nonlocal now
            if slow:now+=.72
        radio=SimRadio()
        engine=Controller(radio,full_only=False,recover=True,owner_check=verify)
        for i in range(100):
            now+=.2
            engine.read_step(Temperature(47.,now,i),lambda:now)
        self.assertLess(radio.writes[-1],245)
        slow=True
        now+=.2
        _,d=engine.read_step(Temperature(47.,now,100),lambda:now)
        self.assertTrue(d.fault)
        self.assertEqual(radio.writes[-1],255)
    def test_unreadable_registration_does_not_authorize_output(self):
        record=Mock()
        record.lstat.side_effect=PermissionError('Permissão negada')
        with patch.multiple(live,REGISTER=record,get_binding=Mock(),ensure_free=Mock()):
            with self.assertRaises(PermissionError):live.check_owner(b)
            live.ensure_free.assert_not_called()

if __name__=='__main__':unittest.main()
