"""Comparação manual pós-instalação. Sem acesso ao hardware ou autorização de saídas."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re

from .board import Report, evaluate, read_report
from .local import atomic
from .policy import POINTS, curve

STEPS = ('UEFI com a curva', 'Windows em repouso', 'Após a suspensão', 'Outra leitura no Windows')
ORIGIN = 'anotações manuais do CPU_FAN'
LIMIT = 4096


@dataclass(frozen=True)
class Reading:
    celsius: float
    rpm: int

    def __post_init__(self):
        if type(self.celsius) not in (int,float) or not 5 <= self.celsius <= 115:
            raise ValueError('Use a temperatura da CPU em °C.')
        if type(self.rpm) is not int or not 0 <= self.rpm <= 9999:
            raise ValueError('Use o giro inteiro do CPU_FAN em RPM.')

    @property
    def target(self):
        return curve(self.celsius)


def parse(temp: str, rpm: str):
    """Dois campos vazios equivalem a etapa não observada. Zero RPM é alerta."""
    a, b = temp.strip(), rpm.strip()
    if not (a or b):
        return None
    if not re.fullmatch(r'[0-9]{1,3}(?:[.,][0-9]{1,3})?',a):
        raise ValueError('Preencha a temperatura em °C ou deixe a linha inteira vazia.')
    if re.fullmatch(r'[1-9][. \u00a0\u202f][0-9]{3}',b):
        b = b[0]+b[2:]
    if not re.fullmatch(r'[0-9]{1,4}',b):
        raise ValueError('Preencha as RPM sem decimais ou deixe a linha inteira vazia.')
    return Reading(float(a.replace(',','.')),int(b))


@dataclass(frozen=True)
class Finding:
    code: str
    caption: str


@dataclass(frozen=True)
class Review:
    rows: tuple
    level: str
    message: str
    changes: str = ''


def _check(board: Report):
    if not (board.checked and evaluate(board.values,True)[0]):
        raise ValueError('Valide as leituras do receptor em Novo cabo 4+2.')


def _classify(row,medium,low,high):
    if row is None:
        return Finding('empty','—')
    if row.rpm == 0:
        return Finding('stop','Sem giro informado')
    if row.celsius >= 65:
        return Finding('hot','Limite do ensaio')
    if not 500 <= row.rpm <= 2300:
        return Finding('range','Conferir RPM')
    if row.rpm < 1000:
        return Finding('low','Giro baixo • conferir')
    if row.celsius > POINTS[1][0]:
        return Finding('warm','Acima de 55 °C')
    if row.rpm >= low:
        return Finding('max','Faixa de 100%' if row.rpm <= high else 'Acima dos máximos')
    if row.rpm > medium:
        return Finding('between','Entre 75% e o máximo')
    return Finding('below','Até o giro de 75%')


def _delta(rows):
    # Comparar o mesmo ambiente. A temperatura "CPU" da BIOS pode ter uma
    # origem diferente de Tctl/Tdie. Evitar inferir RPM lineares ou o dono do PWM.
    readings = sorted((r for r in rows[1:] if r is not None),key=lambda r:r.celsius)
    if len(readings) < 2:
        return ''
    a,b = readings[0],readings[-1]
    if a.target == b.target:
        return 'Windows · Mesmo alvo de PWM nas leituras. Ainda falta observar a variação com a temperatura.'
    delta = b.rpm-a.rpm
    t = f'{b.celsius-a.celsius:.3f}'.rstrip('0').rstrip('.').replace('.',',')
    return f'Windows · Do ponto mais frio ao mais quente, +{t} °C e {delta:+d} RPM. Alvos de {a.target}% e {b.target}%.'


def review(board: Report, rows):
    _check(board)
    if len(rows) != len(STEPS) or not all(r is None or isinstance(r,Reading) for r in rows):
        raise ValueError('Confira as etapas da comparação.')
    initial,medium,back,cold,_ = board.values
    full = (initial,back,cold)
    findings = tuple(_classify(r,medium,min(full),max(full)) for r in rows)
    codes = tuple(item.code for item in findings)
    issues = (
        ('stop','Pare a conferência. Se a hélice parou, desligue o PC. Confira a montagem e a leitura do CPU_FAN.'),
        ('hot','Pare a conferência em repouso. A CPU atingiu 65 °C. Confira a refrigeração e o modo Full Speed na UEFI.'),
        ('range','Confira a hélice e o CPU_FAN. O valor foge da faixa usada na verificação. Se a fan parou, desligue o PC.'),
        ('low','Menos de 1.000 RPM com a curva proposta. Confirme a hélice, o modo PWM e o canal antes de prosseguir.'),
    )
    for code,msg in issues:
        if code in codes:
            return Review(findings,'alert',msg)
    delta = _delta(rows)
    def result(level,message):
        return Review(findings,level,message,delta)
    if 'max' in codes:
        if codes[0]=='max':
            return result('review','Na UEFI, o giro alcançou a faixa de máximo a até 55 °C. Confira o perfil Manual, o PWM e se a curva foi salva.')
        if codes[0]=='below':
            return result('review','O giro chegou à faixa de máximo só no Windows, com a CPU a até 55 °C. Confira o Fan Xpert e outros controles do CPU_FAN.')
        return result('review','Windows com giro de máximo a até 55 °C. Confira a curva na UEFI e possíveis substituições no Windows.')
    if 'between' in codes:
        return result('review','A até 55 °C, o giro superou a referência de 75%. Aguarde a estabilização e confira as leituras. Pequenas variações são possíveis.')
    if 'warm' in codes:
        return result('pending','Acima de 55 °C a curva já pede mais de 75%. O giro alto pode ser esperado. Compare em repouso, sem forçar a temperatura.')
    if codes[0]=='empty' or codes[1]=='empty':
        return result('pending','Compare o CPU_FAN em repouso na UEFI e no Windows. Se faltar uma leitura, deixe a linha vazia.')
    if codes[2]=='empty':
        return result('info','A UEFI e o Windows ficaram abaixo da faixa de máximo. Falta conferir o retorno da suspensão.')
    return result('info','Nos três momentos o giro ficou abaixo da faixa de máximo. Isso não identifica quem controla a fan nem testa falhas do Windows.')


@dataclass(frozen=True)
class Notes:
    receipt: str
    readings: tuple = (None,)*len(STEPS)
    date: str = ''
    notice: str = ''


def _file(path: Path):
    return path.with_name('curva-apos-troca.json')


def load(path: Path, board: Report):
    """Uma nova validação ou troca de instalação desvincula as anotações antigas."""
    if not board.checked or not board.receipt:
        return Notes('')
    try:
        try:
            with _file(path).open('rb') as f:
                raw = f.read(LIMIT+1)
        except FileNotFoundError:
            return Notes(board.receipt)
        if len(raw)>LIMIT:
            raise ValueError()
        data = json.loads(raw.decode('utf-8'))
        if data['source']!=ORIGIN or data['version']!=1:
            raise ValueError()
        if data['receipt']!=board.receipt or data['points']!=[list(p) for p in POINTS]:
            return Notes(board.receipt,notice='Uma nova validação ou curva substituiu a referência anterior.')
        date = datetime.fromisoformat(data['date']).strftime('%d/%m/%Y às %H:%M')
        pairs = data['rows']
        if not isinstance(pairs,list) or len(pairs)!=len(STEPS) or not any(pairs):
            raise ValueError()
        readings = tuple(None if pair is None else Reading(*pair) for pair in pairs)
        review(board,readings)
        return Notes(board.receipt,readings,date)
    except (ValueError,TypeError,KeyError,AttributeError,OSError,RecursionError,OverflowError):
        return Notes(board.receipt,notice='Histórico ilegível. Confira e registre as leituras novamente.')


def save(path: Path, receipt: str, readings: tuple):
    current = read_report(path)
    if not receipt or receipt!=current.receipt:
        raise ValueError('A referência mudou. Abra a aba novamente para conferir.')
    review(current,readings)
    if not any(readings):
        raise ValueError('Preencha pelo menos uma linha para guardar a comparação.')
    data = dict(version=1,source=ORIGIN,receipt=receipt,points=POINTS,
                date=datetime.now().isoformat(timespec='seconds'),
                rows=[None if r is None else [r.celsius,r.rpm] for r in readings])
    atomic(_file(path),data)
    if read_report(path).receipt!=receipt:
        raise ValueError('O registro do cabo mudou durante a gravação. Confira a referência novamente.')
    return load(path,current)


def summary(path: Path):
    """As anotações jamais substituem o tacômetro ou autorizam uma saída."""
    board = read_report(path)
    notes = load(path,board)
    result = {'leitura_ao_vivo':False,'controle_exclusivo_da_BIOS_comprovado':False,
              'origem':ORIGIN,'registro':notes.date or None,
              'avaliação':notes.notice or ('Sem anotações.' if board.checked else 'Aguardando validação do 4+2.')}
    if notes.date:
        compared = review(board,notes.readings)
        result.update(avaliação=compared.message,variação=compared.changes or None,
                      etapas={name:dict(temperatura_CPU=r.celsius,RPM=r.rpm,alvo_PWM=r.target,
                              comparação=found.caption)
                              for name,r,found in zip(STEPS,notes.readings,compared.rows) if r is not None})
    return result

