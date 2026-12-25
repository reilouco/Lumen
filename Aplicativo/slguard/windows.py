"""Inventário do Windows. Enumerar interfaces não abre o dongle nem o LCD."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import os
import time
import uuid
from .protocol import (RADIO_GUID, DEVICE_IDS, Unsafe, TelemetryGap, require,
                       validate_frames, parse_rx, check_tx)

P = C.c_void_p
D = W.DWORD
U = C.c_ubyte
PTR = C.POINTER
KERNEL = C.WinDLL("kernel32", use_last_error=True)
CFG = C.WinDLL("cfgmgr32", use_last_error=True)
ADV = C.WinDLL("advapi32", use_last_error=True)
USB = C.WinDLL("winusb", use_last_error=True)


def fn(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, args
    return f


def checked(ok):
    if not ok:
        raise C.WinError(C.get_last_error())
    return ok


def _interfaces(guid=RADIO_GUID):
    value = C.create_string_buffer(uuid.UUID(guid).bytes_le)
    size = D()
    get_size = fn(CFG, 'CM_Get_Device_Interface_List_SizeW', D, PTR(D), P, W.LPCWSTR, D)
    get_list = fn(CFG, 'CM_Get_Device_Interface_ListW', D, P, W.LPCWSTR, P, D, D)
    require(not get_size(C.byref(size), value, None, 0) and 0 < size.value < 2**20,
            'Erro ao verificar interfaces USB.')
    out = C.create_unicode_buffer(size.value)
    require(not get_list(value, None, out, size, 0), 'O inventário USB mudou. Tente novamente.')
    return [s for s in out[:].lower().split('\0') if s]


def radio_inventory():
    paths = _interfaces()
    return tuple(tuple(s for s in paths if s.startswith('\\\\?\\usb#'+pid+'#')
                       and s.endswith('#{'+RADIO_GUID+'}')) for pid in DEVICE_IDS)


def lcd_instance():
    """Identifica a interface para o LCD sem abrir o dispositivo."""
    paths = _interfaces('a5dcbf10-6530-11d2-901f-00c04fb951ed')
    targets = [p for p in paths if p.startswith('\\\\?\\usb#vid_1cbe&pid_0005#')]
    require(len(targets) == 1, 'Confira a conexão de uma única tela da SL.')
    return targets[0]


def present_devices():
    paths = _interfaces('a5dcbf10-6530-11d2-901f-00c04fb951ed')
    return {key: sum('#'+pid+'#' in p for p in paths) for key,pid in
            zip(('tx','rx','lcd'), DEVICE_IDS+('vid_1cbe&pid_0005',))}


def service_state(name):
    open_sc = fn(ADV, 'OpenSCManagerW', P, W.LPCWSTR, W.LPCWSTR, D)
    open_svc = fn(ADV, 'OpenServiceW', P, P, W.LPCWSTR, D)
    get = fn(ADV, 'QueryServiceStatusEx', W.BOOL, P, D, P, D, PTR(D))
    close = fn(ADV, 'CloseServiceHandle', W.BOOL, P)
    scm = checked(open_sc(None, None, 1))
    try:
        svc = open_svc(scm, name, 4)
        if not svc and C.get_last_error() == 1060:
            return 'ausente'
        checked(svc)
        try:
            status = (D*9)()
            size = D()
            checked(get(svc, 0, C.byref(status), C.sizeof(status), C.byref(size)))
            return {1:'parado', 4:'ativo'}.get(status[1], 'transição')
        finally:
            close(svc)
    finally:
        close(scm)


class _Process(C.Structure):
    _fields_ = [('size', D), ('cnt', D), ('pid', D), ('heap', C.c_size_t),
                ('module', D), ('threads', D), ('parent', D), ('priority', W.LONG),
                ('flags', D), ('exe', W.WCHAR * 260)]


close_file = fn(KERNEL, 'CloseHandle', W.BOOL, P)
tick_ms = fn(KERNEL, 'GetTickCount64', C.c_uint64)


def tick():
    return tick_ms() / 1000.


def other_controllers():
    snapshot = fn(KERNEL, 'CreateToolhelp32Snapshot', P, D, D)
    first = fn(KERNEL, 'Process32FirstW', W.BOOL, P, PTR(_Process))
    more = fn(KERNEL, 'Process32NextW', W.BOOL, P, PTR(_Process))
    names = {'l-connect-service.exe', 'l-connect-service-watcher.exe',
             'fancontrol.exe', 'wirelesscanvasrgb.exe', 'lianli-bridge.exe',
             'lianli-daemon.exe', 'lianli_signalrgb_bridge.exe'}
    h = snapshot(2, 0)
    checked(h and h != P(-1).value)
    found = set()
    try:
        ent = _Process()
        ent.size = C.sizeof(ent)
        checked(first(h, C.byref(ent)))
        while True:
            if ent.exe.lower() in names:
                found.add(ent.exe)
            if not more(h, C.byref(ent)):
                if C.get_last_error() != 18:
                    checked(False)
                break
    finally:
        close_file(h)
    return found


def ensure_free():
    for name in ('LConnectService', 'LConnectServiceWatcher'):
        require(service_state(name) in ('parado','ausente'),
                'O L-Connect está ativo. Acesso direto ao rádio bloqueado.')
    require(not other_controllers(), 'Outro controlador de ventoinhas está em execução.')


class _Pipe(C.Structure):
    _fields_ = [('kind', C.c_int), ('pipe', U), ('maximum', C.c_ushort), ('interval', U)]


class _Port:
    """WinUSB síncrono com transferência limitada. Não abre identificadores genéricos."""
    def __init__(self, path, index):
        self.raw = self.usb = None
        require(index in (0, 1) and path.startswith('\\\\?\\usb#'+DEVICE_IDS[index]+'#')
                and path.endswith('#{'+RADIO_GUID+'}'), 'Interface USB fora da lista permitida.')
        create = fn(KERNEL, 'CreateFileW', P, W.LPCWSTR, D, D, P, D, D, P)
        raw = create(path, 0xc0000000, 0, None, 3, 0x40000000, None)
        checked(raw and raw != P(-1).value)
        self.raw = raw
        try:
            temp = P()
            checked(fn(USB, 'WinUsb_Initialize', W.BOOL, P, PTR(P))(raw, C.byref(temp)))
            self.usb = temp
            desc = (U*18)()
            n = D()
            checked(fn(USB, 'WinUsb_GetDescriptor', W.BOOL, P, U, U, C.c_ushort, P, D, PTR(D))
                    (temp, 1, 0, 0, desc, 18, C.byref(n)))
            require(n.value == 18 and desc[0:2] == [18,1] and desc[8:12] == [22,4,64+index,128],
                    'O descritor USB não coincide com o L-Wireless V1.')
            interface = (U*9)()
            checked(fn(USB, 'WinUsb_QueryInterfaceSettings', W.BOOL, P, U, P)(temp, 0, interface))
            require(interface[4] == 2, 'Quantidade de endpoints USB inesperada.')
            pipes = set()
            for i in range(2):
                pipe = _Pipe()
                checked(fn(USB, 'WinUsb_QueryPipe', W.BOOL, P,U,U,P)(temp,0,i,C.byref(pipe)))
                require(pipe.kind in (2,3) and pipe.maximum == 64, 'Endpoint incompatível.')
                pipes.add(pipe.pipe)
            require(pipes == {1,129}, 'Endereços de endpoint inesperados.')
            self.policy(1, 100)
            self.policy(129, 70)
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.usb:
            fn(USB, 'WinUsb_Free', W.BOOL, P)(self.usb)
            self.usb = None
        if self.raw:
            close_file(self.raw)
            self.raw = None

    def policy(self, pipe, ms):
        timeout = D(ms)
        checked(fn(USB, 'WinUsb_SetPipePolicy', W.BOOL, P,U,D,D,P)
                (self.usb, pipe, 3, 4, C.byref(timeout)))

    def _out(self, data):
        require(type(data) is bytes and len(data) == 64, 'Tamanho USB inválido.')
        n = D()
        buf = (U*64).from_buffer_copy(data)
        checked(fn(USB, 'WinUsb_WritePipe', W.BOOL, P,U,P,D,PTR(D),P)
                (self.usb,1,buf,64,C.byref(n),None))
        require(n.value == 64, 'Escrita USB incompleta.')

    def _read(self, milliseconds):
        self.policy(129, milliseconds)
        n, buf = D(), (U*64)()
        if not fn(USB, 'WinUsb_ReadPipe', W.BOOL, P,U,P,D,PTR(D),P)(
                self.usb,129,buf,64,C.byref(n),None):
            if C.get_last_error() in (121,1460):
                return b''
            checked(False)
        return bytes(buf[:n.value])

    def query(self, command, limit, *, timed=False):
        """Com timed, mede só a transação do relógio, sem o esvaziamento das filas."""
        for _ in range(10):
            if not self._read(5):
                break
        else:
            raise Unsafe('A fila USB não esvaziou.')
        if timed:before = time.monotonic()
        self._out(command)
        out = self._read(100)
        if timed:after = time.monotonic()
        if not out:
            raise TelemetryGap('O dongle não respondeu.')
        for _ in range(9):
            more = self._read(12)
            if not more:
                break
            out += more
            require(len(out) <= limit, 'Resposta USB maior que a prevista.')
        return (out, before, after) if timed else out


class ExclusiveRadio:
    """Escopo único da sessão. Sem DLL de terceiros e sem acesso ao USB do LCD."""
    def __init__(self, identity, *, full_only=True):
        self.identity = identity
        self._full_only = full_only is not False
        self._tx = self._rx = self._paths = None
        self._confirmed = False
        self._last = None
        self._distinct = 0

    def __enter__(self):
        ensure_free()
        tx, rx = radio_inventory()
        require(len(tx) == len(rx) == 1, 'É necessário um único par TX/RX V1.')
        try:
            self._paths = (tx, rx)
            self._rx = _Port(rx[0],1)
            self._tx = _Port(tx[0],0)
            ensure_free()
            # Primeiro ler o RX. Nunca perguntar por outro canal.
            self.read()
            self.master()
            return self
        except BaseException:
            self.close()
            raise

    def master(self):
        cmd = bytes((17,self.identity.channel)) + bytes(62)
        # A sessão de LEDs pode aproveitar o relógio já lido nestas duas
        # consultas de identidade. Nenhuma consulta adicional de RPM ou do TX.
        start=time.monotonic()
        value=check_tx(self._tx.query(cmd,64),self.identity)
        self.samples_tx=(*getattr(self,'samples_tx',())[-1:],(value,start,time.monotonic()))
        return value

    def read(self):
        try:
            report = parse_rx(self._rx.query(b'\x10\x01' + bytes(62),512), self.identity)
            require(report.old_wiring, 'O RX indica outro cabo ou modo. Suspenso para proteger a placa.')
            require(report.tick not in (0,1), 'O relógio da SL ainda não está pronto.')
            if self._last is None or report.tick != self._last:
                if self._last is not None:
                    require(0 < ((report.tick - self._last) & 0xFFFFFFFF) < 16000,
                            'O relógio da SL retrocedeu ou reiniciou.')
                self._distinct += 1
                self._last = report.tick
            return report
        except (Unsafe, OSError):
            self._confirmed = False
            raise

    def suspend(self):
        # Não reabrir as portas. Preserve o último relógio para recusar um
        # reset e recomece a contagem com o próximo retorno realmente novo.
        self._confirmed = False
        self._distinct = 0

    def check_paths(self):
        require(self._paths is not None and radio_inventory() == self._paths,
                'O par de interfaces USB mudou. Confira a refrigeração.')

    def confirm(self):
        self._confirmed = False
        ensure_free()
        require(self._distinct >= 3, 'Ainda não há três leituras distintas da SL.')
        self.master()
        self._confirmed = True

    def send(self, frames):
        require(self._confirmed, 'Não foi possível confirmar a SL.')
        validate_frames(self.identity, frames, self._full_only)
        for f in frames:
            self._tx._out(f)

    def close(self):
        self._confirmed = False
        self._last, self._distinct, self._paths = None, 0, None
        self.samples_tx=()
        for port in (self._tx, self._rx):
            if port:
                port.close()
        self._tx = self._rx = None

    def __exit__(self, *exc):
        self.close()
