"""Ensaios locais de economia. Sem alterar serviços, janelas, luz ou LCD."""
from contextlib import closing
from pathlib import Path
from unittest.mock import patch,Mock
from urllib.parse import urlsplit
import json,sys,tempfile,time,unittest,threading
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import artemis as a,readers,profiles,media,sync,motion,color,preview,geometry

class Clocked(unittest.TestCase):
    def test_pull_and_close(self):
        calls=[]
        connected=threading.Event()
        class View:
            def __init__(self,pid):pass
            def snapshot(self,previous=None):
                i=len(calls)
                calls.append(i)
                connected.set()
                return a.Frame(42,120*i,i*1000+1,0,bytes(120))
            def close(self):calls.append('fim')
        with patch.object(a,'View',View),patch.object(a,'pids',return_value=[42]) as scan:
            with closing(a.Stream().start()) as s:
                self.assertTrue(connected.wait(1))
                # O produtor está conectado, mas não há consumidor por ora.
                self.assertFalse(s.stop.wait(.07))
                self.assertEqual(calls,[0])
                self.assertEqual(s.status()[1],60)
                self.assertEqual(s.status()[1],60)
                self.assertEqual(len(calls),3)
            self.assertEqual(calls[-1],'fim')
            self.assertFalse(s.thread.is_alive())
            self.assertEqual(scan.call_count,1)
    def test_rollover(self):
        s=a.Stream()
        s._record(a.Frame(42,2**32-60,1,0,bytes(120)))
        s._record(a.Frame(42,60,1001,0,bytes(120)))
        self.assertEqual(s.fps,60.)
        s._record(a.Frame(42,180,8501,0,bytes(120)))
        self.assertEqual(s.fps,0.)
        s._failed(ValueError('pausa'))
        self.assertEqual(s.status(),(None,0.,'pausa'))
        self.assertFalse(s.discover.is_set())
        s.close()
    def test_select_does_not_repeat_calibration_or_keep_stale_data(self):
        tune=Mock(wraps=color.Tune())
        frame=Mock(age=0,pixels=sync.palette(),data=sync.fbytes(sync.palette()))
        source=Mock()
        source.status.return_value=(frame,60.,'')
        s=sync.Selector(source,lambda:(tune,0))
        first=s.read()
        for i in range(120):
            frame.seq=i*2
            self.assertIs(s.read(),first)
        tune.map.assert_called_once()
        frame.age=1600
        with self.assertRaises(ValueError):s.read()
        frame.age=1
        frame.pixels=frame.pixels[::-1]
        frame.data=sync.fbytes(frame.pixels)
        self.assertNotEqual(first,s.read())
        tune=color.Tune(flip=True)
        self.assertEqual(s.read()[0],tune.map(frame.pixels))
    def test_lut_matches_calibrated_rgb(self):
        table=color.Tune(93,100,92,77,1.71,True,True,True)
        idx=color.index_map(True,True,True)
        for k in range(0,256,40):
            pixels=tuple(((k+i)%256,(k+i+11)%256,(k+i+53)%256) for i in range(40))
            expected=tuple(tuple(round(255*(v/255.)**1.71*f*93/10000.) for v,f in zip(pixels[i],(100,92,77))) for i in idx)
            self.assertEqual(table.map(pixels),expected)
    def test_full_effect_or_backoff(self):
        anim=motion.Animation(5,dict(n=50,rate=1600/33,subperiod=48),tuple(range(34)))
        g=motion.PaletteGate()
        red=((255,0,0),)*2;blue=((0,0,255),)*2
        g.accept(5,red,1.,anim,.426)
        self.assertAlmostEqual(g.window,1.03125)
        self.assertFalse(g.changed(5,red,20.))
        self.assertFalse(g.changed(5,blue,2.))
        self.assertTrue(g.changed(5,blue,2.04))
        g.accept(5,blue,3.,anim,2.)
        self.assertFalse(g.changed(5,red,5.))
        self.assertTrue(g.changed(5,red,5.41))
        self.assertTrue(g.changed(6,red,3.01))
        self.assertFalse(g.changed(5,((0,0,250),)*2,6.))
        self.assertTrue(g.changed(5,((0,0,250),)*2,6.7))
        self.assertFalse(g.changed(5,blue,7.))
        self.assertIsNone(g.pending)
    def test_no_glow_recompute_and_lcd_reuse(self):
        px=sync.palette()
        lcd=Image.new('RGB',(400,400),'red')
        for side in (316,385,481,597):
            view=preview.Surface(side)
            pic=view.draw(px,None,lcd,False)
            self.assertEqual(pic.size,(side,side))
            self.assertEqual(pic.getpixel((side//2,side//2)),(255,0,0))
            prev=view.thumb
            with patch.object(preview.ImageFilter,'GaussianBlur',side_effect=AssertionError):
                second=view.draw(px[::-1],None,lcd,False)
            self.assertIs(view.thumb,prev)
            self.assertNotEqual(pic.tobytes(),second.tobytes())
            for i,(x,y) in enumerate(geometry.DOTS):
                actual=pic.getpixel((round(x*side/400),round(y*side/400)))
                self.assertLessEqual(max(abs(v-w) for v,w in zip(px[i],actual)),5)
            view.release()
            self.assertIsNone(view.frame)
            self.assertIsNone(view.thumb)
    def test_still_reader_closed_without_replay(self):
        movie=Mock()
        movie.next.return_value=Image.new('RGB',(400,400),'red')
        scene=media.Screen(4,'foto.mp4',ring=False)
        with patch.object(media,'reader',return_value=movie) as read:
            with closing(media.Renderer(lambda:(None,media.Values()),lambda:scene,
                                       paused=True,still_media=lambda _:True)) as r:
                self.assertFalse(r.stop.wait(.04))
                read.assert_not_called()
                r.pause(False)
                limit=time.monotonic()+2.
                while r.snapshot[0] is None and time.monotonic()<limit:time.sleep(.01)
                stamp=r.snapshot[2]
                self.assertTrue(stamp)
                self.assertEqual(r.snapshot[0].getpixel((180,180)),(255,0,0))
                r.notify()
                self.assertFalse(r.stop.wait(.05))
                self.assertEqual(r.snapshot[2],stamp)
                self.assertIsNone(r.running)
            movie.close.assert_called_once()
            movie.next.assert_called_once()

class OutputBudget(unittest.TestCase):
    def simulate(self,pattern):
        from contextlib import nullcontext
        class Timer:
            now=0.
            def monotonic(self):return self.now
            def is_set(self):return self.now>=10.
            def wait(self,n):
                self.now+=n
                return self.is_set()
        timer=Timer()
        sent=[]
        reports=[]
        tune=Mock(wraps=color.Tune())
        def read():
            rgb=pattern(timer.now)
            return Mock(age=2,data=bytes(rgb)*40,pixels=(rgb,)*40),60.,''
        class Session:
            active=False
            count=0
            last_index=None
            base=[dict(Brightness=48,Scope=2)]
            rtt=.426
            def __init__(self,fan):pass
            def guard(self):pass
            def commit(self,cmds):
                sent.append((timer.now,cmds))
                self.active=True
                self.count+=1
                timer.now+=self.rtt
                return motion.Animation(5,dict(n=50,first=(cmds[0],)*40,rate=1600/33,subperiod=48,outer_main=False),tuple(range(34)))
            def restore(self):self.active=False
        fan=Mock()
        fan.validate_route.return_value=dict(Speeds=[1100],IsSyncMbLight=False,effect_index=1)
        with patch.multiple(sync,old=Mock(Session=Session,EFFECTS={5:['Rastro']}),exclusive=nullcontext,
                                    singleton=lambda *args:nullcontext(),check_services=Mock(),time=timer,LightingOnlyFan=lambda:fan),\
             patch.object(motion,'build',lambda _base,mode,cols:cols),patch.object(motion.Animation,'accepted',lambda mode,a:a):
            sync.service_output(Mock(status=read),lambda:(tune,0),lambda **kwargs:reports.append(kwargs),timer,style=lambda:5)
        return sent,tune.map.call_count,[r['rate'] for r in reports if 'count' in r]
    def test_motion_uses_latest_not_a_queue(self):
        def pattern(t):return ((235,37,5),(12,57,255),(3,245,34))[int(t*4)%3]
        sent,_,rates=self.simulate(pattern)
        self.assertGreaterEqual(len(sent),4)
        self.assertLessEqual(len(sent),7)
        for t,colors in sent:self.assertEqual(colors[0],pattern(t))
        self.assertEqual(rates[0],0)
        for i in range(1,len(sent)):
            delta=sent[i][0]-sent[i-1][0]
            self.assertGreaterEqual(delta,.426+1.03125-1e-6)
            self.assertAlmostEqual(rates[i],1/delta)
    def test_static_sends_once(self):
        sent,mapped,rates=self.simulate(lambda now:(255,255,255))
        self.assertEqual(len(sent),1)
        self.assertEqual(mapped,1)
        self.assertEqual(rates,[0.])

class Local(unittest.TestCase):
    def setup_conn(self,raw):
        driver=self.enterContext(patch.object(readers.http.client,'HTTPConnection'))
        conn=driver.return_value
        conn.getresponse.return_value.status=200
        conn.getresponse.return_value.read.return_value=raw
        return driver,conn
    def test_profiles_only_parse_changes(self):
        sample={'Category':{'Name':'Teste','Order':0},'Id':'7c04900b-85ed-49a4-bba5-58942cc466ff',
                'IsActive':True,'Name':'Neve','Order':0}
        driver,c=self.setup_conn(json.dumps([sample]).encode())
        file=Mock()
        file.open.return_value=stream=unittest.mock.MagicMock()
        stream.__enter__.return_value.read.return_value=b'http://localhost:9696/'
        with patch.object(profiles,'PORT_FILE',file),closing(profiles.ProfileReader()) as reader:
            first=reader.read()
            self.assertIs(first,reader.read())
            self.assertTrue(first[0].active)
            c.getresponse.return_value.read.return_value=json.dumps([dict(sample,IsActive=False)]).encode()
            self.assertFalse(reader.read()[0].active)
            driver.assert_called_once()
            stream.__enter__.return_value.read.return_value=b'http://example.org:10'
            with self.assertRaises(ValueError):reader.read()
            self.assertEqual(c.request.call_count,3)
        c.close.assert_called_once()
    def test_no_changes_on_read_socket(self):
        driver,c=self.setup_conn(b'false')
        with closing(readers.Loopback()) as io:
            for task in ('FanLightingSetting','SetSensor','SetVideo','FanRPMSetting','SetMotherboardRPMSync'):
                with self.assertRaises(ValueError):io.fan(dict(action=task),'x')
                with self.assertRaises(ValueError):io.fan(dict(action='Device',devicePath='x',type=task),'x')
            with self.assertRaises(ValueError):io.fan(dict(action='Device',devicePath='y',type='FanGroupStatus'),'x')
            driver.assert_not_called()
            for _ in range(5):self.assertIs(io.fan(dict(action='GetMotherboardRPMSync'),'x'),False)
            driver.assert_called_once()
            self.assertEqual(c.request.call_count,5)
            self.assertEqual(c.request.call_args.args[2],b'{}')
    def test_only_one_reconnect(self):
        driver,c=self.setup_conn(b'[]')
        url=urlsplit('http://127.0.0.1:9696')
        with closing(readers.Loopback()) as io:
            self.assertEqual(io.profiles(url),b'[]')
            c.request.side_effect=ConnectionResetError()
            with self.assertRaises(ConnectionResetError):io.profiles(url)
            self.assertEqual(c.request.call_count,3)
            self.assertEqual(driver.call_count,2)
            self.assertIsNone(io.conn)

if __name__=='__main__':unittest.main()
