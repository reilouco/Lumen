"""Receptor totalmente sintético. Sem abrir rádio, parar o serviço ou mostrar imagens."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import sys, time, unittest, threading, json, statistics, struct

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'outputs'))
from slguard.protocol import Binding, Reading, Unsafe, SL_TYPE
from slstudio import radio as r, wire, rgbcodec as c, rgbstream as v, fileiras
from slstudio.color import Tune

B = Binding(bytes.fromhex('020000000001'), bytes.fromhex('020000000002'), 3, 4)
INIT = wire.Effect(b'RGB!', wire.literal(bytes((1,2,3))*40), 7700)
ref = v.Anchor(2171, 21.)
PROFILE = ('screen',106)
FRAMES = tuple(bytes([j*8])*120 for j in range(8))

def observed(raw, pid=24, age=0):
    return SimpleNamespace(data=raw, pid=pid, age=age)

def full(raw):
    return raw.translate(bytes(min(255,round(i*255/64)) for i in range(256)))

def run_circuit(groups=40):
    """Os bytes do gerador de referência são a saída esperada."""
    data=(HERE/'Fileiras'/'Circuito'/f'{groups}.rgb').read_bytes()
    assert len(data)==576*120
    tune=Tune(direct_groups=groups)
    source=[observed(full(data[i:i+120])) for i in range(0,len(data),120)]
    win=v.Window()
    scenes=[]
    start_cpu=time.process_time()
    start=time.perf_counter()
    for i,f in enumerate(source):
        now=21+i/32
        if win.collect(now,f,PROFILE,tune):
            request=win.pop(PROFILE,tune,now)
            cmd,_=request.command(ref,now)
            scenes.append((now,cmd.packets(B)))
    cpu=time.process_time()-start_cpu
    elapsed=time.perf_counter()-start
    restored=bytearray()
    for now,reports in scenes:
        scene=c.decode(B,reports)
        assert scene.count==8 and scene.interval==5000
        pixels=scene.pixels()
        for i in range(8):
            # Modelo do firmware, calculado separadamente do produtor.
            tick=(2171+round((now-21+.096+i/32)*1600)) % (2**32)
            pos=(tick//50)%8
            restored.extend(pixels[pos*120:(pos+1)*120])
    assert bytes(restored)==data
    frames=[restored[i:i+120] for i in range(0,len(data),120)]
    return dict(grupos=groups,quadros=len(frames),lotes=len(scenes),
                internas_distintas=sum(x[:36]!=x[60:96] for x in frames),
                externas_distintas=sum(x[36:60]!=x[96:120] for x in frames),
                bytes_divergentes=0,tempo_execucao_ms=round(elapsed*1000,3),
                tempo_cpu_ms=round(cpu*1000,3))


class Virtual:
    """Somente leituras fixas, RGB endereçado e o relógio neutro da animação."""
    def __init__(self):
        self.items=[]
        self.scenes=[]
        self.pulses=[]
        self.clock_parts=[]
        self.requests=0
        self.tick=2171
        self.key=INIT.key
        self.last=0

    def _out(self,p):
        if p[3]==255:
            assert len(p)==64 and p[:4]==bytes((16,len(self.clock_parts),B.channel,255))
            assert not self.items and self.scenes and self.scenes[-1][0].count in v.SIZES
            self.clock_parts.append(p)
            if p[1]==3:
                raw=b''.join(x[4:] for x in self.clock_parts)
                assert raw==bytes([18,20])+bytes(6)+B.master+bytes([20])*50+bytes(176)
                self.pulses.append(time.monotonic())
                self.clock_parts.clear()
            return
        assert not self.clock_parts
        assert len(p)==64 and p[:4]==bytes((16,len(self.items)%4,B.channel,B.slot))
        if not self.items:
            self.last=time.monotonic()
        self.items.append(p)
        if p[1]==3:
            raw=b''.join(x[4:] for x in self.items[-4:])
            assert raw[:14]==b'\x12\x20'+B.fan+B.master
            if raw[18]==raw[19]-1:
                s=c.decode(B,tuple(self.items))
                self.scenes.append((s,self.last,time.monotonic(),len(self.items)))
                self.key=s.key
                self.items=[]

    def query(self,q,size,*,timed=False):
        if size==64:
            self.requests+=1
            assert timed and q==bytes((17,B.channel))+bytes(62) and not self.scenes
            reply=bytes((17,))+B.master+self.tick.to_bytes(4,'big')+bytes(2)
            stamp=time.monotonic()
            return (reply,stamp,stamp) if timed else reply
        assert size==512 and q==r.RX_QUERY
        self.tick+=150
        return (b'\x10\x01\0\0'+B.fan+B.master+bytes((B.channel,B.slot))+self.tick.to_bytes(4,'big')
                +b'\0\x01'+self.key+SL_TYPE+(0x3000|1150).to_bytes(2,'big')+bytes(6)+b'\x99'+bytes(4)+b'\x1c')


def emulate(n=4):
    device=Virtual()
    stop=threading.Event()
    t0=time.monotonic()
    notes=[]
    seq=0
    def status():
        nonlocal seq
        seq+=1
        if time.monotonic()-t0>n*.25+3:
            stop.set()
        x=12+seq%192
        return observed(bytes((x,0,0))*12+bytes((0,x,0))*8+bytes((0,0,x))*12+bytes((90,0,x))*8),60.,''
    selector=r.Selector(SimpleNamespace(status=status,index=0),lambda:(Tune(),1),map_bytes=fileiras.direct)
    def emit(**kw):
        if kw.get('count'):
            notes.append(kw)
            if kw['count']>=n:stop.set()
    with patch.object(r,'ensure_free'),patch.object(r,'check_idle'),patch.object(r,'read_report',return_value=SimpleNamespace(checked=True)),patch.object(wire.Effect,'from_disk',return_value=INIT):
        r.board_run(device,device,B.master,selector,emit,stop,profile=lambda:PROFILE)
    uploads=device.scenes[:-1]
    assert len(uploads)==n and len(notes)==n+1 and not device.items
    assert device.requests==2 and device.pulses and not device.clock_parts
    assert all(b-a>=.985 for a,b in zip(device.pulses,device.pulses[1:]))
    assert device.scenes[-1][0]==INIT.scene() and device.key==INIT.key
    assert all(s.count in v.SIZES and parts==16+4*((len(s.blob)+219)//220)
               and 20<=parts<={4:28,6:32,8:36}[s.count] for s,_,_,parts in uploads)
    assert all(len(set(struct.iter_unpack('BBB',s.pixels()[:120])))==4 for s,_,_,_ in uploads)
    sizes=[s.count for s,*_ in uploads]
    return dict(lotes=n, quadros=sum(sizes), quadros_por_lote=sizes,
                leituras_do_relógio_na_abertura=device.requests,pulsos_neutros=len(device.pulses),
                mensagens_de_velocidade=0,relatórios_RGB=[parts for *_,parts in uploads],
                taxa_de_preparacao_fps=round(sum(sizes[1:])/(uploads[-1][1]-uploads[0][1]),2),
                mediana_envio_simulado_ms=round(1000*statistics.median(c-b for _,b,c,_ in uploads),2),
                mediana_confirmacao_simulada_ms=statistics.median(x['delay'] for x in notes[:-1]),
                restaurado=device.key==INIT.key)


class Streaming(unittest.TestCase):
    def test_virtual(self):
        self.assertTrue(emulate()['restaurado'])

    def test_circuit(self):
        for g in fileiras.COUNTS:
            self.assertEqual(run_circuit(g)['quadros'],576)

    def test_rotation_and_group_isolation(self):
        for slot in range(8):
            f=v.Burst.build(FRAMES,slot)
            s=c.decode(B,f.packets(B))
            self.assertEqual(s.pixels()[120*slot:120*(slot+1)],FRAMES[0])
        for total in fileiras.COUNTS:
            for i in range(40):
                src=bytes(i*3)+bytes((255,17,0))+bytes((39-i)*3)
                row=v.mapped(src,Tune(direct_groups=total))
                on=[p for p in range(40) if any(row[3*p:3*p+3])]
                self.assertEqual(on,list(next(g for g in fileiras.groups(total) if i in g)))
                self.assertLessEqual(max(row),64)
        for settings in (Tune(red=52,level=80,gamma=2.,swap=True,flip=True),
                         Tune(opposite=True,light=True,direct_groups=16)):
            source=bytes(range(120))
            expected=wire.physical(fileiras.direct(source,settings))
            self.assertEqual(tuple(struct.iter_unpack('BBB',v.mapped(source,settings))),expected)

    def test_pace(self):
        p=v.Pace()
        self.assertEqual([p.accept(p.size,.103) for _ in range(6)],[8,8,6,6,6,4])
        self.assertEqual(p.accept(4,.145),6)
        self.assertEqual(p.accept(6,.200),8)
        self.assertEqual(p.accept(8,.35),8)
        for size in v.SIZES:
            w=v.Window()
            w.size=size
            for i,f in enumerate(FRAMES[:size]):
                w.collect(i/32,observed(full(f)),PROFILE,Tune())
            cmd,_=w.pop(PROFILE,Tune(),(size-1)/32).command(ref,(size-1)/32)
            decoded=c.decode(B,cmd.packets(B))
            self.assertEqual(decoded.count,size)
            at=ref.position((size-1)/32+v.LEAD,size)
            raw=decoded.pixels()
            self.assertEqual(raw[120*at:]+raw[:120*at],b''.join(FRAMES[:size]))
        for n in (1,2,3,5,7,9):
            with self.assertRaises(Unsafe):
                v.Burst.build(FRAMES[:1]*n,0)

    def test_wire_limits(self):
        cmd=v.Burst.build(FRAMES,0)
        tx=Mock()
        for invalid in [replace(cmd.scene,count=9),replace(cmd.scene,key=b'OOPS'),
                        replace(cmd.scene,interval=999),replace(cmd.scene,sub=2),
                        replace(cmd.scene,blob=c.literals(bytes([65])*960))]:
            with self.assertRaises(Unsafe):
                r.send_board(tx,B,v.Burst(invalid),INIT)
        with self.assertRaises(Unsafe):r.send(tx,B,cmd,INIT)
        with self.assertRaises(Unsafe):r.send_board(tx,B,cmd,replace(INIT,key=cmd.key))
        tx._out.assert_not_called()
        timer=iter((1.,1.001,1.3))
        with self.assertRaises(Unsafe):
            r.send_board(tx,B,cmd,INIT,clock=lambda:next(timer),sleep=lambda _:None)
        self.assertEqual(tx._out.call_count,1)

    def test_no_mix_and_no_queue(self):
        win=v.Window()
        tune=Tune()
        for i in range(20):
            win.collect(i/32,observed(bytes((i,))*120),PROFILE,tune)
        result=win.pop(PROFILE,tune,19/32)
        self.assertEqual(result.frames,tuple(v.mapped(bytes((i,))*120,tune) for i in range(12,20)))
        self.assertIsNone(win.pop(PROFILE,tune,19/32))
        self.assertIs(result.command(ref,26.),v.HOLD)
        for i in range(8):
            win.collect(21+i/32,observed(bytes((i,))*120),PROFILE,tune)
        win.collect(21+8/32,observed(bytes(120),pid=41),PROFILE,tune)
        self.assertIsNone(win.pop(PROFILE,tune,21.25))
        for i in range(8):
            win.collect(22+i/32,observed(bytes(120)),PROFILE,tune)
        self.assertIsNone(win.pop('wrong',tune,22+7/32))
        self.assertIsNone(win.pop(PROFILE,Tune(gamma=2.),22+7/32))
        win.collect(22.25,observed(bytes(120),age=300),PROFILE,tune)
        self.assertIsNone(win.ready)
        for i in range(8):
            win.collect(23+i/32,observed(bytes(120)),PROFILE,tune)
        cmd,px=win.pop(PROFILE,tune,23+7/32).command(ref,23+7/32)
        self.assertIs(type(cmd),wire.Effect)
        self.assertEqual(cmd,wire.Effect.live(((0,0,0),)*40))

    def test_lost_confirmation_no_old_replay(self):
        now=25.
        commands=[]
        def record(_,b,cmd,original):commands.append(cmd)
        burst=v.Burst.build(FRAMES,0)
        link=r.Tracking(B,INIT,Mock(),Mock(),clock=lambda:now,writer=record)
        reading=Reading(B,123,1150,144,0x30,INIT.key)
        link.accept(reading)
        link.present(None,burst,None)
        now+=1.9
        link.advance(None,reading)
        self.assertTrue(link.suspended)
        link.advance(None,reading)
        self.assertEqual(commands,[burst,INIT])
        self.assertFalse(link.need_restore)
        self.assertIsNone(link.pending)

    def test_source_error_only_restores_a_scene_we_own(self):
        writes=[]
        def record(_,b,cmd,original):writes.append(cmd)
        now=40.
        feed=Mock(active=True)
        feed.next.side_effect=ValueError('Indisponível')
        link=r.Tracking(B,INIT,Mock(),Mock(),clock=lambda:now,writer=record,feed=feed)
        rx=Reading(B,123,1150,144,0x30,INIT.key)
        burst=v.Burst.build(FRAMES,0)
        link.accept(rx)
        link.present(None,burst,None)
        now+=.25
        link.advance(None,replace(rx,effect=burst.key))
        self.assertTrue(link.suspended)
        link.advance(None,rx)
        self.assertEqual(writes,[burst,INIT])
        self.assertFalse(link.need_restore)

    def test_disabled_outside_profile(self):
        from slstudio.daily import Daily
        from slstudio.ambient import DISPLAY_PROFILE
        day=SimpleNamespace(owner=None,choice=SimpleNamespace(mode=106),
                            catalog=SimpleNamespace(follow=True),manual=None)
        self.assertIsNone(Daily.video_profile(day))
        day.owner=SimpleNamespace(id=DISPLAY_PROFILE)
        self.assertEqual(Daily.video_profile(day),(DISPLAY_PROFILE,106))
        day.manual='cpu'
        self.assertIsNone(Daily.video_profile(day))
        day.manual=None
        day.catalog.follow=False
        self.assertIsNone(Daily.video_profile(day))
        reader=v.Feed(SimpleNamespace(source=SimpleNamespace(index=3)),lambda:PROFILE,ref)
        self.assertIsNone(reader.next())
        self.assertIsNone(reader.thread)
        reader.close()

    def test_other_writer_stops(self):
        write=Mock()
        link=r.Tracking(B,INIT,Mock(),Mock(),writer=write)
        reading=Reading(B,123,1150,144,0x30,INIT.key)
        link.accept(reading)
        link.present(None,v.Burst.build(FRAMES,2),None)
        with self.assertRaises(Unsafe):
            link.advance(None,replace(reading,effect=b'XXXX'),closing=True)
        self.assertEqual(write.call_count,1)


if __name__=='__main__':
    report=dict(tipo='Bancada local de software. Sem USB, sem leitura de tela ou giro.',
                intervalo_ms=1000*v.STEP,acumulo_ms=[1000*(s-1)*v.STEP for s in v.SIZES],
                simulacao=emulate(8),circuito=[run_circuit(g) for g in fileiras.COUNTS])
    print(json.dumps(report,ensure_ascii=False,indent=2))
    (HERE/'fluxo-simulado.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')

