from telas import state,Lab,prepare,sc,m,km,T
from amostra import GRID
from slstudio import vata,vata_arquivo as files,vata_eventos as ev,vata_macro as motion,vata_sync as sync,lumen_music,festas,presets
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace as NS
from io import BytesIO
from copy import deepcopy
import threading,math,time,json,zipfile,sys
def rejects(op):
    try:op()
    except ValueError:return
    raise AssertionError('esperava rejeição')
def colors(root):
    cfg=sc.validate(sc.fresh(state.grid));assert state.grid==GRID
    book=cfg['scenes']
    assert sc.rendered(book['Jogo'],3)==state.grid
    assert sc.rendered(book['Branco suave'],3)==bytes([38])*312
    assert sc.rendered(book['Artemis'],2,art=state.grid)==state.grid
    assert len({k.slot for k in km.KEYS})==len({k.led for k in km.KEYS})==104
    for i,k in enumerate(km.KEYS):
        sample=bytes(3*i)+bytes([51,34,17])+bytes((103-i)*3)
        translated=km.expand(sample)
        assert translated[k.slot*3:k.slot*3+3]==bytes([51,34,17]) and sum(translated)==102
        assert km.unpack(km.expand(sample,True,state.colors))==sample
    color=('#fefefe','#ffff22','#105510')
    eq=sc.Equalizer()
    vals=[.1+.8*math.sin(i)**2 for i in range(32)]
    levels,kick=eq.step(45,(44.9,.45,vals),book['Spotify'])
    assert len(levels)==22 and max(levels)>.5 and 0<kick<=1
    for mode in sc.MODES:
        for flip in (False,True):
            d=sc.checked(sc.scene(mode,reverse=flip,palette='album',grid=state.grid.hex()))
            a=sc.rendered(d,48.2,levels=levels,kick=kick,album=color,art=state.grid)
            if mode=='device':assert a is None;continue
            assert len(a)==312 and type(a) is bytes,mode
            if mode in sc.DYNAMIC:
                b=sc.rendered(d,49.05,levels=[0.]*22,kick=0.,album=color)
                assert a!=b,mode
    for key in festas.DAYS:
        item=festas.default(key)
        result=sync.render(sync.Shared('party',key,12,'party',(key,item),78),20,levels,kick)
        assert len(result)==312,(key,len(result))
    for k in range(1,sc.partituras.FIRST+len(sc.partituras.NAMES)):
        p=sync.Shared('models','Movimento',2,'fx',(k,color,75),80)
        assert len(sync.render(p,13.3,levels,kick))==312,k
    for kind,source in (('pixels',bytes(range(168))*2),('glitch',None),('music',lumen_music.Plan(flags=1))):
        assert len(sync.render(sync.Shared('models','Ativo',2,kind,source,56),17,levels,kick))==312
    for k in ev.ANIM:
        for zone in ev.TARGETS:
            n=ev.Notice('song',11,dict(cfg['alerts']['events']['song'],animation=k,zone=zone))
            assert n.draw(state.grid,n.end+.1)==state.grid
            frames=[n.draw(state.grid,11+i*.09) for i in range(1,19)]
            assert any(a!=state.grid for a in frames),(k,zone)
            for i,key in enumerate(km.KEYS):
                if key.id not in ev.TARGETS[zone]:assert all(a[i*3:i*3+3]==state.grid[i*3:i*3+3] for a in frames)
    for k,val in book.items():
        p=root/'cena.luz';files.store(p,k,val);assert files.load(p)==(k,val)
    with zipfile.ZipFile(BytesIO(files.archive('Jogo',state.grid))) as z:
        dto=json.loads(z.read('profile.json')); config=json.loads(z.read('configuration.json'))
        keys=[key for layer in dto['Layers'] for key in layer['Leds']]
        assert len(keys)==104 and {k['LedName'] for k in keys}=={k.led for k in km.KEYS}
        assert all(k['DeviceIdentifier']==sc.DEVICE_ID and k['PhysicalLayout']==1 for k in keys)
        assert config['IsSuspended'] and len(dto['Layers'])==2
    print('104 LEDs e endereços,',len(sc.MODES),'modos,',len(festas.DAYS),'datas, 26 efeitos, 6 x 6 avisos, .luz e ZIP do Artemis')
def memory(root):
    # Memória simulada a partir de amostra fictícia. Nenhum pacote sai pelo USB.
    assert all(m.at(getattr(state,page),k)==m.original(page,k) for k in km.BY_ID for page in m.LAYERS)
    ram={k:getattr(state,k) for k in m.PARTS}
    invert={v:k for k,v in m.PARTS.items()}
    def read(c,l):return ram[invert[c,l]]
    def write(c,l,v):ram[invert[c,l]]=v
    def snap():return replace(state,**ram)
    def test(req,hw=write):
        return m.transaction(req,root,snap(),read,hw)
    for req in [m.assign(state,'base',{'Q':m.CODES['Função Fn2']}),m.assign(state,'base',{'G1':m.CODES['F13']}),
                m.assign(state,'fn2',{'W':m.MEDIA['Volume +']|0x02000000,'Q':m.CODES['Clique central']}),
                m.assign(state,'tap',{'T':m.combo('A',1)}),m.native(state,tap=49,debounce=3,sleep=10),
                m.native(state,grid=bytes(312)),*(m.native(state,mode=k,level=3,speed=2,color=1) for k in m.EFFECTS)]:
        test(req);assert all(getattr(snap(),n)==a for n,b,a in req.changes)
        if snap()!=state:
            test(m.undo(root,0,snap()))
            assert snap()==state,req.title
    assert len(m.history(root))==3
    for k in m.FIXED:rejects(lambda:m.assign(state,'base',{k:0x11}))
    rejects(lambda:m.assign(state,'base',{'T':0xf000001f}))
    rejects(lambda:m.assign(state,'fn',{'T':m.CODES['Função Fn2']}))
    fail=[0]
    def wrong(c,l,v):
        fail[0]+=1
        if fail[0]==2:raise OSError()
        write(c,l,v)
    req=m.assign(state,'base',{'Q':m.CODES['Função Fn2']})
    rejects(lambda:test(req,wrong))
    assert snap()==state and fail[0]==3
    test(m.assign(state,'base',{'G1':m.CODES['F13']}))
    test(m.assign(snap(),'base',{'G2':m.CODES['F14']}))
    test(m.undo(root,1,snap()))
    assert m.at(snap().base,'G1')==m.original('base','G1') and m.at(snap().base,'G2')==m.CODES['F14']
    print('Memória isolada · 4 camadas, edição, desfazer parcial, proteção, limite de 3 e recuperação')
def macros(root):
    program=motion.new();stop=threading.Event()
    program.update(count=2,interval=20,steps=[['down','LCtrl'],['md','Esquerdo'],['pause',2],['move',10,-12],['wheel',-1],['mu','Esquerdo'],['up','LCtrl']])
    motion.check(program,'F13')
    for s in program['steps']:
        if s[0]!='pause':motion.packet(s)
    for s in [[['down','A']],[['up','A']],[['md','Voltar']],[['pause',99999]],[['down','F13'],['up','F13']]]:
        rejects(lambda:motion.check(dict(program,steps=s),'F13'))
    for mode in ('count','toggle','hold'):
        stop.clear();log=[]
        def record(row):
            log.append(row)
            if mode=='toggle' and len(log)==2:stop.set()
        motion.playback(dict(program,mode=mode),stop,101,'F13',record,lambda:101,lambda vk:len(log)<2)
        assert len(log)==(12 if mode=='count' else 4) and log[-2:]==[['mu','Esquerdo'],['up','LCtrl']],log
    stop.clear();log=[]
    motion.playback(program,stop,101,'F13',log.append,lambda:101 if not log else 202,lambda key:False)
    assert log==[['down','LCtrl'],['up','LCtrl']]
    cfg=sc.fresh();cfg['macros']['Exemplo']=program;cfg['actions']={'Jogo':{'F13':'Exemplo'}}
    from slstudio.pages_teclas_macros import Capture
    rfile=root/'Teste.lmacro'
    files.store_macro(rfile,'Teste',program)
    assert files.load_macro(rfile)==('Teste',program)
    assert 'actions' not in json.loads(rfile.read_bytes())
    for delay in (None,0,50):
        clock=iter((.0,.07,.17,.28))
        steps=[]; c=Capture(steps,lambda:next(clock));c.begin(delay)
        c.push('down','LCtrl');c.push('down','A');c.push('down','A');c.push('up','A')
        c.push('md','Direito');c.finish()
        assert steps[-2:]==[['mu','Direito'],['up','LCtrl']]
        assert [x[1] for x in steps if x[0]=='pause']==([70,100,110] if delay is None else [50]*3 if delay else [])
        motion.check(dict(program,steps=steps))
    stop.clear();log=[]
    def pulse(row):
        log.append(row)
        if len(log)==2:stop.set()
    motion.playback(dict(program,mode='any'),stop,101,'F13',pulse,lambda:101)
    assert log[-2:]==[['mu','Esquerdo'],['up','LCtrl']]
    # Mensagem simulada sem consultar dados de entrada nem registrar o teclado.
    evs=motion.win.Events.__new__(motion.win.Events)
    evs.stop_pulse=None;evs.hwnd=43;stop.clear()
    with patch.object(motion.win,'_register_activity',return_value=1) as reg,patch.object(motion.win,'default',return_value=0):
        assert evs.activity_stop(stop) and not stop.is_set()
        evs.handle(43,255,1,0)
        assert stop.is_set() and evs.stop_pulse is None and reg.call_count==2
        evs.hwnd=None;evs.registered=False
    engine=motion.Engine(root);engine.configure(cfg);assert not engine.armed
    engine.approve(cfg);assert engine.armed
    cf2=deepcopy(cfg);sc.rename(cf2,'Jogo','Alternativo');sc.validate(cf2);engine.configure(cf2)
    assert not engine.armed and cf2['actions']['Alternativo']['F13']=='Exemplo'
    engine.close()
    print('Macros isoladas · 4 modos, captura local, .lmacro, edição, liberação ao perder foco, confirmação local')
if __name__=='__main__':
    with TemporaryDirectory() as td:
        for name in (sys.argv[1:] or ['colors','memory','macros']):
            globals()[name](Path(td))
