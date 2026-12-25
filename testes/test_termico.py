"""Ensaios determinísticos, sem USB, sem carga térmica, sem perfis reais."""
import time,unittest,copy,json
from types import SimpleNamespace as NS
from unittest.mock import patch
from dataclasses import replace
from lab import Lab
from slstudio import termico as th,termico_art as art,media,sync,lumen_music as lm,library,options,display
from PIL import Image,ImageChops

CFG=dict(th.DEFAULTS,enabled=True)

class Regras(unittest.TestCase):
    def setUp(self):
        self.w=th.Watch()
    def test_quatro_modos(self):
        for mode,expect in [('cpu',('cpu',)),('gpu',('gpu',)),('any',('cpu','gpu')),('both',('cpu','gpu'))]:
            cfg=dict(CFG,source=mode,cpu=83,gpu=71)
            self.assertIsNone(self.w.sample(cfg,0,83,71))
            self.assertIsNone(self.w.sample(cfg,2.999,83,71))
            alert=self.w.sample(cfg,3.,83,71)
            self.assertEqual(tuple(k for k,_,_ in alert.rows),expect)
            self.assertFalse(alert.demo)
    def test_picos_independentes(self):
        for t,x,y in [(0,80,40),(2.99,85,40),(3,79.8,81),(5.9,69,82)]:
            self.assertIsNone(self.w.sample(CFG,t,x,y))
        scene=self.w.sample(CFG,6,82,89)
        self.assertEqual(scene.rows,(('gpu',89,80),))
        self.assertEqual(self.w.sample(CFG,9,83,85).start,6)
        self.assertEqual(len(self.w.current.rows),2)
        self.assertFalse(self.w.sample(CFG,10,75,82).cooling)
        self.assertEqual(self.w.sample(CFG,13,75,81).rows,(('gpu',81,80),))
        self.assertTrue(self.w.sample(CFG,14,43,76).cooling)
        self.assertIsNotNone(self.w.sample(CFG,16.9,43,75))
        self.assertIsNotNone(self.w.sample(CFG,17,43,76.1))
        self.assertIsNotNone(self.w.sample(CFG,18,43,75))
        self.assertIsNone(self.w.sample(CFG,21,43,76))
    def test_simultaneidade(self):
        cfg=dict(CFG,source='both')
        for t,x,y in [(0,82,40),(3,82,60),(4,80,82),(5,79,80),(7,79,81),(8,82,81),(10.9,81,81)]:
            self.assertIsNone(self.w.sample(cfg,t,x,y))
        self.assertEqual(len(self.w.sample(cfg,11.,81,81).rows),2)
        self.assertTrue(self.w.sample(cfg,12.,75,83).cooling)
        self.assertIsNone(self.w.sample(cfg,15.,75,82))
    def test_perda_de_leitura_e_suspensao(self):
        for bad in [None,True,0,'82',float('nan'),float('inf'),-9,255]:
            self.assertIsNone(th.valid(bad))
        for t,x in [(0,83),(1,None),(3,84),(6.1,83)]:
            self.assertIsNone(self.w.sample(CFG,t,x,None))
        self.assertTrue(self.w.sample(CFG,9.1,83,None))
        self.assertIsNone(self.w.sample(CFG,10,None,None).rows[0][1])
        self.assertIsNone(self.w.sample(CFG,12,None,None))
        self.assertIsNone(self.w.sample(CFG,13,85,None))
        self.assertTrue(self.w.sample(CFG,16,85,None))
        self.assertIsNone(self.w.sample(th.DEFAULTS,16.25,85,None))
    def test_carga_nao_e_temperatura(self):
        calls=[]
        data=media.Values(temp=55,gpu_temp=36,load=95,gpu_load=100,cpu_mode='uso',gpu_mode='uso')
        a=NS(input_values=lambda **kwargs: calls.append(kwargs) or data)
        for t in (1,1.04,1.13,1.26,3,4):
            self.assertIsNone(self.w.tick(a,CFG,t))
        self.assertEqual(len(calls),4)
        self.assertEqual(calls[-1],dict(panel=0,fields=('cpu','gpu')))
        self.w.tick(a,dict(CFG,source='cpu'),5)
        self.assertEqual(calls[-1]['fields'],('cpu',))
        self.w.tick(a,th.DEFAULTS,6)
        self.assertEqual(len(calls),5)
        self.assertEqual(self.w.values,dict(cpu=None,gpu=None))
    def test_demo_nao_altera_sensores(self):
        data=media.Values(temp=83,gpu_temp=40)
        a=NS(input_values=lambda **kw:data)
        self.w.tick(a,CFG,0.)
        self.assertTrue(self.w.start_demo(CFG,1))
        self.assertTrue(self.w.tick(a,CFG,2).demo)
        self.assertFalse(self.w.tick(a,CFG,3).demo)
        self.assertFalse(self.w.start_demo(CFG,3.1))
        self.assertEqual(self.w.current.rows,(('cpu',83.,80),))
        self.w.tick(a,th.DEFAULTS,5)
        self.assertTrue(self.w.start_demo(th.DEFAULTS,6))
        self.assertTrue(self.w.tick(a,th.DEFAULTS,11.9).demo)
        self.assertIsNone(self.w.tick(a,th.DEFAULTS,12))
    def test_validacao_e_legado(self):
        self.assertNotIn('thermal',options.general({},{}))
        self.assertEqual(options.general(dict(thermal=CFG),{})['thermal'],CFG)
        for bad in [dict(cpu=False),dict(gpu=600),dict(color='#000000'),dict(delay=-1),dict(cool=0),
                    dict(effect='blink'),dict(level=120),dict(period=4),dict(wake=1),dict(qualquer=True)]:
            with self.assertRaises(ValueError):th.validate(bad)

class LuzETela(unittest.TestCase):
    def test_intensidade_e_84_pontos(self):
        for effect,low in [('strong',51),('soft',166),('solid',255)]:
            a=th.example(dict(CFG,effect=effect),0.)
            for t,r in [(0.,255),(.8,low),(1.6,255)]:
                plan=lm.thermal_plan(a,t)
                self.assertEqual(plan.flags,10)
                self.assertEqual(plan.pixels,bytes([r,0,0,255])*84)
                source=NS(thermal=a,lights_out=True)
                with patch.object(sync.time,'monotonic',return_value=t):
                    self.assertEqual(sync.Sources.status(source)[0].data,bytes([r,0,0])*40)
        self.assertEqual(th.example(dict(CFG,level=50,color='#42fa02'),0.).color(0.),(33,125,1))
    def test_lcd(self):
        a=th.example(CFG,0.)
        start=art.draw(a,0.)
        low=art.draw(a,.8)
        self.assertEqual(start.size,(400,400))
        self.assertEqual(start.mode,'RGB')
        diff=ImageChops.difference(start,low)
        self.assertIsNotNone(diff.getbbox())
        self.assertIsNone(diff.crop((83,83,317,317)).getbbox())
        self.assertEqual(art.draw(a,0.,1).tobytes(),start.transpose(Image.Transpose.ROTATE_270).tobytes())
        for rows in [(('cpu',None,80),),(('gpu',113,105),),(('cpu',100,95),('gpu',119,100))]:
            self.assertEqual(art.draw(th.scene(CFG,rows,0.),.1).size,(400,400))
    def test_recuperacao_do_render(self):
        current=media.Screen(4,file='ausente.mp4',ring=False)
        r=media.Renderer(lambda:(None,media.Values()),lambda:current,paused=True)
        def until(test):
            end=time.monotonic()+1.3
            while time.monotonic()<end:
                if test():return
                time.sleep(.007)
            self.fail(str(r.snapshot[3]))
        try:
            r.pause(False)
            until(lambda:r.snapshot[3])
            r.thermal=th.example(dict(CFG,effect='solid'),time.monotonic())
            r.dynamic=True;r.notify(restart=True)
            until(lambda:r.snapshot[0] is not None)
            self.assertEqual(r.snapshot[0].tobytes(),art.draw(r.thermal,0.).tobytes())
            current=media.Screen(0,ring=False)
            r.notify()
            until(lambda:r.snapshot[0] is not None)
            seq=r.snapshot[2]
            r.thermal=None;r.dynamic=False;r.notify(restart=True)
            until(lambda:r.snapshot[0] is not None and r.snapshot[2]>seq)
        finally:r.close()
    def test_prioridade_e_retorno_mix(self):
        m=lm.Mix()
        src=NS(thermal=th.example(CFG,time.monotonic()),native=NS(status=lambda:(NS(pid=9876,age=10),60,'')))
        callbacks={}
        def after(delay,proc,p):
            callbacks[1]=(delay,proc,p)
            return 1
        p=NS(enabled=True,a=NS(src=src,root=NS(after=after,after_cancel=lambda i:callbacks.pop(i)),exit_after=False),
             agenda=NS(state=NS(leds=True)))
        m.mm=bytearray(2048);m.pid=9876
        m.tick(p,time.monotonic())
        self.assertEqual(m.active.flags,10)
        self.assertEqual(len(callbacks),1)
        n=m.seq
        src.thermal=replace(src.thermal,start=time.monotonic()-.8)
        m._pulse(p)
        self.assertGreater(m.seq,n)
        src.thermal=None
        m.tick(p,time.monotonic())
        self.assertEqual(m.active,lm.BLACKOUT)
        self.assertFalse(callbacks)
        m.mm=None;m.close()

class Tela(unittest.TestCase):
    def test_janela_e_persistencia(self):
        with Lab() as b:
            a=b.a;s=a.plus;s.open('termico')
            b.advance(.1)
            h=s.hub
            self.assertFalse(h.last_error)
            form=h.thermal_form
            before=copy.deepcopy(b.c.document())
            before.setdefault('studio',copy.deepcopy(b.c.studio))
            form['inputs']['enabled'].set(True)
            form['save']()
            doc=b.c.document()
            self.assertEqual(doc['studio']['general']['thermal'],CFG)
            self.assertEqual(library.Catalog(b.c.root).studio['general']['thermal'],CFG)
            doc['studio']['general'].pop('thermal')
            self.assertEqual(doc,before)
            form['inputs']['source'].put('gpu')
            form['inputs']['gpu'].set('78')
            form['inputs']['period'].put(24)
            form['inputs']['color'].set('#ff4400')
            form['inputs']['wake'].set(False)
            form['save']()
            b.advance(.09)
            self.assertFalse(h.last_error)
            form['demo']()
            b.advance(.12)
            self.assertIs(a.src.thermal,s.heat.current)
            self.assertIs(a.renderer.thermal,s.heat.current)
            self.assertEqual(a.src.thermal.rows,(('gpu',84,78),))
            self.assertTrue(a.renderer.dynamic)
            self.assertFalse(a.src.optics)
            s.open('eventos')
            b.advance(.11)
            self.assertIsNone(a.src.thermal)
            self.assertIsNone(a.renderer.thermal)
            self.assertFalse(h.last_error)
            self.assertEqual(b.c.studio['general']['thermal'],dict(CFG,gpu=78,source='gpu',period=24,wake=False,color='#ff4400'))
    def test_repouso_e_troca_de_cena(self):
        with Lab() as b:
            s=b.a.plus;a=b.a
            saved=copy.deepcopy(b.c.document())
            t=time.monotonic()
            with patch.object(s,'update_rest',return_value=NS(leds=True,lcd=True)):
                s.heat.start_demo(dict(CFG,wake=False),t);s.plan(t)
                self.assertIsNone(a.src.thermal)
                self.assertIsNone(a.renderer.thermal)
                self.assertEqual(a.lcd.sleep_mode,'Apagar LCD')
                s.heat.start_demo(CFG,t);s.plan(t)
                self.assertTrue(a.src.thermal)
                self.assertTrue(a.renderer.thermal)
                self.assertEqual(a.lcd.sleep_mode,'')
                s.heat.select(t+6);s.plan(t+6)
                self.assertIsNone(a.src.thermal)
                self.assertIsNone(a.renderer.thermal)
                self.assertEqual(a.lcd.sleep_mode,'Apagar LCD')
            s.plan(t+6)
            self.assertEqual(a.lcd.sleep_mode,'')
            self.assertEqual(b.c.document(),saved)
