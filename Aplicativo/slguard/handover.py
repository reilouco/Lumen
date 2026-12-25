"""Conferência pontual da migração. Não autoriza saídas nem escreve no Windows."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import time

from . import followup,telemetry
from .board import read_report
from .xpert import SERVICE, inspect as inspect_xpert

NAMES=telemetry.SERVICES+(SERVICE,)
NICK=('L-Connect','Vigia do L-Connect','ASUS Fan Xpert')
CORE='SLStudioNucleo'
LABELS={2:'automático',3:'sob demanda',4:'desativado'}
UNKNOWN='indeterminado'


@dataclass(frozen=True)
class Service:
    state: str
    start: str

    @property
    def stopped(self):
        return self.state in ('parado','ausente')

    @property
    def reboot(self):
        return self.start=='automático'

    @property
    def uncertain(self):
        return self.state not in ('ativo','parado','ausente') or (
            self.start not in LABELS.values() and (self.state,self.start)!=('ausente','ausente'))

    def describe(self):
        return 'ausente' if self.state==self.start=='ausente' else f'{self.state}   /   {self.start}'


def start_type(name):
    """Start na configuração local. Serviços sob demanda também podem voltar."""
    import winreg
    if name not in NAMES+(CORE,):raise ValueError('Serviço fora da lista.')
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Services\\'+name,
                            0,winreg.KEY_QUERY_VALUE) as key:
            n,kind=winreg.QueryValueEx(key,'Start')
            return LABELS.get(n,UNKNOWN) if kind==winreg.REG_DWORD and type(n) is int else UNKNOWN
    except FileNotFoundError:return 'ausente'
    except OSError:return UNKNOWN


@dataclass(frozen=True)
class Result:
    code: str
    title: str
    action: str
    details: tuple

    def summary(self):
        return dict(etapa=self.code,situação=self.title,próximo_passo=self.action,
                    observações=dict(self.details),gravação=False,
                    BIOS_exclusiva_comprovada=False,travamento_completo_testado=False)


def assess(registered,report,notes,units,usb,xpert,controllers,observation=None,*,core=None):
    """A ausência de um processo não prova ser a placa a única origem do PWM."""
    lc,watch,asus=units
    radio='desconhecido'
    if all(type(usb.get(k)) is int for k in ('tx','rx')):
        radio={(1,1):'conectado',(0,0):'ausente'}.get((usb['tx'],usb['rx']),'incompleto ou duplicado')
    owner='4+2 com teste manual' if report.checked else ('4+2 pendente' if registered else 'Original por cadastro')
    details=[('Ligação',owner+'   •   Dongle '+radio)]
    details.extend((key,svc.describe()) for key,svc in zip(NICK,units))
    if core and core.state!='ausente':details.append(('Núcleo SL',core.describe()))
    profile='Perfil salvo do CPU_FAN'
    details.append((profile,xpert.kind))
    procs=None if controllers is None else {p.casefold() for p in controllers}
    others=None if procs is None else sorted(procs-{'l-connect-service.exe','l-connect-service-watcher.exe'})
    details.append(('Outros controles consultados',UNKNOWN if others is None else ', '.join(others) or 'Nenhum em execução'))
    usable=report.checked and registered and bool(report.receipt) and notes.receipt==report.receipt
    result=None
    if usable and notes.date:
        result=followup.review(report,notes.readings)
        count=sum(item is not None for item in notes.readings[:3])
        detail=f'{count}/3 etapas principais   •   {notes.date}'
    else:detail='Sem histórico vinculado à montagem'
    details.append(('Anotações da curva',detail))
    def make(code,title,message):return Result(code,title,message,tuple(details))
    if result and result.level=='alert':
        return make('historico_alerta','Alerta nas anotações da curva',result.message)
    if observation is not None and radio=='conectado' and lc.state==watch.state=='ativo':
        if observation.get('rpm')==0 and type(observation.get('rpm')) is int:
            return make('zero','Retorno de 0 RPM','Confira a hélice da CPU imediatamente. Se ela parou, desligue o PC. A leitura é do receptor.')
        rpm=observation.get('rpm')
        if type(rpm) is not int or not 0<rpm<=2500:
            return make('giro','Sem leitura válida do receptor','Confira o giro real da fan. A presença do dongle e de um serviço ativo não comprova o funcionamento da hélice.')
        if not telemetry.matches(observation,registered):
            return make('cabo','O sinal diverge do cadastro','Confira o cabo e o CPU_FAN na UEFI. Não use a rotação do dongle como comprovação da resposta da placa.')
    if core and (core.state!='ausente' or core.uncertain):
        if not registered:
            if core.state=='ativo' and lc.stopped and watch.stopped and radio=='conectado':
                return make('nucleo','Núcleo SL em execução','Abra Proteção no Studio para conferir a curva e o receptor. Um serviço ativo, sozinho, não confirma a resposta do motor.')
            if core.state=='ativo' or lc.stopped or watch.stopped:
                return make('nucleo_incerto','Confira a refrigeração agora','Confira a conexão e o giro. Se já instalou o 4+2, registre a verificação do CPU_FAN na UEFI antes de pausar o Núcleo.')
        if usable and (core.state!='parado' or core.start!='desativado'):
            return make('nucleo_placa','O Núcleo ainda pode iniciar','Confira a curva do CPU_FAN sem o dongle. No Studio, abra Proteção e escolha Pausar Núcleo após a confirmação manual na UEFI.')
    if not registered:
        if radio!='conectado' or lc.state!='ativo' or watch.state!='ativo':
            return make('original_sem_retorno','Confira a refrigeração agora','Confira o giro. Com dois fios, use Lumen · Conexões → Configurar a SL. Se já trocou, registre o teste do CPU_FAN na aba Novo cabo 4+2.')
        return make('original','O L-Connect está ativo no cabo original','Mantenha o controle atual até concluir a migração. O Núcleo pode usar o dongle. Com o 4+2, valide o giro na UEFI.')
    if not usable:
        return make('pendente','Falta a comprovação na UEFI','Com o 4+2 instalado, confira as RPM reais a 100% e 75%, o retorno a 100% e a partida a frio sem o dongle. Use Novo cabo 4+2.')

    if not lc.stopped or not watch.stopped or (procs and any(n.startswith('l-connect-service') for n in procs)):
        title='O L-Connect ainda pode atuar' if radio!='ausente' else 'O L-Connect continua no Windows'
        return make('lconnect',title,'O controle autônomo ainda precisa ser conferido. Sem o dongle, o rádio fica fora do caminho. O serviço ainda pode ocupar o USB do LCD.')
    if asus.state=='ativo' or xpert.service=='ativo':
        if xpert.kind=='máximo salvo':
            return make('asus_maximo','O Fan Xpert tem 100% fixo salvo','Confira se o CPU_FAN só chega ao máximo em repouso após iniciar o Windows. O perfil salvo não prova o comando atual. Compare com a UEFI.')
        return make('asus','O Fan Xpert está ativo','Mesmo uma curva salva igual à da UEFI pode vir do Windows. Compare o giro a frio e depois da suspensão e confira o controle do CPU_FAN no AI Suite.')
    if others:
        return make('outro','Outro controle está aberto','Confira se o outro aplicativo atua no CPU_FAN ou no receptor. A presença do processo não comprova que ele alterou o giro.')
    if any(svc.reboot for svc in units):
        return make('retorno','Um serviço pode voltar ao iniciar','O serviço parado ainda está configurado como automático. Verifique a partida normal do Windows antes de concluir a migração.')
    if (any(svc.uncertain for svc in units) or xpert.service!=asus.state or procs is None or
            radio not in ('conectado','ausente')):
        return make('incerto','Conferência incompleta','USB ou estado dos serviços sem confirmação. Confira o CPU_FAN na UEFI e repita a consulta após estabilizar o Windows.')
    if any(svc.start=='sob demanda' for svc in units):
        return make('demanda','Um serviço pode voltar sob demanda','Confira após o logon e a suspensão. Um serviço parado sob demanda pode iniciar quando outro aplicativo o solicitar.')
    if not result or any(r is None for r in notes.readings[:3]):
        return make('medir','Compare o giro antes e depois do Windows','Anote temperatura e RPM do CPU_FAN em repouso na UEFI, no Windows e após a suspensão. O relatório considera as anotações salvas.')
    if result.level!='info':
        return make('rever','Confira a resposta da curva',result.message)
    windows=sorted((r for r in notes.readings[1:] if r),key=lambda r:r.celsius)
    low,high=windows[0],windows[-1]
    if low.target==high.target or high.rpm<=low.rpm:
        return make('sem_variacao','Falta observar o ajuste do giro','Os registros não mostram mais RPM com um alvo maior. Compare pontos estáveis em temperaturas diferentes durante o uso normal, sem forçar carga.')
    return make('sem_indicios','Sem interferência aparente nas etapas medidas','Os programas consultados estão ausentes ou desativados. Nas anotações do Windows, o giro subiu com a temperatura. A comparação é manual.')


def inspect(path,*,observation=None,now=time.monotonic):
    from .windows import service_state,other_controllers,present_devices
    began=now()
    report=read_report(path)
    registered=path.exists()
    notes=followup.load(path,report)
    def safe(fn,default,*args):
        try:return fn(*args)
        except (OSError,ValueError,RuntimeError):return default
    usb=safe(present_devices,{})
    units=tuple(Service(safe(service_state,UNKNOWN,n),start_type(n)) for n in NAMES)
    core=Service(safe(service_state,UNKNOWN,CORE),start_type(CORE))
    xp=inspect_xpert()
    others=safe(other_controllers,None)
    if not (0<=now()-began<telemetry.MAX_READ) or path.exists()!=registered or read_report(path)!=report:
        return Result('inconclusivo','A consulta expirou ou a montagem mudou','Leia novamente quando o sistema estiver estável.',())
    if observation is not None:
        start=observation.get('started')
        if type(start) not in (int,float) or not 0<=now()-start<telemetry.MAX_READ:observation=None
    result=assess(registered,report,notes,units,usb,xp,others,observation,core=core)
    clock=datetime.now().astimezone().strftime('%d/%m/%Y às %H:%M:%S')
    return Result(result.code,result.title,result.action,result.details+(('Consulta local',clock),))

