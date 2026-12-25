"""Retomada do 4+2 em pastas temporárias. Nada é enviado ao hardware."""
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import json
import sys
import tempfile
import threading
import time
import unittest

sys.path[:0]=[str(Path(__file__).resolve().parents[2]/'outputs'),str(Path(__file__).resolve().parent)]
from slguard import board
from slguard.protocol import Unsafe
from slstudio import daily, display, library, media, radio, resume, sync
from slstudio.app import App
from slstudio.state import State,Preferences
from test_light import TX,RX,b,original


class Startup(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.reg=self.home/'placa.json'
        self.enterContext(patch.object(daily,'REGISTER',self.reg))
        board.save_report(self.reg,(1910,1430,1880,1870,53.))
        self.report=board.read_report(self.reg)
        self.rkey=resume.radio_key(self.report,b)
        self.lkey=resume.lcd_key(self.report,'Visor-1')
        self.assertTrue(resume.valid(self.rkey) and resume.valid(self.lkey))
        self.c=library.Catalog(self.home/'catalogo')
        self.c.change(resume_leds=True,resume_lcd=True,preparing_swap=True,
                      base=library.Choice('cpu',103))
        self.now=time.monotonic()
        self.a=a=Mock(exit_after=False,loaded=True)
        a.observe.last=State((1,1,1),False,'4+2 validado',updated=self.now)
        a.pref=Preferences()
        a.clip.busy.return_value=a.on_fan.busy.return_value=a.lcd.active.return_value=a.out.busy.return_value=False
        a.out.stop_event=threading.Event()
        a.lcd.stop_event=threading.Event()
        a.src.status.return_value=(SimpleNamespace(age=5),60.,'')
        a.renderer.snapshot=(object(),self.now-1,4,'')
        self.d=a.daily=daily.Daily(a)
        self.addCleanup(self.d.close)
        self.d.enabled=True
        self.d.catalog=self.c
        self.d.watch.state=daily.profiles.Profiles((),True)
        self.d.live.start=Mock(side_effect=AssertionError('Não abrir L-Connect'))
        self.d.preview=Mock(side_effect=lambda card:setattr(a,'pref',replace(a.pref,scene=card.scene(self.c.root))))
        self.d.read_selection(True)
        self.d.limit=self.now+100

    def boot(self,lights=True,screen=True):
        self.c.change(direct_leds=self.rkey if lights else '',direct_lcd=self.lkey if screen else '')
        restored=library.Catalog(self.c.root)
        self.assertTrue(restored.loaded)
        self.d.catalog=restored
        self.d.direct=resume.Pending.from_catalog(restored)
        self.d.auto_lights=self.d.auto_lcd=False
        self.d.startup(self.now)

    def advance(self):
        self.a.renderer.snapshot=(object(),self.now+.1,5,'')
        for i in range(1,6):self.d.startup(self.now+.2*i)

    def test_remember_only_confirmed_channels_opt_out_and_never_implicitly_start(self):
        a,d=self.a,self.d
        a.out.mode=1
        a.out.busy.return_value=True
        a.out.state=sync.Snapshot(phase='running',direct_key=self.rkey)
        a.lcd.active.return_value=True
        a.lcd.simulation=True
        a.lcd.sent=5
        a.lcd.direct_key=self.lkey
        for name in ('direct_leds','direct_lcd'):
            with self.assertRaises(ValueError):d.remember_direct(name,True)
        a.lcd.simulation=False
        a.out.state=replace(a.out.state,pixels=sync.palette(),count=1)
        for name in ('direct_leds','direct_lcd'):d.remember_direct(name,True)
        saved=library.Catalog(self.c.root)
        self.assertEqual((saved.direct_leds,saved.direct_lcd),(self.rkey,self.lkey))
        self.assertNotIn('visor-1',self.c.path.read_text().lower())
        self.assertNotIn(b.fan.hex(),self.c.path.read_text().lower())
        a.out.stop_event.set()
        a.lcd.stop_event.set()
        for name in ('direct_leds','direct_lcd'):
            self.assertFalse(resume.confirmed(a,name))
            d.remember_direct(name,False)
        self.assertFalse(library.Catalog(self.c.root).direct_leds)
        self.assertFalse(library.Catalog(self.c.root).direct_lcd)
        a.out.start.assert_not_called()
        a.lcd.start.assert_not_called()

    def test_legacy_or_corrupt_choice_does_not_open_direct_channels(self):
        self.d.auto_lights=self.d.auto_lcd=True
        self.advance()
        self.a.out.start.assert_not_called()
        self.a.lcd.start.assert_not_called()
        doc=json.loads(self.c.path.read_bytes())
        doc.update(direct_leds=True,direct_lcd='yes')
        self.c.path.write_text(json.dumps(doc),encoding='utf-8')
        back=library.Catalog(self.c.root)
        self.assertTrue(back.loaded)
        self.assertFalse(back.direct_leds or back.direct_lcd)
        self.assertEqual(back.base,self.c.base)

    def test_once_on_tray_after_migration_even_while_original_is_paused(self):
        App.select_connection(self.a)
        self.assertEqual(self.a.pref.mode,1)
        self.boot()
        self.assertTrue(self.d.direct.warming)
        self.a.lcd.start.assert_not_called()
        self.advance()
        self.a.out.start.assert_called_once_with(1,expected=self.rkey)
        self.a.lcd.start.assert_called_once_with(expected=self.lkey)
        self.assertEqual(self.d.usb_scene,self.c.cards['cpu'].scene(self.c.root))
        self.assertFalse(self.d.direct.warming)
        self.d.live.start.assert_not_called()

    def test_no_dongle_can_resume_lcd_and_never_substitute_legacy_service(self):
        self.a.observe.last=replace(self.a.observe.last,devices=(0,0,1))
        self.boot()
        self.advance()
        self.a.lcd.start.assert_called_once_with(expected=self.lkey)
        self.a.out.start.assert_not_called()
        self.d.startup(self.now+101)
        self.assertFalse(self.d.direct.leds)
        self.d.live.start.assert_not_called()

    def test_late_radio_does_not_restart_screen(self):
        a=self.a
        a.observe.last=replace(a.observe.last,devices=(0,0,1))
        self.boot()
        self.advance()
        a.observe.last=replace(a.observe.last,devices=(1,1,1))
        self.d.startup(self.now+2)
        a.lcd.start.assert_called_once_with(expected=self.lkey)
        a.out.start.assert_called_once_with(1,expected=self.rkey)

    def test_renderer_timeout_and_manual_change_have_priority(self):
        self.boot(lights=False)
        self.d.startup(self.now+.3)
        self.a.pref=replace(self.a.pref,scene=media.Screen(face=2))
        self.advance()
        self.assertFalse(self.d.direct.warming)
        self.a.lcd.start.assert_not_called()
        self.boot(lights=False)
        self.a.observe.last=replace(self.a.observe.last,updated=self.now+7)
        self.d.startup(self.now+7)
        self.assertFalse(self.d.direct.lcd)
        self.a.lcd.start.assert_not_called()

    def test_disable_when_operator_stops(self):
        self.boot(lights=False)
        self.d.stop()
        self.advance()
        self.a.lcd.start.assert_not_called()

    def test_no_attempt_with_owner_unknown_sensor_cable_or_stale_inventory(self):
        a=self.a
        hw=a.observe.last
        for changed in [dict(board='2 fios',services=True),dict(board='4+2 pendente'),
                        dict(board='Verificar cabo'),dict(services=True),dict(services=None),
                        dict(updated=self.now-10),dict(devices=(1,0,2))]:
            a.observe.last=replace(hw,**changed)
            self.boot()
            self.advance()
        a.out.start.assert_not_called()
        a.lcd.start.assert_not_called()

    def test_leds_do_not_depend_on_screen_and_failure_does_not_loop(self):
        a=self.a
        a.observe.last=replace(a.observe.last,devices=(1,1,0))
        a.out.start.side_effect=RuntimeError('Rádio ocupado')
        self.boot()
        self.advance()
        a.out.start.assert_called_once_with(1,expected=self.rkey)
        a.lcd.start.assert_not_called()
        self.assertFalse(self.d.direct.leds)

    def test_key_renewal_and_device_swap(self):
        report=replace(self.report,receipt='0'*64)
        self.assertEqual(self.lkey,resume.lcd_key(self.report,'VISOR-1'))
        self.assertNotEqual(self.lkey,self.rkey)
        old=resume._key(self.report,b'R',b.fan+b.master+bytes((b.channel,b.slot)))
        with self.assertRaises(Unsafe):resume.verify(old,self.rkey)
        for key in [resume.lcd_key(report,'Visor-1'),resume.lcd_key(self.report,'Visor-2'),
                    self.rkey, '']:
            with self.assertRaises(Unsafe):resume.verify(self.lkey,key)
        self.assertNotEqual(self.rkey,resume.radio_key(report,b))
        self.assertNotEqual(self.rkey,resume.radio_key(self.report,replace(b,fan=b'outros')))

    def test_other_lcd_rejected_before_pipe(self):
        lcd=display.LCD(self.a.renderer,self.a.out)
        with patch.object(display,'ready',return_value=self.report),patch.object(display,'Pipe') as pipe,\
             patch.object(display,'lcd_instance',return_value='Visor-2'):
            lcd.run(False,self.lkey)
            self.assertEqual(lcd.status,'Tela suspensa')
            self.assertIn('mudou',lcd.detail)
            pipe.assert_not_called()
        with self.assertRaises(Unsafe):lcd.start(simulate=True,expected=self.lkey)

    def test_other_receiver_does_not_send_or_replace_scene(self):
        tx=TX();rx=RX(tx)
        with patch.object(radio,'check_idle'),patch.object(radio,'read_report',return_value=self.report),\
             patch.object(radio,'board_scene') as scene:
            with self.assertRaises(Unsafe):
                radio.board_run(tx,rx,b.master,Mock(),Mock(),threading.Event(),expected=self.lkey)
            scene.assert_not_called()
            self.assertEqual(tx.items,[])

    def test_unknown_scene_never_replaced_at_startup(self):
        tx=TX();rx=RX(tx)
        tx.key=b'new!'
        with patch.object(radio,'check_idle'),patch.object(radio,'read_report',return_value=self.report),\
             patch.object(radio.Effect,'from_disk',return_value=original),\
             patch.object(radio.Effect,'from_local',return_value=original):
            with self.assertRaises(radio.NewScene):
                radio.board_run(tx,rx,b.master,Mock(),Mock(),threading.Event(),expected=self.rkey)
            self.assertEqual(tx.items,[])

    def test_no_temporary_override_or_motor_or_legacy_with_direct_credentials(self):
        obj=sync.LightingOutput(Mock(),Mock())
        with patch.object(sync,'REGISTER',self.reg):
            for mode in [0,2]:
                with self.assertRaises(Unsafe):obj.start(mode,expected=self.rkey)
            okay=radio.SceneConsent(b,original.key,original,self.now+30)
            with self.assertRaises(Unsafe):obj.start(1,expected=self.rkey,authorized_mode=okay)
        self.assertFalse(obj.busy())


if __name__=='__main__':unittest.main()
