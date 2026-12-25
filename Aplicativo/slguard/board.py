"""Registro manual da ligação. O arquivo apenas impede o rádio, nunca autoriza o motor."""
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from .local import atomic
from .policy import BoardCheck, board_result


@dataclass(frozen=True)
class Report:
    checked: bool = False
    values: tuple = ()
    notice: str = 'Esses dados não comprovam a resposta a um travamento.'
    receipt: str = ''


def evaluate(values, verified):
    if len(values)!=5:
        raise ValueError('São esperadas quatro rotações e uma temperatura.')
    return board_result(BoardCheck(*values,verified,verified,verified,verified))


def read_report(path: Path):
    if not path.exists():
        return Report()
    try:
        if path.stat().st_size>4096:
            raise ValueError('Registro muito grande.')
        with path.open('rb') as src:raw=src.read(4097)
        if len(raw)>4096:raise ValueError('Registro muito grande.')
        data=json.loads(raw.decode('utf-8'))
        if data['profile']!='4+2' or type(data['confirmed']) is not bool:
            raise ValueError('Perfil inesperado.')
        if not data['confirmed']:
            return Report(notice='Troca registrada. Falta validar a resposta sem o dongle.')
        if data.get('source')!='entrada manual do usuário':
            raise ValueError('Origem não confirmada.')
        day=datetime.fromisoformat(data['date']).strftime('%d/%m/%Y')
        values=tuple(data['rpm'])+(data['temperature'],)
        ok,_=evaluate(values,True)
        if not ok:raise ValueError('Medições inválidas.')
        return Report(True,values,f'Leituras manuais de {day}. Veja a aba Após a troca.',sha256(raw).hexdigest())
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
        return Report(notice='Registro inválido. Rádio bloqueado. Confira as medições na UEFI.')


def save_report(path: Path, values=()):
    record=dict(profile='4+2',date=datetime.now().isoformat(timespec='microseconds'),confirmed=False)
    if values:
        ok,msg=evaluate(values,True)
        if not ok:raise ValueError(msg)
        record.update(confirmed=True,source='entrada manual do usuário',
                      rpm=list(values[:4]),temperature=values[4])
    atomic(path,record)


def invalidate_report(path: Path):
    """Após uma nova conferência negativa, a aprovação anterior perde validade.

    Substituição atômica para manter o bloqueio do rádio antigo o tempo todo.
    A última observação válida é retida somente como referência histórica.
    """
    prior=read_report(path)
    if not prior.checked:return False
    record=dict(profile='4+2',date=datetime.now().isoformat(timespec='seconds'),confirmed=False,
                previous_measurements=list(prior.values),reason='nova conferência sem confirmação')
    atomic(path,record)
    return True


def archive(path: Path):
    # Guardar as observações anteriores quando o usuário confirmar a reinstalação.
    if not path.exists():return
    if not path.is_file() or path.is_symlink():raise OSError('Registro fora do formato esperado.')
    destination=path.parent/'historico-placa'
    destination.mkdir(exist_ok=True)
    name=datetime.now().strftime('placa-%Y%m%d-%H%M%S-%f.json')
    path.rename(destination/name)
