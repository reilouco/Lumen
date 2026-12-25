"""Ajustes geométricos em memória. A janela não usa a configuração pessoal."""
import sys, time, unittest, tempfile, runpy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from itertools import product
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'outputs'))
from slstudio import orientation as o, color, rgbstream, geometry, wire, service, sync
from slstudio.state import State,Preferences


def picklist():
    return [p for p in product(range(4),repeat=4)
            if p[0]//2!=p[1]//2 and p[2]//2!=p[3]//2]


class Orientation(unittest.TestCase):
    def test_existing_defaults(self):
        for swap,flip,opposite in product((False,True),repeat=3):
            old=tuple(20*int((sign==1)!=swap)+(0 if inner else 12)+
                (n-p-1 if flip != (opposite and sign==1) else p) for sign,inner,p,n in geometry.ORDER)
            self.assertEqual(color.index_map(swap,flip,opposite),old)
        for bad in (True,8,2.,-1,None):
            with self.assertRaises(ValueError):color.Tune(outer_xor=bad)
        for invalid in [(0,1,2,3),(1,3,2,2),(4,1,3,2),(None,2,1,3)]:
            with self.assertRaises(ValueError):o.correction(color.Tune(),invalid)

    def test_all_physical_and_previous_combinations(self):
        # Simular a posição física sem usar o cálculo de correção.
        pixels=tuple((i,3*i,4*i) for i in range(40))
        source=bytes(v for rgb in pixels for v in rgb)
        tracks=geometry.TRACKS
        physical=[]
        for config in picklist():
            path=[None]*40
            for i,choice in enumerate(config):
                addr=tracks[(choice//2)*2+i//2]
                for dst,j in zip(tracks[(i%2)*2+i//2],addr[::-1] if choice%2 else addr):
                    path[dst]=j
            physical.append(path)
        self.assertEqual(len(set(map(tuple,physical))),64)
        for main,ext in product(range(8),repeat=2):
            s,f,p=o.flags(main)
            old=color.Tune(swap=s,flip=f,opposite=p,outer_xor=main^ext)
            before=old.map(pixels)
            for path in physical:
                seen=tuple(before[n] for n in path)
                choices=[o.ENDS[i//2].index(seen[n][0]) for i,n in enumerate((0,20,12,32))]
                corrected=o.correction(old,choices)
                output=corrected.map(pixels)
                self.assertEqual(tuple(output[i] for i in path),pixels)
                self.assertEqual(rgbstream.mapped(source,corrected),bytes(c for p in wire.physical(output) for c in p))

    def test_nucleo_steady_gradient_only(self):
        from types import SimpleNamespace as NS
        from slstudio.native_link import Report
        cfg=Preferences(source=3,mode=1)
        px=wire.physical(cfg.tune.map(geometry.palette()))
        raw=bytes(c for rgb in px for c in rgb)
        latest=Report(3,12,0,0,900,4100,1220,165,65,1,1,309,15,40,raw)
        state=sync.Snapshot(phase='running',count=1,pixels=px,thermal=True)
        out=NS(state=state,mode=2,native=True,enabled=True,verb='servico',
               busy=lambda:True,stop_event=NS(is_set=lambda:False),latest=latest)
        ctl=NS(connected=True,mode='servico',driver=out)
        hw=State((1,1,1),False,'2 fios',updated=time.monotonic())
        a=NS(observe=NS(last=hw),pref=cfg,control=ctl,out=out,src=NS(index=3))
        with patch('slstudio.native_link.tick_ms',return_value=1000):
            self.assertEqual(o.situation(a,cfg.tune),'')
            for invalid in [None,replace(latest,when=0),replace(latest,phase=1),
                            replace(latest,flags=4),replace(latest,flags=6),replace(latest,pixels=bytes(120)),
                            replace(latest,scenes=2),replace(latest,frames=8,flags=4)]:
                with patch.object(out,'latest',invalid):self.assertTrue(o.situation(a,cfg.tune))
            for obj,key,test in [(out,'enabled',False),(out,'verb','testar'),(ctl,'connected',False),
                                (ctl,'driver',None),(ctl,'mode','testar'),(a.observe,'last',replace(hw,services=True)),
                                (out,'state',replace(state,alarm=True)),(out,'state',replace(state,interrupted=True))]:
                with patch.object(obj,key,test):self.assertTrue(o.situation(a,cfg.tune))
            self.assertEqual(o.situation(a,cfg.tune),'')

    def test_save_reload(self):
        p=Preferences(tune=color.Tune(outer_xor=5,swap=True,direct_groups=16))
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'prefs.json'
            p.save(path)
            self.assertEqual(Preferences.load(path),p)

    @patch('slstudio.lcscreen.pending',return_value=False)
    @patch.object(service.old,'PENDING',new=HERE/'sem-pendencia.simulado')
    @patch.object(sync.Stream,'start',lambda self:self)
    @patch.object(sync.Stream,'close',lambda self:None)
    @patch.object(sync.Stream,'status',lambda self:(None,0.,''))
    def test_preview_and_confirm_only(self,unused):
        import tkinter as tk
        from slstudio.app import App
        snap=runpy.run_path(str(HERE/'test_ui_manual.pyw'))['snap']
        for scale in (.85,1.,1.25,1.5):
            root=tk.Tk()
            root.withdraw()
            root.attributes('-alpha',0)
            root.geometry('+4000+4000')
            a=App(root,ratio=scale,observe=False,save=False,config=Preferences())
            try:
                a.observe.last=State((1,1,1),True,'2 fios',updated=time.monotonic())
                a.show(2)
                root.deiconify()
                root.update()
                a.orientation_button.invoke()
                panel=a.orientation_panel
                root.update()
                if scale==1.:
                    snap(root,HERE/'Fileiras'/'orientacao.png')
                for i,x in enumerate((0,2,1,2)):panel.pick(i,x)
                self.assertEqual(panel.use['state'],'disabled')
                orig=a.pref
                panel.apply()
                self.assertEqual(a.pref,orig)
                self.assertFalse(a.out.busy() or a.lcd.active())
                for w in [*sum(panel.buttons,[]),panel.status,panel.use,panel.info]:
                    root.update_idletasks()
                    self.assertLessEqual(w.winfo_reqwidth(),w.winfo_width()+2,w['text'])
                    self.assertLessEqual(w.winfo_reqheight(),w.winfo_height()+2,w['text'])
                panel.clear()
                a.show(0)
                self.assertIsNone(a.orientation_panel)
                a.observe.last=State((1,1,1),False,'4+2 validado',updated=time.monotonic())
                a.origin.current(3)
                a.change_source()
                a.show(2)
                a.orient()
                panel=a.orientation_panel
                for i,x in enumerate((0,2,1,2)):panel.pick(i,x)
                self.assertEqual(panel.use['state'],'disabled')
                expected=wire.physical(a.pref.tune.map(geometry.palette()))
                fake=sync.Snapshot(phase='running',count=1,direct_key='f'*64,pixels=expected)
                with patch.object(a.out,'busy',return_value=True),patch.object(a.out,'mode',1),patch.object(a.out,'state',fake):
                    panel.refresh()
                    self.assertEqual(panel.use['state'],'normal')
                    a.out.state=replace(fake,pixels=None)
                    panel.apply()
                    self.assertEqual(a.pref.source,3)
                    a.out.state=replace(fake,count=2)
                    panel.refresh()
                    panel.use.invoke()
                self.assertEqual(a.pref.source,0)
                self.assertEqual(a.pref.tune.outer_xor,6)
                self.assertIsNone(a.orientation_panel)
                a.reset_colors()
                self.assertEqual(a.pref.tune,color.Tune())
            finally:a.finish()


if __name__=='__main__':unittest.main()
