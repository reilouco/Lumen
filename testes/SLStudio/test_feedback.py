"""Resposta da curva e perda de temperatura. Tudo em memória, sem acessar o PC."""
from base64 import b64encode
from dataclasses import replace
from datetime import datetime,timezone
from pathlib import Path
import sys,unittest
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import feedback as f
from slstudio.state import State,Values,ResourceReader
from slstudio.routing import cooling_alert
from slstudio.notices import CoolingNotices
from slstudio.app import App
from slstudio.service import PeriodicFan


def encode(number):
    return b64encode(bytes((number,0,0,0))).decode()


def sample(*,temp=47.5,request=150,returned=149,mb=False):
    return f.reading(dict(cpu=temp,speed=returned,mb=mb),
                     dict(target_fans_pwm=encode(request),fans_pwm=encode(returned)))


def state(value,at=10.,rpm=1100):
    return State(devices=(1,1,1),services=True,board='2 fios',
                 vals=Values(25,34,rpm,47.),updated=at,feedback=value)


class Data(unittest.TestCase):
    def test_real_clock_format_and_expiry(self):
        stamp='2026-12-20T19:08:39.4373155Z'
        t=datetime.fromisoformat(stamp).timestamp()
        for dt in (-.99,0,1.5,4.999):
            self.assertTrue(f.current_resources(stamp,t+dt))
        for dt in (-1.1,5,9999,float('nan')):
            self.assertFalse(f.current_resources(stamp,t+dt))
        for bad in (None,1,True,'','ontem',stamp[:-1],stamp*3):
            self.assertFalse(f.current_resources(bad,t))

    def test_bad_sensor_and_priority(self):
        for t in (None,False,0,4.99,116,'48',float('nan'),float('inf')):
            value=sample(temp=t)
            self.assertTrue(value.cpu_missing)
            self.assertIn('temperatura',cooling_alert(state(value),10).badge)
            self.assertTrue(cooling_alert(state(value,rpm=0),10).urgent)
            for board in ('4+2 pendente','4+2 validado'):
                self.assertIsNone(cooling_alert(replace(state(value),board=board),10))
        for t in (5,53.,115):
            self.assertIsNone(cooling_alert(state(sample(temp=t)),10))

    def test_placa_pelo_dongle(self):
        from slstudio.routing import route
        raw=dict(mb=True,cpu=49,speed=105,recent=True,cpu_fan=833)
        group=dict(target_fans_pwm=encode(105),fans_pwm=encode(105),PWMS=[105])
        v=f.reading(raw,group)
        self.assertTrue(v.relay)
        self.assertIn('CPU_FAN',v.detail)
        self.assertFalse(v.report()['sincronização_PWM_desligada'])
        self.assertIsNone(cooling_alert(state(v),10))
        self.assertIn('dongle',route(state(v),10).title)
        for missing in [dict(cpu_fan=0),dict(cpu_fan=True),dict(speed=6),dict(recent=False)]:
            self.assertIsNone(f.reading(dict(raw,**missing),group))
        for bad in [dict(PWMS=[0]),dict(fans_pwm=encode(6)),dict(target_fans_pwm=encode(0))]:
            self.assertIsNone(f.reading(raw,dict(group,**bad)))
        self.assertTrue(cooling_alert(state(f.reading(dict(raw,cpu=None),group)),10))
    def test_reserved_or_inconsistent_pwm_not_reported(self):
        self.assertIsNone(sample(mb=True))
        self.assertIn('incerta',cooling_alert(state(sample(mb=None)),10).badge)
        for channel in (None,55,True,'!!!!!','/w==','########','!',encode(0),encode(5),encode(6)):
            group=dict(fans_pwm=encode(149),target_fans_pwm=channel)
            self.assertEqual(f.reading(dict(mb=False,cpu=53,speed=149),group).detail,'')
        for reported in (True,148,None):
            self.assertEqual(f.reading(dict(mb=False,cpu=53,speed=reported),
                dict(fans_pwm=encode(149),target_fans_pwm=encode(155))).detail,'')
        self.assertIn('100%',sample(request=255).detail)

    def test_no_extra_queries_and_stale_general_data_removed(self):
        # ResourceReader não é instanciado com a descoberta de hardware.
        fan=ResourceReader.__new__(ResourceReader)
        fan.key='grupo'
        fan.curve=[(0,320),(100,1900)]
        row=dict(Speeds=[1110],PWMS=[149],IsPWMLineOn=False,IsFGOn=False,
                 effect_index=1,fans_pwm=encode(149),target_fans_pwm=encode(150))
        for old in (False,True):
            stamp=datetime.fromtimestamp(0,timezone.utc) if old else datetime.now(timezone.utc)
            resource=dict(LastTime=stamp.isoformat(),CPUTemperature=48.2,
                          GPUTemperature=39,GPULoad=45,CPUFanSpeed=1234)
            # O método de seleção é substituído. Nenhuma descoberta ou conexão.
            def group():
                fan.last_group=row
                return row
            with patch.object(PeriodicFan,'request',side_effect=[resource,False]) as req, \
                 patch.object(PeriodicFan,'status',side_effect=group) as query:
                data=fan.sensors()
            self.assertEqual(query.call_count,1)
            self.assertEqual([x.args[0]['action'] for x in req.call_args_list],
                             ['SystemResource','GetMotherboardRPMSync'])
            value=f.reading(data,fan.last_group)
            self.assertEqual(value.stale,old)
            self.assertEqual(value.cpu_missing,old)
            self.assertEqual(data['rpm'],1110)
            self.assertEqual(data['cpu'],None if old else 48.2)
            self.assertEqual(fan.gpu,(None,None) if old else (39,45))
            if old:self.assertIn('antiga',cooling_alert(state(value),10).badge)
            else:self.assertEqual(value.requested,150)

    def test_gate_requires_recent_healthy_state(self):
        app=Mock()
        good=state(sample())
        with patch('slstudio.routing.time.monotonic',return_value=10.):
            for bad in (state(sample(temp=None)),replace(good,updated=5),
                        replace(good,board='4+2 validado'),replace(good,board='consultando'),
                        state(sample(mb=None)),state(replace(sample(),delayed=True))):
                app.observe.last=bad
                self.assertFalse(App.palette_ready(app))
            app.observe.last=good
            self.assertTrue(App.palette_ready(app))


class Response(unittest.TestCase):
    def test_smoothing_and_stable_values(self):
        monitor=f.Response()
        for i in range(75):
            for low in (150,146,138,150,152):
                value=monitor.update(sample(request=150,returned=low),i*1.6+low/1000)
                self.assertFalse(value.delayed)
        for i in range(30):
            self.assertFalse(monitor.update(sample(request=255,returned=120+i),200+1.6*i).delayed)

    def test_missing_and_healthy_reads_reset_before_next_incident(self):
        behind=sample(request=185,returned=140)
        for stop in (None,sample(),sample(temp=0),sample(mb=None),sample(request=190,returned=145)):
            seq=f.Response()
            for at in (0,1.55,3.10,4.65):out=seq.update(behind,at)
            self.assertTrue(out.delayed)
            seq.update(stop,6.2)
            self.assertFalse(seq.update(behind,7.75).delayed)

    def test_repeated_timestamps_or_large_gap_are_not_evidence(self):
        behind=sample(request=180,returned=145)
        seq=f.Response()
        for at in (0,1.55,3.1,3.1,4.65,6.2,12.,13.55,15.10,14.):
            self.assertFalse(seq.update(behind,at).delayed)

    def test_delayed_response_notice_once_then_escalate_zero(self):
        seq=f.Response()
        n=CoolingNotices(0)
        n.update(state(sample(),1),1)
        notices=[]
        for i in range(10):
            at=3+i*1.55
            value=seq.update(sample(request=190,returned=150),at)
            self.assertEqual(value.delayed,i>=3)
            event=n.update(state(value,at),at)
            if event and event.announce:notices.append(event.alert.badge)
        self.assertEqual(notices,['Confira a resposta da SL'])
        self.assertTrue(n.update(state(value,19,0),19).announce)

if __name__=='__main__':unittest.main()
