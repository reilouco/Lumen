"""Sem contato com serviços ou hardware."""
import sys
import io
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch,Mock
from contextlib import redirect_stdout

sys.path.insert(0,str(Path(__file__).resolve().parent))
import demo_lcd_local as demo

class TestDemo(TestCase):
    def attempt(self,fail=None):
        state=demo.SingleLCD.__new__(demo.SingleLCD)
        state.original={'FilePath':'gif'}
        state.movie=state.folder=None
        state.file_sha='teste'
        state.file=Path('original.gif')
        state.requested=state.restored=False
        state.group=1
        state.position=2
        state.target='tela'
        state.identify=lambda:state.target
        state.fan=Mock(curve=[1])
        state.verify=lambda:1200
        active=state.original
        state.current=lambda:active
        def backup():
            state.movie={'FilePath':'video'}
            state.folder='temp'
        state.backup=backup
        commands=[]
        def post(method,data,*args):
            nonlocal active
            if method=='GetGroupCount':return 1
            self.assertEqual(method,'SetVideo')
            self.assertEqual((data['LcdIndex'],data['Position']),(1,[2]))
            active=data['Data']
            commands.append(active['FilePath'])
            if active==state.movie and fail=='timeout':raise TimeoutError()
            if active==state.movie and fail=='recusa':return False
            if active==state.original and fail=='volta' and len(commands)==2:raise TimeoutError()
            return True
        state._post=post
        def frame():
            if active==state.movie and fail=='preview':raise IOError()
            return dict(midia='GIF' if active==state.original else 'Órbita')
        state.frame=frame
        time=0.
        def advance(x):
            nonlocal time
            time+=x
        with patch.object(demo,'checksum',lambda p:demo.DIGEST if str(p)=='video' else 'teste'),\
             patch.object(demo,'Monitor',return_value=state.fan),redirect_stdout(io.StringIO()):
            report=demo.demonstrate(state,lambda:time,advance)
        self.assertTrue(report['configuração_idêntica'] and report['aceitou_original'])
        self.assertEqual(commands,['video','gif']+(['gif'] if fail=='volta' else []))
        self.assertTrue(all(x['midia']=='GIF' for x in report['fim']))
        self.assertLessEqual(report['inicio_da_volta_s'],12.001)
        return report
    def test_trial(self):
        report=self.attempt()
        self.assertEqual(len(report['amostras']),4)
        self.assertAlmostEqual(report['inicio_da_volta_s'],12.)
    def test_restore_even_when_reply_is_lost(self):self.attempt('timeout')
    def test_negative_response(self):self.attempt('recusa')
    def test_no_preview(self):self.attempt('preview')
    def test_one_restore_retry(self):self.attempt('volta')
    def test_no_write_to_another_position_or_asset(self):
        s=demo.SingleLCD.__new__(demo.SingleLCD)
        s.folder='one'
        s.movie={'FilePath':'video'}
        s.original={'FilePath':'gif'}
        s.requested=True
        with patch.object(demo.http.client,'HTTPConnection') as conn:
            for k,v in (('LcdIndex',2),('Position',[1]),('Data',{'FilePath':'outra'})):
                data=dict(LcdIndex=1,Position=[2],Data=s.movie)
                data[k]=v
                with self.assertRaises(ValueError):s._post('SetVideo',data)
            with self.assertRaises(ValueError):s._post('SetBrightness',{})
            conn.assert_not_called()

if __name__=='__main__':
    import unittest
    unittest.main()

