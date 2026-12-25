"""Diálogo real do Lumen, catálogos temporários e interface de laboratório oculta."""
import sys,time,unittest,threading
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lab import Lab,tools
from slstudio import running_apps as a, vata_cenas as sc, library, idioma
from origem import NEW,OUT

PROGRAMS=(a.Program('Artemis.UI.Windows.exe',('Artemis',)),
          a.Program('League of Legends.exe',('League of Legends (TM) Client',)),
          a.Program('LeagueClientUx.exe',('League of Legends',)),
          a.Program('notepad.exe',('Notas','Meu caderno de anotações')),
          a.Program('Spotify.exe',('Spotify',)),
          a.Program('Piloto.exe',('',)),a.Program('SemJanela.exe',()))
GAME='league of legends.exe'

class Finder(unittest.TestCase):
    def setUp(self):
        self.addCleanup(idioma.use,idioma.PREF)
        idioma.use('pt')
    def page(self,lang='pt',scale=1.):
        b=Lab(scale)
        self.addCleanup(b.__exit__,None,None,None)
        self.b=b
        s=b.a.plus;cfg=sc.fresh()
        cfg.update(enabled=True,pin='Jogo',apps={GAME:'Jogo'})
        b.c.change(studio=dict(b.c.studio,keyboard=cfg,applications={GAME:dict(lcd='paleta',led='@artemis')}))
        s.configure();idioma.use(lang)
        s.open('aplicativos',GAME)
        b.advance()
        self.original=deepcopy(b.c.document())
        self.h=s.hub
        self.assertFalse(self.h.last_error,self.h.last_error)
        return self.h.app_fields
    def press(self,caption):
        buttons=[w for w in tools['walk'](self.h.body) if getattr(w,'title',None)==caption]
        self.assertEqual(len(buttons),1)
        buttons[0].invoke()
        self.assertFalse(self.h.last_error,self.h.last_error)
    def loaded(self,x):
        until=time.monotonic()+3.
        self.b.advance(.06)
        while x.pending is not None and time.monotonic()<until:self.b.advance(.03)
        self.assertIsNone(x.pending)
        self.assertIsNone(x.timer)
        self.assertTrue(x.winfo_exists())
        self.assertFalse(self.h.last_error,self.h.last_error)
        return x
    def open(self):
        self.press('Em execução…')
        return self.loaded(self.h.picker)
    def test_inventory(self):
        procs={1:'alpha.exe',2:'AlPhA.ExE',3:'x.exe',4:'C:\\dir\\unsafe.exe',5:'invalid',6:'árvore.exe'}
        titles=((2,''),(2,'Editor'),(2,'Editor'),(1,'Anotações de José'),(6,''))
        with patch.object(a,'_processes',return_value=procs),patch.object(a,'_windows',return_value=titles):
            items=a.inventory()
        self.assertEqual(items,(a.Program('alpha.exe',('Editor','Anotações de José')),a.Program('árvore.exe',('',)),a.Program('x.exe',())))
        self.assertEqual([x.key for x,y in a.results(items,'',False)],['alpha.exe','árvore.exe'])
        self.assertEqual(list(a.results(items,'ALPHA jose',False)),[(items[0],'Anotações de José')])
        self.assertEqual(list(a.results(items,'x.exe',False)),[])
        self.assertEqual(list(a.results(items,'x.exe',True)),[(items[-1],'')])
    def test_current_session(self):
        root=OUT if '--instalado' in sys.argv else NEW
        self.assertEqual(Path(a.__file__).resolve(),root/'slstudio/running_apps.py')
        self.page()
        x=self.open()
        self.assertTrue(x.programs)
        self.assertEqual(len(x.programs),len({v.key for v in x.programs}))
        visible=[v for v in x.programs if v.titles]
        self.assertGreater(len(visible),0)
        choice=visible[0]
        self.assertEqual(len(x.displayed),len(visible))
        x.query.set(choice.key.upper())
        row=next(i for i,v in x.displayed.items() if v==choice.key)
        x.table.selection_set(row)
        self.b.advance(.03)
        x.use.invoke()
        self.b.advance(.02)
        self.assertFalse(x.winfo_exists())
        self.assertTrue(self.h.app_fields[0].get()==choice.key)
        self.assertEqual(self.b.c.document(),self.original)
        print('Sessão do Windows, seleção no cliente, sem gravação:',len(visible),'com janela.',flush=True)
    def test_edit_save(self):
        field,lcd,cab,keys,box,save=self.page()
        with patch.object(a,'inventory',return_value=PROGRAMS) as probe:
            x=self.open()
            self.assertEqual(x.displayed[x.table.selection()[0]],GAME)
            self.assertEqual(x.table.item(next(i for i in x.displayed if x.displayed[i]=='piloto.exe'),'values')[1],'Sem título')
            self.assertEqual(len(x.displayed),6)
            x.query.set('anotacoes');self.b.advance(.02)
            self.assertEqual(x.table.item(x.table.selection()[0],'values')[1],'Meu caderno de anotações')
            self.assertEqual(probe.call_count,1)
            x.down(None);x.accept()
            self.assertEqual((field.get(),lcd.get(),cab.get(),keys.get()),('notepad.exe','','',''))
            self.assertEqual(self.b.c.document(),self.original)
            lcd.put('lumi');cab.put('Magma');keys.put('Branco suave')
            save();self.b.advance(.04)
            self.assertEqual(self.b.c.studio['applications']['notepad.exe'],{'lcd':'lumi','led':'Magma'})
            self.assertEqual(self.b.c.studio['keyboard']['apps']['notepad.exe'],'Branco suave')
            self.assertEqual(library.Catalog(self.b.c.root).studio,self.b.c.studio)
            self.assertNotIn('anotações',str(self.b.c.document()))
            x=self.open();x.query.set('league')
            self.b.advance(.03)
            row=next(i for i,v in x.displayed.items() if v==GAME)
            left,top,w,h=x.table.bbox(row,'exe')
            x.double(SimpleNamespace(x=left+w//2,y=top+h//2))
            self.b.advance(.03)
            self.assertFalse(x.winfo_exists())
            field,lcd,cab,keys,box,save=self.h.app_fields
            self.assertEqual((field.get(),lcd.get(),cab.get(),keys.get()),(GAME,'paleta','@artemis','Jogo'))
            field.set('notepad.exe')
            save(True);self.b.advance(.03)
            self.assertEqual(self.b.c.document(),self.original)
    def test_refresh_cancel_and_browse(self):
        field,lcd,cab,keys,box,save=self.page()
        lcd.put('lumi')
        with patch.object(a,'inventory',side_effect=[PROGRAMS,PROGRAMS[2:],OSError(),PROGRAMS]) as probe:
            x=self.open()
            x.query.set('semjanela')
            self.assertFalse(x.displayed)
            self.assertTrue(x.use.inactive)
            x.background.widget.invoke();self.b.advance(.01)
            self.assertEqual(list(x.displayed.values()),['semjanela.exe'])
            x.query.set('league')
            x.refresh_button.invoke();x.refresh();self.loaded(x)
            self.assertEqual(x.query.get(),'league')
            self.assertEqual(list(x.displayed.values()),['leagueclientux.exe'])
            x.refresh();self.loaded(x)
            self.assertTrue(x.use.inactive)
            self.assertIn('Atualizar',x.status.cget('text'))
            x.refresh();self.loaded(x)
            self.assertEqual(len(x.displayed),2)
            self.assertEqual(probe.call_count,4)
            x.destroy();self.b.advance(.03)
        self.assertEqual((field.get(),lcd.get()),(GAME,'lumi'))
        with patch('slstudio.pages_teclado.filedialog.askopenfilename',return_value=r'C:\Jogos\Teste\Jogo.EXE'):
            self.press('Localizar .exe…')
        self.assertEqual(field.get(),'jogo.exe')
        self.press('Novo')
        self.assertEqual(field.get(),'')
        self.assertEqual(self.b.c.document(),self.original)
    def test_close_while_loading(self):
        self.page()
        release=threading.Event()
        try:
            def read():
                release.wait(2)
                return PROGRAMS
            with patch.object(a,'inventory',side_effect=read):
                self.press('Em execução…')
                x=self.h.picker
                self.assertTrue(x.use.inactive)
                x.destroy();release.set()
                self.b.advance(.1)
            self.assertEqual(self.b.c.document(),self.original)
        finally:release.set()
    def test_localization(self):
        self.page('en',.88)
        with patch.object(a,'inventory',return_value=PROGRAMS):
            for lang,text in [('en','Running programs'),('fr','Programmes en cours'),('pt','Programas em execução')]:
                idioma.use(lang)
                x=self.open()
                self.assertEqual(x.title(),text)
                self.assertGreater(x.table.winfo_height(),100)
                self.assertTrue(x.use.winfo_ismapped())
                x.query.set('Artemis')
                self.assertEqual(x.table.item(next(iter(x.displayed)),'values')[0],'Artemis.UI.Windows.exe')
                x.destroy()

if __name__=='__main__':unittest.main(argv=[sys.argv[0]],verbosity=2)
