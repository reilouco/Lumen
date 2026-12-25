"""Entrada das cores finais do dispositivo virtual no Artemis. Um quadro, sem fila."""
from __future__ import annotations
import ctypes as C,time
from . import artemis as ar
from slguard.windows import tick_ms,close_file,checked

SIZE=352
def decode(blob,pid,now):
    if len(blob)!=SIZE:raise ValueError('Quadro de teclado truncado.')
    magic,src,seq,n,stamp,changes,reserved=ar.HEADER.unpack_from(blob)
    if magic!=b'LKV1' or src!=pid or seq&1 or n!=104 or changes>104 or reserved:
        raise ValueError('Cabeçalho do teclado inválido.')
    if stamp==0 or not 0<=now-stamp<=1400:raise ValueError('Sem cores recentes do Artemis.')
    return blob[32:344]

class Bridge:
    def __init__(self):
        self.ptr=self.handle=None;self.pid=0;self.next=0.;self.retry=0.;self.valid=False
        self.latest=None;self.last=0;self.seq=-1;self.hint=0
    def close(self):
        if self.handle:
            ar.unmap_view(self.ptr);close_file(self.handle)
        self.ptr=self.handle=None;self.pid=0;self.seq=-1;self.valid=False;self.latest=None
        self.retry=0.;self.last=0;self.hint=0
    def connect(self,pid):
        h=ar.open_map(ar.READ,False,'Local\\Lumen.K580.v1.'+str(int(pid)))
        if not h:return
        try:self.ptr=checked(ar.map_view(h,ar.READ,0,0,SIZE))
        except BaseException:close_file(h);raise
        self.handle=h;self.pid=pid;self.seq=-1
    def poll(self,now,hint):
        hint=hint if isinstance(hint,int) and hint>0 else 0
        if hint and hint!=self.hint:
            if self.pid and self.pid!=hint:self.close()
            self.next=0.
        self.hint=hint
        if not self.ptr and now>=self.next:
            self.next=now+3.
            try:
                if hint:self.connect(hint)
                else:
                    for p in ar.pids():
                        self.connect(p)
                        if self.ptr:break
            except OSError:
                self.close();self.hint=hint;self.next=now+3.
        if not self.ptr:return None
        p=self.ptr;stamp=tick_ms()
        for _ in range(2):
            seq=C.c_uint32.from_address(p+8).value
            if seq&1:continue
            if seq==self.seq and self.latest is not None and 0<=stamp-self.last<=1400:return self.latest
            blob=C.string_at(p,SIZE)
            if seq!=C.c_uint32.from_address(p+8).value or seq!=ar.HEADER.unpack_from(blob)[2]:continue
            try:
                self.latest=decode(blob,self.pid,tick_ms())
                self.seq=seq;self.last=ar.HEADER.unpack_from(blob)[4]
                self.valid=True;self.retry=0.
                return self.latest
            except ValueError:break
        if self.latest is not None and 0<=stamp-self.last<1400:return self.latest
        self.valid=False
        if not self.retry:self.retry=now+1.6
        if now>=self.retry:self.close();self.hint=hint;self.next=now+1.
        return None
