"""Canal local do LeitorCpuSL. A espera ocorre no Windows, sem sondar o pipe."""
from __future__ import annotations

import _winapi as win
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import time
import uuid

from slguard.protocol import require, Unsafe
from slguard.windows import fn, P, D, PTR, checked, KERNEL

APP = Path(__file__).resolve().parent / 'bin' / 'Cpu' / 'LeitorCpuSL.exe'
DIGEST = 'CD642FF31301412AC005A73B546F1D674A754C296B8A4678A0B59B099BEC60F3'
LIMIT = 1024


def verified():
    """Confere a cópia fixa do leitor sem iniciar o executável."""
    try:
        if not APP.is_file() or APP.is_symlink() or APP.resolve(strict=True) != APP:
            return False
        with APP.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest().upper() == DIGEST
    except (OSError, RuntimeError):
        return False


class ShellInfo(C.Structure):
    _fields_ = [('size', D), ('mask', W.ULONG), ('window', P), ('verb', W.LPCWSTR),
                ('file', W.LPCWSTR), ('args', W.LPCWSTR), ('dir', W.LPCWSTR),
                ('show', C.c_int), ('instance', P), ('ids', P), ('cls', W.LPCWSTR),
                ('clskey', P), ('key', D), ('icon', P), ('process', P)]


def _complete(operation, timeout):
    """Espera até o prazo. Em caso de cancelamento, recolhe a operação pendente."""
    try:
        if timeout <= 0 or win.WaitForSingleObject(operation.event, max(1, int(timeout * 1000))) != win.WAIT_OBJECT_0:
            raise TimeoutError('O leitor não respondeu a tempo.')
    except BaseException:
        operation.cancel()
        operation.GetOverlappedResult(True)
        raise
    size, error = operation.GetOverlappedResult(True)
    if error:
        raise C.WinError(error)
    return size


class SensorPipe:
    """Uma sessão por clique. Nenhum modo de intervenção no resfriamento."""
    interval = 1.0

    def __init__(self):
        self.guid = uuid.uuid4().hex
        self.name = 'SL_RYZEN_' + self.guid
        self.process = self.raw = None
        self.linked = self.started = False

    def launch(self, mode):
        require(mode == 'sensor' and self.process is None, 'Somente leitura da CPU.')
        require(verified(), 'Confira o arquivo do LeitorCpuSL.')
        s = ShellInfo()
        s.size = C.sizeof(s)
        s.mask = 0x40 | 0x100 | 0x400
        s.verb = 'runas'
        s.file = str(APP)
        s.args = f'--sensor {self.guid} {os.getpid()}'
        s.dir = str(APP.parent)
        s.show = 0
        shell = C.WinDLL('shell32', use_last_error=True)
        checked(fn(shell, 'ShellExecuteExW', W.BOOL, PTR(ShellInfo))(C.byref(s)))
        self.process = checked(s.process)
        pid = checked(fn(KERNEL, 'GetProcessId', D, P)(self.process))
        self.connect_reader(pid)

    def connect_reader(self, pid):
        require(type(pid) is int and pid>0 and self.raw is None and not self.linked, 'Processo do leitor inválido.')
        # O servidor elevado só aceita o PID e a conta desta janela. Confirmar o
        # processo em sentido inverso antes de pedir a primeira medição. O cliente
        # não cria instâncias nem concede ao leitor o direito de representá-lo.
        end = time.monotonic() + 6.
        while True:
            if self.process is not None and win.WaitForSingleObject(self.process, 0) == win.WAIT_OBJECT_0:
                raise OSError('O leitor encerrou antes da conexão.')
            try:
                raw = win.CreateFile('\\\\.\\pipe\\'+self.name, 0x100003, 0, 0, 3, 0x40100000, 0)
                break
            except OSError as exc:
                if exc.winerror not in (2, 231) or time.monotonic()>=end:raise
                time.sleep(.06)
        try:
            source = D()
            checked(fn(KERNEL, 'GetNamedPipeServerProcessId', W.BOOL, P, PTR(D))(raw, C.byref(source)))
            require(source.value == pid, 'O canal não pertence ao leitor aberto.')
        except BaseException:
            win.CloseHandle(raw)
            raise
        self.raw = raw
        self.linked = True

    def _write(self, key):
        operation, _ = win.WriteFile(self.raw, key.encode('ascii'), overlapped=True)
        require(_complete(operation, .65) == 1, 'Falha ao solicitar a temperatura.')

    def send(self, key):
        require(self.linked and key in ('G', 'K', 'D'), 'Comando inválido para o sensor.')
        self._write(key)

    def receive(self, timeout=1.7):
        require(self.linked, 'Leitor não conectado.')
        if not self.started:
            # Somente depois de validar o processo e conferir o cancelamento da janela.
            self._write('R')
            self.started = True
        deadline = time.monotonic() + timeout
        buf = bytearray()
        while len(buf) < LIMIT:
            operation, _ = win.ReadFile(self.raw, LIMIT - len(buf), overlapped=True)
            count = _complete(operation, deadline - time.monotonic())
            if not count:
                raise BrokenPipeError('O leitor encerrou o canal.')
            buf.extend(operation.getbuffer())
            if b'\n' in buf:
                require(buf.endswith(b'\n') and buf.count(b'\n') == 1, 'Resposta inesperada.')
                try:
                    row = json.loads(buf.decode('utf-8'))
                except (ValueError, RecursionError) as error:
                    raise Unsafe('Amostra de temperatura inválida.') from error
                require(isinstance(row, dict), 'Amostra de temperatura inválida.')
                return row
        raise Unsafe('Amostra de temperatura longa demais.')

    def close(self):
        self.linked = self.started = False
        if self.raw is not None:
            win.CloseHandle(self.raw)
            self.raw = None
        if self.process is not None:
            try:
                win.WaitForSingleObject(self.process, 2200)
            finally:
                win.CloseHandle(self.process)
                self.process = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
