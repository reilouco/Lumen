"""Cenários da reabertura durante um evento temporário. Nada físico é aberto."""
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace as NS
from lab import Lab
class Visor(TestCase):
    def setUp(self):
        self.b=Lab()
        self.a=a=self.b.a
        self.s=s=a.plus
        self.l=l=a.lcd
        self.old=a.control,l.motor
        self.driver=l.motor=NS(screen_started=True,verb='servico',screen_ready=lambda:True)
        a.control=NS(driver=l.motor,connected=True,screen_pending=True)
        s.enabled=True
        l.status='Tela liberada';l.user_stop=True;l.replies=35;l.last_device='tela1'
        read=patch('slguard.windows.lcd_instance',return_value='tela1')
        self.reader=read.start()
        self.addCleanup(read.stop)
    def tearDown(self):
        self.s.enabled=False
        self.a.control,self.l.motor=self.old
        self.b.__exit__(None,None,None)
    def drop(self):
        # O próprio cliente libera a tela na pausa e arma a primeira abertura ao voltar.
        self.s.recovery(10)
        self.a.control.screen_pending=False
        self.l.user_stop=False;self.l.replies=0;self.l.status='Tela suspensa'
        self.s.recovery(11)
    def test_radio(self):
        self.drop();self.s.recovery(12)
        self.assertEqual(self.reader.call_count,0)
        self.s.recovery(13)
        self.assertTrue(self.a.control.screen_pending)
        self.assertEqual(self.reader.call_count,1)
        self.a.control.screen_pending=False
        self.s.recovery(14);self.s.recovery(18)
        self.assertEqual(self.reader.call_count,1)
        self.s.recovery(19.2)
        self.assertTrue(self.a.control.screen_pending)
        self.a.control.screen_pending=False
        for t in (21,27,30,44,55):self.s.recovery(t)
        self.assertEqual(self.reader.call_count,2)
    def test_manual(self):
        self.drop();self.driver.screen_started=False;self.l.user_stop=True
        self.s.recovery(13);self.s.recovery(25)
        self.assertIsNone(self.s.radio_resume)
        self.reader.assert_not_called()
    def test_another(self):
        self.drop();self.reader.return_value='tela2'
        self.s.recovery(13)
        self.assertEqual(self.reader.call_count,1)
        self.assertFalse(self.a.control.screen_pending)
        self.l.last_device='tela2'
        self.s.recovery(20)
        self.assertEqual(self.reader.call_count,1)
        self.assertFalse(self.a.control.screen_pending)
    def test_disabled(self):
        self.s.g['recover']=False
        self.drop();self.s.recovery(15)
        self.reader.assert_not_called()
    def test_initial(self):
        self.l.replies=0
        self.drop();self.s.recovery(15)
        self.reader.assert_not_called()
    def test_expiry(self):
        self.drop();self.l.sleep_mode='Pausar LCD';self.s.recovery(18)
        self.l.sleep_mode='';self.s.recovery(40)
        self.reader.assert_not_called()
    def test_success(self):
        self.drop();self.s.recovery(13)
        self.assertTrue(self.a.control.screen_pending)
        self.a.control.screen_pending=False;self.l.replies=1
        with patch.object(self.l,'active',return_value=True):
            self.s.recovery(14);self.s.recovery(23)
        self.assertIsNone(self.s.radio_resume);self.assertEqual(self.s.tries,0)
        self.assertFalse(self.s.notes)
        self.s.recovery(25);self.s.recovery(30)
        self.assertEqual(self.reader.call_count,1)
    def test_other_session(self):
        self.drop();self.a.control.driver=NS(screen_ready=lambda:True)
        self.s.recovery(15);self.reader.assert_not_called()
