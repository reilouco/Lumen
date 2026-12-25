"""LCD em memória. Sem contato com os serviços instalados."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import json
from urllib.parse import parse_qs,urlsplit
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_lcscreen import Environment,lcd
from slstudio import playback as p

class Daily(Environment):
    def setUp(self):
        super().setUp()
        lcd.location()
        self.session=p.Session(lcd._Display())
    def connection(self,host,port,timeout):
        channel=super().connection(host,port,timeout)
        request=channel.request
        def submit(method,path,raw,headers):
            if parse_qs(urlsplit(path).query).get('type')!=['SetSensor']:
                return request(method,path,raw,headers)
            body=json.loads(raw)
            self.assertEqual(body['Position'],[2])
            self.assertEqual(body['LcdIndex'],1)
            data=body['Data']
            self.assertEqual(data['Rotate'],3)
            self.assertIsNone(data['NamedPipeName'])
            stored=dict(self.original,MediaType=4,Info=data['Info'],FilePath=None,FileMD5=None,
                        Sensor=dict(Type=data['Type'],Style=data['Style']))
            self.writes.append(stored)
            self.select(stored)
            channel.body=json.dumps(self.hook(stored)).encode()
        channel.request=submit
        return channel
    def movie(self):
        target=lcd.movie_path('sl-'+'1'*32+'.mp4')
        target.write_bytes(b'local-clip')
        return p.media_item(target)
    def test_sensor_clip_sensor(self):
        s=self.session
        s.apply(p.sensor_item('cpu'))
        s.apply(p.sensor_item('cpu'))
        s.apply(self.movie())
        s.apply(p.sensor_item('load'))
        s.release()
        self.assertEqual([x['MediaType'] for x in self.writes],[4,3,4,2])
        self.assertFalse(lcd.pending())
        self.assertFalse(list(lcd.HOME.glob('*.mp4')))
    def test_interrupted(self):
        self.session.apply(self.movie())
        def lost(cfg):raise TimeoutError
        self.hook=lost
        with self.assertRaises(TimeoutError):self.session.apply(p.sensor_item('cpu'))
        self.hook=lambda cfg:True
        p.Session(lcd._Display()).release()
        self.assertEqual(self.writes[-1],self.original)
    def test_manual(self):
        self.session.apply(p.sensor_item('cpu'))
        new=deepcopy(lcd.read_setting()[1])
        new['Sensor']['Type']=4
        self.select(new)
        with self.assertRaises(p.Changed):self.session.apply(p.sensor_item('rpm'))
        self.session.release()
        self.assertEqual(lcd.read_setting()[1],new)
        self.assertFalse(lcd.pending())
    def test_cannot_send_arbitrary_data(self):
        for bad in (dict(mode='SetVideo'),dict(panel='bogus'),dict(panel='cpu',pwm=0)):
            with self.assertRaises(ValueError):self.session.apply(bad)
        self.assertFalse(self.writes)
    def test_wrong_device(self):
        self.count=3
        with self.assertRaises(ValueError):self.session.apply(p.sensor_item('cpu'))
        self.assertFalse(self.writes)
    def test_follow_fullscreen_then_return(self):
        """Exercita a decisão do Studio até o transporte simulado, com o GIF original."""
        import time
        from types import SimpleNamespace
        from uuid import uuid4
        from unittest.mock import Mock
        from slstudio import daily,library,profiles
        app=SimpleNamespace(out=SimpleNamespace(),effect=Mock(),clip=Mock(),lcd=Mock(),on_fan=Mock(),
                            src=Mock(),pref=SimpleNamespace(mode=0))
        app.clip.busy.return_value=app.on_fan.busy.return_value=app.lcd.active.return_value=False
        host=daily.Daily(app)
        host.catalog=library.Catalog(self.root/'colecao')
        host.live=p.Live(host.catalog.root)
        host.preview=Mock()
        host.last=profiles.Switch(delay=0)
        full,normal=str(uuid4()),str(uuid4())
        host.catalog.bind(full,library.Choice('orbita',5))
        host.catalog.bind(normal,library.Choice('cpu',3))
        def signal(on,valid=True):
            host.watch.state=profiles.Profiles((
                profiles.Profile(full,'DisplayLED - Fullscreen','Tela',on,(3,0)),
                profiles.Profile(normal,'All White','Base',True,(5,3))),valid)
            host.read_selection()
        def verify(card,count):
            until=time.monotonic()+3
            while host.live.busy() and host.live.count<count and time.monotonic()<until:
                host.live.stop_event.wait(.02)
            self.assertEqual(host.live.count,count,host.live.status)
            self.assertEqual(host.live.playing.id,card)
            self.assertEqual(len(self.writes),count)
        signal(False)
        host.live.start(host.catalog.cards[host.choice.card])
        try:
            verify('cpu',1)
            signal(True,False)
            self.assertEqual(host.choice.card,'cpu')
            signal(True)
            for _ in range(60):host.read_selection()
            verify('orbita',2)
            self.assertEqual(app.out.style(),5)
            signal(False)
            verify('cpu',3)
            self.assertEqual(app.out.style(),3)
        finally:
            host.live.stop()
            host.live.worker.join(3)
            host.close()
        self.assertEqual(host.live.phase,'idle',host.live.status)
        self.assertEqual([x['MediaType'] for x in self.writes],[4,3,4,2])
        self.assertEqual(lcd.read_setting()[1],self.original)
        self.assertFalse(lcd.pending())
if __name__=='__main__':unittest.main()
