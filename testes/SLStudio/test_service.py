"""Sessão de duas zonas inteira, sem hardware, API do serviço ou área de trabalho."""
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch, Mock
import sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import sync as y,service as s,color as c
from slguard.protocol import Unsafe

class Stop:
    def __init__(self):self.stopped=False
    def is_set(self):return self.stopped
    def wait(self,_):pass

class Session:
    def __init__(self,fan):
        self.base=[dict(Scope=0,Brightness=64),dict(Scope=1,Brightness=32)]
        self.current=[]
        self.count=0;self.rtt=.080;self.last_index=None;self.active=False
        self.events=[]
    def guard(self):pass
    def commit(self,cmds):
        self.events.append(('send',cmds));self.active=True;self.count+=1
        self.last_index=1
        for cmd in cmds:self.current=s.old.combine(self.current,cmd)
        active=sorted(self.current,key=lambda cmd:-cmd['Scope'])
        pair=tuple(s.old.rgb(cmd['Color'][0]) for cmd in active)
        return s.predicted(pair,tuple(cmd['Brightness'] for cmd in active))
    def restore(self):
        if self.active:self.events.append(('restore',))
        self.current=[]
        self.active=False

class Service(unittest.TestCase):
    def test_mask_report_does_not_confuse_40_inputs_with_two_groups(self):
        for on,expected in [([3,4,5],24),(list(range(1,13)),24),([38,39,40],16),([1,35],40)]:
            px=tuple((255,0,0) if n in on else (0,0,0) for n in range(1,41))
            pair=c.Tune().pair(px)
            model=s.predicted(pair,(64,64))
            self.assertEqual(s.active_points(px),on)
            self.assertEqual(len(s.active_points(model)),expected)
            self.assertIn(f'{len(on)}/40',s.distribution(px,pair,None,0,px))
            self.assertIn(f'{expected}/40 previstos',s.distribution(px,pair,(64,64),1,model))
            self.assertIn(f'{expected}/40 pontos com cor',s.distribution(None,None,None,2,model))
        self.assertIsNone(s.distribution(px,None,None,0,px))
        self.assertIsNone(s.distribution(((255,255,255),)*40,pair,None,0,px))

    def play(self,frames,*,sampling=0,black=0,speed=1200,recover=False,mismatch=False,wait=False,allow=None,style=None,observation=None):
        stop=Stop();events=[];fan=Mock();source=Mock();session=Session(fan)
        session.active=recover
        fan.validate_route.return_value=dict(Speeds=[speed],effect_index=1,IsSyncMbLight=False)
        clock=Mock();tune=c.Tune(sampling=sampling)
        instant=0.
        def feed():
            nonlocal instant
            if len(frames)==0:raise AssertionError('Leitura além do limite')
            kind=frames.pop(0)
            if not frames:stop.stopped=True
            instant+=1.
            if kind is None:return (None,0.,'sem origem')
            px=kind
            return (Mock(pixels=px,age=0,data=y.fbytes(px)),24.,'')
        source.status.side_effect=feed
        clock.monotonic.side_effect=lambda:instant
        def meta(px):
            return ((0,0,0),)*40 if mismatch else px
        selector=y.Selector(source,lambda:(tune,black),clock=lambda:instant)
        with tempfile.TemporaryDirectory() as d:
            with patch.multiple(y,check_services=Mock(),exclusive=nullcontext,time=clock,
                                singleton=lambda *a:nullcontext(),LightingOnlyFan=lambda:fan,
                                Selector=Mock(return_value=selector)),patch.multiple(s.old,
                                Fan=lambda:fan,Session=lambda f:session,DATA=Path(d)),patch.object(s,'static_pixels',meta):
                self.events=session.events
                self.validate_route=fan.validate_route
                y.service_output(source,lambda:(tune,black),lambda **k:events.append(k),stop,recover_only=recover,
                                 wait_source=wait,allow_palette=allow,style=style,observation=observation)
        self.assertFalse(session.active)
        return [v['pixels'] for v in events if v.get('pixels') is not None]
    def test_brightness_per_profile_and_one_shared_read(self):
        def frame(start):
            return tuple((255,0,0) if n>=start else (0,0,0) for n in range(1,41))
        observed=Mock(return_value=Mock(light_index=1,updated=5))
        rows=self.play([frame(40),frame(38),frame(33)]+[frame(33)]*58,
                       observation=observed,style=lambda:y.motion.LIT_ONLY)
        self.validate_route.assert_called_once()
        self.assertTrue(observed.called)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0],s.predicted(((0,0,0),(255,0,0)),(32,64)))
        self.assertTrue(all(c['SLV3Mode']==3 for c in self.events[0][1]))
        self.assertEqual(self.events[-1],('restore',))

    def test_ignore_older_scene_until_a_fresh_shared_report(self):
        pixels=[y.palette()]*6
        before=Mock(return_value=Mock(light_index=42,updated=.5))
        self.assertEqual(len(self.play(list(pixels),observation=before)),1)
        after=Mock(return_value=Mock(light_index=42,updated=2))
        with self.assertRaisesRegex(Unsafe,'fora do Studio'):
            self.play(pixels,observation=after)

    def test_change_only_one_zone(self):
        red,green,blue=(255,0,0),(0,255,0),(0,0,255)
        pairs=[(red,blue),(green,blue),(green,red),(red,green)]
        for style in (3,y.motion.LIT_ONLY):
            # A fonte também avança o relógio de ensaio. Manter cada cor
            # por duas leituras para atravessar o intervalo entre envios.
            seq=[c.spread(pair) for pair in pairs for _ in range(2)]
            applied=self.play(seq+[seq[-1]],style=lambda:style)
            self.assertEqual(applied,[s.predicted(pair,(32,64)) for pair in pairs])
            self.assertEqual([[cmd['Scope'] for cmd in v[1]] for v in self.events if v[0]=='send'],
                             [[1,0],[1],[0],[1,0]])
            self.assertEqual(self.events[-1],('restore',))

    def test_normalized_white_skips_duplicate_without_false_ack(self):
        white=((255,255,255),)*40
        gray=((214,214,214),)*40
        self.assertEqual(s.old.clamp(white[0]),s.old.clamp(gray[0]))
        rows=self.play([white,white,gray,gray,white,white,gray,gray],style=lambda:y.motion.LIT_ONLY)
        self.assertEqual(len(rows),1)
        self.assertEqual([v[0] for v in self.events],['send','restore'])

    def test_alert_drops_stale_colors_and_resume_uses_latest(self):
        red=((255,0,0),)*40
        green=((0,255,0),)*40
        blue=((0,0,255),)*40
        allow=Mock(side_effect=[False,False,True])
        rows=self.play([red,green,blue,blue],allow=allow)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0],s.predicted(c.zones(blue),(32,64)))
        self.assertEqual([x[0] for x in self.events],['send','restore'])
    def test_alert_does_not_block_normal_stop(self):
        start=((255,0,0),)*40
        end=((0,255,0),)*40
        rows=self.play([start,end,end,end],allow=Mock(side_effect=[True,False,False,False]))
        self.assertEqual(len(rows),1)
        self.assertEqual([x[0] for x in self.events],['send','restore'])
    def test_idle_then_color(self):
        dark=((0,0,0),)*40
        px=y.palette();white=((255,255,255),)*40
        rows=self.play([px,dark,dark,dark,dark,white,white],sampling=1)
        self.assertEqual([x[0] for x in self.events],['send','restore','send','restore'])
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0],s.predicted(c.Tune(sampling=1).pair(px),(32,64)))
        self.assertEqual(rows[1],s.predicted(c.zones(white),(32,64)))
    def test_hold_black(self):
        dark=((0,0,0),)*40
        self.assertEqual(self.play([dark]*6,black=1),[dark])
        self.assertEqual([x[0] for x in self.events],['send','restore'])
    def test_restore_if_source_dies(self):
        with self.assertRaisesRegex(ValueError,'sem origem'):self.play([y.palette(),None])
        self.assertEqual([x[0] for x in self.events],['send','restore'])
    def test_wait_and_resume_after_compositor_restart(self):
        rows=self.play([y.palette(),None,None,y.palette(),y.palette()],wait=True)
        self.assertEqual(len(rows),2)
        self.assertEqual([x[0] for x in self.events],['send','restore','send','restore'])
    def test_restore_after_wrong_feedback(self):
        with self.assertRaisesRegex(RuntimeError,'brilho'):self.play([y.palette(),y.palette()],mismatch=True)
        self.assertEqual([x[0] for x in self.events],['send','restore'])
    def test_zero_rpm(self):
        with self.assertRaises(Unsafe):self.play([y.palette()]*2,speed=0)
        self.assertFalse(self.events)
    def test_recovery_only(self):
        self.assertEqual(self.play([],recover=True),[])
        self.assertEqual(self.events,[('restore',)])
if __name__=='__main__':unittest.main()
