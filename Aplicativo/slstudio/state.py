from __future__ import annotations
from dataclasses import dataclass,asdict,replace
from pathlib import Path
import threading,time,os
from slguard.windows import service_state, present_devices
from slguard import telemetry
from slguard.local import REGISTER
from . import arquivo as ar
from slguard.board import read_report
from slguard.xpert import Xpert,inspect as inspect_xpert
from contextlib import closing
from .service import old,levels,PeriodicFan,LightingOnlyFan
from .readers import Loopback
from .radeon import Demand
from . import feedback as drive
from . import history
from .sync import ORIGINS,PROFILES,RESTORE
from .color import Tune
from .media import Screen,Values,LocalCounters
PATH=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'preferencias.json'

@dataclass(frozen=True)
class Preferences:
    tune:Tune=Tune()
    scene:Screen=Screen()
    mode:int=0
    source:int=0
    black:int=0
    keep:bool=False
    lcd_light:int=0
    def __post_init__(self):
        if any(type(x)!=int or x not in range(len(options)) for x,options in ((self.mode,PROFILES),(self.source,ORIGINS),(self.black,RESTORE))):
            raise ValueError('Opção inválida.')
        if type(self.keep) is not bool:raise ValueError('Confirme a preferência de arquivo.')
        if type(self.lcd_light) is not int or self.lcd_light not in (0,25,50,75,100):
            raise ValueError('Brilho da tela fora dos níveis disponíveis.')
    def save(self,path=PATH):
        doc=asdict(self)
        if not self.keep:doc['scene']['file']=''
        if path.name==ar.PREF:self._archive(path).write(ar.PREF,doc,self.decode)
        else:ar.durable(path,ar.pack(doc))
    @staticmethod
    def _archive(path):
        return ar.Archive(ar.LIB if path==PATH else path.parent)
    @classmethod
    def load(cls,path=PATH):
        if path.name!=ar.PREF:
            return cls.decode(ar.parse(ar.read(path,16384))) if path.exists() else cls()
        store=cls._archive(path)
        reading=store.load(ar.PREF,cls.decode,lambda _:cls())
        if reading.recovered and reading.fresh and not reading.readonly:
            try:store.write(ar.PREF,asdict(reading.result),cls.decode,expected=reading.current)
            except (OSError,ValueError):store.note(ar.PREF,'Preferências em memória. Arquivo preservado.')
        return reading.result
    @classmethod
    def decode(cls,doc):
        if 'version' in doc:raise ar.Future('Esta edição não reconhece o formato das preferências.')
        doc=doc.copy()
        t=Tune(**doc.pop('tune'))
        screen=Screen(**doc.pop('scene'))
        if not doc.get('keep') or not isinstance(screen.file,str):screen=replace(screen,file='')
        return cls(tune=t,scene=screen,**doc)

@dataclass(frozen=True)
class State:
    devices:tuple=(0,0,0)
    services:bool|None=None
    board:str='consultando'
    vals:Values=Values()
    updated:float=0.
    lock:bool=False
    brightness:tuple|None=None
    xpert:Xpert|None=None
    warning:str=''
    feedback:drive.Feedback|None=None
    light_index:int|str|None=None

    @property
    def board_only(self):
        return self.board=='4+2 validado' and self.devices[:2]==(0,0)

def service_status(states=None):
    if states is None:states=tuple(service_state(name) for name in telemetry.SERVICES)
    if all(v=='ativo' for v in states):return True
    if all(v in ('parado','ausente') for v in states):return False
    return None

def ambilight_locked():
    root=Path(os.environ.get('PROGRAMDATA','C:/ProgramData'))/'Artemis'/'workshop'/'409-ambilight'
    return any(root.glob('*/Artemis.Plugins.LayerBrushes.Ambilight.AmbilightLayerBrushProvider.lock'))

class ResourceReader(PeriodicFan):
    """Compartilha a leitura já feita para a CPU. Sem consulta adicional ao hardware."""
    gpu=(None,None)
    last_group=None
    def status(self):
        self.last_group=super().status()
        return self.last_group
    def sensors(self):
        self.recent=None
        self.gpu=(None,None)
        data=super().sensors()
        if self.recent is False:
            data['cpu']=data['cpu_fan']=data['cha']=None
        return dict(data,recent=self.recent,gpu_temp=self.gpu[0],gpu_load=self.gpu[1])
    def request(self,params,data=None):
        value=super().request(params,data)
        if params.get('action')=='SystemResource':
            self.recent=drive.current_resources(value.get('LastTime'))
            if not self.recent:return value
            temp=value.get('GPUTemperature')
            load=value.get('GPULoad')
            self.gpu=(temp if type(temp) in (float,int) and 1<=temp<=120 else None,
                      load if type(load) in (float,int) and 0<=load<=100 else None)
        return value

class Observe:
    def __init__(self,out,*,start=True,record=False,local_temp=None):
        self.history=history.History(history.PATH if start and record else None)
        self.local_temp=local_temp
        self.out=out
        self.last=State()
        self.gpu=Demand()
        self.background=False
        self.stop=threading.Event()
        if start:
            threading.Thread(target=self.worker,name='SL · dados locais',daemon=True).start()
    def worker(self):
        with closing(self.gpu),closing(Loopback()) as reads:self.observe(reads)
    def observe(self,reads):
        counters=LocalCounters()
        response=drive.Response()
        fan=None
        next_profile=0.
        profile=None
        while not self.stop.is_set():
            try:
                cpu,ram=counters.read()
                val=Values(cpu,ram)
                brightness=None
                reading=None
                light_index=None
                board='4+2 validado' if read_report(REGISTER).checked else ('4+2 pendente' if REGISTER.exists() else '2 fios')
                link=telemetry.snapshot(present_devices,service_state)
                started=time.monotonic()
                warning=''
                # Sem o par de interfaces, o serviço pode devolver dados da
                # última conexão. Nunca atribuí-los à rotação pelo CPU_FAN.
                if (link.ready and
                        not (self.out.busy() and self.out.mode in (1,2))):
                    try:
                        if fan is None:
                            fan=ResourceReader()
                            fan.reads=reads
                        state=fan.sensors()
                        rpm,t=state['rpm'],state.get('cpu')
                        expected=board!='2 fios'
                        row=dict(wire=state.get('pwm'),fg=state.get('fg'),rpm=rpm,mb=state.get('mb'))
                        try:br=levels(old.actions(fan))
                        except Exception:br=None
                        link=telemetry.snapshot(present_devices,service_state)
                        if not link.ready or not 0<=time.monotonic()-started<telemetry.MAX_READ:
                            fan=None
                            warning='Consulta ao L-Connect interrompida. Confira o dongle e o giro da fan.'
                        else:
                            warning=telemetry.advice(row,expected)
                            if not telemetry.matches(row,expected):
                                board='Verificar cabo'
                            else:
                                if type(rpm)==int and 0<=rpm<3000:val=replace(val,rpm=rpm)
                                if drive.valid_temp(t):val=replace(val,temp=t)
                                if not expected and val.rpm:
                                    reading=drive.reading(state,fan.last_group)
                                    # O aviso genérico do cabo original só cede quando há
                                    # retorno do CPU_FAN, PWM válido e dados recentes.
                                    if reading is not None and reading.relay:warning=''
                                    # O mesmo pacote contém o efeito. Não fazer outra
                                    # consulta de rotação só para saber se a luz mudou.
                                    if not warning and type(state.get('mb')) is bool and type(fan.last_group) is dict:
                                        try:
                                            LightingOnlyFan.validate_group(fan.last_group)
                                            light_index=fan.last_group['effect_index']
                                        except (ValueError,RuntimeError,KeyError,TypeError,IndexError,OSError):
                                            warning='A ligação ou a sincronização da luz mudou. Confira o L-Connect.'
                                val=replace(val,gpu_temp=state.get('gpu_temp'),gpu_load=state.get('gpu_load'))
                                brightness=br
                    except Exception:
                        fan=None
                        link=telemetry.snapshot(present_devices,service_state)
                        warning='O L-Connect não confirmou o giro. Confira a SL e o dongle.'
                else:fan=None
                if board in ('4+2 validado','4+2 pendente'):
                    if profile is None or time.monotonic()>=next_profile:
                        profile=inspect_xpert()
                        next_profile=time.monotonic()+5.
                else:profile=None
                services=service_status(link.services)
                direct=services is False and (board=='4+2 validado' or
                         (self.out.mode==2 and self.out.busy() and self.out.state.thermal))
                if direct or self.gpu.reader is not None:
                    edge,usage=self.gpu.sample(direct)
                    if direct:
                        vram,hot,watts=getattr(self.gpu,'details',(None,None,None))
                        val=replace(val,gpu_temp=edge,gpu_load=usage,vram=vram,hot=hot,watts=watts)
                self.last=State(link.interfaces,services,board,val,started,ambilight_locked(),
                                brightness,profile,warning,response.update(reading,started),light_index)
            except Exception:
                self.gpu.close()
                response.reset()
                fan=None
                self.last=State(board='indisponível')
            self.remember()
            # A validade continua sendo de 3 s. Usar o tempo desde o início
            # da leitura, para não somar a latência do serviço ao repouso.
            slow=(self.background and not response.count and not self.last.warning
                  and self.last.board=='2 fios' and self.last.light_index is not None
                  and reading is not None and not reading.cpu_missing and not reading.sync_unknown)
            self.stop.wait(max(.25,2.4-(time.monotonic()-self.last.updated)) if slow else 1.55)
    def remember(self):
        # A telemetria já foi publicada. Uma falha de arquivo não modifica
        # os dados em uso, o intervalo de leitura, o LCD ou a saída de luz.
        if not self.history.enabled or self.stop.is_set():return
        try:
            s=self.last
            temp=self.local_temp() if self.local_temp and s.board=='4+2 validado' and s.services is False else None
            now=time.monotonic()
            self.history.add(history.capture(s,self.out,now,time.time_ns()//1000000,temp),now)
        except Exception:
            self.history.error='Histórico incompleto. O controle da fan não foi alterado.'
    def values(self):
        s=self.last
        v=s.vals if 0<=time.monotonic()-s.updated<telemetry.MAX_READ else Values()
        power=self.out.state
        if self.out.mode!=0 and self.out.busy():
            if 0<=time.monotonic()-power.stamp<=1.25:
                return replace(v,rpm=power.rpm,temp=power.temp)
            return replace(v,rpm=None,temp=None)
        return v
    def close(self):
        self.stop.set()
        self.history.close()
