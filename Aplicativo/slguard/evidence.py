"""Reanálise reprodutível da fase de controle, independente do programa que gravou o ensaio."""
from dataclasses import dataclass,asdict
import csv
import json
from pathlib import Path
import math
from .policy import valid, duty_byte
from .protocol import Unsafe,require


def original_trace(path,meta,rows):
    """Primeiro formato, sem campo 'supervisor'. Exigir o segundo registro integral."""
    if (meta.get('mode')!='prova' or 'supervisor' in meta or meta.get('confirmed') is not False
            or meta.get('alert') is not None or not path.is_file() or path.stat().st_size>180000):
        return False
    log=[json.loads(line) for line in path.read_text('utf-8-sig').splitlines() if line.strip()]
    # O identificador do vínculo só fica no registro privado. A sessão o confere
    # antes de chegar aqui. O JSONL de telemetria nunca o recebeu.
    reported={k:v for k,v in meta.items() if k!='id'}
    if (not log or log[-1]!=reported or not all(type(row) is dict for row in log)):return False
    data=[e for e in log if e.get('kind')=='radio']
    if len(data)!=len(rows):return False
    for event,line in zip(data,rows):
        public={k:'' if v is None else str(v) for k,v in event.items() if k!='kind'}
        if line!=public:return False
    if len(log)<6 or log[-5].get('kind')!='devolvendo' or log[-5].get('returned') is not True:
        return False
    return all(x.get('kind')=='volta' and x.get('mb') is False and valid(x.get('rpm'),650,2300)
               and valid(x.get('celsius'),5,79.99) for x in log[-4:-1])


def load_trace(folder,meta):
    name=meta.get('file')
    require(type(name) is str and Path(name).name==name and name.endswith('.csv') and ':' not in name,
            'Arquivo do ensaio inválido.')
    f=(folder/name).resolve()
    require(f.parent==folder.resolve() and 0<f.stat().st_size<160000,'Arquivo fora da pasta de registros.')
    with f.open('r',encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp,delimiter=';'))


def number(row,key,lo,hi,kind=int):
    n=kind(row[key])
    require(valid(n,lo,hi), 'Medição ausente ou fora dos limites em '+key)
    return n


def graph_rows(rows):
    """Para o gráfico, aceitar inclusive sessões interrompidas, sem atestar sucesso."""
    require(0<len(rows)<=180,'Quantidade de linhas inválida para o gráfico.')
    res=[]
    for row in rows:
        t=number(row,'segundos',0.001,38.,float)
        require(not res or res[-1][0]<t,'Sequência de tempos inválida.')
        rpm=number(row,'rpm',0,2400)
        asked=number(row,'pedido',60,100) if row['pedido'] not in (None,'') else None
        echoed=number(row,'pwm_lido',0,255)*100/255
        require(type(row['estado']) is str,'Estado ausente no gráfico.')
        res.append((t,rpm,asked,echoed))
    return res


@dataclass(frozen=True)
class Evidence:
    mode:str
    count:int
    high:int
    reduced:int
    emergency:int
    rpm_peak:int
    rpm_start:int
    rpm_last:int
    tmax:float
    pwm_min:int
    dropout:float|None
    echoed:float|None
    ok:bool


def audit(rows, mode):
    """O RX é lido no início do ciclo, antes da emissão de pedido[i].

    A comparação usa sempre a solicitação ANTERIOR. O primeiro registro não tem
    antecedente. O ponto da omissão não conta para a fase de emergência.
    """
    profile=mode=='perfil'
    proof=mode in ('prova','perfil')
    require(mode in ('ensaio','prova','perfil') and 8<=len(rows)<=180,'Duração ou modo incompatível.')
    n_high=n_down=n_late=0
    peak=best=0
    last_changed=None
    previous=None
    last_t=-1
    tmax=0.
    fault=echoed=None
    low=100
    descent=False
    history=[]
    for i,r in enumerate(rows):
        t=number(r,'segundos',0,38 if profile else 20 if proof else 12,float)
        require(t>last_t and (i==0 or t-last_t<=1.8),'Intervalo de telemetria inválido.')
        tmax=max(tmax,number(r,'tctl',5,64.999,float))
        last_t=t
        rpm=number(r,'rpm',500,2400)
        echo=number(r,'pwm_lido',0,255)
        peak=max(peak,rpm)
        age=number(r,'novo_dado_ms',0,1799)
        number(r,'cpu_idade_ms',0,1799)
        number(r,'intervalo_cpu_ms',0,1799)
        if i==0:
            baseline=rpm
        # Só contar leituras com carimbo realmente novo, nunca a repetição do quadro.
        changed=last_changed is None or (t-age/1000)-last_changed>.020
        if changed:
            last_changed=t-age/1000
        request=None if r['pedido'] in ('',None) else number(r,'pedido',60 if profile else 80 if proof else 100,100)
        injected=('Painel sem resposta' if profile else 'Sensor omitido') in str(r['estado'])
        require(fault is None or injected, 'Proteção não permaneceu ativa.')
        if injected:
            require(proof and request==100 and t>=(26. if profile else 12.), 'Alerta fora de sequência.')
            if fault is None:
                fault=t
        elif request is None:
            require(previous is None, 'Solicitação ausente durante a sequência.')
        else:
            require(previous is not None or request==100,'Faltou o comando máximo inicial.')
            low=min(low,request)
            if request<100:
                descent=True
        if changed and previous is not None:
            if previous==100 and echo>=250:
                if fault is not None and t>fault:
                    if echoed is None:echoed=t
                    if rpm>=1700:n_late+=1
                elif fault is None and rpm>=1700:
                    n_high+=1
                    best=max(best,rpm)
            elif (profile and fault is None and n_high>=3 and previous<80 and 150<=echo<=203
                  and abs(echo-duty_byte(previous))<=9 and 950<=rpm<=best-170):
                n_down+=1
            elif (proof and not profile and fault is None and n_high>=3 and previous<=92 and 190<=echo<=239
                  and abs(echo-duty_byte(previous))<=14 and 1100<=rpm<=best-80):
                n_down+=1
            if fault is None and descent:
                history.append((t,rpm,echo))
        previous=request
    # Além das contagens, exigir uma desaceleração observável em múltiplas leituras
    # e depois retorno físico ao máximo com confirmação de duty no último quadro.
    fell=bool(history and len({x[1] for x in history})>=3 and
              max(x[1] for x in history)-history[-1][1]>=80 and history[-1][2]<=239)
    ok=(n_high>=3 and peak>=1700 and previous==100 and echo>=250 and rpm>=1700
        and (not proof or (n_down>=2 and n_late>=3 and fell and fault is not None and
                            echoed is not None and 0<echoed-fault<=2 and low<=92)))
    if profile:
        ok=ok and n_down>=4 and low<80 and 26<=fault<=28.5
    return Evidence(mode,len(rows),n_high,n_down,n_late,peak,baseline,rpm,tmax,low,fault,echoed,ok)
