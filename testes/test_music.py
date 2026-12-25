"""Música, composição, retomada do automático e auxiliar do LCD. Sem acesso a USB nem ao som do usuário."""
from lab import *
from slstudio import sound,options as op,visualizer as viz,display,faces,layers
from datetime import datetime
import unittest,struct,json,threading,subprocess
from unittest.mock import patch
from PIL import ImageChops
from mostra_musica import extract,track
class Music(unittest.TestCase):
    def test_native_boundaries(self):
        from slstudio import ink
        import ctypes as C
        from PIL import ImageStat
        from concurrent.futures import ThreadPoolExecutor
        self.assertIsNotNone(ink.entry())
        def verify(pair):
            i,style=pair
            config=dict(op.MUSIC,style=style,artemis=False)
            pulse,levels,_=viz.sample(5.,config)
            data=(pulse,levels,config)
            a=viz.frame(5.,data)
            b=viz.frame(5.,data,native=False)
            self.assertLess(max(ImageStat.Stat(ImageChops.difference(a,b)).mean),7.,style)
            block=C.create_string_buffer(ink.N+128)
            base=ink.background(viz.TEXTURES[i])
            vals=ink.Bands(*(1.,)*32)
            def emit(n=ink.N,m=32,t=12.,mode=i):
                return ink.entry()(C.byref(block,64),n,base,len(base),mode,t,1.,vals,m,0xffffff,0x331788)
            self.assertFalse(emit(n=ink.N-1))
            self.assertFalse(emit(mode=6))
            self.assertFalse(emit(m=31))
            self.assertFalse(emit(t=float('inf')))
            self.assertFalse(emit(t=float('nan')))
            self.assertEqual(block.raw,bytes(ink.N+128))
            self.assertTrue(emit())
            self.assertEqual(block.raw[:64]+block.raw[-64:],bytes(128))
            vals[12]=float('nan')
            self.assertFalse(emit())
            return a
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(verify,enumerate(op.AUDIO)))
        self.assertEqual(len(results),6)
        with patch.object(ink,'entry',return_value=None):
            sample=viz.sample(5.)
            self.assertEqual(viz.frame(5.,sample).tobytes(),viz.frame(5.,sample,native=False).tobytes())
    def test_analysis(self):
        p=subprocess.run([str(sound.HELPER),'--test'],capture_output=True,timeout=4,creationflags=media.HIDDEN,check=True)
        self.assertEqual(p.stdout.count(b'4 attacks'),3)
        data=extract(track())
        self.assertEqual(len(data),720)
        self.assertEqual([i for i,p in enumerate(data) if p[1]==1.],list(range(0,720,15)))
        for start,name in enumerate(op.AUDIO):
            cfg=dict(op.MUSIC,style=name,artemis=False)
            beat=data[start*120]
            other=data[start*120+13]
            f=lambda p:viz.frame(.5,(p[1],p[4],cfg))
            self.assertTrue(ImageChops.difference(f(beat),f(other)).getbbox(),name)
            self.assertTrue(ImageChops.difference(f(beat),viz.frame(.5,(0.,beat[4],cfg))).getbbox(),name)
            self.assertFalse(ImageChops.difference(viz.frame(1,(0.,sound.ZERO,cfg)),viz.frame(2,(0.,sound.ZERO,cfg))).getbbox())
        with self.assertRaises(ValueError):sound.unpack(b'SLM\x01')
        with self.assertRaises(ValueError):sound.unpack(b'SLM\x01\x04'+bytes(35))
    def test_gate(self):
        music=sound.Listener()
        with patch.object(music,'launch',side_effect=OSError('teste')) as launch:
            music.tick(2.4);self.assertEqual(launch.call_count,0)
            music.request(op.MUSIC,3.);music.tick(3.1)
            music.request(op.MUSIC,3.35);music.tick(3.5)
            self.assertEqual(launch.call_count,1)
            music.tick(4.5);self.assertEqual(music.until,0.)
            music.request(op.MUSIC,4.6);music.tick(4.7);self.assertEqual(launch.call_count,2)
        music.latest=(10.,.52,(.63,)*32)
        self.assertEqual(music.request(dict(op.MUSIC,sensitivity=200),10.02)[0],1.)
        self.assertEqual(music.request(op.MUSIC,10.33)[0],0.)
        music.close()
    def test_layer_and_silence(self):
        with Lab() as b:
            a=b.a;s=a.plus
            self.assertFalse(s.music.pid)
            c=b.c
            item=dict(base='musica',name='Som e dados',style='',layers=[
                op.layer(dict(kind='Dado',field='load',text='Processador',y=110)),
                op.layer(dict(kind='Batida'))])
            uid='mix_'+uuid4().hex
            c.change(studio=op.tweak(c.studio,'mix',uid,item))
            cfg=dict(op.MUSIC,style='Vinil',artemis=False)
            calls=[]
            def quiet():
                calls.append(True)
                return (0.,sound.ZERO,cfg)
            with patch.object(s,'sound',side_effect=quiet):
                s.pin(uid,600);s.plan(time.monotonic());b.advance(.36)
                self.assertEqual(a.pref.scene.layout,uid)
                self.assertEqual(b.d.choice.card,uid)
                im,stamp,first,bad=a.renderer.snapshot
                self.assertTrue(im,bad)
                self.assertFalse(a.renderer.stylist.error)
                b.advance(.45)
                self.assertTrue(calls)
                self.assertEqual(first,a.renderer.snapshot[2])
            with patch.object(s,'sound',return_value=(.85,(.6,)*32,cfg)):
                a.renderer.notify();b.advance(.28)
                self.assertFalse(a.renderer.stylist.error,a.renderer.stylist.error)
                self.assertTrue(ImageChops.difference(im,a.renderer.snapshot[0]).getbbox())
            s.event('automatic')
            self.assertEqual(b.d.choice.card,'paleta')
            self.assertFalse(s.music.pid)
    def test_native_frames(self):
        with display.Pipe(simulate=True) as pipe:
            all=[]
            for n,name in enumerate(op.AUDIO):
                cfg=dict(op.MUSIC,style=name,artemis=False)
                im=viz.frame(.56,(.96,(.72,)*32,cfg))
                count,size,*_=pipe.cache(im,True)
                self.assertEqual(count,1+n)
                self.assertTrue(1024<size<=display.MAX_JPEG)
                all.append(size)
            print('Bytes JPEG por estilo via TelaSL --simular',all)
if __name__=='__main__':unittest.main()
