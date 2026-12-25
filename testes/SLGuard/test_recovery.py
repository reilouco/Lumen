"""Morte do filho em modo livre. Apenas relógio virtual e rádio sintético."""
import sys,unittest,threading
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'Aplicativo'),str(ROOT/'work/SLGuard')]
from test_control import b,parse_rx,raw,Unsafe,validate_frames,speed
from slguard import session as live,isolated,recovery

class Clock:
    def __init__(self):self.now=80.;self.cancel=False
    def read(self):return self.now
    def is_set(self):return self.cancel
    def wait(self,s):
        self.now+=s
        return self.cancel

class Link:
    def __init__(self,clock):
        self.clock=clock
        self.n=self.authorized=0
        self.log=[]
        self.change=lambda i,r:r
        self.before_confirm=lambda:None
        self.frozen=False
        self.closed=False
    def __enter__(self):return self
    def __exit__(self,*args):self.closed=True
    def read(self):
        self.n+=1
        self.clock.now+=.018
        n=self.n
        t=102 if self.frozen and n>2 else 100+n
        healthy=bool(self.log) and n>=5
        row=parse_rx(raw(tick=t,rpm=1877 if healthy else 1111,pwm=255 if healthy else 163),b)
        return self.change(n,row)
    def confirm(self):
        self.authorized+=1
        self.before_confirm()
    def send(self,frames):
        assert self.authorized>=1 and self.n>=3
        assert frames==speed(b,100)
        validate_frames(b,frames,True)
        self.log.append(self.n)

class ExitSafety(unittest.TestCase):
    def setUp(self):
        self.clock=Clock()
        self.sl=Link(self.clock)
        self.register=Mock()
        self.register.exists.return_value=False
        def status():
            if not self.register.exists():raise FileNotFoundError()
            return object()
        self.register.lstat.side_effect=status
        self.start=Mock(return_value=self.sl)
        self.pair=Mock(return_value=(('tx',),('rx',)))
        self.lookup=Mock(return_value=b)
        self.idle=Mock()
        self.evidence=Mock(return_value=True)
        self.enterContext(patch.multiple(live,get_binding=self.lookup,proven=self.evidence,REGISTER=self.register,
                                  radio_inventory=self.pair,ensure_free=self.idle,ExclusiveRadio=self.start,
                                  Broker=Mock(side_effect=AssertionError('Nunca iniciar supervisor'))))
        self.proc=Mock(exitcode=19)
        self.proc.is_alive.return_value=False
        self.gui=Mock()
        self.gui.recent.return_value=True
        self.note=Mock()
        self.data=dict(kind='radio',pedido=71,novo_dado_ms=13)
        self.proof=[live.approval_id(b),100]
    def guard(self):
        g=recovery.ExitGuard()
        g.observe(self.clock.read(),self.data,self.proof)
        return g
    def attempt(self,g):
        return g.after_exit(self.proc,self.clock,self.gui,self.note,clock=self.clock.read)
    def test_silence_then_crash_cannot_use_old_permission(self):
        g=self.guard()
        g.observe(self.clock.read(),dict(kind='sem_radio'),None)
        self.assertIsNone(self.attempt(g))
        self.start.assert_not_called()
    def test_only_max_after_three_fresh_then_three_high(self):
        g=self.guard()
        result=self.attempt(g)
        self.assertTrue(result.confirmed)
        self.assertEqual(self.sl.n,7)
        self.assertEqual(result.rpm,1877)
        self.assertEqual(self.sl.log,[3])
        self.assertTrue(self.sl.closed)
        self.note.assert_called_once_with(dict(kind='recuperando'))
        self.assertIn('100%',result.message())
        self.assertIsNone(self.attempt(g))
        self.start.assert_called_once_with(b,full_only=True)
    def test_no_interference_on_regular_exit_or_wait(self):
        for rc,active in [(None,False),(19,True),(0,False),(False,False)]:
            self.proc.exitcode=rc
            self.proc.is_alive.return_value=active
            self.assertIsNone(self.attempt(self.guard()))
        self.start.assert_not_called()
        self.note.assert_not_called()
    def test_not_armed_by_startup_results_or_missing_identity(self):
        for payload in [dict(kind='antes'),dict(kind='radio',pedido=None),dict(kind='resultado')]:
            g=recovery.ExitGuard()
            g.observe(80.,payload,self.proof)
            self.assertIsNone(self.attempt(g))
        for bad in [None,False,{},['wrong',120],[self.proof[0],True],[self.proof[0],0]]:
            g=recovery.ExitGuard()
            g.observe(80.,self.data,bad)
            g.observe(80.,self.data,self.proof)
            self.assertIsNone(self.attempt(g))
        for k in ('devolvendo','volta','resultado'):
            g=self.guard()
            g.observe(80.,dict(kind=k),None)
            self.assertIsNone(self.attempt(g))
        self.start.assert_not_called()
    def test_no_recovery_late_on_pending_stop_or_frozen_gui(self):
        g=self.guard()
        self.clock.now+=2.2
        g.observe(self.clock.now,self.data,self.proof)
        self.assertIsNone(self.attempt(g))  # relógio do RX não avançou
        self.clock.cancel=True
        self.assertIsNone(self.attempt(self.guard()))
        self.clock.cancel=False
        self.gui.recent.return_value=False
        self.assertIsNone(self.attempt(self.guard()))
        self.start.assert_not_called()
    def test_no_access_on_change_before_reopen(self):
        for field in ('cabo','vinculo','usb','uso','evidencia'):
            g=self.guard()
            if field=='cabo':self.register.exists.return_value=True
            if field=='vinculo':self.lookup.return_value=replace(b,channel=2)
            if field=='usb':self.pair.return_value=(('tx2',),('rx',))
            if field=='uso':self.idle.side_effect=Unsafe('Outro controlador ativo')
            if field=='evidencia':self.evidence.return_value=False
            result=self.attempt(g)
            self.assertFalse(result.confirmed)
            self.assertEqual(result.requests,0)
            self.register.exists.return_value=False
            self.lookup.return_value=b
            self.pair.return_value=(('tx',),('rx',))
            self.idle.side_effect=None
            self.evidence.return_value=True
        self.start.assert_not_called()
    def test_cancel_or_missing_identity_before_first_write(self):
        def cancel(n,r):
            if n==3:self.clock.cancel=True
            return r
        def wrong(n,r):
            if n==3:self.register.exists.return_value=True
            return r
        for change in (lambda n,r:replace(r,who=replace(b,slot=3)),
                       lambda n,r:replace(r,flags=48),
                       lambda n,r:replace(r,tick=1),
                       lambda n,r:replace(r,tick=99),
                       lambda n,r:replace(r,tick=100),
                       lambda n,r:replace(r,rpm=2500),cancel,wrong):
            self.sl=Link(self.clock)
            self.start.return_value=self.sl
            self.sl.change=change
            result=self.attempt(self.guard())
            self.assertFalse(result.confirmed)
            self.assertFalse(self.sl.log)
            self.assertTrue(self.sl.closed)
            self.clock.cancel=False
            self.register.exists.return_value=False
    def test_change_during_dongle_confirmation_cancels_write(self):
        for label,field,attr,value in (
                ('outro cabo',self.register.exists,'return_value',True),
                ('outro perfil',self.lookup,'return_value',replace(b,slot=3)),
                ('outra porta',self.pair,'return_value',(('tx2',),('rx',))),
                ('outro programa',self.idle,'side_effect',Unsafe('Controlador ativo')),
                ('evidência revogada',self.evidence,'return_value',False),
                ('cancelamento',self.clock,'cancel',True),
                ('janela travada',self.gui.recent,'return_value',False)):
            with self.subTest(label=label):
                old=getattr(field,attr)
                try:
                    self.sl=Link(self.clock)
                    self.start.return_value=self.sl
                    self.sl.before_confirm=lambda:setattr(field,attr,value)
                    result=self.attempt(self.guard())
                    self.assertFalse(result.confirmed)
                    self.assertEqual(self.sl.authorized,1)
                    self.assertEqual(result.requests,0)
                    self.assertFalse(self.sl.log)
                    self.assertTrue(self.sl.closed)
                finally:setattr(field,attr,old)
    def test_registration_access_error_during_confirmation_blocks_write(self):
        self.sl.before_confirm=lambda:setattr(self.register.lstat,'side_effect',PermissionError())
        result=self.attempt(self.guard())
        self.assertEqual(self.sl.authorized,1)
        self.assertEqual(result.requests,0)
        self.assertFalse(result.confirmed)
        self.assertTrue(self.sl.closed)
    def test_change_after_first_write_blocks_second_command(self):
        self.sl.change=lambda n,r:replace(r,rpm=1100)
        def new_owner():
            if self.sl.log:self.idle.side_effect=Unsafe('Controlador ativo')
        self.sl.before_confirm=new_owner
        result=self.attempt(self.guard())
        self.assertEqual(result.requests,1)
        self.assertFalse(result.confirmed)
        self.assertEqual(self.sl.log,[3])
        self.assertEqual(self.sl.authorized,2)
        self.assertTrue(self.sl.closed)
    def test_lost_confirmation_and_deadlines(self):
        self.sl.before_confirm=lambda:setattr(self.clock,'now',self.clock.now+.7)
        self.assertFalse(self.attempt(self.guard()).confirmed)
        self.assertFalse(self.sl.log)
        self.sl=Link(self.clock)
        self.start.return_value=self.sl
        self.sl.frozen=True
        self.assertFalse(self.attempt(self.guard()).confirmed)
        self.assertFalse(self.sl.log)
    def test_slow_rpm_is_not_a_confirmation_even_with_255(self):
        self.sl.change=lambda n,r:replace(r,rpm=1599)
        t=self.clock.now
        result=self.attempt(self.guard())
        self.assertFalse(result.confirmed)
        self.assertEqual(result.requests,3)
        self.assertIn('Sem confirmação',result.message())
        self.assertLess(self.clock.now-t,5.15)
    def test_intermittent_high_reports_must_not_count(self):
        self.sl.change=lambda n,r:replace(r,pwm=254) if n==7 else r
        result=self.attempt(self.guard())
        self.assertTrue(result.confirmed)
        self.assertEqual(self.sl.n,10)
    def test_lost_after_first_request(self):
        self.sl.change=lambda n,r:replace(r,flags=48) if n>=5 else r
        result=self.attempt(self.guard())
        self.assertFalse(result.confirmed)
        self.assertEqual(result.requests,1)
        self.assertTrue(self.sl.closed)
    def test_sender_keeps_identity_out_of_window(self):
        g=recovery.ExitGuard()
        link=isolated.Link()
        sender=isolated.Sender(link,self.gui,self.clock,None,g)
        link.output.send([80.,'evento',dict(self.data,_origem=self.proof),None])
        seen=[]
        with patch.object(isolated,'tick',return_value=80.05):
            sender.drain(seen.append)
        self.assertNotIn('_origem',seen[0])
        self.assertTrue(self.attempt(g).confirmed)
    def test_join_only_after_exit_with_no_result(self):
        for rc,answered,expired,n in [(19,False,False,1),(19,True,False,0),(19,False,True,0)]:
            process=Mock(exitcode=rc)
            process.is_alive.return_value=False
            guard=Mock()
            guard.after_exit.return_value=recovery.ExitReport(1,True,1800)
            sender=Mock(expired=expired,exit_guard=guard)
            link=Mock()
            link.final.take.return_value=[({},None)] if answered else []
            with self.assertRaises(Unsafe):isolated._join(process,link,sender,Mock())
            self.assertEqual(guard.after_exit.call_count,n)
            process.join.assert_called_once()
            process.close.assert_called_once()
    def test_guard_opt_in_and_only_when_no_lconnect(self):
        with patch.object(recovery,'ExitGuard') as guard,patch.object(isolated.CTX,'Process'), \
                patch.object(isolated,'_join'),patch.object(live,'session'):
            for mode,enabled in [('curva',True),('sensor',True),('prova',True),('livre',False)]:
                isolated.supervised(mode,Mock(),threading.Event(),pulse=live.PanelPulse(),protect_exit=enabled)
            guard.assert_not_called()
            isolated.supervised('livre',Mock(),threading.Event(),pulse=live.PanelPulse(),protect_exit=True)
            guard.assert_called_once()

if __name__=='__main__':unittest.main()
