"""Confirmação só com dados sintéticos e diretórios descartáveis."""
from pathlib import Path
import tempfile
import json
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard import followup as f
from slguard.board import evaluate, read_report, save_report, archive, invalidate_report

VALUES=(1897,1470,1896,1876,55.5)
EMPTY=(None,)*4
READINGS=(f.Reading(44,1200),f.Reading(45.75,1240),f.Reading(46,1255),f.Reading(52,1420))


class Comparisons(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'placa.json'
        save_report(self.path,VALUES)
        self.raw=self.path.read_bytes()
        self.board=read_report(self.path)
        self.ref=self.board.receipt

    def stored(self,rows=READINGS):
        return f.save(self.path,self.ref,rows)

    def test_receipt_not_created_by_preview(self):
        archive(self.path)
        self.assertFalse(f.summary(self.path)['registro'])
        with self.assertRaises(ValueError):self.stored()
        self.assertFalse(self.path.exists())
        self.assertFalse(f._file(self.path).exists())
        save_report(self.path)
        with self.assertRaises(ValueError):self.stored()
        self.assertFalse(read_report(self.path).checked)
        self.assertFalse(f._file(self.path).exists())

    def test_cold_not_allowed_to_overlap(self):
        self.assertFalse(evaluate((1800,1620,1800,1600,55),True)[0])
        self.assertFalse(evaluate((1800,1620,1800,1620,55),True)[0])
        for bad in (float('nan'),float('inf'),True,None,10**325):
            self.assertFalse(evaluate((*VALUES[:4],bad),True)[0])

    def test_empty_and_localized(self):
        self.assertIsNone(f.parse(' ',''))
        for rpm in ('1 900','1.900','1\u202f900','1\xa0900','1900'):
            self.assertEqual(f.parse('50,125',rpm),f.Reading(50.125,1900))
        self.assertEqual(f.parse('50.1','0').rpm,0)
        self.assertEqual(f.parse('55','1470').target,75)
        self.assertEqual(f.parse('70','1851').target,100)
        self.assertEqual(f.parse('40','1120').target,60)

    def test_partial_or_garbage_not_converted(self):
        for a,b in (('','0'),('45',''),('nan','1900'),('1e2','1500'),('1,5','900'),
                    ('44.45','1.5'),('44,4444','1500'),('45','-1'),('45','01.234'),('45','1,5')):
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):f.parse(a,b)
        for t,r in [(True,1200),(56,1.3),(110,False),(19,None),(None,1700),(float('nan'),1240),(10**320,1200)]:
            with self.assertRaises(ValueError):f.Reading(t,r)

    def test_only_annotates(self):
        note=self.stored()
        self.assertEqual(note.readings,READINGS)
        self.assertEqual(self.raw,self.path.read_bytes())
        result=f.summary(self.path)
        self.assertTrue(result['registro'])
        self.assertEqual(result['etapas'][f.STEPS[1]]['alvo_PWM'],66)
        self.assertIn('+180 RPM',result['variação'])
        self.assertFalse(result['leitura_ao_vivo'])
        self.assertFalse(result['controle_exclusivo_da_BIOS_comprovado'])
        self.assertEqual(self.board,read_report(self.path))
        self.assertNotEqual(f._file(self.path),self.path)
        with self.assertRaises(ValueError):self.stored(EMPTY)
        self.assertEqual(f.load(self.path,self.board),note)

    def test_partial_history(self):
        note=self.stored((READINGS[0],None,None,None))
        self.assertEqual(note.readings[0],READINGS[0])
        self.assertEqual(len(f.summary(self.path)['etapas']),1)
        self.assertEqual(f.review(self.board,note.readings).level,'pending')
        self.assertIn('suspensão',f.review(self.board,(*READINGS[:2],None,None)).message)

    def test_new_and_invalid_registrations_clear_comparison(self):
        self.stored()
        self.assertTrue(invalidate_report(self.path))
        self.assertIsNone(f.summary(self.path)['registro'])
        save_report(self.path,VALUES)
        self.assertNotEqual(read_report(self.path).receipt,self.ref)
        with self.assertRaises(ValueError):self.stored()
        self.assertIsNone(f.summary(self.path)['registro'])
        self.assertTrue(read_report(self.path).checked)
        self.assertEqual(f.load(self.path,read_report(self.path)).readings,EMPTY)
        archive(self.path)
        self.assertFalse(self.path.exists())
        self.assertIsNone(f.summary(self.path)['registro'])

    def test_same_time_edited_measurement(self):
        self.stored()
        raw=json.loads(self.raw)
        raw['rpm'][0]=1888
        self.path.write_text(json.dumps(raw),encoding='utf-8')
        self.assertNotEqual(self.ref,read_report(self.path).receipt)
        self.assertIsNone(f.summary(self.path)['registro'])
        with self.assertRaises(ValueError):self.stored()

    def test_race_or_io_failure_does_not_authorize_or_restore(self):
        with patch.object(f,'atomic',side_effect=OSError()):
            with self.assertRaises(OSError):self.stored()
        self.assertEqual(self.raw,self.path.read_bytes())
        original=f.atomic
        def revoked(path,data):
            original(path,data)
            invalidate_report(self.path)
        with patch.object(f,'atomic',side_effect=revoked):
            with self.assertRaises(ValueError):self.stored()
        self.assertFalse(read_report(self.path).checked)
        self.assertIsNone(f.summary(self.path)['registro'])

    def test_invalid_notes_leave_cable_alone(self):
        self.stored()
        file=f._file(self.path)
        valid=json.loads(file.read_text('utf-8'))
        for doc in (None,[],{},dict(valid,date=None),dict(valid,source='automático'),
                    dict(valid,rows=[[44,1710]]),dict(valid,rows=[None]*4),
                    dict(valid,rows=[[45.5,False]]*4),dict(valid,rows=[[float('nan'),1120]]*4),
                    dict(valid,rows=[[45,600,0]]*4),dict(valid,points=[])):
            file.write_text(json.dumps(doc),encoding='utf-8')
            self.assertIsNone(f.summary(self.path)['registro'])
        for raw in (b'\xff',b'x'*4097,b'['*1050):
            file.write_bytes(raw)
            self.assertEqual(f.load(self.path,self.board).readings,EMPTY)
        self.assertEqual(self.raw,self.path.read_bytes())

    def test_only_in_windows_or_after_wake(self):
        for index in (1,2,3):
            rows=list(READINGS)
            rows[index]=f.Reading(55,1876)
            result=f.review(self.board,rows)
            self.assertEqual(result.level,'review')
            self.assertEqual(result.rows[index].code,'max')
            self.assertIn('só no Windows',result.message)
            self.assertNotIn('comprovado',result.message)

    def test_already_max_in_bios(self):
        result=f.review(self.board,(f.Reading(42,1900),*READINGS[1:]))
        self.assertIn('Na UEFI',result.message)
        self.assertNotIn('só no Windows',result.message)
        self.assertEqual(result.rows[0].code,'max')

    def test_reference_not_linear_rpm(self):
        for temp,rpm,key in ((55,1470,'below'),(55,1471,'between'),(55,1875,'between'),
                             (55.001,1897,'warm'),(60,1460,'warm'),(64.9,1900,'warm'),
                             (45,1907,'max'),(52,2301,'range')):
            result=f.review(self.board,(READINGS[0],f.Reading(temp,rpm),None,None))
            self.assertEqual(result.rows[1].code,key)

    def test_stop_overrides_profile_advice(self):
        for temp,rpm,key in ((65,1500,'hot'),(77,1890,'hot'),(49,0,'stop'),(70,0,'stop'),
                             (33,200,'range'),(50,900,'low'),(50,5000,'range')):
            rows=(f.Reading(45,1900),f.Reading(temp,rpm),None,None)
            result=f.review(self.board,rows)
            self.assertEqual(result.rows[1].code,key)
            self.assertEqual(result.level,'alert')
            self.assertFalse(result.changes)
            self.stored(rows)
            self.assertEqual(self.raw,self.path.read_bytes())

    def test_only_compare_windows_temperatures(self):
        win=f.Reading(48.5,1320)
        self.assertFalse(f.review(self.board,(READINGS[0],win,None,None)).changes)
        self.assertIn('Mesmo alvo',f.review(self.board,(READINGS[0],win,win,None)).changes)
        self.assertIn('-140 RPM',f.review(self.board,(None,win,None,f.Reading(50,1180))).changes)
        for invalid in [(),(1,)*4,('a',)*4,READINGS*2]:
            with self.assertRaises(ValueError):f.review(self.board,invalid)

if __name__=='__main__':unittest.main()

