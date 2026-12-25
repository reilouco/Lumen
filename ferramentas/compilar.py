"""Compila os projetos .NET em modo Release. Não instala serviços nem carrega plugins."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def run(*cmd, cwd=ROOT):
    print('>', subprocess.list2cmdline([str(x) for x in cmd]), flush=True)
    subprocess.run(cmd, check=True, cwd=cwd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artemis', type=Path, help='Pasta do Artemis 2 com Artemis.Core.dll')
    parser.add_argument('--provas', action='store_true', help='Executa apenas duas simulações sem hardware')
    parser.add_argument('--fonte', type=Path, help='Pasta de pacotes NuGet local, para compilação offline')
    parser.add_argument('--termica', action='store_true', help='Compila só os projetos de temperatura e controle')
    args = parser.parse_args()
    if args.artemis and not (args.artemis / 'Artemis.Core.dll').is_file():
        parser.error('Informe a pasta de instalação do Artemis, não a pasta de perfis.')
    os.environ.update(DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1')
    projects = sorted((ROOT / 'src').glob('*/*/*.csproj')) + sorted((ROOT / 'arte/Forja').glob('*.csproj'))
    completed = 0
    for p in projects:
        if args.termica and p.parent.parent.name != 'Termica':
            continue
        command = ['dotnet', 'build', p, '-c', 'Release', '--nologo', '-v:q', '-m:1']
        if 'Artemis' in p.parts:
            if not args.artemis:
                continue
            command.append('-p:ArtemisRoot=' + str(args.artemis.resolve()))
        if args.fonte:
            command.extend(['--source', args.fonte.resolve(), '-p:NuGetAudit=false'])
        if (p.parent / 'packages.lock.json').exists():
            command.append('-p:RestoreLockedMode=true')
        run(*command)
        completed += 1
    print(f'{completed} projetos compilados.', flush=True)
    if args.provas:
        for folder, executable, mode in [('Testes', 'ProvasCPU', '--inicio'), ('Nucleo', 'NucleoSL', '--autoteste')]:
            where = ROOT / 'src/Termica' / folder / 'bin/Release/net10.0-windows/win-x64'
            run(where / (executable + '.exe'), mode, cwd=where)


if __name__ == '__main__':
    main()
