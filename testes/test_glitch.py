"""Confere a edição do LCD, os sete segmentos, os receptores e as prioridades sem hardware."""
import sys,unittest,time,struct,hashlib
from unittest.mock import patch
from types import SimpleNamespace as NS
from dataclasses import replace
from lab import Lab,HERE,NEW
from slstudio import glitch as g,festas,faces,media,library,vida,dials,casa_artemis,idioma,lumen_music as lm
from slguard.windows import tick_ms
import test_festas as fixture

class Picture(unittest.TestCase):
    def test_art(self):
        self.assertEqual(faces.KEYS[-1],'glitch')
        self.assertEqual(tuple(faces.KEYS[-10:-1]),tuple(festas.DAYS))
        self.assertEqual(len(faces.KEYS),len(set(faces.KEYS)))
        dial=dials.Dial('glitch')
        frames=set()
        for j in range(12*15):
            im=dial.draw(media.Values(),t=j/15)
            self.assertEqual((im.size,im.mode),((400,400),'RGB'))
            frames.add(hashlib.md5(im.tobytes()).digest())
        self.assertEqual(len(frames),180)
        for t in (0.,.31,1.20,7.81,10.94):
            self.assertEqual(g.render(t).tobytes(),g.render(12+t).tobytes())
        with patch.object(time,'monotonic',return_value=13821.27):
            self.assertEqual(dial.draw(media.Values()).tobytes(),g.render(13821.27).tobytes())
        self.assertFalse(vida.default_snapshot().expand('glitch'))
    def test_84(self):
        self.assertEqual(len(g.layout()),84)
        self.assertEqual(g.SECTIONS,(12,8,12,8,12,12,20))
        samples=[g.frame(j/40) for j in range(480)]
        self.assertEqual(len(set(samples)),480)
        self.assertTrue(all(len(p)==336 and p[3::4]==b'\xff'*84 for p in samples))
        series={b''.join(p[k:k+3] for p in samples) for k in range(0,336,4)}
        self.assertEqual(len(series),84)
        self.assertTrue(all(len(set(p[k:k+3] for p in samples))>=120 for k in range(0,336,4)))
        for p in samples:
            self.assertNotEqual(p[:48],p[80:128])
            self.assertNotEqual(p[48:80],p[128:160])
            self.assertNotEqual(p[160:208],p[208:256])
        raw=g.frame(1.2)
        self.assertEqual(g.frame(1.2,0),b'\0\0\0\xff'*84)
        self.assertEqual(g.frame(1.2,50),bytes(255 if i%4==3 else round(v/2) for i,v in enumerate(raw)))
        for flip in range(128):
            actual=g.frame(1.2,100,flip)
            start=0
            for lane,num in enumerate(g.SECTIONS):
                a=[raw[i:i+4] for i in range(start,start+4*num,4)]
                self.assertEqual(actual[start:start+4*num],b''.join(a[::-1] if flip&(1<<lane) else a))
                start+=4*num
    def test_no_readers(self):
        scene=media.Screen(face=faces.NATIVE+faces.KEYS.index('glitch'),ring=False)
        def fail():raise AssertionError('A cena não requer leitores do PC')
        renderer=media.Renderer(fail,lambda:scene,values_only=fail)
        try:
            t=time.monotonic()+1.3
            while renderer.snapshot[2]<3 and not renderer.snapshot[3] and time.monotonic()<t:time.sleep(.04)
            im,_,seq,bad=renderer.snapshot
            self.assertFalse(bad)
            self.assertGreaterEqual(seq,3)
            self.assertEqual(im.size,(400,400))
        finally:renderer.close()
    def test_ui(self):
        with Lab() as b:
            c=b.c
            self.assertIn('glitch',c.cards)
            self.assertEqual('Glitch',casa_artemis.lcd_options(c.cards).labels['glitch'])
            b.a.plus.open('galeria','@novidades')
            h=b.a.plus.hub
            b.advance(.1)
            self.assertFalse(h.last_error,h.last_error)
            st=h.gallery_state
            query,theme,kind,selection,play,editor=h.gallery_fields
            self.assertEqual(st['items'][0],'glitch')
            self.assertEqual(selection[0],'glitch')
            before=c.document()
            key=b.d.choice.card
            play.invoke()
            b.advance(.16)
            self.assertIsNotNone(st['playing'])
            self.assertEqual(b.d.choice.card,key)
            self.assertEqual(c.document(),before)
            play.invoke()
            self.assertIsNone(st['playing'])
            query.set('raposa');b.advance(.22)
            self.assertEqual(st['items'],['glitch'])
            play.invoke();b.advance(.11)
            st['choose']('horizonte');b.advance(.13)
            self.assertIsNone(st['playing'])
            self.assertEqual(c.document(),before)
            self.assertFalse(h.last_error,h.last_error)
            if '--imagem' in sys.argv:
                st['choose']('glitch');query.set('');b.advance(.22)
                play.invoke();b.advance(.9);b.snap(h.top,'Glitch/galeria')
                play.invoke()
            self.assertEqual(st['where'].get(),'active')
            st['choose']('glitch')
            st['apply'].invoke();b.advance()
            self.assertFalse(h.last_error,h.last_error)
            self.assertEqual(c.studio['rules'][b.q.id]['scene'],'glitch')
            self.assertNotIn(b.q.id,c.links)
            self.assertEqual(c.links[b.p.id].card,'paleta')
            self.assertEqual(c.base.card,'paleta')
            st['undo'].invoke();b.advance()
            self.assertEqual(c.document(),before)
class Output(unittest.TestCase):
    def setUp(self):
        fixture.Output.setUp(self)
        p=self.p
        p.life.current=replace(p.life.current,action=None)
        p.a.pref.scene=media.Screen(face=faces.NATIVE+faces.KEYS.index('glitch'),ring=False)
    def test_software_return(self):
        p=self.p;m=self.mix;t=self.t
        m.tick(p,t)
        self.assertEqual(m.active.pixels,g.frame(t))
        self.assertEqual(m.active.title,'Glitch')
        self.assertEqual(b''.join(bytes(v) for v in m.fan().pixels),b''.join(g.frame(t)[j:j+3] for j in range(0,160,4)))
        p.a.pref.scene=media.Screen()
        m.tick(p,t+.15)
        self.assertIsNone(m.festival);self.assertIsNone(m.fan())
        self.assertIsNone(m.festival_id)
        self.assertFalse(p.music.request.called)
    def test_plugin_priority(self):
        class Block(bytearray):
            def close(self):pass
        p=self.p;m=self.mix;t=self.t
        item=p.a.src.native.latest=NS(pid=214,age=0)
        p.a.src.native.status=lambda:(item,)
        buf=Block(2048);m.mm=buf;m.pid=214
        lm.ACK.pack_into(buf,512,b'LMR2',214,tick_ms(),84,65,0,1,0,0,10,102,0,0)
        m.tick(p,t)
        self.assertEqual(m.ack.count,84)
        self.assertEqual(buf[:4],b'LMU2')
        self.assertEqual(buf[128:464],g.frame(t))
        with patch.object(time,'monotonic',return_value=t+.175):m._festival_step(p)
        self.assertEqual(buf[128:464],g.frame(t+.175,100,65))
        p.life.cfg['intensity']=34
        m.tick(p,t+.25)
        self.assertEqual(buf[128:464],g.frame(t+.25,34,65))
        p.agenda.state.leds=True
        m.tick(p,t+.36)
        self.assertIsNone(m.festival)
        self.assertEqual(buf[128:464],b'\0\0\0\xff'*84)
        p.a.src.thermal=NS(effect='solid',demo=False,title='CPU',color=lambda _: (255,0,0))
        m.tick(p,t+.5)
        self.assertEqual(buf[128:464],b'\xff\0\0\xff'*84)
        p.agenda.state.leds=False;p.a.src.thermal=None
        m.tick(p,t+.65)
        self.assertEqual(buf[128:464],g.frame(t+.65,34,65))
        p.life.cfg['lights']=False
        m.tick(p,t+.83)
        self.assertFalse(m.active.flags&2)
        self.assertIsNone(m.festival_id)
        p.life.cfg['lights']=True
        p.a.lcd.active=lambda:False
        m.tick(p,t+.95)
        self.assertIsNone(m.festival)
        p.a.lcd.active=lambda:True
        p.a.pref.scene=media.Screen()
        m.tick(p,t+1.25)
        self.assertFalse(m.active.flags&2)
        self.assertIsNone(m.festival_id)
    def test_calendar_preempts(self):
        p=self.p;m=self.mix;t=self.t
        p.life.current=replace(p.life.current,action=festas.make_action(festas.XMAS,p.life.cfg['festas'][festas.XMAS],t,5,True))
        m.tick(p,t)
        self.assertEqual(m.active.title,festas.DAYS[festas.XMAS].title)
        p.life.current=replace(p.life.current,action=None)
        m.tick(p,t+5.25)
        self.assertEqual(m.active.title,'Glitch')
if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
