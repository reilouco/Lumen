from dataclasses import replace
from pathlib import Path
import tempfile,unittest,random,subprocess,sys,io,os,time
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import media as m,display
from slstudio.color import verify
from PIL import Image,ImageStat,ImageChops

class MediaTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.dir=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)
    def test_jpeg_and_export(self):
        gen=random.Random(3017)
        rgb=Image.frombytes('RGB',(400,400),gen.randbytes(400*400*3))
        for im in [rgb,Image.new('RGB',(400,400),(201,8,2)),m.face(m.Screen(face=0),m.Values(),m.palette())]:
            jpeg=display.jpeg_test(im)
            self.assertLessEqual(len(jpeg),display.SIZE*255-112)
            with Image.open(io.BytesIO(jpeg)) as tmp:
                self.assertEqual(tmp.size,(400,400))
                ma=ImageStat.Stat(ImageChops.difference(im,tmp)).mean
                if im!=rgb:self.assertLess(max(ma),5.)
        for ext in ('.png','.jpg'):
            p=self.dir/('prévia'+ext);display.export(p,rgb)
            with Image.open(p) as result:self.assertEqual(result.size,rgb.size)
    def test_picture_padding(self):
        x=Image.new('RGBA',(400,200),(255,0,0,128))
        p=self.dir/'espaço.png'
        x.save(p)
        for fit in (0,1):
            q=m.reader(p,fit)
            try:
                im=q.next();self.assertEqual(im.size,(400,400))
                self.assertEqual(im.getpixel((200,200)),(128,0,0))
                self.assertEqual(im.getpixel((200,0)),(0,0,0) if fit else (128,0,0))
            finally:q.close()
    def test_gif_sequence(self):
        f=self.dir/'a.gif'
        colors=['red','green','blue']
        a,b,c=(Image.new('RGB',(160,160),v) for v in colors)
        a.save(f,save_all=True,append_images=[b,c],duration=[110,250,90],loop=0)
        q=m.reader(f)
        try:
            self.assertFalse(q.still)
            for i,dt in enumerate((.11,.25,.09,.11)):
                im=q.next()
                self.assertEqual(im.getpixel((200,200)),(a,b,c)[i%3].getpixel((80,80)))
                self.assertAlmostEqual(q.duration,dt)
        finally:q.close()
    def test_rotation(self):
        im=Image.new('RGB',(400,400),'red');im.putpixel((55,70),(33,99,223))
        for a,p in enumerate(((55,70),(329,55),(344,329),(70,344))):
            self.assertEqual(m.compose(im,m.Screen(angle=a,ring=False),None).getpixel(p),(33,99,223))
    def test_video(self):
        p=self.dir/'local vídeo.mp4'
        subprocess.run([m.ffmpeg(),'-y','-loglevel','error','-f','lavfi','-i','testsrc2=s=320x180:d=0.5:r=30',
                        '-c:v','libx264','-threads','2','-pix_fmt','yuv420p',str(p)],capture_output=True,check=True,creationflags=m.HIDDEN,timeout=10)
        for fit in (0,1):
            q=m.reader(p,fit)
            try:
                samples=[q.next() for _ in range(23)]
                self.assertGreater(len({t.tobytes() for t in samples}),4)
                self.assertTrue(all(i.size==(400,400) and i.mode=='RGB' for i in samples))
                if fit:self.assertEqual(samples[0].getpixel((200,0)),(0,0,0))
                self.assertLessEqual(1/q.duration,15)
            finally:q.close()
            self.assertIsNotNone(q.p.poll())
    def test_layout(self):
        from math import radians,sin,cos
        from slstudio.artemis import ORDER
        from slstudio.media import ARCS,ring,ambient,ImageDraw
        px=m.palette()
        img=Image.new('RGB',(400,400))
        ring(ImageDraw.Draw(img),px)
        for i,(inset,start,end) in enumerate(ARCS):
            a=radians((start+end)/2)
            x,y=round(200+(195-inset)*cos(a)),round(200+(195-inset)*sin(a))
            self.assertEqual(img.getpixel((x,y)),px[i])
            self.assertEqual(x<200,i<20)
            self.assertEqual(y<200,ORDER[i][2]<ORDER[i][3]/2)
        im=ambient(px)
        self.assertEqual(im.getpixel((0,0)),px[12]);self.assertEqual(im.getpixel((399,399)),px[39])
        self.assertEqual(im.getpixel((149,0)),px[0]);self.assertEqual(im.getpixel((250,399)),px[31])
        self.assertEqual(ambient(((16,44,106),)*40).getextrema(),((16,16),(44,44),(106,106)))
    def test_clip(self):
        from slstudio.clip import Clip,destination
        p=self.dir/'clipe teste.mp4'
        im=m.ambient(m.palette())
        src=Mock(snapshot=(im,time.monotonic(),1,''))
        c=Clip(src,seconds=.6);c.start(p)
        with self.assertRaises(ValueError):c.start(p)
        c.worker.join(5)
        self.assertFalse(c.busy());self.assertFalse(c.failed)
        self.assertEqual(c.progress,9)
        self.assertTrue(p.is_file())
        out=subprocess.run([m.ffmpeg(),'-hide_banner','-loglevel','error','-i',str(p),'-f','rawvideo','-pix_fmt','rgb24','-'],
                          capture_output=True,check=True,creationflags=m.HIDDEN,timeout=10)
        self.assertEqual(len(out.stdout),400*400*3*9)
        for invalid in [p,self.dir/'a.avi',r'\\share\file.mp4']:
            with self.assertRaises(ValueError):destination(invalid,'')
        second=self.dir/'b.mp4'
        with self.assertRaises(ValueError):destination(second,second)
        c.start(second)
        c.stop();c.worker.join(3.)
        self.assertFalse(second.exists())
        self.assertEqual(list(self.dir.glob('.slstudio-*')),[])
        src.snapshot=(None,time.monotonic(),2,'Erro')
        c.start(second);c.worker.join(3.)
        self.assertTrue(c.failed);self.assertFalse(second.exists())
        self.assertEqual(list(self.dir.glob('.slstudio-*')),[])
    def test_bad_path(self):
        for v in ('https://example.invalid/a.mp4',r'\\files\clip.png','',self.dir):
            with self.assertRaises((ValueError,OSError)):m.validate_file(v)
    def test_usb_contract(self):
        seq=0
        with display.Pipe() as cli:
            for i in range(72):
                c=m.Screen(face=i%5,angle=i%4,ring=bool(i%2))
                pic=m.compose(m.face(c,m.Values(44,59,1057,56.9),m.palette()),c,m.palette())
                seq,n,a,b=cli.push(pic)
                self.assertEqual(seq,i+1)
                self.assertEqual(a+b,0)
                self.assertTrue(800<n<=101888)
            with self.assertRaises(ValueError):cli.push(Image.new('RGB',(400,401)))
    def test_fails_closed(self):
        out=Mock();out.mode=0;out.state.thermal=False
        with patch.object(display,'read_report',return_value=Mock(checked=False)),patch.object(display,'inventory',side_effect=AssertionError):
            with self.assertRaises(ValueError):display.ready(out)
        with patch.object(display,'read_report',return_value=Mock(checked=True)),patch.object(display,'check_idle',side_effect=ValueError),patch.object(display,'inventory',side_effect=AssertionError):
            out.state.alarm=False
            with self.assertRaises(ValueError):display.ready(out)
    def test_screen_with_validated_header_and_no_wireless_interface(self):
        from slguard.board import save_report
        from slstudio.sync import Snapshot
        from slstudio.state import State
        motor=Mock(mode=0,state=Snapshot())
        report=self.dir/'placa.json'
        with patch.object(display,'REGISTER',report),patch.object(display,'check_idle') as idle, \
             patch.object(display,'present_devices',return_value=dict(tx=0,rx=0,lcd=1)) as ports, \
             patch.object(display,'inventory',return_value=(1,True)) as inv, \
             patch.object(display,'Pipe',side_effect=AssertionError('Não abrir nenhum USB')):
            for complete in (False,True):
                if complete:save_report(report)
                with self.assertRaises(ValueError):display.ready(motor)
                idle.assert_not_called()
            save_report(report,[1900,1430,1890,1903,50.])
            display.ready(motor)
            idle.assert_called_once()
            inv.assert_called_once()
            for n in (0,2):
                ports.return_value=dict(tx=0,rx=0,lcd=n)
                with self.assertRaises(ValueError):display.ready(motor)
            ports.return_value=dict(tx=0,rx=0,lcd=1)
            inv.return_value=(1,False)
            with self.assertRaises(ValueError):display.ready(motor)
            self.assertTrue(State(devices=(0,0,1),board='4+2 validado').board_only)
            for state in [State(),State(board='4+2 pendente'),State(board='Verificar cabo'),
                          State(devices=(1,1,1),board='4+2 validado'),State(devices=(1,0,1),board='4+2 validado')]:
                self.assertFalse(state.board_only)
    def test_render_updates(self):
        conf=m.Screen(face=0)
        r=m.Renderer(lambda:(m.palette(),m.Values(33,50,1234,56.1)),lambda:conf)
        try:
            for face in range(len(m.FACES)):
                conf=replace(conf,face=face)
                current=r.snapshot[2]
                r.notify(True)
                end=time.monotonic()+2.
                while time.monotonic()<end and r.snapshot[2]<=current:time.sleep(.02)
                self.assertGreater(r.snapshot[2],current,r.snapshot[-1])
                self.assertEqual(r.snapshot[0].size,(400,400))
        finally:r.close()
        self.assertFalse(r.worker.is_alive())
