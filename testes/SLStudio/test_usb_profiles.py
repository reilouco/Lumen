"""Transições da biblioteca com o editor e um visor USB simulado. Nenhum acesso a dispositivos."""
from pathlib import Path
from types import SimpleNamespace
import sys,time,unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import daily,library,media
from slstudio.state import State
from slstudio.app import App

class ProfilesViaUSB(unittest.TestCase):
    def setUp(self):
        a=self.a=Mock()
        a.exit_after=False
        a.ask.return_value=True
        a.clip.busy.return_value=a.on_fan.busy.return_value=a.lcd.active.return_value=False
        a.lcd.simulation=False
        a.observe.last=State((0,0,1),False,'4+2 validado',updated=time.monotonic())
        a.renderer.snapshot=(object(),0,1,'')
        a.src.status.return_value=(object(),60.,'')
        a.lcd.start.side_effect=lambda **kw:setattr(a.lcd.active,'return_value',True)
        d=a.daily=self.d=daily.Daily(a)
        d.enabled=True
        d.preview=Mock(side_effect=lambda card:setattr(a.pref,'scene',card.scene(d.catalog.root)))
        d.apply_choice(library.Choice('orbita'))
        d.preview(d.catalog.cards['orbita'])
        self.enterContext(patch('slstudio.app.read_report',return_value=SimpleNamespace(checked=True)))
        self.addCleanup(d.close)
    def test_follow_after_confirmation(self):
        a,d=self.a,self.d
        self.assertTrue(d.match_usb())
        d.apply_choice(library.Choice('cpu'))
        a.lcd.start.assert_not_called()
        d.preview(d.catalog.cards['cpu'])
        App.toggle_screen(a)
        a.lcd.start.assert_called_once_with()
        self.assertTrue(d.usb_follows())
        self.assertIn('Artemis',a.ask.call_args.args[0])
        d.apply_choice(library.Choice('orbita'))
        self.assertEqual(a.pref.scene.face,6)
        d.apply_choice(library.Choice('cpu'))
        self.assertEqual(a.pref.scene.face,7)
        a.pref.scene=media.Screen(face=0)
        d.apply_choice(library.Choice('load'))
        self.assertEqual(a.pref.scene.face,0)
        self.assertIsNone(d.usb_scene)
        a.lcd.start.assert_called_once()
    def temperature(self):
        a,d=self.a,self.d
        d.apply_choice(library.Choice('cpu'))
        d.preview(d.catalog.cards['cpu'])
        a.ryzen.busy.return_value=False
        a.ryzen.start.side_effect=lambda:setattr(a.ryzen.busy,'return_value',True)
        a.ryzen.stop.side_effect=lambda:setattr(a.ryzen.busy,'return_value',False)
        App.toggle_screen(a)
        return a,d
    def test_sensor_session_follows_profile_only_once(self):
        a,d=self.temperature()
        a.ryzen.start.assert_not_called()
        App.toggle_sensor(a)
        self.assertIn('vídeos',a.ask.call_args.args[0])
        self.assertIs(d.ryzen_session,a.lcd.worker)
        d.apply_choice(library.Choice('orbita'))
        d.apply_choice(library.Choice('cpu'))
        a.ryzen.start.assert_called_once()
        a.ryzen.stop.assert_not_called()
        App.toggle_screen(a)
        a.ryzen.stop.assert_called_once()
        self.assertIsNone(d.ryzen_session)
    def test_sensor_cancel_or_replacement_while_asking(self):
        a,d=self.temperature()
        a.ask.return_value=False
        App.toggle_sensor(a)
        a.ask.side_effect=lambda msg:setattr(a.lcd,'worker',object()) or True
        App.toggle_sensor(a)
        self.assertIsNone(d.ryzen_session)
        a.ryzen.start.assert_not_called()
    def test_sensor_manual_edit_detaches(self):
        a,d=self.temperature()
        App.toggle_sensor(a)
        a.pref.scene=media.Screen(face=0)
        d.apply_choice(library.Choice('orbita'))
        a.ryzen.stop.assert_called_once()
        self.assertIsNone(d.ryzen_session)
        self.assertIsNone(d.usb_scene)
    def test_sensor_stoppable_during_video(self):
        a,d=self.temperature()
        App.toggle_sensor(a)
        d.apply_choice(library.Choice('orbita'))
        App.toggle_sensor(a)
        self.assertIsNone(d.ryzen_session)
        self.assertTrue(d.usb_follows())
        a.ryzen.stop.assert_called_once()
        d.apply_choice(library.Choice('cpu'))
        a.ryzen.start.assert_called_once()
    def test_sensor_manual_never_linked(self):
        a,d=self.temperature()
        d.manual=d.choice
        App.toggle_sensor(a)
        self.assertNotIn('vídeos',a.ask.call_args.args[0])
        self.assertIsNone(d.ryzen_session)
        a.ryzen.start.assert_called_once()
    def test_cancel_keeps_preview(self):
        self.a.ask.return_value=False
        App.toggle_screen(self.a)
        self.a.lcd.start.assert_not_called()
        self.assertIsNone(self.d.usb_scene)
    def test_change_during_confirmation(self):
        def changed(msg):
            self.a.observe.last=State((0,0,0),False,'4+2 validado',updated=time.monotonic())
            return True
        self.a.ask.side_effect=changed
        App.toggle_screen(self.a)
        self.a.lcd.start.assert_not_called()
    def test_two_wires_never_opens_usb(self):
        a=self.a
        a.observe.last=State((1,1,1),True,'2 fios',media.Values(13,50,1300,44),time.monotonic())
        self.assertFalse(self.d.match_usb())
        App.toggle_screen(a)
        a.lcd.start.assert_called_once_with(simulate=True)
        a.ask.assert_not_called()
        self.assertIsNone(self.d.usb_scene)
    def test_disabled_manual_direct_untouched(self):
        self.d.catalog.follow=False
        App.toggle_screen(self.a)
        self.d.apply_choice(library.Choice('load'))
        self.assertEqual(self.a.pref.scene.face,6)
        self.assertIsNone(self.d.usb_scene)
    def test_auto_resume_once_normal_setup(self):
        a,d=self.a,self.d
        a.loaded=d.initialized=True
        a.pref.source=0
        a.out.busy.return_value=False
        d.live.start=Mock()
        d.auto_lights=d.auto_lcd=True
        d.watch.state=daily.profiles.Profiles((),True)
        a.observe.last=State((1,1,1),True,'2 fios',media.Values(13,50,1300,44),time.monotonic())
        with patch.object(daily,'REGISTER') as reg,patch.object(daily.lcscreen,'REGISTER') as screen_reg:
            reg.exists.return_value=screen_reg.exists.return_value=False
            for _ in range(10):d.startup(time.monotonic())
        a.out.start.assert_called_once_with(0)
        d.live.start.assert_called_once()
        a.lcd.start.assert_not_called()
    def test_auto_no_motor_or_usb_on_bad_state(self):
        a,d=self.a,self.d
        a.loaded=d.initialized=True
        a.pref.source=0
        a.out.busy.return_value=False
        d.live.start=Mock()
        d.auto_lights=d.auto_lcd=True
        d.watch.state=daily.profiles.Profiles((),True)
        with patch.object(daily,'REGISTER') as reg:
            reg.exists.return_value=False
            for rpm in (0,None):
                a.observe.last=State((1,1,1),True,'2 fios',media.Values(13,50,rpm,44),time.monotonic())
                d.startup(time.monotonic())
            self.assertTrue(d.auto_lights and d.auto_lcd)
            reg.exists.return_value=True
            a.observe.last=State((1,1,1),True,'2 fios',media.Values(13,50,1300,44),time.monotonic())
            d.startup(time.monotonic())
        self.assertFalse(d.auto_lights or d.auto_lcd)
        a.out.start.assert_not_called()
        d.live.start.assert_not_called()
        a.lcd.start.assert_not_called()
if __name__=='__main__':unittest.main()
