"""Teste offline de orientação, cores, paridade com o XML e isolamento da atualização."""
from __future__ import annotations
from pathlib import Path
import contextlib, itertools, json, sqlite3, sys, tempfile, unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/'outputs')]
from slstudio import geometry as g, preview, color as c, sync, state, wire, routing
import vertical as v
import artemis_install as a

class Layout(unittest.TestCase):
    def test_artemis_xml(self):
        xml=ET.parse(HERE/'Plugin'/'SL40.xml').getroot()
        self.assertEqual((float(xml.findtext('Width')),float(xml.findtext('Height'))),(172,239))
        leds=xml.findall('Leds/Led')
        self.assertEqual(len(leds),40)
        for i,(tag,rect) in enumerate(zip(leds,g.RECTS,strict=True)):
            self.assertEqual(tag.get('Id'),'Fan'+str(i+1))
            for field,value in zip(('X','Y','Width','Height'),rect):
                self.assertAlmostEqual(float(tag.findtext(field)),value,places=5)
        for i,(x,y,w,h) in enumerate(g.RECTS):
            self.assertGreaterEqual(min(x,y),0)
            self.assertLessEqual(x+w,g.WIDTH)
            self.assertLessEqual(y+h,g.HEIGHT)
            for x1,y1,w1,h1 in g.RECTS[i+1:]:
                self.assertTrue(x+w<=x1 or x1+w1<=x or y+h<=y1 or y1+h1<=y)
    def test_height_and_tracks(self):
        self.assertEqual([len(x) for x in g.TRACKS],[12,8,12,8])
        for track in g.TRACKS:
            xy=[g.CENTERS[i] for i in track]
            self.assertEqual(xy[0][1],9.5)
            self.assertEqual(xy[-1][1],229.5)
            self.assertTrue(all(b[1]>a[1] for a,b in itertools.pairwise(xy)))
            if len(track)==12:
                self.assertEqual([p[1] for p in xy],[9.5+j*20 for j in range(12)])
                self.assertTrue(abs(xy[0][0]-86)<abs(xy[1][0]-86)<abs(xy[2][0]-86))
            else:self.assertEqual(len({p[0] for p in xy}),1)
        for i in range(20):
            x,y=g.CENTERS[i]
            self.assertEqual(g.CENTERS[i+20],(g.WIDTH-x,y))
    def test_preview_hit_and_channels(self):
        indices,_,opacity=preview.stencils()
        for i,(x,y) in enumerate(g.DOTS):
            self.assertEqual(preview.nearest(x,y),i)
            self.assertEqual(indices.getpixel((round(x),round(y))),i+1)
            self.assertGreaterEqual(opacity.getpixel((round(x),round(y))),240)
            for a,b in itertools.pairwise(preview.SEGMENTS[i]):
                self.assertEqual(preview.nearest((a[0]+b[0])/2,(a[1]+b[1])/2),i)
        self.assertIsNone(preview.nearest(200,200))
        self.assertIsNone(preview.nearest(200,20))
        self.assertEqual(len(set(wire.physical(sync.palette()))),40)
    def test_vertical_sampling(self):
        red,blue=(180,20,0),(10,22,187)
        vertical=tuple(red if y<60 else blue for x,y in g.POINTS)
        horizontal=tuple(red if x<60 else blue for x,y in g.POINTS)
        self.assertEqual(c.Tune(sampling=1).pair(horizontal),(red,blue))
        self.assertEqual(c.Tune(sampling=2).pair(vertical),(red,blue))
        for sample,opt in [(1,horizontal),(2,vertical)]:
            for swap,flip in itertools.product((True,False),repeat=2):
                t=c.Tune(sampling=sample,swap=swap,flip=flip)
                change=swap if sample==1 else flip
                self.assertEqual(t.pair(t.map(opt)),(blue,red) if change else (red,blue))
        target=c.Tune(opposite=True).map(vertical)
        self.assertEqual(target[:20],vertical[:20])
        self.assertTrue(all(a!=b for a,b in zip(target[20:],vertical[20:])))
        self.assertEqual(c.Tune().map(sync.palette()),sync.palette())
    def test_partial_lconnect_blocks_direct_and_lcd(self):
        for sv in itertools.product(('ativo','parado','ausente','transição'),repeat=2):
            with patch.object(state,'service_state',side_effect=sv):
                actual=state.service_status()
            expected=True if sv==('ativo','ativo') else False if set(sv)<={'ausente','parado'} else None
            self.assertIs(actual,expected)
            for dev in ((0,0,1),(1,1,1)):
                hw=state.State(dev,actual,'4+2 validado',updated=7.1)
                route=routing.route(hw,7.2)
                self.assertEqual(route.lcd,expected is False)
                self.assertEqual(route.lights,dev[0]==1 and expected is False)

class Update(unittest.TestCase):
    def setUp(self):
        self.q=q=self.enterContext(contextlib.closing(sqlite3.connect(':memory:')))
        q.executescript("""
        CREATE TABLE Devices(Id TEXT PRIMARY KEY, X REAL, Y REAL, Rotation REAL, Scale REAL, IsEnabled INTEGER, LayoutType TEXT, DeviceProvider TEXT, Extra BLOB);
        CREATE TABLE ProfileContainers(Id TEXT PRIMARY KEY, Profile TEXT, ProfileConfiguration TEXT);
        CREATE TABLE Plugins(PluginGuid TEXT, IsEnabled INTEGER);
        CREATE TABLE OtherData(content TEXT);
        INSERT INTO OtherData VALUES('não alterar');
        """)
        for dev,coords in {**v.REFERENCE,a.DEVICE:(*v.OLD,0)}.items():
            q.execute("INSERT INTO Devices VALUES(?,?,?,?,1,1,'Default',?,?)",
                      (dev,*coords,a.GUID if dev==a.DEVICE else 'ORGB',b'\x11\x00\x99'))
        q.execute("INSERT INTO Plugins VALUES(?,1)",(a.GUID,))
        lights=[dict(DeviceIdentifier=d,LedName=n) for d,n in sorted(v.SELECTED)]
        profile=dict(Name='DisplayLED - Fullscreen',Id=a.PROFILE,Layers=[dict(Id=k,Leds=lights) for k in a.TARGETS])
        q.execute("INSERT INTO ProfileContainers VALUES('A',?,'opções')",(json.dumps(profile),))
        q.commit()
    def test_roundtrip(self):
        before=v.fingerprint(self.q)
        self.assertEqual(v.move(self.q,v.OLD,a.SL_POS),before)
        self.assertEqual(v.inspect(self.q),a.SL_POS)
        self.assertEqual(v.move(self.q,a.SL_POS,v.OLD),before)
        self.assertEqual(v.inspect(self.q),v.OLD)
    def test_edited_memory_or_device_is_preserved(self):
        for id in (a.DEVICE,v.LEFT,v.RIGHT,v.STRIP):
            self.q.execute("UPDATE Devices SET X=X+3 WHERE Id=?",(id,))
            self.q.commit()
            before=self.q.execute('select * from Devices').fetchall()
            with self.assertRaises(RuntimeError):v.move(self.q,v.OLD,a.SL_POS)
            self.assertEqual(before,self.q.execute('select * from Devices').fetchall())
            self.q.execute('UPDATE Devices SET X=? WHERE Id=?',((v.OLD if id==a.DEVICE else v.REFERENCE[id])[0],id))
            self.q.commit()
    def test_no_collateral_change(self):
        self.q.executescript("CREATE TRIGGER affect AFTER UPDATE ON Devices BEGIN UPDATE OtherData SET content='x'; END;")
        with self.assertRaises(RuntimeError):v.move(self.q,v.OLD,a.SL_POS)
        self.assertEqual(v.inspect(self.q),v.OLD)
        self.assertEqual(self.q.execute('SELECT * FROM OtherData').fetchone()[0],'não alterar')
    def test_failed_swap(self):
        with self.assertRaises(PermissionError):
            v.move(self.q,v.OLD,a.SL_POS,lambda:(_ for _ in ()).throw(PermissionError()))
        self.assertEqual(v.inspect(self.q),v.OLD)
    def test_failed_commit(self):
        reverted=[]
        self.q.executescript("""PRAGMA foreign_keys=ON;
          CREATE TABLE Parent(id INTEGER PRIMARY KEY);
          CREATE TABLE Dep(id INTEGER REFERENCES Parent(id) DEFERRABLE INITIALLY DEFERRED);""")
        def swap():
            self.q.execute("INSERT INTO Dep VALUES(9)")
        with self.assertRaises(sqlite3.IntegrityError):
            v.move(self.q,v.OLD,a.SL_POS,swap,lambda:reverted.append(True))
        self.assertEqual(reverted,[True])
        self.assertEqual(v.inspect(self.q),v.OLD)

