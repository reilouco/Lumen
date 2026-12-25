"""O painel só pode consumir um instantâneo das cores já lidas."""
from pathlib import Path
import sys,unittest
from types import SimpleNamespace as NS
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import comparacao as m
from slstudio.sync import Snapshot

class TestComparison(unittest.TestCase):
    def setUp(self):
        self.base=m.sample((38,39,40))
        colors=self.base.cards[0].pixels
        self.f=NS(data=bytes(c for p in colors for c in p),age=12)
        self.o=NS(mode=0,busy=lambda:True,stop_event=NS(is_set=lambda:False),
                  state=Snapshot('running',count=1,pixels=self.base.cards[2].pixels))
        self.a=NS(src=NS(status=lambda:(self.f,0,''),index=0),out=self.o,pref=NS(tune=m.Tune()))
    def test_isolation(self):
        for i in range(40):
            card=m.sample((i+1,)).cards
            self.assertEqual(sum(card[1].rows),1)
            self.assertTrue(any(card[1].pixels[i]))
            self.assertEqual(card[2].rows,(12,0,12,0) if i%20<12 else (0,8,0,8))
        for bad in ((0,),(),(False,),(1,41)):
            with self.assertRaises(ValueError):m.sample(bad)
    def test_last_reply_is_not_the_input(self):
        r=m.read(self.a)
        self.assertEqual([x.rows for x in r.cards],[(0,0,0,3),(0,0,0,3),(0,8,0,8)])
        self.f.age=1700
        self.assertEqual([x.rows for x in m.read(self.a).cards],[None,None,(0,8,0,8)])
        self.o.state=replace(self.o.state,alarm=True)
        self.assertIsNone(m.read(self.a).cards[2].rows)
    def test_follow_each_address_with_swaps(self):
        for i in range(8):
            for outer in range(8):
                self.a.pref.tune=m.Tune(swap=bool(i&1),flip=bool(i&2),opposite=bool(i&4),outer_xor=outer)
                r=m.read(self.a)
                self.assertEqual(r.in_cabinet(1).rows,(0,0,0,3))
                self.assertEqual(r.in_cabinet(2).rows,(0,8,0,8))
                for k in range(40):
                    for card in (0,1,2):self.assertEqual(r.logical(card,r.address(card,k)),k)
                    self.assertEqual(any(r.cards[1].pixels[r.address(1,k)]),k>=37)
                    self.assertEqual(any(r.in_cabinet(1).pixels[k]),k>=37)
    def test_move_never_clones(self):
        for i in range(40):
            fixture=m.sample((i+1,),swapped=True)
            self.assertEqual(fixture.address(1,i),(i+20)%40)
            self.assertTrue(any(fixture.cards[1].pixels[(i+20)%40]))
            self.assertEqual(sum(fixture.cards[1].rows),1)
            self.assertEqual(sum(fixture.cards[2].rows),24 if i%20<12 else 16)
    def test_recover_glass_all_wire_orders_and_unequal_sides(self):
        expected=tuple((k+1,0,0) for k in range(40))
        symmetric=expected[:20]+expected[:20]
        for inner in range(8):
            for outer in range(8):
                order=m.index_map(bool(inner&1),bool(inner&2),bool(inner&4),inner^outer)
                for source,pairs in ((expected,(12,8)),(symmetric,(0,0))):
                    payload=tuple(source[i] for i in order)
                    displayed=m.fileiras.cabinet(payload,order)
                    self.assertEqual(displayed,source)
                    self.assertEqual(m.fileiras.counts(displayed)[1],pairs)
    def test_reply_must_match_last_native_report(self):
        o=self.o
        px=self.base.cards[1].pixels
        o.mode=2
        o.native=True
        o.latest=NS(retained=True,ready=True,paused=False,scenes=0,still=True,
                    pixels=bytes(c for p in px for c in p))
        o.state=replace(o.state,pixels=px,count=0,thermal=True)
        self.assertEqual(m.read(self.a).cards[2].rows,(0,0,0,3))
        for field,v in [('ready',False),('paused',True),('pixels',bytes(120)),('scenes',3),('retained',False)]:
            saved=getattr(o.latest,field)
            setattr(o.latest,field,v)
            self.assertIsNone(m.read(self.a).cards[2].pixels)
            setattr(o.latest,field,saved)
        o.stop_event=NS(is_set=lambda:True)
        self.assertIsNone(m.read(self.a).cards[2].pixels)
if __name__=='__main__':unittest.main()
