"""Prévia temporária no LCD de uma SL com o L-Connect já ativo.

O perfil do visor, o serviço e a mídia original pertencem ao L-Connect.
Não há escrita direta no USB, no rádio, em arquivos do fabricante ou no motor.
"""
from __future__ import annotations

import base64
from contextlib import closing
from copy import deepcopy
import gzip
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import re
import threading
import time
import urllib.parse
import uuid

from slguard.local import REGISTER,atomic
from slguard.protocol import require,Unsafe
from slguard.windows import present_devices,service_state
from .clip import Clip
from .media import DEMO,Screen
from .routing import cooling_alert
from .locking import singleton

LI=Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Lian-Li'/'L-Connect 3'

HOME=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'Visor'
RECEIPT=HOME/'voltar.json'
from .assets import checksum,DEMO_SHA
SECONDS=12.
FIELDS=frozenset('Index MediaType FileMD5 FilePath TotalBlock Block Horizontal NamedPipeName Info Sensor ClockThemeStyle SensorBackgroundPath SensorLoopTimeInterval Rotate Sync'.split())
FILE_ERROR='Antes de testar, selecione no L-Connect um GIF individual da biblioteca da SL.'

def available(state,now=None):
    age=(time.monotonic() if now is None else now)-state.updated
    return (state.board=='2 fios' and state.services is True and state.devices==(1,1,1)
            and 0<=age<3. and not cooling_alert(state,now) and not REGISTER.exists())

def media_id(path):
    # O L-Connect identifica a mídia pelo caminho, inclusive as barras do Windows.
    return hashlib.md5(str(path).encode('utf-8'),usedforsecurity=False).hexdigest()



def pending():
    return RECEIPT.is_file()

def location():
    HOME.mkdir(exist_ok=True,parents=True)
    require(HOME.resolve()==HOME and not HOME.is_symlink() and not HOME.is_junction(),
            'Verifique a pasta local do visor.')

def movie_path(filename):
    require(isinstance(filename,str) and re.fullmatch(r'sl-[a-f0-9]{32}\.mp4',filename),
            'Nome da prévia inválido.')
    path=HOME/filename
    require(not path.is_symlink() and path.resolve()==path,'Pasta de clipes inválida.')
    return path

def _settings(path):
    # Os arquivos de preferências do fabricante são JSON compactado.
    with gzip.open(path,'rb') as settings:
        raw=settings.read(1_048_577)
    require(len(raw)<=1_048_576,'Configuração do visor muito grande.')
    value=json.loads(raw)
    require(type(value) is dict,'Confira as preferências do LCD.')
    return value

def read_setting():
    items=[]
    individual=0
    for p in (LI/'device').glob('*/*.0'):
        try:
            if p.stat().st_size>256000:continue
            data=_settings(p)
        except (ValueError,OSError,EOFError):
            raise Unsafe('O L-Connect está atualizando a configuração. Tente de novo.') from None
        if data.get('DeviceID')!='SLV3-LCD-Controller':continue
        if data['Type']=='GroupLCD':
            require(data['Data']=={},'Selecione só uma tela, fora de um grupo de LCDs.')
            individual+=1
        if data['Type']=='SingleLCD':
            require(len(data['Data'])==1,'Confira se existe uma única tela no L-Connect.')
            items.append(next(iter(data['Data'].items())))
    require(individual==1 and len(items)==1,'Não foi possível confirmar a configuração do LCD.')
    return items[0]

def gif_path(cfg):
    require(isinstance(cfg,dict) and cfg.keys()==FIELDS and cfg['MediaType']==2 and
            cfg['TotalBlock']==cfg['Block']==1 and cfg['Index']==0 and
            cfg['Sync'] is None and cfg['NamedPipeName'] is None and
            isinstance(cfg['Sensor'],dict) and cfg['Sensor'].get('Style')==5 and
            type(cfg['Rotate']) is int and cfg['Rotate'] in range(4) and
            isinstance(cfg['SensorBackgroundPath'],dict) and not any(cfg['SensorBackgroundPath'].values()),FILE_ERROR)
    name=cfg['FilePath']
    require(isinstance(name,str) and not name.startswith(('\\\\','//')) and
            cfg['FileMD5']==media_id(name),FILE_ERROR)
    path=Path(name)
    root=(LI/'uploaded/wireless/gif/1').resolve()
    require(path.is_absolute() and path.parent==root and path.suffix.lower()=='.gif'
            and path.resolve()==path and not path.is_symlink() and path.is_file(),FILE_ERROR)
    return path

def _display_list():
    """Inventário do serviço, sem criar um controlador de luz ou consultar o motor."""
    require(not REGISTER.exists() and
            all(service_state(n)=='ativo' for n in ('LConnectService','LConnectServiceWatcher')),
            'O serviço de tela mudou. Confira a montagem antes de usar o LCD.')
    require(_settings(LI/'settings'/'common').get('ServicePort')==11021,
            'A porta do serviço do LCD mudou.')
    with closing(http.client.HTTPConnection('localhost',11021,timeout=3.)) as client:
        client.request('POST','/?action=SyncControllerList',b'',{'Content-Type':'text/plain'})
        response=client.getresponse()
        require(response.status==200,'O serviço não identificou o visor.')
        raw=response.read(65537)
        require(0<len(raw)<=65536,'Inventário de telas inválido.')
        items=json.loads(raw)
    require(type(items) is dict,'Inventário de telas inválido.')
    return items

class _Display:
    """Uma operação de escrita, apenas no controlador 1CBE:0005.

    O índice da interface é 0. No grupo individual, SetVideo usa a posição
    física invertida 2. GetGroupCount é uma consulta de leitura.
    """
    def __init__(self):

        self.sn,self.initial=read_setting()
        self.key=None
        self.submitted=False
        self.ready()
    def identify(self):
        items=_display_list()
        known=[k for k in items if k.lower().replace('\\\\','\\').startswith('usb\\vid_1cbe&pid_0005\\')]
        require(len(known)==1 and items[known[0]]==0x1031000 and
                known[0].split('\\')[-1].lower()==self.sn.lower() and present_devices()['lcd']==1,
                'Confirme uma única tela SL Wireless.')
        return base64.b64encode(known[0].encode('utf-8')).decode('ascii')
    def ready(self):
        key=self.identify()
        require(self.key is None or self.key==key,'O endereço do visor mudou.')
        self.key=key
        require(self._count()==1,
                'O visor ou o grupo da SL mudou.')
    def _count(self):
        result=self._post('GetGroupCount',1)
        require(type(result) is int,'O serviço não confirmou a tela.')
        return result
    def _post(self,kind,data):
        require((kind=='GetGroupCount' and data==1) or
                (kind=='SetVideo' and data.keys()=={'LcdIndex','Position','Data'}
                 and data['Position']==[2] and data['LcdIndex']==1 and data['Data'].keys()==FIELDS),
                'Pedido fora do LCD.')
        if kind=='SetVideo':
            record,clip,_=self.receipt()
            require(data['Data']==record['original'] or (self.submitted and data['Data']==clip),
                    'A mídia não corresponde ao teste.')
        return self._transfer(kind,data)
    def _transfer(self,kind,data):
        require(kind in ('GetGroupCount','SetVideo','SetSensor','GetVideoFrameCapture') and
                self.key is not None and not REGISTER.exists(),'Somente comandos do visor da SL.')
        if kind=='GetGroupCount':
            require(type(data) is int and data==1,'Grupo de LCD incompatível.')
        else:
            require(type(data) is dict and data.keys()=={'LcdIndex','Position','Data'} and
                    data['LcdIndex']==1 and data['Position']==([0] if kind=='GetVideoFrameCapture' else [2]),
                    'Destino do visor incompatível.')
        query=urllib.parse.urlencode(dict(action='Device',devicePath=self.key,type=kind))
        with closing(http.client.HTTPConnection('localhost',11021,timeout=3.)) as client:
            client.request('POST','/?'+query,json.dumps(data,allow_nan=False).encode(),
                           {'Content-Type':'application/json'})
            response=client.getresponse()
            require(response.status==200,'O serviço do visor não respondeu.')
            limit=350_000 if kind=='GetVideoFrameCapture' else 64
            raw=response.read(limit)
            require(0<len(raw)<limit,'Resposta inválida do visor.')
            return json.loads(raw)
    def current(self):
        for i in range(5):
            try:
                sn,setting=read_setting()
                break
            except (OSError,ValueError,EOFError):
                if i==4:raise
                time.sleep(.055)
        require(sn==self.sn,'A tela mudou. Confira a SL no L-Connect.')
        return setting
    def remember(self,path):
        require(not pending() and self.current()==self.initial,'A tela mudou antes do teste.')
        src=gif_path(self.initial)
        record=dict(version=1,sn=self.sn,original=self.initial,gif_sha=checksum(src),
                    clip=path.name,mp4_sha=checksum(path))
        require(path==movie_path(record['clip']),'Mídia fora da pasta local.')
        atomic(RECEIPT,record)
        require(record==self.receipt()[0],'Não consegui conferir a cópia do GIF.')
    def receipt(self):
        location()
        require(RECEIPT.resolve()==RECEIPT and RECEIPT.stat().st_size<32768,
                'Confira o registro de restauração.')
        record=json.loads(RECEIPT.read_text('utf-8'))
        require(type(record) is dict and record.keys()=={'version','sn','original','gif_sha','clip','mp4_sha'}
                and record['version']==1 and record['sn']==self.sn
                and all(isinstance(record[k],str) and re.fullmatch('[a-f0-9]{64}',record[k])
                        for k in ('gif_sha','mp4_sha')),'O registro do LCD não corresponde a esta tela.')
        path=movie_path(record['clip'])
        previous=record['original']
        require(checksum(gif_path(previous))==record['gif_sha'],'O GIF original mudou. Confira o L-Connect.')
        cfg=deepcopy(previous)
        cfg.update(MediaType=3,FilePath=str(path),FileMD5=media_id(path))
        return record,cfg,path
    def show(self,stopping):
        self.ready()
        record,cfg,path=self.receipt()
        require(checksum(path)==record['mp4_sha'] and self.current()==record['original']==self.initial,
                'A mídia ou a tela mudou. Teste cancelado.')
        if stopping():return False
        self.submitted=True
        require(self._post('SetVideo',dict(LcdIndex=1,Position=[2],Data=cfg)) is True,
                'O L-Connect recusou o clipe.')
        return True
    def restore(self,*,immediate=False):
        record,cfg,path=self.receipt()
        original=record['original']
        current=self.current()
        if current==cfg or (immediate and current==original):
            require(self.identify()==self.key and self._count()==1,'Confira se a tela ainda está conectada.')
            # A consulta ao serviço pode demorar. Releia a seleção antes de restaurar.
            current=self.current()
            if current==cfg or (immediate and current==original):
                require(self._post('SetVideo',dict(LcdIndex=1,Position=[2],Data=original)) is True,
                        'O L-Connect recusou a volta do GIF.')
            for _ in range(10):
                time.sleep(.15)
                current=self.current()
                if current!=cfg:break
            require(current!=cfg,'Ainda não consegui confirmar o GIF.')
        if current!=original:
            require(current.get('FilePath')!=str(path),'A configuração de teste foi alterada. Verifique o LCD.')
            message='Outra mídia foi selecionada no L-Connect e foi mantida.'
        else:message='O L-Connect confirmou o GIF original.'
        if path.is_file() and not path.is_symlink() and checksum(path)==record['mp4_sha']:
            for attempt in range(5):
                try:path.unlink();break
                except OSError:
                    if attempt==4:message+=' O clipe ficou na pasta Visor.'
                    time.sleep(.1)
        RECEIPT.unlink()
        return message

class Preview:
    """Exibe um clipe temporário com retorno ao GIF. Sem reprodução automática."""
    def __init__(self,renderer,config):
        self.renderer=renderer
        self.config=config
        self.worker=None
        self.stop_event=threading.Event()
        self.status=''
        self.phase='idle'
    def busy(self):
        return bool(self.worker and self.worker.is_alive())
    def start(self,*,scene=None,recover=False):
        require(not self.busy() and not REGISTER.exists(),'Confira o cabo e a sessão do LCD.')
        require(type(recover) is bool and recover==pending(),'Confira antes a volta do GIF.')
        require(scene is None or (isinstance(scene,Screen) and scene.face in (4,6)
                and (scene.face==6 or scene.file) and scene==self.config()),'Escolha uma foto, GIF ou vídeo local.')
        self.stop_event.clear()
        self.status='Conferindo o LCD da SL…'
        self.phase='checking'
        self.worker=threading.Thread(target=self._run,args=(scene,recover),daemon=False,name='SL · clipe pelo L-Connect')
        self.worker.start()
    def stop(self):
        self.stop_event.set()
    def recording(self,path,scene):
        if scene is None:
            data=DEMO.read_bytes()
            require(hashlib.sha256(data).hexdigest()==DEMO_SHA,'O vídeo Órbita SL mudou.')
            with path.open('xb') as f:f.write(data)
            return True
        self.phase='clip'
        clip=Clip(self.renderer)
        clip.start(path,scene.file)
        try:
            while clip.busy():
                self.status=f'Preparando a prévia · {clip.progress*100//clip.n}%'
                if self.stop_event.wait(.08) or self.config()!=scene:
                    clip.stop()
                    break
        finally:
            clip.worker.join()
        if self.stop_event.is_set():return clip.saved
        require(clip.saved and not clip.failed,'Não consegui concluir o clipe. Confira o conteúdo.')
        return True
    def _run(self,scene,recover):
        try:
            with singleton('SLStudio.SingleLCD.v1','Já existe uma sessão do LCD.'):
                location()
                device=_Display()
                if recover:
                    self.phase='restoring'
                    if RECEIPT.stat().st_size<65536 and json.loads(RECEIPT.read_text('utf-8')).get('version')==2:
                        from .playback import Session
                        self.status=Session(device).release()
                    else:self.status=device.restore()
                else:
                    self.status=self._play(device,scene)
                self.phase='done'
        except Exception as exc:
            self.phase='error'
            if pending():self.status='A volta do GIF está pendente. Confira o L-Connect e use Restaurar GIF.'
            elif isinstance(exc,Unsafe):self.status=str(exc)
            else:self.status='Teste interrompido. Confira o LCD e o serviço do L-Connect.'
    def _play(self,device,scene):
        require(not pending(),'Ainda há uma restauração pendente.')
        gif_path(device.initial)
        path=movie_path('sl-'+uuid.uuid4().hex+'.mp4')
        owned=None
        def cancelled():
            return self.stop_event.is_set() or (scene is not None and self.config()!=scene)
        try:
            if self.recording(path,scene):owned=checksum(path)
            if cancelled():return 'Cancelado antes de enviar ao LCD.'
            device.remember(path)
            owned=None  # O registro passa a cuidar do clipe até a restauração.
            if cancelled():return device.restore()
            try:
                sent=device.show(cancelled)
                self.phase='playing' if sent else 'restoring'
                deadline=time.monotonic()+(SECONDS if sent else 0)
                while not self.stop_event.is_set():
                    left=deadline-time.monotonic()
                    if left<=0:break
                    self.status=f'Exibindo na fan por mais {math.ceil(left)} s. O GIF volta em seguida.'
                    self.stop_event.wait(min(left,.15))
            finally:
                self.phase='restoring'
                self.status='Restaurando o GIF…'
                result=device.restore(immediate=device.submitted)
            return result
        finally:
            if owned and not pending() and path.is_file() and not path.is_symlink():
                try:
                    if checksum(path)==owned:path.unlink()
                except (OSError,ValueError):pass

