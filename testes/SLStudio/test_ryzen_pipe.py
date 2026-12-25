"""Conferências locais do transporte da CPU. Não chama o UAC nem abre sensores."""
import _winapi as win

import os
from pathlib import Path
import sys
import threading
import time
from unittest import TestCase
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'outputs'))
from slstudio import ryzen_pipe as pipe
from slstudio.ryzen import Ryzen, _read_only
from slguard.protocol import Unsafe


class Channel(TestCase):
    def setUp(self):
        self.channel = pipe.SensorPipe()
        self.addCleanup(self.channel.close)

    def test_only_sensor_with_the_known_file(self):
        self.assertTrue(pipe.verified())
        with (patch.object(self.channel, 'open', side_effect=AssertionError('Abertura não permitida')),
              patch.object(pipe, 'DIGEST', '0'*64)):
            with self.assertRaises(Unsafe):
                self.channel.launch('sensor')
        for mode in ('curva','livre','perfil','prova','ensaio','sensor x',None):
            with self.assertRaises(Unsafe):
                self.channel.launch(mode)
        self.assertIsNone(self.channel.raw)

    def connect(self, pid=None):
        self.channel.open()
        client = win.CreateFile('\\\\.\\pipe\\'+self.channel.name,
            win.GENERIC_READ | win.GENERIC_WRITE,0,win.NULL,win.OPEN_EXISTING,0,win.NULL)
        self.addCleanup(win.CloseHandle,client)
        self.channel.wait_client(pid if pid is not None else os.getpid())
        return client

    def test_different_process_rejected_before_hardware(self):
        with self.assertRaises(Unsafe):
            self.connect(0)
        self.assertFalse(self.channel.linked)
        for key in ('R','K','G','D'):
            with self.assertRaises(Unsafe):
                self.channel.send(key)

    def test_bad_key_is_local(self):
        self.connect()
        for key in ('', 'R', 'Q', 'GK', 'PWM', '100', 100):
            with self.assertRaises(Unsafe):
                self.channel.send(key)

    def test_refuse_long_line(self):
        h = self.connect()
        win.WriteFile(h, b' ' * pipe.LIMIT)
        with self.assertRaises(Unsafe):
            self.channel.receive()

    def test_refuse_extra_message(self):
        h = self.connect()
        win.WriteFile(h,b'{}\n{}\n')
        with self.assertRaises(Unsafe):
            self.channel.receive()

    def test_reject_bad_json(self):
        h = self.connect()
        win.WriteFile(h,b'[\xff\n')
        with self.assertRaises(Unsafe):
            self.channel.receive()

    def test_timeout_without_polling(self):
        self.connect()
        with patch.object(win,'WaitForSingleObject',wraps=win.WaitForSingleObject) as wait:
            with self.assertRaises(TimeoutError):
                self.channel.receive(.065)
            self.assertEqual(wait.call_count,2)  # R, depois uma espera de leitura
        self.channel.close()
        self.assertIsNone(self.channel.raw)

    def test_cancel_during_launch_sends_no_R(self):
        stop = threading.Event()
        with patch.object(self.channel, 'launch', side_effect=lambda mode:stop.set()), \
             patch.object(self.channel, 'receive', side_effect=AssertionError('leitura após cancelamento')):
            _read_only(self.channel,stop,self.fail,lambda:True,time.monotonic)
        self.assertFalse(self.channel.started)

    def test_no_retry_when_window_stops_before_first_request(self):
        with patch.object(self.channel,'launch'),patch.object(self.channel,'receive') as recv:
            with self.assertRaises(Unsafe):
                _read_only(self.channel,threading.Event(),self.fail,lambda:False,time.monotonic)
        recv.assert_not_called()

    def test_wait_stops_on_cancel(self):
        stop = threading.Event()
        row = dict(cpu='AMD Ryzen 5 5500',sensor='Core (Tctl/Tdie)',start=10000,
                   end=10010,index=0,celsius=50.)
        packets = [dict(state=key,sample=row) for key in ('pronto','ativo')]
        with (patch.object(self.channel,'launch'),patch.object(self.channel,'receive',side_effect=packets),
              patch.object(self.channel,'send') as send):
            _read_only(self.channel,stop,lambda reading:stop.set(),lambda:True,lambda:10.1)
        self.assertEqual([call.args[0] for call in send.call_args_list],['G','D'])
