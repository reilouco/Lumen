from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
from types import SimpleNamespace

import sys,time,tkinter as tk
from PIL import Image
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Aplicativo'))
try:C.windll.shcore.SetProcessDpiAwareness(1)
except Exception:pass
from slstudio.app import App
from slguard.xpert import Xpert
from slstudio.state import Preferences,State
from slguard.windows import fn,P,D,U,PTR
from slstudio.sync import *
def snap(t,fnout):
    """Render the tested client's own surface to a memory DC; never capture the desktop."""
    t.update()
    w,h,hwnd=t.winfo_width(),t.winfo_height(),t.winfo_id()
    g=C.windll.gdi32; u=C.windll.user32
    dc=fn(u,'GetDC',P,P)(hwnd)
    temp=fn(g,'CreateCompatibleDC',P,P)(dc)
    bmp=fn(g,'CreateCompatibleBitmap',P,P,D,D)(dc,w,h)
    old=fn(g,'SelectObject',P,P,P)(temp,bmp)
    try:
        assert fn(u,'PrintWindow',W.BOOL,P,P,D)(hwnd,temp,3)
        info=(D*11)(40,w,(-h)&0xffffffff,0x00200001)
        buf=C.create_string_buffer(w*h*4)
        assert fn(g,'GetDIBits',D,P,P,D,D,P,P,D)(temp,bmp,0,h,buf,info,0)==h
        im=Image.frombuffer('RGB',(w,h),buf.raw,'raw','BGRX',0,1)
        im.save(fnout)
    finally:
        fn(g,'SelectObject',P,P,P)(temp,old)
        fn(g,'DeleteObject',W.BOOL,P)(bmp)
        fn(g,'DeleteDC',W.BOOL,P)(temp)
        fn(u,'ReleaseDC',D,P,P)(hwnd,dc)

def walk(node):
    if node.winfo_ismapped():
        yield node
        for child in node.winfo_children():yield from walk(child)


@patch('slstudio.lcscreen.pending',new=lambda:False)
@patch.object(old,'PENDING',new=ROOT/'work/SLStudio/sem-pendencia.simulado')
def run(ratio):
    t=tk.Tk();t.withdraw()
    t.attributes('-alpha',0);t.geometry('+4000+4000')
    from slstudio.media import Values
    app=App(t,ratio=ratio,observe=False,save=False,config=Preferences())
    app.observe.last=State((1,1,1),True,'2 fios',Values(13,49,1142,48.1,44,11),time.monotonic())
    try:
        t.deiconify()
        t.update()
        for i in range(4):
            app.show(i);t.update()
            time.sleep(.21)
            t.update()
            if i>=1:app.origin.current(3);app.change_source()
            app.paint()
            t.update()
            bad=[]
            for item in walk(t):
                if isinstance(item,(tk.Label,tk.Button,tk.Checkbutton)) and item['text']:
                    if item.winfo_width()+2<item.winfo_reqwidth() or item.winfo_height()+2<item.winfo_reqheight():
                        bad.append((str(item['text'])[:38],item.winfo_width(),item.winfo_reqwidth(),item.winfo_height(),item.winfo_reqheight()))
            print(ratio,i,bad[:12],flush=True)
            assert not bad,bad
            if ratio==1.:snap(t,ROOT/f'work/SLStudio/ui-{i}.png')
        assert not app.out.busy() and not app.lcd.active()
        app.show(0)
        app.out.mode=2
        assert not hasattr(app.mode,'current')
        app.change_mode()
        app.select_view(2)
        with patch.object(t,'bell') as ring,patch.object(app.out,'busy',return_value=True):
            for age,confirmed,expected in [(0,False,'100% solicitado'),(0,True,'100% confirmado'),
                                           (1.45,True,'100% solicitado'),(4,True,'RPM sem atualização')]:
                app.out.state=Snapshot(phase='running',alarm=True,cooling='Falha breve do rádio • vínculo reconfirmado',
                                    stamp=time.monotonic()-age,full_confirmed=confirmed,rpm=1900,
                                    count=8,pixels=palette(),temp=47.)
                app.paint();app.refresh_actions();t.update_idletasks()
                assert app.linkbadge['text']==expected,app.linkbadge['text']
                assert 'última em' not in app.stats['text']
                assert 'Sem confirmação' in app.caption['text']
                for label in (app.stats,app.linkbadge,app.lightstatus,app.info):
                    assert label.winfo_reqwidth()<=label.winfo_width()+2,(label['text'],ratio)
                    assert label.winfo_reqheight()<=label.winfo_height()+2,(label['text'],ratio)
                if ratio==1. and expected=='100% solicitado' and not confirmed:
                    snap(t,ROOT/f'work/SLStudio/ui-protecao.png')
            app.show(3);app.paint();t.update_idletasks()
            assert 'Sem telemetria' in app.powerstatus['text']
            assert app.powerstatus.winfo_reqheight()<=app.powerstatus.winfo_height()+2
            app.show(0)
            app.out.state=Snapshot(phase='running',alarm=True,cooling='Sem retorno da SL',
                                   note='Conferindo o mesmo receptor por até 5 s. Verifique a refrigeração agora.')
            app.paint();app.refresh_actions();t.update_idletasks()
            assert app.linkbadge['text']=='RPM sem atualização'
            assert '5 s' in app.lightstatus['text']
            assert 'última em' not in app.stats['text'] and 'Sem confirmação' in app.caption['text']
            assert app.lightstatus.winfo_reqheight()<=app.lightstatus.winfo_height()+2
            if ratio==1.:snap(t,ROOT/'work/SLStudio/ui-sem-retorno.png')
            ring.assert_called_once()
            app.show(3);app.paint();t.update_idletasks()
            assert '5 s' in app.powerstatus['text'] and 'refrigeração' in app.powerstatus['text']
            assert app.powerstatus.winfo_reqheight()<=app.powerstatus.winfo_height()+2
        app.out.state=Snapshot();app.paint();app.refresh_actions()
        assert app.linkbadge['text']=='Só prévia'
        virtual=SimpleNamespace(last=State(devices=(0,0,1),services=False,board='4+2 validado'),
                                values=app.observe.values)
        with patch.object(app,'observe',virtual),patch.object(app.out,'start',side_effect=AssertionError), \
             patch.object(app.lcd,'start',side_effect=AssertionError):
            app.change_mode();app.show(0);app.select_view(0)
            app.paint();app.refresh_actions();t.update_idletasks()
            assert app.go['text']=='Ver opções do LCD'
            assert 'Sem dongle' in app.info['text']
            if ratio==1.:snap(t,ROOT/f'work/SLStudio/ui-placa.png')
            for label in (app.modeinfo,app.lightstatus,app.info):
                assert label.winfo_reqheight()<=label.winfo_height()+2,(label['text'],ratio)
                assert label.winfo_reqwidth()<=label.winfo_width()+2,(label['text'],ratio)
            app.go.invoke()
            assert app.tab==1
            app.paint();t.update_idletasks()
            assert 'USB próprio' in app.lcdnote['text']
            assert app.lcdnote.winfo_reqheight()<=app.lcdnote.winfo_height()+2
            app.show(3);app.paint();t.update_idletasks()
            assert 'Sem o dongle' in app.hint['text']
            assert app.hint.winfo_reqheight()<=app.hint.winfo_height()+2
            for kind in ('máximo salvo','curva compatível','curva diferente','desconhecido'):
                virtual.last=State(devices=(0,0,1),services=False,board='4+2 validado',
                                   updated=time.monotonic(),xpert=Xpert('ativo','2.03.43',kind=kind))
                app.paint();t.update_idletasks()
                assert virtual.last.xpert.advice==app.powerstatus['text']
                assert app.powerstatus.winfo_reqheight()<=app.powerstatus.winfo_height()+2
                if kind=='máximo salvo' and ratio==1.:snap(t,ROOT/'work/SLStudio/ui-ASUS.png')
            virtual.last=State(devices=(1,1,1),services=False,board='4+2 validado')
            app.show(0);app.paint();app.refresh_actions()
            assert app.go['text']=='Iniciar iluminação'
            assert 'Sem o dongle' not in app.modeinfo['text']
            virtual.last=State(devices=(1,1,1),services=False,board='2 fios')
            app.change_mode();app.out.mode=2
            with patch.object(t,'bell') as ring:
                app.out.state=Snapshot(phase='error',interrupted=True,note='Curva interrompida. A SL confirmou 100% e 1900 RPM na saída. Confira o giro. Não há curva ativa.')
                for _ in range(3):app.paint();app.refresh_actions();t.update_idletasks()
                ring.assert_called_once()
                assert app.linkbadge['text']=='Curva interrompida'
                assert 'na saída' in app.lightstatus['text']
                assert 'Curva fora de uso' in app.stats['text']
                for label in (app.stats,app.linkbadge,app.lightstatus,app.info):
                    assert label.winfo_reqwidth()<=label.winfo_width()+2,(label['text'],ratio)
                    assert label.winfo_reqheight()<=label.winfo_height()+2,(label['text'],ratio)
                if ratio==1.:snap(t,ROOT/f'work/SLStudio/ui-interrupcao.png')
    finally:app.finish()
if __name__=='__main__':
    for ratio in [float(x) for x in sys.argv[1:]] or [1.,.82,1.25,1.55]:run(ratio)
