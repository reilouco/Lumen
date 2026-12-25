"""Desconectar um cliente do Núcleo para a troca não transfere o motor."""
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch,Mock
import unittest,sys,tempfile,time
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import daily,library,resident,native_link as link
from slstudio.app import App
from slstudio.state import State

class Swap(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.reg=self.root/'placa.json'
        for module in (daily,resident):self.enterContext(patch.object(module,'REGISTER',self.reg))
        self.service=self.enterContext(patch.object(link,'service',return_value=157))
        self.parked=self.enterContext(patch.object(link,'parked',return_value=False))
        self.action=self.enterContext(patch.object(link.Action,'start',side_effect=AssertionError))
        self.app=a=Mock(exit_after=False,loaded=True,stopping=False)
        a.observe.last=State((1,1,1),False,'2 fios',updated=time.monotonic())
        for target in [a.out,a.clip,a.ryzen,a.on_fan]:target.busy.return_value=False
        a.ask.return_value=a.quiet.return_value=True
        a.lcd.active.return_value=False
        self.d=a.daily=d=daily.Daily(a)
        d.catalog=library.Catalog(self.root/'colecao')
        d.catalog.change(resume_leds=True,resume_lcd=True)
        d.enabled=d.initialized=True
        d.auto_lights=d.auto_lcd=True
        self.c=a.control=resident.Controller(a)
        self.addCleanup(d.close)
        self.addCleanup(self.action.assert_not_called)
    def connect(self):
        a,c=self.app,self.c
        c.launch=False
        c.mode='servico';c.phase='direct';c.native=True
        c.driver=a.lcd.motor=a.out=Mock()
        c.driver.busy.return_value=c.driver.screen_ready.return_value=True
        a.lcd.simulation=False
        a.lcd.active.return_value=True
    def test_disconnect_saves_only_pause_and_locks_reopen(self):
        self.connect()
        c,d,a=self.c,self.d,self.app
        App.prepare_cable(a)
        a.warn.assert_not_called()
        a.lcd.stop.assert_called_once()
        c.driver.stop.assert_called_once()
        self.assertEqual(c.phase,'ending')
        self.assertFalse(c.launch or d.auto_lights or d.auto_lcd or self.reg.exists())
        a.stop_all.assert_not_called()
        d.catalog=library.Catalog(d.catalog.root)
        self.assertTrue(d.catalog.preparing_swap and d.catalog.resume_leds and d.catalog.resume_lcd)
        a.lcd.active.return_value=False
        a.out=c.normal
        a.control=fresh=resident.Controller(a)
        with patch.object(fresh,'start') as start:
            fresh.tick()
            self.assertFalse(fresh.launch or fresh.active)
            start.assert_not_called()
    def test_never_disconnects_an_unrelated_session(self):
        self.connect()
        c,a=self.c,self.app
        for verb in ('testar','ativar','voltar','retomar','placa'):
            c.mode=verb
            App.prepare_cable(a)
        c.mode='servico'
        c.driver.screen_ready.return_value=False
        App.prepare_cable(a)
        c.driver.screen_ready.return_value=True
        a.lcd.simulation=True
        App.prepare_cable(a)
        c.driver.stop.assert_not_called()
        a.ask.assert_not_called()
        self.assertFalse(self.d.catalog.preparing_swap)
    def test_second_check_or_save_failure_does_nothing(self):
        self.connect()
        d,a=self.d,self.app
        a.ask.return_value=False
        d.prepare_swap()
        a.ask.return_value=True
        self.service.side_effect=[157,158]
        d.prepare_swap()
        self.service.side_effect=None
        with patch.object(d.catalog,'save',side_effect=OSError):
            d.prepare_swap()
        a.ask.side_effect=lambda prompt:self.reg.write_text('{}')
        d.prepare_swap()
        self.assertFalse(d.catalog.preparing_swap or d.swap_dialog)
        a.out.stop.assert_not_called()
        a.lcd.stop.assert_not_called()
        self.assertTrue(self.c.connected)
    def test_cancel_stays_detached_until_reconnect_and_works_after_return(self):
        d,a,c=self.d,self.app,self.c
        d.prepare_swap()
        self.assertTrue(d.swap_paused())
        self.assertFalse(c.launch)
        original=a.observe.last
        for kw in (dict(board='4+2 pendente'),dict(devices=(0,0,1)),dict(services=True),
                   dict(updated=0.),dict(services=None)):
            a.observe.last=replace(original,**kw)
            d.prepare_swap()
            self.assertTrue(d.catalog.preparing_swap)
        a.observe.last=original
        self.service.return_value=0
        c.parked=True
        d.prepare_swap()
        self.assertFalse(d.swap_paused() or c.launch or c.active or d.auto_lcd or d.auto_lights)
        self.assertTrue(c.parked)
        a.stop_all.assert_not_called()
    def test_switch_does_not_apply_to_registered_board(self):
        self.reg.write_text('{}')
        self.app.observe.last=replace(self.app.observe.last,board='4+2 validado')
        with patch.object(self.c,'pause_for_board') as park:App.prepare_cable(self.app)
        park.assert_called_once()
        self.assertFalse(self.d.catalog.preparing_swap)

if __name__=='__main__':unittest.main()
