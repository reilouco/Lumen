"""Tempo, shell e SL simulados. Não abre a tela ou o rádio."""
from dataclasses import replace
from pathlib import Path
import sys,unittest
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio.state import State,Values
from slstudio.notices import CoolingNotices
from slstudio.desktop import Tray,TITLE
from slstudio.daily import Daily

def sample(at,rpm=1160,**changes):
    return replace(State(devices=(1,1,1),services=True,board='2 fios',
                         vals=Values(rpm=rpm),updated=at),**changes)


class TrayNotices(unittest.TestCase):
    def setUp(self):
        self.logic=CoolingNotices(0)
        self.tray=Tray(False)
        self.tray.icon=Mock()
        self.tray.ready=True
        self.addCleanup(self.tray.close)
    def feed(self,s,now=None,simulation=False):
        event=self.logic.update(s,s.updated if now is None else now,simulation=simulation)
        self.tray.display_notice(event)
        return event
    def test_one_notification_despite_multiple_faults_and_escalate_for_zero(self):
        self.feed(sample(1))
        self.feed(sample(2,services=False))
        self.assertIsNone(self.feed(sample(3,rpm=None)))
        self.feed(sample(4,devices=(0,0,1)))
        self.assertIn('dongle',self.tray.icon.title)
        for i in range(500):
            self.feed(sample(5+i,services=None if i%2 else False))
        self.tray.icon.notify.assert_called_once()
        self.feed(sample(505,0))
        self.feed(sample(506,None))
        self.feed(sample(507,0))
        self.assertEqual(self.tray.icon.notify.call_count,2)
        self.assertIn('0 RPM',self.tray.icon.notify.call_args.args[0])
    def test_zero_is_immediate_even_during_logon(self):
        self.assertTrue(self.feed(sample(1,0)).announce)
        self.assertIsNone(self.feed(sample(2,0)))
    def test_stalled_update_is_not_zero(self):
        self.feed(sample(1))
        self.assertIsNone(self.feed(sample(1),4))
        event=self.feed(sample(1,0),6)
        self.assertFalse(event.alert.urgent)
        self.assertIn('atualização',self.tray.icon.title)
    def test_transient_loss_resolves_silently(self):
        self.feed(sample(1))
        self.feed(sample(2,services=False))
        self.feed(sample(3))
        self.feed(sample(4,devices=(1,0,1)))
        self.feed(sample(5))
        self.tray.icon.notify.assert_not_called()
    def test_boot_and_stalled_first_sample(self):
        for i in range(25):self.feed(State(),i)
        self.tray.icon.notify.assert_called_once()
        self.feed(sample(25,None))
        self.tray.icon.notify.assert_called_once()
    def test_no_alarm_on_intentional_usb_setup_or_mock(self):
        for mode in ('4+2 pendente','4+2 validado'):
            for at in (0,10,20,30):
                self.feed(sample(at,0,board=mode,devices=(0,0,1),services=False))
                self.feed(sample(at,0),simulation=True)
        self.tray.icon.notify.assert_not_called()
    def test_latched_until_stable_and_then_rearm(self):
        self.feed(sample(1,0))
        for now in range(2,9):
            self.feed(sample(now))
        self.feed(sample(9,0))
        self.tray.icon.notify.assert_called_once()
        self.tray.icon.remove_notification.assert_not_called()
        for now in range(10,19):
            self.feed(sample(now))
        self.tray.icon.remove_notification.assert_called_once()
        self.assertEqual(self.tray.icon.title,TITLE)
        self.feed(sample(19,0))
        self.assertEqual(self.tray.icon.notify.call_count,2)
    def test_broken_shell_ignores_duplicate_calls(self):
        self.tray.icon.notify.side_effect=OSError('Explorer')
        for i in range(1,12):self.feed(sample(i,0))
        self.tray.icon.notify.assert_called_once()
    def test_daily_delivers_without_rendering_or_writing(self):
        d=Mock(enabled=True,background=False,page=None,usb_scene=None,tray=self.tray,notices=self.logic)
        d.app.exit_after=False
        d.app.observe.last=sample(1,0)
        d.app.out.mode=0
        with patch('slstudio.daily.time.monotonic',return_value=1):
            Daily.tick(d)
        self.tray.icon.notify.assert_called_once()
        d.app.out.start.assert_not_called()
        d.app.out.stop.assert_not_called()
        d.app.paint.assert_not_called()

if __name__=='__main__':unittest.main()

