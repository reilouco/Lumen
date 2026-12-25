"""Filtro comum às consultas de observação. Nenhum acesso direto à ventoinha."""
from __future__ import annotations

from dataclasses import dataclass
import time

SERVICES = ('LConnectService','LConnectServiceWatcher')
# Idade máxima da consulta local. O fabricante não envia a idade do pacote de rádio.
MAX_READ = 3.0


@dataclass(frozen=True)
class Link:
    interfaces: tuple
    services: tuple

    @property
    def ready(self):
        return (self.interfaces[:2]==(1,1) and all(type(n) is int for n in self.interfaces[:2])
                and self.services==('ativo','ativo'))

    def devices(self):
        return dict(zip(('tx','rx','lcd'),self.interfaces))


def snapshot(devices,service):
    values = devices()
    return Link(tuple(values[k] for k in ('tx','rx','lcd')),tuple(service(n) for n in SERVICES))


def current(before,started,devices,service,*,clock=time.monotonic):
    if not before.ready:
        return False
    after = snapshot(devices,service)
    return after.ready and after.interfaces[:2]==before.interfaces[:2] and 0<=clock()-started<MAX_READ


def matches(data,board):
    return data.get('wire') is board and data.get('fg') is board


def advice(data,board):
    """Os fios e a opção no software são indícios diferentes da origem do PWM."""
    if not matches(data,board):
        return 'Os sinais de PWM e FG diferem do cadastro. Confira o cabo e o CPU_FAN na UEFI.'
    rpm = data.get('rpm')
    if type(rpm) is not int or not 0<rpm<=2500:
        return 'Retorno de giro ausente ou inválido. Confira a fan da CPU. Se a hélice parou, desligue o PC.'
    if board:
        if data.get('mb') is False:
            return '4+2 detectado com MB RPM Sync desligado. O L-Connect pode comandar o giro. Confira a resposta na UEFI.'
        if data.get('mb') is not True:
            return 'MB RPM Sync sem confirmação. Confira na UEFI se o CPU_FAN controla o giro.'
    elif data.get('mb') is True:
        return 'MB RPM Sync ligado com o cabo original. O sinal passa pelo dongle. Confira o giro real da SL.'
    return ''


def pwm_value(data):
    # A opção MB RPM Sync ou o valor reservado pelo rádio não dão o ciclo
    # de trabalho do conector da placa. Não apresentar 6/255 como 2,35%.
    raw = data.get('pwm')
    if (data.get('mb') is not False or type(raw) is not int or
            not 0<=raw<=255 or raw==6):
        return None
    return raw

