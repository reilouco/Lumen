"""Paleta e leitura do descritor do fabricante, sem rádio ou consulta ao serviço."""
from pathlib import Path
import json,sys,unittest
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import ambient as a,motion as m,color as c,sync as s,app,daily,profiles
R=(255,0,0)
B=(0,0,255)
G=(0,255,0)
A=(255,140,0)
T=c.Tune()

class Ambiente(unittest.TestCase):
    def test_splits(self):
        for i,banks in enumerate([c.SIDES,c.HALVES]):
            row=tuple(B if n in banks[0] else A for n in range(40))
            palette=a.ScreenPalette()
            self.assertEqual(palette.colors(a.TRAIL,row,T),(A,B,B,A))
            self.assertEqual(palette.axis,i)
            self.assertEqual(palette.colors(a.CINEMA,row,T),(B,A))
        self.assertEqual(m.palette(a.TRAIL,(a.BLACK,)*40,T),(a.BLACK,)*4)
        self.assertEqual(m.palette(a.CINEMA,(A,)*40,T),(A,A))
        self.assertEqual(m.palette(a.CINEMA,((255,255,255),)+(B,)*39,T),(B,B))

    def test_cabinet_projection(self):
        for banks in (a.CABINET_SIDES,a.CABINET_HALVES):
            self.assertEqual(sorted(banks[0]+banks[1]),list(range(84)))
        screen=a.ScreenPalette()
        # A fan só vê azul. A fita e os pentes mostram o outro lado da cena.
        nearby=(B,)*10+(A,)*10+(B,)*12+(A,)*12
        self.assertEqual(screen.choose((B,)*40,T,nearby)[1],(A,B,B,A))
        self.assertTrue(screen.wide)
        self.assertEqual(screen.choose((B,)*40,T,nearby)[0],(B,A))
        four=(G,)*10+(R,)*10+(B,)*12+(A,)*12
        self.assertEqual(set(screen.choose((B,)*40,T,four)[1]),{B,R,G,A})
        self.assertEqual(screen.choose((B,)*40,T)[0],(B,B))
        self.assertFalse(screen.wide)
        self.assertEqual(screen.choose((a.BLACK,)*40,T,(a.BLACK,)*44)[1],(a.BLACK,)*4)
        self.assertEqual(screen.choose((B,)*40,c.Tune(sampling=1),nearby)[0],(B,B))

    def test_colors_on_each_rail(self):
        commands=m.build([dict(Scope=2,Brightness=64)],a.TRAIL,(R,B,G,A))
        self.assertEqual([(x['Scope'],x['SLV3Mode'],x['Direction']) for x in commands],[(1,5,0),(0,5,1)])
        d=json.loads(Path(__file__).with_name('ambilight-nativo.json').read_bytes())
        effect=m.Animation.accepted(a.TRAIL,d)
        a.check_tracks(effect.data['frames'],commands)
        self.assertGreater(min(effect.changes),30.)
        with self.assertRaises(ValueError):a.check_tracks([((0,0,0),)*40],commands)

    def test_binding_and_label(self):
        p=profiles.Profile('x','Umbrella CORP - imported','grupo',True,(0,0))
        owner=Mock(manual=None,owner=None)
        owner.watch.state=profiles.Profiles((p,),True)
        self.assertEqual(daily.Daily.name(owner),p.name)
        gate=m.PaletteGate()
        gate.accept(a.TRAIL,(R,B,G,A),10,latency=.68)
        self.assertFalse(gate.changed(a.TRAIL,(B,A,B,A),10.05))
        self.assertTrue(gate.changed(a.TRAIL,(B,A,B,A),10.30))
        self.assertFalse(gate.changed(a.TRAIL,(R,B,G,A),30))

