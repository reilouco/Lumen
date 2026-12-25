"""Contrato R10 da SL. Apenas respostas sintéticas em memória."""
import sys,unittest
from unittest.mock import patch
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import native_link as lk, radio_trace as rt,fan_status
from slguard.protocol import Unsafe

def wire(heat=7000,guard=70,header=60,aim=179,pwm=179,pct=70,phase=3):
    prefix=bytearray(lk.HEAD.pack(b'SLRA',phase,96,0,0,22000,heat,1360,pwm,pct,0,0,0,45,0))
    prefix[49]=header
    prefix[52:60]=(7800).to_bytes(8,'little')
    return (bytes(prefix)+bytes(120+lk.LIGHT.size+lk.FEEDBACK.size+rt.WIRE.size+
             rt.DETAIL.size+rt.PAGES.size+rt.PULSE.size)+bytes((aim,guard,32,10)))

def read(data):
    return lk.unpack(data,0,extended=True,sensor=True,motion=True,feedback=True,
                     rx=True,detail=True,pages=True,pulse=True,curve=True)

class Protection10(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'tick_ms',return_value=22123))
        self.enterContext(patch.object(lk,'EDITION10',True))
    def test_numeric(self):
        self.assertTrue(lk.Pipe(142,'servico').curve)
        self.assertFalse(lk.Pipe(142,'servico',pulse=True).curve)
        with self.assertRaises(Unsafe):lk.Pipe(142,'servico',pulse=False,curve=True)
        x=read(wire())
        self.assertTrue(x.confirmed_relay)
        self.assertEqual(fan_status.view(x).fields,('24%','70%','70%','1360'))
        self.assertIn('piso 70%',fan_status.view(x).note)
        self.assertTrue(x.ready)
        trail=rt.RadioTrail()
        trail.take(x,1)
        self.assertEqual(trail.summary(x)['curva_ativa']['retornos'],1)
        self.assertEqual(trail.summary(x)['agora']['contagens_cpu_fan'],[32,10])
    def test_higher_request_and_protection(self):
        high=read(wire(header=216,aim=216,pct=85,pwm=216))
        self.assertTrue(high.confirmed_relay)
        self.assertIn('placa',fan_status.view(high).note)
        self.assertFalse(read(wire(pwm=102)).confirmed_relay)
        alert=read(wire(8000,100,60,255,255,100,6))
        self.assertFalse(alert.ready)
        self.assertIn('80 °C',fan_status.view(alert).note)
        cooling=read(wire(4800,55,60,140,140,55))
        self.assertTrue(cooling.confirmed_relay)
        self.assertIn('55%',fan_status.view(cooling).note)
    def test_declined(self):
        for b in (wire(guard=255),wire(guard=39),wire(guard=71),wire(aim=102,pct=40),
                  wire(pct=72),wire()[:-1],wire()+bytes(1),wire()[:-2]+bytes((128,10))):
            with self.assertRaises(Unsafe):read(b)

