"""Sem abrir USB, serviços ou a interface. Cada aviso usa uma amostra já recebida."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio.state import State,Values
from slstudio.routing import cooling_alert
from slstudio import lcscreen
from slstudio.app import App
from slguard.telemetry import MAX_READ

def healthy():
    return State(devices=(1,1,1),services=True,board='2 fios',vals=Values(25,34,1133,47),updated=20.)

class TestNotices(unittest.TestCase):
    def test_loss_of_lights_is_independent(self):
        for lock in (True,False):
            for lcd in (0,1,2):
                info=replace(healthy(),lock=lock,devices=(1,1,lcd))
                self.assertIsNone(cooling_alert(info,21))
    def test_old_cable_needs_both_interfaces(self):
        for count in ((0,0,1),(1,0,1),(0,1,1),(1,2,1)):
            info=replace(healthy(),devices=count)
            self.assertEqual(cooling_alert(info,21).badge,'Confira o dongle')
    def test_wireless_optional_for_validated_board(self):
        for board in ('4+2 validado','4+2 pendente'):
            for count in ((0,0,1),(1,0,1),(0,1,1),(1,2,1)):
                info=State(devices=count,board=board,services=False)
                self.assertIsNone(cooling_alert(info,9999))
    def test_zero_and_unknown_are_different(self):
        for rpm in (None,False,-1,3500,'1100'):
            info=replace(healthy(),vals=Values(rpm=rpm))
            self.assertEqual(cooling_alert(info,20).badge,'RPM sem confirmação')
        zero=replace(healthy(),vals=Values(rpm=0))
        self.assertIn('0 RPM',cooling_alert(zero,20).summary)
        self.assertIn('desligue',cooling_alert(zero,20).advice)
    def test_expired_data_is_not_positive_feedback(self):
        for now in (19.9,20+MAX_READ,20+MAX_READ+.1,float('nan')):
            self.assertEqual(cooling_alert(healthy(),now).badge,'RPM sem atualização')
        self.assertIsNone(cooling_alert(healthy(),20+MAX_READ-.01))
    def test_services_or_control_changed(self):
        for flag in (None,False):
            self.assertIn('L-Connect',cooling_alert(replace(healthy(),services=flag),21).summary)
        self.assertEqual(cooling_alert(replace(healthy(),warning='Confira a curva.'),21).advice,'Confira a curva.')
        self.assertIn('ligação',cooling_alert(replace(healthy(),board='Verificar cabo'),21).summary)
    def test_no_interference_on_stop(self):
        app=Mock()
        app.out.busy.return_value=True
        app.observe.last=State(board='indisponível')
        App.start_stop(app)
        app.out.stop.assert_called_once_with(return_light=True)
        app.out.start.assert_not_called()
        app.warn.assert_not_called()
    def test_loss_between_render_and_click(self):
        app=Mock()
        app.out.busy.return_value=False
        for change in (dict(services=False),dict(devices=(0,0,1)),dict(vals=Values(rpm=0)),dict(warning='Confira')):
            app.observe.last=replace(healthy(),**change)
            with patch('slstudio.routing.time.monotonic',return_value=21.):
                App.start_stop(app)
                App.repair(app)
                self.assertFalse(lcscreen.available(app.observe.last))
        app.out.start.assert_not_called()
        app.ask.assert_not_called()

if __name__=='__main__':unittest.main()
