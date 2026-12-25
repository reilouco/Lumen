"""Assistente local. Só um clique deliberado pode chamar a elevação."""
from __future__ import annotations
from . import ui_local as tk
from .ui_local import messagebox
from . import native_link as link

def show(control):
    from .app import BG,CARD,PANE,TEXT,SOFT,GREEN,WARM,BAD
    a=control.app
    try:
        owner=link.service()
        from .first_setup import topology
        fresh=owner is None and topology()==('ausente','ausente')
        relay=link.approved_relay() if owner is not None else bool(getattr(a.observe.last.feedback,'relay',False))
        checked=link.proven(relay)
    except Exception as exc:return a.warn(str(exc))
    can_restore=owner is not None and link.originals()
    active=owner is not None
    joined=control.connected
    w=tk.Toplevel(a.root)
    w.withdraw()
    w.title('Lumen    •    Núcleo SL')
    w.configure(bg=BG)
    w.transient(a.root)
    w.resizable(False,False)
    width,height=a.q(670),a.q(536)
    x=a.root.winfo_rootx()+(a.root.winfo_width()-width)//2
    y=a.root.winfo_rooty()+(a.root.winfo_height()-height)//2
    w.geometry(f'{width}x{height}+{max(0,x)}+{max(0,y)}')
    a.txt(w,'SL WIRELESS LCD     /     CABO DE DOIS FIOS',26,15,470,21,12,GREEN,True)
    state=('Em execução' if owner else 'Parado') if active else 'Curva verificada' if checked else 'Teste pendente'
    a.txt(w,state,457,15,186,22,13,GREEN if owner or checked and not active else WARM,True,'e')
    a.txt(w,'Configurar a SL' if fresh else 'Núcleo SL' if active else 'Substituir o L-Connect',26,40,427,39,25,TEXT,True)
    def audit():
        from .autonomia import show as progress
        progress(control,w)
    a.btn(w,'Ver progresso',audit,480,42,164,35)
    a.txt(w,('O Núcleo combina o pedido do CPU_FAN com a proteção da CPU e controla a SL pelo dongle. O Lumen cuida da luz e do LCD.' if relay else
             'O Núcleo controla o giro antes do login. O Lumen envia as cores do Artemis e a mídia do LCD quando você entra no Windows.'),
          26,84,616,52,15,SOFT,False,'w',True)
    box=a.box(w,26,149,618,136,CARD)
    for i,(tag,title,note) in enumerate((
        ('01','Giro','Curva editável  ·  100% até 80 °C  ·  retorno automático' if relay and (link.EDITION11 or link.EDITION12 or link.EDITION13 or link.USE14) else 'Piso de 40 a 100%  ·  70% a 70 °C  ·  100% a 80 °C' if relay and link.EDITION10 else 'CPU_FAN  ·  piso de 40%  ·  100% se faltar sinal' if relay else 'AMD ou Intel  ·  60 a 100%  ·  100% se faltar leitura'),
        ('02','Artemis','40 pontos em quatro fileiras  ·  sem espelhar os lados'),
        ('03','LCD','USB próprio  ·  imagens, vídeos e painéis por perfil'))):
        offset=8+i*41
        a.txt(box,tag,16,offset,32,36,13,GREEN,True)
        a.txt(box,title,53,offset,90,36,15,TEXT,True)
        a.txt(box,note,146,offset,458,36,14,SOFT)
    if active:
        lead='O serviço continua ativo ao sair do Lumen.' if owner else 'Núcleo parado. Confira a refrigeração agora.'
        desc=('O retorno exige os serviços originais instalados. Ele encerra o envio direto, restaura os serviços e o logon original do L-Connect e remove o serviço do Núcleo.'
              if owner else 'Retomar só inicia o serviço já verificado, com o rádio livre. Para voltar ao L-Connect, os dois serviços originais ainda precisam estar instalados.')
        if not can_restore:
            desc=('O retorno está indisponível. A opção exige os dois serviços originais instalados e parados. O Núcleo funciona sem o L-Connect.' if owner else
                  'Confira o cabo original e o dongle antes de retomar. A abertura automática do Núcleo será reativada. O retorno ao L-Connect exige os serviços originais.')
    elif fresh:
        lead='Primeira ativação sem o L-Connect'
        desc=('Confira o giro da fan. Em Conexões, escolha Configurar a SL. O assistente identifica o receptor, verifica a CPU e pede confirmação antes de testar o motor e ativar o serviço.')
    elif not checked:
        lead='Faça o teste em repouso, junto do PC.'
        desc=('Saia do L-Connect pela bandeja. A R15 valida a CPU por 36 s antes de pausar os serviços. Testa o giro por até 29 s, com corte a 65 °C ou antes, e tenta restaurar os serviços.')
    else:
        lead='O teste da curva passou para este receptor.'
        desc=('O Núcleo assume o giro antes de desativar os dois serviços e a abertura do L-Connect no login. A troca pode interromper brevemente o controle. Mantenha o programa instalado até validar a partida.')
    a.txt(w,lead,26,297,614,28,16,TEXT if owner or not active else BAD,True)
    a.txt(w,desc,26,328,614,72,14,SOFT,False,'w',True)
    a.txt(w,'A curva depende do Windows e do dongle. Um travamento total pode impedir o pedido de 100%.',
          26,405,614,41,14,WARM,True,'w',True)
    def command(cmd):
        if cmd in ('ativar','voltar','testar','retomar'):
            prompt={
                'retomar':'Iniciar o Núcleo no cabo original e reativar sua abertura automática? Os dois serviços do L-Connect devem estar parados ou ausentes.',
                'ativar':'Instalar o serviço do Núcleo e, depois de confirmar a curva, desativar os dois serviços e a abertura do L-Connect no login?',
                'voltar':'Devolver o rádio ao L-Connect, restaurar os serviços e a preferência de logon anterior e remover o serviço do Núcleo?',
                'testar':'Iniciar o teste da curva e a saída direta do Artemis e do LCD? O Núcleo pausará os serviços originais temporariamente. O último quadro pode permanecer até o L-Connect reassumir.'
            }[cmd]
            if cmd in ('testar','ativar') and relay:
                prompt+='\n\nO Núcleo seguirá o CPU_FAN, com mínimo de 40% e proteção térmica. A partida pede 100%.'
            if not messagebox.askyesno('Lumen',prompt+'\n\nFique junto do PC em repouso. Pode haver uma breve pausa no controle. O Windows pedirá confirmação.',parent=w,default='no'):return
        w.destroy()
        try:control.command(cmd)
        except Exception as exc:a.warn(str(exc))
    a.btn(w,'Fechar',w.destroy,26,465,137,48)
    if active:
        back=a.btn(w,'Voltar ao L-Connect',lambda:command('voltar'),173,465,230,48)
        if not can_restore:back.configure(state='disabled')
        if joined:
            def leave():
                w.destroy()
                control.stop()
            a.btn(w,'Desconectar Lumen',leave,413,465,231,48)
        elif owner:
            a.btn(w,'Conectar Lumen',lambda:command('servico'),413,465,231,48,primary=True)
        else:
            b=a.btn(w,'Retomar Núcleo',lambda:command('retomar'),413,465,231,48,primary=True)
            if not checked:b.configure(state='disabled')
    elif fresh:
        def launch():
            import os
            from pathlib import Path
            app=Path(__file__).resolve().parents[2]/'Lumen.exe'
            if not app.is_file() or app.resolve()!=app or not (app.parent/'Aplicativo'/'inicio_sl.py').is_file():
                return a.warn('Abra Lumen · Conexões pelo menu Iniciar do pacote completo.')
            if not a.quiet():return a.warn('Encerre as prévias e as saídas ativas antes de abrir o assistente.')
            if not a.ask('Abrir Conexões e sair do Lumen? A identificação e a ativação exigem cliques separados no assistente.'):return
            try:os.startfile(str(app),arguments='--conexoes')
            except OSError:return a.warn('Abra Lumen · Conexões no menu Iniciar.')
            w.destroy()
            a.on_close()
        a.btn(w,'Abrir Conexões',launch,376,465,268,48,primary=True)
    else:
        if checked:a.btn(w,'Refazer teste',lambda:command('testar'),173,465,193,48)
        a.btn(w,'Ativar no Windows' if checked else 'Testar e restaurar',
              lambda:command('ativar' if checked else 'testar'),376,465,268,48,primary=True)
    w.bind('<Escape>',lambda e:w.destroy())
    w.deiconify()
    w.grab_set()
    return w
