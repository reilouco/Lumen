"""Vínculo de uma SL por WinUSB. Sem servidor HTTP, dados ou serviço da Lian Li."""
from __future__ import annotations
from dataclasses import dataclass,field
import json
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time
from slguard import windows
from slguard.handover import start_type
from slguard.local import REGISTER,BINDING,unique_keys
from slguard.protocol import Binding,require
from . import native_link as link,upgrade_cpu as migration
from .locking import singleton

NAMES=('LConnectServiceWatcher','LConnectService')
CLOSE='Saia do Lumen pela bandeja antes de configurar a SL. Deixe a fan girando e o PC em repouso.'
ATTENTION='Confira a refrigeração agora. Se a fan parar, desligue o PC.'
STATUS={
   66:'Outra ação do Núcleo está em andamento.',
   68:'Já há um Núcleo neste computador. Use Núcleo já instalado.',
   71:'A SL está sem pareamento. Use Recuperar par com a identificação da sua própria fan.',
   72:'PWM ou FG externo detectado. Para o cabo 4+2, use a validação da placa no Lumen.',
   73:'A identificação, o giro, o cabo ou o vínculo da SL não conferiu. Confira se há um único grupo ligado a este dongle.',
   74:'O WinUSB não liberou as duas interfaces. Confira se outro controlador está usando o rádio.',
   75:'Sem resposta estável. Confira a alimentação, o dongle e o cabo de sincronização da placa.'
}

class Unpaired(ValueError):pass

def topology():
    return tuple(windows.service_state(n) for n in NAMES)

def available():
    require(link.service() is None,'Já existe um Núcleo. Use Núcleo já instalado.')
    require(not REGISTER.exists(),'A montagem registrada é 4+2. Confira o controle na placa.')
    require(topology()==('ausente','ausente'),
            'Há serviços do fabricante instalados. Use a migração assistida se eles já controlam esta fan.')
    require(BINDING.resolve()==BINDING and not BINDING.is_symlink(),'Pasta da identidade redirecionada.')
    windows.ensure_free()
    devices=windows.present_devices()
    require(tuple(devices[k] for k in ('tx','rx','lcd'))==(1,1,1),
            'Conecte um único dongle L-Wireless V1 e o USB do LCD desta SL.')
    return windows.lcd_instance()

@dataclass(frozen=True)
class Found:
    identity:Binding=field(repr=False)
    rpm:int
    header:int
    samples:int
    lcd:str=field(repr=False)
    at:float
    unbound:bool=False
    @property
    def relay(self):return self.header>0
    @property
    def mode(self):
        return 'CPU_FAN via dongle' if self.relay else 'Curva local pela temperatura da CPU'

def decode(data,lcd):
    require(type(data) is bytes and 0<len(data)<=512,'Informações do par inválidas.')
    value=json.loads(data.decode('ascii'),object_pairs_hook=unique_keys)
    fields={'schema','type','fan','master','channel','slot','rpm','header','samples'}
    require(type(value) is dict and value.keys()==fields and all(type(value[k]) is int for k in fields-{'fan','master'})
            and value['schema']==1 and value['type']==24 and 400<=value['rpm']<=2400
            and 0<=value['header']<=255 and 3<=value['samples']<=14,'Faltou a comprovação da SL individual.')
    def addr(key):
        raw=value[key]
        require(type(raw) is str and len(raw)==12,'Identificação de rádio inválida.')
        return bytes.fromhex(raw)
    pair=Binding(addr('fan'),addr('master'),value['channel'],value['slot'])
    return Found(pair,value['rpm'],value['header'],value['samples'],lcd,time.monotonic())

def remember(pair):
    # Nunca trocar silenciosamente o vínculo que o usuário já guardou.
    path=BINDING
    path.parent.mkdir(parents=True,exist_ok=True)
    require(path.resolve()==path and path.parent.resolve()==path.parent,'Pasta de vínculo redirecionada.')
    if not path.exists():
        doc=dict(schema=1,type=24,fan=pair.fan.hex(),master=pair.master.hex(),channel=pair.channel,slot=pair.slot)
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,prefix='.sl-',suffix='.tmp') as out:
            temp=Path(out.name)
            out.write(json.dumps(doc).encode('ascii'))
            out.flush()
            os.fsync(out.fileno())
        try:
            require(temp.resolve()==temp and Binding.load(temp)==pair,'Cópia divergente.')
            temp.rename(path)
        finally:
            if temp.is_file() and temp.parent==path.parent and temp.resolve()==temp:temp.unlink()
    require(path.stat().st_size<=500 and Binding.load(path)==pair,'A SL mudou. A identificação anterior foi preservada.')

def scan(*,unbound=False,card=None):
    require(type(unbound) is bool,'Modo de consulta inválido.')
    require(not unbound or card is None,'Identifique a SL livre antes de confirmar o cartão.')
    with singleton(migration.MUTEX,CLOSE):
        lcd=available()
        expected=read_card(card,lcd) if card is not None else None
        # Os identificadores privados não aparecem na linha de comando.
        # Somente o hardware escolhe canal, posição, modo de giro e amostras.
        cmd='--consultar-par' if unbound else '--identificar-cartao' if expected else '--identificar-sl'
        io={'input':expected} if expected else {'stdin':subprocess.DEVNULL}
        out=subprocess.run([str(link.cpu_binary()),cmd],creationflags=subprocess.CREATE_NO_WINDOW,
                           capture_output=True,timeout=10,**io)
        if out.returncode==71:raise Unpaired(STATUS[71])
        require(out.returncode==0,STATUS.get(out.returncode,'A consulta não foi concluída. Confira os requisitos do Windows.'))
        require(out.stdout.startswith(b'LIVRE ')==unbound,'A situação do vínculo mudou.')
        found=decode(out.stdout.removeprefix(b'LIVRE '),lcd)
        if expected is not None:
            require(expected==found.identity.fan+found.identity.master,
                    'Os dados recebidos não conferem com o cartão da SL.')
        if unbound:
            require(found.identity.slot==1,'Posição inicial inesperada.')
            found=Found(found.identity,found.rpm,found.header,found.samples,lcd,found.at,True)
        require(available()==lcd,'A conexão do LCD mudou.')
        if BINDING.exists():
            require(BINDING.stat().st_size<=500 and Binding.load(BINDING)==found.identity,
                    'O vínculo salvo é de outra montagem. O arquivo anterior foi preservado.')
        return found

def _tag(lcd):
    return hashlib.sha256(lcd.casefold().split('#')[2].encode('utf-8')).hexdigest()

def export(target,source=None):
    """Cartão opcional. Nenhuma aprovação térmica, senha ou preferência acompanha a identificação."""
    origin=BINDING if source is None else Path(source)
    require(migration.version(origin) and link.service(),'Selecione o vínculo aprovado neste Windows.')
    device=_tag(windows.lcd_instance())
    b=Binding.load(origin)
    text=json.dumps(dict(formato='SL-ID-1',fan=b.fan.hex(),tx=b.master.hex(),lcd=device),sort_keys=True)
    require(migration.version(origin) and b==Binding.load(origin),'O vínculo mudou.')
    p=Path(target)
    require(p.is_absolute() and p.suffix.lower()=='.slid' and not p.exists() and not p.is_symlink(),
            'Use um novo arquivo com a extensão .slid.')
    with p.open('x',encoding='ascii') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    require(p.read_text('ascii')==text,'Confira o cartão salvo.')

def read_card(path,lcd):
    p=Path(path)
    msg='Cartão da SL inválido. Escolha um arquivo .slid salvo pelo Lumen.'
    require(p.is_file() and not p.is_symlink() and p.suffix.lower()=='.slid' and 0<p.stat().st_size<=512,msg)
    with p.open('rb') as f:raw=f.read(513)
    require(len(raw)<=512,msg)
    try:data=json.loads(raw.decode('ascii'),object_pairs_hook=unique_keys)
    except (ValueError,TypeError,RecursionError):raise ValueError(msg) from None
    require(type(data) is dict and data.keys()=={'formato','fan','tx','lcd'} and data['formato']=='SL-ID-1',msg)
    require(data['lcd']==_tag(lcd),'Esse cartão não corresponde ao USB do LCD conectado.')
    result=[]
    for k in ('fan','tx'):
        v=data[k]
        require(type(v) is str and len(v)==12 and all(c in '0123456789abcdef' for c in v) and
                v not in ('0'*12,'f'*12),msg)
        result.append(bytes.fromhex(v))
    require(result[0]!=result[1],msg)
    return b''.join(result)

def compare(path,found):
    require(read_card(path,found.lcd)==found.identity.fan+found.identity.master,
            'O cartão guardado não corresponde à mesma fan, LCD e dongle.')
    return found.identity.fan.hex()

def run(found,notify,*,confirm_id=''):
    """Só após confirmação explícita. A aprovação é emitida pelo piloto, nunca pela tela."""
    with singleton(migration.MUTEX,CLOSE):
        require(type(found) is Found and 0<=time.monotonic()-found.at<=120 and available()==found.lcd,
                'A identificação mudou ou expirou. Identifique a SL novamente.')
        if found.unbound:
            require(type(confirm_id) is str and confirm_id.strip().lower()==found.identity.fan.hex(),
                    'Para vincular, confirme o identificador da sua SL ou use o cartão guardado.')
        else:require(not confirm_id,'Use Identificar para a SL já vinculada.')
        remember(found.identity)
        mode=found.relay
        action=link.Action()
        channel=last=code=problem=None
        try:
            channel=action.start('vincular-sl' if found.unbound else 'independente',relay=mode)
            channel.open(seconds=7,stopped=lambda:action.result() is not None)
            last=migration.observe(channel,notify,first=True)
        except Exception as exc:
            if not action.process:raise
            problem=exc
        finally:
            if channel is not None and channel.handle is not None:
                try:channel.exchange(done=True)
                except (ValueError,OSError,RuntimeError):pass
                finally:channel.close()
            try:
                if action.process:code=action.result(55000)
            finally:action.close()
        if code==4 and last is not None and last.result==4 and last.relay==mode and not last.cause and (
            link.approved_package('VerificadoV15',link.CPU_DIGEST) is mode and
            Binding.load(BINDING)==found.identity and link.service() and start_type(link.SERVICE)=='automático'):
            return 'R15 ativa e automática  ·  '+found.mode+'. Abra o Lumen para usar o LCD e os 40 LEDs.'
        if code==6:
            raise RuntimeError('A partida automática ficou sem confirmação. Confira o serviço antes de reiniciar. '+ATTENTION)
        details=(link.ISSUE[last.cause] if last and last.cause and last.cause!=5 else STATUS.get(code,''))
        pairing=' O vínculo pode ter sido salvo. Consulte de novo antes de parear.' if found.unbound else ''
        raise RuntimeError((details+' A ativação não foi confirmada.'+pairing+' '+ATTENTION).strip()) from problem
