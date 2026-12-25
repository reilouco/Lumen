"""Esta conta é só deste Windows. Nunca faz parte da coleção ou de uma exportação."""
from __future__ import annotations
from dataclasses import dataclass,field,asdict
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import ipaddress,re,secrets
from uuid import UUID
from . import arquivo

PATH=arquivo.BASE/'HomeAssistant.dat'
SIGN=b'LUMEN-HA\x01'
PREFIX=re.compile(r'[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*')
@dataclass(frozen=True,slots=True)
class Settings:
    node:str=field(default_factory=lambda:secrets.token_hex(7))
    enabled:bool=False
    label:str='Lumen'
    host:str=field(default='',repr=False)
    port:int=1883
    tls:bool=False
    username:str=field(default='',repr=False)
    password:str=field(default='',repr=False)
    prefix:str='homeassistant'
    # IDs das categorias intencionalmente excluídas do seletor de iluminação.
    excluded:tuple=()
    @property
    def key(self):return 'lumen_'+self.node
    @property
    def root(self):return 'lumen/'+self.node
    @property
    def identity(self):return self.host,self.port,self.tls,self.username
    def check(self):
        if (type(self.node)!=str or not re.fullmatch('[a-f0-9]{14}',self.node) or
                type(self.enabled)!=bool or type(self.tls)!=bool):
            raise ValueError('Configuração MQTT inválida.')
        for text,size in ((self.label,55),(self.host,253),(self.username,255),(self.password,4096),(self.prefix,96)):
            if (not isinstance(text,str) or len(text.encode('utf8'))>size or
                    any(ord(x)<32 or ord(x)==127 for x in text)):
                raise ValueError('Confira os campos da conexão MQTT.')
        if not self.label.strip() or self.label!=self.label.strip():
            raise ValueError('Informe um nome para o dispositivo.')
        if type(self.port)!=int or not 1<=self.port<=65535:
            raise ValueError('A porta deve estar entre 1 e 65535.')
        if not PREFIX.fullmatch(self.prefix):
            raise ValueError('Use o prefixo de descoberta sem espaços ou curingas.')
        try:ipaddress.ip_address(self.host)
        except ValueError:
            if not self.host or not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',section)
                   for section in self.host.rstrip('.').split('.')):
                raise ValueError('Informe o IP ou nome do servidor, sem protocolo nem porta.') from None
        if self.password and not self.username:raise ValueError('Informe o usuário MQTT.')
        if (not isinstance(self.excluded,tuple) or len(self.excluded)>2000 or
                any(not isinstance(i,str) or str(UUID(i))!=i for i in self.excluded)):
            raise ValueError('Configuração MQTT inválida.')
        return self

class _Blob(C.Structure):
    _fields_=[('size',W.DWORD),('data',C.c_void_p)]
def _dpapi(raw,save):
    # DPAPI de usuário, sem janela e sem chave própria do aplicativo.
    crypt=C.WinDLL('crypt32',use_last_error=True)
    lib=C.WinDLL('kernel32',use_last_error=True)
    lib.LocalFree.argtypes=(C.c_void_p,)
    lib.LocalFree.restype=C.c_void_p
    func=crypt.CryptProtectData if save else crypt.CryptUnprotectData
    func.argtypes=(C.POINTER(_Blob),C.c_void_p,C.POINTER(_Blob),C.c_void_p,C.c_void_p,W.DWORD,C.POINTER(_Blob))
    func.restype=W.BOOL
    buf=C.create_string_buffer(raw,len(raw))
    source=_Blob(len(raw),C.addressof(buf))
    dest=_Blob()
    try:
        if not func(C.byref(source),None,None,None,None,1,C.byref(dest)):
            raise ValueError('O Windows não conseguiu acessar a conexão salva. Configure a conta neste PC.')
        return C.string_at(dest.data,dest.size)
    finally:
        C.memset(source.data,0,source.size)
        if dest.data:
            C.memset(dest.data,0,dest.size)
            lib.LocalFree(dest.data)

def decode(raw):
    if not raw.startswith(SIGN):raise ValueError('Configuração MQTT inválida.')
    d=arquivo.parse(_dpapi(raw[len(SIGN):],False))
    if set(d)!=set(Settings.__dataclass_fields__) or type(d['excluded'])!=list:
        raise ValueError('Configuração MQTT inválida.')
    d['excluded']=tuple(d['excluded'])
    return Settings(**d).check()

def read(path=PATH):
    try:blob=arquivo.read(Path(path),160_000)
    except FileNotFoundError:return Settings()
    return decode(blob)

def write(cfg,path=PATH):
    packet=SIGN+_dpapi(arquivo.pack(asdict(cfg.check())),True)
    if len(packet)>160_000 or decode(packet)!=cfg:raise ValueError('Não foi possível verificar a conexão salva.')
    arquivo.durable(Path(path),packet)
