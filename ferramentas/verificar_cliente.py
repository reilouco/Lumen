"""Verifica o cliente com dados sintéticos e transporte em memória. Execute no Windows."""
from pathlib import Path
import os
import sys
import tempfile
import runpy

REPO = Path(__file__).resolve().parents[1]
TEST = REPO/'testes'
APP = REPO/'Aplicativo'


def main():
    if not __debug__:
        raise RuntimeError('Mantenha os asserts ativados.')
    if sys.platform != 'win32':
        raise RuntimeError('Use o Windows para o cliente.')
    os.environ.update(OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='LumenProva-') as name:
        for folder in ('LOCALAPPDATA', 'APPDATA', 'PROGRAMDATA'):
            os.environ[folder] = name
        sys.path[:0] = [str(TEST/'Teclado'), str(TEST), str(APP)]
        import ambiente
        ambiente.prepare(APP)
        import provar
        from unittest.mock import patch
        from slstudio import vata_usb as usb, vata_radio as radio
        def unexpected(*args, **kwargs):
            raise AssertionError('Um teste tentou abrir o teclado real.')
        raw = runpy.run_path(str(TEST/'Teclado/Radio/testes.py'), run_name='synthetic')
        with patch.object(usb, 'open_file', unexpected), patch.object(usb, 'find', unexpected):
            for fn in (provar.colors, provar.memory, provar.macros, raw['transport'], raw['undo_transport']):
                with tempfile.TemporaryDirectory(dir=name) as d:
                    fn(Path(d))
            for fn in ('palette','fragments','timer'):
                raw[fn]()
    print('OK · testes do teclado concluídos com memória e cores fictícias.')


if __name__ == '__main__':
    main()
