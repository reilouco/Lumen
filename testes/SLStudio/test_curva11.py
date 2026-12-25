"""Regras do editor, contrato do serviço e retomada da ventilação em memória."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import native_link as lk,fan_curve as fc,fan_status
from slguard.protocol import Unsafe
from test_curva10 import wire

def report(phase=3,temp=7013,guard=70,duty=179,stage=0,remaining=0,points=fc.DEFAULT):
    s=wire(temp,guard,60,duty,duty,(100*duty+127)//255,phase)
    return b'SLRB'+s[4:]+fc.encode(points)+bytes((stage,remaining,0,0))
def read(data):
    return lk.unpack(data,0,extended=True,sensor=True,motion=True,feedback=True,
                     rx=True,detail=True,pages=True,pulse=True,curve=True,editable=True)

class Protection11(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(lk,'tick_ms',return_value=22123))
        self.enterContext(patch.object(lk,'EDITION11',True))
    def test_nodes(self):
        for nodes in [fc.DEFAULT,((25,40),(80,100)),((70,100),(80,100)),
                      ((42,44),(58,45),(68,70),(75,84),(80,100))]:
            self.assertEqual(fc.decode(fc.encode(nodes)),nodes)
            for c,p in nodes:self.assertEqual(fc.percent(nodes,c),p)
            values=[fc.percent(nodes,i/8) for i in range(40,700)]
            self.assertEqual(values,sorted(values))
            self.assertTrue(all(40<=v<=100 for v in values))
        self.assertEqual(fc.percent(fc.DEFAULT,71.625),75)
        self.assertEqual(fc.percent(fc.DEFAULT,79.875),99)
        a=fc.DEFAULT
        for size in (8,9,10):
            a=fc.insert(a);self.assertEqual(len(a),size)
        with self.assertRaises(Unsafe):fc.insert(a)
        self.assertIn((62,54),fc.insert(fc.DEFAULT,62))
        self.assertEqual(fc.adjust(fc.DEFAULT,4,50,5)[4],(66,60))
        self.assertEqual(fc.adjust(fc.DEFAULT,5,81,1)[5],(79,96))
        self.assertEqual(fc.adjust(fc.DEFAULT,6,54,23),fc.DEFAULT)
    def test_reject(self):
        for bad in [(),((80,100),),((45,39),(80,100)),((30,50),(42,41),(80,100)),((70,59),(80,100)),
                    ((44,40),(44,41),(80,100)),((45,False),(80,100)),((55,75),(80,99)),((46,78),(81,100))]:
            with self.assertRaises(Unsafe):fc.encode(bad)
        for msg in [bytes(24),fc.encode(fc.DEFAULT)[:-1],bytes(25),fc.encode(fc.DEFAULT)[:-1]+b'\x01']:
            with self.assertRaises(Unsafe):fc.decode(msg)
    def test_config(self):
        self.assertEqual(len(fc.request()),64)
        self.assertEqual(len(fc.request(fc.DEFAULT,fc.DEFAULT)),64)
        payload=bytearray(b'SLC1'+bytes(4)+fc.encode(fc.DEFAULT)+bytes(32))
        self.assertEqual(fc.reply(bytes(payload)).points,fc.DEFAULT)
        for code in (1,2,3,4,65):
            payload[4]=code
            with self.assertRaises(Unsafe):fc.reply(bytes(payload))
    def test_thermal(self):
        self.assertTrue(lk.Pipe(142,'servico').editable)
        self.assertFalse(lk.Pipe(142,'servico',curve=True).editable)
        hot=read(report(6,8200,100,255,1,30))
        self.assertFalse(hot.ready)
        self.assertIn('78 °C',fan_status.view(hot).note)
        recovering=read(report(3,7600,100,255,2,18))
        self.assertTrue(recovering.ready and recovering.confirmed_relay)
        self.assertIn('1,8 s',fan_status.view(recovering).note)
        fall=read(report(3,6800,88,224,3))
        self.assertIn('gradual',fan_status.view(fall).note)
        self.assertEqual(fall.points,fc.DEFAULT)
        self.assertTrue(read(report()).ready)
        for b in [report()[:-1],report()+b'\0',report()[:-4]+b'\4\0\0\0',
                  report()[:-3]+b'\xff\0\0',report(3,7300,100,179)]:
            with self.assertRaises(Unsafe):read(b)
if __name__=='__main__':unittest.main()
