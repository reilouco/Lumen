"""Leituras opcionais para migração. Não é uma fonte de temperatura do modo independente."""
from __future__ import annotations
import base64
import csv
from datetime import datetime
import json
import math
import os
import tempfile
import threading
from pathlib import Path
import runpy
import time
from .xpert import inspect as inspect_xpert

from .policy import valid, curve, Sample
from .protocol import Binding, require, Unsafe

PACKAGE=Path(__file__).resolve().parent
OUT=PACKAGE.parent
WORK=OUT.parent/'work'
STATE=WORK/'estado-slguard'
BINDING=STATE/'vinculo.json'
RESULT=STATE/'ensaio.json'
REGISTER=STATE/'placa.json'
PROFILE=OUT/'SL LCD - Curva PWM.csv'


def get_binding():
    require(BINDING.is_file(), 'Falta a identidade da SL. Capture com a fan original pareada.')
    return Binding.load(BINDING)


def fan_xpert():
    # O arquivo salvo não comprova o perfil efetivo dentro da UEFI.
    return inspect_xpert().kind


def live_lc():
    """Instancia somente a parte de leitura da versão já utilizada pelo usuário."""
    return runpy.run_path(str(OUT/'SL LCD Sync 2.pyw'),run_name='sl2_monitor')['Fan']()


def observe(fan):
    records=fan.request(dict(action='Device',devicePath=fan.key,type='FanGroupStatus'),{})
    require(len(records)==1, 'Verifique o grupo único da SL.')
    row=records[0]
    b=Binding.from_lc(row)
    data=fan.request({'action':'SystemResource'},{})
    sync=fan.request({'action':'GetMotherboardRPMSync'},{})
    return dict(celsius=data.get('CPUTemperature'),rpm=row['Speeds'][0],pwm=row['PWMS'][0],
                header=data.get('CPUFanSpeed'),mb=sync,fg=row.get('IsFGOn'),
                wire=row.get('IsPWMLineOn'),lighting=row.get('IsSyncMbLight'),
                io=row.get('IsSyncLineOn'),binding=b,
                busy=row.get('changingEffect'),at=time.monotonic())


def public(row):
    return {k:v for k,v in row.items() if k not in ('binding','at')}


def validate_live(row, expected, *, quiet=True):
    require(row['binding'] == expected, 'O vínculo da SL mudou.')
    require(all(row[k] is False for k in ('wire','fg','io','lighting')),
            'Ligação diferente da original. Use o modo placa.')
    require(row['mb'] is False, 'O MB RPM Sync mudou. Verifique a configuração atual.')
    require(row['busy'] is False and valid(row['celsius'],10,56.99) and
            valid(row['rpm'],900,2200) and valid(row['pwm'],60,255),
            'Para iniciar, aguarde repouso abaixo de 57 °C e rotação válida.')
    if quiet:
        require(not any((WORK/p/'restaurar.json').exists()
                        for p in ('estado-sl','estado-sl2')), 'Pause a sincronização de iluminação.')
    return True


def unique_keys(items):
    result={}
    for key,value in items:
        if key in result:raise ValueError('Chave JSON repetida.')
        result[key]=value
    return result


def read_config(path,limit):
    with path.open('rb') as source:
        payload=source.read(limit+1)
    if len(payload)>limit:raise ValueError('Arquivo de configuração muito grande.')
    try:
        doc=json.loads(payload.decode('utf-8-sig'),object_pairs_hook=unique_keys)
    except RecursionError as exc:
        raise ValueError('Estrutura de configuração muito profunda.') from exc
    if type(doc) is not dict:raise ValueError('Configuração inválida.')
    return doc


_publish=threading.Lock()


def atomic(path, data):
    """Um temporário exclusivo por gravação. Só publicar após fechar a cópia."""
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink():raise OSError('O destino da configuração é um link.')
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name+'.',suffix='.partial')
    interim=Path(name)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(payload)
        # O Windows pode negar duas trocas simultâneas do mesmo destino.
        # Serializar só a troca. Um leitor externo pode segurar o arquivo por instantes.
        for delay in (0.,.025,.05):
            if delay:time.sleep(delay)
            try:
                with _publish:interim.replace(path)
                return
            except PermissionError as exc:
                if delay==.05 or getattr(exc,'winerror',None) not in (5,32,33):raise
    except BaseException:
        interim.unlink(missing_ok=True)
        raise


def save_trace(kind, rows):
    if not rows:return None
    d=STATE/'sessoes'
    d.mkdir(parents=True,exist_ok=True)
    fn=d/(kind+'-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.csv')
    with fn.open('x',encoding='utf-8-sig',newline='') as fd:
        wr=csv.DictWriter(fd,delimiter=';',fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    return fn
