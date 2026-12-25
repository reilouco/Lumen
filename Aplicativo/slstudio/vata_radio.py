"""Canal de configuração do receptor K580PRO. Sem relatórios de digitação.

Os números de comando aqui pertencem ao relatório 0x13. Não se aplicam
aos Feature Reports do cabo. O fluxo ao vivo só envia 0x88.
"""
from __future__ import annotations
import _overlapped,_winapi
from ctypes import c_ubyte
from functools import lru_cache
import time
from .vata_usb import H,fn,W,P,open_file,close_file,signature,ok,ensure,MODEL,validate_page
from .vata_mapa import SLOTS

PREFIX='\\\\?\\hid#vid_3554&pid_fa09&mi_01&col01#'
TARGET=(0x3554,0xfa09,0x0102,2,0xff02,20,20,0)
READ={(0x84,0):(0x44,128),(0x86,0):(0x42,378),**{(0x83,i):(0x41,504) for i in range(4)}}
set_buffers=fn(H,'HidD_SetNumInputBuffers',c_ubyte,P,W.ULONG)
flush=fn(H,'HidD_FlushQueue',c_ubyte,P)
LINK='Receptor de 2,4 GHz conectado. Acorde o teclado ou selecione 2,4 GHz.'
FAIL='Resposta incompleta do teclado em 2,4 GHz.'
class RadioError(ValueError):pass

def reports(cmd:int,layer:int,data:bytes):
    count=max(1,(len(data)+13)//14)
    for i in range(count):
        d=data[14*i:14*i+14]
        p=bytes((19,cmd,count,i,(layer<<4)|len(d)))+d.ljust(14,b'\0')
        yield p+bytes((sum(p)&255,))

def transfer(h,packet,timeout):
    # Um único relatório pendente. Cancelar e recolher o resultado antes de
    # fechar o handle, inclusive se o receptor sair durante uma leitura.
    job=_overlapped.Overlapped()
    if packet is None:job.ReadFile(h,20)
    else:job.WriteFile(h,packet)
    if job.pending and _winapi.WaitForSingleObject(job.event,timeout)!=0:
        job.cancel()
        try:job.getresult(True)
        except OSError:pass
        raise RadioError(FAIL)
    result=job.getresult(True)
    if packet is None:
        if len(result)!=20:raise RadioError(FAIL)
        return result
    if result!=20:raise RadioError(FAIL)

class Transport:
    def __init__(self,path):
        ensure(path.startswith(PREFIX))
        self.h=open_file(path,0xc0000000,3,None,3,0x40000000,None)
        ok(self.h not in (P(-1).value,None))
        self.confirmed=False;self.last=None;self.packets=0;self.reduced=False
        try:
            ensure(signature(self.h)==TARGET,'Revisão do receptor diferente da esperada.')
            ok(set_buffers(self.h,128))
            self.link()
        except BaseException:
            self.close()
            raise
    def close(self):
        if self.h:close_file(self.h);self.h=None
    def _reply(self,cmd,ms):
        # O receptor também informa mudanças do vínculo espontaneamente.
        end=time.monotonic()+ms/1000
        for _ in range(8):
            left=round((end-time.monotonic())*1000)
            if left<=0:break
            p=transfer(self.h,None,left)
            if p[0]!=19 or sum(p[:19])&255!=p[19]:raise RadioError(FAIL)
            if p[1]&127!=cmd:continue
            if (p[1]|p[2])&128 or p[4]&15>14:raise RadioError(FAIL)
            return p
        raise RadioError(FAIL)
    def _read(self,cmd,layer,n,tries):
        expected=(n+13)//14
        # Em 2,4 GHz o receptor pode perder índices no meio de uma página.
        # Preferir uma página inteira. Em leituras fragmentadas, exigir duas
        # cópias iguais de CADA posição e zerar o conjunto se houver conflito.
        cache={};repeated=set()
        if expected>=27:tries=max(tries,5)
        for attempt in range(tries):
            try:
                # A fila pertence apenas à coleção de configuração deste processo.
                ok(flush(self.h))
                transfer(self.h,next(reports(cmd,layer,b'')),120)
                parts={}
                for step in range(expected+2):
                    p=self._reply(cmd,200 if not step else 90)
                    index=p[3];size=min(14,n-14*index)
                    if p[2]!=expected or index>=expected or p[4]!=(layer<<4|size):raise RadioError(FAIL)
                    chunk=p[5:5+size]
                    if index in parts and parts[index]!=chunk:raise RadioError(FAIL)
                    parts[index]=chunk
                    if index==expected-1:break
                if len(parts)==expected:return b''.join(parts[i] for i in range(expected))
                if any(i in cache and cache[i]!=d for i,d in parts.items()):
                    cache.clear();repeated.clear()
                repeated.update(cache.keys() & parts.keys())
                cache.update(parts)
                if len(repeated)==expected:return b''.join(cache[i] for i in range(expected))
                if attempt+1==tries:raise RadioError(FAIL)
                time.sleep(.025)
            except RadioError:
                if attempt+1==tries:raise
                cache.clear();repeated.clear()
                time.sleep(.025+.005*expected)
    def link(self):
        if self._read(7,0,1,2)!=b'\1':
            self.confirmed=False
            raise RadioError(LINK)
    def query(self,cmd,layer):
        if (cmd,layer)==(0x82,1):
            self.confirmed=False
            data=self._read(5,0,10,2)[:6]
            self.confirmed=data==MODEL
            return data
        ensure(self.confirmed,'Teclado não confirmado.')
        c,n=READ[cmd,layer]
        return self._read(c,layer,n,3)
    def write(self,cmd,layer,data):
        ensure(self.confirmed and type(data) is bytes and (cmd|128,layer) in READ and cmd in (3,4,6))
        read,n=READ[cmd|128,layer]
        ensure(len(data)==n)
        if cmd==4:validate_page(data)
        code=read&63
        ok(flush(self.h))
        # Receber uma confirmação por fragmento. A transação também relê a
        # página inteira e confere o conteúdo antes de mostrar sucesso.
        for pkt in reports(code,layer,data):
            time.sleep(.015)
            transfer(self.h,pkt,180)
            ack=self._reply(code,480)
            if ack[3]!=pkt[3]:raise RadioError(FAIL)
    def display(self,frame):
        ensure(self.confirmed,'Teclado não confirmado.')
        data,reduced=packed(frame)
        self.reduced=reduced
        for pkt in reports(0x88,1,data):
            if self.last is not None:
                wait=.005-(time.perf_counter()-self.last)
                if wait>0:time.sleep(wait)
            self.last=time.perf_counter()
            transfer(self.h,pkt,100)
            self.packets+=1

def _palette(groups,limit):
    """Corte mediano em RGB, ponderado pelo número de teclas. Manter preto exato."""
    off=b'\0\0\0'
    if off in groups:
        yield off,groups.pop(off)
        limit-=1
    def box(pairs):
        ranges=[max(x)-min(x) for x in zip(*(c for c,_ in pairs))]
        axis=max(range(3),key=ranges.__getitem__)
        return ranges[axis]**2*sum(len(k) for _,k in pairs),axis,pairs
    boxes=[box(list(groups.items()))]
    while len(boxes)<limit:
        pos=max(range(len(boxes)),key=lambda i:boxes[i][0])
        score,axis,colors=boxes.pop(pos)
        if not score:break
        colors.sort(key=lambda t:(t[0][axis],t[0]))
        half=len(colors)//2
        boxes.extend((box(colors[:half]),box(colors[half:])))
    for _,_,colors in boxes:
        keys=b''.join(k for _,k in colors)
        n=len(keys)
        avg=bytes((sum(c[i]*len(k) for c,k in colors)+n//2)//n for i in range(3))
        if not any(avg):avg=colors[0][0]
        yield avg,keys

@lru_cache(maxsize=4)
def packed(frame):
    ensure(type(frame) is bytes and len(frame)==312,'Esperadas 104 cores RGB.')
    groups={}
    for i,slot in enumerate(SLOTS):
        groups.setdefault(frame[3*i:3*i+3],bytearray()).append(slot)
    # O transmissor do fabricante limita um quadro a 200 bytes. Quatro
    # bytes por cor + um por tecla. Nunca truncar os índices no fim do mapa.
    limit=(200-len(SLOTS))//4
    reduced=len(groups)>limit
    items=_palette(groups,limit) if reduced else groups.items()
    data=b''.join(c+bytes((len(keys),))+keys for c,keys in items)
    ensure(0<len(data)<=200)
    return data,reduced
