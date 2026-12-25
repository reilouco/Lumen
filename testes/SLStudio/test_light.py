"""Todas as operações de rádio usam dispositivos sintéticos."""
from pathlib import Path
import tempfile,unittest,random,subprocess,sys,struct,threading,base64,time
from dataclasses import replace
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'Aplicativo'),str(ROOT/'testes'/'SLGuard')]
from slstudio import radio as r,wire as w,service as s,sync as y,color as c,artemis as a
from slguard import session as live
from slguard.protocol import Binding,parse_rx,Unsafe,split,validate_frames,speed,clock_packet
import test_control as control
import test_continuous as continuous
from test_handoff import FakeReader,FakePort
b=control.b
original=w.Effect(b'RGB!',w.literal(bytes([12,36,26])*40),7700)
class Clock:
    def __init__(self):self.t=45.
    def __call__(self):return self.t
    def advance(self,n):self.t+=n

class TX:
    def __init__(self,*,allow_clock=False):
        self.allow_clock=allow_clock
        self.items=[]
        self.key=b'RGB!'
        self.clock=123
    def _out(self,f):
        self.items.append(f)
        if f[1]==3:
            pkt=b''.join(x[4:] for x in self.items[-4:])
            if self.allow_clock and f[3]==255:
                assert tuple(self.items[-4:])==clock_packet(b)
                return
            assert pkt[:14]==b'\x12\x20'+b.fan+b.master
            if pkt[18]==pkt[19]-1:self.key=pkt[14:18]
    def query(self,q,size,*,timed=False):
        assert q==bytes([17,b.channel])+bytes(62) and size==64
        reply=bytes([17])+b.master+(self.clock).to_bytes(4,'big')+bytes(2)
        stamp=time.monotonic()
        return (reply,stamp,stamp) if timed else reply
class RX:
    def __init__(self,tx):self.tx=tx
    def query(self,q,size):
        assert q==r.RX_QUERY and size==512
        self.tx.clock+=10
        return control.raw(flags=0x30,tick=self.tx.clock).replace(b'RGB!',self.tx.key)

class ColorTests(unittest.TestCase):
    def test_map_all_channels(self):
        for i in range(256):
            row=tuple(((i+k)%256,255-i,(i*13)%256) for k in range(40))
            self.assertEqual(row,c.Tune().map(row))
        for i in range(8):
            idx=c.index_map(bool(i&1),bool(i&2),bool(i&4))
            self.assertEqual(sorted(idx),list(range(40)))
            self.assertEqual({idx[k] for k in c.INNER},set(c.INNER))
        self.assertEqual(c.index_map(True)[0],20)
        self.assertEqual(c.index_map(False,True)[20],31)
        self.assertEqual(c.index_map(False,False,True)[32],39)
    def test_groups(self):
        self.assertEqual(len(c.INNER),24);self.assertEqual(len(c.OUTER),16)
        pts=a.POINTS
        self.assertEqual(len(set(pts)),40)
        self.assertAlmostEqual(pts[0][1],9.5*120/239)
        self.assertAlmostEqual(pts[31][1],229.5*120/239)
        self.assertTrue(all((x<60)==(i<20) for i,(x,_) in enumerate(pts)))
        for i in range(256):
            pair=((i,255-i,0),(255-i,0,i))
            for space in (True,False):self.assertEqual(c.zones(c.spread(pair),space),pair)
        self.assertEqual(c.average(((0,0,0),(255,255,255)),True),(188,188,188))
        self.assertEqual(c.average(((0,0,0),(255,255,255))),(128,128,128))
        self.assertEqual(len(y.sample40(y.palette()[:20])),40)
    def test_shared_memory(self):
        raw=a.HEADER.pack(b'ASL1',37,2,40,500,40,0)+bytes(range(120))+bytes(8)
        f=a.decode(raw,37,600)
        self.assertEqual(f.distinct,40)
        self.assertEqual(f.pixels[-1],(117,118,119))
        for bad in (raw[:-1],bytes(160),raw[:8]+b'\1'+raw[9:],raw[:12]+b'\x27'+raw[13:]):
            with self.assertRaises(ValueError):a.decode(bad,37,600)
        for pid,t in ((30,600),(37,499),(37,2020)):
            with self.assertRaises(ValueError):a.decode(raw,pid,t)
    def test_selector(self):
        src=Mock();f=Mock(age=50,data=bytes(120),pixels=((0,0,0),)*40)
        src.status.return_value=(f,0,'')
        clock=Clock();sel=y.Selector(src,lambda:(c.Tune(),0),clock)
        self.assertEqual(sel.read(),'escuro')
        clock.advance(3.1)
        self.assertIsNone(sel.read())
        sel.options=lambda:(c.Tune(),1)
        self.assertEqual(sel.read()[0],f.pixels)
        f.age=2300
        with self.assertRaises(ValueError):sel.read()
        small=y.Changes()
        self.assertTrue(small.changed(f.pixels,1.))
        small.accept(f.pixels)
        dx=((0,0,3),)*40
        self.assertFalse(small.changed(dx,2.1));self.assertTrue(small.changed(dx,2.61))
    def test_reject_invalid(self):
        for params in (dict(level=120),dict(red=-1),dict(gamma=float('nan')),dict(swap=1)):
            with self.assertRaises(ValueError):c.Tune(**params)
        for p in ([],[(1,2,-1)]*40,[(23,2)]*40,[(7,6,5)]*39):
            with self.assertRaises(ValueError):c.verify(p)
    def test_split_layout(self):
        for i in range(len(c.BANKS)):
            bank=c.BANKS[i]
            self.assertEqual(sorted(bank[0]+bank[1]),list(range(40)))
            colors=tuple((255,10,7) if k in bank[0] else (0,25,253) for k in range(40))
            t=c.Tune(sampling=i,light=True)
            self.assertEqual(t.pair(t.map(colors)),((255,10,7),(0,25,253)))
            self.assertEqual(t.map(colors),colors)
        for i in (0,1.0,False,3,-1):
            if type(i)==int and i==0:continue
            with self.assertRaises(ValueError):c.Tune(sampling=i)
        row=tuple((10,20,180) if x<60 else (200,70,0) for x,_ in a.POINTS)
        self.assertEqual(len(set(c.Tune().pair(row))),1)
        t=c.Tune(sampling=1,swap=True)
        self.assertEqual(t.pair(t.map(row)),((200,70,0),(10,20,180)))
        self.assertEqual(len(set(w.physical(y.palette()))),40)
    def test_predict_measurements(self):
        import json
        sample=json.loads(Path(__file__).with_name('teste-cores.json').read_text('utf-8'))['testes'][0]
        self.assertEqual(c.zones(s.predicted(sample['pedido'],(64,64))),tuple(map(tuple,sample['recebido'])))
        self.assertEqual(s.levels([dict(Scope=0,Brightness=64),dict(Scope=1,Brightness=19)]),(19,64))
        self.assertEqual(s.levels([dict(Scope=2,Brightness=52)]),(52,52))
        # Branco limitado a 199 por canal. A matriz Slv3Mode3 aplica o fator /256.
        self.assertEqual(s.predicted(((255,255,255),)*2,(255,255))[0],(198,198,198))
        self.assertEqual(s.predicted(((255,0,0),)*2,(64,64))[0],(63,0,0))
    def test_control_result(self):
        pair=((34,103,147),(171,86,40))
        saved=[dict(Scope=scope,Brightness=64) for scope in (1,0)]
        cmds=s.commands(saved,pair)
        self.assertEqual([(i['Scope'],i['SLV3Mode']) for i in cmds],[(1,3),(0,3)])
        observed=((8,25,36),(42,21,10))
        with patch.object(s,'actual',return_value=c.spread(observed)):self.assertEqual(c.zones(s.compare_effect({},cmds)),observed)
        with patch.object(s,'actual',return_value=c.spread(observed[::-1])):
            with self.assertRaises(RuntimeError):s.compare_effect({},cmds)

class ProtocolTests(unittest.TestCase):
    def test_native_decoder(self):
        rnd=random.Random(9213)
        rows=[bytes([k])*120 for k in range(256)]+[rnd.randbytes(120) for _ in range(1000)]
        payload=b''.join(struct.pack('<H',len(w.literal(row)))+w.literal(row) for row in rows)
        proc=subprocess.run([str(Path(__file__).parent/'VerifyTinyUZ/check.exe')],input=payload,capture_output=True,check=True,timeout=8)
        self.assertEqual(proc.stdout,b''.join(rows))
        for row in rows:self.assertEqual(s.old.unpack(w.literal(row)),row)
    def test_standalone_backup(self):
        with tempfile.TemporaryDirectory() as d:
            fn=Path(d)/'colors.json'
            original.save_local(fn)
            self.assertEqual(original,w.Effect.from_local(fn))
            self.assertNotIn(b.fan.hex(),fn.read_text(encoding='utf-8'))
            self.assertNotIn(b.master.hex(),fn.read_text(encoding='utf-8'))
            fn.write_text('[]')
            with self.assertRaises((Unsafe,ValueError,TypeError)):w.Effect.from_local(fn)
    def test_finish_while_pending(self):
        clock=Clock();tx=TX();sel=Mock()
        sel.read.return_value=(y.palette(),False)
        track=r.Tracking(b,original,sel,lambda **kw:None,clock=clock,writer=lambda *x:r.send(*x,clock=clock,sleep=clock.advance))
        row=parse_rx(control.raw(),b)
        track.advance(tx,row)
        self.assertNotEqual(tx.key,original.key)
        clock.advance(2.0)
        track.advance(tx,row,closing=True)
        self.assertEqual(tx.key,original.key)
        track.advance(tx,row,closing=True)
        self.assertFalse(track.need_restore)
    def test_header(self):
        e=w.Effect.live(y.palette())
        h,data=w.packets(b,e)
        raw=b''.join(f[4:] for f in h)
        self.assertEqual(raw[:20],b'\x12\x20'+b.fan+b.master+e.key+b'\0\2')
        self.assertEqual(raw[20:28],bytes.fromhex('0000008d00000128'))
        self.assertEqual(raw[32:40],bytes.fromhex('1f40000000000000'))
        self.assertEqual(max(w.physical([(255,255,255)]*40)[4]),64)
        self.assertEqual(s.old.unpack(b''.join(f[4:] for f in data)[20:161]),y.fbytes(w.physical(y.palette())))
        for block in (h,data):
            with self.assertRaises(Unsafe):validate_frames(b,block,False)
        for block in (clock_packet(b),speed(b,100),speed(b,60)):
            with self.assertRaises(Unsafe):w.validate_block(b,block,e,0)
    def test_negative_bytes(self):
        e=w.Effect.live(y.palette())
        for ix,block in enumerate(w.packets(b,e)):
            for offset in range(256):
                x=bytearray(b''.join(block));x[offset]^=0x01
                parts=tuple(bytes(x[j:j+64]) for j in range(0,256,64))
                with self.assertRaises(Unsafe):w.validate_block(b,parts,e,ix)
        for invalid in [replace(e,count=2),replace(e,key=b'1234'),replace(e,blob=b''),replace(e,interval=20),replace(e,sub=12)]:
            with self.assertRaises(Unsafe):w.packets(b,invalid)
        with self.assertRaises(Unsafe):w.packets(b,original)
        with self.assertRaises(Unsafe):replace(original,blob=w.literal(bytes([90])*120)).validate(replay=True)
    def test_confirmed(self):
        t=Clock();tx=TX();sel=Mock();sel.read.return_value=(y.palette(),False)
        rec=[]
        track=r.Tracking(b,original,sel,lambda **kw:rec.append(kw),clock=t,writer=lambda *args:r.send(*args,clock=t,sleep=t.advance))
        row=parse_rx(control.raw(),b)
        track.advance(tx,row)
        self.assertEqual(len(tx.items),20);self.assertEqual(track.confirmed,0)
        t.advance(.25)
        track.advance(tx,replace(row,effect=tx.key))
        self.assertEqual(track.confirmed,1);self.assertEqual(len(tx.items),20)
        self.assertEqual(rec[-1]['pixels'],w.physical(y.palette()))
        track.advance(tx,replace(row,effect=tx.key),closing=True)
        self.assertEqual(tx.key,original.key)
        track.advance(tx,row,closing=True)
        self.assertFalse(track.need_restore)
        self.assertEqual(track.confirmed,2)
    def test_no_ack(self):
        t=Clock();tx=TX();sel=Mock();sel.read.return_value=(y.palette(),False)
        rec=[]
        track=r.Tracking(b,original,sel,lambda **kw:rec.append(kw),clock=t,writer=lambda *args:r.send(*args,clock=t,sleep=t.advance))
        row=parse_rx(control.raw(),b)
        track.advance(tx,row);t.advance(1.81)
        track.advance(tx,row);t.advance(1.81)
        with self.assertRaises(Unsafe):track.advance(tx,row)
        self.assertEqual(track.confirmed,0)
    def test_budget(self):
        clock=Clock();port=Mock();port._out.side_effect=lambda v:clock.advance(.105)
        with self.assertRaises(Unsafe):r.send(port,b,w.Effect.live(y.palette()),original,clock=clock,sleep=clock.advance)
        self.assertEqual(port._out.call_count,2)
    def test_board_identity(self):
        self.assertEqual(r.identify(control.raw(flags=0x30),b.master).who,b)
        for flag in [0x00,0x10,0x20,0x40,0x70,0x80]:
            with self.assertRaises(Unsafe):r.identify(control.raw(flags=flag),b.master)
        for data in [control.raw(flags=0x30,rpm=400),control.raw(flags=0x30)[:-1],control.raw(flags=0x30).replace(b.master,b.fan)]:
            with self.assertRaises(Unsafe):r.identify(data,b.master)
    def test_board_session(self):
        sel=Mock();sel.read.return_value=(y.palette(),False)
        stop=threading.Event()
        tx=TX();rx=RX(tx)
        notes=[]
        def emit(**kw):
            notes.append(kw)
            if kw.get('count')==1:stop.set()
        with patch.object(r,'ensure_free'),patch.object(r,'check_idle'),patch.object(r,'read_report',return_value=Mock(checked=True)),patch.object(w.Effect,'from_disk',return_value=original):
            r.board_run(tx,rx,b.master,sel,emit,stop)
        self.assertEqual(tx.key,original.key)
        self.assertEqual(len(tx.items),40)
        self.assertTrue(any(rec.get('count')==2 for rec in notes))
    def test_4pin_first_use(self):
        stop=threading.Event()
        tx=TX();tx.key=b'NEW!';rx=RX(tx)
        sel=Mock();sel.read.return_value=(y.palette(),None)
        def run(approved=None):
            def record(**note):
                if note.get('count')==1:stop.set()
            r.board_run(tx,rx,b.master,sel,record,stop,approved=approved)
        with patch.object(r,'ensure_free'),patch.object(r,'check_idle'),patch.object(r,'read_report',return_value=Mock(checked=True)),patch.object(w.Effect,'from_disk',side_effect=FileNotFoundError),patch.object(w.Effect,'from_local',return_value=original):
            with self.assertRaises(r.NewScene) as caught:run()
            offer=caught.exception.offer
            self.assertEqual(tx.items,[])
            with self.assertRaises(Unsafe):run(replace(offer,initial=original.key))
            with self.assertRaises(Unsafe):run(replace(offer,expires=time.monotonic()-1))
            with self.assertRaises(Unsafe):run(replace(offer,replacement=w.Effect.live(y.palette())))
            self.assertEqual(tx.items,[])
            run(offer)
            self.assertEqual(tx.key,original.key)
            self.assertEqual(len(tx.items),60)
    def test_no_hardware_unverified(self):
        with patch.object(r,'pair',side_effect=AssertionError),patch.object(r,'read_report',return_value=Mock(checked=False)):
            with self.assertRaises(Unsafe):r.board_output(Mock())
        for mode in ('perfil','sensor','prova','ensaio'):
            with self.assertRaises(Unsafe):live.session(mode,None,None,pulse=Mock(),lighting=Mock())

class Combined(unittest.TestCase):
    def play(self,scenario):
        port=TX()
        class LEDPort(FakePort):
            def __init__(self,*args,**kwargs):
                super().__init__(*args,**kwargs)
                self._tx=port;self._full_only=False;self._confirmed=False
            def confirm(self):
                super().confirm();self._confirmed=True
            def read(self):
                return replace(super().read(),effect=port.key)
        link=continuous.ContinuousLink(scenario)
        link.cycles=210
        sel=Mock()
        sel.read.side_effect=lambda:(tuple(((v[0]+link.n*11)%256,v[1],v[2]) for v in y.palette()),False)
        calls=[]
        def write(*args):
            self.assertEqual(link.messages[-1],'K')
            calls.append(link.n)
            if scenario=='broken-led' and len(calls)==12:raise TimeoutError()
            r.send(*args,clock=lambda:link.time,sleep=lambda _:None)
        lamp=r.Tracking(b,original,sel,lambda **kw:None,clock=lambda:link.time,writer=write)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            with patch.multiple(live,Broker=lambda:link, RESULT=base/'result.json',save_trace=lambda *a:base/'s.csv',
                get_binding=lambda:b,tick=lambda:link.time,validate_live=lambda *a:True,ensure_free=lambda:None,
                observe=lambda *a:dict(celsius=47.,pwm=137,rpm=1070),ExclusiveRadio=LEDPort,
                preflight=lambda b:(FakeReader(),[{'rpm':1062}]),bring_back=lambda *a:dict(rpm=1063),
                STATE=base,REGISTER=base/'placa.json',proven=lambda *_:True):
                link.pulse=live.PanelPulse()
                rows=[]
                live.session('curva',rows.append,link.stop,pulse=link.pulse,lighting=lamp)
                data=[x for x in rows if x['kind']=='radio']
                self.assertGreater(len(calls),6)
                self.assertTrue(all(not data[i-1]['protecao'] for i in calls))
                self.assertLessEqual(min(x['pedido'] for x in data if x['pedido']),70)
                self.assertTrue(rows[-1]['restored'])
                self.assertEqual(LEDPort.instance.writes[-1],255)
                if scenario in ('missing','freeze','panico'):
                    self.assertTrue(data[-1]['protecao'])
                    self.assertEqual(data[-1]['pedido'],100)
                    self.assertEqual(data[-1]['pwm_lido'],255)
                if scenario=='broken-led':
                    self.assertFalse(lamp.enabled);self.assertEqual(len(calls),12)
                    self.assertFalse(data[-1]['protecao'])
                if scenario=='normal':
                    self.assertTrue(lamp.enabled);self.assertGreater(lamp.confirmed,120)
    def test_normal(self):self.play('normal')
    def test_lost_sensor(self):self.play('missing')
    def test_lost_panel(self):self.play('freeze')
    def test_hot(self):self.play('panico')
    def test_led_failure(self):self.play('broken-led')
