"""Verificação do formato de vídeo pelo leitor oficial TinyUZ e pelo Studio."""
from pathlib import Path
import sys, random, json, unittest, time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_rgbcodec import native, HERE, B
from slstudio import compact, rgbcodec as c, rgbstream as v, fileiras, wire
from slstudio.color import Tune
from slguard.protocol import Unsafe


def inspect_game(groups,n):
    data=(HERE/'Fileiras'/'Circuito'/f'{groups}.rgb').read_bytes()
    assert len(data)==576*120
    batch=120*n
    blocks=[]
    reference=[]
    before=after=wire_size=0
    started=time.perf_counter()
    for pos in range(0,len(data),batch):
        sample=data[pos:pos+batch]
        slot=(pos//batch)%n
        scene=v.Burst.build(tuple(sample[i:i+120] for i in range(0,batch,120)),slot)
        wire=scene.packets(B)
        read=c.decode(B,wire)
        rgb=read.pixels()
        assert len(wire)==16+4*((len(read.blob)+219)//220)
        assert rgb[slot*120:]+rgb[:slot*120]==sample
        before+=16+4*((len(c.literals(sample))+219)//220)
        after+=len(wire)
        blocks.append(read.blob)
        reference.append(rgb)
        wire_size+=len(read.blob)
    elapsed=time.perf_counter()-started
    assert native(blocks)==b''.join(reference)
    assert after<=before
    return dict(grupos=groups,quadros_por_lote=n,quadros=len(data)//120,
                tamanhos_USB_antes=before,tamanhos_USB_agora=after,
                redução_percentual=round(100*(before-after)/before,1),
                carga_comprimida_bytes=wire_size,divergências=0,
                tempo_bancada_ms=round(elapsed*1000,1))


class Compact(unittest.TestCase):
    def test_rgb_calibration_order(self):
        rng=random.Random(222)
        for groups in (4,8,16,40):
            for i in range(16):
                tune=Tune(direct_groups=groups,swap=bool(i&1),flip=bool(i&2),opposite=bool(i&4),
                          light=bool(i&8),level=80,gamma=1.6,red=85,green=72)
                data=rng.randbytes(120)
                expected=wire.physical(fileiras.direct(data,tune))
                self.assertEqual(v.mapped(data,tune),bytes(a for rgb in expected for a in rgb))

    def test_limit(self):
        for bad in (None, '',bytearray(480),bytes(120),bytes(719),bytes(1080)):
            with self.assertRaises(Unsafe):
                compact.stream_blob(bad)
        with self.assertRaises(Unsafe):
            v.Burst.build((bytes([65])*120,)*4,0)

    def test_roundtrip(self):
        rng=random.Random(78)
        for size in (480,720,960):
            cases=[bytes(size),bytes([0,5,50])*(size//3),
                   bytes([15,64,8,7,6,5])*(size//6)]
            for i in range(32):
                data=rng.randbytes(size)
                cases.append(data)
                repeat=bytes((15,5,50))*((size-i*2)//3)
                cases.append(data[:i]+repeat+data[i+len(repeat):])
            for i in range(32):
                raw=bytearray()
                while len(raw)<size:
                    raw.extend(rng.randbytes(3)*rng.randint(1,i+1))
                cases.append(bytes(raw[:size]))
            blobs=[]
            for raw in cases:
                blob=compact.stream_blob(raw)
                plain=c.literals(raw)
                self.assertEqual(c.unpack(blob),raw)
                if blob!=plain:
                    self.assertLess((len(blob)+219)//220,(len(plain)+219)//220)
                blobs.append(blob)
            self.assertEqual(native(blobs),b''.join(cases))

    def test_new_packet_limits(self):
        for size in v.SIZES:
            frames=tuple(bytes([i,0,20])*40 for i in range(size))
            burst=v.Burst.build(frames,0)
            parts=burst.packets(B)
            self.assertEqual(len(parts),20)
            self.assertEqual(c.decode(B,parts).pixels(),b''.join(frames))
            for broken in (parts[:-1],parts[:4]+parts[8:-4],parts+parts[-4:]):
                with self.assertRaises(Unsafe):
                    c.decode(B,broken)

    def test_no_palette_approximation(self):
        for groups in (4,8,16,40):
            stats=inspect_game(groups,8)
            self.assertEqual(stats['divergências'],0)
            if groups<40:
                self.assertGreater(stats['redução_percentual'],0)


if __name__=='__main__':
    rows=[inspect_game(g,n) for g in (4,8,16,40) for n in v.SIZES]
    result=dict(método='Corrida com 576 quadros de 40 LEDs. Envio RGB simulado com quatro cópias do cabeçalho. Sem USB físico ou serviço.',
                unidade='Relatórios de 64 bytes, incluindo cabeçalhos. Cada lote foi conferido pelo Studio e pelo leitor TinyUZ C.',
                leituras_de_hardware=0,resultados=rows)
    (HERE/'compactacao-rgb.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    for s in rows:
        print(s['grupos'],s['quadros_por_lote'],s['tamanhos_USB_antes'],s['tamanhos_USB_agora'],s['redução_percentual'])
