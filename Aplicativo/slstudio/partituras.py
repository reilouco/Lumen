"""Movimentos RGB gravados por LED. Usados pelo editor, pela saída local e pelo pincel do Artemis."""
from __future__ import annotations
from functools import lru_cache
from importlib.resources import files
import struct
# Os números fazem parte dos perfis exportados. Acrescentar sempre ao fim.
FIRST=9
HZ=40
PIXELS=84
STRIDE=PIXELS*6
CAPABILITY=0x3158464c
TRACKS=(
    ('Glitch','glitch',('#00cfff','#ff0051','#8400f7'),12),
    ('Natal','f_natal',('#e60831','#00ae55','#ffbc39'),16),
    ('Ano-Novo','f_virada',('#ffab19','#467cf8','#fff2bc'),16.8),
    ('Aniversário','f_aniv',('#ff447f','#ffbb30','#41e7fa'),12.8),
    ('Carnaval','f_folia',('#fa1689','#23eedc','#ffbe27'),13),
    ('Páscoa','f_coelho',('#ff9fc9','#65e8c1','#ffcf69'),12.1),
    ('Dia dos Namorados','f_amor',('#e40936','#ff989b','#f4bd6c'),15.5),
    ('Festa Junina','f_arraia',('#ff530a','#ffb605','#19c5d5'),14),
    ('Halloween','f_bruxa',('#ff5707','#7b18ea','#73d62b'),15),
    ('São Patrício','f_trevo',('#079e36','#0bf77c','#fcae13'),16),
    ('Forja 93','forja',('#980818','#ff6009','#fff1ad'),12),
    ('A última porta','porta',('#04283b','#27dbae','#ed172e'),14),
    ('Chuva de código','codigo',('#00201c','#08d054','#c5ffe3'),12),
    ('Rali neon','rali',('#201060','#ff126c','#00edff'),10),
    ('Maré viva','mare',('#040f4c','#058de8','#4bffd1'),16),
    ('Prisma','prisma',('#8306db','#1ffaf0','#ffbe1d'),12),
    ('Eclipse lunar','eclipse',('#1e035c','#ef1247','#ffdb93'),16),
    ('Sonar','sonar',('#010c1c','#20de88','#b1fcff'),10),
)
LAST=FIRST+len(TRACKS)-1
NAMES=tuple(row[0] for row in TRACKS)
def defaults(style):
    return TRACKS[style-FIRST][2]

@lru_cache(maxsize=1)
def _index():
    blob=files(__package__).joinpath('partituras.rgb').read_bytes()
    if struct.unpack_from('<4sII',blob)!=(b'LFX1',HZ,len(TRACKS)):raise ValueError('Biblioteca de LEDs inválida.')
    p=12
    tracks=[]
    for _,_,palette,seconds in TRACKS:
        count,tones=struct.unpack_from('<I9s3x',blob,p)
        if count!=round(seconds*HZ) or tones!=b''.join(bytes.fromhex(c[1:]) for c in palette):
            raise ValueError('Sequência de LEDs incompatível.')
        p+=16
        tracks.append((count,tones,p))
        p+=STRIDE*count
    if len(blob)!=p:raise ValueError('Sequência de LEDs incompleta.')
    return blob,tracks

@lru_cache(maxsize=24)
def _transform(style,colors,mask,orientation):
    from .presets import COUNT
    d=[x-y for x,y in zip(b''.join(bytes.fromhex(c[1:]) for c in colors),_index()[1][style-FIRST][1])]
    deltas=[d[i::3] for i in range(3)] if any(d) else None
    ids=[]
    for k,n in enumerate(COUNT):
        first=len(ids)
        ids.extend((first+j)*6 for j in (reversed(range(n)) if orientation>>k&1 else range(n)))
    return tuple((i*3,x) for i,x in enumerate(ids) if i<len(mask) and mask[i]=='1'),deltas

@lru_cache(maxsize=16)
def _gain(n):return bytes((i*n+50)//100 for i in range(256))
def frame(style,colors,t,amount=100,orientation=0,mask='1'*PIXELS):
    if not FIRST<=style<=LAST or len(mask) not in (40,84):raise ValueError('Movimento de LEDs desconhecido.')
    blob,index=_index()
    count,_,p=index[style-FIRST]
    p+=STRIDE*(int(max(0.,t)*HZ+1e-7)%count)
    ids,delta=_transform(style,tuple(colors),mask,orientation&127)
    data=bytearray(len(mask)*3)
    if not delta:
        for i,k in ids:data[i:i+3]=blob[p+k:p+k+3]
        return bytes(data.translate(_gain(amount))) if amount!=100 else bytes(data)
    for i,k in ids:
        j=p+k
        u,v,w=blob[j+3:j+6]
        for c,(a,b,d) in enumerate(delta):
            raw=blob[j+c]*255+u*a+v*b+w*d
            data[i+c]=(min(65025,max(0,raw))*amount+12750)//25500
    return bytes(data)
def rgba(style,colors,t,amount,orientation,mask):
    pix=frame(style,colors,t,amount,orientation,mask)
    out=bytearray(4*len(mask))
    for k in range(3):out[k::4]=pix[k::3]
    out[3::4]=bytes(255 if v=='1' else 0 for v in mask)
    return bytes(out)
