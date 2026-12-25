"""Contrato local do Núcleo SL. Nenhuma escrita USB ou acesso ao sensor aqui."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as C
from ctypes import wintypes as W
import _winapi as win
from pathlib import Path
import os,time,uuid,struct,winreg
from .assets import checksum
from slguard.windows import D,P,PTR,checked,tick_ms
from slguard.broker import ShellInfo
from slguard.local import BINDING
from slguard.protocol import require
from .radio_trace import Radio,WIRE,DETAIL,PAGES,PULSE

FILE=Path(__file__).resolve().parents[1]/'NucleoSL'/'NucleoSL.exe'
DIGEST='f94d223b64769d7e91e6f2557b2a1f176687cbf34efe2605ac3d3b677d2603a0'
UPDATE_FILE=FILE.parent.with_name('NucleoSL-R2')/'NucleoSL.exe'
UPDATE_DIGEST='7329605c56c3d96694c2a6a2dc75702aa5633509358e1949ffbedf94691a3cf1'
SENSOR_FILE=FILE.parent.with_name('NucleoSL-R3b')/'NucleoSL.exe'
SENSOR_DIGEST='ba9e4c26179ee4b9bc59bc7ae7ba8c38a2e656aa1055570976238f25823264fb'
MOTION_FILE=FILE.parent.with_name('NucleoSL-R4')/'NucleoSL.exe'
MOTION_DIGEST='7b9f46f29959ca63deb247d074ed14041a95f858da8759ebe2a3abe59b04ef25'
ECHO_FILE=FILE.parent.with_name('NucleoSL-R5')/'NucleoSL.exe'
ECHO_DIGEST='b392d3fd23dc7fda3f3d5362549cb5be41c0e5e39b32bd0b40efbcbd1622f07f'
RADIO_FILE=FILE.parent.with_name('NucleoSL-R6')/'NucleoSL.exe'
RADIO_DIGEST='490e4a17d6c76b9f77d9f111bf2d294fb56a57b2856a08bdf6d8f25596abb0f3'
RADIO7_FILE=FILE.parent.with_name('NucleoSL-R7')/'NucleoSL.exe'
RADIO7_DIGEST='32a825b12cb36f8b906e2251883b2dd5a26020a9b8a22189121861291e5177e4'
RADIO8_FILE=FILE.parent.with_name('NucleoSL-R8')/'NucleoSL.exe'
RADIO8_DIGEST='f40010c9c9b0705deded8a40039360b20f5b05d5af2f4df91b98c28002c98bc7'
RADIO9_FILE=FILE.parent.with_name('NucleoSL-R9')/'NucleoSL.exe'
RADIO9_DIGEST='8afa601c07abbd99010cb9a617f6e2166c09a26ae71fa97d5e5d1cf11dad468d'
CURVE_FILE=FILE.parent.with_name('NucleoSL-R10')/'NucleoSL.exe'
CURVE_DIGEST='eedc9c34826bf1ed00d786799aff09fe6879c226badd6e79c424bd90155aabd1'
EDITOR_FILE=FILE.parent.with_name('NucleoSL-R11')/'NucleoSL.exe'
EDITOR_DIGEST='e7d734f3fd27d3359669fe399671a38e541483053f1886e45df1371b0839c7ee'
STABLE_FILE=FILE.parent.with_name('NucleoSL-R12')/'NucleoSL.exe'
STABLE_DIGEST='0ebaa2f3592238da84e83521f97220b6d1289bdc2aa13e226c36fb46a365faa2'
CONTINUITY_FILE=FILE.parent.with_name('NucleoSL-R13')/'NucleoSL.exe'
CONTINUITY_DIGEST='116cafe00ce7bec23450a42ff89b2b6118c5fa298d754023b6cc62bfd5e86159'
CPU_FILE=FILE.parent.with_name('NucleoSL-R15')/'NucleoSL.exe'
FIRST15_FILE=FILE.parent.with_name('NucleoSL-R15.0')/'NucleoSL.exe'
PREV15_FILE=FILE.parent.with_name('NucleoSL-R15.1')/'NucleoSL.exe'
PREV15_DIGEST='d76917901684dc9a136c6149d9ec7a404a54bca07e0bada7aff7614f0f1c450a'
FIRST15_DIGEST='e5c26245491df679fe0d169de63fbf6c25f846aa8cc37a56adca50a1714c4cb4'
PREV14_FILE=FILE.parent.with_name('NucleoSL-R14')/'NucleoSL.exe'
PREV14_DIGEST='eba1b76d4c97e99106a0d02e8a4dcbf2e3162d4b711d1d7c6162cf10be85aa6d'
FIRST14_FILE=FILE.parent.with_name('NucleoSL-R14.0')/'NucleoSL.exe'
FIRST14_DIGEST='c556912aff4199ad851c48621c02011e03c91bdc479858fa8dc3294fb34af880'
CPU_DIGEST='cfbc2feac823ba247c199622fbb338ca8e8cae666c0ddb66deb2f813126df6cc'

def cpu_binary():
    require(CPU_FILE.is_file() and CPU_FILE.resolve()==CPU_FILE and
            checksum(CPU_FILE,16_777_216)==CPU_DIGEST,'Confira o pacote térmico R15.')
    return CPU_FILE
def approved_package(label,digest,*,binding=None):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\SL Studio\Nucleo',
                            0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
            token=winreg.QueryValueEx(key,label)[0]
        path=BINDING if binding is None else binding
        if path.resolve()!=path or not path.is_file() or path.is_symlink():return None
        base=(digest+'.'+checksum(path,65536)).upper()
        if token==base+'.CPU_FAN':return True
        if token==base:return False
    except (OSError,ValueError,RuntimeError):pass
    return None

EDITION2=approved_package('VerificadoV2',UPDATE_DIGEST) is not None
EDITION3=approved_package('VerificadoV3',SENSOR_DIGEST) is not None
EDITION4=approved_package('VerificadoV4',MOTION_DIGEST) is not None
EDITION5=approved_package('VerificadoV5',ECHO_DIGEST) is not None
EDITION6=approved_package('VerificadoV6',RADIO_DIGEST) is not None
EDITION7=approved_package('VerificadoV7',RADIO7_DIGEST) is not None
EDITION8=approved_package('VerificadoV8',RADIO8_DIGEST) is not None
EDITION9=approved_package('VerificadoV9',RADIO9_DIGEST) is not None
EDITION10=approved_package('VerificadoV10',CURVE_DIGEST) is not None
EDITION11=approved_package('VerificadoV11',EDITOR_DIGEST) is not None
EDITION12=approved_package('VerificadoV12',STABLE_DIGEST) is not None
EDITION13=approved_package('VerificadoV13',CONTINUITY_DIGEST) is not None
FIRST14=approved_package('VerificadoV14',FIRST14_DIGEST) is not None
EDITION14=FIRST14 or approved_package('VerificadoV14',PREV14_DIGEST) is not None
FIRST15=approved_package('VerificadoV15',FIRST15_DIGEST) is not None
PREV15=approved_package('VerificadoV15',PREV15_DIGEST) is not None
EDITION15=FIRST15 or PREV15 or approved_package('VerificadoV15',CPU_DIGEST) is not None
# Em uma primeira instalação, escolher o protocolo da distribuição.
# Não fabricar uma autorização. approved_relay() relê a prova do binário e da SL.
# A R15 mantém o protocolo de quadros 14, com aprovação separada por executável.
USE14=EDITION15 or EDITION14 or not any((EDITION2,EDITION3,EDITION4,EDITION5,EDITION6,
                           EDITION7,EDITION8,EDITION9,EDITION10,EDITION11,EDITION12,EDITION13))
if FIRST15:FILE,DIGEST=FIRST15_FILE,FIRST15_DIGEST
elif PREV15:FILE,DIGEST=PREV15_FILE,PREV15_DIGEST
elif EDITION15:FILE,DIGEST=CPU_FILE,CPU_DIGEST
elif FIRST14:FILE,DIGEST=FIRST14_FILE,FIRST14_DIGEST
elif EDITION14:FILE,DIGEST=PREV14_FILE,PREV14_DIGEST
elif USE14:FILE,DIGEST=CPU_FILE,CPU_DIGEST
elif EDITION13:FILE,DIGEST=CONTINUITY_FILE,CONTINUITY_DIGEST
elif EDITION12:FILE,DIGEST=STABLE_FILE,STABLE_DIGEST
elif EDITION11:FILE,DIGEST=EDITOR_FILE,EDITOR_DIGEST
elif EDITION10:FILE,DIGEST=CURVE_FILE,CURVE_DIGEST
elif EDITION9:FILE,DIGEST=RADIO9_FILE,RADIO9_DIGEST
elif EDITION8:FILE,DIGEST=RADIO8_FILE,RADIO8_DIGEST
elif EDITION7:FILE,DIGEST=RADIO7_FILE,RADIO7_DIGEST
elif EDITION6:FILE,DIGEST=RADIO_FILE,RADIO_DIGEST
elif EDITION5:FILE,DIGEST=ECHO_FILE,ECHO_DIGEST
elif EDITION4:FILE,DIGEST=MOTION_FILE,MOTION_DIGEST
elif EDITION3:FILE,DIGEST=SENSOR_FILE,SENSOR_DIGEST
elif EDITION2:FILE,DIGEST=UPDATE_FILE,UPDATE_DIGEST

def verified_editor():
    require(EDITOR_FILE.is_file() and EDITOR_FILE.resolve()==EDITOR_FILE and
            checksum(EDITOR_FILE,16_777_216)==EDITOR_DIGEST,
            'O pacote R11 não corresponde à versão verificada.')
    return EDITOR_FILE

def verified_curve():
    require(CURVE_FILE.is_file() and CURVE_FILE.resolve()==CURVE_FILE and
            checksum(CURVE_FILE,16_777_216)==CURVE_DIGEST,
            'O pacote R10 não corresponde à versão verificada.')
    return CURVE_FILE

def verified_radio9():
    require(RADIO9_FILE.is_file() and RADIO9_FILE.resolve()==RADIO9_FILE and
            checksum(RADIO9_FILE,16_777_216)==RADIO9_DIGEST,
            'O pacote R9 não corresponde à versão verificada.')
    return RADIO9_FILE

def verified_radio8():
    require(RADIO8_FILE.is_file() and RADIO8_FILE.resolve()==RADIO8_FILE and
            checksum(RADIO8_FILE,16_777_216)==RADIO8_DIGEST,
            'O pacote R8 não corresponde à versão verificada.')
    return RADIO8_FILE

def verified_radio7():
    require(RADIO7_FILE.is_file() and RADIO7_FILE.resolve()==RADIO7_FILE and
            checksum(RADIO7_FILE,16_777_216)==RADIO7_DIGEST,
            'O pacote R7 não corresponde à versão verificada.')
    return RADIO7_FILE

def verified_radio():
    require(RADIO_FILE.is_file() and RADIO_FILE.resolve()==RADIO_FILE and
            checksum(RADIO_FILE,16_777_216)==RADIO_DIGEST,
            'O pacote R6 não corresponde à versão verificada.')
    return RADIO_FILE

def verified_echo():
    require(ECHO_FILE.is_file() and ECHO_FILE.resolve()==ECHO_FILE and
            checksum(ECHO_FILE,16_777_216)==ECHO_DIGEST,
            'Pacote de confirmação do RGB não reconhecido.')
    return ECHO_FILE

def verified_motion():
    require(MOTION_FILE.is_file() and MOTION_FILE.resolve()==MOTION_FILE and
            checksum(MOTION_FILE,16_777_216)==MOTION_DIGEST,
            'Pacote de cadência da SL não reconhecido.')
    return MOTION_FILE

def verified_sensor():
    require(SENSOR_FILE.is_file() and SENSOR_FILE.resolve()==SENSOR_FILE and
            checksum(SENSOR_FILE,16_777_216)==SENSOR_DIGEST,
            'Pacote de leitura da CPU não reconhecido.')
    return SENSOR_FILE

def verified_update():
    require(UPDATE_FILE.is_file() and UPDATE_FILE.resolve()==UPDATE_FILE and
            checksum(UPDATE_FILE,16_777_216)==UPDATE_DIGEST,
            'Pacote de atualização não reconhecido.')
    return UPDATE_FILE

SERVICE='SLStudioNucleo'
PIPE=r'\\.\pipe\SLStudio.Nucleo.v1'
CHANNELS={'servico':0,'testar':1,'simular':2,'ativar':3,'voltar':3,'retomar':3,'placa':3}
PHASE=('Aguardando','Identificando a SL','Confirmando o giro máximo','Curva ativa',
       'Aguardando o sensor','Sinal do rádio perdido','Alerta térmico','Falha de confirmação',
       'Controle devolvido','Liberando o rádio','Sinal 4+2 detectado',
       'Conferindo a CPU','Passando o rádio ao Núcleo','Restaurando o L-Connect',
       'Pausa de segurança após interrupção')
ISSUE=(
    '',
    'Leitura da CPU ausente ou antiga.',
    'CPU fora da condição inicial de repouso.',
    'A CPU alcançou o limite térmico do teste.',
    'O Studio deixou de responder ao Núcleo.',
    'Os serviços originais não estavam prontos para a troca.',
    'O rádio continuou ocupado ao tentar assumir a SL.',
    'O tempo para transferir o rádio foi excedido.',
    'O rádio ou o vínculo da fan não foi reconhecido.',
    'O receptor indicou PWM externo. Confira o cabo 4+2.',
    'O rádio não respondeu a tempo.',
    'O retorno de PWM ou RPM ficou fora da faixa.',
    'O máximo inicial não foi confirmado.',
    'A redução do giro não foi confirmada.',
    'Faltou confirmar a volta ao máximo.',
    'Faltou confirmar o encerramento do rádio.',
    'A instalação do serviço não foi concluída.',
    'A prova local não pôde ser registrada.',
    'O supervisor interrompeu a sessão.',
    'A operação não pôde ser concluída.',
    'Confira o registro da UEFI, o dongle e o serviço do Núcleo.',
    'O dongle não confirmou o PWM do CPU_FAN. Confira a sincronização e o cabo.',
)
RESULT={
    1:'Curva comprovada. O L-Connect voltou. A ativação está disponível em Proteção.',
    2:'O L-Connect voltou. O Núcleo não concluiu a transição.',
    3:'Confira a refrigeração agora. A devolução ao L-Connect ficou incompleta.',
    4:'Núcleo ativo no Windows. Conectando o Artemis e o LCD.',
    5:'O L-Connect voltou ao controle e o serviço do Núcleo foi retirado.',
    6:'Não foi possível voltar ao L-Connect. O Núcleo reassumiu a curva.',
    7:'Partida não confirmada. Confira o sensor, os serviços e o vínculo da fan.',
    8:'O L-Connect voltou. Confira o registro remanescente do Núcleo antes de outra instalação.',
    9:'Os serviços do L-Connect voltaram. Confira a abertura automática do aplicativo no login.',
    10:'Núcleo parado e desativado. O Studio mantém disponíveis o LCD e as cores para o 4+2.',
    65:'O Núcleo exige confirmação do Windows.',
    66:'Outra ação do Núcleo está em andamento.',
    68:'A instalação ou a anotação do cabo mudou.',
    69:'O Studio não se conectou a tempo. Nenhum controle iniciado.',
}
LOSS=('', 'Sem envio de emergência ao dongle.', 'Falha ao enviar 100%. Confira a fan.',
      '100% enviado ao dongle. Giro sem confirmação.', '100% confirmado após reconectar.')
# Saída dos executáveis também pode conter um erro do Windows. Um código
# numérico de sucesso sozinho não comprova o controle do hardware.
def confirm_result(action,code):
    if code not in (1,4,5,10):return code
    try:
        if action=='testar' and code==1 and proven():return 1
        if action in ('ativar','retomar') and code==4 and proven() and service():return 4
        if action=='voltar' and code==5 and service() is None:return 5
        if action=='placa' and code==10 and parked() and board_ready():return 10
    except (OSError,ValueError,RuntimeError):pass
    return 7

PIXELS=120
FRAMES=8
REQUEST=16+PIXELS*FRAMES
REPLY=64+PIXELS
HEAD=struct.Struct('<4s4Bq9i12x')
LIB=C.WinDLL('kernel32',use_last_error=True)
SC=C.WinDLL('advapi32',use_last_error=True)

def _func(lib,name,result,*args):
    f=lib[name]
    f.restype=result
    f.argtypes=args
    return f

_server=_func(LIB,'GetNamedPipeServerProcessId',W.BOOL,P,PTR(D))
_pid=_func(LIB,'GetProcessId',D,P)
_manager=_func(SC,'OpenSCManagerW',P,W.LPCWSTR,W.LPCWSTR,D)
_open=_func(SC,'OpenServiceW',P,P,W.LPCWSTR,D)
_info=_func(SC,'QueryServiceStatusEx',W.BOOL,P,D,P,D,PTR(D))
_close=_func(SC,'CloseServiceHandle',W.BOOL,P)

def service():
    """PID só do serviço registrado. Zero indica parado e None indica ausente."""
    mgr=checked(_manager(None,None,1))
    try:
        h=_open(mgr,SERVICE,4)
        if not h and C.get_last_error()==1060:return None
        checked(h)
        try:
            status=(D*9)()
            size=D()
            checked(_info(h,0,status,C.sizeof(status),C.byref(size)))
            require(status[0]==16,'O tipo do serviço do Núcleo mudou.')
            return int(status[7]) if status[1]==4 else 0
        finally:_close(h)
    finally:_close(mgr)

def originals():
    from slguard.windows import service_state
    try:return all(service_state(n)=='parado' for n in ('LConnectServiceWatcher','LConnectService'))
    except (OSError,ValueError,RuntimeError):return False

def parked():
    from slguard.windows import service_state
    from slguard.handover import start_type
    try:return service_state(SERVICE)=='parado' and start_type(SERVICE)=='desativado'
    except (OSError,ValueError,RuntimeError):return False

def board_ready():
    from slguard.local import REGISTER
    from slguard.board import read_report
    return read_report(REGISTER).checked

def verified():
    require(FILE.is_file() and FILE.resolve()==FILE and
            checksum(FILE,16_777_216)==DIGEST,
            'O componente do Núcleo mudou. Reinstale a cópia verificada.')
    return FILE

def approved_relay():
    if DIGEST in (CPU_DIGEST,FIRST15_DIGEST,PREV15_DIGEST):return approved_package('VerificadoV15',DIGEST)
    if USE14:return approved_package('VerificadoV14',DIGEST)
    if EDITION13:return approved_package('VerificadoV13',DIGEST)
    if EDITION12:return approved_package('VerificadoV12',DIGEST)
    if EDITION11:return approved_package('VerificadoV11',DIGEST)
    return approved_package('VerificadoV10' if EDITION10 else 'VerificadoV9' if EDITION9 else 'VerificadoV8' if EDITION8 else 'VerificadoV7' if EDITION7 else 'VerificadoV6' if EDITION6 else 'VerificadoV5' if EDITION5 else 'VerificadoV4' if EDITION4 else 'VerificadoV3' if EDITION3 else 'VerificadoV2' if EDITION2 else 'Verificado',DIGEST)

def proven(relay=None):
    value=approved_relay()
    return value is not None and (relay is None or value is relay)

RGB_STOPS=('', 'Sem confirmação da cena no prazo', 'Efeito desconhecido persistente',
           'A cena já presente mudou durante a confirmação', 'Resposta de cena atrasada',
           'Lote USB excedeu o prazo', 'Falha ao transmitir o lote RGB',
           'Falha ao sincronizar o relógio do transmissor', 'Tempo do lote inválido')
LIGHT=struct.Struct('<4B7i3q6i')

FEEDBACK=struct.Struct('<14i2q')

@dataclass(frozen=True,slots=True)
class Feedback:
    zero:int
    one:int
    retired:int
    recoveries:int
    low:int
    high:int
    longest:int
    gated:int
    no_input:int
    busy:int
    changes:int
    batches:int
    echoes:int
    attempts:int
    first:int
    last:int

    @classmethod
    def from_bytes(cls,data):
        fields=FEEDBACK.unpack_from(data,REPLY+LIGHT.size)
        v=cls(*fields)
        require(min(fields)>=0 and v.changes<=v.batches*FRAMES and v.echoes<=v.batches
                and v.first<=v.last and (not v.batches or v.first>0) and v.attempts<=12,
                'Contadores de resposta da SL inválidos.')
        return v

    def summary(self):
        return dict(padrao_zero=self.zero,padrao_um=self.one,substituidos=self.retired,
                retomadas_durante_envio=self.recoveries,desconhecidos_baixos=self.low,
                desconhecidos_altos=self.high,maior_intervalo_ate_eco_inclui_repouso_ms=self.longest,
                ciclos_reservados=self.gated,sem_lote_novo=self.no_input,limite_de_pendentes=self.busy,
                mudancas=self.changes,lotes=self.batches,lotes_com_eco=self.echoes,sem_eco=self.attempts,
                primeiro_ms=self.first,ultimo_ms=self.last)

@dataclass(frozen=True,slots=True)
class Motion:
    reason:int
    active:int
    waiting:int
    pending:int
    reordered:int
    unexpected:int
    resyncs:int
    max_write:int
    max_age:int
    pauses:int
    batches:int
    first:int
    last:int
    next_at:int
    run:int
    changes:int
    worst16:int
    max_gap:int
    echoes:int
    skipped:int

    @property
    def message(self):return RGB_STOPS[self.reason]

    def validate(self):
        require(0<=self.reason<len(RGB_STOPS) and self.active in (0,1) and self.waiting in (0,1)
                and 0<=self.pending<=6 and 0<=self.first<=self.last and self.next_at>=0
                and min(self.reordered,self.unexpected,self.resyncs,self.max_write,self.max_age,
                        self.pauses,self.run,self.worst16,self.max_gap,self.skipped)>=0
                and 0<=self.changes<=self.batches*FRAMES and 0<=self.echoes<=self.batches
                and (not self.active or self.run and self.batches)
                and (not self.batches or self.first and self.run),
                'Contadores de iluminação inválidos.')
        return self

WATCH=struct.Struct('<qq12i')
RECHECK=('','Partida','PWM sem confirmação','Giro abaixo do esperado','Giro fora da faixa')

@dataclass(frozen=True,slots=True)
class Watch:
    when:int
    stamp:int
    hundredths:int
    checks:int
    passes:int
    fallback:int
    reopened:int
    gaps:int
    faults:int
    returns:int
    pending:int
    last:int
    stable:int
    need:int

    @property
    def cpu(self):
        if self.stamp and 0<=tick_ms()-self.stamp<=1200:return self.hundredths/100
        return None

    @classmethod
    def read(cls,buf):
        w=cls(*WATCH.unpack(buf))
        require(w.when>=0 and ((w.stamp==0 and w.hundredths==0) or
                (0<w.stamp<=w.when<=w.stamp+1200 and 500<=w.hundredths<=11500))
                and min(w.checks,w.passes,w.fallback,w.reopened,w.gaps,w.faults,w.returns)>=0
                and 0<=w.pending<len(RECHECK) and 0<=w.last<len(RECHECK)
                and 0<=w.stable<=60000 and 0<=w.need<=60000,
                'Confirmação independente da CPU inválida.')
        return w

    def summary(self):
        return dict(temperatura_cpu_c=self.cpu,medida_ms=self.stamp,consulta_ms=self.when,
            comparacoes_iniciadas=self.checks,comparacoes_aprovadas=self.passes,
            leituras_alternativas=self.fallback,reaberturas=self.reopened,
            lacunas_reais=self.gaps,falhas_confirmacao=self.faults,recuperacoes=self.returns,
            revalidando=RECHECK[self.pending],ultima_falha=RECHECK[self.last],
            estavel_ms=self.stable,prazo_estavel_ms=self.need)

@dataclass(frozen=True,slots=True)
class Report:
    phase:int
    flags:int
    mode:int
    result:int
    when:int
    temp:int
    rpm:int
    pwm:int
    pct:int
    scenes:int
    frames:int
    delay:int
    updates:int
    colors:int
    pixels:bytes
    first_curve:int=0
    before_studio:bool=False
    wake:int=0
    cause:int=0
    loss:int=0
    header:int=0
    submitted:int|None=None
    recovered:int=0
    gap:int=0
    pairs:int=0
    pair_error:int=0
    motion:Motion|None=None
    feedback:Feedback|None=None
    rx:Radio|None=None
    aim:int=0
    guard:int=0
    cpu_low:int=0
    cpu_high:int=0
    points:tuple=()
    cooling_stage:int=0
    cool_tenths:int=0
    curve_fallback:bool=False
    watch:Watch|None=None
    trip:int=80
    @property
    def requested(self):
        return max(102,self.header,(self.guard*255+50)//100)
    @property
    def confirmed_relay(self):
        duty=self.requested
        return (self.relay and self.header>0 and (not self.aim or self.aim==duty)
                and self.pct==(100*duty+127)//255 and abs(self.pwm-duty)<=6)
    @property
    def focused(self):return bool(self.flags&64)
    @property
    def relay(self):return bool(self.flags&32)
    @property
    def minimum(self):return 40 if self.relay else 60
    @property
    def age(self):return (tick_ms()-self.when)/1000 if self.when else 999.
    @property
    def ready(self):
        return bool(self.phase==3 and 0<=self.age<=1.2 and (600 if self.relay else 750)<=self.rpm<=2250 and
                    500<=self.temp<8000 and self.minimum<=self.pct<=100 and not self.result and
                    (not self.relay or 0<self.header<=255))
    @property
    def full(self):return bool(self.flags&1)
    @property
    def paused(self):return bool(self.flags&2)
    @property
    def still(self):return bool(self.flags&8)
    @property
    def retained(self):return bool(self.flags&16)

def unpack(data,mode,*,extended=False,sensor=False,motion=False,feedback=False,rx=False,detail=False,pages=False,pulse=False,curve=False,editable=False,watch=False,thermal=False):
    extra=()
    require(type(thermal) is bool and (not thermal or watch),'Canal térmico incorreto.')
    signature=b'SLRE' if thermal else b'SLRC' if watch else b'SLRB'
    if watch:
        require(editable and len(data)>=REPLY+32+WATCH.size and data[:4]==signature,
                'Retorno da supervisão incompleto.')
        proof=Watch.read(data[-WATCH.size:])
        data=data[:-WATCH.size]
    if editable:
        from .fan_curve import decode
        require(curve and data[:4]==signature and len(data)>=REPLY+32 and
                data[-4]<=3 and data[-3]<=30 and data[-2] in (0,1) and
                (not data[-1] or thermal and 55<=data[-1]<=80),
                'Retorno da curva editável inválido.')
        extra=(decode(bytes(data[-28:-4])),data[-4],data[-3],bool(data[-2]))
        if watch:extra+=proof,
        if thermal:extra+=int(data[-1]),
        data=data[:-28]
    expected=b'SLRA' if curve else b'SLR9' if pulse else b'SLR8' if pages else b'SLR7' if detail else b'SLR6' if rx else b'SLR5' if feedback else b'SLR4' if motion else b'SLR3' if sensor else b'SLR2' if extended else b'SLR1'
    require(type(extended) is bool and type(sensor) is bool and (not sensor or extended) and
            type(motion) is bool and (not motion or sensor) and
            type(detail) is bool and (not detail or rx) and
            type(pages) is bool and (not pages or detail) and
            type(pulse) is bool and (not pulse or pages) and
            type(curve) is bool and (not curve or pulse) and
            type(rx) is bool and (not rx or feedback) and type(feedback) is bool and (not feedback or motion) and
            len(data)==REPLY+(LIGHT.size if motion else 0)+(FEEDBACK.size if feedback else 0)+(WIRE.size if rx else 0)+(DETAIL.size if detail else 0)+(PAGES.size if pages else 0)+(PULSE.size if pulse else 0)+(4 if curve else 0)
            and data[:4]==(signature if editable else expected) and data[6]==mode,
            'Versão inesperada do Núcleo.')
    light=Motion(*LIGHT.unpack_from(data,REPLY)).validate() if motion else None
    first,before,wake,loss,cause=struct.unpack_from('<qBBBB',data,52)
    require(first>=0 and before in (0,1) and (not before or first>0) and wake in (0,1,2)
            and (not loss or (mode==0 and first>0 and loss<len(LOSS)))
            and cause<len(ISSUE) and (not cause or mode in (1,3)),
            'Marcos de partida do Núcleo inválidos.')
    values=HEAD.unpack_from(data)[1:-1]
    warming=bool(sensor and mode==1 and data[4]==11)
    r=Report(*values,0 if warming else data[48],data[64:REPLY] if data[5]&4 else b'',first,bool(before),wake,cause,
             loss,0 if warming else data[49],data[50] if extended else None,data[51]&15,data[51]>>4,
             data[48] if warming else 0,data[49] if warming else 0,light,Feedback.from_bytes(data) if feedback else None,
             Radio.from_bytes(data,REPLY+LIGHT.size+FEEDBACK.size,detail,pages,pulse) if rx else None,
             *(data[-4:] if curve else ()),*extra)
    if curve:
        require((not r.guard or r.relay and 40<=r.guard<=100) and
                (not r.aim or 102<=r.aim<=255) and r.cpu_low<128 and
                (not r.relay or r.phase!=3 or
                  (40<=r.guard<=(100 if editable else 99) and r.aim>=r.requested and r.pct==(100*r.aim+127)//255)),
                'Retorno da curva progressiva inválido.')
    require(r.phase<len(PHASE) and r.flags<(256 if thermal and mode==1 else 128 if sensor else 64) and r.result<=10 and (r.result!=10 or mode==3) and
             (r.gap<=(13 if sensor else 11) if extended else data[50:52]==b'\0\0') and (not r.header or r.relay) and
             (not warming or r.pairs<=3 and r.pair_error<=250 and not (r.pct or r.pwm or r.rpm or r.pixels)) and
            not (cause and r.result in (1,4,5,10)) and
            (not r.retained or (r.still and r.delay==0)) and
            (not r.still or (r.phase==3 and r.pixels and not r.paused and
                             (r.retained or (r.scenes and r.frames<=1+(r.scenes-1)*FRAMES)))) and
            0<=r.temp<=11500 and 0<=r.rpm<=4095 and 0<=r.pwm<=255 and
            (r.pct==0 or r.minimum<=r.pct<=100) and 0<=r.colors<=40 and
            0<=r.scenes<=r.frames<=r.scenes*FRAMES and r.delay>=0 and r.updates>=0
            and (not r.pixels or max(r.pixels)<=64),'Resposta inválida do Núcleo.')
    return r

def pack(data=b'',*,done=False,lcd=0,responses=0,resume=False):
    require(type(resume) is bool and not (resume and (data or done)),'Retomada incompatível com o pedido.')
    require(type(done) is bool and type(lcd) is int and type(responses) is int and
            0<=lcd<=2147483647 and 0<=responses<=2147483647,'Contadores USB inválidos.')
    require(type(data) is bytes and len(data) in (0,PIXELS,PIXELS*FRAMES) and
            (not data or (max(data)<=64 and not done)),'O Núcleo aceita só cores da SL já calibradas.')
    return (struct.pack('<4sBBBxii',b'SLI1',len(data)//PIXELS,int(done),int(resume),lcd,responses)+data).ljust(REQUEST,b'\0')

def _wait(obj,err):
    if err==997 and win.WaitForSingleObject(obj.event,480)!=0:
        obj.cancel()
        obj.GetOverlappedResult(True)
        raise TimeoutError('O Núcleo não respondeu a tempo.')
    n,err=obj.GetOverlappedResult(True)
    if err:raise C.WinError(err)
    return n

def service_channel(*,editor=False):
    """Abrir apenas o canal fixo do serviço, com os três direitos concedidos ao usuário interativo."""
    class Name(C.Structure):
        _fields_=[('size',W.USHORT),('total',W.USHORT),('path',W.LPWSTR)]
    class Quality(C.Structure):
        _fields_=[('length',D),('level',D),('dynamic',C.c_ubyte),('effective',C.c_ubyte)]
    class Object(C.Structure):
        _fields_=[('length',D),('parent',P),('name',PTR(Name)),('flags',D),('security',P),('quality',PTR(Quality))]
    class Result(C.Structure):
        _fields_=[('status',P),('info',C.c_size_t)]
    path=C.create_unicode_buffer('\\??\\pipe\\SLStudio.Curva.v1' if editor else '\\??\\pipe\\SLStudio.Nucleo.v1')
    value=Name(C.sizeof(path)-2,C.sizeof(path),C.cast(path,W.LPWSTR))
    qos=Quality(C.sizeof(Quality),1,0,1)  # SecurityIdentification
    obj=Object(C.sizeof(Object),None,C.pointer(value),0x40,None,C.pointer(qos))
    system=C.WinDLL('ntdll',use_last_error=True)
    open_file=_func(system,'NtOpenFile',W.LONG,PTR(P),D,PTR(Object),PTR(Result),D,D)
    status=Result()
    handle=P()
    code=open_file(C.byref(handle),0x100003,C.byref(obj),C.byref(status),0,0)
    if code<0:
        convert=_func(system,'RtlNtStatusToDosError',D,W.LONG)
        raise C.WinError(convert(code))
    return checked(handle.value)

class Pipe:
    def __init__(self,pid,mode,token='',*,extended=None,sensor=None,motion=None,feedback=None,rx=None,detail=None,pages=None,pulse=None,curve=None,editable=None):
        self.handle=None
        self.mode=CHANNELS[mode]
        modern=USE14 or EDITION13 or EDITION12 or EDITION11 or EDITION10
        self.rx=((modern or EDITION9 or EDITION8 or EDITION7 or EDITION6) and feedback is None and motion is None and sensor is None and extended is None) if rx is None else rx
        self.detail=((modern or EDITION9 or EDITION8 or EDITION7) and self.rx and rx is None) if detail is None else detail
        self.pages=((modern or EDITION9 or EDITION8) and self.detail and detail is None) if pages is None else pages
        self.pulse=((modern or EDITION9) and self.pages and pages is None) if pulse is None else pulse
        self.curve=(modern and self.pulse and pulse is None) if curve is None else curve
        self.editable=((USE14 or EDITION13 or EDITION12 or EDITION11) and self.curve and curve is None) if editable is None else editable
        self.watch=bool((USE14 or EDITION13 or EDITION12) and self.editable and editable is None)
        self.thermal=bool(USE14 and self.watch)
        require(type(self.editable) is bool and (not self.editable or self.curve),'Modo de edição inválido.')
        self.feedback=((EDITION5 or self.rx) and motion is None and sensor is None and extended is None) if feedback is None else feedback
        self.motion=((EDITION4 or self.feedback) and sensor is None and extended is None) if motion is None else motion
        self.sensor=(EDITION3 or self.motion) if sensor is None and extended is None else False if sensor is None else sensor
        self.extended=(EDITION2 or self.sensor) if extended is None else extended
        require(type(self.detail) is bool and (not self.detail or self.rx),'Modo de transporte inválido.')
        require(type(self.pages) is bool and (not self.pages or self.detail),'Modo de página inválido.')
        require(type(self.pulse) is bool and (not self.pulse or self.pages),'Modo de pulso inválido.')
        require(type(self.curve) is bool and (not self.curve or self.pulse),'Modo da curva inválido.')
        require(type(self.rx) is bool and (not self.rx or self.feedback) and
                type(self.extended) is bool and type(self.sensor) is bool and
                type(self.feedback) is bool and (not self.feedback or self.motion) and
                type(self.motion) is bool and (not self.motion or self.sensor) and
                (not self.sensor or self.extended),'Modo de telemetria inválido.')
        self.pid=pid
        self.name=PIPE
        if mode!='servico':
            require(uuid.UUID(token).hex==token,'Sessão inválida.')
            self.name+='.'+token
        else:require(not token,'Canal de serviço inválido.')
        require(type(pid) is int and pid>0,'Núcleo indisponível.')
    def open(self,*,seconds=5,stopped=None):
        end=time.monotonic()+seconds
        while True:
            if stopped and stopped():raise InterruptedError('Conexão cancelada.')
            try:
                # Acesso aos dados sem o direito de criar outra instância do canal.
                # O servidor não pode representar o cliente.
                self.handle=(service_channel() if self.mode==0 else
                             win.CreateFile(self.name,0x100003,0,0,3,0x40110000,0))
                break
            except OSError as exc:
                if exc.winerror not in (2,231) or time.monotonic()>=end:raise
                time.sleep(.075)
        try:
            pid=D()
            checked(_server(self.handle,C.byref(pid)))
            require(pid.value==self.pid and (self.mode!=0 or service()==self.pid),
                    'O processo que respondeu não é o Núcleo esperado.')
        except BaseException:
            self.close()
            raise
        return self
    def exchange(self,data=b'',**kw):
        raw=pack(data,**kw)
        if self.extended:raw=raw[:7]+(b'\x0e' if self.thermal else b'\x0c' if self.watch else b'\x0b' if self.editable else b'\x0a' if self.curve else b'\x09' if self.pulse else b'\x08' if self.pages else b'\x07' if self.detail else b'\x06' if self.rx else b'\x05' if self.feedback else b'\x04' if self.motion else b'\x03' if self.sensor else b'\x02')+raw[8:]
        item,err=win.WriteFile(self.handle,raw,True)
        require(_wait(item,err)==REQUEST,'Pedido incompleto.')
        size=REPLY+(LIGHT.size if self.motion else 0)+(FEEDBACK.size if self.feedback else 0)+(WIRE.size if self.rx else 0)+(DETAIL.size if self.detail else 0)+(PAGES.size if self.pages else 0)+(PULSE.size if self.pulse else 0)+(4 if self.curve else 0)
        if self.editable:size+=28
        if self.watch:size+=WATCH.size
        item,err=win.ReadFile(self.handle,size,True)
        require(_wait(item,err)==size,'Resposta incompleta.')
        return unpack(item.getbuffer(),self.mode,extended=self.extended,sensor=self.sensor,motion=self.motion,feedback=self.feedback,rx=self.rx,detail=self.detail,pages=self.pages,pulse=self.pulse,curve=self.curve,editable=self.editable,watch=self.watch,thermal=self.thermal)
    def close(self):
        if self.handle is not None:
            win.CloseHandle(self.handle)
            self.handle=None

class Action:
    """Uma elevação por ação iniciada pelo usuário. Jamais chamada pelo logon."""
    process=None
    def start(self,action,*,relay=False):
        require(action in ('testar','ativar','voltar','retomar','placa','atualizar','independente','vincular-sl'),'Ação inválida.')
        require(type(relay) is bool and (not relay or action in ('testar','ativar','independente','vincular-sl')),'Repasse inválido.')
        if action=='ativar':require(proven(relay),'O modo de giro mudou. Teste o modo atual antes de ativar.')
        if action=='placa':require(board_ready() and proven(),'Confira o registro do 4+2 e a versão do Núcleo.')
        if action in ('ativar','retomar'):require(proven(),'Conclua antes a prova da curva.')
        if action in ('independente','vincular-sl',):
            from .first_setup import available
            available()
            app=cpu_binary()
        elif action=='atualizar':
            from .upgrade_cpu import previous
            previous()
            app=cpu_binary()
        else:app=verified()
        token=uuid.uuid4().hex
        s=ShellInfo()
        s.size=C.sizeof(s)
        s.mask=0x40|0x100|0x400
        s.verb='runas'
        s.file=str(app)
        suffix='-pwm' if relay else ''
        s.args=f'--{action}{suffix} {token} {os.getpid()}'
        s.dir=str(app.parent)
        s.show=0
        checked(_func(C.WinDLL('shell32',use_last_error=True),'ShellExecuteExW',
                      W.BOOL,PTR(ShellInfo))(C.byref(s)))
        self.process=checked(s.process)
        process_id=int(checked(_pid(s.process)))
        if action in ('atualizar','independente','vincular-sl'):
            # O instalador usa o canal privado do piloto, sem assumir o canal do serviço.
            pipe=Pipe(process_id,'testar',token,extended=True,sensor=True,motion=True,feedback=True,
                      rx=True,detail=True,pages=True,pulse=True,curve=True,editable=True)
            pipe.watch=pipe.thermal=True
            return pipe
        return Pipe(process_id,action,token)
    def result(self,wait=0):
        if not self.process or win.WaitForSingleObject(self.process,wait):return None
        return win.GetExitCodeProcess(self.process)
    def close(self):
        if self.process:
            win.CloseHandle(self.process)
            self.process=None
