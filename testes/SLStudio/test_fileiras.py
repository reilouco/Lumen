"""Entrada sintética, janela de teste oculta e pacotes de luz em memória. Sem USB."""
from dataclasses import replace
from pathlib import Path
import runpy, struct, sys, tempfile, time, unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import fileiras, color, wire, service, radio, artemis
from slstudio.state import State, Preferences
from slstudio.app import App
from slstudio.media import Values

class TestFileiras(unittest.TestCase):
    def test_isolation(self):
        for count in fileiras.COUNTS:
            tune=color.Tune(direct_groups=count)
            for i in range(40):
                src=bytes(i*3)+bytes([255,0,0])+bytes((39-i)*3)
                lights=radio.direct_pixels(src,tune)
                packed=wire.Effect.live(lights)
                packed.validate()
                decoded=service.old.unpack(packed.blob)
                self.assertEqual(decoded,wire.physical_bytes(fileiras.from_artemis(src,count),color.Tune()))
                self.assertEqual(tuple(j for j in range(40) if decoded[3*j]),
                                  next(g for g in fileiras.groups(count) if i in g))
    def test_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst=Path(tmp)/'test.json'
            p=Preferences(tune=color.Tune(swap=True,flip=True,opposite=True,direct_groups=8,light=True))
            p.save(dst)
            self.assertEqual(Preferences.load(dst).tune,p.tune)
            for n in (False,0,2,12,16.,41):
                with self.assertRaises(ValueError):color.Tune(direct_groups=n)
            data=b'\xff\x80\x00'+bytes(117)
            pts=radio.direct_pixels(data,p.tune)
            self.assertEqual([i for i,v in enumerate(pts) if any(v)],list(range(20,26)))
            self.assertEqual(radio.direct_pixels(data,color.Tune()),tuple(struct.iter_unpack('BBB',data)))
    @patch('slstudio.lcscreen.pending',return_value=False)
    @patch.object(service.old,'PENDING',new=ROOT/'work/SLStudio/sem-pendencia.simulado')
    def test_panel(self,pending):
        import tkinter as tk
        from slguard.windows import tick_ms
        harness=runpy.run_path(str(Path(__file__).with_name('test_ui_manual.pyw')))
        t=tk.Tk()
        t.withdraw()
        t.attributes('-alpha',0)
        t.geometry('+4000+4000')
        ui=App(t,ratio=1.,observe=False,save=False,config=Preferences())
        try:
            ui.observe.last=State((1,1,1),True,'2 fios',Values(13,49,1142,48.1,44,11),time.monotonic())
            data=(ROOT/'work/SLStudio/Fileiras/Circuito/40.rgb').read_bytes()[16800:16920]
            f=artemis.Frame(-3,2,tick_ms(),40,bytes(min(255,v*4) for v in data))
            ui.select_view(3)
            with patch.object(ui.src,'status',return_value=(f,60.,'')):
                t.deiconify()
                t.update()
                for j,n in enumerate(fileiras.COUNTS):
                    ui.row_size.current(j)
                    ui.change_rows()
                    ui.paint()
                    t.update_idletasks()
                    self.assertEqual(ui.last_lights[0],fileiras.project(f.pixels,n))
                    self.assertEqual(ui.pref.tune.direct_groups,40)
                    self.assertIn('espelhadas',ui.caption.cget('text'))
                    self.assertIn('Pares',ui.stats.cget('text'))
                ui.row_size.current(2)
                ui.change_rows()
                ui.paint()
                t.update_idletasks()
                for w in [*ui.views,ui.race,ui.caption,ui.stats]:
                    self.assertLessEqual(w.winfo_reqwidth(),w.winfo_width()+2,w['text'])
                harness['snap'](t,ROOT/'work/SLStudio/Fileiras/janela.png')
                ui.toggle_zoom();t.update_idletasks()
                self.assertFalse(ui.row_size.winfo_ismapped())
                ui.toggle_zoom()
                ui.select_view(1)
                ui.paint()
                self.assertNotEqual(ui.last_lights[0],fileiras.project(f.pixels))
            self.assertFalse(ui.out.busy() or ui.lcd.active())
        finally:
            ui.finish()
if __name__=='__main__':unittest.main()
