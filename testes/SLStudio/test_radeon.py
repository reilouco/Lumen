"""Métricas AMD com tabelas sintéticas. Nenhum driver aberto nos testes unitários."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import radeon,state

class Readings(unittest.TestCase):
    def setUp(self):
        self.now=5
        self.reader=Mock()
        self.reader.read.return_value=(38,0)
        self.factory=Mock(return_value=self.reader)
        self.source=radeon.Demand(self.factory,lambda:self.now)
        self.addCleanup(self.source.close)

    def test_idle_legacy_and_gpu_demand(self):
        self.assertEqual(self.source.sample(True),radeon.EMPTY)
        self.source.request()
        self.assertEqual(self.source.sample(False),radeon.EMPTY)
        self.factory.assert_not_called()
        self.assertEqual(self.source.sample(True),(38,0))
        self.now+=1.55
        self.assertEqual(self.source.sample(True),(38,0))
        self.factory.assert_called_once()
        self.now+=1.55
        self.assertEqual(self.source.sample(True),radeon.EMPTY)
        self.reader.close.assert_called_once()
        self.assertEqual(self.reader.read.call_count,2)

    def test_busy_or_unavailable_driver_suppresses_retries(self):
        self.reader.read.side_effect=OSError()
        self.source.request()
        self.assertEqual(self.source.sample(True),radeon.EMPTY)
        self.now+=10
        self.source.request()
        self.assertEqual(self.source.sample(True),radeon.EMPTY)
        self.reader.close.assert_called_once()
        self.factory.assert_called_once()
        self.now+=51
        self.reader.read.side_effect=None
        self.source.request()
        self.assertEqual(self.source.sample(True),(38,0))
        self.assertEqual(self.factory.call_count,2)

    def test_no_cpu_substitution_or_invalid_metric(self):
        pm=radeon._Metrics()
        pm.sensors[32][:]=[1,51]
        self.assertEqual(radeon.values(pm),radeon.EMPTY)
        for t,use in [(130,101),(0,-1),(-1,180)]:
            pm.sensors[8][:]=[1,t]
            pm.sensors[19][:]=[1,use]
            self.assertEqual(radeon.values(pm),radeon.EMPTY)
        pm.sensors[8][:]=[1,38]
        pm.sensors[19][:]=[1,0]
        self.assertEqual(radeon.values(pm),(38,0))

    def test_only_one_target(self):
        card=radeon._Info()
        card.name=b'AMD Radeon RX 6600'
        card.index=4
        with self.assertRaises(OSError):radeon.adapter([card])
        card.present=1
        self.assertEqual(radeon.adapter([card]),4)
        other=radeon._Info.from_buffer_copy(card)
        other.bus=4
        with self.assertRaises(OSError):radeon.adapter([card,other])
        other.name=b'AMD Radeon RX 6600 XT'
        self.assertEqual(radeon.adapter([card,other]),4)

    def test_worker_mixes_only_gpu_fields_and_never_opens_lconnect(self):
        o=state.Observe(Mock(mode=0),start=False)
        o.gpu=self.source
        self.source.request()
        stats=Mock()
        stats.read.return_value=(8,33)
        no=Mock(side_effect=AssertionError())
        with patch.multiple(state,ResourceReader=no,read_report=lambda _:SimpleNamespace(checked=True),
                            service_state=lambda _:'ausente',ambilight_locked=lambda:False,
                            present_devices=lambda:{'tx':0,'rx':0,'lcd':1},
                            LocalCounters=lambda:stats,inspect_xpert=lambda:None), \
             patch.object(o.stop,'wait',side_effect=lambda _:o.stop.set()):
            o.worker()
        self.assertEqual(o.values(),state.Values(8,33,None,None,38,0))
        no.assert_not_called()
        self.reader.close.assert_called_once()

if __name__=='__main__':unittest.main()
