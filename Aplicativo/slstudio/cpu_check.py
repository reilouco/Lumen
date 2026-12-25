"""Conferir a CPU a pedido do usuário. Nenhum modo de controle do motor neste canal."""
from __future__ import annotations
import ctypes as C
from ctypes import wintypes as W
import _winapi as win
import math
import os
from .ryzen_pipe import SensorPipe,ShellInfo
from .native_link import cpu_binary
from slguard.windows import checked,fn,PTR,KERNEL,P,D
from slguard.protocol import require

class CheckPipe(SensorPipe):
    def __init__(self):
        super().__init__()
        self.name='Lumen_CPU_'+self.guid

    def launch(self,mode):
        require(mode=='verificar-cpu' and self.process is None,'Diagnóstico já aberto.')
        app=cpu_binary()
        s=ShellInfo()
        s.size=C.sizeof(s)
        s.mask=0x40|0x100|0x400
        s.verb='runas'
        s.file=str(app)
        s.args=f'--verificar-cpu {self.guid} {os.getpid()}'
        s.dir=str(app.parent)
        s.show=0
        shell=C.WinDLL('shell32',use_last_error=True)
        checked(fn(shell,'ShellExecuteExW',W.BOOL,PTR(ShellInfo))(C.byref(s)))
        self.process=checked(s.process)
        self.connect_reader(checked(fn(KERNEL,'GetProcessId',D,P)(self.process)))

def report():
    with CheckPipe() as session:
        session.launch('verificar-cpu')
        row=session.receive(49.)
        require(row.get('state') in ('ok','instavel','sem_sensor','permissao'),'Resposta de diagnóstico inválida.')
        for name in ('trip','pairs','error','readings','ms','gap','retries','fallback','cores','cause','direct','general'):
            require(type(row.get(name)) is int and 0<=row[name]<=100000,'Contador de diagnóstico inválido.')
        for name in ('cpu_ms','cpu_pct'):
            require(type(row.get(name)) in (int,float) and math.isfinite(row[name]) and 0<=row[name]<=1000000,
                    'Medição de CPU inválida.')
        require(win.WaitForSingleObject(session.process,3000)==0 and
                win.GetExitCodeProcess(session.process)==(0 if row['state']=='ok' else 1),'O leitor não concluiu a conferência.')
        if row['state']=='ok':
            from slguard.engine import identity,CHANNELS
            local,_=identity()
            require(row.get('vendor')==local and row.get('sensor') in CHANNELS[local] and 55<=row['trip']<=80
                    and (local=='GenuineIntel' or row['trip']==80) and row['pairs']==3 and row['cause']==0 and
                    row['error']<=250 and row['readings']>=102 and 35500<=row['ms']<40000 and 0<row['gap']<=900
                    and row['cores']>0 and row['cpu_pct']<=100 and row['direct']>=row['readings']-row['fallback'],
                    'Comparação incompleta. Confira o sensor local.')
        return row

def describe(row):
    if row['state']=='sem_sensor':return ('Não encontrei um sensor compatível em todos os processadores. '
        'Confira o PawnIO e o suporte da CPU. Mantenha o controlador atual.')
    if row['state']=='permissao':return 'O Windows não liberou uma leitura confiável. O controle atual foi mantido.'
    if row['state']!='ok':return ('O sensor não sustentou as leituras necessárias. Confira o driver e as permissões. '
        'O controle atual foi mantido.')
    vendor='AMD' if row['vendor']=='AuthenticAMD' else 'Intel'
    use=f"{row['cpu_pct']:.3f}".replace('.',',')
    return (f"{vendor}  ·  {row['sensor']}\n{row['readings']} leituras em {row['ms']/1000:.0f} segundos. "
            f"Maior intervalo de {row['gap']} ms.\nConsumo médio do leitor de {use}% da CPU total.\n\n"
            f"Na curva CPU_FAN, a proteção pede o máximo a partir de {row['trip']} °C ou antes, conforme a curva. "
            "Este diagnóstico não autoriza nem transfere o controle da fan.")
