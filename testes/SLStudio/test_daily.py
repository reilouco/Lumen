"""Roteamento diário. Nenhuma escrita USB nem chamada ao serviço real."""
import base64, json, sys, tempfile, time, unittest
from unittest.mock import patch, Mock
from pathlib import Path
from dataclasses import replace
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slstudio import sync as y, service as s, radio, display
from slstudio.state import State,Preferences
from slstudio.routing import route
from slguard.protocol import Binding,Unsafe,SL_TYPE
from slguard.board import save_report
from copy import deepcopy

class Daily(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/'placa.json'
        self.enterContext(patch.object(y,'REGISTER',self.file))
        self.tx=self.enterContext(patch.object(radio,'coordinated_output',side_effect=AssertionError))
        self.direct=self.enterContext(patch.object(radio,'board_output'))
        self.zone=self.enterContext(patch.object(y,'service_output'))
        self.out=y.LightingOutput(Mock(),Mock())
    def test_refuse_all_old_modes_and_bad_types(self):
        for mode,auth in [(2,'curva'),(2,'livre'),(False,None),(True,None),(3,None),(0,'curva'),(1,'livre')]:
            with self.assertRaises(Unsafe):self.out.start(mode,authorized_mode=auth)
            self.out.authorized_mode=auth
            with self.assertRaises(Unsafe):self.out.deliver(mode,False)
        self.tx.assert_not_called();self.zone.assert_not_called();self.direct.assert_not_called()
    def test_commit_and_recheck(self):
        with self.assertRaises(Unsafe):self.out.start(1)
        self.out.start(0)
        self.out.thread.join(1)
        self.zone.assert_called_once()
        save_report(self.file)
        for mode in (0,1):
            with self.assertRaises(Unsafe):self.out.start(mode)
        save_report(self.file,(1900,1410,1890,1850,54.))
        with self.assertRaises(Unsafe):self.out.start(0,recover=True)
        self.out.start(1)
        self.out.thread.join(1)
        self.direct.assert_called_once()
        self.tx.assert_not_called()
        save_report(self.file)
        with self.assertRaises(Unsafe):self.out.deliver(1,False)
    def test_matrix(self):
        for board in ('2 fios','4+2 pendente','4+2 validado','Verificar cabo','consultando','indisponível'):
            for tx,rx in ((0,0),(1,1),(1,0),(0,1),(2,2)):
                for lcd in (0,1,2):
                    for lc in (True,False,None):
                        hw=State((tx,rx,lcd),lc,board,updated=10.)
                        r=route(hw,10.5)
                        self.assertEqual(r.lights,(tx,rx)==(1,1) and
                                         ((board=='2 fios' and lc is True) or (board=='4+2 validado' and lc is False)))
                        self.assertEqual(r.lcd,board=='4+2 validado' and lc is False and lcd==1)
                        self.assertIn(r.mode,(0,1))
                        self.assertFalse(r.report()['comandos_de_motor'])
                        for now in (9.99,14.01):
                            self.assertFalse(route(hw,now).lights or route(hw,now).lcd)
    def test_lcd_does_not_inherit_experimental_mode(self):
        power=Mock(mode=2,state=y.Snapshot(alarm=False,rpm=1900,temp=43.,thermal=True,stamp=time.monotonic()))
        with patch.object(display,'REGISTER',self.file),patch.object(display,'inventory',side_effect=AssertionError):
            with self.assertRaises(ValueError):display.ready(power)

class OnlyLight(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p=Path(temp.name)
        self.file=p/'placa.json'
        self.fan=object.__new__(s.LightingOnlyFan)
        self.b=Binding(bytes(range(1,7)),bytes(range(11,17)),16,1)
        self.fan.mac=self.b.fan.hex()
        self.fan.key='test'
        enc=lambda b:base64.b64encode(b).decode()
        self.state=dict(MacStr=self.fan.mac,MasterMacStr=self.b.master.hex(),mac_addr=enc(self.b.fan),
                   master_mac_addr=enc(self.b.master),target_master_mac_addr=enc(self.b.master),
                   GroupName='SL W_LCDG1',bind_to_master=True,FanNum=1,fan_num=1,LedNum=40,
                   dev_type=0,BindLcd=[True,False,False,False],DevSize=[120],RecType=[20],fans_type=enc(SL_TYPE),
                   channel=16,rx_type=1,target_channel=16,target_rx_type=1,Speeds=[1110],
                   IsPWMLineOn=False,IsFGOn=False,IsSyncLineOn=False,IsSyncMbLight=False)
        self.services='ativo'
        self.mb=False
        self.dev=dict(tx=1,rx=1,lcd=1)
        self.enterContext(patch.multiple(s,REGISTER=self.file,get_binding=lambda:self.b,
                             service_state=lambda n:self.services,present_devices=lambda:self.dev))
        self.enterContext(patch.object(s.old,'LEGACY',p/'anterior.json'))
        self.log=[]
        self.enterContext(patch.object(s.old.Fan,'request',side_effect=self.reply))
        self.base=dict.fromkeys(s.LIGHT_FIELDS,0)
        self.base.update(Scope=1,SLV3Mode=3,MacStr=self.fan.mac,FanCount=1,LedNum=40,Brightness=64,
                         Color=[dict(A=255,R=32,G=28,B=114)])
    def reply(self,params,data=None):
        k=params.get('type',params['action'])
        if k=='FanGroupStatus':return [self.state]
        if k=='GetMotherboardRPMSync':return self.mb
        if k=='GetThermalAlertSettings':return {item:{'IsEnabled':False} for item in ('Cpu','Gpu')}
        if k=='SystemResource':return {}
        self.log.append((k,data))
        return True
    def test_two_zones_and_original(self):
        for command in s.commands([self.base],((90,122,103),(8,12,16)))+[self.base]:
            self.assertTrue(self.fan.apply(command))
        self.assertEqual([k for k,_ in self.log],['FanLightingSetting']*3)
        self.assertEqual([v['Scope'] for _,v in self.log],[1,0,1])
    def test_mb_only_lighting(self):
        import base64
        self.mb=True
        raw=base64.b64encode(bytes((105,)*4)).decode()
        self.state.update(PWMS=[105],fans_pwm=raw,target_fans_pwm=raw)
        self.assertTrue(self.fan.apply(self.base))
        self.state['PWMS']=[6]
        with self.assertRaises(Unsafe):self.fan.apply(self.base)
        self.assertEqual([k for k,_ in self.log],['FanLightingSetting'])
    def test_forbidden_requests(self):
        for cmd in ('FanRPMSetting','FanSpeedSetting','SetMotherboardRPMSync','SetLCD','FanLightingSettingAndPWM'):
            with self.assertRaises(Unsafe):self.fan.request(dict(action='Device',devicePath='test',type=cmd),self.base)
            with self.assertRaises(Unsafe):self.fan.request(dict(action=cmd),{})
        for change in (dict(FanCount=2),dict(MacStr='other'),dict(Scope=9),dict(PWM=80),
                       dict(LedNum=41),dict(Speed=True),dict(Color=[dict(A=255,R=0,G=0,B=0,PWM=0)])):
            with self.assertRaises(Unsafe):self.fan.apply(dict(self.base,**change))
        self.assertEqual(self.log,[])
    def test_instant_wiring_and_owner_guard(self):
        for key in ('IsPWMLineOn','IsFGOn','IsSyncLineOn','IsSyncMbLight','target_channel','Speeds'):
            old=self.state[key]
            self.state[key]=[0] if key=='Speeds' else True
            with self.assertRaises(Unsafe):self.fan.apply(self.base)
            self.state[key]=old
        self.services='parado'
        with self.assertRaises(Unsafe):self.fan.apply(self.base)
        self.services='ativo';self.mb=True
        with self.assertRaises(Unsafe):self.fan.apply(self.base)
        self.mb=False;self.dev.update(rx=0)
        with self.assertRaises(Unsafe):self.fan.apply(self.base)
        self.dev.update(rx=1)
        save_report(self.file)
        with self.assertRaises(Unsafe):self.fan.apply(self.base)
        self.assertEqual(self.log,[])
if __name__=='__main__':unittest.main()
