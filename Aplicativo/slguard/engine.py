"""Núcleo do rádio, sem privilégios de administrador nem dependência do L-Connect."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from .policy import Guard, Route, Sample, Decision, valid, MAX_AGE
from .protocol import require, Unsafe, TelemetryGap, speed, clock_packet

CHANNELS={
    'AuthenticAMD':('Core (Tctl/Tdie)','Core (Tdie)','AMD Core Max'),
    'GenuineIntel':('CPU Package','Intel Core Max'),
}

@lru_cache(maxsize=1)
def identity():
    """Conferência local de identidade em cada processo. O modelo não é uma lista de permissão."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0',
                        0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
        vendor=winreg.QueryValueEx(key,'VendorIdentifier')[0]
        name=winreg.QueryValueEx(key,'ProcessorNameString')[0].strip()
    require(vendor in CHANNELS and 0<len(name)<=128 and name.isprintable(),'Identidade da CPU indisponível.')
    return vendor,name


@dataclass(frozen=True)
class Temperature:
    degrees: float
    stamp: float
    index: int
    sensor: str=''
    trip: int=80

    @classmethod
    def from_json(cls, row, now, prior=None):
        vendor,name=identity()
        require(type(row) is dict and row.get('vendor')==vendor and row.get('cpu')==name and
                row.get('sensor') in CHANNELS[vendor] and type(row.get('trip')) is int and
                55<=row['trip']<=80 and (vendor=='GenuineIntel' or row['trip']==80),
                'O sensor não corresponde ao processador local.')
        require(prior is None or (row['sensor']==prior.sensor and row['trip']==prior.trip),
                'A fonte térmica mudou durante a sessão.')
        val, i = row['celsius'], row['index']
        start, end = row['start'], row['end']
        require(type(i) is int and i >= 0 and valid(val, 5, 115)
                and type(start) is int and type(end) is int and
                0 <= start <= end <= now*1000 + 1 and end-start <= 1000 and
                0 <= now-start/1000 <= MAX_AGE, 'Amostra inválida ou antiga da CPU.')
        require(prior is None or (i > prior.index and start/1000 > prior.stamp),
                'Amostra repetida da CPU.')
        return cls(val, start/1000, i,row['sensor'],row['trip'])


@dataclass
class Silence:
    """Uma única janela limitada por sessão livre, sem reabrir o dispositivo."""
    start: float
    latest: float
    tick: int
    count: int = 0
    polls: int = 0

    def check(self, now, before):
        require(0 <= now-before <= .6 and 0 <= now-self.start < 5.
                and self.start <= self.latest <= before and self.polls <= 24,
                'Sem reconfirmação da SL a tempo. Confira a refrigeração imediatamente.')

    def accept(self, r, who, before, now):
        require(r.who == who and r.old_wiring and type(r.tick) is int and 2 <= r.tick <= 0xffffffff
                and type(r.rpm) is int and 0 <= r.rpm <= 2400
                and type(r.pwm) is int and 0 <= r.pwm <= 255,
                'Retorno incompatível com a SL original. Confira a refrigeração.')
        delta = (r.tick-self.tick) & 0xffffffff
        require(delta < 16000, 'Relógio da SL incompatível após a interrupção.')
        if now-self.latest > 1.2:
            self.count = 0
        if delta:
            self.latest, self.tick = before, r.tick
            self.count += 1
        return self.count >= 3


class Controller:
    """Uma instância por sessão, vinculada ao rádio já identificado."""
    def __init__(self, radio, *, full_only=True, proof=False, recover=False, owner_check=None,
                 recontact=False, cancelled=None):
        self.radio = radio
        self.owner_check = owner_check
        self.revoked = False
        self.fault_sent = False
        self.full_only = full_only is not False
        self.policy = Guard(Route.RADIO)
        self.last_tick = self.last_change = self.last_beat = self.last_request = None
        self.previous = None
        self.n = 0
        self.started = self.active = self.done = False
        self.confirmed_full = 0
        self.first = None
        self.proof = proof is True and not self.full_only
        self.recover = recover is True and not self.full_only and not self.proof
        self.cancelled = cancelled
        self.allow_wait = (recontact is True and self.recover and callable(owner_check)
                           and callable(cancelled))
        self.recontact = self.allow_wait
        self.reacquired = False
        self.silence = None
        self.injected = False
        self.minimum = 80

    def verify_owner(self):
        """A primeira falha cancela todas as escritas restantes, inclusive na saída."""
        require(not self.revoked, 'Posse do rádio perdida. Verifique a refrigeração.')
        if self.owner_check is None:
            return
        try:
            self.owner_check()
        except BaseException:
            self.active = False
            self.revoked = True
            raise

    def stop(self):
        if self.done:
            return False
        self.done = True
        if not self.active:
            return False
        # A confirmação da saída requer telemetria separada. Três tentativas
        # limitadas não são prova física de aceleração.
        sent = False
        for _ in range(3):
            # Se o serviço voltou, se o vínculo mudou ou se a troca foi
            # registrada, não usar uma autorização de uma leitura anterior.
            self.verify_owner()
            try:
                self.radio.send(speed(self.radio.identity,100))
                sent = True
            except (OSError, Unsafe):
                break
        self.active = False
        return sent

    def _suspend(self, before, now_fn):
        self.active = False
        self.radio.suspend()
        require(self.recontact and 0 <= now_fn()-before <= .6 and not self.cancelled(),
                'Sem comunicação com a SL. Confira a refrigeração imediatamente.')
        self.recontact = False
        self.silence = Silence(before, before, self.last_tick)
        self.policy.latch('Sinal da SL interrompido')
        self.previous = None
        return None

    def _listen(self, before, now_fn):
        # Nenhuma ordem de PWM, pulso do relógio ou iluminação na espera.
        # Pulse o supervisor externamente, com uma única consulta por ciclo.
        wait = self.silence
        def check():
            require(not self.cancelled(), 'Parada sem confirmação da SL. Confira o giro.')
            now = now_fn()
            wait.check(now, before)
            return now
        wait.polls += 1
        check()
        self.verify_owner()
        self.radio.check_paths()
        check()
        try:
            r = self.radio.read()
        except TelemetryGap:
            check()
            wait.count = 0
            return None, None
        now = check()
        if not wait.accept(r, self.radio.identity, before, now):
            return None, None
        self.verify_owner()
        self.radio.confirm()
        self.radio.check_paths()
        self.verify_owner()
        now = check()
        self.radio.send(speed(self.radio.identity, 100))
        self.previous, self.last_request = 100, now
        self.last_tick, self.last_change = r.tick, before
        self.fault_sent = self.active = True
        self.silence = None
        self.reacquired = True
        return r, self.policy.latch('Sinal da SL interrompido')

    def _read(self, before, now_fn):
        try:
            return self.radio.read()
        except TelemetryGap:
            # Somente o primeiro pacote de leitura do RX ficou inteiramente
            # sem resposta. Nenhuma escrita de controle, nem no finally, até
            # validar de novo a SL e o transmissor na mesma conexão física.
            was_active, self.active = self.active, False
            if not (was_active and self.recover and self.last_change is not None
                    and 0 <= before-self.last_change <= .7
                    and 0 <= now_fn()-before <= .3):
                raise
            try:
                r = self.radio.read()
            except TelemetryGap:
                if not self.recontact:
                    raise
                return self._suspend(before, now_fn)
            if self.recontact and r.who == self.radio.identity and r.old_wiring and r.tick == self.last_tick:
                return self._suspend(before, now_fn)
            require(r.who == self.radio.identity and r.old_wiring and
                    r.tick not in (0,1) and 0 < (r.tick-self.last_tick) % (1<<32) < 16000,
                    'Sem novo retorno da mesma SL após a pausa do rádio.')
            require(0 <= now_fn()-before <= .45, 'Verificação do RX excedeu o prazo.')
            self.radio.confirm()
            require(0 <= now_fn()-before <= .6, 'Verificação do TX excedeu o prazo.')
            self.reacquired = True
            self.policy.latch('Falha breve do rádio • vínculo reconfirmado')
            self.previous = None
            self.active = True
            return r

    def read_step(self, temperature, now_fn, *, panel_ok=True):
        require(not self.done, 'Sessão encerrada.')
        before = now_fn()
        self.reacquired = False
        try:
            if self.silence is not None:
                return self._listen(before, now_fn)
            if self.first is None:
                self.first = before
            require(not self.full_only or before - self.first < 12.,
                    'Janela de teste encerrada.')
            healthy = (isinstance(temperature,Temperature) and valid(temperature.degrees,5,115)
                       and valid(temperature.stamp,0,before)
                       and before - temperature.stamp <= MAX_AGE)
            continuous = not self.full_only and not self.proof
            require(panel_ok is True or (self.active and continuous),
                    'Painel sem resposta antes do controle. Sessão cancelada.')
            require(healthy or (self.active and continuous), 'Sem amostra recente da CPU.')
            if self.full_only or self.proof:
                require(temperature.degrees < min(65,temperature.trip), 'Teste encerrado por temperatura.')
            if self.proof:
                require(before-self.first<19., 'Fim do teste de proteção.')
            r = self._read(before, now_fn)
            if self.silence is not None:
                return None, None
            now = now_fn()
            if r.who != self.radio.identity or not r.old_wiring:
                self.active = False
                raise Unsafe('Não enviar com outra fan ou outro cabo.')
            require(now-before <= 0.6 and now >= before, 'Resposta USB lenta demais.')
            if self.allow_wait and self.active and r.tick == self.last_tick and now-self.last_change > MAX_AGE:
                self._suspend(before, now_fn)
                return None, None
            if self.recover and self.active and now-self.last_change > 1.2:
                self.policy.latch('Intervalo excessivo nos retornos da SL')
            if r.tick != self.last_tick:
                self.last_tick = r.tick
                self.last_change = before
                self.n += 1
            require(0 <= now-self.last_change <= MAX_AGE, 'A SL parou de enviar dados novos.')
            healthy = healthy and now-temperature.stamp <= MAX_AGE
            if continuous and healthy:
                # A coleta pode voltar entre duas inspeções do supervisor. Uma
                # leitura nova não apaga uma lacuna de 1,2 s já ocorrida.
                prev_stamp=self.policy.last_temp_time
                gap=(prev_stamp is not None and temperature.stamp-prev_stamp>1.2)
                if gap or now-temperature.stamp>1.2:
                    require(self.active,'Intervalo excessivo no sensor durante a identificação.')
                    self.policy.latch('Intervalo excessivo nas leituras da CPU')
            require(healthy or (self.active and continuous), 'A temperatura ficou desatualizada.')
            if not self.active:
                require(500 <= r.rpm <= 2400, 'Rotação inicial fora da faixa.')
                if self.proof:
                    require(900 <= r.rpm <= 1550 and 80 <= r.pwm <= 190,
                            'Velocidade de partida fora da faixa de teste.')
                    self.minimum=max(self.minimum, int(r.pwm*100/255)+6)
                if self.n < 3:
                    return r, Decision(100, None, 'Identificando a SL')
                self.radio.confirm()
                self.active = True
            self.verify_owner()
            s = Sample(temperature.degrees, temperature.stamp, r.rpm,
                       self.last_change, r.pwm, True, True,temperature.trip) if healthy else None
            # Só neste ensaio, a entrada da curva é omitida deliberadamente
            # após 12 segundos. Os dois monitores de temperatura continuam ativos.
            if self.proof and (before-self.first >= 12. or self.injected):
                require(self.injected or self.policy.ready, 'Máximo inicial não verificado.')
                s = None
                self.injected = True
            if panel_ok is not True:
                self.policy.latch('Painel sem resposta')
            decision_time = now_fn()
            if self.recover and (decision_time-before > .6 or
                    (healthy and decision_time-temperature.stamp > 1.2) or
                    decision_time-self.last_change > 1.2):
                self.policy.latch('Atraso na verificação antes do comando')
            d = self.policy.update(s, decision_time)
            if self.injected:
                require(d.fault and d.write == 100 and d.reason=='Temperatura indisponível',
                        'Falha ao solicitar proteção.')
                d = Decision(100,100,'Sensor omitido no teste • máximo',False,True)
            else:
                require(not d.fault or (continuous and d.write==100), d.reason)
                if self.proof and d.write < self.minimum:
                    from .policy import duty_byte
                    self.policy.level = self.minimum
                    self.policy.expected = duty_byte(self.minimum)
                    d = Decision(self.minimum,self.minimum,'Piso do ensaio',False,True)
            pct = 100 if self.full_only else d.write
            if (self.last_request is None or now-self.last_request >= .85
                    or (d.fault and not self.fault_sent)
                    or self.previous != pct or abs(r.pwm-round(2.55*pct)) > 8):
                self.radio.send(speed(r.who, pct))
                self.fault_sent = d.fault
                self.previous, self.last_request = pct, now
            if self.last_beat is None or now-self.last_beat >= .90:
                if self.last_request == now:
                    self.verify_owner()
                self.radio.send(clock_packet(r.who))
                self.last_beat = now
            if r.pwm >= 250 and r.rpm >= 1600 and self.last_change == before:
                self.confirmed_full += 1
            if self.full_only:
                return r, Decision(100, 100, 'Teste • somente máximo', False, d.ready)
            return r,d
        except BaseException:
            self.stop()
            raise
