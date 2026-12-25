"""Exercita a janela de teste oculta. Nenhuma saída de hardware."""
from pathlib import Path
import runpy,sys,tkinter as tk,time,json,tempfile
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
h=runpy.run_path(str(Path(__file__).with_name('test_ui_manual.pyw')))
from slstudio.app import App
from slstudio.state import State,Preferences
from slguard.xpert import Xpert
from slstudio import library,media,profiles,lcscreen
from slstudio.profiles import Profile,Profiles
from dataclasses import replace
from uuid import uuid4

def run(ratio):
    t=tk.Tk()
    t.withdraw()
    t.attributes('-alpha',0)
    t.geometry('+4000+4000')
    app=App(t,ratio=ratio,observe=False,save=False,config=Preferences())
    try:
        with tempfile.TemporaryDirectory() as temp,patch.object(lcscreen,'pending',return_value=False):
            d=app.daily
            d.catalog=library.Catalog(Path(temp).resolve())
            d.watch.state=Profiles(tuple(Profile(str(uuid4()),name,'Meus temas',i==0,(1,i))
                for i,name in enumerate(('All White','DisplayLED - Fullscreen','Alerta de temperatura','Noel','Umbrella CORP - imported','Borealis','Spotify','Lava Lamp'))),True)
            d.catalog.bind(d.watch.state.items[0].id,library.Choice('cpu',5))
            d.catalog.bind(d.watch.state.items[1].id,library.Choice('orbita',3))
            app.observe.last=State((1,1,1),True,'2 fios',media.Values(13,49,1142,48.1,44,11),time.monotonic())
            d.read_selection(True)
            t.deiconify()
            t.update()
            for page in [0,1,2,3]:
                if page!=3:d.library(page)
                else:
                    d.page.hide()
                    app.observe.last=replace(app.observe.last,xpert=Xpert('ativo',kind='máximo salvo'))
                    app.show(3)
                    assert len(app.power_graph.find_withtag('asus'))==2
                    assert '100%' in app.compare_info.cget('text')
                for _ in range(3):t.update();time.sleep(.09)
                t.update()
                bad=[]
                for b in h['walk'](t):
                    if isinstance(b,(tk.Label,tk.Button,tk.Checkbutton)) and b['text']:
                        if b.winfo_reqwidth()>b.winfo_width()+2 or b.winfo_reqheight()>b.winfo_height()+2:
                            bad.append((str(b['text'])[:38],b.winfo_width(),b.winfo_reqwidth(),b.winfo_height(),b.winfo_reqheight()))
                print(ratio,page,bad[:10],flush=True)
                if ratio==1.:h['snap'](t,ROOT/f'work/SLStudio/biblioteca-{page}.png')
                assert not bad,bad
            app.compare_xpert(Xpert('parado',kind='máximo salvo'))
            assert not app.power_graph.find_withtag('asus')
            app.show(0)
            d.library(0)
            shelf=d.page
            shelf.pick(3)
            key=shelf.selected
            assert key=='rpm'
            before=shelf.metrics['rpm'][2]
            app.observe.last=replace(app.observe.last,vals=replace(app.observe.last.vals,rpm=1450),updated=time.monotonic())
            shelf.metric_due=0
            shelf.update_metrics()
            assert shelf.metrics['rpm'][2]!=before
            shelf.link_card()
            shelf.select_rule(3)
            assert list(d.catalog.cards)[shelf.scene.current()]==key
            shelf.bind()
            assert d.catalog.links[d.watch.state.items[2].id].card==key
            shelf.select_rule(1)
            assert list(d.catalog.cards)[shelf.scene.current()]=='cpu'
            with patch.object(app.control,'installed',True):
                shelf.update_screen()
                t.update_idletasks()
                assert shelf.direct_mode.winfo_manager()=='place' and not shelf.mode.winfo_manager()
                assert shelf.direct_mode['text'].startswith('40 LEDs')
                assert shelf.description.winfo_reqheight()<=shelf.description.winfo_height()+2
                shelf.mode.current(0)
                shelf.bind()
                assert d.catalog.links[d.watch.state.items[0].id].mode==5
            shelf.select_rule(1)
            assert shelf.mode.winfo_manager()=='place' and not shelf.direct_mode.winfo_manager()
            d.manual=library.Choice('rpm',3)
            d.apply_choice(d.manual)
            shelf.update_screen()
            t.update()
            assert shelf.rejoin.winfo_ismapped()
            shelf.rejoin.invoke()
            shelf.update_screen()
            t.update()
            assert d.manual is None and d.choice.card=='cpu' and not shelf.rejoin.winfo_ismapped()
            t.bind('<Unmap>',d.unmap,add='+')
            d.tray.ready=True
            t.iconify()
            t.update()
            assert t.state()=='withdrawn',t.state()
            d.restore()
            t.update()
            assert t.state()=='normal'
            d.tray.ready=False
            assert not app.out.busy() and not d.live.busy() and not app.lcd.active()
    finally:app.finish()
if __name__=='__main__':
    for r in [float(x) for x in sys.argv[1:]] or [1.,.82,1.25,1.55]:run(r)
