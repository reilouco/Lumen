"""Somente transporte local do Windows. Leituras, atuador e vínculo são simulados."""
from pathlib import Path
import sys,threading,unittest,time
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'Aplicativo'),str(ROOT/'work/SLGuard')]
from slguard import isolated as guard,session as live
from slguard.protocol import Unsafe
from slguard.engine import Temperature,Controller
from test_control import SimRadio


def send(clock,ch,stamp=None,stop=False,frame=None,ack=0.):
    assert ch.input.send([clock,clock if stamp is None else stamp,False,stop,False,frame,ack])


class Channel(unittest.TestCase):
    def setUp(self):
        self.now=60.
        self.open=True
        self.ch=guard.Link()
        self.w=guard.Watch(self.ch,lambda:self.open,clock=lambda:self.now)
        send(self.now,self.ch)

    def test_initial_and_loss(self):
        self.assertTrue(self.w.recent())
        self.now+=2.05
        self.assertFalse(self.w.recent())
        send(self.now,self.ch)
        self.assertFalse(self.w.recent())
        self.assertFalse(self.w.is_set())
        send(self.now,self.ch,stop=True)
        self.assertTrue(self.w.is_set())

    def test_panel_only(self):
        self.assertTrue(self.w.recent())
        self.now+=2.01
        send(self.now,self.ch,stamp=60.)
        self.assertFalse(self.w.recent())
        self.assertFalse(self.w.is_set())

    def test_fresh_gui_does_not_hide_lapse(self):
        p=live.PanelPulse()
        sender=guard.Sender(self.ch,p,threading.Event(),None)
        p.last=self.now
        sender.update(self.now)
        self.assertTrue(self.w.recent())
        self.now+=2.16
        p.last=self.now
        sender.update(self.now)
        self.assertFalse(self.w.recent())

    def test_no_block_if_owner_holds_both_locks(self):
        self.assertTrue(self.w.recent())
        self.now+=2.25
        with self.ch.input.lock,self.ch.output.lock:
            t=time.perf_counter()
            self.assertFalse(self.w.recent())
            self.w.event({'kind':'iniciando'})
            self.assertLess(time.perf_counter()-t,.15)

    def test_bounded_latest(self):
        for i in range(2048):
            self.w.event(dict(kind='preparo',i=i))
        rows=self.ch.output.take()
        self.assertEqual(len(rows),32)
        self.assertEqual(rows[0][2]['i'],2016)
        self.assertEqual(rows[-1][2]['i'],2047)
        self.assertEqual(self.ch.output.take(),[])

    def test_no_permission_to_send_pwm_from_window(self):
        self.ch.input.send(dict(write=60,celsius=5))
        self.assertFalse(self.w.recent())
        self.assertFalse(self.w.armed)

    def test_invalid_pulse(self):
        send(100000.,self.ch)
        self.assertFalse(self.w.recent())

    def test_receiving_telemetry_is_also_required(self):
        self.w.event(dict(kind='radio',pedido=100,protecao=False))
        for _ in range(10):
            self.now+=.5
            send(self.now,self.ch,ack=self.now-.15)
            self.assertTrue(self.w.recent())
        lost=self.now-.15
        for _ in range(4):
            self.now+=.5
            send(self.now,self.ch,ack=lost)
        self.assertFalse(self.w.recent())
        send(self.now,self.ch,ack=self.now)
        self.assertFalse(self.w.recent())

    def test_owner_dead_before_arm(self):
        self.open=False
        self.assertTrue(self.w.is_set())
        self.assertFalse(self.w.recent())
        self.assertFalse(self.w.summary()['maximo_solicitado'])

    def _active(self):
        self.w.event(dict(kind='radio',pedido=70,protecao=False))
        self.open=False
        self.assertFalse(self.w.recent())
        self.assertFalse(self.w.is_set())

    def _echo(self,changed=True,rpm=1805,pwm=255):
        self.w.event(dict(kind='radio',pedido=100,protecao=True,pwm_lido=pwm,
                         rpm=rpm,novo_retorno=changed))

    def test_orphan_needs_three_fresh_high_samples(self):
        self._active()
        self._echo()
        for _ in range(2):self._echo()
        self.assertFalse(self.w.is_set())
        self._echo(rpm=1500)
        self._echo()
        for _ in range(4):self._echo(changed=False)
        self._echo()
        self.assertFalse(self.w.is_set())
        self._echo(pwm=254)
        for _ in range(2):self._echo()
        self.assertFalse(self.w.is_set())
        self._echo()
        self.assertTrue(self.w.is_set())
        self.assertTrue(self.w.summary()['maximo_conferido'])

    def test_short_gap_restarts_counter_even_in_protection(self):
        for i in range(4):self._echo()
        self.assertTrue(self.w.confirmed)
        self.w.event(dict(kind='radio',pedido=100,protecao=True,pwm_lido=255,
                          rpm=1900,novo_retorno=True,vinculo_reconfirmado=True))
        self.assertTrue(self.w.tripped)
        self.assertFalse(self.w.high or self.w.confirmed)
        self._echo(); self._echo()
        self.assertFalse(self.w.confirmed)
        self._echo()
        self.assertTrue(self.w.confirmed)
    def test_silence_after_full_clears_previous_proof(self):
        for _ in range(4):self._echo()
        self.assertTrue(self.w.confirmed)
        self.w.event(dict(kind='sem_radio'))
        self.assertFalse(self.w.tripped or self.w.confirmed or self.w.high)
        self.open=False
        self.assertFalse(self.w.is_set())  # O fim do pai inicia uma nova sequência.
        for _ in range(3):
            self._echo()
            self.assertFalse(self.w.is_set())
        self._echo()
        self.assertTrue(self.w.is_set() and self.w.confirmed)

    def test_silence_is_a_panel_event_never_a_telemetry_value(self):
        p=live.PanelPulse()
        sender=guard.Sender(self.ch,p,threading.Event(),None)
        events=[]
        self.w.event(dict(kind='radio',pedido=70,protecao=False))
        with patch.object(guard,'tick',side_effect=lambda:self.now):
            sender.drain(events.append)
            for _ in range(11):
                self.now+=.35
                self.w.event(dict(kind='sem_radio'))
                sender.drain(events.append)
                p.last=self.now
                sender.update(self.now)
                self.assertTrue(self.w.recent())
                self.assertEqual(events[-1],dict(kind='sem_radio'))
                self.assertFalse(self.w.confirmed)
    def test_orphan_timeout_does_not_fake_confirmation(self):
        self._active()
        self._echo()
        self.now+=5.2
        self.assertTrue(self.w.is_set())
        report=self.w.summary()
        self.assertTrue(report['prazo_esgotado'] and report['maximo_solicitado'])
        self.assertFalse(report['maximo_conferido'])

    def test_rgb_unavailable_or_delayed(self):
        self.w.lamp=Mock(closing=False)
        send(self.now,self.ch,frame='011a23'*40)
        self.assertEqual(self.w.read()[0],((1,26,35),)*40)
        self.now+=.57
        self.assertIsNone(self.w.read())
        self.assertTrue(self.w.recent())
        send(self.now,self.ch,frame='bad')
        with self.assertRaises(Unsafe):self.w.read()
        self.assertTrue(self.w.recent())

    def test_discard_stale_display_ack(self):
        lamp=Mock()
        sender=guard.Sender(self.ch,live.PanelPulse(),threading.Event(),lamp)
        self.w.event(dict(kind='radio',pedido=70,protecao=False))
        self.w.light(count=3)
        sendbr=Mock()
        with patch.object(guard,'tick',return_value=65.):
            sender.drain(sendbr)
        sendbr.assert_not_called()
        lamp.emit.assert_not_called()

    def test_bounded_modes_do_not_start_worker(self):
        with patch.object(guard.CTX,'Process') as proc,patch.object(live,'session') as direct:
            for mode in ('sensor','luz','ensaio','prova','perfil'):
                guard.supervised(mode,Mock(),threading.Event(),pulse=live.PanelPulse())
            self.assertEqual(direct.call_count,5)
            proc.assert_not_called()

    def test_stopped_prevents_worker(self):
        e=threading.Event()
        e.set()
        with patch.object(guard.CTX,'Process') as proc:
            for mode in ('curva','livre'):
                with self.assertRaises(Unsafe):
                    guard.supervised(mode,Mock(),e,pulse=live.PanelPulse())
            proc.assert_not_called()

    def test_new_sensor_after_gap(self):
        for skip in [1.209,1.609]:
            radio=SimRadio()
            motor=Controller(radio,full_only=False)
            for i in range(60):
                now=i/3
                r,d=motor.read_step(Temperature(47.,now,i),lambda:now)
            self.assertLess(d.write,80)
            now+=skip
            for i in range(60,70):
                r,d=motor.read_step(Temperature(46.,now,i),lambda:now)
                self.assertTrue(d.fault and d.write==100)
                self.assertEqual(radio.writes[-1],255)
                now+=.33
            motor.stop()

if __name__=='__main__':unittest.main()
