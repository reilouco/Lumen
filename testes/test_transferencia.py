"""Migração entre bibliotecas temporárias. Sem tocar em hardware ou no banco do usuário."""
from pathlib import Path
from dataclasses import replace
from copy import deepcopy
from unittest.mock import patch
from threading import Event
from uuid import uuid4
import gc,io,json,sqlite3,sys,tempfile,time,unittest,zipfile
from origem import NEW
sys.path.insert(0,str(NEW))
from slstudio import vault,portavel as tr,perfis_portateis as pp,arquivo as ar
from slstudio import library,organismo,profiles,color,rituais,director,options,paleta

def guid():return str(uuid4())

class Portable(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.pack=self.root/'Configuração • Lumen.slpack'
        self.src=c=library.Catalog(self.root/'Antes')
        self.dest=library.Catalog(self.root/'Depois')
        self.g=organismo.Growth()
        self.g.totals.update(active=12599.75,game=.6,music=3600.0,night=1800.)
        self.p=p=profiles.Profile(guid(),'Tela cheia','Jogos',True,(1,0))
        self.q=replace(p,id=guid())
        self.original=profiles.Profiles((p,),True)
        self.moved=profiles.Profiles((self.q,),True)
        k=p.id+'|teste.exe'
        t=deepcopy(c.studio)
        t['life'].update(nickname='Eclipse',skin='Lobo')
        t['general']['thermal']=dict(enabled=True,effect='strong')
        self.spec=dict(shuffle=False,remember=True,items=[['cpu',7],['gpu',9]])
        t['lists']['Dia']=self.spec
        t['rules'][p.id]=dict(scene='cpu')
        t['looks'][k]=options.look({})
        t['lumen']['bindings'][k]='Magma'
        t['life']['rules']=[rituais.make('profile','Abrir',arg=p.id,require=p.id)]
        c.change(studio=t,palettes={p.id:paleta.DEFAULT},indicators={'cpu':{p.id:('uso',)}},
                 resume_lcd=True,resume_leds=True,base=c.choice('gpu'),stars={'cpu'})
        c.bind(p.id,c.choice('cpu'))
        self.pos={'Dia':dict(order=[0,1],id=director.signature(self.spec),index=1,elapsed=4.25)}
        ar.save_aux(c.root,ar.LISTS,self.pos)
        self.extra=tr.capture(c,self.g,self.original)
        self.tune=color.Tune(red=77)
    def write(self,extra=True,**kw):
        return vault.export(self.src,self.tune,75,self.pack,
            transfer=self.extra if extra else None,**kw)
    def review(self):
        return vault.review(self.dest,self.pack,self.moved)
    def prepare(self,groups=range(7)):
        r=self.review()
        out=vault.prepare(self.dest,self.pack,groups,r.signature,mapping=r.binding(self.moved))
        self.addCleanup(vault.release,out[0])
        return out
    def media(self):
        from PIL import Image
        f=self.root/'Céu.png'
        Image.new('RGB',(90,90),'#9363cf').save(f)
        imp=library.Importer(self.src.root)
        imp.start([f],'Noite',0,0,set())
        imp.thread.join(10)
        self.assertFalse(imp.busy())
        card=imp.queue.get_nowait()
        self.assertIsInstance(card,library.Card)
        self.src.add(card)
        mix='mix_'+uuid4().hex
        self.src.change(studio=options.tweak(self.src.studio,'mix',mix,dict(
            name='Noite',base=card.id,style='',layers=[{'field':'gpu'}])))
        self.src.bind(self.p.id,self.src.choice(mix))
        return card
    def fake_db(self):
        db=self.root/'artemis.db'
        c=sqlite3.connect(db)
        try:
            c.executescript('CREATE TABLE ProfileContainers(Id,Icon,ProfileCategoryId,ProfileConfiguration,Profile);'
                            'CREATE TABLE ProfileCategories(Id,Name);')
            c.execute('INSERT INTO ProfileCategories VALUES(?,?)',(1,'Jogos'))
            c.execute('INSERT INTO ProfileContainers VALUES(?,?,?,?,?)',(1,None,1,
                json.dumps(dict(ProfileId=self.p.id,Name=self.p.name)),
                json.dumps(dict(Id=self.p.id,Name=self.p.name,Layers=[],Folders=[]))))
            c.commit()
        finally:c.close()
        return db
    def change_file(self,fn):
        with zipfile.ZipFile(self.pack) as z:data={n:z.read(n) for n in z.namelist()}
        doc=json.loads(data['conteudo.json'])
        fn(doc,data);data['conteudo.json']=json.dumps(doc).encode()
        with zipfile.ZipFile(self.pack,'w') as z:
            for n,b in data.items():z.writestr(n,b)
    def test_move(self):
        card=self.media()
        self.write()
        result,tune=self.prepare()
        g=organismo.Growth(self.dest.root)
        tr.check_destination(self.dest,g,result)
        def after():
            ar.save_aux(self.dest.root,ar.LISTS,result._positions)
            tr.install_progress(self.dest,g,result._progress)
        vault.commit(self.dest,result,after=after)
        c=library.Catalog(self.dest.root)
        g=organismo.Growth(c.root)
        self.assertEqual(self.g.record(),g.record())
        self.assertEqual(self.g.xp,g.xp)
        self.assertEqual(self.g.level,g.level)
        self.assertEqual(tr.buddy(self.g.record()).earned,g.earned)
        self.assertEqual(self.pos,tr.positions(c))
        self.assertEqual(tune,(self.tune,75))
        self.assertFalse(c.resume_leds or c.resume_lcd)
        self.assertEqual(pp.refs(c),{self.q.id})
        self.assertEqual(c.studio['life']['rules'][0]['require'],self.q.id)
        self.assertEqual(c.studio['lumen']['bindings'][self.q.id+'|teste.exe'],'Magma')
        self.assertEqual(c.cards[card.id].checked(c.root).read_bytes(),card.checked(self.src.root).read_bytes())
        self.assertEqual(pp.translate(vault.visual(self.src),{self.p.id},{self.p.id:self.q.id}),vault.visual(c))
    def test_fraction(self):
        g=organismo.Growth(self.dest.root)
        g.totals.update(active=599.75,game=.6)
        g.dirty=True;g.flush()
        self.assertEqual(g.xp,10)
        self.assertEqual(organismo.Growth(self.dest.root).xp,10)
    def test_selections(self):
        self.write()
        only,tune=self.prepare([6])
        self.assertEqual(vault.visual(only),vault.visual(self.dest))
        self.assertIsNone(tune);self.assertIsNone(only._positions)
        self.assertEqual(self.g.record(),only._progress)
        look,tune=self.prepare([5])
        self.assertEqual(look.studio['life']['nickname'],'Eclipse')
        self.assertEqual(look.studio['life']['rules'],self.dest.studio['life']['rules'])
        self.assertIsNone(look._progress)
        settings,_=self.prepare([4])
        self.assertEqual(settings.studio['life']['nickname'],self.dest.studio['life']['nickname'])
        self.assertEqual(settings.studio['life']['rules'][0]['arg'],self.q.id)
        self.assertTrue(settings.studio['general']['thermal']['enabled'])
        self.assertEqual(settings.studio['general']['thermal']['effect'],'strong')
    def test_candidates(self):
        p,q=self.p,self.q
        old=profiles.Profiles((p,q),True)
        self.assertEqual(pp.suggest({p.id},self.extra['names'],old),{p.id:p.id})
        ambiguous=profiles.Profiles((q,replace(q,id=guid())),True)
        self.assertEqual(pp.suggest({p.id},self.extra['names'],ambiguous),{})
        unique=replace(q,id=guid(),name='  TELA CHEIA  ',category='Mídia')
        self.assertEqual(pp.suggest({p.id},self.extra['names'],profiles.Profiles((unique,),True)),{p.id:unique.id})
        self.assertEqual(pp.suggest({p.id},self.extra['names'],profiles.Profiles((unique,q),True)),{p.id:q.id})
        self.assertRaises(ValueError,pp.validate_map,{p.id,q.id},{q.id:p.id})
        self.write()
        r=vault.review(self.dest,self.pack,profiles.Profiles())
        self.assertEqual(r.binding(profiles.Profiles()),{})
        data,_=vault.prepare(self.dest,self.pack,[2],r.signature)
        self.addCleanup(vault.release,data)
        self.assertIn(p.id,data.links)
    def test_native(self):
        db=self.fake_db()
        before=db.read_bytes()
        self.assertEqual(self.write(native=True,db=db),1)
        self.assertEqual(db.read_bytes(),before)
        r=self.review()
        d=vault.separate(self.dest,self.pack,r.signature,self.root)
        other=vault.separate(self.dest,self.pack,r.signature,self.root)
        self.assertNotEqual(d,other)
        with zipfile.ZipFile(next(d.glob('*.zip'))) as z:
            self.assertEqual(set(z.namelist()),{'profile.json','configuration.json'})
            self.assertEqual(json.loads(z.read('profile.json'))['Id'],self.p.id)
        self.assertEqual(db.read_bytes(),before)
    def test_invalid_native(self):
        self.write(native=True,db=self.fake_db())
        original=self.pack.read_bytes()
        for unsafe in (True,False):
            def tamper(doc,files):
                name=pp.member(self.p.id)
                b=io.BytesIO(files[name])
                with zipfile.ZipFile(b,'a') as z:z.writestr('../other.png',b'?')
                files[name]=b.getvalue()
                if unsafe:doc['transfer']['native'][self.p.id]=ar.sha(files[name])
            self.pack.write_bytes(original)
            self.change_file(tamper)
            self.assertRaises(ValueError,self.review)
        self.assertFalse((self.root/'other.png').exists())
    def test_reject_damaged_media(self):
        card=self.media();self.write()
        r=self.review()
        def tamper(doc,files):files[card.id+'.mp4']=b'0'*180
        self.change_file(tamper)
        self.assertRaises(ValueError,self.review)
        self.assertRaises(ValueError,vault.prepare,self.dest,self.pack,[0],r.signature)
        self.assertFalse(list(self.dest.root.glob('.entrada-*')))
        self.assertFalse(list(self.dest.root.glob('*.mp4')))
    def test_exclude_local(self):
        self.write()
        with zipfile.ZipFile(self.pack) as z:
            self.assertEqual(z.namelist(),['conteudo.json'])
            raw=z.read('conteudo.json')
        self.assertNotIn(b'resume_leds',raw)
        self.assertNotIn(b'preparing_swap',raw)
        self.assertNotIn(str(self.root.name).encode(),raw)
        self.assertNotIn(b'vida-local.json',raw)
    def test_unknown_data(self):
        self.write()
        orig=self.pack.read_bytes()
        for field,value in (('active',True),('night',-1),('fractions',{'music':1}),('level',50),('xp',4200)):
            self.pack.write_bytes(orig)
            self.change_file(lambda d,_:d['transfer']['growth'].__setitem__(field,value))
            self.assertRaises(ValueError,self.review)
        self.pack.write_bytes(orig)
        self.change_file(lambda d,_:d['transfer']['positions']['Dia'].update(elapsed=60))
        self.assertRaises(ValueError,self.review)
    def test_cancel_stale(self):
        self.write()
        orig=self.pack.read_bytes()
        halt=Event();halt.set()
        self.assertRaises(ValueError,self.write,stop=halt)
        self.assertEqual(self.pack.read_bytes(),orig)
        self.assertRaises(ValueError,vault.review,self.dest,self.pack,self.moved,halt)
        r=self.review()
        self.change_file(lambda d,_:d.update(lcd=100))
        self.assertRaises(ValueError,vault.prepare,self.dest,self.pack,[5,6],r.signature)
        self.assertFalse(list(self.dest.root.glob('.entrada-*')))
    def test_legacy(self):
        self.write(False)
        r=self.review()
        self.assertEqual(r.version,1)
        self.assertEqual(r.extra,{})
        self.assertRaises(ValueError,vault.prepare,self.dest,self.pack,[6],r.signature)
        result,_=self.prepare(range(5))
        self.assertIsNone(result._progress)
        self.assertEqual(result.studio['life']['nickname'],'Eclipse')
    def test_interface(self):
        from lab import Lab
        self.addCleanup(gc.collect)
        self.write()
        with Lab() as b:
            b.d.watch.state=self.moved
            h=b.a.plus
            h.open('backup')
            b.advance(.1)
            h=h.hub
            h.yes=lambda q:True
            f=h.transfer_form
            g=b.a.plus.life.growth
            first=g.record();original=vault.visual(b.c)
            local=self.root/'Destino.slpack'
            def idle():
                end=time.monotonic()+7
                while h.job and time.monotonic()<end:b.advance(.1)
                self.assertFalse(h.job)
                self.assertFalse(h.last_error,h.last_error)
            with patch('tkinter.filedialog.asksaveasfilename',return_value=str(local)):
                f['native'].set(False)
                f['export']();idle()
            self.assertTrue(local.exists())
            with patch('tkinter.filedialog.askopenfilename',return_value=str(self.pack)):f['choose']()
            idle()
            self.assertEqual(f['state']['mapping'],{self.p.id:self.q.id})
            f['edit']();b.advance(.05);f['back']()
            f['restore']();idle()
            self.assertEqual(g.record(),self.g.record())
            self.assertEqual(organismo.Growth(b.c.root).record(),self.g.record())
            self.assertEqual(b.a.pref.lcd_light,75)
            self.assertEqual(vault.visual(library.Catalog(b.c.root)),pp.translate(vault.visual(self.src),{self.p.id},{self.p.id:self.q.id}))
            f=h.transfer_form
            with patch('tkinter.filedialog.askopenfilename',return_value=str(local)):f['choose']()
            idle()
            self.assertFalse(f['options'][6].get())
            f['revert']();idle()
            self.assertEqual(vault.visual(b.c),original)
            self.assertEqual(g.record(),first)
            self.assertEqual(organismo.Growth(b.c.root).record(),first)
            self.assertEqual(b.a.pref.lcd_light,0)
    def test_rollback(self):
        from lab import Lab
        self.addCleanup(gc.collect)
        card=self.media()
        self.write()
        with Lab() as b:
            b.d.watch.state=self.moved
            b.a.plus.open('backup');b.advance()
            h=b.a.plus.hub
            r=vault.review(b.c,self.pack,self.moved)
            g=b.a.plus.life.growth
            first=g.record();local=vault.visual(b.c)
            result=vault.prepare(b.c,self.pack,range(7),r.signature,mapping=r.binding(self.moved))
            install=tr.install_progress
            def fail(c,g,d):
                if d==self.g.record():raise OSError('Sem espaço')
                install(c,g,d)
            with patch.object(tr,'install_progress',side_effect=fail):
                self.assertRaises(OSError,h.restore_result,result,b.c.revision)
            self.assertEqual(vault.visual(b.c),local)
            self.assertEqual(vault.visual(library.Catalog(b.c.root)),local)
            self.assertEqual(g.record(),first)
            self.assertEqual(b.a.pref.lcd_light,0)
            self.assertFalse((b.c.root/(card.id+'.mp4')).exists())
            self.assertFalse(list(b.c.root.glob('.entrada-*')))
            self.assertEqual(tr.positions(b.c),{})

if __name__=='__main__':unittest.main()
