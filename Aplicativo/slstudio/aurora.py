"""Camada transitória do Artemis. Nunca abre o OpenRGB nem o rádio."""
from __future__ import annotations
from dataclasses import dataclass
import mmap,struct
from slguard.windows import tick_ms

EFFECTS=('Sem efeito','Aurora','Onda','Órbita','Confete','Fôlego','Vaga-lumes','Vinil','Amanhecer')
PALETTES={
    'Boreal':('#2365dc','#0fa890','#86ecd2'),
    'Cosmos':('#4541c0','#bd50c3','#59cdfb'),
    'Solar':('#d73f52','#fb8135','#ffdb71'),
    'Jade':('#05436c','#13a289','#b6ff92'),
    'Noite':('#142454','#2c649d','#a0cdff'),
    'Sakura':('#962c60','#ff839c','#ffe3cc'),
    'Natal':('#088854','#d63a4f','#fbc875'),
    'Ouro':('#7e3a9d','#df8641','#ffe0a2'),
    'Gelo':('#1f3878','#1b96d2','#b1e6ff')
}
DYNAMIC=('Capa do Spotify','Criatura','Personalizada')
MSG=struct.Struct('<4sIIIQQIIIII12x')
ACK=struct.Struct('<4sIQIIIIII')
SEQ=struct.Struct('<I')

@dataclass(frozen=True)
class Receipt:
    tick:int
    count:int
    devices:int
    leds:int
    width:int
    height:int
    effect:int

def colors(palette):
    return tuple(tuple(bytes.fromhex(c[1:])) for c in palette)

def packed(kind,level,now,start,span,palette,energy):
    rgb=[int(c[1:],16) for c in palette]
    return (kind,max(0,min(100,round(level))),now,start,span,*rgb,max(0,min(100,round(energy*100))))

class Aurora:
    def __init__(self):
        self.pid=self.seq=0
        self.mm=None
        self.last=self.due=self.retry=0
        self.current=self.receipt=None
        self.error=''
    def _send(self,packet):
        self.seq=(self.seq+2)&0xfffffffe
        m=self.mm
        data=MSG.pack(b'SLA1',self.seq,*packet)
        SEQ.pack_into(m,4,self.seq-1 if self.seq else 0xffffffff)
        m[0:4]=data[0:4];m[8:64]=data[8:]
        SEQ.pack_into(m,4,self.seq)
    def close(self):
        if self.mm is not None:
            try:
                self._send((0,0,tick_ms(),0,0,0,0,0,0))
            except (OSError,ValueError):pass
            self.mm.close()
        self.mm=self.current=self.receipt=None
        self.pid=self.due=self.retry=0
    def update(self,pid,kind=0,amount=0,start=0,span=0,palette=PALETTES['Boreal'],energy=0.):
        if not pid:
            if self.mm is not None:self.close()
            return
        stamp=tick_ms()
        if stamp<self.retry:return
        try:
            if self.pid!=pid:
                self.close()
                self.mm=mmap.mmap(-1,128,tagname='Local\\SLStudio.Luzes1.'+str(int(pid)))
                self.pid=pid;self.error=''
            key=(kind,amount,start,span,palette)
            if self.current==key and self.due>stamp:return
            self._send(packed(kind,amount,stamp,start,span,palette,energy))
            self.current=key
            self.due=stamp+(80 if kind==7 else 420)
            magic,source,tick,*rest=ACK.unpack_from(self.mm,64)
            if magic==b'SLR1' and source==pid and 0<=stamp-tick<1800:
                self.receipt=Receipt(tick,*rest)
            elif self.receipt and stamp-self.receipt.tick>1800:self.receipt=None
        except (OSError,ValueError,TypeError,struct.error):
            self.close()
            self.error='O canal de luz do Artemis está indisponível.'
            self.retry=stamp+4000
    def status(self):
        v=self.receipt
        if self.error:return self.error
        if v is not None and 0<=tick_ms()-v.tick<1800:
            return f'Artemis   ·   {v.devices} dispositivos   ·   {v.leds} LEDs'
        if not self.pid:return 'Aguardando os quadros do Artemis'
        return 'Aguardando a camada do plugin SL 1.1'
