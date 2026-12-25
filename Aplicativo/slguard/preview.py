"""Cenários sem E/S de hardware. A resposta do rotor é ilustrativa."""
from math import exp
from .policy import Guard, Route, Sample, curve, duty_byte


def simulate(kind='sensor'):
    if kind not in ('sensor','rpm','calor','suspensao','radio','painel'):
        raise ValueError('Cenário não reconhecido.')
    g=Guard(Route.RADIO)
    level=55
    rpm=1050.
    rx_pwm=duty_byte(60)
    data=[]
    for i in range(101):
        t=i/2.
        now=t+(25 if t>=32 and kind=='suspensao' else 0)
        temp=round(43+.3*(i%4),1)
        if 21<=t<32:temp=round(43+(t-21)*1.15,2)
        elif t>=32:
            temp=min(75,round(56+(t-32)*3,1)) if kind=='calor' else round(56 - (t-32)*.65,2)
        if kind=='sensor' and t>=32:temp=None
        link=not(kind=='radio' and t>=32)
        rpm+=(rx_pwm/255*1900-rpm)*(1-exp(-.5/.85))
        rotor=0 if t>=32 and kind=='rpm' else round(rpm)
        s=Sample(temp,now,rotor if link else None,now if link else 31.5,rx_pwm)
        if kind=='painel' and t>=34:g.latch('Painel sem resposta')
        d=g.update(s,now)
        if link:
            rx_pwm=duty_byte(d.write)
        data.append(dict(segundos=t,temperatura=temp,rpm=s.rpm,pwm=d.write,recebido=link,
                         estado=d.reason if link else 'Sem rádio • entrega impossível',alarme=d.fault))
    return data


def format_number(v,d=0):
    return '—' if type(v) not in (int,float) else (
        f'{v:.{d}f}'.replace('.',',') if d else f'{int(v):,}'.replace(',','.'))
