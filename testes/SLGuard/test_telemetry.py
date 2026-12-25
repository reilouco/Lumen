"""Consultas e comando --diagnostico com USB e L-Connect simulados."""
from pathlib import Path
import tempfile
import runpy
import sys
import contextlib
from io import StringIO
from types import SimpleNamespace
import queue
import unittest
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard import telemetry as tm, panel, windows, session, local, handover
from slguard.xpert import Xpert

HW=dict(tx=1,rx=1,lcd=1)
FULL=tm.Link((1,1,1),('ativo','ativo'))
ROW=dict(celsius=43.25,rpm=1144,pwm=143,wire=False,fg=False,header=1890,mb=False)
NEW=dict(ROW,pwm=6,wire=True,fg=True,mb=True)

class Records(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path=Path(td.name)/'placa.json'
        self.hw=HW.copy()
        self.devices=Mock(side_effect=lambda:self.hw.copy())
        self.states={n:'ativo' for n in tm.SERVICES}
        self.service=Mock(side_effect=lambda n:self.states[n])
        self.asked=Mock(return_value=ROW)
        self.start=Mock(return_value=SimpleNamespace())
        self.now=111.
    def ok(self,link=FULL):
        return tm.current(link,111.,self.devices,self.service,clock=lambda:self.now)
    def test_require_both_interfaces_and_services(self):
        self.assertTrue(self.ok())
        self.assertTrue(tm.snapshot(self.devices,self.service).ready)
        for key in ('tx','rx'):
            for count in (0,2,True,None):
                self.hw.update({key:count})
                self.assertFalse(self.ok())
                self.assertFalse(tm.snapshot(self.devices,self.service).ready)
            self.hw[key]=1
        self.hw.update(lcd=0)
        self.assertTrue(self.ok())
        for svc in tm.SERVICES:
            for status in ('ausente','parado','transição','erro'):
                self.states[svc]=status
                self.assertFalse(self.ok())
            self.states[svc]='ativo'
    def test_expired_or_clock_changed(self):
        for now in (110.9,114.,120.,float('nan')):
            self.now=now
            self.assertFalse(self.ok())
        self.now=113.999
        self.assertTrue(self.ok())
    def test_indicator_is_not_board_pwm(self):
        self.assertEqual(tm.pwm_value(ROW),143)
        for row in (NEW,dict(NEW,pwm=255),dict(ROW,pwm=6),dict(ROW,mb=1),dict(ROW,mb=None),
                    dict(ROW,pwm=False),dict(ROW,pwm=256),dict(ROW,pwm=-1),{}):
            self.assertIsNone(tm.pwm_value(row))
    def test_notices(self):
        self.assertEqual(tm.advice(ROW,False),'')
        self.assertEqual(tm.advice(NEW,True),'')
        self.assertIn('desligado',tm.advice(dict(NEW,mb=False),True))
        self.assertIn('sem confirmação',tm.advice(dict(NEW,mb=None),True))
        self.assertIn('desligue',tm.advice(dict(NEW,rpm=0),True))
        self.assertIn('dongle',tm.advice(dict(ROW,mb=True),False))
        for key in ('wire','fg'):
            for v in (1,0,None,'sim'):
                self.assertFalse(tm.matches(dict(NEW,**{key:v}),True))
                self.assertFalse(tm.matches(dict(NEW,**{key:v}),False))
                self.assertIn('diferem',tm.advice(dict(NEW,**{key:v}),True))

    def panel_once(self):
        shutdown=Mock()
        shutdown.is_set.side_effect=[False,True]
        a=SimpleNamespace(shutdown=shutdown,hold_read=Mock(),callbacks=queue.SimpleQueue())
        a.hold_read.is_set.return_value=False
        with patch.multiple(panel,present_devices=self.devices,service_state=self.service,inspect_xpert=Mock(),
                            live_lc=self.start,observe=self.asked):
            panel.App.worker(a)
        events=[]
        while not a.callbacks.empty():events.append(a.callbacks.get_nowait())
        return events
    def diagnostic(self):
        entry=ROOT/'Aplicativo'/'SL LCD Controle.pyw'
        self.states[handover.SERVICE]='ausente'
        self.states[handover.CORE]='ausente'
        out=StringIO()
        with patch.object(sys,'argv',[str(entry),'--diagnostico']),patch.object(sys,'path',list(sys.path)),\
             patch.multiple(windows,present_devices=self.devices,service_state=self.service,other_controllers=set),\
             patch.multiple(handover,start_type=lambda _: 'ausente',inspect_xpert=lambda:Xpert('ausente')),\
             patch.multiple(local,live_lc=self.start,observe=self.asked,REGISTER=self.path,
                            get_binding=lambda:None,fan_xpert=lambda:'máximo salvo'),\
             patch.object(session,'last_evidence',return_value=None),contextlib.redirect_stdout(out):
            runpy.run_path(str(entry),run_name='__main__')
        return out.getvalue()
    def test_no_access_without_usb(self):
        for key in ('tx','rx'):
            self.hw[key]=0
            self.assertNotIn('1144',self.diagnostic())
            self.assertEqual(self.panel_once()[-1],('offline',None))
            self.hw[key]=1
        self.states[tm.SERVICES[1]]='parado'
        self.assertNotIn('1144',self.diagnostic())
        self.assertEqual(self.panel_once()[-1],('offline',None))
        self.start.assert_not_called()
        self.asked.assert_not_called()
    def test_removed_during_query(self):
        def answer(_):
            self.hw['tx']=0
            return dict(ROW)
        self.asked.side_effect=answer
        result=self.diagnostic()
        self.assertIn('desconectado',result)
        self.assertNotIn('1144',result)
        self.hw['tx']=1
        self.assertEqual(self.panel_once()[-1],('offline',None))
    def test_service_lost_while_reading(self):
        def answer(_):
            self.states[tm.SERVICES[1]]='transição'
            return dict(ROW)
        self.asked.side_effect=answer
        self.assertEqual(self.panel_once()[-1],('offline',None))
    def test_correct_diagnostic_source(self):
        self.assertIn('1144',self.diagnostic())
        tag,event=self.panel_once()[-1]
        self.assertEqual(tag,'lc')
        self.assertIn('started',event)
        self.path.write_text('{}')
        self.assertNotIn('1144',self.diagnostic())
        self.asked.return_value=dict(NEW,mb=False)
        self.assertIn('desligado',self.diagnostic())

if __name__=='__main__':unittest.main()

