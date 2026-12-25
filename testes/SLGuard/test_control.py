from __future__ import annotations
from dataclasses import replace
from pathlib import Path
import math
import csv
import json
import sys
import unittest
from unittest.mock import patch, call
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard.policy import *
from slguard.protocol import *
from slguard.engine import Temperature, Controller
if sys.platform == 'win32':
    from slguard import windows

b = Binding(bytes([1,2,3,4,5,6]), bytes([7,8,9,10,11,12]), 8, 1)


def raw(flags=0, tick=100, rpm=1897, pwm=255):
    record = (b.fan+b.master+bytes([8,1])+tick.to_bytes(4,'big')+bytes([0,1]) + b'RGB!' +
        SL_TYPE+bytes([flags|(rpm>>8), rpm&255]) + bytes(6)+bytes([pwm]*4+[3,28]))
    return b'\x10\x01\0\0'+record


def sample(at=0., temp=47., rpm=1898, echo=255):
    return Sample(temp, at, rpm, at, echo)


def ready():
    g = Guard(Route.RADIO)
    for i in range(6):
        res = g.update(sample(i/2),i/2)
    assert res.ready and res.write==100
    return g


class TestPolicy(unittest.TestCase):
    def test_points_and_monotonic(self):
        for x,y in POINTS:
            self.assertEqual(curve(x), y)
        vals=[curve(i/10) for i in range(50,1151)]
        self.assertEqual(vals, sorted(vals))
        self.assertEqual(min(vals), 60)
        self.assertEqual(max(vals),100)
        self.assertEqual([curve(x) for x in (47.,55,60,65,68,70,89)], [67,75,84,92,97,100,100])

    def test_non_numeric(self):
        for t in (None, float('nan'), math.inf, -math.inf, 0, '45', False, -1, 200):
            self.assertEqual(curve(t), 100)
            self.assertTrue(ready().update(sample(3,t),3).fault)

    def test_board_does_not_write(self):
        for mode in [Route.BOARD, Route.MONITOR]:
            g=Guard(mode)
            for s in [sample(),None,sample(1,85),sample(0,47,0),sample(3,50)]:
                self.assertIsNone(g.update(s, 3).write)
            self.assertIsNone(g.latch('desligado').write)
        with self.assertRaises(ValueError):
            Guard('radio')

    def test_fault_latches(self):
        for item in (None, sample(3,80), sample(3,0), sample(3,49,0),
                     sample(3,echo=-1), replace(sample(3),received=0),
                     replace(sample(3),paired=False), replace(sample(3),measured=0),
                     replace(sample(3),is_old=False), replace(sample(3),received=1.5),
                     replace(sample(3),measured=1.5), sample(3,echo=None),
                     replace(sample(3),measured=5)):
            g=ready()
            d=g.update(item,3)
            self.assertTrue(d.fault,d)
            self.assertEqual(d.write,100)
            self.assertTrue(g.update(sample(3.5),3.5).fault)
            self.assertEqual(g.update(sample(4),4).write,100)

    def test_suspend_resume(self):
        for jump in (5,60,3600,24000):
            g=ready()
            self.assertTrue(g.update(sample(jump),jump).fault)

    def test_no_stale_success(self):
        g=Guard(Route.RADIO)
        for i in range(20):
            d=g.update(sample(i/2,47,1000,130), i/2)
            self.assertEqual(d.write,100)
        self.assertTrue(d.fault)
        g=Guard(Route.RADIO)
        for i in range(20):d=g.update(sample(), i/2)
        self.assertTrue(d.fault)

    def test_unresponsive_duty_or_rpm(self):
        for rpm,pwm in ((1800,127),(1050,255)):
            g=ready()
            for i in range(6,15):
                d=g.update(sample(i/2,71,rpm,pwm),i/2)
            self.assertTrue(d.fault)
            self.assertEqual(d.write,100)

    def test_stalled_temperature(self):
        g=ready()
        prev=100
        for i in range(6,100):
            d=g.update(sample(i/2,47,round(19*prev),duty_byte(prev)), i/2)
            prev=d.write
        self.assertTrue(d.fault)
        self.assertIn('invariável',d.reason)

    def test_thermal_hold_and_slew(self):
        g=ready()
        prev=100
        for i in range(6,40):
            d=g.update(sample(i/2,40,round(19*prev),duty_byte(prev)),i/2)
            self.assertFalse(d.fault)
            self.assertLessEqual(prev-d.write, 2)
            prev=d.write
        self.assertEqual(prev,60)
        d=g.update(sample(20,70,1140,153),20)
        self.assertEqual(d.write,100)
        for i in range(41,58):
            self.assertEqual(g.update(sample(i/2,67),i/2).write,100)
        self.assertEqual(g.update(sample(29,60),29).write,100)

    def test_board_evidence(self):
        a=BoardCheck(1900,1430,1890,1905,50.,True,True,True,True)
        self.assertTrue(board_result(a)[0])
        for k,v in dict(full=1000,medium=1851,back=1050,cold=1100,hottest=65.,
                        no_usb_dongle=False,no_lconnect=False,confirmed_rotor=False,board_pwm=False).items():
            self.assertFalse(board_result(replace(a,**{k:v}))[0],k)

    def test_real_recording(self):
        path=HERE.parent/'metrics'/'sl-mb-teste-182743.csv'
        with path.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows),20)
        self.assertGreaterEqual(max(int(r['rpm']) for r in rows),1800)
        end=rows[-1]
        self.assertGreater(int(end['cpu_fan'])-int(end['rpm']),700)
        g=Guard(Route.MONITOR)
        for r in rows:
            at=float(r['s'])
            s=sample(at,float(r['cpu']),int(r['rpm']),int(r['speed']))
            result=g.update(s, at)
            self.assertEqual(s.rpm,int(r['rpm']))
            self.assertIsNone(result.write)
            self.assertFalse(result.fault)
        g=Guard(Route.RADIO)
        for i in range(20):
            d=g.update(sample(i/2,42.5,int(end['rpm']),int(end['speed'])),i/2)
        self.assertFalse(d.ready)
        self.assertTrue(d.fault)


class TestWire(unittest.TestCase):
    def test_exact_bytes(self):
        parts=speed(b,100)
        validate_frames(b,parts,True)
        self.assertEqual(parts[0][:25].hex(),'1000080112100102030405060708090a0b0c010801ffffffff')
        self.assertEqual(len(parts),4)
        self.assertEqual([x[:4] for x in parts],[bytes([16,i,8,1]) for i in range(4)])
        self.assertEqual(speed(b,60)[0][21:25],b'\x99'*4)
        with self.assertRaises(Unsafe):
            validate_frames(b,speed(b,99),True)
        for p in (59,6,0,-1,None,101,255,60.0):
            with self.assertRaises(ValueError):speed(b,p)

    def test_clock(self):
        frames=clock_packet(b)
        validate_frames(b,frames,True)
        self.assertEqual(frames[0][:6],bytes([16,0,8,255,18,20]))
        self.assertEqual(frames[0][18:],bytes([20])*46)
        raw=b''.join(x[4:] for x in frames)
        self.assertEqual(raw,b'\x12\x14'+bytes(6)+b.master+b'\x14'*50+bytes(176))
        validate_frames(b,frames,False)
        # O formato anterior com temperatura e data deve falhar na barreira final.
        mixed=bytearray(raw)
        mixed[14:64]=bytes(50)
        mixed[14]=47
        mixed[46:53]=bytes.fromhex('07ea0c13130000')
        for locked in (True,False):
            with self.assertRaises(Unsafe):
                validate_frames(b,split(b,mixed,True),locked)
        for i in range(256):
            invalid=list(frames)
            pos=i//64
            packet=bytearray(invalid[pos])
            packet[i%64]^=1
            invalid[pos]=bytes(packet)
            with self.assertRaises(Unsafe):validate_frames(b,invalid,False)
        with self.assertRaises(TypeError):clock_packet(b, 47.3)


    def test_outgoing_allowlist(self):
        for p in [60,85,100]:
            frames=speed(b,p)
            for i in range(256):
                j=i//64
                array=bytearray(frames[j])
                array[i%64]^=1
                bad=list(frames)
                bad[j]=bytes(array)
                with self.assertRaises(Unsafe):validate_frames(b,bad,False)
        with self.assertRaises(Unsafe):
            validate_frames(b,clock_packet(b)[1:],False)

    def test_login(self):
        ok=b'\x11'+b.master+bytes([0,0,12,8,0,16])
        self.assertEqual(check_tx(ok,b),3080)
        for bad in (b'',ok[1:],ok[:9],ok[:7]+bytes(6),ok+b' '*80):
            with self.assertRaises(Unsafe):check_tx(bad,b)

    def test_tach_and_flags(self):
        for flags in range(0,256,16):
            r=parse_rx(raw(flags),b)
            self.assertEqual(r.rpm,1897)
            self.assertEqual(r.flags,flags)
            self.assertEqual(r.old_wiring,not flags)

    def test_bad_inventory(self):
        a=raw()
        for data in [b'',a[:-1],bytes(512),a[1:],
                     b'\x10\x02\0\0'+2*a[4:],a+bytes(513)]:
            with self.assertRaises(Unsafe):parse_rx(data,b)
        for idx in [0,1,4,10,16,17,22,23,28,29,30,31,34,45]:
            data=bytearray(a)
            data[idx]^=1
            with self.assertRaises(Unsafe):parse_rx(bytes(data),b)

    def test_sensor(self):
        path=HERE.parent/'metrics'/'sensor-sl-compare.csv'
        with path.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),20)
        prev=None
        for r in rows:
            event=dict(cpu='AMD Ryzen 5 5500',sensor='Core (Tctl/Tdie)',start=int(r['start_ms']),
                    end=int(r['end_ms']),index=int(r['id']),celsius=float(r['tctl']))
            now=(event['start']+int(r['age_ms']))/1000
            prev=Temperature.from_json(event,now,prev)
            self.assertLess(abs(prev.degrees-float(r['lc_cpu'])),.4)
        for key,bad in [('cpu','AMD'),('sensor','ACPI'),('index',-1),('end',1),('celsius',0),
                        ('celsius',math.inf),('start',event['end']+20)]:
            with self.assertRaises(Unsafe):Temperature.from_json(dict(event,**{key:bad}),now)
        with self.assertRaises(Unsafe): Temperature.from_json(event,now,prev)
        with self.assertRaises(Unsafe): Temperature.from_json(event,now+2)


class SimRadio:
    def __init__(self):
        self.identity=b
        self.pwm=137
        self.tick=100
        self.fixed=False
        self.confirmed=False
        self.fail=False
        self.writes=[]
    def read(self):
        if self.fail:raise TimeoutError('fim da resposta USB')
        if not self.fixed:self.tick+=800
        return parse_rx(raw(0,self.tick,round(1900*self.pwm/255),self.pwm),b)
    def confirm(self):self.confirmed=True
    def send(self,frames):
        assert self.confirmed
        validate_frames(b,frames,False)
        if frames[0][5] == 16:
            self.pwm=frames[0][21]
            self.writes.append(self.pwm)


class TestEngine(unittest.TestCase):
    def step(self,c,i,t=45):
        return c.read_step(Temperature(t,i/2,i),lambda:i/2)

    def test_clock_is_independent_of_temperature(self):
        radio=SimRadio()
        client=Controller(radio)
        seen=[]
        push=radio.send
        def send(frames):
            if frames[0][5]==20:seen.append(frames)
            push(frames)
        radio.send=send
        for i in range(16):
            self.step(client,i,44+(i%7))
        self.assertGreaterEqual(len(seen),3)
        self.assertTrue(all(f==clock_packet(b) for f in seen))

    def test_full_only(self):
        r=SimRadio()
        c=Controller(r)
        for i in range(21):self.step(c,i)
        self.assertGreaterEqual(c.confirmed_full,4)
        self.assertTrue(c.stop())
        self.assertEqual(set(r.writes),{255})
        with self.assertRaises(Unsafe):self.step(c,22)
        self.assertFalse(c.stop())

    def test_timeout_and_resume(self):
        for which in ['stale','usb','exit']:
            r=SimRadio()
            c=Controller(r,full_only=False)
            for i in range(41):self.step(c,i)
            self.assertLess(r.writes[-1],210)
            if which=='exit':c.stop()
            else:
                with self.assertRaises((Unsafe,TimeoutError)):
                    if which=='gap':self.step(c,90)
                    if which=='temp':self.step(c,41,0)
                    if which=='missing':c.read_step(None,lambda:20.5)
                    if which=='usb':
                        r.fail=True
                        self.step(c,41)
                    if which=='stale':
                        r.fixed=True
                        for i in range(41,46):self.step(c,i)
            self.assertTrue(c.done)
            self.assertEqual(r.writes[-1],255)

    def test_sensor_fault_keeps_running_high_until_manual_stop(self):
        for which in ['gap','temp','missing','hot','replay']:
            r=SimRadio()
            c=Controller(r,full_only=False)
            for i in range(41):self.step(c,i)
            self.assertLess(r.writes[-1],210)
            if which=='gap':_,d=self.step(c,90)
            if which=='temp':_,d=self.step(c,41,0)
            if which=='missing':_,d=c.read_step(None,lambda:20.5)
            if which=='hot':_,d=self.step(c,41,81)
            if which=='replay':_,d=c.read_step(Temperature(43,11.,40),lambda:20.5)
            self.assertTrue(d.fault)
            high=len(r.writes)
            self.assertEqual(r.writes[-1],255)
            for i in range(91,126):
                _,again=self.step(c,i,44)
                self.assertTrue(again.fault)
            self.assertGreater(len(r.writes),high+8)
            self.assertEqual(set(r.writes[high:]),{255})
            self.assertFalse(c.done)
            c.stop()

    def test_multiple_readiness(self):
        r=SimRadio()
        r.fixed=True
        c=Controller(r)
        with self.assertRaises(Unsafe):
            for i in range(7):self.step(c,i)
        self.assertFalse(r.writes)

    @unittest.skipUnless(sys.platform == 'win32','Windows')
    def test_no_open_when_contested(self):
        for svc in [('ativo','parado'),('ausente','transição')]:
            with patch.object(windows,'service_state',side_effect=svc),patch.object(windows,'_Port') as p:
                with self.assertRaises(Unsafe):windows.ExclusiveRadio(b).__enter__()
                p.assert_not_called()


if __name__ == '__main__':unittest.main()
