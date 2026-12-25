"""Exercita a mesma troca e o mesmo componente, sem enumerar nem abrir USB."""
from lab import Lab,media,time,loops,replace
from slstudio import display
from slstudio.independent import ManualSession
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace as NS
from contextlib import contextmanager,closing
from PIL import Image

class Cache(TestCase):
    def test_long_video_keeps_streaming_after_budget(self):
        path=loops.ROOT/'horizonte.mp4'
        scene=media.Screen(face=4,file=str(path),ring=False)
        with patch.object(display,'CACHE_FRAMES',2),display.Pipe(simulate=True) as pipe, closing(display.VideoLoop((scene,1,str(path)),lambda _:path)) as cycle:
            for i in range(8):
                cycle.push(pipe,lambda:True)
                if i==0:reader=cycle.reader
                self.assertIs(cycle.reader,reader)
            self.assertTrue(cycle.long)
            self.assertEqual((cycle.size,pipe.cached,pipe.count),(2,0,8))
    def test_black_frame_between_two_cached_cycles(self):
        path=loops.ROOT/'horizonte.mp4'
        scene=media.Screen(face=4,file=str(path),ring=False)
        with display.Pipe(simulate=True) as pipe, closing(display.VideoLoop((scene,1,str(path)),lambda _:path)) as cycle:
            cycle.fps=5
            for i in range(100):
                cycle.push(pipe,lambda:True)
                if cycle.repeating:break
            self.assertTrue(cycle.repeating)
            self.assertGreater(pipe.cached,1)
            pipe.push(Image.new('RGB',(400,400)))
            self.assertEqual(pipe.cached,0)
            cycle.push(pipe,lambda:True)
            self.assertEqual(pipe.cached,1)
            self.assertFalse(cycle.repeating)
            self.assertIsNone(pipe.proc.poll())
            pipe.push(Image.new('RGB',(400,400)))
            cycle.push(pipe,lambda:True)
            self.assertEqual(pipe.cached,1)
            with self.assertRaises(display.LCDInterrupted):pipe.replay(1)
            self.assertIsNone(pipe.proc.poll())

    def test_bad_reply_is_not_a_valid_frame(self):
        with display.Pipe(simulate=True) as pipe:
            with patch.object(pipe.proc.stdout,'readline',return_value=b''):
                with self.assertRaises(display.LCDInterrupted):pipe.cache(Image.new('RGB',(400,400)),True)
            self.assertEqual((pipe.count,pipe.cached),(0,0))

@contextmanager
def incident(b):
    a=b.a;l=a.lcd;s=a.plus
    driver=NS(verb='servico',screen_started=True,screen_ready=lambda:True,ending=False,
              resume_device=None,state=NS(alarm=False))
    ctrl=NS(connected=True,screen_pending=False,driver=driver,app=a,screen_after=0.)
    with patch.object(l,'motor',driver),patch.object(a,'control',ctrl),patch.object(s,'enabled',True),patch('slguard.windows.lcd_instance',return_value='teste') as read:
        l.validated=(driver,'teste');l.replies=150;l.last_device='teste'
        l.status='Tela suspensa';l.detail='Resposta inesperada do componente do LCD.'
        yield s,l,ctrl,read

class Recover(TestCase):
    def test_single_reply_does_not_remove_backoff(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            s.recovery(10);s.recovery(11)
            ctrl.screen_pending=False
            with patch.object(l,'active',return_value=True):s.recovery(12)
            s.recovery(13);s.recovery(14)
            self.assertFalse(ctrl.screen_pending)
            self.assertEqual(read.call_count,1)
            s.recovery(15.1)
            self.assertTrue(ctrl.screen_pending)
    def test_validated_connection_without_first_frame(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            l.opening,l.validated=l.validated,None
            l.replies=0
            s.recovery(10);s.recovery(11)
            self.assertEqual(l.reconnecting,l.opening)
            self.assertTrue(ctrl.screen_pending)
            self.assertEqual(s.lcd_recovered,0)
    def test_gallery_filter_and_keywords_do_not_write_profile(self):
        with Lab() as b:
            before=b.c.document()
            b.a.plus.open('galeria','@novidades')
            b.advance(.1)
            hub=b.a.plus.hub
            state=hub.gallery_state
            self.assertFalse(hub.last_error)
            self.assertEqual(state['items'],list(dict.fromkeys(('glitch','arena_forja','necrose',*loops.ESTREIAS))))
            for k,tag in list(loops.ESTREIAS.items())+[('arco','Reator Ark'),('arcadia','pacman'),('horizonte','Interstellar')]:
                state['query'].set(tag)
                state['filter_items']()
                self.assertIn(k,state['items'])
            self.assertEqual(b.c.document(),before)
    def test_worker_recovers_with_actual_simulator_and_scene_swaps(self):
        # Todas as chamadas usam --simular, inclusive a segunda sessão.
        started=[]
        class Simulated(display.Pipe):
            def __init__(self,simulate=True):super().__init__(simulate=True)
            def open(self):
                super().open()
                assert self.proc.args[-1]=='--simular'
                started.append(self)
            def _transfer(self,data):
                n,size,_,_=super()._transfer(data)
                return n,size,n,0
        def wait_until(ok,deadline=4.):
            end=time.monotonic()+deadline
            while not ok() and time.monotonic()<end:time.sleep(.012)
            self.assertTrue(ok(),l.status+' '+l.detail)
        with Lab() as b,incident(b) as (s,l,ctrl,read),patch.object(display,'lcd_instance',read),patch.object(display,'Pipe',Simulated),patch.object(display,'ready',return_value=None),patch.object(display,'REGISTER',b.c.root/'teste'),patch.object(display,'check_idle'):
            a=b.a;l.validated=None;l.last_device=None;l.hidden=True
            a.renderer.pause(False)
            try:
                wait_until(lambda:a.renderer.snapshot[0] is not None)
                l.start()
                wait_until(lambda:l.replies>=2)
                for id in ('horizonte','arena_forja','lumi','singularidade','arena_duelo','cpu','orbita','paleta','horizonte'):
                    b.d.choice=replace(b.d.choice,card=id)
                    b.d.preview(b.c.cards[id])
                    time.sleep(.041)
                wait_until(lambda:l.confirmed_scene==(a.pref.scene,a.renderer.revision) and l.cycle and l.cycle.size>=3)
                self.assertEqual(len(started),1)
                # Saída normal e intencional apenas do subprocesso simulado,
                # como se o leitor desaparecesse no meio de uma transição.
                started[0].proc.stdin.write(bytes([0]))
                started[0].proc.stdin.flush()
                wait_until(lambda:not l.active())
                self.assertTrue(l.validated)
                self.assertEqual(l.status,'Tela suspensa')
                self.assertFalse(l.user_stop)
                s.recovery(10)
                b.d.choice=replace(b.d.choice,card='arena_forja')
                s.recovery(10.25);s.recovery(11.25)
                self.assertTrue(ctrl.screen_pending)
                def opening():
                    ManualSession.tick_screen(ctrl,time.monotonic())
                    return l.active() and l.replies>=4
                wait_until(opening)
                s.recovery(13.)
                self.assertEqual(s.lcd_recovered,1)
                self.assertEqual(len(started),2)
                self.assertEqual(l.confirmed_scene,(b.c.cards['arena_forja'].scene(b.c.root),a.renderer.revision))
                self.assertEqual(started[1].proc.args[-1],'--simular')
            finally:
                l.stop()
                if l.worker:l.worker.join(3.)
    def test_reopen_no_windows_notification(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            s.recovery(10)
            self.assertFalse(ctrl.screen_pending)
            s.recovery(11)
            self.assertTrue(ctrl.screen_pending)
            self.assertEqual(l.reconnecting,l.validated)
            self.assertEqual(read.call_count,1)
            s.recovery(12)
            self.assertEqual(read.call_count,1)
            ctrl.screen_pending=False
            with patch.object(l,'active',return_value=True):
                s.recovery(13)
                s.recovery(23)
            self.assertEqual((s.lcd_recovered,s.lcd_attempts,s.tries),(1,1,0))
    def test_automatic_recovery_is_scoped(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            s.g['recover']=False;s.recovery(1);s.recovery(5)
            s.g['recover']=True;l.simulation=True;s.recovery(6);s.recovery(8)
            l.simulation=False;l.sleep_mode='Pausar LCD';s.recovery(9);s.recovery(29)
            l.sleep_mode='';ctrl.driver.resume_device='teste';s.recovery(30);s.recovery(33)
            ctrl.driver.resume_device=None;ctrl.driver.screen_started=False;s.recovery(34);s.recovery(39)
            ctrl.driver.screen_started=True;l.stop();s.recovery(40);s.recovery(85)
            self.assertIsNone(l.validated)
            self.assertFalse(ctrl.screen_pending)
            read.assert_not_called()
    def test_temporary_no_device_and_repeated_failure(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            read.return_value='outro'
            for t in range(121):s.recovery(10+t)
            self.assertLessEqual(read.call_count,7)
            self.assertFalse(ctrl.screen_pending)
            read.return_value='teste'
            s.device_notice=132;s.recovery(132);s.recovery(133)
            self.assertTrue(ctrl.screen_pending)
    def test_restores_after_several_errors_and_uses_latest_card(self):
        with Lab() as b,incident(b) as (s,l,ctrl,read):
            for t in (11,12,15,21,34):
                s.recovery(t)
                ctrl.screen_pending=False
                l.replies=0
            self.assertGreater(s.lcd_attempts,2)
            b.d.choice=replace(b.d.choice,card='horizonte')
            s.recovery(35);s.recovery(36)
            self.assertTrue(ctrl.screen_pending)
            ManualSession.tick_screen(ctrl,time.monotonic())
            self.assertEqual(b.a.pref.scene,b.c.cards['horizonte'].scene(b.c.root))
