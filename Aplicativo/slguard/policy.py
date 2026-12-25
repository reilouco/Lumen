"""Regras térmicas puras. Nenhuma operação de USB, BIOS ou serviço."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import ceil, isfinite


class Route(str, Enum):
    MONITOR = 'atual'
    BOARD = 'placa'
    RADIO = 'radio'


# Pontos de partida, em graus Celsius e % PWM. Não há conversão linear de RPM.
POINTS = ((40, 60), (55, 75), (70, 100))
MIN_PWM = 60
MAX_AGE = 1.8
COOL_HOLD = 5.0
DESCENT = 3.0
START_RPM = 1600
LIMIT_C = 70
PANIC_C = 80


def valid(value, lo, hi):
    return type(value) in (float, int) and isfinite(value) and lo <= value <= hi


def curve(temp):
    if not valid(temp, 5, 115):
        return 100
    if temp <= POINTS[0][0]:
        return MIN_PWM
    for (x, y), (a, b) in zip(POINTS, POINTS[1:]):
        if temp <= a:
            return ceil(y + (temp-x)*(b-y)/(a-x))
    return 100


def duty_byte(percent):
    if type(percent) is not int or not MIN_PWM <= percent <= 100:
        raise ValueError('PWM fora dos limites de segurança.')
    return (percent*255+50)//100


@dataclass(frozen=True)
class Sample:
    celsius: float | None
    measured: float   # início da leitura, em segundos de relógio monotônico
    rpm: int | None   # leitura da SL, nunca o CPU_FAN conectado ao dongle
    received: float   # última atualização distinta da SL
    echo: int | None  # duty efetivo em 0..255
    paired: bool = True
    is_old: bool = True
    trip: int = PANIC_C


@dataclass(frozen=True)
class Decision:
    target: int
    write: int | None
    reason: str
    fault: bool = False
    ready: bool = False


def bad_sample(s, now):
    if not valid(now, 0, 1e12):
        return 'Relógio inválido'
    if not s or not valid(s.celsius, 5, 115) or type(s.trip) is not int or not 55<=s.trip<=PANIC_C:
        return 'Temperatura indisponível'
    if not valid(s.measured, 0, now) or now-s.measured > MAX_AGE:
        return 'Temperatura desatualizada'
    if not s.paired:
        return 'Identidade da SL não confirmada'
    if not valid(s.received, 0, now) or now-s.received > MAX_AGE:
        return 'Telemetria da SL desatualizada'
    if type(s.rpm) is not int or not 500 <= s.rpm <= 2400:
        return 'Rotação ausente ou fora do intervalo'
    if type(s.echo) is not int or not 0 <= s.echo <= 255:
        return 'Retorno PWM inválido'
    return ''


class Guard:
    """A proteção solicita o máximo quando o processo, o rádio e a ventoinha respondem.

    Em modo placa ou observação o campo write é sempre None. Uma falha real
    bloqueia novas reduções de velocidade até o reinício explícito da sessão.
    """
    def __init__(self, mode: Route):
        if not isinstance(mode, Route):
            raise ValueError('Modo desconhecido.')
        self._mode = mode
        self.last = self.start = self.seen = self.last_temp_time = None
        self.same_temp_since = self.prev_temp = self.bad_echo_since = None
        self.fault = ''
        self.ready = False
        self.reports = 0
        self.high_reports = 0
        self.level = 100.0
        self.hold_until = 0.
        self.low_rpm_since = None
        self.expected = None
        self.overheat = False

    def latch(self, why):
        self.fault = self.fault or why
        self.ready = False
        self.level = 100.
        return Decision(100, 100 if self._mode is Route.RADIO else None, self.fault, True)

    def update(self, s: Sample | None, now: float) -> Decision:
        problem = bad_sample(s, now)
        if self._mode is Route.BOARD:
            t = s.celsius if (s and valid(s.measured, 0, now) and now-s.measured <= MAX_AGE
                              and valid(s.celsius, 5, 115)) else None
            return Decision(curve(t), None, 'PWM entregue à placa • verifique na UEFI' if t is not None
                            else 'Sem leitura local • confira a UEFI', t is None)
        if self._mode is Route.MONITOR:
            return Decision(100 if problem else curve(s.celsius), None,
                            problem or 'Somente leitura', bool(problem))
        if self.fault or problem:
            return self.latch(self.fault or problem)
        if not s.is_old:
            return self.latch('Cabo diferente • não assumir controle pelo rádio')
        if self.start is None:
            self.start = self.last = self.same_temp_since = now
            self.hold_until = now + COOL_HOLD
        dt = now - self.last
        if dt < 0 or dt > MAX_AGE:
            return self.latch('Pausa longa no controle')
        self.last = now
        if self.last_temp_time is not None and s.measured < self.last_temp_time:
            return self.latch('Tempo da amostra retrocedeu')
        self.last_temp_time = s.measured
        if self.prev_temp != s.celsius:
            self.same_temp_since = now
            self.prev_temp = s.celsius
        if now-self.same_temp_since >= 45:
            return self.latch('Temperatura invariável por 45 s • confira o sensor')
        if self.seen is not None and s.received < self.seen:
            return self.latch('Tempo do receptor retrocedeu')
        if self.seen != s.received:
            self.seen = s.received
            self.reports += 1
            if s.echo >= 250 and s.rpm >= START_RPM:
                self.high_reports += 1
            else:
                self.high_reports = 0
        if s.celsius >= min(PANIC_C,s.trip):
            return self.latch('Temperatura de alerta')
        if not self.ready:
            if now-self.start >= 8.0:
                return self.latch('Sem confirmação de rotação máxima em 8 s')
            if now-self.start >= 2.0 and self.high_reports >= 3 and self.reports >= 4:
                self.ready = True
                self.hold_until = max(self.hold_until, now + 1.)
            self.expected = 255
            return Decision(100, 100, 'Conferindo rotação máxima', False, self.ready)
        # Comandos pequenos têm um atraso no rádio. Uma divergência sustentada
        # deve disparar o máximo, mesmo quando o tacômetro ainda está girando.
        if abs(s.echo - self.expected) > 14:
            if self.bad_echo_since is None:
                self.bad_echo_since = now
            elif now - self.bad_echo_since >= 2.5:
                return self.latch('O receptor não confirmou o PWM')
        else:
            self.bad_echo_since = None
        if s.rpm < (1500 if self.expected >= 250 else 750):
            if self.low_rpm_since is None:
                self.low_rpm_since = now
            elif now - self.low_rpm_since >= 3.:
                return self.latch('RPM abaixo do esperado')
        else:
            self.low_rpm_since = None
        desired = curve(s.celsius)
        if s.celsius >= LIMIT_C:
            self.overheat = True
        if self.overheat and s.celsius <= LIMIT_C-5:
            self.overheat = False
        if self.overheat:
            desired = 100
        if desired >= self.level:
            self.level = float(desired)
            self.hold_until = now + COOL_HOLD
        elif now >= self.hold_until and self.bad_echo_since is None:
            self.level = max(float(desired), self.level - DESCENT * min(1., dt))
        level = ceil(self.level)
        self.expected = duty_byte(level)
        return Decision(level, level, 'Proteção térmica' if self.overheat else
                        'Curva ativa' if level == desired else 'Redução gradual', False, True)


@dataclass(frozen=True)
class BoardCheck:
    full: int
    medium: int
    back: int
    cold: int
    hottest: float
    board_pwm: bool
    no_usb_dongle: bool
    no_lconnect: bool
    confirmed_rotor: bool


def board_result(item: BoardCheck):
    """Evidência manual de resposta no BIOS, nunca um teste de congelamento."""
    if not all(x is True for x in (item.board_pwm, item.no_usb_dongle,
                                    item.no_lconnect, item.confirmed_rotor)):
        return False, 'Falta conferir a ligação e a rotação física na UEFI.'
    readings = (item.full, item.medium, item.back, item.cold)
    if not all(type(v) is int and 500 <= v <= 2300 for v in readings):
        return False, 'Há uma rotação inválida ou muito baixa.'
    if type(item.hottest) not in (int,float) or not 5 <= item.hottest < 65:
        return False, 'Teste inconclusivo • mantenha Full Speed e confira a temperatura.'
    if min(item.full, item.back, item.cold) < START_RPM:
        return False, 'Não foi possível confirmar a rotação máxima, inclusive na partida a frio.'
    if max(item.full, item.back, item.cold) - min(item.full, item.back, item.cold) > 200:
        return False, 'Leituras de máximo divergentes. Confira o retorno de RPM.'
    if not 1000 <= item.medium <= min(item.full, item.back) - 180:
        return False, 'A variação de RPM a 75% não confirma resposta ao PWM.'
    if item.cold <= item.medium:
        return False, 'A partida a frio a 100% não superou o giro a 75%. Confira a partida na UEFI.'
    return True, 'As leituras indicam controle pelo cabo. Teste a curva e o retorno da suspensão.'
