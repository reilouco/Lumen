"""Transição no arquivo de teste. Sem mudar startup, serviços ou hardware."""
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch,Mock
import unittest,sys,tempfile,json,time
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import daily,library
from slstudio.app import App
from slstudio.state import State,Values

def healthy():
    return State(devices=(1,1,1),services=True,board='2 fios',
                 vals=Values(rpm=1240,temp=43),updated=time.monotonic())

class Prepare(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.reg=self.root/'placa.json'
        self.enterContext(patch('slstudio.daily.REGISTER',self.reg))
        self.enterContext(patch('slstudio.app.REGISTER',self.reg))
        self.app=a=Mock(exit_after=False)
        a.observe.last=healthy()
        for target in [a.out,a.clip,a.ryzen,a.on_fan]:target.busy.return_value=False
        a.lcd.active.return_value=False
        a.ask.return_value=True
        self.d=d=daily.Daily(a)
        a.daily=d
        d.enabled=True
        d.catalog=library.Catalog(self.root/'colecao')
        d.catalog.change(resume_leds=True,resume_lcd=True)
        d.catalog.bind('49dff570-0924-4a82-bf72-9c75d9710244',library.Choice('cpu',5))
        d.auto_lights=d.auto_lcd=True
        d.initialized=True
        self.addCleanup(d.close)
    def test_prepare_persists_without_asserting_new_wiring(self):
        d=self.d
        self.assertFalse(d.swap_paused())
        d.prepare_swap()
        self.app.stop_all.assert_called_once()
        self.assertFalse(d.auto_lcd or d.auto_lights or self.reg.exists())
        c=library.Catalog(d.catalog.root)
        self.assertTrue(c.preparing_swap and c.resume_leds and c.resume_lcd and c.follow)
        self.assertEqual(c.links,d.catalog.links)
        d.catalog=c
        d.auto_lcd=d.auto_lights=True
        with patch.object(d.live,'start') as start:
            d.startup(time.monotonic())
            self.assertFalse(d.auto_lcd or d.auto_lights)
            App.start_stop(self.app)
            App.play_on_fan(self.app)
            App.repair(self.app)
            d.toggle()
            d.begin()
            d.select(c.cards['cpu'])
            self.app.out.start.assert_not_called()
            self.app.on_fan.start.assert_not_called()
            start.assert_not_called()
    def test_cancel_does_not_resume_by_itself(self):
        self.d.prepare_swap()
        self.d.prepare_swap()
        self.assertFalse(self.d.swap_paused())
        self.assertFalse(library.Catalog(self.d.catalog.root).preparing_swap)
        self.assertFalse(self.d.auto_lights or self.d.auto_lcd)
        self.app.out.start.assert_not_called()
        self.app.stop_all.assert_called_once()
    def test_cannot_cancel_while_sensor_missing_or_changed(self):
        self.d.prepare_swap()
        self.app.observe.last=replace(healthy(),services=False)
        self.d.prepare_swap()
        self.assertTrue(self.d.swap_paused())
        self.app.observe.last=healthy()
        def lose(_):
            self.app.observe.last=replace(healthy(),devices=(0,0,1))
            return True
        self.app.ask.side_effect=lose
        self.d.prepare_swap()
        self.assertTrue(self.d.swap_paused())
    def test_path_to_usb_only_after_independent_confirmation(self):
        self.d.prepare_swap()
        for flag,usable in [('4+2 pendente',False),('4+2 validado',True)]:
            self.app.observe.last=replace(healthy(),board=flag,services=False,devices=(0,0,1))
            self.assertFalse(self.d.swap_paused())
            self.assertEqual(self.d.usb_ready(),usable)
        self.app.out.start.assert_not_called()
    def test_declined_or_failed_write_has_no_side_effects(self):
        self.app.ask.return_value=False
        self.d.prepare_swap()
        self.app.ask.return_value=True
        with patch.object(self.d.catalog,'save',side_effect=OSError):
            self.d.prepare_swap()
        self.assertFalse(self.d.swap_paused())
        self.app.stop_all.assert_not_called()
        self.assertTrue(self.d.auto_lights and self.d.auto_lcd)
    def test_old_catalog_and_malformed_flag(self):
        p=self.d.catalog.path
        doc=json.loads(p.read_text('utf-8'))
        del doc['preparing_swap']
        p.write_text(json.dumps(doc),'utf-8')
        legacy=library.Catalog(self.d.catalog.root)
        self.assertTrue(legacy.loaded and legacy.resume_lcd and not legacy.preparing_swap)
        doc['preparing_swap']=0
        p.write_text(json.dumps(doc),'utf-8')
        self.assertFalse(library.Catalog(self.d.catalog.root).loaded)
    def test_user_verifying_a_clip_is_not_interrupted(self):
        self.app.clip.busy.return_value=True
        self.d.prepare_swap()
        self.app.ask.assert_not_called()
        self.app.stop_all.assert_not_called()

if __name__=='__main__':unittest.main()

