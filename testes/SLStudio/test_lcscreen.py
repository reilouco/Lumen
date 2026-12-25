"""Sessão local totalmente simulada. Nenhum acesso a USB, rádio ou serviço."""
import base64
from contextlib import ExitStack, nullcontext
import gzip
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
from urllib.parse import parse_qs,urlsplit

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'outputs'))
from slstudio import lcscreen as lcd,media,sync
from slstudio.state import State

USB=r'usb\vid_1cbe&pid_0005\FAKE'
class Environment(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        home=self.root/'Visor'
        self.li=self.root/'fake'
        self.entries=self.li/'device'/'unit'
        self.entries.mkdir(parents=True)
        for obj,name,value in (
            (lcd,'HOME',home),(lcd,'RECEIPT',home/'voltar.json'),
            (lcd,'REGISTER',self.root/'placa.json'),(lcd,'LI',self.li),
            (lcd,'present_devices',lambda:dict(tx=1,rx=1,lcd=1)),
            (lcd,'singleton',lambda *a:nullcontext()),(lcd,'SECONDS',.015),
            (lcd.http.client,'HTTPConnection',self.connection),
            (lcd,'service_state',lambda name:'ativo')):
            stack.enter_context(patch.object(obj,name,value))
        self.writes=[]
        self.listing={USB:0x1031000}
        self.group=1
        self.count=1
        self.calls=[]
        self.lookups=0
        (self.li/'settings').mkdir()
        (self.li/'settings'/'common').write_bytes(gzip.compress(b'{"ServicePort":11021}'))
        self.serial='FAKE'
        self.src=self.li/'uploaded/wireless/gif/1/teste-ô.gif'
        self.src.parent.mkdir(parents=True)
        self.src.write_bytes(b'GIF89a')
        self.original={k:None for k in lcd.FIELDS}
        self.original.update(MediaType=2,Index=0,TotalBlock=1,Block=1,Sensor=dict(Style=5),
                            Rotate=3,SensorBackgroundPath={'Ring1':''},FilePath=str(self.src),
                            FileMD5=lcd.media_id(self.src),Horizontal=False,Info={},
                            ClockThemeStyle=0,SensorLoopTimeInterval=10)
        self.store('GroupLCD',{})
        self.select(self.original)
        self.hook=lambda cfg:True
        self.current_scene=media.Screen()
        self.player=lcd.Preview(None,lambda:self.current_scene)
        self.addCleanup(self.finish)
    def finish(self):
        self.player.stop()
        if self.player.worker:self.player.worker.join(5)
        self.assertFalse(self.player.busy())

    def store(self,kind,data):
        d=dict(Type=kind,DeviceID='SLV3-LCD-Controller',Data=data)
        (self.entries/(kind+'.0')).write_bytes(gzip.compress(json.dumps(d).encode('utf-8')))
    def select(self,cfg):
        self.store('SingleLCD',{self.serial:cfg})
    def connection(self,host,port,timeout):
        self.assertEqual((host,port,timeout),('localhost',11021,3.))
        def request(method,path,raw,headers):
            self.assertEqual(method,'POST')
            if path=='/?action=SyncControllerList':
                self.assertEqual((headers,raw),({'Content-Type':'text/plain'},b''))
                self.lookups+=1
                channel.body=json.dumps(self.listing).encode()
                return
            self.assertEqual(headers,{'Content-Type':'application/json'})
            q=parse_qs(urlsplit(path).query)
            self.assertEqual(set(q),{'action','devicePath','type'})
            self.assertEqual(q['action'],['Device'])
            self.assertEqual(base64.b64decode(q['devicePath'][0]).decode(),USB)
            op=q['type'][0]
            self.calls.append(op)
            payload=json.loads(raw)
            if op=='GetGroupCount':
                self.assertEqual(payload,1)
                result=self.count if self.group==payload else 0
            else:
                self.assertEqual(op,'SetVideo')
                self.assertTrue(lcd.pending())
                self.assertEqual(set(payload),{'LcdIndex','Position','Data'})
                self.assertEqual((payload['LcdIndex'],payload['Position']),(1,[2]))
                cfg=payload['Data']
                self.assertEqual(set(cfg),lcd.FIELDS)
                self.assertEqual(cfg['FileMD5'],lcd.media_id(cfg['FilePath']))
                if cfg['MediaType']==3:
                    path=Path(cfg['FilePath'])
                    self.assertTrue(path.is_file())
                    self.assertEqual(path.parent,lcd.HOME)
                    self.assertEqual(cfg,dict(self.original,MediaType=3,FilePath=str(path),FileMD5=lcd.media_id(path)))
                else:self.assertEqual(cfg,self.original)
                self.writes.append(cfg)
                self.select(cfg)
                result=self.hook(cfg)
            channel.body=json.dumps(result).encode()
        channel=SimpleNamespace(request=request,close=lambda:None,getresponse=lambda:SimpleNamespace(
            status=200,read=lambda limit:channel.body[:limit]))
        return channel
    def play(self,success=True,**kw):
        self.player.start(**kw)
        self.player.worker.join(10)
        self.assertFalse(self.player.busy())
        self.assertEqual(self.player.phase,'done' if success else 'error',self.player.status)
        return self.player.status
    def restored(self):
        self.assertEqual([x['MediaType'] for x in self.writes],[3,2])
        self.assertEqual(lcd.read_setting(),(self.serial,self.original))
        self.assertFalse(lcd.pending())
        self.assertFalse(list(lcd.HOME.glob('*.mp4')))
        self.assertEqual(self.src.read_bytes(),b'GIF89a')
    def reserve(self):
        lcd.location()
        slot=lcd.movie_path('sl-'+'a'*32+'.mp4')
        slot.write_bytes(b'clip')
        display=lcd._Display()
        display.remember(slot)
        return display,slot

class Transactions(Environment):
    def test_default_demo(self):
        def verify(cfg):
            if cfg['MediaType']==3:self.assertEqual(lcd.checksum(Path(cfg['FilePath'])),lcd.DEMO_SHA)
            return True
        self.hook=verify
        self.assertIn('confirmou',self.play())
        self.restored()
        self.assertEqual(len([s for s in self.calls if s=='SetVideo']),2)
    def test_failure_after_sent(self):
        def lost_reply(cfg):
            if cfg['MediaType']==3:raise TimeoutError()
            return True
        self.hook=lost_reply
        self.play(False)
        self.restored()
    def test_restoration_refused_then_recover(self):
        def refuse(cfg):
            if cfg['MediaType']==2:
                self.select(self.writes[0])
                return False
            return True
        self.hook=refuse
        self.assertIn('Restaurar GIF',self.play(False))
        self.assertTrue(lcd.pending())
        self.assertTrue(Path(self.writes[0]['FilePath']).is_file())
        with self.assertRaises(ValueError):self.player.start()
        self.hook=lambda cfg:True
        self.assertIn('confirmou',self.play(recover=True))
        self.assertEqual([x['MediaType'] for x in self.writes],[3,2,2])
        self.assertFalse(lcd.pending())
        self.assertFalse(list(lcd.HOME.glob('*')))
    def test_interruption_after_service_accepts(self):
        def cancel(cfg):
            self.player.stop()
            return True
        self.hook=cancel
        with patch.object(lcd,'SECONDS',150):
            self.play()
        self.restored()
    def test_keep_manual_selection(self):
        other=dict(self.original,FilePath='outro.gif')
        def change(cfg):
            if cfg['MediaType']==3:self.select(other)
            return True
        self.hook=change
        self.assertIn('mantida',self.play())
        self.assertEqual(lcd.read_setting()[1],other)
        self.assertEqual(len(self.writes),1)
        self.assertFalse(lcd.pending())
    def test_manual_selection_during_check(self):
        display,slot=self.reserve()
        self.assertTrue(display.show(lambda:False))
        changed=dict(self.original,Rotate=1)
        def switch():
            self.select(changed)
            return 1
        display._count=switch
        self.assertIn('mantida',display.restore())
        self.assertEqual(lcd.read_setting()[1],changed)
        self.assertEqual(len(self.writes),1)
    def test_keep_edited_clip(self):
        def modify(cfg):
            if cfg['MediaType']==3:Path(cfg['FilePath']).write_bytes(b'editado')
            return True
        self.hook=modify
        self.play()
        self.assertEqual(Path(self.writes[0]['FilePath']).read_bytes(),b'editado')
    def test_no_overwrite_while_composing(self):
        def record(path,scene):
            path.write_bytes(b'clip')
            self.select(dict(self.original,Rotate=1))
            return True
        self.player.recording=record
        self.play(False)
        self.assertFalse(self.writes)
        self.assertFalse(list(lcd.HOME.glob('*')))
    def test_cancel_before_send(self):
        d,path=self.reserve()
        self.assertFalse(d.show(lambda:True))
        self.assertFalse(d.submitted)
        d.restore()
        self.assertFalse(path.exists())
        self.assertFalse(self.writes)
    def test_original_changed(self):
        d,path=self.reserve()
        self.src.write_bytes(b'GIF89b')
        with self.assertRaises(ValueError):d.show(lambda:False)
        self.assertFalse(self.writes)
    def test_file_replaced_after_recording(self):
        d,path=self.reserve()
        path.write_bytes(b'changed')
        with self.assertRaises(ValueError):d.show(lambda:False)
        d.restore()
        self.assertTrue(path.exists())
        self.assertFalse(self.writes)
    def test_no_surprise_start_or_recovery(self):
        self.assertFalse(self.writes or self.calls or self.player.busy())
        with self.assertRaises(ValueError):self.player.start(recover=True)
        for scene in (media.Screen(face=2),media.Screen(face=4),media.Screen(face=3),media.Screen(face=6)):
            with self.assertRaises(ValueError):self.player.start(scene=scene)
        self.assertFalse(self.writes or self.calls)
    def test_board_lock_and_liveness(self):
        hw=State(devices=(1,1,1),services=True,board='2 fios',vals=media.Values(rpm=1100),updated=7.)
        self.assertTrue(lcd.available(hw,9.95))
        self.assertFalse(lcd.available(hw,10.))
        self.assertFalse(lcd.available(hw,6.99))
        lcd.REGISTER.touch()
        self.assertFalse(lcd.available(hw,7.))
        with self.assertRaises(ValueError):self.player.start()
        self.assertFalse(self.writes or self.calls)
    def test_other_serial_or_duplicate_group(self):
        self.serial='WRONG'
        self.select(self.original)
        self.play(False)
        self.serial='FAKE'
        self.select(self.original)
        self.group=2
        self.play(False)
        self.group=1
        self.count=True
        self.play(False)
        self.count=2
        self.play(False)
        self.count=1
        self.listing[USB+'B']=0x1031000
        self.play(False)
        self.assertFalse(self.writes)
    def test_reject_other_lcd_contexts(self):
        for pair in (dict(Sensor=None),dict(MediaType=3),dict(Rotate=5),dict(Index=1),
                     dict(Sync=True),dict(HiddenField=True),dict(SensorBackgroundPath={'a':'xy'}),
                     dict(FilePath='new.gif'),dict(FileMD5=''),dict(NamedPipeName='test')):
            with self.assertRaises(ValueError):lcd.gif_path(dict(self.original,**pair))
        self.store('GroupLCD',{'X':{}})
        self.play(False)
        self.assertFalse(self.writes)
    def test_no_broad_writes(self):
        d,path=self.reserve()
        data=dict(LcdIndex=1,Position=[2],Data=self.original)
        size=len(self.calls)
        for kind,payload in (('FanLightingSetting',{}),('SetFanSpeed',{}),('SetBrightness',{}),
                             ('SetVideo',dict(data,Position=[1])),('SetVideo',dict(data,LcdIndex=2)),
                             ('SetVideo',dict(data,Data=dict(self.original,Rotate=0)))):
            with self.assertRaises(ValueError):d._post(kind,payload)
        self.assertEqual(len(self.calls),size)
    def test_path_constraints_and_malformed_receipt(self):
        for name in ('..//x.mp4','sl-'+'a'*31+'.mp4','sl-'+'a'*32+'.mp4.exe'):
            with self.assertRaises(ValueError):lcd.movie_path(name)
        d,path=self.reserve()
        r=d.receipt()[0]
        for update in (dict(sn='other'),dict(version=2),dict(clip='../foo.mp4'),dict(mp4_sha=None),dict(extra=1)):
            lcd.atomic(lcd.RECEIPT,dict(r,**update))
            with self.assertRaises(ValueError):d.restore()
        self.assertFalse(self.writes)
        self.assertTrue(path.is_file())
    def test_snapshot_matches_selection(self):
        r=media.Renderer.__new__(media.Renderer)
        r.options=lambda:self.current_scene
        r.revision=7
        r._rendered=(self.current_scene,7,('anterior',1,1,''))
        self.assertEqual(r.snapshot[0],'anterior')
        self.current_scene=media.Screen(face=6)
        self.assertIsNone(r.snapshot[0])
        self.current_scene=media.Screen()
        r.revision=8
        self.assertIsNone(r.snapshot[0])

if __name__=='__main__':unittest.main()

