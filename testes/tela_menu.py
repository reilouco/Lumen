from lab import *
from slstudio import presets as ps,idioma,hub,festas
from slstudio import desktop
from unittest.mock import patch
V=HERE/'Menu010'
from PIL import Image
def setup(b,lang='pt'):
    cc=b.c
    led=cc.studio['lumen']
    new=ps.magma()
    q=b.q;p=b.p
    lf=cc.studio['life']
    days={k:dict(festas.default(k),on=True) for k in (festas.NEWYEAR,festas.XMAS)}
    cc.change(studio=dict(cc.studio,lumen=dict(led,book={new.name:ps.as_dict(new)}),general=dict(cc.studio['general'],language=lang),
               lists={'Horizonte':dict(items=[['polar',44],['glitch',7]],remember=True,shuffle=False)},
               life=dict(lf,nickname='Eclipse',festas=days)),
               links={p.id:cc.choice('paleta'),q.id:cc.choice('umbra')})
    b.d.watch.state=profiles.Profiles((p,q)+tuple(profiles.Profile(str(uuid4()),name,group,False,(3,i)) for i,(name,group) in enumerate((
        ('Magma','Lumen'),('Aurora','Lumen'),('Barras musicais','Lumen'),('Viagem espacial','Jogos'),('Cores por LED','Lumen'),
        ('All White','Geral'),('Cidade de neon','Geral'),('Noite','Geral'),('Luar','Geral'),('Perfil de testes com um nome bastante extenso','Jogos')))),True)
    b.d.read_selection(True)
    b.a.plus.configure()
    return b.a.plus
def run():
    lang=next((x for x in sys.argv if x in ('pt','en','fr')),'pt')
    with Lab() as b,patch.object(desktop,'startup',return_value=True):
        s=setup(b,lang)
        seq=['hoje','galeria','leds','perfis','criar','festas','eventos','repouso','sistema','ajustes','musica','spotify']
        if 'full' in sys.argv:seq=list(hub.PAGES)+['multi','lista','destino','auto','extras']
        elif 'only' in sys.argv:seq=sys.argv[sys.argv.index('only')+1:]
        for code in seq:
            k,key={'festas':('festas',festas.NEWYEAR),'galeria':('galeria','glitch'),'multi':('galeria',('@varios','glitch')),
                   'lista':('galeria',':Horizonte'),'destino':('galeria',('destino',b.p.id,'paleta')),'auto':('perfis','@auto'),'extras':('perfis','@extras'),
                   'quiet':('galeria','@repouso'),'alista':('listas','Horizonte'),'som':('galeria','musica'),'lume':('galeria','lumi'),
                   'meus':('leds','Magma'),'luz':('leds','@new'),'base':('galeria','cpu')}.get(code,(code,None))
            s.open(k,key)
            h=s.hub
            small='small' in sys.argv
            if small:h.top.geometry('1108x692+4100+4100')
            b.advance(.13)
            if h.last_error or s.notes:print(code,h.last_error,s.notes,flush=True)
            assert not h.last_error and not s.notes
            def scan(w):
                if not w.winfo_ismapped():return
                width=w.winfo_width()
                if isinstance(w,(tk.Button,tk.Checkbutton,tk.Label)) and w.winfo_reqwidth()>width+6 and width>1:
                    if w.cget('text'):overflow.append((w.cget('text')[:24],w.winfo_reqwidth()-width))
                for n in w.winfo_children():scan(n)
            overflow=[];scan(h.top)
            if code in ('galeria','multi','base','lista','som','lume'):print('Apply position', h.gallery_state['apply'].winfo_rooty()-h.canvas_area.winfo_rooty()+h.gallery_state['apply'].winfo_height()-h.canvas_area.winfo_height())
            print(code,h.surface.winfo_reqheight()-h.canvas_area.winfo_height(),overflow[:4],flush=True)
            if 'nosnap' not in sys.argv:
                fn=(V/('small' if small else 'views')/lang)
                fn.mkdir(parents=True,exist_ok=True)
                b.snap(h.top,str(fn/code))
if __name__=='__main__':run()
