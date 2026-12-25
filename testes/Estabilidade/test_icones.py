"""Ícones no Tk do Lumen contra catálogos temporários. Sem acesso a periféricos."""
import sys, os, time, unittest, threading, tempfile, gc
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from queue import SimpleQueue
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from Estabilidade import test_programas as prev
from slstudio import running_apps as a,app_icons as ic
from PIL import ImageTk
from origem import NEW,OUT

GAME=prev.GAME
EXPLORER=Path(os.environ['SystemRoot'])/'explorer.exe'
EDITOR=Path(os.environ['SystemRoot'])/'System32/notepad.exe'
KEY='explorer.exe'

class Icons(unittest.TestCase):
    page=prev.Finder.page
    press=prev.Finder.press
    loaded=prev.Finder.loaded
    open=prev.Finder.open
    setUp=prev.Finder.setUp

    def wait_icons(self,table):
        end=time.monotonic()+3
        self.b.advance(.035)
        while table.icons.timer is not None and time.monotonic()<end:self.b.advance(.02)
        self.assertIsNone(table.icons.timer)
        self.assertIsNone(table.icons.stop)
        self.assertFalse(self.h.last_error,self.h.last_error)

    def shown(self,widget,key,pixels):
        table=getattr(widget,'table',widget)
        rows=widget.icons
        row=rows.rows[key]
        img=rows.photos[key]
        self.assertIn(str(img),str(table.item(row,'image')))
        self.assertTrue(table.exists(row))
        self.assertIn(key,(table.item(row,'text') or table.item(row,'values')[0]).strip().casefold())
        self.assertEqual(ImageTk.getimage(img).tobytes(),ic.image(pixels,rows.size).tobytes())
        x,y,w,h=table.bbox(row,'#0')
        self.assertGreaterEqual(w,img.width())
        self.assertGreaterEqual(h,img.height())
        return row

    def test_from_picker_to_saved_to_reopen_then_remove(self):
        base=OUT if '--instalado' in sys.argv else NEW
        self.assertEqual(Path(ic.__file__).resolve(),base/'slstudio/app_icons.py')
        field,lcd,cab,keys,box,save=self.page()
        self.wait_icons(box)
        default=ic.file_icon(EXPLORER,KEY)
        self.assertEqual(len(default),ic.PIXELS)
        programs=(a.Program('EXPLORER.exe',('Janela reservada',),(77,)),a.Program('Fundo.exe',()),a.Program('Extra.exe',('Outra janela',)))
        with patch.object(a,'inventory',return_value=programs),patch.object(ic,'_process_path',return_value=str(EXPLORER)) as getpath:
            p=self.open()
            self.wait_icons(p)
            self.shown(p,KEY,default)
            self.shown(p,'extra.exe',ic.fallback('extra.exe'))
            p.background.widget.invoke();self.wait_icons(p)
            self.shown(p,'fundo.exe',ic.fallback('fundo.exe'))
            p.query.set('reservada');self.b.advance(.02);gc.collect()
            self.assertEqual(getpath.call_count,1)
            row=self.shown(p,KEY,default)
            self.assertEqual(len(p.displayed),1)
            x,y,w,h=p.table.bbox(row,'#0')
            p.double(SimpleNamespace(x=x+w//2,y=y+h//2))
            self.assertEqual(field.get(),KEY)
        with patch.object(ic,'resolve',return_value=None):
            lcd.put('lumi');save()
            box=self.h.app_fields[4]
            self.wait_icons(box)
            self.shown(box,KEY,default)
            self.assertEqual(set(self.b.c.studio['applications']),{GAME,KEY})
            state=str(self.b.c.document())
            self.assertNotIn(str(EXPLORER),state)
            self.assertNotIn('Janela reservada',state)
            cache=self.b.c.root/ic.CACHE
            buf=cache.read_bytes()
            for item in (b'explorer.exe',b'Janela reservada',b'Windows'):self.assertNotIn(item,buf)
            self.assertEqual(ic.read_cache(cache.parent,[KEY]),{KEY:default})
            self.h.open('aplicativos',GAME)
            self.assertFalse(box.icons.photos)
            box=self.h.app_fields[4]
            self.wait_icons(box)
            self.assertEqual(cache.read_bytes(),buf)
            row=self.shown(box,KEY,default)
            box.selection_set(row);self.b.advance(.03)
            field,lcd,cab,keys,box,save=self.h.app_fields
            self.assertEqual((field.get(),lcd.get()),(KEY,'lumi'))
            save(True)
            self.wait_icons(self.h.app_fields[4])
            self.assertEqual(ic.read_cache(cache.parent,[KEY]),{})
            self.assertEqual(self.b.c.document(),self.original)

    def test_browse_and_legacy(self):
        field,lcd,cab,keys,box,save=self.page(scale=.88)
        self.wait_icons(box)
        installed=ic.resolve(GAME,installed=True)
        if installed:self.shown(box,GAME,installed)
        with patch('slstudio.pages_teclado.filedialog.askopenfilename',return_value=str(EDITOR)):
            self.press('Localizar .exe…')
        cab.put('@artemis');save()
        box=self.h.app_fields[4];self.wait_icons(box)
        pixels=ic.file_icon(EDITOR,'notepad.exe')
        self.shown(box,'notepad.exe',pixels)
        self.assertNotIn(str(EDITOR),str(self.b.c.document()))
        self.assertNotIn('icones-aplicativos',str(self.b.c.document()))
        self.assertEqual(ic.read_cache(self.b.c.root,['notepad.exe'])['notepad.exe'],pixels)
        self.assertEqual(self.b.c.studio['keyboard']['apps'],{GAME:'Jogo'})
        self.press('Novo')
        self.assertFalse(box.selection())
        self.assertEqual(self.h.app_fields[0].get(),'')

    def test_session_and_cancel(self):
        *_,box,save=self.page()
        self.wait_icons(box)
        p=self.open()
        self.wait_icons(p)
        items=[app for app in p.programs if app.titles]
        self.assertEqual(len(items),len(p.icons.photos))
        self.assertGreater(len(p.icons.pixels),0)
        for app in items:
            key=app.key
            self.shown(p,key,p.icons.pixels.get(key) or ic.fallback(key))
        print(len(items),'programas com janela,',len(p.icons.pixels),'ícones nativos.',flush=True)
        p.destroy()
        gate=threading.Event()
        try:
            def pending(*args,**kwargs):
                gate.wait(2)
                return None
            with patch.object(ic,'resolve',side_effect=pending),patch.object(a,'inventory',return_value=(a.Program('test.exe',('Test',)),)):
                p=self.open();worker=p.icons.stop
                self.assertIsNotNone(worker)
                p.destroy()
                self.assertTrue(worker.is_set())
                gate.set()
                self.b.advance(.05)
                self.assertIsNone(p.icons.timer)
        finally:gate.set()

    def test_valid_cache_and_no_remote(self):
        self.assertIsNone(ic.local_path(r'\\servidor\local\Jogo.exe','jogo.exe'))
        self.assertIsNone(ic.local_path('Jogo.exe','jogo.exe'))
        self.assertIsNone(ic.local_path(EXPLORER,'outro.exe'))
        self.assertIsNone(ic.window_icon(((0,0),)))
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);cache=root/ic.CACHE
            stop=threading.Event();out=SimpleQueue()
            data=ic.file_icon(EXPLORER,KEY)
            ic.load(out,stop,{KEY:()},root,(KEY,None,data))
            self.assertEqual(out.get_nowait(),(KEY,data))
            self.assertIsNone(out.get_nowait())
            stamp=cache.stat().st_mtime_ns
            with patch.object(a,'_processes',side_effect=AssertionError('leitura desnecessária')),patch.object(ic,'resolve',side_effect=AssertionError):
                ic.load(out,stop,{KEY:()},root)
            self.assertEqual(cache.stat().st_mtime_ns,stamp)
            cache.write_bytes(cache.read_bytes()[:-1]+bytes([cache.read_bytes()[-1]^1]))
            self.assertEqual(ic.read_cache(root,[KEY]),{})
            ic.load(out,stop,{KEY:()},root)
            self.assertEqual(ic.read_cache(root,[KEY]),{KEY:data})
            ic.load(out,stop,{},root)
            self.assertEqual(ic.read_cache(root,[KEY]),{})

if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
