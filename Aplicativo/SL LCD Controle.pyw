# -*- coding: utf-8 -*-
"""Painel térmico da SL Wireless LCD. Abertura sempre em modo de observação."""
from pathlib import Path
import sys, ctypes as C, os, json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))


def main():
    from slguard.windows import KERNEL, fn, D, P, W, close_file, service_state, present_devices
    from slguard.local import get_binding,observe,live_lc,public,fan_xpert,REGISTER
    from slguard.session import last_evidence
    if sys.argv[1:]==['--diagnostico']:
        from slguard.followup import summary
        from slguard import handover,telemetry
        latest=None
        import time
        link=telemetry.snapshot(present_devices,service_state)
        print('USB',link.devices())
        print('Serviços',*link.services)
        print('Fan Xpert',fan_xpert(),'| Modo placa',REGISTER.exists())
        print('Conferência da curva', summary(REGISTER))
        if link.ready:
            try:
                started=time.monotonic()
                row=public(observe(live_lc()))
                board=REGISTER.exists()
                if telemetry.current(link,started,present_devices,service_state):
                    latest=dict(row,started=started)
                    if telemetry.matches(row,board):
                        print('Retorno via L-Connect',row)
                    issue=telemetry.advice(row,board)
                    if issue:print(issue)
                else:
                    print('Consulta expirada ou dongle desconectado. Confira o giro da fan.')
            except Exception as e:print('Sem L-Connect:',e)
        else:
            print('Sem telemetria pelo dongle. Confira o giro diretamente no CPU_FAN com o 4+2.')
        print('Conferência do controle',handover.inspect(REGISTER,observation=latest).summary())
        try:print('Ensaio',last_evidence(get_binding()))
        except Exception as e:print('Sem registro de rádio:',e)
        return
    if sys.argv[1:]==['--simular']:
        from slguard.preview import simulate
        for mode in ['sensor','rpm','radio','calor','suspensao','painel']:
            print(mode,simulate(mode)[-1])
        return
    if len(sys.argv)>1:raise ValueError('Opções de leitura disponíveis: --diagnostico e --simular.')
    try:C.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    handle=fn(KERNEL,'CreateMutexW',P,P,W.BOOL,W.LPCWSTR)(None,False,r'Local\SL-LCD-Controle-JMR-1')
    if not handle:raise C.WinError(C.get_last_error())
    if C.get_last_error()==183:
        close_file(handle)
        C.windll.user32.MessageBoxW(0,'O painel já está aberto. Confira a barra de tarefas.','SL LCD',64)
        return
    try:
        import tkinter as tk
        from slguard.panel import App
        root=tk.Tk()
        panel=App(root)
        root.mainloop()
    finally:close_file(handle)


if __name__=='__main__':
    try:main()
    except Exception as e:
        if sys.stderr:raise
        C.windll.user32.MessageBoxW(0,str(e),'SL LCD • Controle térmico',16)
