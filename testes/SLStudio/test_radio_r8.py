"""Teste local de protocolo. Sem consultas ao dongle nem mudanças no serviço."""
import sys,unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import radio_trace as rt,native_link as lk
from slguard.protocol import Unsafe

def read(stats,version=b'SLR8',cut=0):
    prefix=bytearray(lk.HEAD.pack(version,3,96,0,0,10400,4500,823,102,40,0,0,0,14,0))
    prefix[49]=60
    prefix[52:60]=(7800).to_bytes(8,'little')
    data=bytes(prefix)+bytes(120+lk.LIGHT.size+lk.FEEDBACK.size)+rt.WIRE.pack(25,1,29,*([0]*21))
    data+=rt.DETAIL.pack(*([0]*6+[26]+[0]*33))+rt.PAGES.pack(*stats)
    return lk.unpack(data[:len(data)-cut],0,extended=True,sensor=True,motion=True,feedback=True,rx=True,detail=True,pages=True)

class Transport8(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'EDITION11',False))
        self.enterContext(patch.object(lk,'EDITION10',False))
        self.enterContext(patch.object(lk,'EDITION9',False))
        self.enterContext(patch.object(lk,'tick_ms',return_value=10420))
        self.stats=[29,26,2,0,1,0,0,103,7125,1,1,0,2,826,18,811,1,2,3,4]
    def test_stats(self):
        self.assertEqual(rt.PAGES.size,80)
        totals=read(self.stats).rx.totals()
        self.assertEqual(totals['transporte']['tamanhos_validos'],{'448':26})
        z=totals['paginas']
        self.assertEqual(z['pedidos_antecipados'],29)
        self.assertEqual(z['maior_cpu_na_curva_c'],71.25)
        self.assertEqual(z['menor_rpm_piso'],811)
        self.assertEqual([z[k] for k in ('picos_temperatura','picos_placa','picos_protecao','retomadas_no_maximo')],[1,2,3,4])
    def test_range(self):
        for i,k in ((8,18000),(15,4096),(13,4096),(16,2**32-1)):
            values=self.stats.copy();values[i]=k
            with self.subTest(field=i),self.assertRaises(Unsafe):read(values)
        with self.assertRaises(Unsafe):read(self.stats,version=b'SLR7')
        with self.assertRaises(Unsafe):read(self.stats,cut=1)
    def test_versions(self):
        with patch.object(lk,'EDITION8',True),patch.object(lk,'EDITION7',False):
            p=lk.Pipe(142,'servico')
            self.assertTrue(p.pages and p.rx and p.detail and p.sensor and p.feedback and p.motion)
            self.assertFalse(lk.Pipe(142,'servico',rx=True).pages)
            self.assertFalse(lk.Pipe(142,'servico',detail=True).pages)
            with self.assertRaises(Unsafe):lk.Pipe(142,'servico',detail=False,pages=True)
        with patch.object(lk,'EDITION8',False),patch.object(lk,'EDITION7',True):
            self.assertFalse(lk.Pipe(142,'servico').pages)
    def test_explanation(self):
        from slstudio import fan_status
        from types import SimpleNamespace as Stub
        recent=read(self.stats)
        v=Stub(board_min=60,board_max=60,latest=recent,transfers=Stub(recheck=None,last_recheck=None))
        note=fan_status.details(Stub(summary='',advice='',modified='',pwm=()),v)
        self.assertIn("temperatura 1, placa 2, proteção 3, reconexão 4",note)
        self.assertIn("26 páginas completas",note)
    def test_current_frame(self):
        z=read(self.stats)
        trail=rt.RadioTrail()
        self.assertFalse(trail.take(z,10))
        self.assertTrue(trail.take(z,18))
        self.assertEqual(trail.summary(z)['contadores_do_servico']['paginas']['inteiras'],26)

