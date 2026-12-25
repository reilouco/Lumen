"""Ensaios locais com diretórios temporários. Sem alterar o Windows ou a fan."""
from lab import *
from slstudio import arquivo as ar, reserva_midia as mid, restauro as rs, organismo, gatilhos, director, presets, vault, resident
from unittest.mock import patch,Mock
from dataclasses import asdict
from types import SimpleNamespace
import unittest,os,subprocess,shutil,json,random
from datetime import date

class Files(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.c=library.Catalog(self.home)
        self.a=self.c.archive
        self.c.change(base=self.c.choice('spotify'),resume_lcd=True,resume_leds=True)
    def reload(self):return library.Catalog(self.home)
    def test_exact_incident(self):
        c=self.c;a=self.a
        stub=organismo.Growth(c.root)
        stub.totals['music']=912;stub.dirty=True;stub.flush()
        pref=replace(state.Preferences(),lcd_light=75)
        pref.save(a.prefs)
        current=c.document()
        for k,size in ((ar.COL,15890),(ar.UNDO,15850),(ar.LIFE,99),(ar.PREF,459)):
            a.file(k).write_bytes(b'\0'*size)
        restored=self.reload()
        self.assertTrue(restored.loaded and restored.recovered)
        self.assertEqual(restored.document(),current)
        self.assertEqual(restored.base,vault.previous(restored).base)
        self.assertEqual(organismo.Growth(c.root).totals['music'],912)
        self.assertEqual(state.Preferences.load(a.prefs),pref)
        self.assertEqual(len(list(a.bad.iterdir())),3)
        self.assertFalse(self.reload().recovered)
        self.assertEqual(rs.check_data(c.root)['failed'],[])
    def test_open_lost_both(self):
        self.c.path.unlink();self.c.previous.unlink()
        self.assertEqual(self.reload().base,self.c.base)
        self.assertTrue(self.c.path.is_file() and self.c.previous.is_file())
    def test_skip_newest_corrupt(self):
        self.c.change(base=self.c.choice('cpu'))
        self.a.versions(ar.COL)[0].path.write_bytes(b'\0'*5)
        self.c.path.write_bytes(b'{')
        self.c.previous.write_bytes(b'')
        c=self.reload()
        self.assertEqual(c.base.card,'spotify')
        self.assertTrue(c.resume_lcd and c.resume_leds)
        self.assertFalse(rs.versions(c,ar.COL)[1])
    def test_partial_document(self):
        other=self.home/'new'
        other.mkdir()
        doc=self.c.document()
        doc['links']={'broken':True}
        doc['cards']=[None]
        doc['direct_leds']='f'*64
        (other/ar.COL).write_bytes(ar.pack(doc))
        c=library.Catalog(other)
        self.assertEqual(c.base.card,'spotify')
        self.assertTrue(c.loaded and c.recovered)
        self.assertFalse(c.direct_leds or c.resume_lcd or c.resume_leds)
        c.change(base=c.choice('cpu'))
        self.assertEqual(library.Catalog(other).base.card,'cpu')
    def test_without_valid_versions(self):
        other=self.home/'other';other.mkdir()
        for k in (ar.COL,ar.UNDO,ar.LIFE,ar.PREF,ar.WINDOW,ar.DAYS,ar.LISTS):
            (other/k).write_bytes(b'\0'*128)
        self.assertFalse(rs.check_data(other)['failed'])
        c=library.Catalog(other)
        self.assertFalse(c.resume_lcd or c.resume_leds)
        self.assertFalse(c.direct_lcd or c.direct_leds)
        c.change(base=c.choice('cpu'))
        self.assertEqual(library.Catalog(other).base.card,'cpu')
        self.assertLessEqual(len(list(c.archive.bad.iterdir())),ar.MAX_BAD)
    def test_forward(self):
        future=dict(self.c.document(),version=3)
        self.c.path.write_bytes(ar.pack(future))
        c=self.reload()
        self.assertTrue(c.readonly)
        with self.assertRaises((ValueError,RuntimeError)):c.change(base=c.choice('cpu'))
        self.assertEqual(c.path.read_bytes(),ar.pack(future))
    def test_direct_authorization_not_reactivated(self):
        self.c.change(direct_leds='2'*64,direct_lcd='3'*64)
        self.c.path.write_bytes(b'')
        c=self.reload()
        self.assertFalse(c.direct_leds or c.direct_lcd)
        self.assertFalse(self.reload().direct_leds)
    def test_malformed(self):
        for blob in (b'{"version":1,"version":1}',b'["x"]',b'{"a":NaN}',b'{"a":1e777}',b'{"a":"\xff"}',b'['*2000,b'{}',b'null',b''):
            with self.subTest(sample=blob[:20]):
                self.c.path.write_bytes(blob)
                self.assertEqual(self.reload().base,self.c.base)
        self.assertLessEqual(len(list(self.a.bad.iterdir())),ar.MAX_BAD)
    def test_disk(self):
        before=self.c.path.read_bytes()
        with patch.object(ar.os,'fsync',side_effect=OSError('disco cheio')):
            with self.assertRaises(OSError):self.c.change(base=self.c.choice('cpu'))
        self.assertEqual(self.c.base.card,'spotify')
        self.assertEqual(before,self.c.path.read_bytes())
        self.assertFalse(list(self.home.glob('*.partial')))
    def test_sharing_violation(self):
        save=ar._replace
        events=[]
        def locked(src,dest):
            if dest==self.c.path:
                events.append(dest)
                if len(events)<3:raise PermissionError('uso temporário')
            save(src,dest)
        with patch.object(ar,'_replace',locked):self.c.change(base=self.c.choice('cpu'))
        self.assertEqual(len(events),3)
        self.assertEqual(self.reload().base,self.c.base)
    def test_readonly(self):
        path=self.c.path
        real=ar.read
        def read(p,size):
            if p==path:raise PermissionError()
            return real(p,size)
        original=path.read_bytes()
        with patch.object(ar,'read',read):
            c=self.reload()
            self.assertTrue(c.loaded and c.readonly)
            self.assertEqual(c.base,self.c.base)
            with self.assertRaises((ValueError,RuntimeError)):c.save()
        self.assertEqual(path.read_bytes(),original)
        self.assertFalse(self.reload().readonly)
    def test_missing_backup_directory(self):
        with patch.object(ar.Archive,'snapshot',side_effect=OSError('acesso negado')):
            self.c.change(base=self.c.choice('cpu'))
            self.assertTrue(self.a.notes)
        self.assertEqual(self.reload().base,self.c.base)
    def test_stale(self):
        stale=self.reload()
        self.c.change(base=self.c.choice('cpu'))
        with self.assertRaises(ar.Conflict):stale.change(base=stale.choice('paleta'))
        self.assertEqual(self.reload().base.card,'cpu')
    def test_same_document(self):
        stamp=self.a.versions(ar.COL)[0]
        self.c.save();self.c.save()
        self.assertEqual([stamp],self.a.versions(ar.COL))
    def test_retention_and_unrelated(self):
        marker=self.a.history/'colecao'/'manual.json'
        marker.write_bytes(b'preservar')
        for k in list(self.c.cards)[:23]:self.c.change(base=self.c.choice(k))
        newest=self.a.versions(ar.COL)
        self.assertEqual(len(newest),3)
        self.assertEqual(self.a.versions(ar.COL),newest[:3])
        self.assertEqual(self.reload().archive.limit,3)
        self.assertEqual(marker.read_bytes(),b'preservar')
        self.c.change(base=self.c.choice('gpu'))
        self.assertEqual(len(self.a.versions(ar.COL)),3)
        self.assertEqual(self.a.versions(ar.COL)[1:],newest[:2])
    def test_count_only_valid(self):
        for k in ('cpu','orbita','paleta'):self.c.change(base=self.c.choice(k))
        newest=self.a.versions(ar.COL)[0]
        area=newest.path.parent
        fake=ar.pack(dict(version=1,cards=[]))
        bad=area/f'{newest.stamp+1:020}-{ar.sha(fake)}.json'
        bad.write_bytes(fake)
        self.a.snapshot(ar.COL,json.dumps(self.c.document()).encode())
        self.c.change(base=self.c.choice('gpu'))
        self.assertEqual(len(self.a.versions(ar.COL)),3)
        latest=[rs.select(self.c,ar.COL,v).base.card for v in self.a.versions(ar.COL)]
        self.assertEqual(latest,['gpu','paleta','orbita'])
        self.assertFalse(bad.exists())
        with self.assertRaises(ValueError):self.a.snapshot(ar.COL,fake)
    def test_archive_independence(self):
        doc=self.a.versions(ar.COL)[0]
        g=organismo.Growth(self.c.root)
        for t in (30,60,90,120,150):
            g.totals['music']=t;g.dirty=True;g.flush()
        self.assertEqual(self.a.versions(ar.COL),[doc])
        self.assertEqual([rs.select(self.c,ar.LIFE,v)['music'] for v in self.a.versions(ar.LIFE)],[150,120,90])
    def test_media_ttl(self):
        item=self.media(b'temporary')
        self.c.remove(item.id)
        self.assertTrue(mid.find(self.a,item.digest).exists())
        self.c.change(base=self.c.choice('cpu'))
        self.c.change(base=self.c.choice('gpu'))
        self.c.change(base=self.c.choice('orbita'))
        self.assertFalse(mid.find(self.a,item.digest).exists())
    def test_aux(self):
        stamp=date(2026,12,22)
        key=uuid4().hex;g=gatilhos.Calendar(self.home)
        g.mark([key],{key:stamp})
        self.assertFalse(g.error)
        self.a.file(ar.DAYS).write_bytes(b'\x00')
        self.assertEqual(gatilhos.Calendar(self.home).stamps,{key:stamp})
        for name,value in ((ar.WINDOW,dict(w=1350,h=900,max=False)),(ar.LISTS,{'Lista':{'order':[1,0],'index':1,'elapsed':2.,'id':'3'*64}})):
            ar.save_aux(self.home,name,value)
            self.a.file(name).write_bytes(b'')
            self.assertEqual(ar.auxiliary(self.home,name),value)
    def media(self,data):
        h=ar.sha(data)
        item=library.Card(uuid4().hex,'Item','Tema','video',h,h)
        item.path(self.home).write_bytes(data)
        self.c.add(item)
        return item
    def test_media_corrupt_same_size(self):
        data=b'conteudo'
        item=self.media(data)
        p=item.path(self.home)
        p.write_bytes(b'\0'*len(data))
        self.assertEqual(item.checked(self.home).read_bytes(),data)
        p.unlink()
        self.assertEqual(self.reload().cards[item.id].checked(self.home).read_bytes(),data)
        q=mid.find(self.a,item.digest)
        q.write_bytes(b'0'*len(data))
        self.assertFalse(mid.ensure(self.c.cards,self.a,deep=True))
        self.assertEqual(q.read_bytes(),data)
    def test_media_limit(self):
        with patch.object(ar,'MEDIA_LIMIT',12):
            item=self.media(b'one123456')
            item2=self.media(b'two123456')
            self.assertEqual(len(mid.files(self.a)),1)
            self.assertTrue(item.path(self.home).exists())
            self.assertTrue(item2.path(self.home).exists())
            self.c.remove(item.id)
            self.assertFalse(mid.ensure(self.c.cards,self.a,deep=True))
            self.assertEqual(len(mid.files(self.a)),1)
            self.assertEqual(mid.files(self.a)[0].read_bytes(),b'two123456')
    def test_restore_deleted_media(self):
        one=self.media(b'1')
        expired=self.a.versions(ar.COL)[0]
        two=self.media(b'2')
        v=self.a.versions(ar.COL)[0]
        self.c.remove(one.id);self.c.remove(two.id)
        self.assertFalse(one.path(self.home).is_file())
        with self.assertRaises(ValueError):rs.restore_collection(self.c,expired)
        vault.commit(self.c,rs.restore_collection(self.c,v))
        self.assertTrue(one.path(self.home).is_file())
        self.assertEqual(one.checked(self.home).read_bytes(),b'1')
        self.assertEqual(two.checked(self.home).read_bytes(),b'2')
    def test_process_interruption(self):
        # O filho só escreve nesta pasta. Não há suspensão do sistema nem de serviços.
        script="""import sys,os
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from slstudio import arquivo as a
p=Path(sys.argv[2])
def halt(tmp,dest):os._exit(47)
a._replace=halt
a.durable(p,b'arquivo que nao foi publicado')"""
        before=self.c.path.read_bytes()
        child=subprocess.run([sys.executable,'-I','-B','-c',script,str(NEW),str(self.c.path)],timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(child.returncode,47)
        self.assertEqual(self.c.path.read_bytes(),before)
        tmp=next(self.home.glob('.lumen*.partial'))
        os.utime(tmp,(10,10))
        self.assertEqual(self.reload().base,self.c.base)
        self.assertFalse(tmp.exists())

class RecoveryUI(unittest.TestCase):
    def test_from_incident(self):
        with Lab() as b:
            c=b.c
            a=c.archive
            src=HERE/'resiliencia/incidente'
            doc=(src/'colecao.reconstruida.json').read_bytes() if src.exists() else c.path.read_bytes()
            for f in src.glob('*'):
                if f.suffix in ('.mp4','.png') and len(f.stem)==32:shutil.copyfile(f,c.root/f.name)
            c.path.write_bytes(doc)
            c=library.Catalog(c.root)
            value=c.document()
            for n,size in ((ar.COL,15890),(ar.UNDO,15850)):a.file(n).write_bytes(b'\0'*size)
            b.d.catalog=b.c=library.Catalog(c.root)
            c=b.c
            self.assertTrue(c.recovered and c.loaded)
            self.assertEqual(value,c.document())
            ui=b.a.plus
            ui.configure()
            ui.open('meus')
            b.advance()
            h=ui.hub;h.yes=lambda _:True
            for pres in (presets.magma(),presets.magma()):
                h.call(h._pin_preset,pres)
                self.assertEqual(h.last_error,'')
                b.advance(.15)
                self.assertEqual(library.Catalog(c.root).studio['lumen']['pin'],'Magma')
                h.call(h._free_preset)
                self.assertFalse(library.Catalog(c.root).studio['lumen']['pin'])
            self.assertFalse(h.last_error)
            self.assertEqual(value,c.document())
    def test_history(self):
        with Lab() as b:
            c=b.c
            c.change(base=c.choice('cpu'))
            saved=c.archive.versions(ar.COL)[0]
            c.change(base=c.choice('spotify'),resume_lcd=True)
            b.a.plus.open('recuperacao')
            h=b.a.plus.hub
            h.yes=lambda _:True
            self.assertEqual(c.archive.limit,3)
            h._recover_version(ar.COL,saved)
            for _ in range(25):
                if not h.job:break
                b.advance(.08)
            self.assertFalse(h.last_error or h.job)
            self.assertTrue(c.resume_lcd)
            self.assertEqual(c.base.card,'cpu')
            h._review()
            for _ in range(25):
                if not h.job:break
                b.advance(.08)
            self.assertFalse(h.last_error or h.job)
            pref=replace(state.Preferences(),lcd_light=75)
            pref.save(c.archive.prefs)
            h._recover_version(ar.PREF,c.archive.versions(ar.PREF)[0])
            self.assertEqual(b.a.pref.lcd_light,75)
            obj=organismo.Growth(c.root)
            obj.totals['game']=84;obj.dirty=True;obj.flush()
            v=c.archive.versions(ar.LIFE)[0]
            obj.totals['game']=105;obj.dirty=True;obj.flush()
            h._recover_version(ar.LIFE,v)
            self.assertEqual(h.s.life.growth.totals['game'],84)
            self.assertFalse(h.last_error)
    def test_reader(self):
        watcher=profiles.Watch(False)
        stopper=Mock();watcher.stop=stopper
        stopper.is_set.side_effect=[False,False,False,True]
        reader=Mock();reader.read.side_effect=ValueError('rede local')
        good=Mock();good.read.return_value=()
        with patch.object(profiles,'ProfileReader',side_effect=[OSError('início'),reader,good]), \
                patch.object(watcher,'_wake') as wake:
            watcher._loop()
        self.assertTrue(watcher.state.valid)
        self.assertEqual([x.args[0] for x in wake.wait.call_args_list],[2,4,1])
        reader.close.assert_called_once();good.close.assert_called_once()
    def test_native_client(self):
        state=SimpleNamespace(app=SimpleNamespace(daily=SimpleNamespace(auto_lights=True,auto_lcd=False)),
                               discovery=0.,discovery_delay=1.,installed=False,launch=False)
        with patch.object(resident.link,'service',side_effect=[OSError('início'),7]),patch.object(resident.link,'parked',return_value=False),patch.object(resident,'REGISTER') as reg:
            reg.exists.return_value=False
            resident.Controller._detect_service(state)
            self.assertGreater(state.discovery,0)
            self.assertFalse(state.launch)
            resident.Controller._detect_service(state)
            self.assertEqual(state.resume,(True,False))
            self.assertTrue(state.installed and state.launch)
            self.assertFalse(state.discovery)
    def test_clock(self):
        calls=[]
        s=SimpleNamespace(_retry_after={},plus=SimpleNamespace(notes=''))
        def bad():calls.append(0);raise ValueError('início')
        for n in (0.,.1,.2,1.3,1.6):App._visual(s,'Leitor',bad,n)
        self.assertEqual(len(calls),2)
        App._visual(s,'Outros',lambda:calls.append(3),2.)
        App._visual(s,'Leitor',lambda:calls.append(7),4.)
        self.assertEqual(calls,[0,0,3,7])
        self.assertFalse(s._retry_after or s.plus.notes)
if __name__=='__main__':unittest.main()
