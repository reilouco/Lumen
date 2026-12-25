"""Sessão contínua de um LCD através do L-Connect. Nunca abre o rádio nem o USB."""
from __future__ import annotations

import base64
import threading
import shutil
import uuid
import io
import json
import re
import time
from pathlib import Path
from PIL import Image

from slguard.local import atomic
from slguard.protocol import require, Unsafe
from . import lcscreen as lcd
from .instruments import OPTIONS as PANELS,sensor_config,match_sensor
from .library import Card

class Changed(Unsafe):
    pass

def media_item(path):
    require(path==lcd.movie_path(path.name),'Clipe fora da pasta do Lumen.')
    return dict(clip=path.name,sha=lcd.checksum(path))

def sensor_item(name):
    require(name in PANELS,'Selecione um painel da biblioteca.')
    return dict(panel=name)

def spec(original,item):
    if item is None:return 'SetVideo',original
    require(type(item)==dict,'Seleção de LCD incompatível.')
    if item.keys()=={'panel'} and item['panel'] in PANELS:
        return 'SetSensor',sensor_config(original,item['panel'])
    require(item.keys()=={'clip','sha'} and type(item['sha']) is str and
            re.fullmatch('[a-f0-9]{64}',item['sha']),'Confira o registro do vídeo.')
    path=lcd.movie_path(item['clip'])
    return 'SetVideo',dict(original,MediaType=3,FilePath=str(path),FileMD5=lcd.media_id(path))

def matches(original,item,cfg):
    kind,expected=spec(original,item)
    return cfg==expected if kind=='SetVideo' else match_sensor(cfg,expected)

def discard(item):
    if item and 'clip' in item:
        try:
            path=lcd.movie_path(item['clip'])
            if path.is_file() and lcd.checksum(path)==item['sha']:path.unlink()
        except (ValueError,OSError,Unsafe):pass

def preview_frame(device):
    raw=device._transfer('GetVideoFrameCapture',dict(LcdIndex=1,Position=[0],Data=None))
    require(isinstance(raw,str) and raw,'Sem retorno do visor.')
    with Image.open(io.BytesIO(base64.b64decode(raw,validate=True)),formats=['JPEG']) as image:
        require(image.size==(400,400),'Prévia fora de escala.')
        return image.convert('RGB')

class Session:
    """Confirma a mídia aplicada e mantém a anterior e a próxima até o aceite.

    Interrupção antes ou depois do envio é recuperável. Uma escolha de fora da
    sessão sempre tem prioridade, inclusive se o Lumen for iniciado de novo.
    """
    def __init__(self,device):
        lcd.location()
        self.device=device
        self.record=None
        if lcd.pending():
            self.record=self._read()
        else:
            cfg=device.initial
            self.record=dict(version=2,sn=device.sn,original=cfg,gif_sha=lcd.checksum(lcd.gif_path(cfg)),
                             active=None,proposed=None,observed=cfg)
    def _read(self):
        f=lcd.RECEIPT
        require(f.resolve()==f and 0<f.stat().st_size<65536,'Confira o registro da tela.')
        r=json.loads(f.read_text('utf-8'))
        require(type(r) is dict and r.keys()=={'version','sn','original','gif_sha','active','proposed','observed'}
                and r['version']==2 and r['sn']==self.device.sn,'Restaure o GIF antes de iniciar.')
        require(lcd.checksum(lcd.gif_path(r['original']))==r['gif_sha'],'O GIF original mudou. Confira o L-Connect.')
        for name in ('active','proposed'):spec(r['original'],r[name])
        require(matches(r['original'],r['active'],r['observed']),'A seleção original mudou.')
        return r
    def _save(self,new):
        atomic(lcd.RECEIPT,new)
        self.record=new
        require(new==self._read(),'Confira a cópia de restauração.')
    def owned(self,cfg):
        r=self.record
        return (cfg==r['observed'] or
                (r['proposed'] is not None and matches(r['original'],r['proposed'],cfg)))
    def check(self):
        if not self.owned(self.device.current()):raise Changed('Seleção manual mantida no L-Connect.')
    def _submit(self,item):
        r=self._read()
        require(r==self.record and (item is None or item==r['proposed']),'Envio sem registro de recuperação.')
        kind,cfg=spec(r['original'],item)
        if item and 'clip' in item:
            require(lcd.checksum(lcd.movie_path(item['clip']))==item['sha'],'O clipe foi modificado.')
        self.check()
        require(self.device._transfer(kind,dict(LcdIndex=1,Position=[2],Data=cfg)) is True,
                'O serviço recusou o conteúdo da tela.')
        # Uma única escrita. Aguarda a persistência assíncrona por um prazo definido.
        for i in range(14):
            if i:time.sleep(.12)
            current=self.device.current()
            if matches(r['original'],item,current):return current
        raise Unsafe('O LCD não confirmou a seleção no prazo.')
    def apply(self,item):
        require(item is not None,'Seleção ausente.')
        self.device.ready()
        r=self.record
        self.check()
        if r['active']==item and r['proposed'] is None:return
        require(r['proposed'] is None,'Recupere a sessão interrompida.')
        spec(r['original'],item)
        self._save(dict(r,proposed=item))
        current=self._submit(item)
        self._save(dict(r,active=item,proposed=None,observed=current))
        if r['active']!=item:discard(r['active'])
    def release(self):
        if not lcd.pending():return 'O GIF original continua em uso.'
        r=self.record
        require(r==self._read(),'Confira o registro pendente da tela.')
        cfg=self.device.current()
        if cfg==r['original']:
            message='O GIF original continua em uso.'
        elif self.owned(cfg):
            self.device.ready()
            self._submit(None)
            message='GIF original confirmado pelo L-Connect.'
        else:
            # Um clipe local ainda pode estar sendo usado com uma edição manual.
            for item in (r['active'],r['proposed']):
                if item and 'clip' in item:
                    require(cfg.get('FilePath')!=str(lcd.movie_path(item['clip'])),
                            'O clipe foi editado no L-Connect. Escolha outra mídia antes de restaurar.')
            message='Seleção manual mantida no L-Connect.'
        lcd.RECEIPT.unlink()
        discard(r['active'])
        discard(r['proposed'])
        return message


class Live:
    """Uma única tarefa de escrita. Trocas simultâneas são consolidadas."""
    def __init__(self,root):
        self.root=root
        self.stop_event=threading.Event()
        self.wake=threading.Event()
        self.worker=None
        self.desired=None
        self.playing=None
        self.phase='idle'
        self.status=''
        self.count=0
    def busy(self):return bool(self.worker and self.worker.is_alive())
    def start(self,card):
        require(not self.busy() and not lcd.REGISTER.exists(),'Confira a sessão e a ligação do LCD.')
        require(isinstance(card,Card),'Escolha uma cena válida.')
        self.stop_event.clear()
        self.wake.clear()
        self.desired=card
        self.playing=None
        self.phase='opening'
        self.status='Conferindo o LCD…'
        self.count=0
        self.worker=threading.Thread(target=self._run,daemon=False,name='SL · biblioteca no LCD')
        self.worker.start()
    def change(self,card):
        if self.desired!=card and not self.stop_event.is_set():
            self.desired=card
            self.wake.set()
    def stop(self):
        self.stop_event.set()
        self.wake.set()
    def _select(self,s,card):
        if card.id in PANELS:
            s.apply(sensor_item(card.id))
            return True
        require(card.kind!='sensor','Este painel animado usa o LCD direto por USB no Lumen.')
        src=card.checked(self.root)
        dst=lcd.movie_path('sl-'+uuid.uuid4().hex+'.mp4')
        item=None
        try:
            with src.open('rb') as f,dst.open('xb') as g:
                shutil.copyfileobj(f,g,256*1024)
            item=media_item(dst)
            require(item['sha']==card.digest,'Cópia de mídia incompleta.')
            if self.stop_event.is_set() or self.desired!=card:return
            s.apply(item)
            return True
        finally:
            if not item or item not in (s.record['proposed'],s.record['active']):
                try:dst.unlink(missing_ok=True)
                except OSError:pass
    def _run(self):
        try:
            with lcd.singleton('SLStudio.SingleLCD.v1','Já existe uma sessão do LCD.'):
                require(not lcd.REGISTER.exists(),'A ligação mudou.')
                d=lcd._Display()
                s=Session(d)
                if lcd.pending():
                    # Queda anterior. Só retoma uma cena conhecida se ainda for nossa.
                    if d.initial==s.record['original']:
                        s.release()
                        s=Session(d)
                    elif not s.owned(d.initial) or s.record['proposed'] is not None:
                        s.release()
                        raise Changed('Confira a cena no L-Connect antes de retomar.')
                try:
                    self._serve(s)
                finally:
                    self.phase='restoring'
                    self.status='Restaurando o GIF…'
                    self.status=s.release()
                self.phase='idle'
        except Exception as exc:
            self.phase='error'
            if lcd.pending():self.status='Restauração pendente. Confira o L-Connect e use Restaurar GIF.'
            elif isinstance(exc,(ValueError,RuntimeError)):self.status=str(exc)[:155]
            else:self.status='LCD interrompido. Verifique a mídia, a tela e o L-Connect.'
        finally:
            self.playing=None
    def _serve(self,s):
        next_change=0.
        while not self.stop_event.is_set():
            require(not lcd.REGISTER.exists(),'A ligação mudou. Confira a montagem.')
            self.wake.clear()
            card=self.desired
            if self.playing!=card:
                wait=next_change-time.monotonic()
                if wait>0:
                    self.wake.wait(wait)
                    continue
                self.phase='loading'
                self.status='Aplicando '+card.name+'…'
                if not self._select(s,card):continue
                if self.stop_event.is_set():break
                self.playing=card
                self.count+=1
                self.status=('Sensor ao vivo  ·  ' if card.kind=='sensor' else 'Reprodução  ·  ')+card.name
                self.phase='playing'
                next_change=time.monotonic()+1.35
            # Sem reenvio periódico. Só a configuração local é observada.
            if not self.wake.wait(4.) and not self.stop_event.is_set():s.check()


