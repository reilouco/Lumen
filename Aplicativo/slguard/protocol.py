"""Somente a SL LCD 120 de um único grupo. Sem comandos de salvar, reset ou parear.

Os quadros de velocidade repetem o vínculo existente. Nunca enviar sem confirmar
no próprio RX o destino, o vínculo, o canal, o tipo, os fios e a posição.
"""
from __future__ import annotations

import base64

import json
from dataclasses import dataclass
from pathlib import Path
from .policy import duty_byte

SL_TYPE = b'\x18\0\0\0'
RADIO_GUID = '1d4b2365-4749-48ea-b38a-7c6fdddd7e26'
DEVICE_IDS = ('vid_0416&pid_8040', 'vid_0416&pid_8041')
LIMIT = 240


class Unsafe(ValueError):
    """Estado incompatível com a montagem previamente observada."""


class TelemetryGap(Unsafe):
    """Esgotou o prazo sem receber nenhum byte. Nunca um pacote inválido."""


def require(condition, reason):
    if not condition:
        raise Unsafe(reason)


@dataclass(frozen=True)
class Binding:
    fan: bytes
    master: bytes
    channel: int
    slot: int

    def __post_init__(self):
        for addr in [self.fan, self.master]:
            require(type(addr) is bytes and len(addr) == 6 and
                    addr not in (b'\0'*6, b'\xff'*6), 'Endereço de rádio inválido.')
        require(self.fan != self.master, 'Endereços duplicados.')
        require(type(self.channel) is int and 1 <= self.channel <= 39
                and type(self.slot) is int and 1 <= self.slot <= 13, 'Canal ou posição fora da faixa.')

    @classmethod
    def from_lc(cls, status):
        def decode(key):
            return base64.b64decode(status[key], validate=True)
        require(status.get('GroupName') == 'SL W_LCDG1'
                and status.get('bind_to_master') is True and status.get('FanNum') == 1
                and status.get('fan_num') == 1 and status.get('LedNum') == 40
                and status.get('dev_type') == 0 and status.get('BindLcd', []) == [True, False, False, False]
                and status.get('DevSize', [None])[0] == 120
                and decode('fans_type') == SL_TYPE, 'A identidade da SL não confere.')
        b = cls(decode('mac_addr'), decode('master_mac_addr'), status['channel'], status['rx_type'])
        require(b.fan.hex() == status['MacStr'].lower().replace(':', '')
                and b.master.hex() == status['MasterMacStr'].lower().replace(':', '')
                and b.master == decode('target_master_mac_addr')
                and b.channel == status['target_channel'] and b.slot == status['target_rx_type'],
                'O vínculo está mudando.')
        return b

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding='ascii'))
        require(data.get('schema') == 1 and data.get('type') == 24, 'Cadastro da SL inválido.')
        return cls(bytes.fromhex(data['fan']), bytes.fromhex(data['master']),
                   data['channel'], data['slot'])

    def remember(self, path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            require(self.load(p) == self, 'Identidade alterada. O cadastro não foi sobrescrito.')
            return
        with p.open('x', encoding='ascii') as f:
            json.dump(dict(schema=1, type=24, fan=self.fan.hex(), master=self.master.hex(),
                           channel=self.channel, slot=self.slot), f)


@dataclass(frozen=True)
class Reading:
    who: Binding
    tick: int
    rpm: int
    pwm: int
    flags: int
    effect: bytes

    @property
    def old_wiring(self):
        return self.flags == 0


def parse_rx(reply: bytes, expected: Binding) -> Reading:
    require(4 <= len(reply) <= 512 and reply[0] == 16, 'Resposta do RX inválida.')
    n = reply[1]
    require(1 <= n <= 10 and len(reply) >= 4 + 42*n, 'Lista do RX vazia, truncada ou extensa.')
    records = [reply[i:i+42] for i in range(4, 4+n*42, 42)]
    require(all(r[41] == 28 for r in records), 'Registro incompleto do RX.')
    local = [r for r in records if r[18] != 255 and r[6:12] == expected.master]
    require(len(local) == 1 and sum(r[:6] == expected.fan for r in records) == 1,
            'O rádio precisa de um único grupo conhecido e sem duplicatas.')
    r = local[0]
    observed = Binding(r[:6], r[6:12], r[12], r[13])
    require(observed == expected, 'Grupo, canal ou posição de rádio inesperados.')
    require(r[18:20] == b'\0\1' and r[24:28] == SL_TYPE, 'O grupo não é a SL LCD individual.')
    require(not any((x & 15 if i % 2 == 0 else x) for i,x in enumerate(r[30:36])),
            'Mais de uma rotação detectada.')
    return Reading(observed, int.from_bytes(r[14:18], 'big'),
                   int.from_bytes(r[28:30], 'big') & 4095, r[36], r[28] & 240, r[20:24])


def check_tx(reply, expected):
    require(13 <= len(reply) <= 64 and reply[0] == 17 and reply[1:7] == expected.master
            and int.from_bytes(reply[7:11], 'big') > 1, 'O transmissor não confirmou o vínculo.')
    return int.from_bytes(reply[7:11], 'big')


def split(b, payload, broadcast=False):
    require(len(payload) == 240 and payload[0] == 18 and payload[8:14] == b.master
            and (payload[1] == 20 and broadcast and payload[2:8] == bytes(6)
                 or payload[1] in (16,32) and not broadcast and payload[2:8] == b.fan),
            'Tipo de pacote inválido.')
    return tuple(bytes((16, j, b.channel, 255 if broadcast else b.slot)) +
                 bytes(payload[j*60:j*60+60]) for j in range(4))


def speed(b, percent):
    duty = duty_byte(percent)
    # O L-Connect desta SL replica o mesmo PWM nas quatro posições do grupo.
    msg = bytes((18, 16)) + b.fan + b.master + bytes((b.slot, b.channel, 1)) + bytes([duty])*4
    return split(b, msg.ljust(240,b'\0'))


def clock_packet(b):
    """Relógio neutro da SL. O sensor usado pela curva permanece no computador."""
    # Alguns receptores usam os mesmos bytes para posição e canal de rádio.
    # Manter a indicação "sem dados" mesmo com uma leitura válida da CPU.
    msg = bytes((18,20)) + bytes(6) + b.master + bytes([20])*50 + bytes(176)
    return split(b, msg, broadcast=True)


def validate_frames(b, frames, full_only):
    """Última barreira da saída USB. Aceita apenas a lista explícita de comandos."""
    require(len(frames) == 4 and all(type(f) is bytes and len(f) == 64 for f in frames),
            'Quantidade ou tamanho de quadros inválido.')
    payload = b''.join(f[4:] for f in frames)
    kind = payload[1]
    require(tuple(frames) == split(b, payload, kind == 20), 'Fragmentos inconsistentes.')
    if kind == 16:
        duty = payload[17]
        require(payload[:17] == bytes([18,16])+b.fan+b.master+bytes([b.slot,b.channel,1]) and
                payload[17:21] == bytes([duty])*4 and not any(payload[21:]) and
                duty in {duty_byte(p) for p in range(60,101)} and (not full_only or duty == 255),
                'Velocidade bloqueada.')
    elif kind == 20:
        require(payload[14:64] == bytes([20])*50 and not any(payload[64:]),
                'O relógio não pode conter dados de sensor, data ou comandos.')
    else:
        raise Unsafe('O transporte térmico não aceita efeitos, mudanças de canal ou gravação.')
