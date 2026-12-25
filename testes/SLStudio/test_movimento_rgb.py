"""RGB, diagnóstico e compatibilidade entre as versões. Sem ligação física."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import resident,native_link as link
from slstudio.session_stats import Transfers
from slstudio.light_recovery import LightRecovery
from slguard.protocol import Unsafe

def encode(reason=0,active=1,pending=2,changes=119,echoes=4):
    prefix=bytearray(link.HEAD.pack(b'SLR4',3,102 if reason else 100,0,0,10400,4500,950,110,43,5,33,500,40,25))
    prefix[49]=110
    prefix[50]=121
    prefix[51]=112
    prefix[52:60]=(8800).to_bytes(8,'little')
    return bytes(prefix)+bytes((4,2,6))*40+link.LIGHT.pack(
        reason,active,0,pending,2,5,1,133,91,int(bool(reason)),15,6800,10300,10620,1,changes,0,252,echoes,0)

def decode(buf):
    return link.unpack(buf,0,extended=True,sensor=True,motion=True)

class TestMotion(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(link,'tick_ms',return_value=10420))
    def test_scoped(self):
        r=decode(encode())
        self.assertTrue(r.ready and r.focused and r.relay)
        self.assertEqual(len(r.pixels),120)
        self.assertEqual((r.gap,r.delay,r.frames,r.submitted),(7,500,33,121))
        self.assertEqual((r.motion.echoes,r.motion.batches,r.motion.max_age),(4,15,91))
        with self.assertRaises(Unsafe):link.unpack(encode(),0,extended=True,sensor=True)
        for bad in [encode(9),encode(0,2),encode(0,1,7),encode(changes=121),encode(echoes=16),encode()[:-1]]:
            with self.assertRaises(Unsafe):decode(bad)
    def test_confirmed_and_transferred(self):
        log=Transfers()
        r=decode(encode())
        log.see(r,NS(),2.,'Curva ativa')
        info=log.summary()['movimento_rgb']
        self.assertEqual(info['fps_usb'],32.)
        self.assertEqual(info['fps_com_mudanca'],31.73)
        self.assertEqual(info['lotes_com_eco'],4)
        self.assertIn('USB 32,0',log.rates(2.))
        log.see(decode(encode(5,0)),NS(),2.5,'Curva ativa')
        summary=log.summary()
        self.assertIn('prazo',summary['ultima_pausa_rgb']['motivo'])
        self.assertIn('Relógio',summary['ultima_ocorrencia'])
        self.assertEqual(len(summary['historico_rgb']),1)
        self.assertNotIn('pixels',str(summary))
    def test_conflict_requires_deliberate_action(self):
        for reason in (2,3):
            recover=LightRecovery()
            blocked=decode(encode(reason,0,echoes=0))
            for t in (3.,4.,5.):
                self.assertFalse(recover.wants(t,blocked,NS(index=0)))
    def test_recover_confirmed_motion_only_once(self):
        q=LightRecovery()
        f=NS(age=0,pid=90,data=bytes(120),seq=120)
        src=NS(index=0,status=lambda:(f,60.,''))
        r=decode(encode(2,0))
        self.assertFalse(q.wants(10.4,r,src))
        with patch.object(link,'tick_ms',return_value=11100):
            f.seq+=2
            r=replace(r,when=11100)
            self.assertTrue(q.wants(11.1,r,src))
            q.requested(11.1,True)
            f.seq+=2
            self.assertFalse(q.wants(16.1,r,src))
            self.assertFalse(q.wants(20.1,r,src))
    def test_new_feedback_does_not_replace_known_external_effect(self):
        raw=bytearray(encode(2,0))
        raw[3]=53
        more=link.FEEDBACK.pack(2,3,1,1,5,0,1300,1,0,0,119,15,4,0,6800,10300)
        r=link.unpack(bytes(raw)+more,0,extended=True,sensor=True,motion=True,feedback=True)
        self.assertEqual(len(r.pixels),120)
        self.assertEqual(r.feedback.summary()['desconhecidos_baixos'],5)
        self.assertEqual(r.feedback.summary()['padrao_zero'],2)
        q=LightRecovery()
        src=NS(index=0)
        self.assertFalse(q.wants(10.4,r,src))
        with self.assertRaises(Unsafe):
            link.unpack(raw,0,extended=True,sensor=True,motion=True,feedback=True)
        with self.assertRaises(Unsafe):
            link.unpack(raw+link.FEEDBACK.pack(2,3,1,1,5,0,1300,1,0,0,121,15,4,0,6800,10300),
                        0,extended=True,sensor=True,motion=True,feedback=True)
    def test_title_during_motion_does_not_paint_a_still(self):
        from slstudio.color import Tune
        c=resident.Cadence()
        c.feedback=True
        f=NS(age=1,pid=90,data=bytes(120))
        src=NS(index=0,status=lambda:(f,60.,''))
        victim=resident.Frames()
        t=Tune()
        def step(now,k,name):
            f.data=bytes((k,0,0))*40
            return victim.take(now,src,lambda:(t,1),lambda:name,c)
        self.assertEqual(len(step(15.,0,'a')),120)
        self.assertIsNone(step(15.09,36,'a'))
        self.assertIsNone(step(15.13,42,'b'))
        data=None
        for k in range(1,8):
            data=step(15.13+k/32,42+k*4,'b')
        self.assertEqual(len(data),960)
        self.assertEqual(data[0],11)
    def test_final_static_needs_confirmation_and_one_write(self):
        track=Transfers()
        reply=decode(encode(0,0,pending=0))
        fb=link.Feedback(0,0,0,0,0,0,16000,0,0,0,119,15,4,1,6800,10300)
        event=replace(reply,feedback=fb)
        track.see(event,NS(),2.,'Curva ativa')
        self.assertFalse(track.summary()['cor_fixa_confirmada'])
        self.assertTrue(track.changes(2.))
        final=replace(event,flags=108,feedback=replace(fb,attempts=0))
        track.see(final,NS(),2.45,'Curva ativa')
        self.assertTrue(track.summary()['cor_fixa_confirmada'])
        self.assertEqual(track.summary()['ultimo_retorno_fixo']['apos_lotes'],15)
        self.assertFalse(track.changes(3.))
        self.assertTrue(track.changes(7.5))
        track.see(final,NS(),8.,'Curva ativa')
        self.assertFalse(track.changes(13.))
    def test_alignment_preserves_idle(self):
        c=resident.Cadence()
        r=decode(encode())
        c.observe(10.420,r,None)
        self.assertAlmostEqual(c.ahead(10.530),.090)
        self.assertTrue(c.allows(10.530))
        self.assertGreater(c.step(10.530),1/32)
        self.assertLess(c.step(10.58),1/32)
        self.assertLessEqual(abs(c.step(10.58)-1/32),.00151)
        c.observe(10.530,r,bytes(120))
        self.assertAlmostEqual(c.period,.440)
        c.observe(10.54,replace(r,flags=102),None)
        self.assertFalse(c.synced)

if __name__=='__main__':unittest.main()
