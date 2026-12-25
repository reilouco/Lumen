"""Lotes de cor para uma SL. Sem portas, capturas de tela ou dependências do L-Connect.

O visor e o controle térmico não participam. A coleta guarda, no máximo,
um quarto de segundo de cores já mapeadas. Não guarda a imagem do monitor.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import struct
import threading
import time

from slguard.protocol import require
from . import rgbcodec as codec
from . import wire, fileiras, compact

TICKS = 1600
FPS = 32
STEP = 1 / FPS
SIZES = (4, 6, 8)
# Uma janela de 10 quadros cobre aproximadamente um intervalo térmico.
SHARED = 10
COUNT = max(SIZES)
SPAN = COUNT * STEP
INTERVAL = TICKS * 100 // FPS
# Referência para a rotação do lote, não uma medição óptica de latência.
LEAD = .096
WIDTH = codec.WIDTH
HOLD = object()


@dataclass(frozen=True)
class Anchor:
    """Referência para o relógio do TX, obtida antes do primeiro envio."""
    tick: int
    at: float

    @classmethod
    def from_queries(cls, first, second):
        # As duas consultas de identidade já existiam. Para estimar a hora
        # em que o TX produziu o contador, excluir as esperas antes e depois
        # do USB e usar o meio da transação de menor incerteza compatível.
        for value, start, end in (first, second):
            require(type(value) is int and 1 < value < 1 << 32 and 0 <= start <= end
                    and end - start < 1.6, 'Tempo da consulta do rádio inválido.')
        t1, a1, z1 = first
        t2, a2, z2 = second
        require(z1 <= a2, 'Consultas do rádio em ordem inválida.')
        elapsed = ((t2 - t1) & 0xffffffff) / TICKS
        if (z1 - a1 < z2 - a2 and a2 - z1 - 2 / TICKS <= elapsed <= z2 - a1 + 2 / TICKS):
            return cls(t1, (a1 + z1) * .5)
        return cls(t2, (a2 + z2) * .5)

    def position(self, moment, size=COUNT):
        ticks = (self.tick + round((moment - self.at) * TICKS)) & 0xffffffff
        return ticks * 100 // INTERVAL % size


@dataclass(frozen=True)
class Burst:
    scene: codec.Scene

    @property
    def key(self):
        return self.scene.key

    @classmethod
    def build(cls, frames, slot, *, shared=False):
        allowed=(SHARED,) if shared is True else SIZES
        require(type(frames) is tuple and len(frames) in allowed and type(slot) is int
                and 0 <= slot < len(frames) and all(type(f) is bytes and len(f) == WIDTH for f in frames),
                'Tamanho de sequência incompatível com a sessão da SL.')
        # O firmware consulta o índice da fase do rádio, mesmo num efeito novo.
        raw = b''.join(frames[-slot:] + frames[:-slot])
        require(max(raw)<=codec.MAX_RGB, 'Brilho acima do limite para a SL.')
        blob = compact.stream_blob(raw)
        scene = codec.Scene(codec.effect_id(blob,INTERVAL,len(frames)),blob,INTERVAL,len(frames))
        require(scene.pixels()==raw, 'A compactação alterou cores do lote.')
        return cls(scene)

    def packets(self, binding, *, shared=False):
        s = self.scene
        allowed=(SHARED,) if shared is True else SIZES
        require(type(s) is codec.Scene and s.count in allowed and s.interval == INTERVAL
                and not (s.sub or s.subinterval or s.outer_longest),
                'A cena não pertence ao fluxo RGB.')
        raw = s.pixels()
        require(max(raw) <= codec.MAX_RGB and s.blob == compact.stream_blob(raw)
                and s.key == codec.effect_id(s.blob, INTERVAL, s.count),
                'Brilho ou identificador da sequência fora do limite.')
        parts = codec.reports(binding, s)
        require(len(parts) == compact.report_count(len(s.blob)) <= {4:28,6:32,8:36,10:44}[s.count]
                and codec.decode(binding, parts) == s,
                'Falha ao conferir os pacotes de iluminação.')
        return parts


def mapped(data, tune):
    """Orienta e calibra antes de agrupar. Os lados nunca são misturados."""
    if tune.direct_groups == 40:
        return wire.physical_bytes(data, tune)
    if not tune.light:
        return wire.grouped_bytes(data,tune)
    px = fileiras.direct(data, tune)
    return bytes(c for color in wire.physical(px) for c in color)


@dataclass(frozen=True)
class Batch:
    frames: tuple
    end: float
    profile: object

    def command(self, ref, now, lead=LEAD, *, shared=False):
        if not 0 <= now - self.end < 2 * STEP:
            return HOLD
        frames = self.frames
        if frames.count(frames[-1]) == len(frames):
            # O firmware não precisa repetir oito imagens idênticas.
            scene = codec.Scene.from_pixels(frames[-1], wire.INTERVAL)
            effect = wire.Effect(scene.key, scene.blob, scene.interval)
        else:
            effect = Burst.build(frames, ref.position(now + lead, len(frames)), shared=shared)
        return effect, tuple(struct.iter_unpack('BBB', frames[-1]))


class Pace:
    """Baixa o atraso só após confirmações rápidas. Recua no primeiro atraso."""
    def __init__(self):
        self.size = COUNT
        self.fast = 0
        self.lead = LEAD

    def accept(self, size, seconds):
        if size != self.size or not 0 <= seconds < 1.8:
            return self.size
        # A confirmação é um limite superior, não o instante exato da troca.
        self.lead = .75 * self.lead + .25 * min(.15, max(.080, seconds-.008))
        if seconds > (size * STEP - .004):
            self.size = min(COUNT, size+2)
            self.fast = 0
        elif size > min(SIZES) and seconds < (size-2)*STEP - .006:
            self.fast += 1
            if self.fast >= 3:
                self.size = size-2
                self.fast = 0
        else:
            self.fast = 0
        return self.size


class Window:
    """Substitui o lote anterior em vez de enfileirar cores antigas."""
    def __init__(self):
        self.size = COUNT
        self.frames = deque(maxlen=COUNT)
        self.reset()

    def reset(self):
        self.frames.clear()
        self.tag = self.previous = self.raw = self.last = self.ready = None
        self.n = 0

    def collect(self, now, frame, profile, tune, optics=None):
        if frame is None or not 0 <= frame.age <= 125 or not profile:
            self.reset()
            return False
        tag = (profile, frame.pid, tune) if optics is None else (profile,frame.pid,tune,optics)
        if (self.tag != tag or self.last is None or not 0 < now - self.last < STEP * 1.8):
            self.reset()
            self.tag = tag
        data=optics.input(frame.data,now) if optics is not None else frame.data
        if self.previous != data:
            self.raw = mapped(data, tune)
            self.previous = data
        self.frames.append(self.raw)
        self.last = now
        self.n += 1
        if self.n >= self.size:
            self.ready = Batch(tuple(self.frames)[-self.size:], now, profile)
            self.n = 0
            return True
        return False

    def pop(self, profile, tune, now):
        if self.tag is None or self.tag[0] != profile or self.tag[2] != tune:
            return None
        batch, self.ready = self.ready, None
        if batch and 0 <= now - batch.end < 2 * STEP:
            return batch
        # Se o RX demorou, use o trecho mais recente, sem drenar fila atrasada.
        if batch and len(self.frames) >= self.size and 0 <= now - self.last < 2 * STEP:
            self.n = 0
            return Batch(tuple(self.frames)[-self.size:], self.last, profile)
        return None


class Feed:
    """Leitor de memória somente durante o Ambilight no modo de rádio direto."""
    def __init__(self, selector, profile, ref, *, clock=time.monotonic):
        self.sel = selector
        self.profile = profile
        self.ref = ref
        self.clock = clock
        self.window = Window()
        self.pace = Pace()
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.done = threading.Event()
        self.thread = None
        self.error = None
        self.active = False
        self.since = None
        self.selected = None
        self.epoch = 0
        self.issued = None

    def confirmed(self, size, seconds):
        with self.lock:
            self.window.size = self.pace.accept(size, seconds)

    def close(self):
        self.done.set()
        if self.thread is not None:
            self.thread.join(.35)

    def current(self):
        return self.profile() if self.sel.source.index == 0 else None

    def valid(self):
        # A coleta pode mudar de origem durante a codificação ou durante
        # os 4 relatórios de sincronização. Conferir só o estado em memória.
        if self.issued is None or self.done.is_set() or self.error is not None:
            return False
        tag, end, epoch = self.issued
        if not tag or self.current() != tag[0] or self.sel.options()[0] != tag[2]:
            return False
        with self.lock:
            return (epoch == self.epoch and tag == self.window.tag
                    and 0 <= self.clock() - end < 2 * STEP)

    def sample(self):
        target = self.clock()
        try:
            while not self.done.is_set():
                with self.lock:
                    epoch = self.epoch
                    profile = self.current()
                    if not profile or profile != self.selected:
                        self.window.reset()
                        self.wake.clear()
                        return
                f = self.sel.source.status()[0]
                tune = self.sel.options()[0]
                now = self.clock()
                with self.lock:
                    if epoch == self.epoch and profile == self.current():
                        if self.window.collect(now, f, profile, tune,getattr(self.sel.source,'optics',None)):
                            self.wake.set()
                    else:
                        self.window.reset()
                        self.wake.clear()
                target += STEP
                if target <= now:
                    target = now + STEP
                self.done.wait(max(0., target - self.clock()))
        except Exception as exc:
            with self.lock:
                self.window.reset()
                self.error = exc
            self.wake.set()

    def next(self):
        profile = self.current()
        self.active = bool(profile)
        self.issued = None
        if profile != self.selected:
            with self.lock:
                self.epoch += 1
                self.selected = profile
                self.window.reset()
                self.wake.clear()
                self.since = None
        if not profile or self.done.is_set():
            return None
        if self.error is not None:
            raise ValueError('Falha ao ler os quadros do Artemis.') from self.error
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self.sample, daemon=True, name='SL · quadros RGB')
            self.thread.start()
        if self.since is None:
            self.since = self.clock()
        tune = self.sel.options()[0]
        with self.lock:
            self.wake.clear()
            now = self.clock()
            batch = self.window.pop(profile, tune, now)
            if batch is not None:
                self.issued = (self.window.tag, batch.end, self.epoch)
        if batch is not None:
            self.since = now
            return batch.command(self.ref, now, self.pace.lead)
        if now - self.since < SPAN + .095:
            return HOLD
        # Quadro antigo, origem ausente ou computador sobrecarregado.
        # Substituir o trecho em loop por luz fixa ou restaurar a cena.
        return None

