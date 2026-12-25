from pathlib import Path
import sys
T=Path(__file__).resolve().parent
sys.path.insert(0,str(T.parent))
from tela_menu import setup, Lab, tk, ps, patch, desktop,hub,idioma
from slstudio import vata_cenas as sc,vata_memoria as m,vata_mapa as km
from amostra import sample
state=sample()
def prepare(b,lang='pt'):
    s=setup(b,lang)
    c=b.c
    cfg=sc.fresh(state.grid);cfg['enabled']=True
    cfg['macros']['Exemplo']={'group':'Ações','count':3,'mode':'count','interval':100,'steps':[['down','LCtrl'],['down','A'],['pause',150],['up','A'],['up','LCtrl']]}
    cfg['actions']['']={'F13':'Exemplo'}
    c.change(studio=dict(c.studio,keyboard=cfg,lumen=ps.with_collection(c.studio['lumen'])))
    b.d.read_selection(True);s.configure()
    assert not s.enabled and s.keyboard.task is None
    k=s.keyboard;k.attached=True;k.art_ready=True;k.status='USB ativo';k.title='Branco suave';k.why='Uso normal'
    k.snapshot=state;k.latest=sc.rendered(cfg['scenes'][k.title],0)
    return s
if __name__=='__main__':
    args=sys.argv[1:]
    names=[x for x in args if x in hub.PAGES] or [a for a in hub.PAGES if a.startswith('tecla')]
    for lang in (['pt','en','fr'] if 'todo' in args else ['pt']):
        with Lab() as b,patch.object(desktop,'startup',return_value=True):
            s=prepare(b,lang)
            folder=T/'telas'/lang;folder.mkdir(parents=True,exist_ok=True)
            for name in names:
                key={'teclas_luz':'Jogo','teclas_macros':'Exemplo'}.get(name)
                s.open(name,key);h=s.hub
                if 'small' in args:h.top.geometry('1108x692+4100+4100')
                b.advance(.12)
                if h.last_error or s.notes:print(name,h.last_error,s.notes,flush=True)
                def scan(w):
                    if not w.winfo_ismapped():return
                    width=w.winfo_width()
                    if isinstance(w,(tk.Button,tk.Checkbutton,tk.Label)) and w.winfo_reqwidth()>width+6 and width>1:
                        if w.cget('text'):overflow.append((w.cget('text')[:24],w.winfo_reqwidth()-width))
                    for n in w.winfo_children():scan(n)
                overflow=[];scan(h.top)
                print(lang,name,h.surface.winfo_reqheight()-h.canvas_area.winfo_height(),overflow[:4],flush=True)
                if 'snap' in args:b.snap(h.top,str(folder/name))
                assert not h.last_error and not s.notes
            assert not b.errors and not s.keyboard.task
