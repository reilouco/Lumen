from pathlib import Path
import tempfile
import json
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard.board import evaluate, read_report, save_report, archive, invalidate_report
from slguard import session as live

VALUES=(1897,1470,1896,1876,55.5)


class ProfileTest(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'placa.json'

    def blocked(self):
        with patch.object(live,'REGISTER',self.path),patch.object(live,'last_evidence') as last:
            last.return_value.mode='prova'
            self.assertFalse(live.proven(None))

    def test_only_confirmed_observations(self):
        self.assertFalse(read_report(self.path).checked)
        self.assertFalse(evaluate(VALUES,False)[0])
        self.assertTrue(evaluate(VALUES,True)[0])
        save_report(self.path)
        self.assertFalse(read_report(self.path).checked)
        self.blocked()
        save_report(self.path,VALUES)
        self.assertTrue(read_report(self.path).checked)
        self.assertEqual(read_report(self.path).values,VALUES)
        self.blocked()

    def test_incomplete_or_failed_data(self):
        save_report(self.path)
        for vals in (VALUES[:3],(0,*VALUES[1:]),(1898,1887,1890,1850,54.1),
                     (*VALUES[:4],65),(*VALUES[:4],float('nan')),(*VALUES[:4],True)):
            with self.assertRaises(ValueError):save_report(self.path,vals)
            self.assertFalse(read_report(self.path).checked)
            self.blocked()

    def test_corrupt_file_never_removes_lock(self):
        for txt in ('{}','null',']','x'*4097,'{"profile":"4+2","confirmed":true}'):
            self.path.write_text(txt,encoding='utf-8')
            self.assertFalse(read_report(self.path).checked)
            self.blocked()
        save_report(self.path,VALUES)
        info=json.loads(self.path.read_text(encoding='utf-8'))
        info['rpm'][2]=700
        self.path.write_text(json.dumps(info),encoding='utf-8')
        self.assertFalse(read_report(self.path).checked)
        self.blocked()

    def test_failed_recheck_revokes_services_without_unlocking_motor(self):
        self.assertFalse(invalidate_report(self.path))
        self.assertFalse(self.path.exists())
        save_report(self.path,VALUES)
        self.assertTrue(invalidate_report(self.path))
        self.blocked()
        self.assertFalse(read_report(self.path).checked)
        self.assertFalse(invalidate_report(self.path))
        self.assertEqual(json.loads(self.path.read_text('utf-8'))['previous_measurements'],list(VALUES))
        save_report(self.path,VALUES)
        self.assertTrue(read_report(self.path).checked)
        self.blocked()
    def test_explicit_return_archives_values(self):
        save_report(self.path,VALUES)
        archive(self.path)
        self.assertFalse(self.path.exists())
        saved=list((self.path.parent/'historico-placa').glob('*.json'))
        self.assertEqual(len(saved),1)
        self.assertEqual(read_report(saved[0]).values,VALUES)

if __name__=='__main__':unittest.main()
