"""R6 · sem abrir USB, pipes, processos de controle ou sensores."""
import sys,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import radio_trace as rt,native_link as lk
from slguard.protocol import Unsafe

def read(*fields):
    prefix=bytearray(lk.HEAD.pack(b'SLR6',3,96,0,0,10400,4500,823,102,40,0,0,0,14,0))
    prefix[49]=60
    prefix[52:60]=(7800).to_bytes(8,'little')
    return lk.unpack(bytes(prefix)+bytes(120+lk.LIGHT.size+lk.FEEDBACK.size)+rt.WIRE.pack(*fields),
                     0,extended=True,sensor=True,motion=True,feedback=True,rx=True)

class TestRadio(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'tick_ms',return_value=10420))
        self.base=[25,1,26]+[0]*21
        self.drop=[26,1,28,10400,1,1,1,0,99,1,1,1,0,-32811,860,820,823,60,102,99,40,60,0,0]

    def test_exact(self):
        r=read(*self.drop)
        self.assertTrue(r.ready and r.rx.saved==1 and r.rx.failures==0)
        self.assertEqual(r.rx.event()['desvio_ticks'],-32811)
        self.assertEqual(r.rx.event()['antes']['rpm'],820)
        self.assertEqual(r.rx.event()['resposta']['pwm_placa'],60)
        self.assertEqual(r.rx.event()['resposta']['pwm'],102)
        self.assertIsNone(read(*self.base).rx.event())

    def test_reject(self):
        for i,k in ((4,0),(5,2),(6,3),(7,-1),(8,3),(9,14),(10,9),(11,4),(12,514),
                    (14,0),(15,4100),(16,500),(17,0),(18,256),(19,400),(20,105),(21,-4),(22,-1),(23,19)):
            with self.subTest(field=i):
                v=self.drop.copy();v[i]=k
                with self.assertRaises(Unsafe):read(*v)

    def test_limit(self):
        z=rt.RadioTrail()
        self.assertFalse(z.take(read(*self.base),0))
        self.assertFalse(z.take(read(*self.base),6.98))
        self.assertTrue(z.take(read(*self.base),7.1))
        self.assertFalse(z.take(read(*self.base),66))
        self.assertTrue(z.take(read(*self.base),67.2))
        self.assertFalse(z.take(read(*self.drop),68))
        self.assertTrue(z.take(read(*self.drop),68.5))
        r=replace(read(*self.drop),when=13500,rpm=809)
        self.assertFalse(z.take(r,71))
        self.assertTrue(z.take(r,71.5))
        v=z.summary(r)
        self.assertEqual(len(v['eventos']),1)
        self.assertEqual(v['eventos'][0]['depois']['rpm'],809)
        self.assertEqual(v['falhas_de_radio_observadas'],0)
        self.assertEqual(v['ciclos_em_100'],0)

    def test_bounded_and_gaps(self):
        z=rt.RadioTrail()
        r=read(*self.base);z.take(r,0)
        for k in range(1,21):
            rr=replace(r,rx=replace(read(*self.drop).rx,sequence=k,saved=k,tries=k+1))
            z.take(rr,5*k)
        self.assertEqual(len(z.events),12)
        z.take(replace(rr,when=10405,phase=5),101)
        z.take(replace(rr,when=10405,phase=5),101.2)
        z.take(replace(rr,when=10408,phase=4,pct=100),101.3)
        self.assertEqual(z.gaps,1)
        self.assertEqual(z.nmax,1)

    def test_service_versions(self):
        with patch.object(lk,'EDITION11',False),patch.object(lk,'EDITION10',False),patch.object(lk,'EDITION9',False),patch.object(lk,'EDITION8',False),patch.object(lk,'EDITION7',False),patch.object(lk,'EDITION6',False),patch.object(lk,'EDITION5',True):
            self.assertFalse(lk.Pipe(142,'servico').rx)
        with patch.object(lk,'EDITION6',True):
            p=lk.Pipe(142,'servico')
            self.assertTrue(p.rx and p.feedback and p.motion and p.sensor and p.extended)
            self.assertFalse(lk.Pipe(142,'servico',extended=True).rx)
            with self.assertRaises(Unsafe):lk.Pipe(142,'servico',feedback=False,rx=True)

