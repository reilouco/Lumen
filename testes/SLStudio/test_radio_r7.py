"""Transporte da SL em memória. Sem USB, sem sensor, sem sessão externa."""
import sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import radio_trace as rt,native_link as lk
from slguard.protocol import Unsafe

def read(wire,stats):
    prefix=bytearray(lk.HEAD.pack(b'SLR7',3,96,0,0,10400,4500,823,102,40,0,0,0,14,0))
    prefix[49]=60
    prefix[52:60]=(7800).to_bytes(8,'little')
    data=bytes(prefix)+bytes(120+lk.LIGHT.size+lk.FEEDBACK.size)+rt.WIRE.pack(*wire)+rt.DETAIL.pack(*stats)
    return lk.unpack(data,0,extended=True,sensor=True,motion=True,feedback=True,rx=True,detail=True)

class Transport(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'EDITION11',False))
        self.enterContext(patch.object(lk,'EDITION10',False))
        self.enterContext(patch.object(lk,'EDITION9',False))
        self.enterContext(patch.object(lk,'tick_ms',return_value=10420))
        self.enterContext(patch.object(lk,'EDITION8',False))
        self.wire=[26,1,29,10400,1,1,2,0,429,1,1,2,0,-548399849,287,820,823,60,102,429,40,60,0,0]
        self.stats=[0]*6+[27,0,0,3,1,4,0,0,1,0,548409852,7000,1600,
            10003,824,102,60,444,10180,822,102,60,557,10467,823,102,60,737,10814,-12,1,820,0,0]

    def test_epoch(self):
        self.assertEqual(rt.DETAIL.size,160)
        z=read(self.wire,self.stats).rx
        self.assertTrue(z.event()['referencia_atualizada'])
        self.assertEqual(z.event()['leituras'][-1]['tick'],10467)
        self.assertEqual(z.totals()['transporte']['tamanhos_validos'],{'448':27})
        self.assertEqual(z.totals()['transporte']['novas_referencias'],1)
        self.assertEqual(z.totals()['transporte']['blocos_residuais'],3)

    def test_version(self):
        self.stats[36]=0
        self.stats[19:24]=[0]*5
        self.stats[27]=-1
        self.stats[29:36]=[0]*7
        self.wire[8:15]=[156,3,1,1,320,0,890]
        self.wire[17]=-1
        self.wire[19]=156
        event=read(self.wire,self.stats).rx.event()
        self.assertIsNone(event['resposta']['pwm_placa'])
        self.assertTrue(event['versao_no_lugar_do_pwm'])
        self.assertTrue(event['leituras'][1]['versao'])
        self.assertIsNone(event['leituras'][0])

    def test_boundaries(self):
        for i,k in ((36,0),(36,2),(34,0),(19,100),(30,5000),(27,-2),(37,-2),(38,513),(39,12)):
            v=self.stats.copy();v[i]=k
            with self.subTest(field=i,value=k),self.assertRaises(Unsafe):read(self.wire,v)

    def test_current(self):
        with patch.object(lk,'EDITION7',True),patch.object(lk,'EDITION6',False):
            p=lk.Pipe(142,'servico')
            self.assertTrue(p.rx and p.detail and p.sensor and p.feedback and p.motion)
            self.assertFalse(lk.Pipe(142,'servico',rx=True).detail)
            with self.assertRaises(Unsafe):lk.Pipe(142,'servico',rx=False,detail=True)
        with patch.object(lk,'EDITION7',False),patch.object(lk,'EDITION6',True):
            self.assertFalse(lk.Pipe(142,'servico').detail)
