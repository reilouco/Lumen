"""Cenários de calendário, desenho, armazenamento e composição, sem acesso ao hardware."""
from datetime import datetime,date,timedelta
from pathlib import Path
from unittest.mock import patch,Mock
from dataclasses import replace
from types import SimpleNamespace as NS
from tempfile import TemporaryDirectory
import unittest,time,sys,json
from lab import Lab,NEW
from PIL import Image,ImageDraw,ImageChops
from slstudio import festas as f,festa_luz as light,festa_arte as art,retrato,faces,dials,media,idioma
from slstudio import library,options,rituais as rr,gatilhos as gg,vida,lumen_music as lm,presets as ps,profiles
from slstudio.pages_festas import day_label
from slguard.windows import tick_ms

def example(k,**kw):
    d=f.default(k)
    d.update(on=True)
    d.update(kw)
    return f.check(k,d)
def settings():
    return dict(rr.fresh(),festas={f.XMAS:example(f.XMAS),f.NEWYEAR:example(f.NEWYEAR),
            f.BIRTH:example(f.BIRTH,who='Helena',year=2004,day='12/08',on=False)})
def at(dt,clock,full=False,**kw):return gg.Moment(clock,datetime.fromisoformat(dt),full,**kw)
def photo(folder,alpha):
    # Ícone de teste gerado pelo próprio software.
    im=Image.new('RGBA',(395,554),(0,0,0,0) if alpha else (56,32,98,255))
    d=ImageDraw.Draw(im);d.ellipse((26,60,370,422),fill='#facc22')
    d.rectangle((158,122,208,298),fill='#2299cc')
    dest=Path(folder)/'icone.png';im.save(dest)
    return retrato.load(dest)
class Dates(unittest.TestCase):
    def test_calendar(self):
        c=f.Calendar();cfg=settings();c.configure(cfg)
        select=lambda d,t,full=False:c.choose(at(d,t,full),None)
        self.assertIsNone(select('2026-12-23 23:59:59',101))
        first=select('2026-12-24',102)
        self.assertEqual(first.rule['scene'],f.XMAS)
        self.assertIs(first,select('2026-12-25 13:15:12',103))
        self.assertIsNone(select('2026-12-25 13:15:14',104,True))
        self.assertEqual(select('2026-12-25 23:59:59',105).rule['scene'],f.XMAS)
        self.assertIsNone(select('2026-12-26 00:00:00',106))
        self.assertIsNone(select('2026-12-30 23:59:59',107))
        party=select('2026-12-31 23:59:59',108)
        self.assertEqual(party.rule['scene'],f.NEWYEAR)
        self.assertIs(party,select('2027-01-01',109))
        self.assertIsNone(select('2027-01-02',110))
        self.assertEqual(select('2031-12-24',111).rule['scene'],f.XMAS)
        self.assertIsNone(select('2026-08-12',112))
    def test_calendar_pause_demos(self):
        c=f.Calendar();cfg=settings();c.configure(cfg)
        moment=at('2026-12-25',100)
        event=c.choose(moment,None)
        self.assertIsNone(c.choose(replace(moment,quiet=True),None))
        self.assertIsNone(c.choose(moment,event,False))
        emergency=gg.Action(dict(event.rule,priority=96),101.,0.)
        self.assertIsNone(c.choose(moment,emergency))
        c.start(f.BIRTH,cfg['festas'][f.BIRTH],102,12)
        self.assertEqual(c.choose(replace(moment,now=113),None).rule['scene'],f.BIRTH)
        self.assertEqual(c.choose(replace(moment,now=114),None).rule['scene'],f.XMAS)
        c.skip=moment.local.date();self.assertIsNone(c.choose(moment,None))
        c.resume();self.assertIsNotNone(c.choose(moment,None))
    def test_two_dates_and_eve(self):
        d=example(f.NEWYEAR,eve=False,second='31/12')
        self.assertEqual(f.dates(f.NEWYEAR,d,2027),(date(2027,1,1),date(2026,12,31)))
        self.assertEqual(f.midnight(d,datetime(2026,12,31,23,59,0)),60)
        self.assertEqual(f.midnight(d,datetime(2026,12,31,23,59,59)),1)
        self.assertEqual(f.midnight(d,datetime(2027,1,1)),0)
        self.assertEqual(f.edition(f.NEWYEAR,d,date(2026,12,31)),2027)
        self.assertEqual(f.edition(f.NEWYEAR,d,date(2027,1,1)),2027)
        self.assertEqual(day_label(f.NEWYEAR,d,date(2026,12,23)),'31/12  ·  01/01')
        custom=example('f_amor',day='14/2',second='12/06',full=True)
        for day in (date(2027,2,14),date(2027,6,12)):
            self.assertEqual(f.scheduled({'f_amor':custom},day,True),'f_amor')
        self.assertIsNone(f.matches('f_amor',custom,date(2027,6,11)))
    def test_moving(self):
        for y,month,day in ((2024,3,31),(2025,4,20),(2026,4,5),(2027,3,28),(2038,4,25)):
            self.assertEqual(f.easter(y),date(y,month,day))
            self.assertEqual(f.dates('f_folia',example('f_folia'),y)[0],date(y,month,day)-timedelta(days=47))
        self.assertEqual(f.dates('f_coelho',example('f_coelho',eve=True),2027)[1],date(2027,3,27))
        self.assertEqual(f.dates('f_folia',example('f_folia',moving=False,day='13/02'),2027)[0],date(2027,2,13))
    def test_priority(self):
        cfg=settings()
        book=cfg['festas']
        book[f.BIRTH].update(day='25/12',on=True,eve=True)
        self.assertEqual(f.scheduled(book,date(2026,12,25),False),f.BIRTH)
        book[f.BIRTH]['day']='26/12'
        self.assertEqual(f.scheduled(book,date(2026,12,25),False),f.XMAS)
    def test_leap_year(self):
        leap=example(f.BIRTH,day='29/02',year=2020,eve=True)
        self.assertFalse(f.matches(f.BIRTH,leap,date(2027,2,28)))
        self.assertEqual(f.upcoming(f.BIRTH,leap,date(2027,2,28)),date(2028,2,28))
        self.assertEqual(f.age(f.BIRTH,leap,date(2028,2,28)),8)
        d=example(f.BIRTH,day='01/01',year=2005,eve=True)
        self.assertEqual(f.age(f.BIRTH,d,date(2026,12,31)),22)
        self.assertEqual(f.age(f.BIRTH,d,date(2027,1,1)),22)
    def test_validation(self):
        for change in (dict(day='31/04'),dict(day='01/13'),dict(day='29/02',year=2001),dict(day='27/03',second='27/3'),
                       dict(year=9999),dict(x=101),dict(zoom=-5),dict(amount=0),dict(who='a'*25),dict(note='n'*43),
                       dict(unknown=0),dict(photo='invalid-webp'),dict(day='01/01',on=4),dict(day='')):
            with self.assertRaises(ValueError):example(f.BIRTH,**dict({'day':'02/02'},**change))
        with self.assertRaises(ValueError):f.validate({'not-a-date':{}})
        book={'aniv_'+('%032x'%i):{} for i in range(16)}
        with self.assertRaises(ValueError):f.validate(book)
        book.popitem();self.assertEqual(len(f.guests(f.validate(book))),16)
    def test_legacy_defaults(self):
        r=rr.fresh()
        self.assertNotIn('festas',rr.validate(r,{c.id for c in library.BUILTIN}))
        self.assertFalse(f.scheduled({},date(2026,12,25),False))
        self.assertEqual(len(f.DAYS),9)
        self.assertEqual(faces.KEYS[-10:-1],tuple(f.DAYS))
        self.assertEqual(faces.KEYS[-11],'recado')
class Drawing(unittest.TestCase):
    def test_rendered(self):
        self.addCleanup(idioma.use,idioma.PREF)
        v=media.Values(life=replace(vida.default_snapshot(),config=settings()))
        now=datetime(2026,12,31,23,59,10)
        for lang in ('pt','en','fr'):
            idioma.use(lang)
            for k in f.DAYS:
                dial=dials.Dial(k)
                a=dial.draw(v,now=now,t=1.5)
                b=dial.draw(v,now=now,t=2.2)
                self.assertEqual((a.mode,a.size),('RGB',(400,400)))
                self.assertTrue(ImageChops.difference(a,b).getbbox(),k)
                self.assertIsNotNone(a.getbbox())
                self.assertEqual(a.tobytes(),art.render(k,f.details(v.life.config,k),1.5,now).tobytes())
    def test_portrait_with_alpha(self):
        with TemporaryDirectory() as root:
            for alpha in (True,False):
                sample=photo(root,alpha);im=retrato.decode(sample)
                self.assertLessEqual(max(im.size),420)
                d=example(f.BIRTH,day='12/08',who='Invitado',year=2004,photo=sample)
                frame,trans=retrato.frame(d,179)
                self.assertEqual(trans,alpha)
                self.assertEqual(frame.getpixel((0,0))[3],0)
                self.assertEqual(retrato.frame(dict(d,round=True),179)[1],False)
                cover=art.render(f.BIRTH,d,1.3,datetime(2026,8,12))
                self.assertTrue(ImageChops.difference(cover,art.render(f.BIRTH,dict(d,photo=''),1.3)).getbbox())
                normal=retrato.frame(dict(d,zoom=260,x=0),179)[0]
                moved=retrato.frame(dict(d,zoom=260,x=100),179)[0]
                self.assertNotEqual(normal.tobytes(),moved.tobytes())
    def test_all_leds(self):
        for k in f.DAYS:
            samples=[light.frame(k,n*.105,100,0,33) for n in range(60)]
            self.assertTrue(all(len(p)==336 and p[3::4]==b'\xff'*84 for p in samples))
            self.assertTrue(all(len({p[j:j+3] for p in samples})>=2 for j in range(0,336,4)),k)
            self.assertTrue(any(p[:80]!=p[80:160] for p in samples),k)
        self.assertEqual(len({light.frame(f.BIRTH,1.2,90,c) for c in range(4)}),4)
        self.assertNotEqual(light.frame(f.NEWYEAR,1.),light.frame(f.NEWYEAR,1.,countdown=1))
    def test_mascot_inherits_skin(self):
        from slstudio import luna
        entry=settings()['festas'][f.BIRTH]
        entry.update(pet=True,note='Que seja um lindo dia!')
        seen=set()
        for skin in luna.NAMES:
            cover=art.render(f.BIRTH,entry,1.,datetime(2026,12,23),skin)
            seen.add(hash(cover.tobytes()))
            self.assertGreater(retrato.celebration(entry,skin,2.95,179)[2],0)
        self.assertEqual(len(seen),len(luna.NAMES))
    def test_unchecking_eve_clears_automatic_fields(self):
        with Lab() as b:
            p=b.a.plus;p.open('festas',f.NEWYEAR)
            e=p.hub.festa
            self.assertEqual(e.values['second'].get(),'31/12')
            e.values['eve'].set(False);e.switch_dates()
            self.assertEqual(e.read()['second'],'')
            e.values['second'].set('28/12')
            e.values['eve'].set(True);e.switch_dates();e.summary()
            self.assertEqual(e.values['second'].get(),'31/12')
            e.values['eve'].set(False);e.switch_dates()
            self.assertEqual(e.read()['second'],'28/12')
class Output(unittest.TestCase):
    def setUp(self):
        ctrl=NS(connected=True,driver=NS(enabled=True),resident=True)
        a=NS(src=NS(native=NS(latest=None),index=0,thermal=None,lights_out=False),pref=NS(scene=media.Screen()),
             lcd=NS(sleep_mode=False,active=lambda:True),control=ctrl,exit_after=False,root=Mock())
        a.root.after.return_value='timer'
        self.mix=m=lm.Mix();self.addCleanup(m.close)
        cfg=settings();self.t=time.monotonic()
        snap=replace(vida.default_snapshot(),config=cfg,
             action=f.make_action(f.XMAS,cfg['festas'][f.XMAS],self.t,12,True))
        self.p=p=NS(a=a,enabled=True,level=100,events=None,d=NS(watch=NS(state=profiles.Profiles())),
                    c=NS(studio={'lumen':dict(ps.fresh(),offline=True)}),tag='base',direct=NS(exe=''),music=Mock(),
                    life=NS(cfg=cfg,current=snap),rule=options.RULE,scores=options.MUSIC,agenda=NS(state=NS(leds=False,lcd=False)))
    def test_return_and_rest(self):
        p=self.p;m=self.mix;t=self.t
        m.tick(p,t);self.assertEqual(m.active.pixels,light.frame(f.XMAS,0.))
        self.assertIsNotNone(m.fan())
        p.life.current=replace(p.life.current,action=None)
        m.tick(p,t+.3)
        self.assertIsNone(m.festival);self.assertIsNone(m.fan())
        p.a.pref.scene=media.Screen(face=faces.NATIVE+faces.KEYS.index('f_bruxa'))
        m.tick(p,t+.4)
        self.assertEqual(m.active.pixels,light.frame('f_bruxa',t+.4))
        p.a.src.native.status=lambda:(None,)
        p.agenda.state.leds=True
        m.tick(p,t+.5);self.assertIsNone(m.festival);self.assertIsNone(m.fan())
        p.a.src.thermal=NS(effect='solid',demo=False,title='CPU',color=lambda now:(255,0,0))
        m.tick(p,t+.7);self.assertEqual(m.status,'CPU · aguardando o Artemis')
    def test_protocol(self):
        class Block(bytearray):
            def close(self):pass
        p=self.p;t=self.t;m=self.mix
        fr=p.a.src.native.latest=NS(pid=127,age=10)
        p.a.src.native.status=lambda:(fr,)
        buf=Block(2048)
        m.mm=buf;m.pid=127
        lm.ACK.pack_into(buf,512,b'LMR2',127,tick_ms(),84,0,0,1,0,0,10,102,0,0)
        m.tick(p,t)
        self.assertEqual(buf[:4],b'LMU2')
        self.assertEqual(lm.HEAD.unpack_from(buf)[3],10)
        self.assertEqual(m.ack.count,84)
        self.assertEqual(buf[128:464],light.frame(f.XMAS,0.))
        with patch.object(time,'monotonic',return_value=t+.235):m._festival_step(p)
        self.assertEqual(buf[128:464],light.frame(f.XMAS,.235))
        p.a.src.thermal=NS(effect='solid',demo=False,title='CPU',color=lambda now:(255,0,0))
        m.tick(p,t+.3)
        self.assertEqual(buf[128:464],b'\xff\0\0\xff'*84)
        self.assertIsNone(m.festival)
        p.a.src.thermal=None
        m.tick(p,t+.4)
        self.assertEqual(buf[128:464],light.frame(f.XMAS,t+.4-t))
        p.agenda.state.leds=True
        m.tick(p,t+.6)
        self.assertEqual(buf[128:464],b'\0\0\0\xff'*84)
        self.assertIsNone(m.festival)
        p.agenda.state.leds=False
        p.life.current=replace(p.life.current,action=None)
        m.tick(p,t+12.1)
        self.assertFalse(m.active.flags&2)
        self.assertFalse(p.music.request.called)
    def test_global_light_switch(self):
        self.p.life.cfg['lights']=False
        self.mix.tick(self.p,self.t)
        self.assertIsNone(self.mix.festival)
        self.assertIsNone(self.mix.fan())

class Integrated(unittest.TestCase):
    def test_real_controller(self):
        with Lab() as b:
            p=b.a.plus;life=p.life
            b.c.change(studio=dict(b.c.studio,life=settings()))
            p.configure()
            original=b.c.document()
            life.active=True
            life.started=True
            # O laboratório não abre a porta USB. Simular somente a sessão
            # ativa para passar pelo caminho normal de troca do painel.
            b.d.usb_scene=b.a.pref.scene
            b.d.usb_follows=lambda:True
            def state(day,t,full=False):
                with patch.object(vida,'datetime') as wall:
                    wall.now.return_value=datetime.fromisoformat(day)
                    p.full=full
                    life.tick(t)
                    p.direct.select(b.d.watch.state,t,True)
                    return b.d.choice.card
            try:
                with patch.object(life,'inputs'),patch.object(life,'_lights'),patch.object(life.player,'tick'),patch.object(life.signals,'read',return_value={}),patch.object(life.growth,'step',return_value=(life.current.buddy,())):
                    t=time.monotonic()
                    self.assertEqual(state('2026-12-23 23:59:59',t),'paleta')
                    self.assertEqual(state('2026-12-24',t+1),f.XMAS)
                    self.assertEqual(vida.panel(b.a.pref.scene),f.XMAS)
                    self.assertEqual(state('2026-12-24 13:15',t+2,True),'paleta')
                    self.assertEqual(state('2026-12-25 23:59:59',t+3),f.XMAS)
                    self.assertEqual(state('2026-12-26',t+4),'paleta')
                    self.assertEqual(state('2026-12-31',t+5),f.NEWYEAR)
                    self.assertEqual(state('2027-01-01',t+6),f.NEWYEAR)
                    self.assertEqual(state('2027-01-02',t+7),'paleta')
                    b.d.manual=b.c.choice('spotify')
                    b.d.apply_choice(b.d.manual)
                    life.festive.start(f.BIRTH,settings()['festas'][f.BIRTH],t+8,12)
                    self.assertEqual(state('2027-01-02',t+8),f.BIRTH)
                    self.assertEqual(state('2027-01-02',t+20),'spotify')
                    self.assertEqual(b.c.document(),original)
            finally:life.active=False
    def test_ui_storage(self):
        with Lab() as b:
            p=b.a.plus;p.open('festas')
            h=p.hub;h.commit(dict(h.conf,life=settings()),refresh=False)
            h.open('festas',f.BIRTH)
            e=h.festa
            e.add();b.advance(.06);e=h.festa
            e.values['who'].set('Clara')
            e.values['year'].set('1995')
            e.show_tab(1)
            e.values['day'].set('15/4')
            e.values['eve'].set(True);e.switch_dates()
            e.values['on'].set(True)
            e.show_tab(2)
            e.set_photo(photo(b.tmp.name,True))
            e.values['zoom'].set(135)
            e.save();b.advance(.09)
            self.assertFalse(h.last_error,h.last_error)
            book=library.Catalog(b.c.root).studio['life']['festas']
            self.assertEqual(len(f.guests(book)),2)
            self.assertEqual(book[e.uid]['who'],'Clara')
            self.assertEqual(book[e.uid]['day'],'15/04')
            self.assertEqual(book[e.uid]['zoom'],135)
            self.assertEqual(book[f.BIRTH]['who'],'Helena')
            self.assertEqual(f.scheduled(book,date(2027,4,14),False),e.uid)
            self.assertEqual(f.scheduled(book,date(2027,4,14),True),'')
            for k in f.DAYS:
                h.open('festas',k)
                b.advance(.04)
                self.assertFalse(h.last_error,(k,h.last_error))
                self.assertEqual(h.festa.key,k)
                self.assertFalse(h.festa.changed(),k)
            h.open('galeria',f.XMAS);b.advance(.1)
            self.assertFalse(h.last_error,h.last_error)
            self.assertIsNone(h.festa)
if __name__=='__main__':unittest.main()
