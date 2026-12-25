"""Leitura do perfil salvo do CPU_FAN. Não controla o serviço nem consulta portas da placa."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import os
import re
import xml.etree.ElementTree as ET

from .policy import POINTS,duty_byte

SERVICE = 'AsusFanControlService'
MODEL = 'ROG STRIX B550-I GAMING'
LIMIT = 100_000


@dataclass(frozen=True)
class Calibration:
    """Arquivo do Fan Tuning, distinto da curva salva e da medição atual."""
    status: str = 'indisponível'
    values: tuple[int,...] = ()
    pwm: tuple[int,...] = ()
    modified: str = ''

    @property
    def summary(self):
        if self.status=='plana':
            return f'Fan Xpert  ·  {self.values[0]} RPM em todos os 11 pontos'
        if self.status=='variável':
            return f'Fan Xpert  ·  calibração de {min(self.values)} a {max(self.values)} RPM'
        if self.status=='sem leitura':return 'Fan Xpert  ·  tabela de RPM zerada'
        if self.status=='pendente':return 'Fan Xpert  ·  nova calibração pendente'
        return 'Fan Xpert  ·  calibração indisponível'

    @property
    def advice(self):
        if self.status=='plana':
            return ('A ASUS gravou a mesma rotação em todos os pontos. Isso pode deixar o gráfico '
                    'sem curva mesmo com RPM no rodapé. Essa tabela não representa a leitura atual.')
        if self.status=='variável':
            return 'A tabela salva tem rotações diferentes. O arquivo por si só não confirma qual curva está em uso.'
        if self.status=='pendente':
            return 'O Fan Xpert indica calibração incompleta ou troca de fan. Os pontos anteriores podem estar desatualizados.'
        if self.status=='sem leitura':
            return 'A calibração gravou apenas zeros. Confira a leitura atual de CPU Fan no rodapé do AI Suite.'
        return 'Não foi possível validar a tabela de calibração da ASUS. Confira a leitura no rodapé do AI Suite.'


def parse_calibration(source,modified=''):
    if not 0<len(source)<=LIMIT or b'\x00' in source or b'<!' in source:
        raise ValueError('Tabela fora do formato esperado.')
    doc=ET.fromstring(source.decode('utf-8-sig'))
    cpu=doc.findall("./fan[@key='0']")
    if (doc.tag!='root' or len(cpu)!=1 or len(cpu[0].findall('name'))!=1
            or cpu[0].findtext('name')!='CPU Fan'):
        raise ValueError('CPU Fan ausente ou ambígua.')
    tuned=_number(doc,'hastune',1)
    changed=_number(doc,'haschangefan',1)
    def row(name):
        tables=cpu[0].findall(name)
        if len(tables)!=1 or len(tables[0])!=11:raise ValueError('Tabela incompleta.')
        values=[]
        for i in range(11):
            entry=tables[0].findall('rpm_'+str(i))
            if len(entry)!=1 or not re.fullmatch(r'[0-9]{1,5}',entry[0].text or ''):
                raise ValueError('Rotação inválida.')
            rpm=int(entry[0].text)
            if rpm>=65535:raise ValueError('Rotação fora da faixa.')
            values.append(rpm)
        return tuple(values)
    rpm,pwm=row('rpmtable'),row('pwmrpmtable')
    status=('pendente' if not tuned or changed else 'sem leitura' if not any(rpm) else
            'plana' if len(set(rpm))==1 else 'variável')
    return Calibration(status,rpm,pwm,modified)


def calibration(root=None):
    """Uma leitura ao abrir Proteção. Nunca recalibrar ou escrever no AI Suite."""
    try:
        root=Path(os.environ['PROGRAMDATA']) if root is None else Path(root)
        path=root/'ASUS'/'DIP'/'FanXpert'/'FanCalibrationData.xml'
        if not path.is_absolute() or path.resolve(strict=True)!=path or not path.is_file():
            return Calibration()
        with path.open('rb') as f:
            before=os.fstat(f.fileno())
            raw=f.read(LIMIT+1)
            after=os.fstat(f.fileno())
        if (before.st_mtime_ns!=after.st_mtime_ns or before.st_size!=len(raw)
                or not os.path.samestat(path.stat(),after)):
            return Calibration()
        return parse_calibration(raw,datetime.fromtimestamp(after.st_mtime).strftime('%d/%m/%Y às %Hh%M'))
    except (OSError,ValueError,TypeError,OverflowError,KeyError,ET.ParseError,RuntimeError):
        return Calibration()


@dataclass(frozen=True)
class Xpert:
    service: str = 'desconhecido'
    version: str = ''
    points: tuple = ()
    kind: str = 'desconhecido'

    @property
    def caution(self):
        return self.service in ('ativo','transição') and self.kind in (
            'máximo salvo','curva diferente','RPM fixo','perfil distinto','desconhecido')

    @property
    def advice(self):
        if self.service in ('parado','ausente'):
            return 'Serviço ASUS '+self.service+'. Confira o CPU_FAN na UEFI e as RPM ao iniciar o Windows.'
        if self.service!='ativo':
            return 'Estado do Fan Xpert incerto. Confira a rotação do CPU_FAN após iniciar o Windows.'
        if self.kind=='máximo salvo':
            return 'Fan Xpert ativo com 100% fixo salvo. Se a SL continuar no máximo em repouso, confira o CPU_FAN no AI Suite 3.'
        if self.kind=='curva compatível':
            return 'Os pontos salvos no Fan Xpert coincidem com a referência. Confira as RPM reais ao iniciar e ao voltar da suspensão.'
        if self.kind=='desconhecido':
            return 'Fan Xpert ativo. Não foi possível conferir o perfil salvo. Verifique o CPU_FAN no AI Suite 3.'
        return 'Fan Xpert ativo com outro perfil salvo. Confira as RPM do CPU_FAN e a curva no AI Suite 3.'

    def summary(self):
        return {'serviço_ASUS':self.service,'versão_configurada':self.version or None,
                'CPU_FAN':self.kind,'pontos_salvos_°C_PWM_0_a_255':self.points,
                'referência_°C_PWM_percentual':POINTS,
                'perfil_efetivo_comprovado':False,'RPM_medidas':False,
                'após_instalar_4+2':self.advice}


def directory(base, command):
    # Usar exclusivamente a versão configurada para o serviço. Nunca carregar
    # DLLs, executar o caminho, seguir uma junção ou procurar por data de edição.
    if not isinstance(command,str) or len(command)>512:
        raise ValueError('Comando ausente.')
    image=command.strip()
    if image.startswith('"') and image.endswith('"'):image=image[1:-1]
    if '"' in image:raise ValueError('Caminho inesperado.')
    p=Path(image)
    if (not p.is_absolute() or p.parent.parent!=base or p.name.casefold()!=SERVICE.casefold()+'.exe'
            or not re.fullmatch(r'[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}',p.parent.name)):
        raise ValueError('Instalação fora do diretório esperado.')
    return p.parent


def _number(element, name, maximum):
    tags=element.findall(name)
    if len(tags)!=1 or not re.fullmatch(r'[0-9]{1,3}',tags[0].text or ''):
        raise ValueError('Campo ausente ou ambíguo.')
    val=int(tags[0].text)
    if not 0<=val<=maximum:raise ValueError('Ponto fora da faixa.')
    return val


def _kind(rows):
    if all(y==255 for _,y in rows):return 'máximo salvo'
    # Exigir os três pontos explícitos. Um segmento estimado ou a coincidência
    # em uma temperatura não permitem concluir que os demais pontos conferem.
    target=[(temp,duty_byte(percent)) for temp,percent in POINTS]
    if (len(rows)>=len(target) and all(any(x==t and abs(y-duty)<=1 for x,y in rows)
                                         for t,duty in target)
            and all(y==255 for x,y in rows if x>=POINTS[-1][0])
            and all(abs(y-target[0][1])<=1 for x,y in rows if x<=POINTS[0][0])
            and all(x<=POINTS[0][0] or x>=POINTS[-1][0] or x==POINTS[1][0] for x,y in rows)):
        return 'curva compatível'
    return 'curva diferente'


def parse(source):
    if (not 0<len(source)<=LIMIT or b'\x00' in source or b'<!' in source):
        raise ValueError('Perfil fora do formato esperado.')
    doc=ET.fromstring(source.decode('utf-8-sig'))
    if (doc.tag!='root' or len(doc.findall('checkmodelname/modelname'))!=1 or
            doc.findtext('checkmodelname/modelname')!=MODEL):
        raise ValueError('Outra placa.')
    fans=doc.findall("./fan[@key='0']")
    if len(fans)!=1 or len(fans[0].findall('curvedata'))!=1:raise ValueError('CPU_FAN ambíguo.')
    cpu=fans[0]
    points=cpu.findall('curvedata/point')
    if not 3<=len(points)<=8:raise ValueError('Curva incompleta.')
    rows=[]
    for i,item in enumerate(points):
        if item.get('key')!=str(i):raise ValueError('Ordem dos pontos.')
        x,y=_number(item,'x',110),_number(item,'y',255)
        if rows and (rows[-1][0]>x or rows[-1][1]>y):raise ValueError('Curva irregular.')
        rows.append((x,y))
    if cpu.findtext('rpmmode')=='1':return tuple(rows),'RPM fixo'
    if (len(cpu.findall('manualmode'))!=1 or len(cpu.findall('rpmmode'))!=1 or
            cpu.findtext('manualmode')!='1' or cpu.findtext('rpmmode')!='0'):
        return tuple(rows),'perfil distinto'
    return tuple(rows),_kind(rows)


def configured_image():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Services\\'+SERVICE,
                        0,winreg.KEY_QUERY_VALUE) as key:
        value,kind=winreg.QueryValueEx(key,'ImagePath')
        if kind not in (winreg.REG_SZ,winreg.REG_EXPAND_SZ):raise ValueError('Caminho ausente.')
        return value


def inspect(*,base=None,status=None,command=None):
    state='desconhecido'
    version=''
    try:
        if status is None:
            from .windows import service_state
            status=service_state
        state=status(SERVICE)
        if state=='ausente':return Xpert(state)
        if base is None:
            base=Path(os.environ['ProgramFiles(x86)'])/'ASUS'/SERVICE
        fetch=command or configured_image
        image=fetch()
        folder=directory(base,image)
        version=folder.name
        path=folder/'FanStore.xml'
        if any(f.is_symlink() or f.is_junction() for f in (base,folder,path)):
            raise ValueError('Pasta redirecionada.')
        if not path.is_file() or path.stat().st_size>LIMIT:raise ValueError('Perfil indisponível.')
        with path.open('rb') as f:raw=f.read(LIMIT+1)
        rows,label=parse(raw)
        if fetch()!=image or status(SERVICE)!=state:return Xpert('transição')
        return Xpert(state,version,rows,label)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,ET.ParseError,ImportError):
        return Xpert(state,version)
