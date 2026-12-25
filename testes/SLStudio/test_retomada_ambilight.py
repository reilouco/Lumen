"""Não abre rádio, sensor, aplicativo ou serviço. Reproduz a pausa em tela cheia."""
from dataclasses import replace
from types import SimpleNamespace as NS
from pathlib import Path
import sys,unittest
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import resident,native_link as link,radio
from slstudio.light_recovery import LightRecovery
from slstudio.state import Preferences


class PausaRGB(unittest.TestCase):
    def setUp(self):
        self.t=10.
        self.enterContext(patch.object(link,'tick_ms',side_effect=lambda:round(1000*self.t)))
        self.r=link.Report(3,98,0,0,10000,4300,890,102,40,9,65,520,100,12,b'',first_curve=9500,header=95)
        self.f=NS(seq=112,pid=10,data=bytes(120),age=3)
        self.src=NS(index=0,status=lambda:(self.f,60.,''))
        self.q=LightRecovery()

    def wants(self,t,**kw):
        self.t=t
        return self.q.wants(t,replace(self.r,**dict({'when':int(t*1000)},**kw)),self.src)

    def test_require_alive_frames_and_safe_channel(self):
        self.assertFalse(self.wants(10.))
        self.assertFalse(self.wants(10.7))
        self.f.seq+=2
        self.assertTrue(self.wants(10.8))
        for kw in [dict(flags=96),dict(phase=4),dict(mode=1),dict(first_curve=0),
                   dict(temp=7000),dict(header=0),dict(when=9000),dict(wake=1)]:
            self.assertFalse(self.wants(10.9,**kw))
        self.f.age=170
        self.assertFalse(self.wants(11.9))
        self.f.age=0
        self.src.index=1
        self.assertFalse(self.wants(12.9))

    def test_bounded_and_only_matching_ack(self):
        for i in range(75):
            t=10+i*.34
            self.f.seq+=2
            if self.wants(t):self.q.requested(t,True)
        self.assertEqual(self.q.requests,2)
        ok=replace(self.r,when=int(t*1000),flags=108,pixels=bytes(120),scenes=10,frames=66)
        proof=(('perfil',bytes(120),9),)
        self.assertFalse(self.q.confirm(t,ok,proof,'anterior'))
        self.assertFalse(self.q.confirm(t,replace(ok,pixels=bytes([1])*120),proof,'perfil'))
        self.assertTrue(self.q.confirm(t,ok,proof,'perfil'))
        self.assertEqual(self.q.recovered,1)
        self.t=t+8.1
        self.q.confirm(self.t,replace(ok,when=int(self.t*1000)),proof,'perfil')
        self.assertEqual(self.q.tries,0)

    def test_channel(self):
        self.enterContext(patch.object(resident.time,'monotonic',side_effect=lambda:self.t))
        self.enterContext(patch.object(resident,'REGISTER',NS(exists=lambda:False)))
        self.enterContext(patch.object(resident,'atomic'))
        self.enterContext(patch.object(link,'service',return_value=222))
        check=self.enterContext(patch.object(radio,'check_idle'))
        screen=NS(active=lambda:False,worker=None,stop=Mock(),sent=0,replies=0,missed=0)
        app=NS(src=self.src,pref=Preferences(),lcd=screen,daily=NS(video_profile=lambda:False,owner=None,choice='Jogo'))
        out=resident.ResidentOutput(app,'servico')
        out.started=self.t
        out.session_pid=222
        def wait(dt):
            self.t+=max(.001,dt)
            self.f.seq+=2
            if self.t>17:out.stop_event.set()
        out.stop_event.wait=wait
        requests=[]
        def exchange(data,**kw):
            if kw['resume']:
                self.assertEqual(data,b'')
                requests.append(self.t)
                self.f.data=bytes([255,0,0])*40
                app.daily.choice='Outro'
            r=replace(self.r,when=round(self.t*1000))
            if not requests or self.t-requests[-1]<.41:return r
            if data:
                self.assertEqual(len(data),120)
                self.assertTrue(any(data))
                self.sent=data
            if self.sent and not data:return replace(r,flags=108,pixels=self.sent,scenes=10,frames=66)
            return replace(r,flags=96)
        self.sent=None
        out.exchange(NS(exchange=exchange))
        self.assertEqual(len(requests),1)
        check.assert_called_once()
        self.assertEqual(out.reconnect.recovered,1)
        self.assertTrue(out.latest.still)
        screen.stop.assert_not_called()
        out.latest=self.r
        out.enabled=False
        self.assertFalse(out.can_resume_lights(20.))
        check.assert_called_once()

if __name__=='__main__':unittest.main()
