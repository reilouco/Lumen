from unittest import TestCase
from unittest.mock import patch,Mock
from datetime import datetime
from types import SimpleNamespace as NS
from lab import Lab
from slstudio import repouso as rp,options as op,library, sync,lumen_music as lm,optics
def clock(t):return datetime.fromisoformat('2026-12-'+t)
def g(**kw):return dict({**op.GENERAL,'quiet_on':True},**kw)
class Hours(TestCase):
    def at(self,t,minutes=45,**kw):
        return rp.decide(g(**kw),clock(t),minutes*60)
    def test_midnight(self):
        for t,m,on in (('22 22:59:59',200,False),('22 23:00',90,False),('22 23:29:59',200,False),
                       ('22 23:30',46,True),('22 23:59:59',30,True),('23 00:00',30,True),
                       ('23 04:00',30,True),('23 07:59:59',120,True),('23 08:00',100,False),
                       ('23 09:00',300,False)):
            self.assertEqual(self.at(t,m).leds,on,t)
            self.assertFalse(self.at(t,m).lcd)
        self.assertTrue(self.at('22 23:00',40,quiet_prior=True).active)
        self.assertFalse(self.at('23 00:20',29.99).active)
    def test_keyboard(self):
        for n,on in [(1799.99,False),(1800,True),(.01,False),(1799.9,False),(1800,True)]:
            x=self.at('23 04:05',n/60)
            self.assertEqual(x.active,on)
    def test_weekday(self):
        days=rp.DAYS[1]
        self.assertTrue(self.at('26 04:50',quiet_days=days).active)
        self.assertFalse(self.at('26 23:45',quiet_days=days).active)
        self.assertTrue(self.at('28 01:45',quiet_days=rp.DAYS[2]).active)
    def test_options(self):
        t='23 14:32'
        spec=dict(quiet_start=14*60,quiet_end=16*60)
        for option,led,lcd in zip(rp.ACTIONS,[1,1,0],[0,1,1]):
            x=self.at(t,quiet_action=option,**spec)
            self.assertEqual((x.leds,x.lcd),(led,lcd))
        for i,k,d,on in [(1,0,0,1),(2,0,0,0),(2,1,0,1),(3,0,1,1),(3,1,0,0),(4,1,0,1),(4,0,0,0)]:
            self.assertEqual(rp.decide(g(quiet_when=rp.WHEN[i],**spec),clock(t),0,k,d).active,on)
        self.assertFalse(self.at(t,quiet_on=False,**spec).active)
    def test_guard(self):
        for k,v in [('quiet_action','a'),('quiet_when','a'),('quiet_days','a'),('quiet_end',-1),('quiet_on','yes'),
                    ('quiet_mins',0),('quiet_mins',546),('quiet_mins',False),('quiet_end',23*60)]:
            with self.assertRaises(ValueError,msg=k):op.general(g(**{k:v}),{})
        self.assertFalse(op.general({}, {})['quiet_on'])
    def test_idle_queried_only_when_needed(self):
        c=rp.Schedule();conf=g()
        with patch.object(rp.sinais,'idle',return_value=2700) as idle,patch.object(rp,'datetime') as t:
            t.now.return_value=clock('22 22:59:59')
            c.refresh(conf,100,None)
            idle.assert_not_called()
            t.now.return_value=clock('23 03:10:01')
            self.assertTrue(c.refresh(conf,101.2,None).active)
            idle.return_value=0.
            self.assertFalse(c.refresh(conf,101.46,None).active)
            for i in range(1,16):c.refresh(conf,101.46+i*.26,None)
            self.assertEqual(idle.call_count,2)
            conf=g(quiet_on=False)
            c.refresh(conf,110,None,force=True)
            idle.assert_called_with()
            self.assertEqual(idle.call_count,2)
class Controls(TestCase):
    def test_window(self):
        with Lab() as b:
            s=b.a.plus;s.open('repouso');b.advance()
            f=s.hub.rest_form
            f['on'].set(True);f['preview'](False)
            self.assertIn('LEDs apagados',f['summary'].cget('text'))
            self.assertIn('LCD ligado',f['summary'].cget('text'))
            f['preview'](True)
            self.assertIn('LEDs ativos',f['summary'].cget('text'))
            f['action'].put(rp.ACTIONS[1]);f['save']()
            self.assertTrue(library.Catalog(b.c.root).studio['general']['quiet_on'])
            self.assertEqual(s.g['quiet_action'],rp.ACTIONS[1])
    def test_priorities(self):
        with Lab() as b:
            a=b.a;s=a.plus
            s.enabled=True
            try:
                def step(n,led,lcd):
                    rest=rp.State(True,led,lcd)
                    with patch.object(s.agenda,'refresh',return_value=rest):s.plan(n)
                    self.assertEqual(a.src.lights_out,led)
                    self.assertEqual(a.lcd.sleep_mode,'Apagar LCD' if lcd else '')
                prev=b.c.document()
                step(1,True,False);step(2,True,True);step(3,False,True);step(4,False,False)
                self.assertEqual(prev,b.c.document())
            finally:s.enabled=False
    def test_mix_and_physical_source(self):
        mix=lm.Mix()
        src=NS(lights_out=True,index=0,native=NS(status=lambda:(NS(pid=351,age=10),59.,'')))
        s=NS(a=NS(src=src),enabled=True,agenda=NS(state=rp.State(True,True,False)))
        with patch.object(mix,'update') as write:
            mix.tick(s,10)
            write.assert_called_once_with(351,lm.BLACKOUT,10)
            self.assertEqual(lm.BLACKOUT.pixels,b'\x00\x00\x00\xff'*84)
            self.assertEqual(lm.BLACKOUT.flags,2)
            self.assertEqual(sync.Sources.status(src)[0].data,bytes(120))
        mix.close()


class Visor(TestCase):
    def test_select_and_preview(self):
        with Lab() as b:
            p=b.a.plus;p.open('repouso');b.advance()
            f=p.hub.rest_form
            self.assertEqual(f['scene'].get(),b.c.studio['general']['quiet_scene'])
            f['on'].set(True);f['scene'].set('lumi');f['nap'].set(True)
            f['preview'](False)
            self.assertIn(b.c.studio['life']['nickname']+' dormindo',f['summary'].cget('text'))
            self.assertEqual(str(f['nap'].widget.cget('state')),'normal')
            f['scene'].set('fluidez');f['preview'](False)
            self.assertIn(b.c.cards['fluidez'].name,f['summary'].cget('text'))
            self.assertEqual(str(f['nap'].widget.cget('state')),'disabled')
            f['save']()
            self.assertEqual(library.Catalog(b.c.root).studio['general']['quiet_scene'],'fluidez')
            f['action'].put(rp.ACTIONS[1]);f['preview'](False)
            self.assertEqual(str(f['pick'].cget('state')),'disabled')
            self.assertIn('LCD apagado',f['summary'].cget('text'))
            with self.assertRaises(ValueError):op.general(g(quiet_scene='sem-cena'),b.c.cards)
    def test_window_and_profile_return(self):
        from slstudio import amostras,vida,profiles,layers,media
        from dataclasses import replace
        from copy import deepcopy
        with Lab() as b:
            a,d,c=b.a,b.d,b.c
            s=a.plus
            cfg=deepcopy(c.studio)
            cfg['life'].update(nickname='Eclipse',skin='Lobo')
            cfg['general'].update(quiet_on=True,quiet_scene='lumi',quiet_nap=True,sleep='Apagar LCD')
            c.change(studio=cfg);s.configure()
            s.life.current=amostras.values(s.life.cfg,4.,'music').life
            old=c.document()
            base=a.pref.scene
            d.usb_scene=base
            s.enabled=True
            try:
                with (patch.object(d,'usb_follows',return_value=True),patch.object(d,'native_lcd',return_value=True),
                      patch.object(rp.sinais,'idle') as idle,patch.object(rp,'datetime') as dt):
                    def tick(now,wall,sec,dark=False):
                        dt.now.return_value=clock(wall)
                        idle.return_value=sec
                        s.events=NS(locked=dark,dark=dark)
                        s.update_rest(now,force=True)
                        d.read_selection(now=now)
                        s.plan(now)
                    tick(1,'22 23:29:59',7200)
                    self.assertIsNone(s.direct.rest)
                    tick(2,'22 23:30',7201,True)
                    self.assertEqual(d.choice.card,'lumi')
                    self.assertEqual(vida.panel(a.pref.scene),'lumi')
                    self.assertTrue(a.src.lights_out)
                    self.assertEqual(a.lcd.sleep_mode,'')
                    self.assertEqual(s.direct.to_save(a.pref).scene,base)
                    action=s.direct.rest
                    style=layers.Decorator(a)
                    with patch.object(s,'sound',side_effect=AssertionError('áudio durante o sono')):
                        _,values=style.prepare(a.pref.scene,None,media.Values(),2.)
                    self.assertEqual((values.life.config['skin'],values.life.buddy.name,values.life.buddy.mood),('Lobo','Eclipse','sleep'))
                    self.assertEqual(s.life.current.buddy.mood,'music')
                    tick(5,'23 00:01',9600,True)
                    self.assertIs(action,s.direct.rest)
                    tick(6,'23 00:02',0.)
                    self.assertFalse(a.src.lights_out)
                    self.assertIsNone(s.direct.rest)
                    self.assertEqual(d.choice.card,'paleta')
                    self.assertEqual(a.pref.scene,base)
                    d.select(c.cards['spotify'])
                    self.assertTrue(d.manual)
                    tick(8,'23 01:30',3600)
                    self.assertEqual(d.choice.card,'lumi')
                    self.assertEqual(vida.panel(s.direct.to_save(a.pref).scene),'spotify')
                    tick(9,'23 01:31',0.)
                    self.assertEqual(d.manual.card,'spotify')
                    self.assertEqual(vida.panel(a.pref.scene),'spotify')
                    tick(11,'23 03:00',3600)
                    d.watch.state=profiles.Profiles((replace(b.p,active=True),b.q),True)
                    tick(12,'23 07:59',20000)
                    self.assertEqual(d.choice.card,'lumi')
                    tick(13,'23 08:00',20100)
                    self.assertEqual(d.owner.id,b.p.id)
                    self.assertEqual(d.choice.card,'paleta')
                    self.assertIsNone(d.manual)
                    self.assertEqual(old,c.document())
            finally:s.enabled=False;s.events=None
    def test_options_overlay(self):
        with Lab() as b:
            from copy import deepcopy
            from slstudio import layers,media
            p=b.a.plus;p.enabled=True
            try:
                cfg=deepcopy(b.c.studio)
                cfg['life'].update(enabled=False,nickname='Lua',skin='Ninja')
                def setup(i,tag='lumi',nap=True,action=0):
                    cfg['general'].update(quiet_on=True,quiet_scene=tag,quiet_nap=nap,quiet_action=rp.ACTIONS[action])
                    b.c.change(studio=cfg);p.configure()
                    with patch.object(p.agenda,'refresh',return_value=rp.decide(p.g,clock('22 23:45'),3600)):
                        p.plan(i)
                        b.d.read_selection(now=i)
                p.direct.hold=('cpu',-1,0)
                setup(10)
                self.assertEqual(b.d.choice.card,'lumi')
                style=layers.Decorator(b.a)
                conf=b.c.cards['lumi'].scene(b.c.root)
                _,v=style.prepare(conf,None,media.Values(),10)
                self.assertEqual((v.life.buddy.mood,v.life.config['skin'],v.life.buddy.name),('sleep','Ninja','Lua'))
                setup(11,nap=False)
                _,v=style.prepare(conf,None,media.Values(),11)
                self.assertEqual(v.life.buddy.mood,p.life.current.buddy.mood)
                setup(12,'fluidez')
                self.assertEqual(b.d.choice.card,'fluidez')
                setup(13,'')
                self.assertEqual(b.d.choice.card,'cpu')
                for i in (1,2):
                    setup(14+i,action=i)
                    self.assertEqual(b.d.choice.card,'cpu')
                    self.assertEqual(b.a.lcd.sleep_mode,'Apagar LCD')
                    self.assertIsNone(p.direct.rest)
                self.assertEqual(p.direct.hold,('cpu',-1,0))
            finally:p.enabled=False

