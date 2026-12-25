"""Ajustes por posição física no vidro, antes da permutação do receptor."""
from __future__ import annotations
from collections import deque
from functools import lru_cache
from struct import iter_unpack
from . import options as op
from .geometry import TRACKS
from .color import index_map

@lru_cache(maxsize=256)
def table(gain,gamma):
    return bytes(round(255*(v/255.)**(gamma*.01)*gain*.000001) for v in range(256))

class Optics:
    """Uma instância por conjunto de controles, escrita apenas pela saída RGB."""
    def __init__(self,config,mask=None,scale=100):
        p=op.look(config)
        self.delay=p['delay']*.001
        self.queue=deque(maxlen=16)
        self.last=0.
        self.low=p['low'];self.high=p['high']
        self.flash=p['flash']
        self.black=[False]*40
        self.prev=bytes(120)
        self.flashes=[None]*40
        self.unstable=False
        self.last_data=None
        self.latest=None
        self.failed=''
        rows=[]
        mask=[100]*40 if mask is None else mask
        if not len(mask)==40 or any(type(n) is not int or n<0 or n>100 for n in mask):raise ValueError('Máscara inválida.')
        for row,track in zip(p['rows'],TRACKS,strict=True):
            for i in track:
                # nível global, horário, intensidade da fileira, máscara, canal
                factor=p['level']*scale*row[0]*mask[i]/10000.
                rows.append(tuple(table(round(factor*v),row[-1]) for v in row[1:4]))
        self.channels=tuple(z for row in rows for z in row)
        self.common=self.channels[0] if all(lut==self.channels[0] for lut in self.channels) else None
    def static(self,data):
        if self.common is not None:return data.translate(self.common)
        return bytes(t[v] for t,v in zip(self.channels,data,strict=True))
    def reset(self):
        self.queue.clear();self.black=[False]*40
        self.flashes=[None]*40;self.prev=bytes(120)
        self.latest=self.last_data=None;self.unstable=False;self.last=0.
    def filter(self,data,now):
        if len(data)!=120 or type(data) is not bytes:raise ValueError('Esperados 40 pontos.')
        if now-self.last>.28 or now<self.last:self.reset()
        self.last=now
        if self.delay:
            self.queue.append((now,data))
            while len(self.queue)>1 and self.queue[1][0]<=now-self.delay:self.queue.popleft()
            if now-self.queue[0][0]>self.delay+.047:self.queue.popleft()
            data=self.queue[0][1]
        if self.last_data==data and not self.unstable:return self.latest
        raw=self.static(data)
        self.unstable=False
        if self.high or self.low or self.flash:
            dst=bytearray(raw)
            for i,(r,g,b) in enumerate(iter_unpack('BBB',raw)):
                value=max(r,g,b)
                start=i*3
                if self.high or self.low:
                    dark=(value<=self.low or (self.black[i] and value<self.high))
                    self.black[i]=dark
                    if dark:
                        dst[start:start+3]=b'\0\0\0'
                        self.flashes[i]=None
                        continue
                if self.flash:
                    if min(r,g,b)>=165 and value>=206:
                        last=max(self.prev[start:start+3])
                        if self.flashes[i] is None and value-last>=85:self.flashes[i]=now
                        t=self.flashes[i]
                        if t is not None and 0<=now-t<.095:
                            # Picos brancos breves. Um corte para branco sustentado recupera o valor exato.
                            factor=1-self.flash*.0075
                            dst[start:start+3]=bytes((round(r*factor),round(g*factor),round(b*factor)))
                            self.unstable=True
                    else:self.flashes[i]=None
            self.prev=raw
            raw=bytes(dst)
        self.last_data=data;self.latest=raw
        return raw
    def input(self,data,now):
        if self.failed:return data
        try:return self.filter(data,now)
        except Exception:
            self.failed='Filtro RGB indisponível. Usando cores originais.'
            return data
    def preview(self,data):
        return self.latest if self.latest is not None else self.static(data)

def build(config,mask=None,scale=100):
    if not mask and scale==100 and config==op.LOOK:return None
    return Optics(config,mask,scale)
def logical(pixels,tune):
    """Levar os arcos do LCD de volta ao lado que o usuário vê no gabinete."""
    if pixels is None:return None
    if not (tune.swap or tune.flip or tune.opposite or tune.outer_xor):return pixels
    from .fileiras import cabinet
    return cabinet(pixels,index_map(tune.swap,tune.flip,tune.opposite,tune.outer_xor))
