"""Interpretação do registro da troca de referência. Só pacotes em memória."""
import sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import radio_trace as rt,native_link as lk
from slguard.protocol import Unsafe

def read(wire,stats,pulses,*,cut=0,version=b'SLR9'):
    prefix=bytearray(lk.HEAD.pack(version,3,96,0,0,10400,4500,824,102,40,0,0,0,14,0))
    prefix[49]=60
    prefix[52:60]=(7800).to_bytes(8,'little')
    data=bytes(prefix)+bytes(120+lk.LIGHT.size+lk.FEEDBACK.size)+rt.WIRE.pack(*wire)+rt.DETAIL.pack(*stats)
    data+=rt.PAGES.pack(285,285,0,0,0,0,0,16,5862,1,0,0,0,868,240,811,0,0,0,0)+rt.PULSE.pack(*pulses)
    return lk.unpack(data[:len(data)-cut],0,extended=True,sensor=True,motion=True,feedback=True,rx=True,detail=True,pages=True,pulse=True)

class Transport9(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'EDITION11',False))
        self.enterContext(patch.object(lk,'EDITION10',False))
        self.enterContext(patch.object(lk,'tick_ms',return_value=10420))
        self.wire=[281,0,285,10400,2,2,4,0,234,2,1,2,0,552222968,148,822,824,-1,102,234,40,60,0,0]
        self.stats=[0]*6+[285,0,0,0,0,143,281,0,2,0,4022568368,279822268,703,
                    279824040,824,102,-1,422,279824162,824,102,60,484,279824310,824,102,-1,578,
                    279824367,0,1,156,0,0]
        self.pulses=[135,996,0,59,2,422,1,996]
    def test_receive(self):
        z=read(self.wire,self.stats,self.pulses).rx
        self.assertTrue(z.event()['referencia_atualizada'])
        self.assertIsNone(z.event()['resposta']['pwm_placa'])
        self.assertEqual(z.event()['pwm_intermediario'],60)
        self.assertEqual(z.event()['idade_pwm_intermediario_ms'],156)
        self.assertEqual(z.totals()['sincronizacao']['maior_intervalo_ms'],996)
        self.assertEqual(z.totals()['sincronizacao']['confirmacoes_com_pwm_intermediario'],1)
        self.assertEqual(z.totals()['paginas']['inteiras'],285)
    def test_reject(self):
        for i,k in ((27,-1),(27,0),(32,30),(19,0),(28,600),(34,0),(37,1201)):
            values=self.stats.copy();values[i]=k
            with self.subTest(field=i),self.assertRaises(Unsafe):read(self.wire,values,self.pulses)
        for kw in (dict(cut=1),dict(version=b'SLR8')):
            with self.assertRaises(Unsafe):read(self.wire,self.stats,self.pulses,**kw)
    def test_legacy(self):
        with patch.object(lk,'EDITION9',True),patch.object(lk,'EDITION8',False):
            p=lk.Pipe(142,'servico')
            self.assertTrue(p.pulse and p.pages and p.detail and p.rx and p.sensor and p.feedback and p.motion)
            self.assertFalse(lk.Pipe(142,'servico',pages=True).pulse)
            with self.assertRaises(Unsafe):lk.Pipe(142,'servico',pages=False,pulse=True)
        with patch.object(lk,'EDITION9',False),patch.object(lk,'EDITION8',True):
            self.assertFalse(lk.Pipe(142,'servico').pulse)
    def test_serialize(self):
        reported=read(self.wire,self.stats,self.pulses)
        trail=rt.RadioTrail()
        self.assertFalse(trail.take(reported,0))
        self.assertTrue(trail.take(reported,8))
        summary=trail.summary(reported)
        self.assertEqual(summary['contadores_do_servico']['sincronizacao']['pulsos'],135)
        self.assertEqual(summary['ultimo_no_servico']['pwm_intermediario'],60)

