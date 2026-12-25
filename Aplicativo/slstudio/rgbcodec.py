"""Formato RGB SL V3. Opera em bytes, sem carregar o L-Connect ou abrir USB.

Referências de interoperabilidade em NOTICE.txt. Implementação restrita a um
único destinatário, comando RGB 12 20 e uma SL Wireless LCD 120 de 40 pontos.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import cached_property
import base64,struct
from slguard.protocol import Binding,split,require

RGB=b'\x12\x20'
WIDTH=120
MAX_RGB=64
MAX_FRAMES=4096
MAX_BLOB=12288
BLOCK=220
DATA_LIMIT=WIDTH*MAX_FRAMES
PARTS=4
REPEATS=4

def unpack(payload,cap=DATA_LIMIT):
    """Expande TinyUZ, com limites antes de cada cópia. Não tolera truncamento."""
    require(type(payload) is bytes and 6<=len(payload)<=MAX_BLOB and
            type(cap) is int and 0<cap<=DATA_LIMIT,'Limite de dados RGB inválido.')
    dictionary=int.from_bytes(payload[:4],'little')
    require(1<=dictionary<=DATA_LIMIT,'Dicionário inesperado.')
    # O formato literal do emissor pode ser lido sem percorrer bits.
    if (dictionary==1 and payload[-2:]==b'\x0c\0' and (len(payload)-6)%9==0
        and payload[4:-2:9]==b'\xff'*((len(payload)-6)//9)):
        raw=bytearray(payload[4:-2])
        del raw[::9]
        require(0<len(raw)<=cap,'Comprimento RGB incorreto.')
        return bytes(raw)
    try:return _expand(payload,cap,dictionary)
    except (StopIteration,ValueError) as exc:
        raise ValueError('Fluxo TinyUZ incompleto ou inválido.') from exc

def _expand(payload,cap,dictionary):
    tokens=iter(memoryview(payload)[4:])
    out=bytearray()
    acc=count=0
    lit=False
    last=1
    def bits(n):
        nonlocal acc,count
        if n>count:
            acc|=next(tokens)<<count
            count+=8
        mask=(1<<n)-1
        value=acc&mask
        acc>>=n
        count-=n
        return value
    def number(n):
        val=0
        for _ in range(24):
            val=(val<<n)+bits(n)
            if not bits(1):return val
            val+=1
        raise ValueError('bad length')
    while len(out)<=cap:
        if bits(1):
            out.append(next(tokens))
            lit=True
            continue
        length=number(1)
        if lit and bits(1):distance=last
        else:
            distance=next(tokens)
            if distance>=128:distance=distance+(number(2)<<7)
            if distance>2687:length+=1
        lit=False
        if distance:
            if distance>len(out) or distance>dictionary or length+2>cap-len(out):raise ValueError('invalid range')
            last=distance
            for _ in range(length+2):out.append(out[-distance])
        elif length==1:
            block=number(2)+15
            if block>cap-len(out):raise ValueError('invalid block')
            for _ in range(block):out.append(next(tokens))
            lit=True
        elif length==2:
            acc=count=0
            last=1
        elif length==3:
            require(next(tokens,None) is None,"Dados extras depois da cena RGB.")
            return bytes(out)
        else: raise ValueError('bad tag')
    raise ValueError('invalid size')

def literals(raw):
    require(type(raw) is bytes and 0<len(raw)<=DATA_LIMIT and len(raw)%WIDTH==0 and
            6+len(raw)*9//8<=MAX_BLOB,'O lote de quadros RGB excede o receptor.')
    return b'\x01\0\0\0'+b''.join(b'\xff'+raw[i:i+8] for i in range(0,len(raw),8))+b'\x0c\0'

def effect_id(blob,interval,count=1):
    # Identificador de troca do firmware, sem função de segurança.
    tail=struct.pack('>HBHB5x',interval//100,interval%100,count,40)
    v=2166136261
    for byte in blob+tail:v=((v^byte)*16777619)&0xffffffff
    return (v|0x80000000).to_bytes(4,'big')

@dataclass(frozen=True)
class Scene:
    key:bytes
    blob:bytes
    interval:int # centésimos de tick, com 1600 ticks por segundo
    count:int=1
    sub:int=0
    subinterval:int=0
    outer_longest:int=0

    @cached_property
    def _batch(self):
        # Só existe enquanto existe esta cena imutável. Não reter quadros em
        # cache global. O receptor simulado cria outra cena a partir dos pacotes.
        return self.blob,self.count,unpack(self.blob,self.count*WIDTH)

    def pixels(self):
        require(type(self.blob) is bytes and 6<=len(self.blob)<=MAX_BLOB and
                type(self.key) is bytes and len(self.key)==4 and self.key not in (bytes(4),b'\xff'*4)
                and all(type(x)==int for x in (self.interval,self.count,self.sub,self.subinterval,self.outer_longest))
                and 100<=self.interval<=6553599 and 1<=self.count<=MAX_FRAMES and
                0<=self.sub<=MAX_FRAMES and 0<=self.subinterval<=65535 and self.outer_longest in (0,1),
                'Descritor RGB incompatível.')
        if self.count in (4,6,8,10) and self.interval==5000:
            packed,count,raw=self._batch
            require(packed==self.blob and count==self.count,'O lote RGB foi alterado.')
        else:
            raw=unpack(self.blob,self.count*WIDTH)
        require(len(raw)==self.count*WIDTH,'Contagem de LEDs incoerente.')
        return raw

    @classmethod
    def from_pixels(cls,raw,interval=5000):
        """Quadros em ordem física, com calibração e limite de pico já aplicados."""
        blob=literals(raw)
        require(type(interval) is int and 100<=interval<=6553599 and max(raw)<=MAX_RGB,
                'Intervalo ou brilho acima do limite para a SL.')
        count=len(raw)//WIDTH
        scene=cls(effect_id(blob,interval,count),blob,interval,count)
        require(scene.pixels()==raw,'Falha ao codificar os LEDs.')
        return scene

    @classmethod
    def read_scene(cls,doc):
        return cls.read_pixels(doc)[0]

    @classmethod
    def read_pixels(cls,doc):
        """Lê uma cena do fabricante. Se não há identificador, gera um local."""
        require(type(doc) is dict and doc.get('led_num')==40 and
                type(doc.get('interval')) in (int,float) and 1<=doc['interval']<=65535.99 and
                type(doc.get('total_frame')) is int and 1<=doc['total_frame']<=MAX_FRAMES and
                type(doc.get('data')) is str and 0<len(doc['data'])<=4*MAX_BLOB//3,
                'Tamanho de cena inválido.')
        count=doc['total_frame']
        it=round(doc['interval']*100)
        blob=base64.b64decode(doc['data'],validate=True)
        if 'effect_index' in doc:
            require(type(doc['effect_index']) is str and len(doc['effect_index'])==8,
                    'Identificador de cena inválido.')
            key=base64.b64decode(doc['effect_index'],validate=True)
        else:
            require(not doc.get('total_sub_frame',0) and not doc.get('sub_interval',0),
                    'Cena com duas cadências precisa do identificador original.')
            key=effect_id(blob,it,count)
        value=cls(key,blob,it,count,doc.get('total_sub_frame',0),doc.get('sub_interval',0),
                  doc.get('outer_longest',0))
        return value,value.pixels()

def encode(binding,scene):
    """Blocos de quatro relatórios USB. A repetição do cabeçalho cabe ao transporte."""
    require(type(binding) is Binding and type(scene) is Scene,'Endereço ou cena inválida.')
    scene.pixels()
    size=len(scene.blob)
    total=1+(size+BLOCK-1)//BLOCK
    prefix=RGB+binding.fan+binding.master+scene.key
    header=bytearray(240)
    header[:20]=prefix+bytes((0,total))
    struct.pack_into('>IxHB',header,20,size,scene.count,40)
    struct.pack_into('>HBHBH',header,32,scene.interval//100,scene.interval%100,
                     scene.subinterval,scene.outer_longest,scene.sub)
    blocks=[split(binding,bytes(header))]
    for i,offset in enumerate(range(0,size,BLOCK),1):
        block=prefix+bytes((i,total))+scene.blob[offset:offset+BLOCK]
        blocks.append(split(binding,block.ljust(240,b'\0')))
    return tuple(blocks)

def reports(binding,scene):
    header,*body=encode(binding,scene)
    return header*REPEATS+tuple(part for block in body for part in block)

def decode(binding,items):
    """Lê um envio RGB completo. Rejeita outro comando, destino ou ordem."""
    require(type(binding) is Binding,'Endereço de destino inválido.')
    stream=iter(items)
    def take():
        pieces=[]
        for i in range(PARTS):
            p=next(stream,None)
            require(type(p) is bytes and len(p)==64 and p[:4]==bytes((16,i,binding.channel,binding.slot)),
                    'Falta um fragmento RGB ou seu destino mudou.')
            pieces.append(p[4:])
        block=b''.join(pieces)
        require(block[:14]==RGB+binding.fan+binding.master,'Comando ou receptor incompatível.')
        return block
    head=take()
    size,count,leds=struct.unpack_from('>IxHB',head,20)
    ticks,frac,subticks,outer,sub=struct.unpack_from('>HBHBH',head,32)
    total=1+(size+BLOCK-1)//BLOCK
    require(6<=size<=MAX_BLOB and 1<=count<=MAX_FRAMES and leds==40 and
            head[18:20]==bytes((0,total)) and head[24]==0 and not any(head[28:32])
            and not any(head[40:]) and frac<100,'Cabeçalho RGB inválido.')
    chunks=bytearray()
    repeated=1
    for i in range(1,total):
        block=take()
        while i==1 and block==head and repeated<REPEATS:
            repeated+=1
            block=take()
        require(block[:18]==head[:18] and block[18:20]==bytes((i,total)),
                'Índice, endereço ou identificação de cena inválidos.')
        chunks.extend(block[20:])
    end=object()
    require(not any(chunks[size:]) and next(stream,end) is end,'Há dados excedentes no envio.')
    scene=Scene(head[14:18],bytes(chunks[:size]),ticks*100+frac,count,sub,subticks,outer)
    scene.pixels()
    return scene

