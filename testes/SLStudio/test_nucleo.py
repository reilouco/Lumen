"""Contrato do Núcleo e do Studio. Sem portas físicas, SCM ou UAC."""
import io,sys,time,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch,Mock
from types import SimpleNamespace as NS
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import resident,native_link as link,display,rgbstream,geometry,notices
from slstudio.state import State,Preferences
from slstudio.color import Tune
from slguard.protocol import Unsafe

def mock_reply(**changes):
    values=dict(phase=3,flags=4,mode=0,result=0,when=10400,temp=4321,rpm=1200,pwm=162,pct=64,
                scenes=1,frames=8,delay=251,updates=15,colors=5)
    values.update(changes)
    return link.HEAD.pack(b'SLR1',*values.values())+bytes((10,20,30))*40

class TestChannel(unittest.TestCase):
    def test_controlled_by_header(self):
        data=bytearray(mock_reply(flags=36,pct=41,pwm=105,rpm=841))
        data[49]=105
        with patch.object(link,'tick_ms',return_value=10420):
            r=link.unpack(data,0)
            self.assertTrue(r.relay and r.ready and r.header==105 and r.colors==5)
            data[49]=0
            self.assertFalse(link.unpack(data,0).ready)
        for k,b in ((5,4),(5,64),(28,39),(50,1),(51,3)):
            other=bytearray(data)
            other[49]=105
            other[k]=b
            with self.assertRaises(Unsafe):link.unpack(other,0)
        with patch.object(link,'approved_relay',return_value=True):
            self.assertTrue(link.proven(True))
            self.assertFalse(link.proven(False))
        with patch.object(link,'approved_relay',return_value=False):
            self.assertTrue(link.proven(False))
            self.assertFalse(link.proven(True))
    def test_board_ack_requires_valid_record_and_carries_no_rgb(self):
        src=NS(src=None,pref=Preferences(),lcd=NS(active=lambda:False,stop=Mock()),daily=NS(video_profile=lambda:False))
        pipe=Mock()
        pipe.exchange.return_value=link.unpack(mock_reply(mode=3,phase=8,result=10,flags=0),3)
        with patch.object(resident,'REGISTER',NS(exists=lambda:True)),patch.object(link,'board_ready',return_value=True) as ready:
            ctrl=resident.ResidentOutput(src,'placa')
            ctrl.started=time.monotonic()
            self.assertFalse(ctrl.enabled)
            ctrl.exchange(pipe)
            self.assertEqual(ctrl.result,10)
            pipe.exchange.assert_called_once_with(b'',resume=False,lcd=0,responses=0)
            ready.return_value=False
            for verb in ('servico','placa','testar','ativar','retomar','voltar'):
                driver=resident.ResidentOutput(src,verb)
                driver.started=time.monotonic()
                with self.assertRaises(Unsafe):driver.exchange(pipe)
            self.assertEqual(pipe.exchange.call_count,1)
    def test_issue_survives_cleanup_but_never_means_success(self):
        for mode in (1,3):
            data=bytearray(mock_reply(mode=mode,result=2,phase=8))
            for n in range(1,len(link.ISSUE)):
                data[63]=n
                self.assertEqual(link.unpack(data,mode).cause,n)
            for field,value in ((63,255),(7,1),(7,4),(7,5)):
                bad=bytearray(data)
                bad[field]=value
                with self.assertRaises(Unsafe):link.unpack(bad,mode)
        for mode in (0,2):
            data=bytearray(mock_reply(mode=mode))
            data[63]=1
            with self.assertRaises(Unsafe):link.unpack(data,mode)
    def test_incomplete_and_wrong_permissions(self):
        raw=mock_reply()
        for bad in [raw[:-1],raw+b'\x00',b'SLR2'+raw[4:],raw[:-1]+b'A',mock_reply(mode=1),
                    mock_reply(flags=12),mock_reply(flags=8),mock_reply(flags=16),mock_reply(flags=14,frames=1),
                    mock_reply(flags=12,frames=1,phase=4),mock_reply(flags=12,frames=0,scenes=0),mock_reply(phase=55),mock_reply(result=33),mock_reply(colors=41),
                    mock_reply(frames=9),mock_reply(scenes=2,frames=1),mock_reply(delay=-1),
                    mock_reply(pwm=256),mock_reply(temp=18000),mock_reply(pct=42)]:
            with self.assertRaises(Unsafe):link.unpack(bad,0)
    def test_retained_colors_use_fresh_receipt_and_never_count_as_sent(self):
        raw=mock_reply(flags=28,scenes=0,frames=0,delay=0)
        existing=link.unpack(raw,0)
        self.assertTrue(existing.still and existing.retained)
        for report in [mock_reply(flags=28,delay=25),mock_reply(flags=20),mock_reply(flags=26)]:
            with self.assertRaises(Unsafe):link.unpack(report,0)
        source=NS(src=None,pref=Preferences(),lcd=NS(active=lambda:False),daily=NS(video_profile=lambda:False))
        o=resident.ResidentOutput(source,'servico')
        with patch.object(link,'tick_ms',return_value=11000):
            o.observe(existing)
            self.assertEqual((o.acknowledged,o.payload_frames),(0,0))
            self.assertEqual(len(o.cached),40)
            self.assertIn('sem novo envio',o.state.note)
            o.observe(replace(existing,when=10410,flags=0,pixels=b'',phase=1))
            self.assertIsNone(o.cached)
            next_report=replace(existing,when=10420,flags=12,scenes=1,frames=1,pixels=bytes([0,5,0])*40)
            o.observe(next_report)
            self.assertEqual(o.cached[0],(0,5,0))
            o.observe(replace(next_report,when=10430,pixels=bytes([30,0,0])*40))
            self.assertEqual(o.cached[0],(30,0,0))
    def test_only_a_static_confirmation_unlocks_orientation(self):
        static=link.unpack(mock_reply(flags=12,frames=1),0)
        self.assertTrue(static.still)
        self.assertFalse(link.unpack(mock_reply(),0).still)
        self.assertTrue(link.unpack(mock_reply(flags=12,scenes=2,frames=9),0).still)
    def test_milestones_do_not_infer_a_cold_boot(self):
        import struct
        packed=bytearray(mock_reply())
        self.assertEqual(link.unpack(packed,0).first_curve,0)
        struct.pack_into('<qBBH',packed,52,203,1,2,0)
        report=link.unpack(packed,0)
        self.assertTrue(report.before_studio and report.wake==2)
        d=NS(latest=report,enabled=True,screen_started=False)
        text=resident.ResidentOutput.overview(d)
        self.assertIn('antes da conexão',text)
        self.assertIn('Retomada confirmada',text)
        for args in [(0,1,0,0),(-1,0,0,0),(10,2,0,0),(1,0,3,0),(1,0,0,5),(0,0,0,1)]:
            struct.pack_into('<qBBH',packed,52,*args)
            with self.assertRaises(Unsafe):link.unpack(packed,0)
    def test_return_only_marks_a_command_as_confirmed_after_new_feedback(self):
        src=NS(src=None,pref=Preferences(),lcd=NS(active=lambda:False),daily=NS(video_profile=lambda:False))
        session=resident.ResidentOutput(src,'servico')
        with patch.object(link,'tick_ms',return_value=11000):
            for mode in range(4):
                data=bytearray(mock_reply(phase=5,mode=mode,flags=0,pct=0,pwm=0,rpm=0,temp=0))
                data[52]=92
                for n in range(1,len(link.LOSS)):
                    data[62]=n
                    if mode:
                        with self.assertRaises(Unsafe):link.unpack(data,mode)
                        continue
                    report=link.unpack(data,mode)
                    self.assertFalse(report.ready or report.full)
                    self.assertEqual(report.loss,n)
                    session.observe(report)
                    self.assertEqual(session.loss,n)
                    self.assertIn(link.LOSS[n],session.overview())
                    self.assertEqual(session.state.warning(time.monotonic()),'interrompida')
                    if n!=4:self.assertEqual(session.state.note,link.LOSS[n])
                    else:self.assertNotIn('confirmado',session.state.note)
            session.observe(replace(report,phase=4,flags=1,pct=100,pwm=255,rpm=1890))
            self.assertTrue(session.state.full_confirmed)
    def test_freshness(self):
        with patch.object(link,'tick_ms',return_value=11000):
            r=link.unpack(mock_reply(),0)
            self.assertTrue(r.ready)
            self.assertEqual(len(r.pixels),120)
            for x in [replace(r,when=0),replace(r,when=20000),replace(r,when=9700),replace(r,rpm=0),
                      replace(r,temp=0),replace(r,phase=4),replace(r,result=3)]:
                self.assertFalse(x.ready)
    def test_limited_packets(self):
        for bad in (b'a',bytes(240),bytes(1200),bytes([65])*120,bytearray(120)):
            with self.assertRaises(Unsafe):link.pack(bad)
        for args in ({'done':1},{'done':True,'data':bytes(120)},{'lcd':-1},{'responses':2**31}):
            with self.assertRaises(Unsafe):link.pack(**args)
        for length,count in [(0,0),(120,1),(960,8)]:
            p=link.pack(bytes([64])*length)
            self.assertEqual(len(p),976)
            self.assertEqual(p[:6],b'SLI1'+bytes([count,0]))
            self.assertFalse(any(p[16+length:]))
    def test_light_resume_has_no_motor_or_rgb_payload(self):
        self.assertEqual(link.pack(resume=True),b'SLI1\x00\x00\x01'+bytes(969))
        for kw in ({'data':bytes(120)},{'done':True}):
            with self.assertRaises(Unsafe):link.pack(resume=True,**kw)
    def test_windows_exit_alone_cannot_validate(self):
        with patch.object(link,'proven',return_value=False),patch.object(link,'service',return_value=1):
            self.assertEqual(link.confirm_result('testar',1),7)
            self.assertEqual(link.confirm_result('ativar',4),7)
            self.assertEqual(link.confirm_result('voltar',5),7)
            self.assertEqual(link.confirm_result('retomar',4),7)
            self.assertEqual(link.confirm_result('voltar',3),3)
        with patch.object(link,'proven',return_value=True),patch.object(link,'service',return_value=123):
            self.assertEqual(link.confirm_result('ativar',4),4)
            self.assertEqual(link.confirm_result('retomar',4),4)
            self.assertEqual(link.confirm_result('testar',1),1)
            self.assertEqual(link.confirm_result('ativar',1),7)
        with patch.object(link,'service',return_value=None):
            self.assertEqual(link.confirm_result('voltar',5),5)
    def test_no_privileged_channel_for_unexpected_action(self):
        with self.assertRaises(Unsafe):link.Action().start('servico')
        with self.assertRaises(Unsafe):link.Pipe(0,'servico')
        with self.assertRaises(Unsafe):link.Pipe(1,'servico','123')
        with patch.object(link,'proven',return_value=False):
            with self.assertRaises(Unsafe):link.Action().start('ativar')
    def test_package(self):
        self.assertEqual(link.verified().name,'NucleoSL.exe')

class TestColumns(unittest.TestCase):
    def setUp(self):
        self.inp=NS(age=1,pid=8,data=bytes(120))
        self.source=NS(index=0,status=lambda:(self.inp,60.,''))
        self.tune=Tune()
        self.get=lambda:(self.tune,1)
        self.key=1
        self.window=resident.Frames()
    def take(self,t):
        return self.window.take(t,self.source,self.get,lambda:self.key)
    def test_each_of_40(self):
        for i in range(40):
            raw=bytearray(120)
            raw[i*3+i%3]=255
            self.key=i
            self.inp.data=bytes(raw)
            out=self.take(i+1)
            self.assertEqual([k for k,b in enumerate(out) if b],[i*3+i%3])
            self.assertEqual(max(out),64)
    def test_never_mix_tracks(self):
        for total in (4,8,16,40):
            for light in (False,True):
                for track in geometry.TRACKS:
                    pix=bytearray(120)
                    pix[track[0]*3]=255
                    coded=rgbstream.mapped(bytes(pix),Tune(direct_groups=total,light=light))
                    lit={i//3 for i,b in enumerate(coded) if b}
                    self.assertTrue(lit and lit<=set(track))
                    self.assertEqual(len(lit),1 if total==40 else len(track)*4//total)
    def test_order_and_hold(self):
        self.assertEqual(self.take(10),bytes(120))
        self.assertIsNone(self.take(10.08))
        for i in range(1,9):
            self.inp.data=bytes([i*4])+bytes(119)
            part=self.take(10.1+i/32)
            if i<8:self.assertIsNone(part)
            else:
                self.assertEqual(list(part[::120]),list(range(1,9)))
                self.assertFalse(any(part[k] for k in range(960) if k%120))
        self.inp.age=161
        self.assertEqual(self.take(10.6),bytes([8])+bytes(119))
        self.assertIsNone(self.take(11))
        self.inp.age=1
        self.assertEqual(self.take(12),bytes([8])+bytes(119))
        self.assertIsNone(self.take(15))
    def test_clear_between_profiles(self):
        self.take(10)
        self.inp.data=bytes([255])*120
        self.take(11)
        self.key+=1
        self.inp.data=bytes(120)
        self.assertEqual(self.take(11.04),bytes(120))
        self.assertEqual(len(self.window.window),0)
        self.assertIsNone(self.take(15.))
        self.inp.pid=99
        self.assertEqual(self.take(16.),bytes(120))
    def test_timing_gap_clears_batch(self):
        self.take(2.)
        for k in range(5):
            self.inp.data=bytes([k+1])*120
            self.assertIsNone(self.take(2.2+k/32))
        self.assertIsNone(self.take(2.64))
        self.assertEqual(len(self.window.window),1)

class TestService(unittest.TestCase):
    def test_park_only_with_confirmed_board_and_no_radio(self):
        hw=State((0,0,1),False,'4+2 validado',updated=time.monotonic())
        a=NS(out=None,daily=NS(enabled=False,catalog=NS(loaded=True),swap_dialog=False),loaded=True,
             exit_after=False,quiet=lambda:True,observe=NS(last=hw),ask=Mock(return_value=False),warn=Mock())
        c=resident.Controller(a)
        a.daily.enabled=c.installed=True
        with patch.object(link,'service',return_value=77),patch.object(link,'parked',return_value=False) as parked, \
             patch.object(link,'proven',return_value=True) as proven,patch.object(link,'board_ready',return_value=True) as board, \
             patch.object(link,'originals',return_value=False),patch.object(link,'verified',return_value=link.FILE):
            c.validate('placa',ready=True)
            with patch.object(c,'command') as command:
                c.pause_for_board()
                a.ask.assert_called_once()
                command.assert_not_called()
                a.ask.return_value=True
                c.pause_for_board()
                command.assert_called_once_with('placa')
            for key,vals in [('devices',[(1,1,1),(0,1,1),(1,0,1)]),('services',[True,None]),
                             ('board',['2 fios','4+2 pendente']),('updated',[hw.updated-9,hw.updated+90])]:
                for val in vals:
                    a.observe.last=replace(hw,**{key:val})
                    with self.assertRaises(Unsafe):c.validate('placa')
            a.observe.last=hw
            for check in (board,proven,parked):
                check.return_value=not check.return_value
                with self.assertRaises(Unsafe):c.validate('placa')
                check.return_value=not check.return_value
            self.assertEqual(link.confirm_result('placa',10),7)
            parked.return_value=True
            self.assertEqual(link.confirm_result('placa',10),10)
            board.return_value=False
            self.assertEqual(link.confirm_result('placa',10),7)
    def test_no_lconnect_notice_after_switch(self):
        noticeset=notices.CoolingNotices(0)
        hw=State((1,1,1),False,'2 fios',updated=110.)
        for t in (108.,111.,113.):self.assertIsNone(noticeset.update(hw,t,resident=True))
        c=resident.Controller(NS(out=None,daily=NS(enabled=False)))
        c.installed=True
        c.last_service=False
        with patch.object(resident,'REGISTER',NS(exists=lambda:False)):
            issue=c.service_issue
        self.assertTrue(issue.urgent)
        self.assertIn('Núcleo',issue.badge)
        self.assertTrue(noticeset.update(hw,114.,resident=True,service_issue=issue).announce)
        self.assertIsNone(noticeset.update(hw,115.,resident=True,service_issue=issue))
    def test_explicit_stop_never_reopens(self):
        c=resident.Controller(NS(out=None,daily=NS(enabled=False)))
        c.reopen=c.screen_pending=c.used_screen=True
        c.late_until=400.
        c.driver=NS(screen_started=True)
        c.pause_screen()
        self.assertFalse(c.screen_pending or c.reopen or c.driver.screen_started or c.late_until)
    def test_does_not_close_during_transfer(self):
        c=resident.Controller(NS(out=None,daily=NS(enabled=False)))
        c.native=True;c.phase='direct'
        c.stop=Mock()
        for verb in ('voltar','ativar','retomar','placa'):
            c.mode=verb
            c.toggle();c.toggle_lights()
        c.stop.assert_not_called()
    def test_trial_aborts_from_button(self):
        c=resident.Controller(NS(out=None,daily=NS(enabled=False)))
        c.native=True;c.phase='direct';c.mode='testar'
        c.stop=Mock()
        c.toggle()
        c.stop.assert_called_once()

class TestScreen(unittest.TestCase):
    def test_lcd_frame_and_initialization(self):
        pipe=display.Pipe(simulate=False)
        pipe.proc=NS(stdin=io.BytesIO(),stdout=io.BytesIO(
            b'ENVIADO 1 8000 1 0 3 1\nENVIADO 2 8000 2 0 3 1\nENVIADO 3 8000 2 1 3 1\nENVIADO 4 8000 3 2 3 1\n'))
        self.assertEqual(pipe.replay(0),(1,8000,1,0))
        self.assertEqual(pipe.replay(0),(2,8000,2,0))
        self.assertEqual((pipe.other_seen,pipe.other_missed),(3,1))
        self.assertEqual(pipe.replay(0),(3,8000,2,1))
        with self.assertRaises(Unsafe):pipe.replay(0)
    def test_light_is_opt_in(self):
        self.assertEqual(Preferences().lcd_light,0)
        for v in (1,5,50.,-1,125):
            with self.assertRaises(ValueError):Preferences(lcd_light=v)
    def test_light_sent_once_for_changed_level(self):
        pipe=display.Pipe()
        pipe.proc=NS(stdin=io.BytesIO(),stdout=io.BytesIO(
            b''.join(f'SIMULADO {i} 500 0 0\n'.encode('ascii') for i in range(1,7))))
        for v in [0,25,25,50,0,50]:
            pipe.light=v
            pipe.replay(1)
        frame=b'\x04\x01'
        self.assertEqual(pipe.proc.stdin.getvalue(),frame+b'\x05\x19'+frame*2+b'\x05\x32'+frame*2+b'\x05\x32'+frame)
        pipe.light=255
        with self.assertRaises(Unsafe):pipe.replay(1)
if __name__=='__main__':unittest.main()
