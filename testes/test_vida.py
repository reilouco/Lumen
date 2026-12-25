"""Cenários sintéticos e verificações com a interface isolada. Sem tocar no USB nem emitir áudio."""
import os,io,unittest,time,tempfile,sys,json,subprocess
from datetime import datetime,timedelta
from types import SimpleNamespace
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch,Mock
from uuid import uuid4
from copy import deepcopy
from PIL import Image,ImageChops
from lab import Lab,NEW,OUT
from slstudio import rituais as rr,gatilhos as gg,spotify as sp,organismo as org
from slstudio import sinais,aurora,library,options,amostras,vida,media,paisagens,faces,profiles,director
from slstudio.dials import Dial
from slstudio.pages_vida import new_rule
from slguard.windows import tick_ms

today=datetime(2026,12,22,18)
p1=str(uuid4())
base=gg.Moment(100.,today,False,frozenset(),running=frozenset())
playing=sp.Track(2,'Teste','Orquestra','Caixas',41,30.,100.,1.,99.,98.)
def at(t,**kw):
    d=dict(now=t,local=today+timedelta(seconds=t-100));d.update(kw)
    return replace(base,**d)
def engine(*rs,root=None):
    e=gg.Engine(root)
    e.configure(dict(rr.fresh(),rules=list(rs)))
    return e
def checked(pk):
    return rr.check_rule(pk,{c.id for c in library.BUILTIN})
class Rules(unittest.TestCase):
    def test_branches(self):
        # Exercita cada gatilho com a própria função usada na sessão do Studio.
        contexts={
          'game':({},dict(playing=True)),
          'endgame':(dict(playing=True),{}),
          'profile':({},dict(profiles={p1})),
          'leave':(dict(profiles={p1}),dict(profiles=set())),
          'focus':({},dict(exe='teste.exe')),
          'blur':(dict(exe='teste.exe'),dict(exe='outro.exe')),
          'running':({},dict(running={'teste.exe'})),
          'quit':(dict(running={'teste.exe'}),dict(running=set())),
          'time':({},{}),'window':({},{}),'date':({},{}),'birthday':({},{}),
          'christmas':({},dict(local=datetime(2026,12,25))),
          'year':({},dict(local=datetime(2027,1,1))),
          'idle':({},dict(idle=320)),'return':(dict(idle=320),dict(idle=0.8)),
          'song':(dict(song=replace(playing,title='Anterior')),dict(song=playing)),
          'play':({},dict(song=playing)),
          'pause':(dict(song=playing),dict(song=replace(playing,state=1))),
          'volume':(dict(song=playing),dict(song=replace(playing,volume=44))),
          'device':(dict(song=playing),dict(song=replace(playing,device='Fone'))),
          'signal':({},dict(signals={'fim'}))}
        for k in ('start','bye','level','medal','rare','resume'):contexts[k]=({},dict(pulses={k}))
        for k in rr.SENSORS:contexts[k]=({},dict(values={k:10}))
        contexts['manual']=({},{})
        self.assertEqual(set(rr.LABELS),set(contexts))
        for k,(before,after) in contexts.items():
            with self.subTest(k=k):
                arg=p1 if k in ('profile','leave') else 'Teste.exe' if k in rr.APPS else '22/12' if k in ('date','birthday') else 'Fim' if k=='signal' else ''
                rule=checked(rr.make(k,k,arg=arg,seconds=4))
                if k=='manual':after=dict(pulses={rule['id']})
                before=at(99,**before);after=at(100,**after)
                self.assertTrue(gg.match(rule,after,before))
                eg=engine(rule);eg.prev=before
                self.assertEqual(eg.decide(after).rule,rule)
    def test_calendar_keeps_day_offline(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            r=checked(rr.make('date','Dia especial',arg='22/12',scope=rr.POLICIES[1]))
            e=engine(r,root=root)
            self.assertIsNone(e.decide(at(99,playing=True)))
            self.assertIsNotNone(e.decide(base))
            self.assertEqual(list(json.loads((root/'dias-de-eventos.json').read_text('utf-8-sig'))),[r['id']])
            b=engine(r,root=root)
            self.assertIsNone(b.decide(base))
            b.decide(at(1000,local=datetime(2027,1,8)))
            self.assertIsNotNone(b.decide(at(2000,local=datetime(2027,12,22))))
    def test_interval_across_midnight(self):
        r=rr.make('window','Noite',minute=22*60,end=7*60,days='Sexta')
        for d,h,v in [(25,22,True),(26,2,True),(26,7,False),(24,23,False)]:
            self.assertEqual(gg.match(r,at(100,local=datetime(2026,12,d,h)),None),v)
    def test_missing_data_is_not_exit(self):
        for kind,before,arg in [('leave',dict(profiles={p1}),p1),('blur',dict(exe='a.exe'),'a.exe'),('quit',dict(running={'a.exe'}),'a.exe'),('pause',dict(song=playing),'')]:
            self.assertFalse(gg.match(rr.make(kind,kind,arg=arg),at(101,profiles=None,running=None),at(100,**before)))
    def test_manual_bypass_returns_and_cooldown(self):
        trigger=rr.make('manual','Agora',seconds=8,cooldown=10)
        e=engine(trigger);ids={trigger['id']}
        first=e.decide(at(100,pulses=ids));self.assertTrue(first)
        e.try_rule(rr.make('game','Jogo'),101,4)
        self.assertTrue(e.decide(at(102)).demo)
        self.assertIs(first,e.decide(at(105)))
        self.assertIsNone(e.decide(at(108,pulses=ids)))
        self.assertTrue(e.decide(at(110,pulses=ids)))
        self.assertIsNone(e.decide(at(111,quiet=True)))
        self.assertIsNone(e.decide(at(112)))
    def test_light_only_keeps_underlying_lcd(self):
        live=rr.make('play','Música',scene='spotify',seconds=0,cooldown=0)
        lights=rr.make('signal','Aviso',arg='fim',scene='',priority=80,seconds=5)
        e=engine(live,lights)
        first=e.decide(at(100,song=playing))
        self.assertIs(first,e.screen)
        self.assertEqual(e.decide(at(101,song=playing,signals={'fim'})).rule,lights)
        self.assertIs(first,e.screen)
        self.assertIs(first,e.decide(at(106,song=playing)))
        self.assertIsNone(e.decide(at(107)))
    def test_delay_hysteresis_priority(self):
        a=rr.make('gload','GPU',seconds=0,cooldown=0,value=80,delay=3,require=p1)
        b=rr.make('focus','Primeiro plano',arg='jogo.exe',seconds=0,cooldown=0,priority=49)
        e=engine(a,b)
        def run(t,g,s={p1}):return e.decide(at(t,profiles=s,exe='jogo.exe',values={'gload':g})).rule
        self.assertEqual(run(100,99,set()),b)
        self.assertEqual(run(101,83),b)
        self.assertEqual(run(104,80),a)
        self.assertEqual(run(106,78),a)
        self.assertEqual(run(107,77),b)
    def test_game_preserves_fullscreen(self):
        cfg=rr.fresh()
        e=engine(*cfg['rules'])
        self.assertIsNone(e.decide(at(100,song=playing,playing=True)))
        self.assertIsNone(e.decide(at(102,song=playing)))
        new=replace(playing,title='Nova')
        self.assertEqual(e.decide(at(103,song=new)).rule['scene'],'spotify')
        self.assertIsNone(e.decide(at(105,song=new,playing=True)))
        self.assertIsNone(e.decide(at(106,song=new)))
    def test_validation(self):
        self.assertEqual(checked(rr.make('running','App',arg='Teste.EXE'))['arg'],'teste.exe')
        for r in [dict(seconds=0),dict(delay=2),dict(scene='falsa'),dict(amount=-1),dict(scene='',effect='Sem efeito'),
                  dict(when='birthday',arg='30/02'),dict(when='focus',arg=r'C:\a.exe'),dict(when='signal',arg='cmd & rm'),
                  dict(when='window',minute=225,end=225),dict(when='bye',seconds=6),dict(colors=['#ffffff']*2)]:
            with self.subTest(r=r),self.assertRaises(ValueError):checked(dict(rr.make('manual','Olá'),**r))
        self.assertEqual(checked(rr.make('birthday','Ano bis.',arg='29/2'))['arg'],'29/02')
    def test_named_pulse_once(self):
        tag='t'+uuid4().hex
        s=sinais.Signals();self.addCleanup(s.close);s.configure({tag})
        self.assertFalse(s.read())
        q=subprocess.run([sys.executable,'-B',str(NEW/'Sinal SL.py'),tag.upper()],stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(q.returncode,0,q.stderr)
        self.assertEqual(s.read(),{tag});self.assertFalse(s.read())
        s.close();self.assertFalse(sinais.send(tag))
        self.assertIn('python.exe',sinais.running({'python.exe'}))

class Data(unittest.TestCase):
    def packet(self,title=b'Faixa',artist=b'Autor',vol=56,cover=b'',state=2,old=sp.Track()):
        tail=cover if isinstance(cover,bytes) else b''
        count=len(tail) if isinstance(cover,bytes) else cover
        raw=sp.HEADER.pack(b'SSP1',state,vol,1000,20000,60000,len(title),len(artist),5,count,0,0)+title+artist+b'Fones'+tail
        return sp.read_packet(io.BytesIO(raw),old,lambda:300.)
    def test_artwork_and_progress(self):
        blob=io.BytesIO();amostras.cover().save(blob,'JPEG')
        p=self.packet(cover=blob.getvalue())
        self.assertEqual(p.cover.size,(400,400))
        self.assertNotEqual(p.palette,sp.FALLBACK)
        self.assertEqual(p.position(301),21)
        self.assertEqual(p.position(999),60)
        paused=self.packet(cover=sp.SAME,state=1,old=p)
        self.assertEqual(paused.position(322),20)
        self.assertIs(p.cover,paused.cover)
        self.assertIsNone(self.packet(title=b'Outra',cover=sp.SAME,old=p).cover)
        empty=self.packet(state=0,old=p)
        self.assertFalse(empty.playing or empty.title or empty.artist or empty.device or empty.cover)
    def test_malformed_data(self):
        self.assertIsNone(self.packet(cover=b'O texto').cover)
        with self.assertRaises(ValueError):self.packet(vol=101)
        with self.assertRaises(ValueError):self.packet(cover=10_000_000)
        with self.assertRaises(EOFError):sp.read_packet(io.BytesIO(),sp.Track())
    def test_frames(self):
        cfg=rr.fresh()
        for key in rr.SCENES:
            with self.subTest(key=key):
                dial=Dial(key)
                def image(t):return dial.draw(amostras.values(cfg,t,rule=new_rule('birthday')),amostras.pixels(t),t=t)
                a=image(0);b=image(.4)
                self.assertEqual(a.size,(400,400))
                self.assertTrue(ImageChops.difference(a,b).getbbox())
                self.assertEqual(b.mode,'RGB')
        for style in rr.SPOTIFY_STYLES:
            d=Dial('spotify')
            for song in [playing,sp.Track(),replace(playing,state=1),amostras.song(0)]:
                ctx=replace(vida.default_snapshot(),song=song,config=dict(cfg,style=style))
                im=d.draw(media.Values(life=ctx),t=2.1)
                self.assertIsNotNone(im.getbbox())
        for mood in org.MOODS:
            self.assertTrue(Dial('lumi').draw(amostras.values(cfg,1,mood),amostras.pixels(1),t=1.).getbbox())
        for kind in rr.FESTIVE:
            self.assertTrue(Dial('recado').draw(amostras.values(cfg,1,rule=new_rule(kind)),None,t=1.).getbbox())
    def test_edges(self):
        im=Image.new('RGB',(400,400),'#002800')
        px=tuple((255,10,10) if x<60 else (10,10,255) for x,y in __import__('slstudio.geometry',fromlist=['POINTS']).POINTS)
        out=paisagens.border(im,px,50)
        self.assertEqual(out.getpixel((200,200)),im.getpixel((200,200)))
        self.assertNotEqual(out.getpixel((12,200)),out.getpixel((388,200)))
        self.assertIs(paisagens.border(im,px,0),im)
        s=vida.default_snapshot()
        self.assertFalse(s.expand('paleta'))
        self.assertTrue(replace(s,full=True).expand('paleta'))
        self.assertFalse(replace(s,full=True).expand('singularidade'))
        self.assertIsNotNone(paisagens.native(3,((0,0,0),)*40,0).getbbox())
    def test_growth(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            cfg=rr.fresh()
            g=org.Growth(root)
            g.step(cfg,base)
            g.totals['active']=299.
            a,p=g.step(cfg,at(101))
            self.assertIn('medal',p);self.assertEqual(a.medal,'Bom começo')
            g.totals['active']=599.
            b,p=g.step(cfg,at(102,playing=True,song=playing))
            self.assertEqual((b.level,b.mood,b.game,b.music),(2,'play',1,1))
            self.assertIn('level',p)
            g.visit=601
            a,p=g.step(cfg,at(103,song=playing))
            self.assertIn('rare',p)
            self.assertEqual(a.mood,'music')
            a,p=g.step(cfg,at(104,idle=1000))
            self.assertEqual((a.mood,a.active),('sleep',601))
            g.step(cfg,at(600,quiet=True));g.flush()
            self.assertEqual(org.Growth(root).xp,g.xp)
            self.assertNotIn(playing.title,g.target.read_text('utf-8-sig'))
    def test_signal_packet(self):
        m=aurora.Aurora();self.addCleanup(m.close)
        m.update(os.getpid(),3,41,3000,5000,aurora.PALETTES['Jade'],.87)
        block=aurora.MSG.unpack_from(m.mm)
        self.assertEqual((block[0],block[1]%2,block[2],block[3],block[6],block[-1]),(b'SLA1',0,3,41,5000,87))
        aurora.ACK.pack_into(m.mm,64,b'SLR1',os.getpid(),tick_ms(),61,4,84,404,274,3)
        m.update(os.getpid(),3,42,3000,5000)
        self.assertIn('84 LEDs',m.status())
        m.update(0)
        self.assertFalse(m.mm)
    def test_validation_default_stored(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            c=library.Catalog(root)
            c.save()
            self.assertNotIn('studio',c.document())
            cfg=deepcopy(c.studio)
            cfg['life']['nickname']='Pérola'
            c.change(studio=cfg)
            c2=library.Catalog(root)
            self.assertEqual(c2.studio,cfg)
            self.assertTrue(c2.loaded and not c2.recovered)
            self.assertEqual((len(c2.cards),len(c2.studio['life']['rules'])),(140,14))
            self.assertIn('glitch',c2.cards)

class Interaction(unittest.TestCase):
    def setUp(self):
        lab=self.lab=Lab()
        self.addCleanup(lab.__exit__)
        self.a=lab.a;self.d=lab.d;self.p=lab.a.plus;self.c=lab.c
        self.p.configure()
        self.v=self.p.life;self.di=self.d.director
    def open(self,where):
        self.p.open('eventos',where);self.lab.advance(.06)
        h=self.p.hub
        self.assertFalse(h.last_error,h.last_error)
        return h.life_form
    def test_create_rule_and_all_forms(self):
        form=self.open(('editar',rr.make('manual','Teste')))
        for k in rr.LABELS:
            with self.subTest(k=k):
                form['kind'].put(k);form['fill']()
                if k in rr.APPS:form['opts']['arg'].set('teste.exe')
                if k in ('profile','leave'):form['opts']['arg'].put(self.lab.q.id)
                self.assertEqual(form['read']()['when'],k)
        form['kind'].put('signal');form['fill']()
        form['opts']['arg'].set('fim');form['scene'].put('lumi')
        form['require'].put(self.lab.q.id);form['priority'].set('80')
        form['save']();self.lab.advance()
        self.assertEqual(self.c.studio['life']['rules'][-1]['arg'],'fim')
        saved=library.Catalog(self.c.root)
        self.assertTrue(saved.loaded and not saved.recovered)
        self.assertEqual(saved.studio['life'],self.c.studio['life'])
        self.assertEqual(len(self.c.studio['life']['rules']),15)
    def test_edit_scene_options(self):
        self.p.event('eventos');self.lab.advance()
        self.assertEqual(self.p.hub.life_form['box'].size(),14)
        old=self.c.links.copy()
        form=self.open('paisagem')
        form['choice'].put('singularidade');form['automatic'].set(True);form['influence'].set(37)
        form['trigger'].put('')  # Qualquer tela cheia, inclusive sem o perfil DisplayLED.
        form['save']();self.lab.advance()
        self.assertEqual(self.v.cfg['gravity'],37)
        self.assertTrue(self.v.engine.rules)
        self.assertEqual(next(r for r in self.v.engine.rules if r['when']=='game')['scene'],'singularidade')
        self.assertEqual(old,self.c.links)
        form=self.open('spotify')
        form['style'].put('Capa');form['sync'].set(True);form['slots'][12].set(True)
        form['save']();self.lab.advance()
        self.assertEqual(self.v.cfg['style'],'Capa');self.assertTrue(self.v.cfg['sync_music'])
        self.p.open('criatura');self.lab.advance(.06)
        form=self.p.hub.life_form
        form['name'].set('Pixel');form['sync'].set(True);form['mode'].put('Noturno');form['save']()
        self.lab.advance()
        self.assertEqual(self.v.cfg['nickname'],'Pixel');self.assertTrue(self.v.cfg['sync_buddy'])
        self.assertEqual(library.Catalog(self.c.root).studio['life'],self.v.cfg)
    def test_moment_to_lcd_return_manual(self):
        base_pref=self.a.pref
        self.di.event=gg.Action(rr.presets()[3],100,110)
        self.d.usb_scene=base_pref.scene
        with patch.object(self.d,'usb_follows',return_value=True),patch.object(self.d,'native_lcd',return_value=True):
            self.d.read_selection(now=101)
            self.assertEqual(self.d.choice.card,'spotify')
            self.assertEqual(vida.panel(self.a.pref.scene),'spotify')
            self.assertEqual(self.di.to_save(self.a.pref).scene,base_pref.scene)
            self.d.read_selection(now=111)
            self.assertEqual(self.d.choice.card,'paleta')
            self.assertEqual(vida.panel(self.a.pref.scene),'paleta')
            self.di.event=gg.Action(rr.presets()[3],112,122)
            self.d.read_selection(now=113)
            self.d.select(self.c.cards['lumi'])
            self.assertIsNone(self.di.event)
            self.d.read_selection(now=114)
            self.assertEqual(self.d.manual.card,'lumi')
            self.assertEqual(self.d.choice.card,'lumi')
            self.assertEqual(vida.panel(self.di.to_save(self.a.pref).scene),'lumi')
    def test_light_session(self):
        self.v.active=True
        self.v.started=True
        self.v.player.item=playing
        with patch.object(self.a,'control',SimpleNamespace(connected=True,driver=SimpleNamespace(enabled=True),resident=True)),\
             patch.object(self.a,'src',SimpleNamespace(index=0,native=SimpleNamespace(latest=SimpleNamespace(pid=os.getpid(),age=2)))),\
             patch.object(self.v.player,'tick'),patch.object(self.v.aurora,'update') as output,\
             patch.object(self.v,'inputs'),patch.object(self.a.lcd,'active',return_value=True):
            self.v.tick(100)
            self.assertEqual(output.call_args.args[1],7)
            self.assertEqual(self.di.event.rule['scene'],'spotify')
            self.p.full=123;self.v.tick(101)
            self.assertIsNone(self.di.event);self.assertEqual(output.call_args.args,(os.getpid(),))
            self.di.hold=('spotify',-1,0);self.v.cfg=dict(self.v.cfg,sync_music=True)
            self.p.full=0;self.v.tick(104)
            self.assertIsNone(self.di.event);self.assertEqual(output.call_args.args[1],7)
            self.p.events=SimpleNamespace(locked=True,dark=False)
            try:self.v.tick(105)
            finally:self.p.events=None
        self.v.active=False
    def test_manual_background_and_restore(self):
        self.di.hold=('paleta',-1,0)
        self.v.active=True;self.v.started=True
        with patch.object(self.v.player,'tick'),patch.object(self.v,'inputs'),patch.object(self.v,'_lights'):
            self.v.tick(100)
            self.assertIsNone(self.di.event)
            self.v.engine.try_rule(rr.presets()[3],100,3)
            self.v.tick(101)
            self.assertTrue(self.di.event.demo)
            self.v.tick(104)
            self.assertIsNone(self.di.event)
            self.assertEqual(self.di.hold[0],'paleta')
        self.v.active=False
if __name__=='__main__':unittest.main()
