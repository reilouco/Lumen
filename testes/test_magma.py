from lab import *
from slstudio import luna,coreografia as cg,organismo,amostras,rituais as rr,vida,gatilhos,presets as ps,solo,options as op
from slstudio.dials import Dial
from unittest.mock import patch
from PIL import ImageChops
from hashlib import sha256
import unittest,zipfile,json

class Chibi(unittest.TestCase):
    def test_cells(self):
        images=set()
        for pose in range(3,len(cg.POSES)):
            for skin in luna.NAMES[:-1]:
                picture=luna.sprite(skin,pose,100)
                self.assertEqual(max(picture.size),100)
                self.assertGreater(min(picture.size),52)
                alpha=picture.getchannel('A').histogram()
                self.assertGreater(sum(alpha[:5]),picture.width*picture.height*.13)
                self.assertGreater(sum(alpha[200:]),picture.width*picture.height*.31)
                images.add(sha256(picture.tobytes()).digest())
        self.assertEqual(len(images),120)
    def test_cometa(self):
        for skin in luna.NAMES[:-1]:
            with self.subTest(skin=skin):
                alpha=luna.sprite(skin,cg.FLY,192).getchannel('A')
                w,h=alpha.size
                for x in (0,w-4):
                    for y in (0,h-4):
                        self.assertEqual(alpha.crop((x,y,x+4,y+4)).getextrema(),(0,0))
                hist=alpha.histogram()
                self.assertGreater(hist[0],w*h*.32)
                self.assertGreater(sum(hist[225:]),w*h*.40)
    def test_movements(self):
        poses={}
        for mood in organismo.MOODS:
            seq=[cg.move(mood,i/12,.55) for i in range(144)]
            poses[mood]={a.pose for a in seq}
            self.assertGreater(len(set((a.x,a.y) for a in seq)),16,mood)
            self.assertTrue(all(0<s.x<400 and 0<s.y<318 for s in seq))
        self.assertTrue(poses['music'].isdisjoint(poses['prize']))
        self.assertTrue(poses['sky'].isdisjoint(poses['calm']))
        self.assertEqual(len(poses['music']),3)
        self.assertIn(cg.CUP,poses['prize'])
        self.assertIn(cg.LENS,poses['calm'])
        self.assertIn(cg.FLY,poses['sky'])
    def test_every_skin(self):
        cfg=rr.fresh()
        seen=set()
        for skin in luna.NAMES:
            d=Dial('lumi');cfg['skin']=skin
            for index,mood in enumerate(cg.DEMO):
                with self.subTest(skin=skin,mood=mood):
                    t=index*10.
                    data=amostras.values(cfg,t,mood)
                    # Uma falha de sprite não pode ficar oculta pela skin de segurança.
                    with patch.object(__import__('slstudio.vivaz',fromlist=['lumi']),'classic',
                          wraps=__import__('slstudio.vivaz',fromlist=['classic']).classic) as classic:
                        first=d.draw(data,amostras.pixels(0),t=t)
                        other=d.draw(data,amostras.pixels(0),t=t+.64)
                        self.assertEqual(classic.call_count,2 if skin=='Clássica' else 0)
                    self.assertIsNotNone(ImageChops.difference(first,other).getbbox())
                    self.assertEqual(first.size,(400,400))
                    seen.add(sha256(first.tobytes()).digest())
        self.assertEqual(len(seen),len(organismo.MOODS)*len(luna.NAMES))
    def test_demo_mood_and_return(self):
        with Lab() as b:
            p=b.a.plus;p.open('luna');b.advance(.08)
            h=p.hub;form=h.luna_form
            self.assertIn('all',dict(form['mood'].items))
            form['mood'].put('sky')
            form['reset']()
            before=b.c.document()
            with patch.object(p.life,'demo') as demo:
                form['demo']()
                r,s=demo.call_args.args
                self.assertEqual((r['effect'],r['arg'],s),('Sem efeito','sky',7))
            initial=organismo.Buddy(mood='warm')
            act=gatilhos.Action(r,100,107,True)
            self.assertEqual(vida.shown_buddy(initial,act).mood,'sky')
            self.assertEqual(vida.shown_buddy(initial,None),initial)
            self.assertEqual(before,b.c.document())
class Magma(unittest.TestCase):
    def test_light(self):
        p=ps.magma()
        self.assertEqual(ps.get('Magma',ps.fresh()['book']['Magma']),p)
        self.assertEqual(ps.fresh()['pin'],'')
        frames=[solo.effect(84,p.mask,p.colors,p.effect,t*p.speed*.01,p.intensity) for t in range(9)]
        self.assertEqual(len(set(frames)),9)
        for k in range(84):
            points={tuple(f[3*k:3*k+3]) for f in frames}
            self.assertTrue(all(r>g>b for r,g,b in points))
            self.assertGreater(len(points),4)
    def test_artemis(self):
        with zipfile.ZipFile(NEW/'Magma.zip') as archive:
            c=json.loads(archive.read('configuration.json'));p=json.loads(archive.read('profile.json'))
        self.assertTrue(c['IsSuspended'])
        self.assertEqual(c['ProfileId'],p['Id'])
        l=p['Layers'][0]
        self.assertEqual(c['Name'],'Magma')
        self.assertEqual(len(l['Leds']),84)
        self.assertEqual(len({(v['DeviceIdentifier'],v['LedName']) for v in l['Leds']}),84)
        self.assertEqual(l['LayerBrush'],ps.magma().documents()[1]['Layers'][0]['LayerBrush'])
if __name__=='__main__':unittest.main()
