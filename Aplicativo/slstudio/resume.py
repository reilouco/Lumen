"""Retomada opcional das saídas diretas. Sem abertura de portas ou comandos de motor."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re

from slguard.protocol import require

_HEX = re.compile('[0-9a-f]{64}')


def valid(key):
    return type(key) is str and _HEX.fullmatch(key) is not None


def _key(report, kind, device):
    # Um novo registro de UEFI invalida ambas as escolhas. Guardar apenas
    # a impressão local, sem número de série, endereço de rádio ou caminho USB.
    receipt = getattr(report, 'receipt', '')
    if not report.checked or not valid(receipt):
        return ''
    return sha256(b'SL4+2\0' + kind + bytes.fromhex(receipt) + device).hexdigest()


def radio_key(report, binding):
    # Uma autorização antiga, anterior à sincronização da animação, não abre esta saída.
    return _key(report, b'R2', binding.fan + binding.master + bytes((binding.channel, binding.slot)))


def lcd_key(report, instance):
    return _key(report, b'L', instance.lower().encode('utf-8'))


def verify(expected, actual):
    if expected is not None:
        require(valid(expected) and actual == expected,
                'A conexão ou o registro do 4+2 mudou. Inicie manualmente para conferir.')


def confirmed(app, channel):
    """Só oferece a retomada depois de uma confirmação física nesta execução."""
    if app.observe.last.board != '4+2 validado' or app.observe.last.services is not False:
        return ''
    if channel == 'direct_leds':
        out = app.out
        s = out.state
        if (out.mode == 1 and out.busy() and not out.stop_event.is_set() and
                s.phase == 'running' and s.count > 0 and s.pixels is not None and
                valid(s.direct_key) and app.pref.source == 0):
            return s.direct_key
    elif channel == 'direct_lcd':
        screen = app.lcd
        if (screen.active() and not screen.simulation and not screen.stop_event.is_set() and
                screen.sent > 0 and valid(screen.direct_key)):
            return screen.direct_key
    return ''


@dataclass
class Pending:
    """Uma única tentativa por canal e por abertura da janela."""
    leds: str = ''
    lcd: str = ''
    scene: object = None
    prepared: float = 0.

    @classmethod
    def from_catalog(cls, catalog):
        return cls(catalog.direct_leds, catalog.direct_lcd)

    @property
    def warming(self):
        return bool(self.lcd and self.scene is not None)

    def cancel_lcd(self):
        self.lcd = ''
        self.scene = None

    def stop(self):
        self.leds = ''
        self.cancel_lcd()

    def advance(self, daily, now, link):
        a = daily.app
        c = daily.catalog
        if not (self.leds or self.lcd):
            return
        if now > daily.limit or a.exit_after:
            self.stop()
            daily.status = 'Retomada pendente encerrada. Confira as conexões na aba Proteção.'
            return
        if not daily.enabled or not c.loaded or not a.loaded or daily.swap_dialog:
            return
        if not daily.initialized or (c.follow and not daily.watch.state.valid):
            return
        if a.observe.last.board != '4+2 validado' or not link.mode:
            return
        if self.leds and link.lights:
            if self.leds != c.direct_leds or a.out.busy() or a.pref.source != 0:
                self.leds = ''
            else:
                frame = a.src.status()[0]
                if frame is not None and 0 <= frame.age <= 125:
                    key, self.leds = self.leds, ''
                    try:
                        a.out.start(1, expected=key)
                    except (OSError, ValueError, RuntimeError) as exc:
                        daily.status = str(exc)
        if not self.lcd:
            return
        if (self.lcd != c.direct_lcd or a.lcd.active() or a.clip.busy() or
                a.on_fan.busy() or daily.live.busy() or daily.manual):
            self.cancel_lcd()
            return
        if not link.lcd:
            self.scene = None
            return
        try:
            card = c.cards[daily.choice.card]
            wanted = card.scene(c.root)
            if self.scene is not None and a.pref.scene != self.scene:
                # O editor tem prioridade sobre a retomada.
                self.cancel_lcd()
                return
            if wanted != self.scene:
                daily.preview(card)
                self.scene = wanted
                self.prepared = now
                a.renderer.notify(restart=True)
                return
            image, at, _, error = a.renderer.snapshot
            if error or now - self.prepared > 6:
                self.cancel_lcd()
                daily.status = error or 'O LCD aguardou uma prévia válida. Inicie a tela manualmente.'
                return
            if image is None or at < self.prepared or not 0 <= now-at < 1:
                return
            key = self.lcd
            self.cancel_lcd()
            a.lcd.start(expected=key)
            daily.usb_scene = wanted if c.follow or getattr(c,'cycling',False) else None
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self.cancel_lcd()
            daily.status = str(exc)
