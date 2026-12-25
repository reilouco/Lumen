"""Relógio, isolamento e troca de perfil em memória, sem abrir dispositivos."""
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch, Mock
import threading, unittest, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_rgbstream import B, INIT, FRAMES, PROFILE, Virtual, observed, Tune, HERE, ref
from slstudio import radio as r, rgbstream as v, rgbcodec as c, wire
from slguard import windows as w
from slguard.protocol import clock_packet, speed, Reading, Unsafe


def phase_sample():
    # Varre a janela de um quadro em passos de um pulso. As duas
    # transações têm 2 ms e o relógio de referência está no seu centro.
    new_errors = old_errors = 0
    for i in range(50):
        base = 32000 + i
        anchor = v.Anchor.from_queries((base-400,19.749,19.751),(base,19.999,20.001))
        # A coleta da fila acrescenta mais 12 ms após a resposta.
        delayed = v.Anchor(base,20.013)
        for size in (4,6,8):
            for reference, old in ((anchor,False),(delayed,True)):
                burst, _ = v.Batch(FRAMES[:size],20.5,PROFILE).command(reference,20.5,.1)
                raw = c.decode(B,burst.packets(B)).pixels()
                first = (base + 960) // 50 % size
                result = raw[first*120:] + raw[:first*120]
                if result != b''.join(FRAMES[:size]):
                    if old: old_errors += 1
                    else: new_errors += 1
    return dict(casos=150, espera_simulada_depois_da_resposta_ms=12,
                inicio_deslocado_antes=old_errors, inicio_deslocado_agora=new_errors)


class Phase(unittest.TestCase):
    def test_midpoint_excludes_drain_and_tail(self):
        now = 20.
        seen = []
        class Memory:
            def _out(self, payload):
                nonlocal now
                now += .001
            def _read(self, ms):
                nonlocal now
                seen.append(ms)
                now += (.001 if ms == 100 else ms / 1000)
                return b'answer' if ms == 100 else b''
        with patch.object(w,'time',SimpleNamespace(monotonic=lambda:now)):
            ans,a,z = w._Port.query(Memory(),b'question',64,timed=True)
            self.assertEqual(ans,b'answer')
            self.assertEqual(seen,[5,100,12])
            self.assertAlmostEqual(a,20.005)
            self.assertAlmostEqual(z,20.007)
            self.assertAlmostEqual(now,20.019)
            self.assertAlmostEqual(v.Anchor.from_queries((1600,a,z),(2000,20.25,20.26)).at,20.006)
            self.assertEqual(w._Port.query(Memory(),b'question',64),ans)

    def test_faster_sample_when_consistent(self):
        fast = (0xffffff60,19.999,20.001)
        slow = (240,20.246,20.254)
        a = v.Anchor.from_queries(fast,slow)
        self.assertEqual(a.tick,fast[0])
        self.assertEqual(a.position(20.25),240//50)
        self.assertEqual(v.Anchor.from_queries(fast,(590,*slow[1:])).tick,590)
        self.assertEqual(v.Anchor.from_queries((400,20,20.01),(800,20.253,20.255)).tick,800)
        for bad in ((2,20.,20.1),(8,21.,20.5),(1,20.2,20.201),(8,21.,float('nan'))):
            with self.assertRaises(Unsafe):
                v.Anchor.from_queries(fast,bad)

    def test_sweep(self):
        sample = phase_sample()
        self.assertEqual(sample['inicio_deslocado_agora'],0)
        self.assertGreater(sample['inicio_deslocado_antes'],0)


class Synchronization(unittest.TestCase):
    def setUp(self):
        self.now=100.
        self.stop=threading.Event()
        self.tx=Mock()
        self.effects=[]
        self.burst=v.Burst.build(FRAMES,0)
        self.row=Reading(B,123,1150,144,0x30,self.burst.key)
        self.pulse=r.AnimationClock(B,self.stop,clock=lambda:self.now,sleep=lambda _:None)

    def test_no_broadcast_on_coexistence_or_stale_tick(self):
        device=Virtual()
        probe=r.BoardProbe(device,B,clock=lambda:self.now)
        raw=device.query(r.RX_QUERY,512)
        with patch.object(device,'query',return_value=raw):
            probe.read()
            self.assertTrue(probe.alone)
            probe.read()
            self.assertFalse(probe.alone)
        fresh=device.query(r.RX_QUERY,512)
        other=bytes([2,0,0,0,0,7,2,0,0,0,0,8])+raw[16:]
        with patch.object(device,'query',return_value=b'\x10\x02'+fresh[2:]+other):
            probe.read()
            self.assertFalse(probe.alone)

    def test_only_clock_is_allowed(self):
        for bad in [speed(B,100),speed(B,70),clock_packet(replace(B,channel=2))]:
            with patch.object(r,'clock_packet',return_value=bad), self.assertRaises(Unsafe):
                self.pulse.sync(self.tx,self.row,self.burst)
        for index in (3,17,18,19,68,255):
            bad=bytearray(b''.join(clock_packet(B)))
            bad[index]^=1
            invalid=tuple(bytes(bad[i:i+64]) for i in range(0,256,64))
            with patch.object(r,'clock_packet',return_value=invalid), self.assertRaises(Unsafe):
                self.pulse.sync(self.tx,self.row,self.burst)
        for badrow in (replace(self.row,who=replace(B,channel=2)),replace(self.row,effect=INIT.key),
                       replace(self.row,flags=0),replace(self.row,flags=0x70)):
            with self.assertRaises(Unsafe):
                self.pulse.sync(self.tx,badrow,self.burst)
        self.tx._out.assert_not_called()

    def test_no_repetition_after_stop(self):
        def sync(row):
            self.pulse.sync(self.tx,row,self.burst)
        self.pulse.sync(self.tx,self.row,INIT)
        self.tx._out.assert_not_called()
        sync(self.row)
        self.now+=.999
        fresh=replace(self.row,tick=130)
        sync(fresh)
        self.now+=.002
        sync(self.row)
        self.assertEqual([x.args[0] for x in self.tx._out.call_args_list],list(clock_packet(B)))
        sync(fresh)
        self.now+=1.2
        self.stop.set()
        sync(replace(fresh,tick=190))
        self.assertEqual(self.tx._out.call_count,8)

    def track(self, feed):
        selector=Mock()
        selector.read.return_value=(((5,6,7),)*40,Tune())
        track=r.Tracking(B,INIT,selector,Mock(),clock=lambda:self.now,feed=feed,animation_clock=self.pulse,
                         writer=lambda tx,b,e,original:self.effects.append(e))
        track.accept(replace(self.row,effect=INIT.key))
        track.present(None,self.burst,None)
        self.now+=.25
        return track

    def test_leave_video_no_pulse_and_restore(self):
        feed=Mock(active=True)
        feed.next.return_value=None
        track=self.track(feed)
        track.advance(self.tx,self.row,alone=True)
        static=wire.Effect.live(((5,6,7),)*40)
        track.advance(self.tx,replace(self.row,effect=static.key),closing=True,alone=True)
        track.advance(self.tx,replace(self.row,effect=INIT.key),closing=True,alone=True)
        self.assertEqual(self.effects,[self.burst,static,INIT])
        self.assertFalse(track.need_restore)
        self.tx._out.assert_not_called()

    def test_failed_or_pending_source_never_keeps_old_animation_alive(self):
        for result in (ValueError('Sem imagem'), v.HOLD,
                       (v.Burst.build(FRAMES,1),None)):
            feed=Mock(active=True)
            feed.next.side_effect=[result]
            feed.valid.return_value=False
            track=self.track(feed)
            track.advance(self.tx,self.row,alone=True)
        feed=Mock(active=True)
        feed.next.return_value=(v.Burst.build(FRAMES,2),None)
        feed.valid.return_value=True
        self.track(feed).advance(self.tx,self.row,alone=False)
        self.tx._out.assert_not_called()

    def test_discard_queued_frames_after_switch(self):
        profile=PROFILE
        sel=SimpleNamespace(source=SimpleNamespace(index=0),options=lambda:(Tune(),1))
        feed=v.Feed(sel,lambda:profile,ref,clock=lambda:self.now)
        feed.thread=Mock()
        self.assertIs(feed.next(),v.HOLD)
        for i,frame in enumerate(FRAMES):
            feed.window.collect(self.now+(i-7)/32,observed(frame),PROFILE,Tune())
        self.assertIsNotNone(feed.window.ready)
        profile=None
        self.assertIsNone(feed.next())
        self.assertFalse(feed.window.frames)
        profile=PROFILE
        self.assertIs(feed.next(),v.HOLD)
        for i,frame in enumerate(FRAMES):
            feed.window.collect(self.now+(i-7)/32,observed(frame),PROFILE,Tune())
        cmd,_=feed.next()
        self.assertIsInstance(cmd,v.Burst)
        self.assertTrue(feed.valid())
        profile=None
        self.assertFalse(feed.valid())
        feed.close()

    def test_during_usb_pulse_profile_change_drops_new_video(self):
        feed=Mock(active=True)
        feed.next.return_value=(v.Burst.build(FRAMES,1),None)
        feed.valid.side_effect=[True,False]
        track=self.track(feed)
        track.advance(self.tx,self.row,alone=True)
        self.assertEqual(self.tx._out.call_count,4)
        self.assertEqual(self.effects,[self.burst])


if __name__=='__main__':
    report=dict(tipo='Simulação da fase em memória. Sem medição óptica ou acesso ao rádio.',**phase_sample())
    print(json.dumps(report,ensure_ascii=False,indent=2))
    (HERE/'sincronia-rgb.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
