"""Migração opcional R13 → R15. A abertura do Lumen ou do MSI nunca inicia a ação."""
from __future__ import annotations
from pathlib import Path
import os,time,tempfile
from . import native_link as link
from .locking import singleton
from slguard.local import REGISTER,BINDING
from slguard.protocol import Binding,require
from slguard.handover import start_type

CLOSE='Saia do Lumen pela bandeja antes de continuar. O serviço atual deve permanecer ativo.'
MUTEX='SL_Studio_SL40_JMR_v1'

def _proof(path=None):
    """Só o recibo emitido neste sistema para os bytes exatos do vínculo tem valor."""
    path=BINDING if path is None else Path(path)
    if not path.is_file() or path.name.casefold()!='vinculo.json' or path.stat().st_size>65536:return '','',''
    for rev,sha in (('15',link.CPU_DIGEST),('15',link.PREV15_DIGEST),('15',link.FIRST15_DIGEST),('14',link.PREV14_DIGEST),
                    ('14',link.FIRST14_DIGEST),('13',link.CONTINUITY_DIGEST)):
        relay=link.approved_package('VerificadoV'+rev,sha,binding=path)
        if relay is not None:
            Binding.load(path)
            return 'R'+rev+(' · CPU_FAN' if relay else ' · curva local'),'VerificadoV'+rev,sha
    return '','',''

def version(path=None):
    return _proof(path)[0]

def adopt(path):
    with singleton(MUTEX,CLOSE):
        require(bool(link.service()) and not REGISTER.exists(),'Confira o serviço e a montagem de dois fios.')
        source=Path(path)
        edition,key,digest=_proof(source)
        require(edition,'O arquivo não confere com a aprovação local do Núcleo.')
        data=source.read_bytes()
        require(BINDING.resolve()==BINDING and not BINDING.is_symlink(),'Pasta da identidade redirecionada.')
        if BINDING.exists():
            require(BINDING.read_bytes()==data,'O vínculo atual é diferente e foi preservado.')
        else:
            BINDING.parent.mkdir(parents=True,exist_ok=True)
            require(BINDING.parent.resolve()==BINDING.parent,'Pasta de vínculo redirecionada.')
            # Publicar sem substituir um arquivo que tenha surgido durante a conferência.
            with tempfile.NamedTemporaryFile(dir=BINDING.parent,delete=False,prefix='.sl-',suffix='.tmp') as out:
                temp=Path(out.name)
                out.write(data)
                out.flush()
                os.fsync(out.fileno())
            try:
                require(temp.resolve()==temp and source.read_bytes()==data and version(source)==edition,
                        'A identidade mudou durante a conferência.')
                require(link.approved_package(key,digest,binding=temp) is ('CPU_FAN' in edition),
                        'A cópia do vínculo não foi aprovada.')
                temp.rename(BINDING) # no Windows, falha se o destino já existir
            finally:
                if temp.is_file() and temp.parent==BINDING.parent and temp.resolve()==temp:temp.unlink()
        require(version()==edition,'Não foi possível verificar o cadastro local.')
        return edition

def previous():
    require(version()=='R13 · CPU_FAN' and not REGISTER.exists(),
            'A atualização direta exige o vínculo local da R13 aprovada com CPU_FAN e o cabo de dois fios.')
    require(link.service() and start_type(link.SERVICE)=='automático','Confira se a R13 está ativa no modo automático.')
    from slguard.windows import service_state
    names=('LConnectServiceWatcher','LConnectService')
    require(all(service_state(n)=='ausente' for n in names) or
            (link.originals() and all(start_type(n)=='desativado' for n in names)),
            'Outro controlador pode usar a SL. Confira os serviços do L-Connect.')
    link.cpu_binary()

def observe(pipe,notify,*,clock=time.monotonic,pause=time.sleep,first=False):
    start=clock()
    while clock()-start<124:
        r=pipe.exchange()
        if r.result or r.phase==8:return r
        if r.phase==11:
            detail=(f'Conferindo a CPU  ·  {r.updates} leituras' if first else
                    f'Conferindo a CPU com a R13 ativa  ·  {r.updates} leituras')
        elif r.phase==13:detail='Verificando o serviço após o ensaio'
        else:detail=link.PHASE[r.phase]
        if r.temp:detail+=f'  ·  {r.temp/100:.1f} °C'.replace('.',',')
        notify(detail)
        pause(.19)
    raise TimeoutError('O piloto não confirmou o término.')

def upgrade(notify):
    """Somente por clique com confirmação. O piloto elevado é o responsável pela reversão."""
    with singleton(MUTEX,CLOSE):
        previous()
        action=link.Action()
        channel=None
        last=None
        code=None
        problem=None
        try:
            channel=action.start('atualizar')
            channel.open(seconds=7,stopped=lambda:action.result() is not None)
            last=observe(channel,notify)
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
        if code==4 and last is not None and last.result==4 and version()=='R15 · CPU_FAN' and link.service():
            evidence=(' A identificação automática também reconheceu o par.' if getattr(last,'flags',0)&128 else
                      ' O vínculo anterior foi confirmado. A descoberta em um Windows novo ficou sem confirmação.')
            return 'A R15 confirmou a curva e o serviço está ativo.'+evidence+' Abra o Lumen para retomar o LCD e os LEDs.'
        if code in (2,7,65,66,67,68,69) and version()=='R13 · CPU_FAN' and link.service():
            cause=link.ISSUE[last.cause] if last and last.cause else 'A troca não foi confirmada.'
            raise RuntimeError(cause+' A R13 está ativa. Você pode reabrir o Lumen.')
        raise RuntimeError('O retorno do controle não foi confirmado. Confira a refrigeração imediatamente. Se a fan parar, desligue o PC.') from problem
