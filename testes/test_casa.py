"""Sem acessar a rede da casa, a fan, os perfis reais ou a conta do usuário."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from uuid import uuid4
import json,time,unittest,sys,secrets,threading
from lab import Lab,OUT,NEW
from casa_broker_test import Broker,wait
from slstudio import casa,casa_config as cfg,casa_mqtt as mq,casa_artemis as model,profiles as pr,library as lib,idioma
def profile(uid=None,name='Geada',category='Meus modelos',active=True,rank=2,**kw):
    d=dict(id=uid or str(uuid4()),name=name,category=category,active=active,rank=(rank,1),category_id=str(uuid4()),suspended=not active)
    d.update(kw)
    return pr.Profile(**d)
def settings(**kw):return replace(cfg.Settings(enabled=True,host='127.0.0.1'),**kw).check()
def cards():return {x.id:x for x in lib.BUILTIN}
def example():
    return mq.Snapshot(model.Options.make([('p','Verde','Cor')]),model.lcd_options(cards()),
                       'Verde','Natal','Verde','Cena padrão',True,True)
def make_row(p):
    return dict(Id=p.id,Name=p.name,IsActive=p.active,IsSuspended=p.suspended,
                Order=p.rank[1],IsMissingModule=p.missing,Category=dict(Name=p.category,
                Order=p.rank[0],Id=p.category_id,IsSuspended=p.category_suspended))
class Config(unittest.TestCase):
    def test_isolation_and_roundtrip(self):
        with TemporaryDirectory() as td:
            a,b=Path(td)/'a.dat',Path(td)/'b.dat'
            x=settings(password=secrets.token_urlsafe(34),username='username-is-fixture')
            cfg.write(x,a)
            self.assertNotIn(x.password,repr(x))
            self.assertNotIn(x.password.encode(),a.read_bytes())
            self.assertNotIn(x.username.encode(),a.read_bytes())
            self.assertEqual(cfg.read(a),x)
            other=cfg.read(b)
            self.assertFalse(other.enabled)
            self.assertNotEqual(other.node,x.node)
            self.assertEqual(len(x.key),20)
            a.write_bytes(b'erro')
            self.assertRaises(ValueError,cfg.read,a)
    def test_strict_settings(self):
        for args in [dict(port=65536),dict(host='mqtt://bad/path'),dict(prefix='#'),dict(prefix='ok/+/bad'),
                     dict(port=True),dict(node='../'),dict(password='x'),dict(label=''),dict(host='a b')]:
            with self.subTest(list(args)):self.assertRaises(ValueError,settings,**args)
        self.assertEqual(settings(host='::1',tls=True).host,'::1')
        self.assertTrue(settings(host='net.local',username='a',password='b').check())
class Catalog(unittest.TestCase):
    def test_protect(self):
        p=profile()
        all_=tuple(profile(category=name) for name in ('Overlays','Aplicativos','Apps & Games','Applications','Sistema'))
        off=(replace(profile(),missing=True),replace(profile(),category_suspended=True),profile(name='DisplayLED - Fullscreen'))
        items=pr.parse_profiles(json.dumps([make_row(x) for x in all_+off+(p,)]))
        self.assertEqual(list(model.profile_options(items,settings()).keys),['Geada'])
        self.assertFalse(model.profile_options(items,settings(excluded=(p.category_id,))).keys)
    def test_dynamic_and_duplicates(self):
        p=profile();q=profile(name='Geada',active=False)
        items=model.profile_options([p,q],settings())
        self.assertEqual(len(items.keys),2)
        self.assertRegex(items.labels[q.id],r'Geada · Meus modelos · ')
        one=model.profile_options([p],settings())
        self.assertEqual(one.keys['Geada'],p.id)
        self.assertNotIn(q.id,one.labels)
        rows=[('a','None','x'),('b','  ','?'),('c','UnAvAiLaBle','x'),('d','a\n  b','x')]
        self.assertEqual(len(model.Options.make(rows).keys),4)
        self.assertNotIn('None',model.Options.make(rows).keys)
    def test_stop_local_only(self):
        for host in ('other.local','127.0.0.2','localhost:1/test'):
            self.assertRaises(ValueError,model.suspend,(host,2),str(uuid4()),True)
        self.assertRaises(ValueError,model.suspend,('localhost',6),'../../remote',True)
    def test_artemis_real_http_transaction(self):
        from http.server import BaseHTTPRequestHandler,HTTPServer
        fake=Fake()
        class ProfileAPI(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_POST(self):
                payload=self.rfile.read(int(self.headers['Content-Length']))
                if (self.path.startswith('/profiles/suspend/') and
                    self.headers['Content-Type']=='application/x-www-form-urlencoded' and
                    payload in (b'suspend=true',b'suspend=false')):
                    fake.send(fake.address,self.path.rsplit('/',1)[1],payload.endswith(b'true'))
                    self.send_response(204)
                else:self.send_response(400)
                self.end_headers()
        with HTTPServer(('127.0.0.1',0),ProfileAPI) as server:
            fake.address=server.server_address
            thread=threading.Thread(target=server.serve_forever,args=(.04,),daemon=True)
            thread.start()
            try:
                was,want=fake.read()[1:]
                job=model.Swap(settings(),want.id,want.name,time.monotonic()+5.)
                job.run(fake,threading.Event())
                self.assertEqual(job.result,'ok')
                self.assertEqual(fake.calls,[(want.id,False),(was.id,True)])
            finally:
                server.shutdown()
                thread.join(1)

class Fake:
    address=('localhost',42)
    def __init__(self):
        self.items=[profile(''+str(uuid4()),'Alarme','Overlays',True,0),profile(name='Paisagem'),profile(name='Fogo',active=False,rank=3)]
        self.calls=[]
    def read(self):return tuple(self.items)
    def send(self,addr,id,pause):
        assert addr==self.address
        self.calls.append((id,pause))
        self.items=[replace(p,active=not pause,suspended=pause) if p.id==id else p for p in self.items]
class Transactions(unittest.TestCase):
    def setUp(self):
        self.fake=Fake()
        self.init=self.fake.read()
        self.stop=threading.Event()
        self.job=model.Swap(settings(),self.init[2].id,'Fogo',time.monotonic()+8.)
    def test_two_step_and_overlay(self):
        self.job.run(self.fake,self.stop,self.fake.send)
        self.assertEqual(self.job.result,'ok')
        self.assertEqual(self.fake.calls,[(self.init[2].id,False),(self.init[1].id,True)])
        self.assertEqual(self.fake.items[0],self.init[0])
        self.assertTrue(self.fake.items[2].active)
    def test_timeout_after_write_restores_exactly(self):
        def send(*args):
            self.fake.send(*args)
            if len(self.fake.calls)==2:raise TimeoutError()
        self.job.run(self.fake,self.stop,send)
        self.assertEqual(self.job.result,'error')
        self.assertEqual(tuple(self.fake.items),self.init)
    def test_condition_refused(self):
        def skip(idle,id,paused):
            self.fake.send(idle,id,paused)
            self.fake.items[2]=replace(self.fake.items[2],active=False)
        with patch.object(self.stop,'wait',return_value=False):
            self.job.run(self.fake,self.stop,skip)
        self.assertEqual(self.job.result,'condition')
        self.assertEqual(tuple(self.fake.items),self.init)
        self.assertNotIn((self.init[1].id,True),self.fake.calls)
    def test_stale_command(self):
        self.job.label='Noite'
        self.job.run(self.fake,self.stop,self.fake.send)
        self.assertEqual(self.job.result,'stale')
        self.assertFalse(self.fake.calls)
        self.job.until=0.
        self.job.run(self.fake,self.stop,self.fake.send)
        self.assertEqual(self.job.result,'expired')
        self.assertFalse(self.fake.calls)
    def test_watch_job(self):
        job=self.job
        with patch.object(pr,'ProfileReader',return_value=self.fake,create=True),patch.object(self.fake,'close',create=True):
            with patch.object(job,'run',side_effect=lambda r,s:model.Swap.run(job,r,s,self.fake.send)):
                w=pr.Watch()
                try:
                    wait(lambda:w.state.valid)
                    self.assertTrue(w.request(job))
                    wait(lambda:job.done)
                    self.assertTrue(w.state.items[-1].active)
                finally:w.close();w._worker.join(1)
class Transport(unittest.TestCase):
    def test_discovery_and_diff(self):
        c=settings();view=example()
        messages={}
        st=mq.Stream(c);st.sync(view,messages.__setitem__)
        self.assertEqual(len(messages),12)
        for channel in mq.COMPONENTS:
            config=json.loads(messages[mq.topic(c,channel)])
            self.assertEqual(config['device']['identifiers'],[c.key])
            self.assertTrue(config['unique_id'].startswith('lumen_'))
            if channel in mq.SELECT:
                self.assertFalse(config['optimistic'] or config['retain'])
                self.assertIn(messages[config['state_topic']],config['options'])
        messages.clear()
        for i in range(600):st.sync(view,messages.__setitem__)
        self.assertEqual(messages,{})
        st.sync(replace(view,scene='Carnaval'),messages.__setitem__)
        self.assertEqual(messages,{c.root+'/scene/state':'Carnaval'})
        more=cards();more['nova']=lib.Card('nova','Nova cena','Teste','sensor')
        messages.clear()
        st.sync(replace(view,scene='Carnaval',scenes=model.lcd_options(more)),messages.__setitem__)
        self.assertEqual(len(messages),1)
        self.assertIn('Nova cena',json.loads(messages[mq.topic(c,'scene')])['options'])
    def test_commands_only_named_entries(self):
        v=example()
        self.assertIsNone(mq.unpack_command('profile',b'{"cmd":"launch"}',v))
        self.assertIsNone(mq.unpack_command('profile',b'\xff',v))
        self.assertIsNone(mq.unpack_command('profile',b'Verde',replace(v,artemis=False)))
        self.assertIsNone(mq.unpack_command('scene',b'Natal',replace(v,display=False)))
        self.assertIsNone(mq.unpack_command('resume',b'123',v))
        self.assertEqual(mq.unpack_command('scene',b'Natal',v),('f_natal','Natal'))
        self.assertEqual(mq.unpack_command('profile',b'Verde',v),('p','Verde'))
    def test_paho_session(self):
        with Broker() as server:
            c=settings(port=server.port)
            view=example()
            m=mq.Link(c)
            try:
                m.offer(view)
                wait(lambda:server.received.get(c.root+'/availability')=='online')
                self.assertEqual(len(server.subs),4)
                server.publish(c.root+'/scene/set','Natal',True)
                server.publish(c.root+'/scene/set','?')
                server.publish(c.root+'/scene/set','Carnaval')
                server.publish(c.root+'/scene/set','Natal')
                wait(lambda:m.received==2)
                self.assertEqual(m.rejections,1)
                self.assertEqual(m.requests()['scene'].key,'f_natal')
                m.offer(replace(view,scene='Carnaval'))
                wait(lambda:server.received.get(c.root+'/scene/state')=='Carnaval')
                self.assertEqual(m.publications,13)
                server.publish('homeassistant/status','online')
                wait(lambda:m.publications==25)
                server.cut()
                wait(lambda:m.online and m.connections==2)
                wait(lambda:m.publications==37)
                self.assertFalse(m.requests())
            finally:
                m.close(True);m.thread.join(3.)
            self.assertTrue(m.removed and not m.thread.is_alive())
            self.assertFalse(server.received)
    def test_clean_disconnect(self):
        with Broker() as server:
            c=settings(port=server.port)
            m=mq.Link(c)
            try:
                m.offer(example())
                wait(lambda:server.received.get(c.root+'/availability')=='online')
            finally:m.close();m.thread.join(3.)
            self.assertEqual(server.received[c.root+'/availability'],'offline')
class AppTests(unittest.TestCase):
    def test_latest_intent_while_busy(self):
        queued=[]
        ctrl=casa.Home(NS(d=NS(watch=NS(request=lambda job:queued.append(job) or True))),False)
        link=NS(online=True,session=3,offer=Mock(),_input={})
        ctrl.view=example()
        ctrl._profiles=model.Options.make([(x,x.upper(),'Cores') for x in ('a','b','c')])
        ctrl.cfg=settings()
        t=time.monotonic()
        for i,k in enumerate('abc'):
            ctrl._commands(link,t+i*.1,{'profile':mq.Request('profile',k,k.upper(),t+6.,3)})
        self.assertEqual([j.key for j in queued],['a'])
        ctrl._job=None
        ctrl._commands(link,t+.4)
        self.assertEqual([j.key for j in queued],['a','c'])
        ctrl._commands(link,t+.5,{'profile':mq.Request('profile','a','A',t+6.,3)})
        ctrl._job=None
        link.session=4
        ctrl._commands(link,t+.6)
        self.assertEqual([j.key for j in queued],['a','c'])
        self.assertEqual(ctrl.last,'expired')
    def test_from_ha_and_local(self):
        with Lab() as b:
            d=b.d;a=b.a;ctrl=a.plus.home;s=a.plus
            ctrl.cfg=settings()
            d.native_lcd=lambda:True
            d.usb_follows=lambda:True
            d.usb_scene=a.pref.scene
            old=b.c.document()
            p=profile(name='Sol')
            q=profile(name='Mar',active=False)
            d.watch.state=pr.Profiles((p,q),True)
            link=NS(online=True,session=3,offer=Mock(),_input={})
            t=time.monotonic()
            d.read_selection(True)
            with patch.object(a.lcd,'active',return_value=True),patch.object(d,'lcd_blocker',return_value=''),patch.object(ctrl,'link',link):
                a.lcd.user_stop=False;a.lcd.stop_event.clear()
                a.lcd.confirmed_scene=(a.pref.scene,a.renderer.revision)
                ctrl._observe(t)
                self.assertEqual(ctrl.view.profile,'Sol')
                self.assertEqual(ctrl.view.scene,ctrl.view.scenes.labels[d.choice.card])
                oldcard=d.choice.card
                ctrl._commands(link,t,{'scene':mq.Request('scene','f_natal','Natal',t+5.,3)})
                self.assertEqual(d.choice.card,'f_natal')
                self.assertEqual(d.director.to_save(a.pref).scene,b.c.cards[oldcard].scene(b.c.root))
                ctrl._observe(t+.1)
                self.assertNotEqual(ctrl.view.scene,'Natal')
                a.lcd.confirmed_scene=(a.pref.scene,a.renderer.revision)
                ctrl._observe(t+.4)
                self.assertEqual(ctrl.view.scene,'Natal')
                self.assertEqual(ctrl.view.status,'Home Assistant')
                a.lcd.sleep_mode='Pausar LCD';ctrl._observe(t+.6)
                self.assertFalse(ctrl.view.display)
                ctrl._commands(link,t+.6,{'scene':mq.Request('scene','orbita','Órbita SL',t+5.,3)})
                self.assertEqual(d.choice.card,'f_natal')
                a.lcd.sleep_mode=''
                s.heat.current=object()
                ctrl._observe(t+.7)
                self.assertFalse(ctrl.view.display)
                s.heat.current=None
                ctrl._commands(link,t+1.,{'resume':mq.Request('resume','resume','PRESS',t+5.,3)})
                self.assertEqual(d.choice.card,oldcard)
                self.assertFalse(s.direct.remote)
                ctrl._commands(link,t+1.1,{'scene':mq.Request('scene','f_natal','Natal',t+5.,3)})
                self.assertEqual(d.choice.card,'f_natal')
                d.watch.state=pr.Profiles((replace(p,active=False,suspended=True),replace(q,active=True,suspended=False)),True)
                d.read_selection(now=t+1.3)
                ctrl._observe(t+1.5)
                self.assertEqual(ctrl.view.profile,'Mar')
                self.assertEqual(d.choice.card,oldcard)
                self.assertFalse(s.direct.remote)
                a.lcd.confirmed_scene=(a.pref.scene,a.renderer.revision)
                d._choose_native(b.c.cards['f_coelho'])
                a.lcd.confirmed_scene=(a.pref.scene,a.renderer.revision)
                ctrl._observe(t+2)
                self.assertEqual(ctrl.view.scene,'Páscoa')
                for i in range(90):ctrl._observe(t+2.2+i*.26)
                self.assertLess(link.offer.call_count,10)
                self.assertEqual(old,b.c.document())
    def test_isolated_page(self):
        with Lab() as b:
            p=b.a.plus
            self.assertIsNone(p.home.link)
            p.open('casa')
            b.advance()
            f=p.hub.casa_form
            self.assertFalse(f['secret'].get())
            self.assertEqual(f['port'].get(),'1883')
            self.assertFalse(f['server'].get())
            f['server'].set('localhost')
            self.assertRaises(ValueError,f['save'])
            self.assertIsNone(p.home.link)
    def test_generation(self):
        with Lab() as b:
            ctrl=b.a.plus.home
            link=NS(online=True,session=5,_input={},offer=Mock())
            p=profile()
            b.d.watch.state=pr.Profiles((p,),True)
            t=time.monotonic()
            with patch.object(ctrl,'link',link):
                ctrl._observe(t)
                ctrl._commands(link,t,{'scene':mq.Request('scene','f_natal','Natal',t+5.,4)})
                self.assertEqual(ctrl.last,'expired')
                b.d.watch.state=pr.Profiles((p,profile(name='Noite',active=False)),True)
                ctrl._observe(t+.3)
                self.assertEqual(len(ctrl.view.profiles.keys),2)
                b.d.watch.state=pr.Profiles((),False)
                ctrl._observe(t+.6)
                self.assertFalse(ctrl.view.artemis)
                self.assertEqual(len(ctrl.view.profiles.keys),2)
                b.d.watch.state=pr.Profiles((replace(p,name='Luz'),),True)
                ctrl._observe(t+1.)
                self.assertEqual(list(ctrl.view.profiles.keys),['Luz'])
                self.assertEqual(ctrl.view.profile,'Luz')
if __name__=='__main__':unittest.main(argv=['casa'])
