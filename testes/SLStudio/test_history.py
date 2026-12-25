"""Leituras de memória e retomada em diretório temporário. Sem acesso à SL."""
from pathlib import Path
import sys,unittest,tempfile,json,time
from types import SimpleNamespace
from unittest.mock import patch,Mock
from dataclasses import replace
OUTPUTS=str(Path(__file__).resolve().parents[2]/'outputs')
sys.path.insert(0,OUTPUTS)
from slstudio.history import History,Point,percent,capture,SIZE,SPAN
from slstudio.state import State,Observe
from slstudio.feedback import Feedback
from slstudio.sync import Snapshot
from slstudio.media import Values

STAMP=1797826000000
BASE=Point(STAMP,1,55.8,1205,157,154,False)

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file=self.home/'leituras.json'
        self.out=SimpleNamespace(mode=0,busy=Mock(return_value=False),state=Snapshot())
        self.state=State((1,1,1),True,'2 fios',Values(10,31,1205,55.8),80,
                         feedback=Feedback(False,False,157,154))
    def test_only_thermal_data(self):
        self.assertEqual(capture(self.state,self.out,80,STAMP),BASE)
        self.out.busy.assert_not_called()
        self.assertEqual(percent(254),'99%')
        self.assertEqual(percent(255),'100%')
        self.assertEqual(percent(None),'—')
    def test_preserve_missing_without_fake_zero_or_fallback(self):
        for st in [replace(self.state,services=None),replace(self.state,board='Verificar cabo'),
                   replace(self.state,devices=(1,0,1)),replace(self.state,updated=76),
                   replace(self.state,feedback=Feedback(False,False,157,154,stale=True))]:
            self.assertEqual(capture(st,self.out,80,STAMP),Point(STAMP,0,None,None,None,None,True))
        s=replace(self.state,vals=Values(9,24,0,None),feedback=None,warning='alerta')
        self.assertEqual(capture(s,self.out,80,STAMP),Point(STAMP,1,None,0,None,None,True))
        self.out.mode=2
        self.assertIsNone(capture(self.state,self.out,80,STAMP))
    def test_direct_is_not_the_board(self):
        s=replace(self.state,board='4+2 validado')
        self.assertEqual(capture(s,self.out,80,STAMP),Point(STAMP,2,55.8,1205,None,None,False))
        s=replace(s,services=False)
        self.assertEqual(capture(s,self.out,80,STAMP),Point(STAMP,4,None,None,None,None,True))
        self.out.mode=1
        self.out.busy.return_value=True
        self.out.state=Snapshot(rpm=1760,stamp=79.5,direct_key='verified')
        self.assertEqual(capture(s,self.out,80,STAMP,61.12),Point(STAMP,3,61.1,1760,None,None,False))
        self.assertIsNone(capture(s,self.out,81,STAMP).rpm)
        self.assertIsNone(capture(replace(s,devices=(0,0,1)),self.out,80,STAMP).rpm)
    def test_real_observer_never_requeries_or_starts_reader(self):
        reader=Mock(return_value=48.2)
        o=Observe(self.out,start=False,local_temp=reader)
        o.last=replace(self.state,updated=time.monotonic())
        o.remember()
        self.assertIsNone(o.history.path)
        self.assertEqual(o.history.snapshot()[1][-1].rpm,1205)
        reader.assert_not_called()
        o.last=replace(self.state,board='4+2 validado',services=False,updated=time.monotonic())
        with patch('slstudio.state.time.time_ns',return_value=time.time_ns()+2_000_000_000):o.remember()
        reader.assert_called_once_with()
        self.assertEqual(o.history.snapshot()[1][-1].temp,48.2)
        o.history.enable(False)
        o.remember()
        reader.assert_called_once_with()
        o.close()
    def test_gap_and_clock_jump(self):
        store=History()
        for delta in [0,4000,4000,8000,160000]:
            store.add(BASE._replace(at=STAMP+delta),delta/1000)
        self.assertEqual(len(store.snapshot()[1]),1)
        store.add(BASE,161)
        self.assertEqual(store.snapshot()[1],(BASE,))
    def test_no_periodic_io_when_disabled_and_no_extra_keys(self):
        h=History(self.file)
        h.add(BASE,0.)
        keys=set(json.loads(self.file.read_bytes()))
        self.assertEqual(keys,{'enabled','current','previous','version'})
        self.assertTrue(h.enable(False))
        self.assertEqual(h.snapshot(),(False,(),(),''))
        with patch.object(h,'_save') as save:
            h.add(BASE,23.);h.close()
            save.assert_not_called()
        h=History(self.file)
        self.assertFalse(h.enabled)
        self.assertTrue(h.enable(True))
        self.assertFalse(h.snapshot()[1])
    def test_last_known_interrupted_session(self):
        h=History(self.file)
        h.add(BASE,0.)
        top=BASE._replace(at=STAMP+2400,target=255,echo=255,rpm=1809)
        h.add(top,2.4)
        # Sem close. Uma nova instância encontra o último conteúdo efetivamente salvo.
        next_instance=History(self.file)
        self.assertEqual(next_instance.previous,(BASE,top))
        next_instance.add(BASE._replace(at=STAMP+800000),800.)
        next_instance.close()
        self.assertEqual(History(self.file).previous,(BASE,top))
        normal=History(self.home/'limpo.json')
        normal.add(BASE,0.)
        normal.close()
        self.assertFalse(History(normal.path).previous)
    def test_abrupt_exit_isolated_process(self):
        import subprocess
        code="""import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from slstudio.history import History,Point
s=History(Path(sys.argv[2]))
s.add(Point(1797826000000,1,55.8,1205,157,154,False),0)
os._exit(0)
"""
        subprocess.run([sys.executable,'-X','utf8','-E','-P','-B','-c',code,OUTPUTS,str(self.file)],
                       check=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(History(self.file).previous,(BASE,))
    def test_bounded_and_write_budget(self):
        h=History(self.file)
        with patch.object(h,'_save',wraps=h._save) as save:
            for i in range(400):
                h.add(BASE._replace(at=STAMP+2400*i),2.4*i)
            self.assertLessEqual(save.call_count,81)
        h=History(self.file)
        for i in range(160):
            h.add(BASE._replace(at=STAMP+960000+i*1550),1.55*i)
        self.assertTrue(h.previous)
        for recent in (h.current,h.previous):
            self.assertLessEqual(recent[-1].at-recent[0].at,SPAN*1000)
        self.assertLessEqual(self.file.stat().st_size,SIZE)
        self.assertLessEqual(len(list(self.home.iterdir())),1)
    def test_disk_error_never_turns_into_live_data(self):
        h=History(self.file)
        h.add(BASE,0.)
        with patch('pathlib.Path.replace',side_effect=OSError):
            h.add(BASE._replace(at=STAMP+15000),15.)
            self.assertTrue(h.error)
            self.assertFalse(h.enable(False))
        self.assertEqual(History(self.file).previous,(BASE,))
        self.assertEqual(list(self.home.glob('*.tmp')),[])
    def test_invalid_is_never_shown(self):
        for item in [b'xx',b'0'*(SIZE+1),json.dumps(dict(version=1,enabled=True,
                    current=[list(BASE._replace(echo=900))],previous=[])).encode()]:
            self.file.write_bytes(item)
            h=History(self.file)
            self.assertFalse(h.enabled)
            self.assertTrue(h.error)
            h.add(BASE,1)
            h.close()
            self.assertEqual(self.file.read_bytes(),item)
if __name__=='__main__':unittest.main()
