"""Cenários da troca de receptor. Não abre nenhuma interface do computador."""
from pathlib import Path
import sys,threading,unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import radio as r,wire
from slguard.protocol import Unsafe,SL_TYPE,Binding
MASTER=b'Master'
FAN=b'NewSL1'
FREE=bytes(6)

def row(addr=FAN,owner=MASTER,channel=8,slot=1,flags=0x30,model=SL_TYPE,clock=701):
    return (addr+owner+bytes([channel,slot])+clock.to_bytes(4,'big')+bytes([0,1])+b'RGB!'+
            model+bytes([flags|6,254])+bytes(6)+bytes([255]*4+[3,28]))
def reply(*items):return bytes([16,len(items),0,0])+b''.join(items)

class PairCheck(unittest.TestCase):
    def reject(self,raw,reason,master=MASTER):
        tx,rx=Mock(),Mock()
        rx.query.return_value=raw
        with self.assertRaisesRegex(Unsafe,reason) as error:
            r.board_run(tx,rx,master,Mock(),Mock(),threading.Event())
        rx.query.assert_called_once_with(r.RX_QUERY,512)
        self.assertEqual(tx.mock_calls,[])
        self.assertLess(len(str(error.exception)),145)
        self.assertNotIn(FAN.decode(),str(error.exception))
        self.assertNotIn(MASTER.decode(),str(error.exception))
    def test_unpaired_or_different_master(self):
        self.reject(reply(),'não detectou')
        foreign=row(owner=b'Other1')
        self.reject(reply(foreign),'outro dongle')
        self.reject(reply(row(owner=FREE,slot=0,channel=0)),'sem vínculo')
        self.reject(reply(foreign,row(addr=b'NewSL2',owner=FREE)),'Mais de uma')
    def test_no_guess_on_broken_record(self):
        free=row(owner=FREE)
        for raw in (reply(free)[:-1],reply(free)+bytes(512),bytes([16,11,0,0])+free*11,
                    b'\x11\x01\0\0'+free):
            self.reject(raw,'inválida')
        self.reject(reply(free[:-1]+b'!'),'incompleto')
        self.reject(reply(row()),'dongle inválida',FREE)
        for bad in (row(owner=FREE,clock=0),row(owner=FREE,addr=FREE),row(owner=b'\xff'*6),
                    row(owner=FREE,model=bytes(4)),row(owner=FAN)):
            self.reject(reply(bad),'Confirme o vínculo')
    def test_only_one_bound_lcd_with_pwm_and_fg(self):
        new=row(channel=17,slot=2)
        self.assertEqual(r.identify(reply(new),MASTER).who,Binding(FAN,MASTER,17,2))
        self.assertEqual(r.identify(reply(row(addr=b'NewSL2',owner=FREE),new),MASTER).who.fan,FAN)
        self.reject(reply(new,row(addr=b'NewSL2')),'única SL')
        self.reject(reply(new,row(owner=FREE)),'duplicatas')
        for flags in (0,0x10,0x20,0x40,0x70):
            self.reject(reply(row(flags=flags)),'PWM e FG')
    def test_animated_old_file_does_not_authorize_replacement(self):
        data=r.identify(reply(row()),MASTER)
        local=wire.Effect.live(((7,18,6),)*40)
        tx=Mock()
        with patch.object(wire.Effect,'from_disk',side_effect=Unsafe('Cena animada')), \
             patch.object(wire.Effect,'from_local',return_value=local):
            with self.assertRaises(r.NewScene) as e:
                r.board_scene(tx,Mock(),data,None,threading.Event(),Mock())
            self.assertEqual(e.exception.offer.replacement,local)
            self.assertEqual(tx.mock_calls,[])

if __name__=='__main__':unittest.main()
