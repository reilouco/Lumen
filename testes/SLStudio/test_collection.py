"""Coleção real em pasta temporária e perfis artificiais. Nenhuma saída de hardware."""
from contextlib import closing
from pathlib import Path
import tempfile,sys,unittest,time,json
from uuid import uuid4
from unittest.mock import patch
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import library as l,profiles as p,media,motion,color,desktop
from slstudio.sync import palette

class Collection(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.c=l.Catalog(self.home/'Colecao')
    def test_batch(self):
        one=self.home/'luar.png'
        two=self.home/'céu.gif'
        corrupt=self.home/'incompleto.gif'
        corrupt.write_bytes(b'GIF89')
        im=Image.new('RGB',(160,300),'red')
        im.save(one)
        im.save(two,save_all=True,duration=[400,500],loop=0,append_images=[Image.new('RGB',(160,300),'blue')])
        src=two.read_bytes()
        files=l.Importer(self.c.root)
        files.start([two,one,one,corrupt,media.DEMO],'Noite',1,1,())
        files.thread.join(28)
        self.assertFalse(files.busy())
        cards=[files.queue.get_nowait() for _ in range(3)]
        self.assertEqual([x.kind for x in cards],['gif','image','video'])
        summary=files.queue.get_nowait()
        self.assertEqual(summary[:2],(3,1))
        self.assertEqual(len(summary[2]),1)
        for card in cards:self.c.add(card)
        self.assertEqual([self.c.still_media(str(card.path(self.c.root))) for card in cards],[False,True,False])
        self.assertFalse(self.c.still_media(str(self.home/cards[1].path(self.c.root).name)))
        self.assertEqual(len(l.Catalog(self.c.root).cards),len(l.BUILTIN)+3)
        self.assertEqual(self.c.themes(),sorted({'Noite'}|{row.theme for row in l.BUILTIN},key=str.casefold))
        with closing(media.Movie(cards[0].checked(self.c.root),0)) as movie:
            samples=[movie.next().getpixel((200,200)) for i in range(19)]
            self.assertGreater(samples[0][0],240)
            self.assertGreater(samples[9][2],240)
            self.assertGreater(samples[17][0],240)
        key=cards[0].id
        self.c.rename(key,'Sol','Dia')
        self.assertEqual(l.Catalog(self.c.root).cards[key].theme,'Dia')
        self.c.remove(key)
        self.assertEqual(two.read_bytes(),src)
        self.assertFalse(cards[0].path(self.c.root).exists())
        self.assertFalse(l.Catalog(self.c.root).cards.get(key))
    def test_switch(self):
        pid1,pid2=str(uuid4()),str(uuid4())
        c=self.c
        c.bind(pid2,c.choice('cpu',5))
        c.bind(pid1,c.choice('orbita',3))
        c.change(resume_leds=True,resume_lcd=True)
        c=l.Catalog(c.root)
        self.assertTrue(c.resume_lcd and c.resume_leds)
        first=p.Profile(pid1,'A','Apps',True,(1,1))
        second=p.Profile(pid2,'A','Geral',True,(2,1))
        state=p.Profiles((first,second),True)
        self.assertEqual(c.resolve(state),(first,c.choice('orbita')))
        c.bind(pid1,None)
        self.assertEqual(c.resolve(state),(second,c.choice('cpu',5)))
        sw=p.Switch()
        self.assertFalse(sw.accept('id1',0))
        self.assertFalse(sw.accept('id2',.1))
        self.assertTrue(sw.accept('id2',.81))
        self.assertFalse(sw.accept('id2',.88))
        self.assertFalse(sw.accept(None,2.0))
        self.assertFalse(sw.accept('id2',3.1))
        self.assertFalse(sw.accept('id2',4.2))
    def test_invalid_fails_closed(self):
        self.c.save()
        self.c.path.write_text('{','utf-8')
        c=l.Catalog(self.c.root)
        self.assertFalse(c.loaded or c.resume_lcd or c.resume_leds)
        with self.assertRaises(ValueError):c.save()
        self.assertEqual(c.path.read_text(),'{')
        self.assertRaises(ValueError,self.c.choice,'unknown')
        self.assertRaises(ValueError,self.c.choice,'cpu',0)
    def test_palette(self):
        px=((255,255,255),)*40
        colors=motion.palette(5,px,color.Tune())
        self.assertNotEqual(*colors)
        gate=motion.PaletteGate()
        self.assertTrue(gate.changed(5,colors,0))
        gate.accept(5,colors,0)
        self.assertFalse(gate.changed(5,colors,50))
        change=motion.palette(5,palette(),color.Tune())
        self.assertFalse(gate.changed(5,change,1))
        self.assertTrue(gate.changed(5,change,3))
        self.assertRaises(ValueError,motion.build,[],2,colors)
    def test_two_band_real_sequence(self):
        for mode,sub in ((5,34),(6,68)):
            file=next((ROOT/'work/effects-test').glob(f'palette-{mode}-3-*.led'))
            data=file.read_bytes()
            rows=[tuple(tuple(r[i:i+3]) for i in range(0,120,3))
                  for r in (data[i:i+120] for i in range(0,len(data),120))]
            with patch.dict(motion.old.metadata.__globals__,expand=lambda _:rows):
                anim=motion.Animation.accepted(mode,dict(effect_index=1,interval=33,
                    total_sub_frame=sub,sub_interval=48))
            self.assertEqual(len(anim.indexes),sub)
            self.assertEqual(anim.rates,(1600/33,1600/48))
            self.assertGreaterEqual(min(anim.changes),30.)
            for i,expected in enumerate(rows):
                self.assertEqual(anim.frame(anim.data['start']+(i+.001)/anim.fps),expected)
            if mode==5:
                self.assertAlmostEqual(anim.changes[0],1600*48/(33*50))
                self.assertAlmostEqual(anim.changes[1],1600*32/(48*34))
    def test_no_invented_steps(self):
        rows=[((x,0,0),)*40 for x in range(5)]
        with patch.dict(motion.old.metadata.__globals__,expand=lambda _:rows):
            anim=motion.Animation.accepted(5,dict(effect_index=1,interval=33,
                total_sub_frame=3,sub_interval=48))
        self.assertFalse(anim.indexes)
        for i,row in enumerate(rows):
            self.assertEqual(anim.frame(anim.data['start']+(i+.01)/anim.fps),row)
    def test_startup(self):
        with patch.object(desktop,'installed',return_value='preservar'):
            self.assertRaises(ValueError,desktop.startup,True)
            self.assertRaises(ValueError,desktop.startup,False)
        self.assertIn('--bandeja',desktop.command())
        self.assertIn('SL Studio.pyw"',desktop.command())
if __name__=='__main__':unittest.main()
