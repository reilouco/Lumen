"""Observação passiva da curva do L-Connect. Não envia comandos ou consultas."""
from __future__ import annotations

from base64 import b64decode
from binascii import Error
from dataclasses import dataclass,replace
from datetime import datetime
import time

from slguard.telemetry import MAX_READ

# Critério do Lumen. O alvo já vem suavizado pelo serviço. Desconsiderar
# variações pequenas e dar tempo para o próximo retorno antes de avisar.
MIN_GAP=13                # pouco mais de 5 pontos percentuais na escala 0..255
MIN_WAIT=4.5              # segundos, no mínimo quatro consultas distintas


def valid_temp(value):
    return type(value) in (int,float) and 5<=value<=115


def current_resources(stamp,now=None):
    """LastTime data o pacote geral no serviço, não a leitura da sonda ou do rádio."""
    if type(stamp) is not str or len(stamp)>40:return False
    try:
        date=datetime.fromisoformat(stamp)
        if date.tzinfo is None:return False
        age=(time.time() if now is None else now)-date.timestamp()
        return -1.<=age<5.
    except (ValueError,OverflowError,OSError):return False


def _channel(value):
    # L-Connect 2.1.29 retorna quatro bytes. Só a primeira SL está instalada.
    if type(value) is not str or len(value)!=8:return None
    try:raw=b64decode(value,validate=True)
    except (ValueError,Error):return None
    # Inclui os códigos reservados de parada e sincronização entre os
    # valores que não podem ser convertidos em porcentagem de trabalho.
    return raw[0] if len(raw)==4 and raw[0]>6 else None


@dataclass(frozen=True)
class Feedback:
    cpu_missing:bool
    sync_unknown:bool
    requested:int|None=None
    reported:int|None=None
    delayed:bool=False
    stale:bool=False
    header:int|None=None

    @property
    def relay(self):
        return type(self.header) is int and 0<self.header<=2500

    @property
    def detail(self):
        if self.requested is None or self.reported is None:return ''
        if self.relay:
            return f'CPU_FAN via dongle    ·    alvo {round(self.requested*100/255)}%    /    SL {round(self.reported*100/255)}%'
        return f'PWM do L-Connect    ·    alvo {round(self.requested*100/255)}%    /    retorno {round(self.reported*100/255)}%'

    def report(self):
        # Uma única consulta não mede atraso nem prova que o rádio esteja ativo.
        return {'temperatura_disponível':not self.cpu_missing,
                'sincronização_PWM_desligada':not self.sync_unknown and not self.relay,
                'CPU_FAN_via_dongle_RPM':self.header,
                'dados_gerais_vencidos_ou_sem_data':self.stale,
                'pwm_alvo_0_a_255':self.requested,'pwm_informado_0_a_255':self.reported}


def relay_pwm(group):
    """O byte 6 do cabo novo e valores reservados nunca representam uma ordem da placa."""
    if type(group) is not dict:return None
    target=_channel(group.get('target_fans_pwm'))
    actual=_channel(group.get('fans_pwm'))
    fields=group.get('PWMS')
    if (target is None or actual is None or type(fields) is not list or not fields
            or type(fields[0]) is not int or fields[0]!=actual):return None
    return target,actual


def reading(data,group):
    """Usar somente se os sinais de dois fios e a identidade já foram conferidos."""
    if type(group) is not dict:return None
    if data.get('mb') is True:
        speed=relay_pwm(group)
        header=data.get('cpu_fan')
        if (not speed or data.get('recent') is not True or type(header) is not int
                or not 0<header<=2500 or type(data.get('speed')) is not int or data['speed']!=speed[1]):
            return None
        return Feedback(not valid_temp(data.get('cpu')),False,*speed,header=header)
    stale=data.get('recent') is False
    measured=Feedback(stale or not valid_temp(data.get('cpu')),data.get('mb') is not False,stale=stale)
    if measured.sync_unknown or stale:return measured
    requested=_channel(group.get('target_fans_pwm'))
    reported=_channel(group.get('fans_pwm'))
    if (requested is None or reported is None or type(data.get('speed')) is not int
            or data['speed']!=reported):return measured
    return Feedback(measured.cpu_missing,False,requested,reported)


class Response:
    """Não deduz falha de sinal de RPM estáveis. Só sinaliza subida sem resposta."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.since=self.previous=self.baseline=None
        self.count=0

    def update(self,value,at):
        if (value is None or value.sync_unknown or value.cpu_missing or
                value.requested is None or value.reported is None or
                value.requested-value.reported<MIN_GAP):
            self.reset()
            return value
        if (self.previous is None or not 0<at-self.previous<MAX_READ or
                value.reported>self.baseline):
            self.since=at
            self.baseline=value.reported
            self.count=0
        self.previous=at
        self.count+=1
        if self.count<4 or at-self.since<MIN_WAIT:return value
        return replace(value,delayed=True)
