import sys,time,tempfile,tkinter as tk,runpy,traceback,gc
from pathlib import Path
from dataclasses import replace
from uuid import uuid4
from origem import NEW,HERE,OUT
sys.path.insert(0,str(OUT if '--instalado' in sys.argv else NEW))
from slstudio.app import App
from slstudio import library,media,state,loops,profiles,program
tools=runpy.run_path(str(HERE/'test_ui_manual.pyw'))
class Lab:
    def __init__(self,scale=1):
        # Cada ensaio cria outro Tk. Liberar os widgets do último ensaio
        # na thread da interface antes de iniciar o compositor seguinte.
        gc.collect()
        self.tmp=tempfile.TemporaryDirectory()
        t=self.t=tk.Tk()
        t.withdraw()
        t.attributes('-alpha',0)
        t.geometry('+4200+4200')
        c=self.c=library.Catalog(Path(self.tmp.name).resolve())
        ui=self.a=App(t,ratio=scale,observe=False,config=state.Preferences(),save=False)
        self.errors=[]
        t.report_callback_exception=lambda exc,v,tb:self.errors.extend(traceback.format_exception(exc,v,tb))
        ui.warn=lambda s:self.errors.append(str(s))
        p=self.p=profiles.Profile(str(uuid4()),'DisplayLED - Fullscreen','Jogos',False,(1,1))
        q=self.q=profiles.Profile(str(uuid4()),'Umbrella','Geral',True,(2,1))
        d=self.d=ui.daily
        d.catalog=c
        c.change(base=c.choice('paleta',103),links={p.id:c.choice('paleta',106)},follow=True)
        d.watch.state=profiles.Profiles((p,q),True)
        d.read_selection(True)
        d.preview(c.cards['paleta'])
        t.deiconify()
        ui.show(1)
        self.advance()
    def advance(self,period=.06):
        end=time.monotonic()+period
        def pump():
            self.a.observe.last=state.State((1,1,1),False,'2 fios',media.Values(22,57,1260,54,67,84),time.monotonic())
            if time.monotonic()>=end:self.t.quit()
            else:self.t.after(12,pump)
        # Tal como no aplicativo, deixar o Tk processar mensagens de outras
        # threads enquanto a prévia é produzida. update() intercalado com sleep
        # deixava os finalizadores de variáveis presos fora do mainloop.
        self.t.after(0,pump)
        self.t.mainloop()
        self.t.update()
        assert not self.errors,''.join(self.errors)
    def snap(self,w,name):
        self.advance(.1)
        tools['snap'](w,HERE/(name+'.png'))
    def __enter__(self):return self
    def __exit__(self,*args):
        self.a.on_close()
        if not self.a.finished:self.a.finish()
        self.tmp.cleanup()
