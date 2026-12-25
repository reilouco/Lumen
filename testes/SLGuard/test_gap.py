"""Exercita o adaptador real com portas inteiramente em memória, sem abrir USB."""
from unittest.mock import patch, Mock
import unittest, sys
from test_control import b, raw, Controller, Temperature, Unsafe, windows
from slguard.protocol import TelemetryGap

class Endpoint:
    def __init__(self):
        self.queue=[]
        self.commands=[]
    def query(self,cmd,cap):
        self.commands.append(cmd)
        val=self.queue.pop(0)
        if isinstance(val,Exception):raise val
        return val
    def _out(self,cmd):
        self.commands.append(cmd)
    def speeds(self):
        return [s[21] for s in self.commands if s[:2]==b'\x10\x00' and s[5]==16]

tx_ok=b'\x11'+b.master+bytes([0,0,12,8,0,16])

@unittest.skipUnless(sys.platform=='win32','Apenas adaptador do Windows')
class TestGap(unittest.TestCase):
    def setUp(self):
        self.free=self.enterContext(patch.object(windows,'ensure_free'))
        self.enterContext(patch.object(windows,'_Port',side_effect=AssertionError('sem USB')))
        self.paths=(('tx',),('rx',))
        self.ports=self.enterContext(patch.object(windows,'radio_inventory',return_value=self.paths))
    def setup_radio(self,recover=True,*,listen=False):
        self.radio=windows.ExclusiveRadio(b,full_only=False)
        self.tx=self.radio._tx=Endpoint()
        self.rx=self.radio._rx=Endpoint()
        self.radio._paths=self.paths
        self.owner=Mock()
        self.cancel=Mock(return_value=False)
        self.control=Controller(self.radio,full_only=False,recover=recover,recontact=listen,
                                owner_check=self.owner,cancelled=self.cancel)
        self.tx.queue=[tx_ok]
        echo=140
        for i in range(50):
            self.rx.queue=[raw(tick=200+i*50,pwm=echo,rpm=round(1900*echo/255))]
            self.step(.25*i)
            echo=(self.tx.speeds() or [echo])[-1]
        self.assertLess(echo,220)
        self.rx.commands.clear()
        self.tx.commands.clear()
        self.free.reset_mock()
    def step(self,at,clock=None):
        return self.control.read_step(Temperature(47.,at,round(at*20)),clock or (lambda:at))
    def test_only_one_second_read_and_full_until_closed(self):
        self.setup_radio()
        self.rx.queue=[TelemetryGap(),raw(tick=2700,pwm=210,rpm=1550)]
        self.tx.queue=[tx_ok]
        _,d=self.step(12.50)
        self.assertTrue(d.fault)
        self.assertIn('vínculo reconfirmado',d.reason)
        self.assertEqual(len(self.rx.commands),2)
        self.assertEqual(self.tx.commands[0][:2],b'\x11\x08')
        self.assertEqual(self.tx.speeds(),[255])
        self.free.assert_called_once()
        for i in range(1,20):
            self.rx.queue=[raw(tick=2700+i*50)]
            _,d=self.step(12.50+i*.25)
            self.assertTrue(d.fault)
            self.assertEqual(d.write,100)
        self.assertTrue(self.control.stop())
        self.assertGreater(len(self.tx.speeds()),6)
        self.assertEqual(set(self.tx.speeds()),{255})
    def test_lost_identity_invalid_timing_or_bad_master_means_no_write(self):
        wrong=bytearray(raw(tick=2700))
        wrong[4]^=1
        for packet in [TelemetryGap(),OSError(),b'',bytes(wrong),raw(flags=0x30,tick=2700),
                       raw(tick=2650),raw(tick=2500),raw(tick=50000),raw(tick=1),
                       b'\x10\x02\0\0'+2*raw(tick=2700)[4:],raw(tick=2700)[:-1]]:
            with self.subTest(packet=packet):
                self.setup_radio()
                self.rx.queue=[TelemetryGap(),packet]
                self.tx.queue=[tx_ok]
                with self.assertRaises((Unsafe,OSError)):self.step(12.5)
                self.assertFalse(self.tx.commands)
                self.assertTrue(self.control.done)
                self.assertFalse(self.control.stop())
                self.assertFalse(self.radio._confirmed)
        for packet in [TelemetryGap(),b'',tx_ok[:1]+b.fan+tx_ok[7:]]:
            self.setup_radio()
            self.rx.queue=[TelemetryGap(),raw(tick=2700)]
            self.tx.queue=[packet]
            with self.assertRaises(Unsafe):self.step(12.5)
            self.assertEqual([x[:1] for x in self.tx.commands],[b'\x11'])
            self.assertFalse(self.radio._confirmed)
    def test_never_retry_invalid_or_changed_packet(self):
        for p in (b'\x10\0\0\0',b'\x10\x01\0\0',raw(tick=2700,flags=0x40),OSError()):
            self.setup_radio()
            self.rx.queue=[p,raw(tick=2700)]
            with self.assertRaises((Unsafe,OSError)):self.step(12.5)
            self.assertEqual(len(self.rx.commands),1)
            self.assertFalse(self.tx.commands)
    def test_never_retry_without_previous_authority(self):
        self.setup_radio(recover=False)
        self.rx.queue=[TelemetryGap(),raw(tick=2700)]
        with self.assertRaises(TelemetryGap):self.step(12.5)
        self.assertEqual(len(self.rx.commands),1)
        self.assertFalse(self.tx.commands)
        self.control=Controller(self.radio,full_only=False,recover=True)
        self.rx.queue=[TelemetryGap()]
        with self.assertRaises(TelemetryGap):self.step(12.6)
        self.assertFalse(self.tx.commands)
        for kwargs in [dict(full_only=True),dict(full_only=False,proof=True)]:
            self.assertFalse(Controller(self.radio,**kwargs,recover=True).recover)
    def test_no_write_after_deadline_or_if_contested(self):
        for clocks in [[12.5,12.81],[12.5,12.6,12.96],[12.5,12.6,12.7,13.11],[13.]]:
            self.setup_radio()
            self.rx.queue=[TelemetryGap(),raw(tick=2700)]
            self.tx.queue=[tx_ok]
            with self.assertRaises(Unsafe):self.step(clocks[0],Mock(side_effect=clocks))
            self.assertTrue(all(c[0]==17 for c in self.tx.commands))
            self.assertFalse(self.control.stop())
        self.setup_radio()
        self.free.side_effect=Unsafe('Outro controlador')
        self.rx.queue=[TelemetryGap(),raw(tick=2700)]
        with self.assertRaises(Unsafe):self.step(12.5)
        self.assertFalse(self.tx.commands)
        self.assertFalse(self.radio._confirmed)
    def test_late_fresh_report_does_not_hide_gap(self):
        self.setup_radio()
        self.rx.queue=[raw(tick=2650,pwm=204,rpm=1510)]*4+[raw(tick=2950,pwm=204,rpm=1510)]
        for i in range(5):_,d=self.step(12.5+i*.25)
        self.assertTrue(d.fault)
        self.assertIn('retornos da SL',d.reason)
        self.assertEqual(self.tx.speeds()[-1],255)

    def pending(self):
        self.setup_radio(listen=True)
        self.rx.queue=[TelemetryGap(),TelemetryGap()]
        self.assertEqual(self.step(12.50),(None,None))
        self.assertIsNotNone(self.control.silence)
        self.assertFalse(self.control.active or self.radio._confirmed)
        self.assertFalse(self.tx.commands)
        self.owner.reset_mock()
        self.ports.reset_mock()

    def test_silence_requires_three_new_reports_plus_master_before_full(self):
        self.pending()
        self.rx.queue=[TelemetryGap(),raw(tick=2700),raw(tick=2700),raw(tick=2750),raw(tick=2800)]
        self.tx.queue=[tx_ok]
        for j in range(4):
            self.assertEqual(self.step(12.75+.25*j),(None,None))
            self.assertFalse(self.tx.commands)
            self.assertFalse(self.control.active or self.radio._confirmed)
        r,d=self.control.read_step(None,lambda:13.75,panel_ok=False)
        self.assertEqual(r.tick,2800)
        self.assertTrue(d.fault and not d.ready and d.write==100)
        self.assertEqual(self.tx.speeds(),[255])
        self.assertEqual(len(self.tx.commands),5)
        self.assertEqual(self.tx.commands[0][:2],b'\x11\x08')
        self.assertIsNone(self.control.silence)
        self.assertTrue(self.control.active)
        self.assertFalse(self.control.recontact)
        for i in range(50):
            self.rx.queue=[raw(tick=2900+i*50)]
            _,d=self.step(14.+i*.25)
            self.assertTrue(d.fault and not d.ready and d.write==100)
        self.assertTrue(self.control.stop())
        self.assertEqual(set(self.tx.speeds()),{255})

    def test_frozen_tick_disarms_then_reconfirms(self):
        self.setup_radio(listen=True)
        self.rx.queue=[raw(tick=2650)]*8
        for i in range(7):self.step(12.50+i*.25)
        self.tx.commands.clear()
        self.assertEqual(self.step(14.25),(None,None))
        self.assertFalse(self.radio._confirmed)
        self.rx.queue=[raw(tick=2650),raw(tick=2700),raw(tick=2750),raw(tick=2800)]
        self.tx.queue=[tx_ok]
        for i in range(3):self.assertEqual(self.step(14.5+i*.25),(None,None))
        self.assertFalse(self.tx.commands)
        self.assertEqual(self.step(15.25)[1].write,100)
        self.assertEqual(self.tx.speeds(),[255])

    def test_silence_starts_with_missed_then_repeated(self):
        self.setup_radio(listen=True)
        self.rx.queue=[TelemetryGap(),raw(tick=2650)]
        self.assertEqual(self.step(12.5),(None,None))
        self.assertIsNotNone(self.control.silence)
        self.assertFalse(self.control.stop())
        self.assertFalse(self.tx.commands)

    def test_missed_return_forgets_partial_confirmation(self):
        self.pending()
        self.rx.queue=[raw(tick=2700),raw(tick=2800),TelemetryGap(),raw(tick=2800),
                       raw(tick=2900),raw(tick=3000),raw(tick=3100)]
        self.tx.queue=[tx_ok]
        for i in range(6):self.assertEqual(self.step(12.75+.25*i),(None,None))
        self.assertFalse(self.tx.commands)
        self.assertEqual(self.step(14.25)[1].write,100)
        self.assertEqual(self.tx.speeds(),[255])

    def test_silence_deadline_and_stop_leave_no_command(self):
        for case in ('delay','late','stop','owner','paths','rollback','cap'):
            with self.subTest(case=case):
                self.pending()
                self.rx.queue=[TelemetryGap()]*26
                if case=='stop':self.cancel.return_value=True
                if case=='owner':self.owner.side_effect=Unsafe('Outra instalação.')
                if case=='paths':self.ports.return_value=(('tx2',),('rx',))
                if case=='cap':
                    for i in range(24):self.step(12.6)
                clock=Mock(side_effect=[12.75,12.76,12.77,13.4]) if case=='late' else None
                with self.assertRaises(Unsafe):
                    self.step({'delay':17.5,'rollback':12.4}.get(case,12.75),clock)
                self.assertFalse(self.tx.commands)
                self.assertFalse(self.control.stop())
                self.assertTrue(self.control.done)
                self.ports.return_value=self.paths

    def test_never_retry_invalid_after_silence(self):
        wrong=bytearray(raw(tick=3000))
        wrong[4]^=1
        for item in (raw(flags=0x30,tick=3000),raw(tick=3000,rpm=2700),raw(tick=1),
                     raw(tick=100),raw(tick=50000),raw(tick=2700)[:-1],bytes(wrong),OSError()):
            with self.subTest(item=item):
                self.pending()
                self.rx.queue=[raw(tick=2700),item]
                self.step(12.75)
                with self.assertRaises((Unsafe,OSError)):self.step(13.)
                self.assertFalse(self.tx.commands)
                self.assertFalse(self.control.stop())

    def test_silence_revokes_access_during_transmitter_check(self):
        for case in ('master','late','paths','service','stop'):
            with self.subTest(case=case):
                self.pending()
                self.rx.queue=[raw(tick=2700),raw(tick=2800),raw(tick=2900)]
                self.step(12.75)
                self.step(13.)
                def on_query(*a):
                    if case=='master':return tx_ok[:1]+b.fan+tx_ok[7:]
                    if case=='paths':self.ports.return_value=(('tx',),())
                    if case=='service':self.owner.side_effect=Unsafe('Outro controlador')
                    if case=='stop':self.cancel.return_value=True
                    return tx_ok
                self.tx.query=Mock(side_effect=on_query)
                clock=Mock(side_effect=[13.25]*4+[13.91]) if case=='late' else None
                with self.assertRaises(Unsafe):self.step(13.25,clock)
                self.assertFalse(self.tx.commands)
                self.assertFalse(self.control.stop())
                self.ports.return_value=self.paths

    def test_second_prolonged_loss_cannot_reopen_window_or_write_on_exit(self):
        for case in ('no_rx','stale'):
            with self.subTest(case=case):
                self.pending()
                self.rx.queue=[raw(tick=2700),raw(tick=2750),raw(tick=2800)]
                self.tx.queue=[tx_ok]
                for i in range(3):self.step(12.75+.25*i)
                self.assertEqual(self.tx.speeds(),[255])
                self.tx.commands.clear()
                self.rx.queue=[TelemetryGap(),TelemetryGap()] if case=='no_rx' else [raw(tick=2800)]
                with self.assertRaises(Unsafe):self.step(13.5 if case=='no_rx' else 15.25)
                self.assertTrue(self.control.done)
                self.assertFalse(self.control.stop() or self.radio._confirmed)
                self.assertFalse(self.tx.commands)

    def test_silence_only_when_session_was_authorized(self):
        for kw in (dict(full_only=True),dict(full_only=False,proof=True),dict(full_only=False)):
            self.assertFalse(Controller(Mock(),recover=True,recontact=True,**kw).recontact)
        self.setup_radio(listen=False)
        self.rx.queue=[TelemetryGap(),TelemetryGap()]
        with self.assertRaises(TelemetryGap):self.step(12.5)
        self.assertFalse(self.tx.commands)

class TestUsbQuery(unittest.TestCase):
    def test_only_empty_is_retryable(self):
        p=Mock()
        p._read.side_effect=[b'',b'']
        with self.assertRaises(TelemetryGap):windows._Port.query(p,bytes(64),512)
        p._read.side_effect=[b'',b'\x10',b'']
        self.assertEqual(windows._Port.query(p,bytes(64),512),b'\x10')
        p._read.side_effect=[b'\1']*10
        with self.assertRaises(Unsafe) as e:windows._Port.query(p,bytes(64),512)
        self.assertNotIsInstance(e.exception,TelemetryGap)
