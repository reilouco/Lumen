"""Caminho completo sobre dois sockets locais. A tela só responde com sinal simulado."""
from test_casa import *
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from contextlib import contextmanager,ExitStack
from tempfile import TemporaryDirectory
@contextmanager
def artemis():
    f=Fake()
    class HTTP(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            if self.path!='/profiles':
                self.send_error(404)
                return
            raw=json.dumps(list(map(make_row,f.read()))).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Length',str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def do_POST(self):
            body=self.rfile.read(int(self.headers['Content-Length']))
            assert self.path.startswith('/profiles/suspend/')
            assert body in (b'suspend=true',b'suspend=false')
            uid=self.path.rsplit('/',1)[1]
            assert uid in {x.id for x in f.read() if x.category!='Overlays'}
            f.send(f.address,uid,body.endswith(b'true'))
            self.send_response(204)
            self.end_headers()
    with TemporaryDirectory() as temp,ThreadingHTTPServer(('127.0.0.1',0),HTTP) as http:
        t=threading.Thread(target=http.serve_forever,args=(.06,),daemon=True)
        f.address=http.server_address
        file=Path(temp)/'webserver.txt'
        file.write_text('http://127.0.0.1:'+str(f.address[1]),encoding='utf8')
        t.start()
        try:
            with patch.object(pr,'PORT_FILE',file):yield f
        finally:
            http.shutdown()
            t.join(1)
class Flow(unittest.TestCase):
    def test_roundtrip(self):
        with Lab() as b,artemis() as api, Broker() as server, ExitStack() as stack:
            w=pr.Watch()
            def close_watch():
                w.close()
                w._worker.join(2)
            stack.callback(close_watch)
            wait(lambda:w.state.valid)
            a=b.a
            d=b.d
            h=a.plus.home
            for obj,name,val in [(d,'native_lcd',lambda:True),(d,'lcd_blocker',lambda:''),(d,'usb_follows',lambda:True),
                    (a.lcd,'active',lambda:True),(d,'watch',w)]:
                stack.enter_context(patch.object(obj,name,val))
            d.usb_scene=a.pref.scene
            a.lcd.user_stop=False
            a.lcd.stop_event.clear()
            d.read_selection(True)
            initial=d.choice.card
            original=b.c.document()
            h.cfg=c=settings(port=server.port)
            h.live=True
            h._open()
            link=h.link
            def close_link():
                h.shutdown()
                link.thread.join(1)
                h.live=False
                h.link=None
            stack.callback(close_link)
            def sync(check,seconds=4,ack=True):
                end=time.monotonic()+seconds
                while time.monotonic()<end:
                    t=time.monotonic()
                    d.read_selection(now=t)
                    if ack:a.lcd.confirmed_scene=(a.pref.scene,a.renderer.revision)
                    h.tick(t)
                    if check():return
                    time.sleep(.025)
                self.fail((h.last,h.view.profile,h.view.scene,h.view.status,link.status,d.choice.card))
            val=lambda k:server.received.get(c.root+'/'+k+'/state')
            sync(lambda:val('profile')=='Paisagem' and val('scene')==b.c.cards[initial].caption)
            self.assertEqual(val('active'),'Alarme')
            server.publish(c.root+'/profile/set','Fogo')
            server.publish(c.root+'/scene/set','Natal')
            sync(lambda:val('profile')=='Fogo' and d.choice.card=='f_natal',ack=False)
            self.assertNotEqual(val('scene'),'Natal')
            sync(lambda:val('scene')=='Natal' and val('display')=='Home Assistant')
            self.assertEqual(val('active'),'Alarme')
            self.assertEqual(len(api.calls),2)
            api.items[1]=replace(api.items[1],suspended=False,active=True,name='Deserto')
            api.items[2]=replace(api.items[2],suspended=True,active=False)
            sync(lambda:val('profile')=='Deserto' and val('scene')==b.c.cards[initial].caption)
            self.assertEqual(len(api.calls),2)
            self.assertIn('Deserto',json.loads(server.received[mq.topic(c,'profile')])['options'])
            d._choose_native(b.c.cards['f_coelho'])
            sync(lambda:val('scene')=='Páscoa')
            server.publish(c.root+'/scene/set','Natal')
            sync(lambda:val('scene')=='Natal')
            server.publish(c.root+'/resume/set','PRESS')
            sync(lambda:val('scene')==b.c.cards[initial].caption)
            self.assertEqual(b.c.document(),original)
            self.assertEqual(len(api.calls),2)
            self.assertFalse(server.error)
if __name__=='__main__':unittest.main(defaultTest='Flow',argv=['teste'])
