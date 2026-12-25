"""Build the portable simulator and, optionally, the Windows client from source."""
# SPDX-License-Identifier: GPL-3.0-only
from __future__ import annotations

import argparse
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / 'build'
CLIENT = ROOT / 'Aplicativo'
# Explicit allowlist. Do not copy a working directory, user preferences or hardware helpers.
PREVIEW = ('__init__.py', 'geometry.py', 'partituras.py', 'partituras.rgb',
           'presets.py', 'vata_cenas.py', 'vata_mapa.py')


def simulator():
    target = BUILD / 'Lumen.pyz'
    entries = {'__main__.py': ROOT / 'simulator.py', 'LICENSE': ROOT / 'LICENSE',
               'COPYING.md': ROOT / 'COPYING.md', 'NOTICE.txt': CLIENT / 'slstudio/NOTICE.txt'}
    for module in PREVIEW:
        entries['slstudio/' + module] = CLIENT / 'slstudio' / module
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        archive = Path(folder) / target.name
        with ZipFile(archive, 'w') as bundle:
            for name, path in sorted(entries.items()):
                data = path.read_bytes()
                if name.endswith('.py'):
                    compile(data, name, 'exec')
                entry = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, data, compress_type=ZIP_DEFLATED)
        os.replace(archive, target)
    print(target)


def desktop(wheels):
    """Produce a fresh, isolated client tree. No writes to an existing installation."""
    out = BUILD / 'desktop'
    if out.exists():
        raise SystemExit('build/desktop exists. Move it aside before rebuilding the desktop client.')
    sources = (ROOT / 'ferramentas/desktop-files.txt').read_text('utf-8').splitlines()
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        stage = Path(folder) / 'desktop'
        for name in sources:
            entry = Path(name)
            source = CLIENT / entry
            if (not entry.parts or entry.is_absolute() or entry.drive or '..' in entry.parts
                    or source.resolve() != source or not source.is_file()):
                raise ValueError(f'Invalid source path: {name}')
            dest = stage / 'Aplicativo' / entry
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
            if dest.suffix in {'.py', '.pyw'}:
                py_compile.compile(str(dest), dfile='Aplicativo/' + entry.as_posix(), doraise=True,
                                   invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
        for doc in ('LICENSE', 'COPYING.md', 'THIRD_PARTY.md', 'requirements.txt'):
            shutil.copyfile(ROOT / doc, stage / doc)
        if wheels:
            if sys.platform != 'win32' or sys.version_info[:2] != (3, 14) or sys.maxsize < 2**32:
                raise SystemExit('Use Windows x64 with CPython 3.14 for the optional wheels.')
            for manifest, dest in [('mqtt', 'slstudio'), ('jxl', 'slstudio/bin')]:
                subprocess.run([sys.executable, '-I', '-m', 'pip', '--isolated', 'download',
                                '--index-url', 'https://pypi.org/simple', '--only-binary=:all:',
                                '--no-deps', '--require-hashes', '--dest', stage / 'Aplicativo' / dest,
                                '-r', ROOT / 'ferramentas' / (manifest + '.txt')], check=True)
        stage.rename(out)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', action='store_true', help='Also stage and compile the Windows GUI')
    parser.add_argument('--wheels', action='store_true', help='Include verified Paho and JXL wheels from PyPI')
    parser.add_argument('--dotnet', action='store_true', help='Build the managed projects using .NET 10')
    parser.add_argument('--artemis', type=Path, help='Also build the plugins using this Artemis directory')
    args = parser.parse_args()
    if args.wheels and not args.client:
        parser.error('--wheels requires --client')
    if BUILD.resolve() != BUILD:
        parser.error('Use a regular build directory inside this checkout.')
    BUILD.mkdir(exist_ok=True)
    simulator()
    if args.client:
        desktop(args.wheels)
    if args.dotnet or args.artemis:
        command = [sys.executable, '-I', '-B', ROOT / 'ferramentas/compilar.py']
        if args.artemis:
            command.extend(['--artemis', args.artemis.resolve()])
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
