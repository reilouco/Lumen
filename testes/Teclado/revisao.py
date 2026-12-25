"""Regressão 0.1.6. Teste local do editor e dos quadros RGB com um teclado simulado."""
import os, sys, time
from pathlib import Path
from copy import deepcopy
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch, Mock
from dataclasses import replace
from contextlib import ExitStack

def check_ui(b, s, sc, hub, tk):
    from slstudio import identity, vata_painel as panel
    from tkinter import ttk
    cfg=deepcopy(s.c.studio['keyboard'])
    cfg['bindings']={b.q.id:'Jogo', b.p.id:'Spotify'}
    cfg['apps']['jogo.exe']='Jogo'
    cfg['actions']['Jogo']={'F14':'Exemplo'}
    cfg['layers']['Jogo']={'fn2':{}}
    s.c.change(studio=dict(s.c.studio,keyboard=sc.validate(cfg)))
    s.configure()
    s.open('teclas_auto')
    h=s.hub
    h.top.attributes('-alpha',0)
    h.top.geometry('1108x692+4100+4100')
    def advance():
        b.advance(.08)
        assert not h.last_error and not b.errors and not s.notes,(h.last_error,b.errors,s.notes)
    advance()
    def widgets(root):
        for w in root.winfo_children():
            yield w
            yield from widgets(w)
    def button(name):
        return next(w for w in widgets(h.body) if isinstance(w,identity.SoftButton) and w.title==name)
    def choices():
        return [w for w in widgets(h.body) if isinstance(w,ttk.Combobox)]
    def select(index, value):
        combo=choices()[index]
        pos=next(i for i,v in enumerate(combo.cget('values')) if v.strip().removesuffix('•').strip()==value)
        combo.current(pos)
        combo.event_generate('<<ComboboxSelected>>')
        advance()
    assert choices()[1].get()=='Jogo'
    select(0,b.p.name)
    assert choices()[1].get()=='Spotify'
    select(1,'Onda violeta')
    button('Vincular perfil').invoke()
    advance()
    assert choices()[0].get()==b.p.name and choices()[1].get()=='Onda violeta'
    h.open('teclas_auto',b.p.id)
    advance()
    assert choices()[1].get()=='Onda violeta'
    select(0,'Magma')
    assert choices()[1].get()=='Sem vínculo'
    select(1,'Artemis')
    button('Vincular perfil').invoke()
    advance()
    assert choices()[1].get()=='Artemis' and choices()[0].get()=='Magma'
    button('Remover vínculo selecionado').invoke()
    advance()
    assert choices()[1].get()=='Sem vínculo' and choices()[0].get()=='Magma'
    select(0,b.q.name)
    assert choices()[1].get()=='Jogo'
    print('OK · cena salva, troca, persistência, perfil inativo, Artemis explícito e desvinculação.')
    with patch.object(panel.Board,'paint',autospec=True,side_effect=panel.Board.paint) as paint:
        h.open('teclas_luz','Spotify')
        advance()
        before=paint.call_args.args[1]
        s.music.latest=(time.monotonic(),1.,(.94,)*32)
        b.advance(.16)
        assert before==paint.call_args.args[1]
        s.life.player.item=replace(s.life.player.item,state=2)
        s.music.latest=(time.monotonic(),1.,(.94,)*32)
        b.advance(.15)
        assert before!=paint.call_args.args[1]
        s.life.player.item=replace(s.life.player.item,state=1)
        b.advance(.15)
        assert before==paint.call_args.args[1]
    h.open('teclas_luz','Jogo')
    advance()
    assert button('Excluir').winfo_rooty()==button('Duplicar').winfo_rooty()
    for title in ('Duplicar','Excluir'):
        w=button(title)
        assert w.winfo_width()>=w.fontdata.measure(title)+8
    current=h.kb_copy()
    with patch.object(h,'yes',return_value=False):
        button('Excluir').invoke()
    assert h.kb_copy()==current
    with patch.object(h,'yes',return_value=True):
        button('Excluir').invoke()
    advance()
    after=h.kb_copy()
    assert 'Jogo' not in after['scenes'] and 'Jogo' not in after['layers'] and 'Jogo' not in after['actions']
    assert after['macros']==current['macros'] and after['actions']['']==current['actions']['']
    assert after['full']=='' and not after['apps'] and after['bindings']=={b.p.id:'Onda violeta'}
    assert sc.validate(after)
    for name in (after['normal'],'Cena ausente'):
        try:sc.without_scene(after,name)
        except ValueError:pass
        else:raise AssertionError('Exclusão indevida')
    assert not h.last_error and not b.errors and not s.keyboard.task
    print('OK · botão ao lado de Duplicar, cancelamento e exclusão com vínculos, macros preservadas.')

def check_rgb(b, s, root, sc):
    from slstudio import vata, spotify
    from amostra import sample
    c=deepcopy(s.c.studio['keyboard'])
    c['bindings']={b.q.id:'Spotify'}
    c['alerts']['enabled']=False
    c['pin']=''
    sc.validate(c)
    calls=[]
    class Keys:
        wireless=False
        snapshot=sample()
        def display(self, frame):calls.append(frame)
        def release(self):pass
        def close(self,*args):pass
    class Bridge:
        valid=True
        def poll(self,now,pid):return bytes(312)
        def close(self):pass
    a=NS(**vars(s))
    a.enabled=True
    a.full=0
    a.level=100
    a.notice=None
    a.direct=NS(exe='')
    a.events=NS(locked=False,dark=False)
    a.agenda=NS(state=NS(leds=False))
    a.c=NS(root=root,studio=dict(s.c.studio,keyboard=c))
    a.music=NS(latest=None,request=Mock())
    a.life=NS(player=NS(item=spotify.Track()),cfg={'cover':True},keyboard_light=None,current=NS(action=None))
    a.d=NS(watch=NS(state=NS(valid=True,items=[b.q])))
    k=vata.Controller(a,Keys,Bridge)
    k.configure()
    info=c['scenes']['Spotify']
    base=sc.rendered(info,0)
    def pump(state,vol,seconds=.14,silent=False):
        a.life.player.item=spotify.Track(state=state)
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            now=time.monotonic()
            a.music.latest=(now,vol,(vol,)*32)
            a.music.silent_frame=a.music.latest if silent else None
            k.tick(now)
            time.sleep(.007)
        assert k.attached and k.title=='Spotify' and not k.intent.store,(k.title,k.status)
    try:
        pump(1,.9)
        assert k.intent.paused and k.latest==base and not a.music.request.called and not k.fps
        mark=len(calls)
        pump(1,.4)
        assert len(calls)==mark
        pump(2,.8)
        assert not k.intent.paused and k.latest!=base and a.music.request.called
        pump(2,.2,silent=True)
        assert k.latest==base
        pump(2,1.)
        assert k.latest!=base
        pump(1,.86)
        assert k.latest==base
        mark=k.changes
        pump(0,.8)
        assert k.changes==mark and k.latest==base and not k.profile_writes
        pump(2,.8)
        assert k.latest!=base
        for mode in sc.MUSICAL:
            item=sc.scene(mode)
            assert sc.rendered(item,12)==sc.rendered(item,99)
        assert sc.music_sample(a.music,time.monotonic()+1) is None
        print('OK · pausa com som externo, reprodução, silêncio, retomada, parada e 10 efeitos imóveis em repouso.')
    finally:k.close()

def main():
    if not __debug__:raise RuntimeError('Use o Python sem -O.')
    repo=Path(__file__).resolve().parents[2]
    app=repo/'Aplicativo'
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ,LOCALAPPDATA=tmp,APPDATA=tmp,PROGRAMDATA=tmp,OPENBLAS_NUM_THREADS='1'))
        sys.path[:0]=[str(repo/'testes/Teclado'),str(repo/'testes'),str(app)]
        import ambiente
        ambiente.prepare(app)
        from telas import Lab,prepare,desktop,sc,hub,tk
        from slstudio import vata, vata_usb, artemis
        def unexpected(*args):raise AssertionError('Acesso real proibido no teste.')
        for mod,fn in [(vata_usb,'open_file'),(vata_usb,'find'),(vata,'find')]:
            stack.enter_context(patch.object(mod,fn,unexpected))
        stack.enter_context(patch.object(vata,'idle'))
        stack.enter_context(patch.object(artemis,'current',return_value=None))
        stack.enter_context(patch.object(desktop,'startup',return_value=True))
        with Lab() as b:
            s=prepare(b)
            check_ui(b,s,sc,hub,tk)
            check_rgb(b,s,Path(tmp),sc)

if __name__=='__main__':main()
