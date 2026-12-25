"""O processo da interface é usuário comum. A elevação fica no leitor .NET limitado."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
from .windows import fn,P,D,U,PTR,checked,KERNEL,close_file,tick
from .protocol import require, Unsafe

APP=Path(__file__).resolve().parent/'bin'/'ProtecaoSL.exe'
DIGEST='B5652BFFC0A650FFB61FF2BFAF40F70576609F12F5A9C5F2A3DD0A0579EC3451'


class ShellInfo(C.Structure):
    _fields_=[('size',D),('mask',W.ULONG),('window',P),('verb',W.LPCWSTR),('file',W.LPCWSTR),
              ('args',W.LPCWSTR),('dir',W.LPCWSTR),('show',C.c_int),('instance',P),('ids',P),
              ('cls',W.LPCWSTR),('clskey',P),('key',D),('icon',P),('process',P)]


class Broker:
    def __init__(self):
        self.guid=uuid.uuid4().hex
        self.name='SL_GUARD_'+self.guid
        self.process=None
        self.raw=None
        self.buffer=b''
        self.linked=False

    def open(self):
        new=fn(KERNEL,'CreateNamedPipeW',P,W.LPCWSTR,D,D,D,D,D,D,P)
        h=new('\\\\.\\pipe\\'+self.name,3|0x80000,1|8,1,4096,65536,500,None)
        checked(h and h!=P(-1).value)
        self.raw=h

    def launch(self, mode, *, elevate=True):
        require(mode in ('ensaio','prova','perfil','curva','livre','sensor'), 'Modo do supervisor desconhecido.')
        require(elevate or mode=='sensor','Teste local permitido apenas no sensor.')
        require(APP.is_file() and hashlib.sha256(APP.read_bytes()).hexdigest().upper()==DIGEST,
                'Recompile ou confira o leitor antes de abrir o controle.')
        self.open()
        shell=C.WinDLL('shell32',use_last_error=True)
        s=ShellInfo()
        s.size=C.sizeof(s)
        s.mask=0x40|0x100|0x400
        s.verb='runas' if elevate else 'open'
        s.file=str(APP)
        s.args='--'+mode+' '+self.guid
        s.dir=str(APP.parent)
        s.show=0
        checked(fn(shell,'ShellExecuteExW',W.BOOL,PTR(ShellInfo))(C.byref(s)))
        self.process=s.process
        checked(self.process)
        pid=checked(fn(KERNEL,'GetProcessId',D,P)(self.process))
        self.wait_client(pid)

    def wait_client(self,pid):
        connect=fn(KERNEL,'ConnectNamedPipe',W.BOOL,P,P)
        until=tick()+5.
        while True:
            if connect(self.raw,None):break
            e=C.get_last_error()
            if e==535:break
            if e not in (536,232) or tick()>until:raise C.WinError(e)
            time.sleep(.015)
        source=D()
        checked(fn(KERNEL,'GetNamedPipeClientProcessId',W.BOOL,P,PTR(D))(self.raw,C.byref(source)))
        require(source.value==pid, 'O canal não pertence ao leitor aberto.')
        self.linked=True

    def send(self,key):
        require(self.linked and key in ('G','D','K'),'Pulso do controle inválido.')
        written=D()
        b=(U*1)(ord(key))
        checked(fn(KERNEL,'WriteFile',W.BOOL,P,P,D,PTR(D),P)(self.raw,b,1,C.byref(written),None))
        require(written.value==1, 'Não foi possível enviar o pulso de controle.')

    def receive(self,timeout=1.6):
        until=tick()+timeout
        peek=fn(KERNEL,'PeekNamedPipe',W.BOOL,P,P,D,P,PTR(D),P)
        read=fn(KERNEL,'ReadFile',W.BOOL,P,P,D,PTR(D),P)
        while b'\n' not in self.buffer:
            n=D()
            checked(peek(self.raw,None,0,None,C.byref(n),None))
            if n.value:
                require(n.value<=8192 and len(self.buffer)<=8192,'Canal de leitura saturado.')
                block=(U*n.value)()
                got=D()
                checked(read(self.raw,block,n.value,C.byref(got),None))
                self.buffer+=bytes(block[:got.value])
            elif tick()>until:
                raise TimeoutError('O leitor não entregou uma amostra a tempo.')
            else:
                time.sleep(.012)
        line,self.buffer=self.buffer.split(b'\n',1)
        return json.loads(line.decode('utf-8'))

    def close(self):
        if self.raw:
            close_file(self.raw)
            self.linked=False
            self.raw=None
        if self.process:
            fn(KERNEL,'WaitForSingleObject',D,P,D)(self.process,2200)
            close_file(self.process)
            self.process=None

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()
