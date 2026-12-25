from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from provar import *
from slstudio import vata_radio as radio,vata_usb as usb,win_events as we
from unittest.mock import patch
from collections import deque
from amostra import sample
rf=sample(wireless=True)
def palette():
    def unpack(d):
        values={}
        while d:
            color=d[:3];n=d[3]
            assert n>0 and len(d)>=4+n
            for i in d[4:4+n]:assert i not in values;values[i]=color
            d=d[4+n:]
        assert sorted(values)==sorted(km.SLOTS)
        return b''.join(values[i] for i in km.SLOTS)
    for i in range(104):
        frame=bytes(3*i)+bytes([83,175,229])+bytes(3*(103-i))
        b,reduced=radio.packed(frame)
        assert not reduced and unpack(b)==frame
    for limit in (1,2,6,12,24,25,30,51,104):
        frame=b''.join(bytes([i%limit,2*(i%limit),255-i%limit]) for i in range(104))
        b,reduced=radio.packed(frame)
        assert len(b)<=200 and reduced==(limit>24)
        actual=unpack(b)
        if not reduced:assert actual==frame
        else:assert max(abs(i-j) for i,j in zip(actual,frame))<=10
        packets=list(radio.reports(0x88,1,b))
        assert all(len(p)==20 and p[:2]==b'\x13\x88' and p[2]==len(packets) and p[3]==i and sum(p[:-1])&255==p[-1] for i,p in enumerate(packets))
    assert unpack(radio.packed(bytes(3)+frame[3:])[0])[:3]==bytes(3)
    print('104 posições avulsas, preto exato e 1 a 104 cores. Grupos completos e todos os índices.')
def transport(root):
    q=deque();writes=[];pages={(0x41,i):getattr(rf,page) for i,page in enumerate(m.LAYERS)}
    pages.update({(0x42,0):rf.colors,(0x44,0):rf.settings,(7,0):b'\1',(5,0):usb.MODEL+bytes(4)})
    sub={};fail=[True]
    def io(h,p,ms):
        if p is None:
            if not q:raise radio.RadioError(radio.FAIL)
            return q.popleft()
        assert p[0]==19 and sum(p[:19])&255==p[-1]
        code=p[1];i=p[3];layer=p[4]>>4
        if code==0x88:return
        if (code,layer) in pages:
            groups=list(radio.reports(code,layer,pages[code,layer]))
            if code==0x44 and fail[0]:fail[0]=False;groups.pop(2)
            q.extend(groups)
        else:
            assert code in (1,2,4)
            if i==0:sub[code,layer]=bytearray()
            sub[code,layer].extend(p[5:5+(p[4]&15)])
            q.append(p)
            if p[3]+1==p[2]:
                pages[code+64,layer]=bytes(sub[code,layer]);writes.append((code,layer,len(pages[code+64,layer])))
    r=radio.Transport.__new__(radio.Transport)
    r.h=44;r.confirmed=False;r.last=None;r.packets=0
    k=usb.Keyboard.__new__(usb.Keyboard)
    k.h=44;k.radio=r;k.live=False;k.wireless=True
    with patch.object(radio,'transfer',io),patch.object(radio,'flush',lambda h:q.clear() or True),patch.object(radio.time,'sleep',lambda delay:None),patch.object(usb,'idle',return_value=None):
        r.link();assert k.refresh()==rf and not fail[0]
        white=bytes([38])*312
        rejects(lambda:k.apply_profile(white,root,lambda:True))
        m.enable_profiles(root,k.snapshot)
        assert not k.apply_profile(white,root,lambda:False) and not writes
        assert not k.apply_profile(k.snapshot.grid,root,lambda:True) and not writes
        for index,frame in enumerate((white,rf.grid,white,rf.grid),1):
            assert k.apply_profile(frame,root,lambda:True)
            assert len(writes)==index and writes[-1]==(2,0,378)
            assert k.snapshot.grid==frame and not k.live
            assert k.refresh()==replace(rf,colors=km.expand(frame,True,rf.colors))
            assert not k.apply_profile(frame,root,lambda:True)
        assert k.snapshot==rf and len(m.history(root))==1
        real_write=r.write
        def drop_ack(cmd,layer,data):
            real_write(cmd,layer,data)
            raise radio.RadioError(radio.FAIL)
        with patch.object(r,'write',side_effect=drop_ack) as calls:
            assert k.apply_profile(white,root,lambda:True) and calls.call_count==1
        attempts=[]
        def drop_packet(cmd,layer,data):
            attempts.append(data)
            if len(attempts)==1:raise radio.RadioError(radio.FAIL)
            real_write(cmd,layer,data)
        with patch.object(r,'write',side_effect=drop_packet) as calls:
            assert k.apply_profile(rf.grid,root,lambda:True) and calls.call_count==2
        with patch.object(r,'write',side_effect=radio.RadioError(radio.FAIL)) as calls:
            rejects(lambda:k.apply_profile(white,root,lambda:True))
            assert calls.call_count==2 and k.refresh()==rf
        def partial(cmd,layer,data):
            if data!=rf.colors:
                pages[0x42,0]=data[:84]+rf.colors[84:]
                raise radio.RadioError(radio.FAIL)
            real_write(cmd,layer,data)
        with patch.object(r,'write',side_effect=partial) as calls:
            rejects(lambda:k.apply_profile(white,root,lambda:True))
            assert calls.call_count==2 and k.refresh()==rf
        assert k.apply_profile(white,root,lambda:True) and k.apply_profile(rf.grid,root,lambda:True)
        print('Confirmação perdida após gravação, pacote descartado, falha persistente e página parcial com restauração OK.')
        assert m.undo(root,0,k.snapshot).changes[0][2]==km.expand(white,True,rf.colors)
        m.enable_profiles(root,None)
        assert not m.permitted_maps(root)
        assert writes==[(2,0,378)]*9
        writes.clear()
        print('Troca de perfil · só 378 bytes de cor. Nenhuma escrita repetida, cancelada ou sem autorização.')
        k.display(bytes([42])*312)
        assert not writes
        for layer in m.LAYERS:
            req=m.assign(k.snapshot,layer,{'W':m.combo('Z',1)})
            k.apply(req,root)
            assert m.at(getattr(k.snapshot,layer),'W')==m.combo('Z',1)
            k.apply(m.undo(root,0,k.snapshot),root);assert k.snapshot==rf
        k.apply(m.native(k.snapshot,grid=bytes([14,25,235])*104),root)
        assert k.snapshot.grid==bytes([14,25,235])*104
        k.apply(m.undo(root,0,k.snapshot),root)
        assert k.snapshot==rf
        for timeval in (*m.SLEEP,6):
            k.apply(m.native(k.snapshot,sleep=timeval),root)
            assert k.snapshot.settings[24]==timeval
        assert k.snapshot==rf and len(m.history(root))==3
        assert (2,0,378) in writes and (4,0,128) in writes
        assert all((1,i,504) in writes for i in range(4))
        pages[5,0]=bytes(10);rejects(k.refresh)
        rejects(lambda:k.display(bytes(312)))
        pages[7,0]=bytes(1);rejects(r.link)
        rejects(lambda:r.write(3,0,bytes(504)))
    print('Transações em memória · perda de pacote, 4 camadas, todas as durações, cores, volta, ID incorreto e desconexão.')
def undo_transport(root):
    # Os formatos têm 126 endereços, com oito bytes extras só no cabo.
    for src,dst in ((state,rf),(rf,state)):
        for layer in m.LAYERS:
            src_data=getattr(src,layer);dst_data=getattr(dst,layer)
            assert src_data[:504]==dst_data[:504]
            old=m.at(src_data,'W');other=m.combo('Y',2)
            req=m.assign(src,layer,{'W':m.combo('Z',1)})
            m.save(root,req,req.changes)
            edited=m.assign(dst,layer,{'W':m.combo('Z',1),'T':other}).changes[0][2]
            curr=replace(dst,**{layer:edited})
            undone=m.undo(root,0,curr).changes[0][2]
            assert m.at(undone,'W')==old and m.at(undone,'T')==other
            assert len(undone)==len(dst_data) and undone[504:510]==dst_data[504:510]
            conflict=m.assign(curr,layer,{'W':other}).changes[0][2]
            rejects(lambda:m.undo(root,0,replace(curr,**{layer:conflict})))
    assert len(m.history(root))==3
    print('Desfazer entre USB e rádio nas quatro camadas, mantendo edições posteriores e as três últimas cópias.')
def fragments():
    """Pacotes perdidos em índices diferentes, conflitos e corrupção na resposta."""
    expected=rf.base
    c=radio.Transport.__new__(radio.Transport)
    c.h=0
    def run(losses,mutate=None):
        requests=[];incoming=deque()
        def io(handle,pkt,timeout):
            assert handle==0
            if pkt is None:
                if not incoming:raise radio.RadioError(radio.FAIL)
                return incoming.popleft()
            attempt=len(requests)
            assert attempt<5 and pkt==next(radio.reports(0x41,0,b''))
            requests.append(attempt)
            page=bytearray(expected)
            if mutate=='conflict' and attempt%2:page[0]^=1
            for i,msg in enumerate(radio.reports(0x41,0,page)):
                if i in losses[attempt]:continue
                if i==4 and mutate=='damaged':msg=msg[:-1]+bytes([msg[-1]^1])
                incoming.append(msg)
        with patch.object(radio,'transfer',io),patch.object(radio,'flush',lambda h:incoming.clear() or True),patch.object(radio.time,'sleep'):
            return c._read(0x41,0,len(expected),3),len(requests)
    assert run([{1},{2},{3}])==(expected,3)
    assert run([{1},{2},{2},{2},{1}])==(expected,5)
    rejects(lambda:run([{1},{2},{2},{2},{2}]))
    rejects(lambda:run([{1},{2},{3},{4},{5}],'conflict'))
    rejects(lambda:run([set()]*5,'damaged'))
    print('Páginas fragmentadas · duas cópias por índice, rejeição de dados incompletos, conflitantes ou corrompidos.')
def timer():
    env=we.Events.__new__(we.Events);env.stop_pulse=None;env.hwnd=43
    with patch.object(we,'_register_activity',return_value=1) as reg,patch.object(we,'default',return_value=0):
        assert env.keyboard_idle(False,0)==None and reg.call_count==0
        assert env.keyboard_idle(True,0)==0 and env.keyboard_idle(True,61)==61
        stop=threading.Event()
        assert env.activity_stop(stop) and reg.call_count==1
        with patch.object(we.time,'monotonic',return_value=70):env.handle(43,255,1,0)
        assert stop.is_set() and env._timing and env.keyboard_idle(True,71)==1
        env.keyboard_idle(False,72);assert reg.call_count==2
        env.hwnd=None;env.registered=False
    print('Cronômetro só no rádio. Contador de inatividade e interrupção de macro coexistem.')
def flow():
    from fluxo import verify
    with TemporaryDirectory() as td:verify(Path(td),rf)
if __name__=='__main__':
    palette()
    with TemporaryDirectory() as td:transport(Path(td))
    with TemporaryDirectory() as td:undo_transport(Path(td))
    fragments();timer();flow()
