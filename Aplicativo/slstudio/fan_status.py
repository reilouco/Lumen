"""Painel de leitura. Usa exclusivamente o último estado entregue pelo Núcleo."""
from dataclasses import dataclass

EMPTY=('—',)*4

@dataclass(frozen=True)
class RelayStatus:
    fields:tuple[str,...]=EMPTY
    note:str='Aguardando uma leitura atual do Núcleo.'
    stale:bool=True


def view(report):
    if (not report or not report.relay or report.mode!=0 or report.result
            or report.phase not in (2,3,4,6,7,14) or not 0<=report.age<=1.2
            or not report.when):
        return RelayStatus()
    def percent(raw):
        return f'{(raw*100+127)//255}%' if 0<raw<=255 else '—'
    fields=(percent(report.header),f'{report.pct}%' if 40<=report.pct<=100 else '—',
            percent(report.pwm),str(report.rpm) if 0<report.rpm<=2400 else '—')
    limit=getattr(report,'trip',80) or 80
    if not report.ready:
        note='Controle em verificação. Confira o aviso de proteção.'
        if report.phase==6:
            note=(f'A {limit} °C ou mais, 100%. Retorno automático após 3 s a {limit-2} °C ou menos.'
                  if getattr(report,'points',()) else f'Alerta de {limit} °C. Máximo mantido. Confira a refrigeração.')
        elif report.phase==4 and not report.header:note='Sem PWM válido do CPU_FAN. Proteção em andamento.'
        elif report.phase==4 and report.temp and report.header:
            note=('PWM e temperatura presentes. Máximo confirmado. Revalidando.'
                  if report.full else 'PWM e temperatura presentes. Revalidando os sinais.')
        return RelayStatus(fields,note,True)
    if getattr(report,'guard',0):
        c=f'{report.temp/100:.1f}'.replace('.',',')
        if getattr(report,'cooling_stage',0)==2:
            why=(f'Aguardando {limit-2} °C' if report.temp>(limit-2)*100 else
                 f'Retomada em {report.cool_tenths/10:.1f} s'.replace('.',',') if report.cool_tenths else
                 'Conferindo rotação')
        elif report.aim>report.requested:
            why='Proteção temporária' if report.aim==255 else 'Aguardando confirmação'
        elif abs(report.pwm-report.aim)>6:why='Aguardando retorno'
        elif report.header>=report.requested:why='Pedido da placa'
        elif getattr(report,'cooling_stage',0)==3:why='Retorno gradual à curva'
        else:why='Proteção térmica' if report.guard>40 else 'Mínimo da SL'
        note=f'CPU {c} °C   ·   piso {report.guard}%   ·   {why}'
    elif report.pct==100 and report.temp>=7000:
        note='Máximo por temperatura. A curva aguarda a CPU esfriar.'
    elif report.pct==100 and report.header<254:
        note=('Máximo confirmado pelo receptor. Aguardando o repasse da placa.'
              if report.full else 'Máximo solicitado pelo Núcleo durante a proteção ou a partida.')
    elif report.header<102 and report.pct==40:
        note='O mínimo de 40% limita a redução pedida pela placa.'
    elif abs(report.pwm*100/255-report.pct)>3:
        note='Aguardando o retorno do comando mais recente.'
    else:
        note='O dongle recebe o PWM da placa e devolve a rotação da SL.'
    return RelayStatus(fields,note,False)


def details(table,driver=None):
    lines=[]
    if driver is not None:
        current=getattr(driver,'latest',None)
        if current and getattr(current,'guard',0) and current.relay:
            from .fan_curve import DEFAULT
            nodes=getattr(current,'points',()) or DEFAULT
            limit=getattr(current,'trip',80) or 80
            lines.append('Proteção progressiva  ·  AMD ou Intel')
            for i in range(0,len(nodes),4):
                lines.append('     '.join(f'{c} °C → {p}%' for c,p in nodes[i:i+4]))
            lines.extend((
                'Prevalece o maior pedido entre o dongle e o piso. O piso sobe sem espera.',
                'Após 2 s sem renovar o pico, cai até 3 pontos percentuais por segundo.',
                f'Pico de {limit} °C ou mais → 100%. A descida começa após 3 s a {limit-2} °C ou menos com retorno válido.'
                if getattr(current,'points',()) else f'A {limit} °C, o máximo fica retido durante esta sessão de controle.'))
            if current.ready:
                lines.append(f'Última leitura da SL  ·  mínimo térmico de {current.guard}% e comando de {current.pct}%.')
                low,high=current.cpu_low,current.cpu_high
                if low+high and 255*high//(low+high)==current.header:
                    lines.append(f'Dongle  ·  {high} de {low+high} contagens em nível alto  ·  {current.header}/255.')
            lines.append('')
        lo,hi=driver.board_min,driver.board_max
        if 0<lo<=hi<=255:
            lines.append(f'Entrada do dongle nesta sessão entre {round(lo*100/255)}% e {round(hi*100/255)}%.')
        rx=getattr(getattr(driver,'latest',None),'rx',None)
        if rx:
            lines.append(f'Rádio · {rx.accepted} leituras válidas desde a partida do serviço.')
            if rx.sequence:
                e=rx.event()
                lines.append(f'{rx.saved} de {rx.sequence} ocorrências com retorno validado na mesma conexão.')
                lines.append(f'Última ocorrência · {e["motivo"]}. {e["resultado"]} em {rx.elapsed} ms.')
            if getattr(rx,'pages',()):
                totals=rx.totals()
                p=totals['paginas']
                lines.append(f"USB · {p['inteiras']} páginas completas antecipadas, {p['sem_resposta']} sem resposta.")
                lines.append(f"Pedidos de 100% · temperatura {p['picos_temperatura']}, placa {p['picos_placa']}, "
                             f"proteção {p['picos_protecao']}, reconexão {p['retomadas_no_maximo']}.")
                lines.append(f"Interrupções do controle · {totals['transporte']['interrupcoes']}.")
                if 'sincronizacao' in totals:
                    pulse=totals['sincronizacao']
                    lines.append(f"Sincronização · maior intervalo de {pulse['maior_intervalo_ms']} ms entre pulsos na mesma conexão.")
        track=driver.transfers
        pending=track.recheck
        event=pending or track.last_recheck
        if event:
            lines.append(f'Verificações do repasse desde a conexão do Lumen · {track.recheck_count}.')
            lines.append('Início da última verificação · '+event['motivo']+'.')
            if event['maximo_confirmado']:lines.append('O receptor confirmou 100% durante a proteção.')
            if pending:lines.append('O repasse ainda aguarda confirmação.')
            else:
                duration=event['repasse_s']-event['inicio_s']
                lines.append(('O retorno correspondeu ao comando da placa, com o piso de proteção, '
                              +f'após {duration:.1f} s.'.replace('.',',',1)))
        if lines:lines.append('')
    lines.append(table.summary)
    if table.modified:lines.append('Arquivo da ASUS salvo em '+table.modified+'.')
    if table.pwm and not any(table.pwm):
        lines.append('A tabela de RPM por PWM também está zerada.')
    lines.extend(('',table.advice,'',
        'O percentual do dongle é uma estimativa do sinal CPU_FAN. O mínimo da SL é 40%. '
        'Se uma leitura falhar, o Núcleo solicita 100%. O retorno PWM e as RPM vêm da fan.',
        '',
        'O Lumen só lê a calibração do Fan Xpert ao abrir Proteção. '
        'O arquivo não identifica quem definiu a curva em uso.'))
    return '\n'.join(lines)

