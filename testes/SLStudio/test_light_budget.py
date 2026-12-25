"""Confirmação das cores com arquivo temporário e relógio simulado."""
from pathlib import Path
from unittest.mock import patch
import sys, tempfile, unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'outputs'))
from slstudio import display, radio, service as s

class Clock:
    def __init__(self):self.t=0.
    def now(self):return self.t
    def sleep(self,delay):
        assert delay>=0
        self.t+=delay


class Lamp:
    LIGHT_ACK_STEPS=s.LightingOnlyFan.LIGHT_ACK_STEPS
    mac='SL'
    def __init__(self,ready=.89,partial=20.):
        self.clock=Clock()
        self.ready=ready
        self.partial=partial
        self.calls=0
        self.fired=0
        self.stored=[dict(Scope=2,Speed=0,Brightness=64,Direction=0,SLV3Mode=3,
                          MacStr=self.mac,FanCount=1,LedNum=40,Color=[dict(R=26,G=70,B=10,A=255)])]
    def check_lighting(self):pass
    def status(self):
        if self.fired:self.calls+=1
        t=self.clock.t
        return dict(changingEffect=self.partial<=t<self.ready,Speeds=[1124],
                    effect_index=2 if self.fired and t>=min(self.ready,self.partial) else 1)
    def apply(self,b):
        self.fired+=1
        self.stored=s.old.combine(self.stored,b)
        return True
    def effect(self):
        return {'effect_index':2 if self.fired else 1}

class SlowLamp(Lamp):
    LIGHT_ACK_STEPS=(.075,)


def trial(fan):
    with tempfile.TemporaryDirectory() as root:
        loc=Path(root)
        with patch.dict(s.old.Session.commit.__globals__,
                        dict(NOW=fan.clock.now,time=fan.clock,actions=lambda f:f.stored,
                             PENDING=loc/'luz.json',LEGACY=loc/'antigo.json')):
            session=s.old.Session(fan)
            commands=s.commands(session.base,((1,2,3),(66,115,78)))
            result=session.commit(commands)
    return session,result

class Cases(unittest.TestCase):
    def test_slow_down(self):
        for delay in (.075,.2,.4,.7,.89,1.15,1.62,2.1,4.7):
            fast=Lamp(delay)
            old=SlowLamp(delay)
            a,eff=trial(fast)
            b,_=trial(old)
            self.assertEqual(eff,{'effect_index':2})
            self.assertEqual((a.count,fast.fired),(1,2))
            self.assertLessEqual(fast.calls,old.calls)
            if delay>=.7:self.assertLessEqual(fast.calls/old.calls,.60)
            self.assertGreaterEqual(fast.clock.t,delay)
            self.assertLessEqual(fast.clock.t,delay+.251)
    def test_partial(self):
        fan=Lamp(.96,.18)
        a,_=trial(fan)
        self.assertAlmostEqual(a.rtt,.19)
        self.assertGreaterEqual(fan.clock.t,.96)
        self.assertLess(fan.clock.t,1.04)
    def test_no_confirmation(self):
        fan=Lamp(9.)
        with self.assertRaisesRegex(RuntimeError,'não confirmou'):
            trial(fan)
        self.assertLessEqual(fan.clock.t,7.)
        self.assertEqual(fan.fired,2)
    def test_inventory(self):
        with patch.object(display,'service_state',return_value='ausente'),\
                patch.object(display,'find_processes',side_effect=lambda ns:[1] if len(set(ns))==9 else []) as finder:
            with self.assertRaisesRegex(ValueError,'Outro programa'):display.check_idle()
            finder.assert_called_once()
        with patch.object(radio,'ensure_free'),patch.object(radio,'find_processes',return_value=[12]) as finder:
            with self.assertRaisesRegex(ValueError,'outros aplicativos'):radio.check_idle()
            finder.assert_called_once()
        with patch.object(display,'service_state',return_value='ativo'),patch.object(display,'find_processes') as finder:
            with self.assertRaisesRegex(ValueError,'ainda pode'):display.check_idle()
            finder.assert_not_called()

