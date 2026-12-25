"""K580RGB-PRO V10.0.6. Configuração pelo cabo ou receptor de 2,4 GHz.

Sem gancho de teclado e sem leitura de eventos de digitação. O modo contínuo usa
somente 08 pelo cabo ou 88 pelo rádio. A troca de mapa fixo exige adesão local.
"""
from __future__ import annotations
from ctypes import wintypes as W
from dataclasses import dataclass,replace
import ctypes as C
import struct,time
from slguard.windows import _interfaces,fn
from .vata_mapa import expand,unpack
from . import artemis

K=C.WinDLL('kernel32',use_last_error=True)
H=C.WinDLL('hid',use_last_error=True)
P=C.c_void_p
open_file=fn(K,'CreateFileW',P,C.c_wchar_p,W.DWORD,W.DWORD,P,W.DWORD,W.DWORD,P)
close_file=fn(K,'CloseHandle',W.BOOL,P)
attributes=fn(H,'HidD_GetAttributes',C.c_ubyte,P,P)
preparsed=fn(H,'HidD_GetPreparsedData',C.c_ubyte,P,P)
caps=fn(H,'HidP_GetCaps',C.c_long,P,P)
release=fn(H,'HidD_FreePreparsedData',C.c_ubyte,P)
send=fn(H,'HidD_SetFeature',C.c_ubyte,P,P,W.DWORD)
receive=fn(H,'HidD_GetFeature',C.c_ubyte,P,P,W.DWORD)
GUID='4d1e55b2-f16f-11cf-88cb-001111000030'
MODEL=b'\x03\0\0\0\0\x79'
TARGET=(0x258a,0x010c,0x1006,1,0xff00,0,0,520)
SIZES={(0x82,1):6,(0x84,0):128,(0x83,0):512,(0x83,1):512,(0x83,2):512,(0x83,3):512,(0x86,0):378}
LIVE=b'\6\x08\0\0\1\0\x7a\1'
def ok(x):
    if not x:raise C.WinError(C.get_last_error())
def ensure(x,why='Resposta USB diferente da esperada.'):
    if not x:raise ValueError(why)
def handle(path,access=0):
    h=open_file(path,access,3,None,3,0,None)
    ok(h not in (P(-1).value,None))
    return h
def signature(h):
    a=(C.c_ushort*6)(12);ok(attributes(h,a))
    pp=P()
    ok(preparsed(h,C.byref(pp)))
    try:
        cap=(C.c_ushort*64)()
        ensure(caps(pp,cap)==0x110000,'O Windows não forneceu os dados HID.')
        return tuple(a[2:5])+tuple(cap[:5])
    finally:release(pp)
def find():
    from .vata_radio import PREFIX
    matches=[];unsupported=False;radios=[]
    for p in _interfaces(GUID):
        if p.startswith(PREFIX):radios.append(p)
        if not p.startswith('\\\\?\\hid#vid_258a&pid_010c&mi_01&col'):continue
        h=handle(p)
        try:
            s=signature(h)
            if s==TARGET:matches.append(p)
            elif s[-1]==520:unsupported=True
        finally:close_file(h)
    ensure(len(matches)<=1,'Há dois teclados compatíveis. Conecte somente um deles por USB.')
    if matches:return matches[0]
    if unsupported:raise ValueError('Revisão USB diferente da V10.0.6. Controle suspenso.')
    ensure(len(radios)<=1,'Conecte apenas um receptor do K580PRO.')
    if radios:return radios[0]
    raise ValueError('Aguardando o K580PRO por USB ou 2,4 GHz.')
def idle():
    ensure(not artemis.find_processes(('oemdrv.exe',)),'Feche o aplicativo OemDrv da Redragon para liberar o teclado.')
def packet(cmd,param,body):
    return struct.pack('<6BH',6,cmd,param,0,1,0,len(body))+body.ljust(512,b'\0')
def validate_page(page):
    ensure(len(page)==128 and page[-2:]==b'\x5a\xa5' and page[56:58]==b'\xff\xff' and page[10] in (*range(19),21),
           'Página de configuração não reconhecida. Nada foi gravado.')
    return page
@dataclass(frozen=True)
class Snapshot:
    settings:bytes
    colors:bytes
    base:bytes
    fn:bytes
    fn2:bytes=bytes(512)
    tap:bytes=bytes(512)
    @property
    def grid(self):return unpack(self.colors)

class Keyboard:
    def __init__(self):
        self.h=None;self.live=False;self.snapshot=None
        idle()
        from .vata_radio import PREFIX,Transport
        self.path=find()
        self.wireless=self.path.startswith(PREFIX)
        self.radio=Transport(self.path) if self.wireless else None
        self.h=self.radio.h if self.radio else handle(self.path,0xc0000000)
        try:
            if not self.radio:ensure(signature(self.h)==TARGET,'O dispositivo USB mudou.')
            self.refresh()
        except BaseException:
            self.close()
            raise
    def _query(self,cmd,param=0):
        if self.radio:return self.radio.query(cmd,param)
        n=SIZES[(cmd,param)]
        request=packet(cmd,param,bytes(n))
        time.sleep(.021)
        ok(send(self.h,request,520))
        data=C.create_string_buffer(b'\6',520)
        time.sleep(.021)
        ok(receive(self.h,data,520))
        reply=data.raw
        ensure(reply[:8]==request[:8],'O teclado não confirmou a consulta USB.')
        return reply[8:8+n]
    def _identify(self):
        ensure(self._query(0x82,1)==MODEL,'Modelo diferente do K580PRO. Controle suspenso.')
    def refresh(self):
        self._identify()
        page=validate_page(self._query(0x84))
        colors=self._query(0x86)
        base=self._query(0x83)
        fnkeys=self._query(0x83,1)
        ensure(base[236:240]==b'\r\0\0\0' and fnkeys[236:240] in (bytes(4),b'\r\0\0\0'),'A matriz do teclado não corresponde ao modelo.')
        self.snapshot=Snapshot(page,colors,base,fnkeys,self._query(0x83,2),self._query(0x83,3))
        return self.snapshot
    def display(self,frame):
        ensure(self.h and self.snapshot,'Teclado não confirmado.')
        # Nunca aceitar pacotes do Artemis. Só as 104 trincas RGB passam pelo mapa.
        if self.radio:self.radio.display(frame)
        else:ok(send(self.h,LIVE+expand(frame)+bytes(134),520))
        self.live=True
    def release(self):
        if self.h and self.live:
            self.live=False
            # Repor imediatamente o mapa guardado. Para efeitos nativos, basta
            # interromper o fluxo. Não regravar o efeito para fazer uma transição.
            if self.snapshot and self.snapshot.settings[10]==21:
                frame=self.snapshot.grid
                if self.radio:self.radio.display(frame)
                else:ok(send(self.h,LIVE+expand(frame)+bytes(134),520))
    def close(self,restore=True):
        if self.h:
            try:
                if restore:self.release()
            finally:
                if self.radio:self.radio.close()
                else:close_file(self.h)
                self.h=None
    def check_link(self):
        if self.radio:self.radio.link()
    def apply_profile(self,grid,root,ready):
        """Troca estática pelo receptor. Não recebe páginas, comandos ou ajustes."""
        from . import vata_memoria as m
        ensure(self.wireless and self.radio and self.h and self.snapshot)
        before=self.snapshot
        request=m.profile_request(root,before,grid)
        _,old,new=request.changes[0]
        if old==new:return False
        idle()
        self._identify()
        settings=validate_page(self._query(0x84))
        ensure(settings[9:12]==before.settings[9:12] and settings[94]==before.settings[94],m.SLOT_ERROR)
        def verify(cmd,layer):
            ensure((cmd,layer)==(6,0))
            return self._query(0x86)
        def write(cmd,layer,payload):
            ensure((cmd,layer)==(6,0) and payload in (old,new))
            from .vata_radio import RadioError
            # Uma confirmação perdida não significa que o K580PRO descartou
            # a página. Só repetir uma vez se a página anterior ainda estiver
            # intacta, com a mesma identificação, e o pedido continuar atual.
            previous=old if payload==new else new
            for attempt in range(2):
                try:
                    self.radio.write(6,0,payload)
                    break
                except RadioError:
                    time.sleep(.28)
                    self._identify()
                    current=verify(6,0)
                    if current==payload:return
                    if attempt or current!=previous or (payload==new and not ready()):raise
                    idle()
                    current_settings=validate_page(self._query(0x84))
                    ensure(current_settings[9:12]==settings[9:12] and current_settings[94]==settings[94],m.SLOT_ERROR)
            time.sleep(.19)
        outcome=m.transaction(request,root,before,verify,write,ready=ready)
        if outcome is None:return False
        self.snapshot=replace(before,settings=settings,colors=new)
        self.live=False
        return True
    def apply(self,request,root):
        # Exclusivo da fila da UI. A fila de quadros não cria pedidos de gravação.
        from .vata_memoria import transaction
        self.release()
        idle()
        before=self.refresh()
        def verify(cmd,layer):
            return self._query(cmd|0x80,layer)
        def write(cmd,layer,payload):
            ensure((cmd,layer) in ((3,0),(3,1),(3,2),(3,3),(4,0),(6,0)) and
                   isinstance(payload,bytes) and len(payload)==(504 if self.radio and cmd==3 else SIZES[(cmd|0x80,layer)]))
            if cmd==4:validate_page(payload)
            self._identify()
            if self.radio:self.radio.write(cmd,layer,payload)
            else:ok(send(self.h,packet(cmd,layer,payload),520))
            time.sleep(.19)
        try:return transaction(request,root,before,verify,write)
        finally:self.refresh()
