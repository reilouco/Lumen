"""Só arquivos do projeto e endereços de bancada. Não abre os dispositivos."""
import json,struct,subprocess,sys,unittest
from dataclasses import replace
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'outputs'))
from slstudio import rgbcodec as c,wire
from slguard.protocol import Binding

B=Binding(bytes.fromhex('020000000001'),bytes.fromhex('020000000002'),3,4)
def pack(parts):
    return b''.join(struct.pack('<H',len(b))+b for b in parts)
def native(blobs):
    return subprocess.run([HERE/'VerifyTinyUZ/check.exe'],input=pack(blobs),timeout=7,
                          capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout
def read(blocks):
    return c.decode(B,(part for block in blocks for part in block))

class Protocol(unittest.TestCase):
    def test_isolated_40_positions(self):
        for i in range(40):
            pixels=tuple((255,64,16) if i==k else (0,0,0) for k in range(40))
            live=wire.Effect.live(pixels)
            a,b=wire.packets(B,live)
            self.assertEqual(read([a]*4+[b]),live.scene())
            self.assertEqual(read([a,b]).pixels(),b'\0'*(i*3)+bytes([64,16,4])+b'\0'*((39-i)*3))

    def test_refuse_commands_and_bad_lengths(self):
        scene=c.Scene.from_pixels(bytes([0,5,50])*40*8)
        out=c.encode(B,scene)
        self.assertEqual(len(out),6)
        self.assertEqual(read(out).pixels(),scene.pixels())
        for wrong in [[],out[:-1],out[1:],out[:1]*5+out[1:],out[:2]+out[1:],
                      out+(out[1],),out[:1]+out[2:]+out[1:2],out[:2]+out[:1]+out[2:]]:
            with self.assertRaises(ValueError):read(wrong)
        for offset in (0,1,2,3,4,5,10,12,16,18,22,23,24,28,30,31,34,48,64,65,191,255):
            hdr=bytearray(b''.join(out[0]))
            hdr[offset]^=0x40
            blocks=(tuple(bytes(hdr[i:i+64]) for i in range(0,len(hdr),64)),)+out[1:]
            with self.assertRaises(ValueError,msg=str(offset)):read(blocks)
        with self.assertRaises(ValueError):c.decode(replace(B,slot=B.slot+1),c.reports(B,scene))
        with self.assertRaises(ValueError):c.Scene.from_pixels(b'\xff'*120)
        with self.assertRaises(ValueError):c.Scene.from_pixels(bytes(120*91))
        with self.assertRaises(ValueError):c.unpack(scene.blob[:-1])
        with self.assertRaises(ValueError):c.unpack(scene.blob+b'\0')
        with self.assertRaises(ValueError):c.unpack(scene.blob,119)
        # O transporte protegido de um quadro continua recusando dados de outros tipos.
        with self.assertRaises(ValueError):wire.packets(B,scene)
        with self.assertRaises(ValueError):wire.packets(B,wire.Effect(scene.key,scene.blob,5000,8))

    def test_recorded_scene(self):
        doc=json.loads((HERE/'QuadroSL'/'partida-real.json').read_bytes())['cena']
        s=c.Scene.read_scene(doc)
        result=c.decode(B,c.reports(B,s))
        self.assertEqual(s,result)
        data=result.pixels()
        self.assertEqual(native([s.blob]),data)
        self.assertEqual((s.interval,s.count,len(data),max(data)),(5000,256,30720,64))
        self.assertEqual(len({(data[i::120],data[i+1::120],data[i+2::120]) for i in range(0,120,3)}),40)

    def test_all_game_frames(self):
        root=HERE/'Fileiras'/'Circuito'
        for n in (4,8,16,40):
            data=(root/f'{n}.rgb').read_bytes()
            docs=json.loads((root/f'{n}.virtual.json').read_bytes())
            scenes=[c.Scene.read_scene(d) for d in docs]
            self.assertEqual(b''.join(c.decode(B,c.reports(B,s)).pixels() for s in scenes),data)
            self.assertEqual(native([s.blob for s in scenes]),data)
            self.assertEqual(len(data),576*120)
            # O emissor local funciona inclusive sem a DLL de compressão da LIAN LI.
            chunks=[c.Scene.from_pixels(data[i:i+960]) for i in range(0,len(data),960)]
            self.assertEqual(native([s.blob for s in chunks]),data)
            self.assertEqual(b''.join(c.decode(B,c.reports(B,s)).pixels() for s in chunks),data)

    def test_separation(self):
        code="""import sys
sys.path.insert(0,'outputs')
from slstudio import library,display,wire,rgbcodec
assert 'slstudio.lcscreen' not in sys.modules
from slstudio import playback
assert not {'slstudio.radio','slstudio.service','slstudio.sync'} & set(sys.modules)
"""
        subprocess.run([sys.executable,'-X','utf8','-B','-P','-E','-c',code],
                       cwd=HERE.parents[1],check=True,capture_output=True,timeout=10,
                       creationflags=subprocess.CREATE_NO_WINDOW)
if __name__=='__main__':unittest.main()
