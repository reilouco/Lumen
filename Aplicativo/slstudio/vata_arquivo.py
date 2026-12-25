"""Cenas portáteis sem atalhos e uma cópia editável de cores para o Artemis."""
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import zipfile
from . import arquivo as ar,presets as ps,vata_cenas as scenes
from .vata_mapa import KEYS

def store(path,title,scene):
    file=Path(path).absolute()
    scenes.valid(file.suffix.casefold()=='.luz','Use a extensão .luz.')
    obj={'lumen':'K580-1','name':scenes.label(title),'scene':scenes.checked(scene)}
    ar.durable(file,ar.pack(obj))
def load(path):
    data=ar.parse(ar.read(Path(path).absolute(),24000))
    scenes.valid(type(data) is dict and data.keys()=={'name','scene','lumen'} and data['lumen']=='K580-1',
        'Escolha uma cena .luz do teclado.')
    return scenes.label(data['name']),scenes.checked(data['scene'])
def archive(title,pixels):
    scenes.valid(isinstance(pixels,bytes) and len(pixels)==312,'Selecione um quadro completo.')
    b=ps._base()
    name=ps.safe_title('K580 · '+title)
    uid,fid=ps._uuid(),ps._uuid()
    config=dict(b['config'],Name=name,ProfileId=uid,MaterialIcon='Keyboard',IsSuspended=True)
    folder=dict(b['root'],Id=fid,ParentId=uid)
    layers=[];groups=defaultdict(list)
    for i,k in enumerate(KEYS):
        groups[pixels[i*3:i*3+3]].append(k)
    for i,(rgb,keys) in enumerate(groups.items(),1):
        layer=deepcopy(b['layer']);brush=deepcopy(b['brushes'][0])
        title=keys[0].id if len(keys)==1 else str(len(keys))+' teclas'
        rows=[dict(LedName=k.led,DeviceIdentifier=scenes.DEVICE_ID,PhysicalLayout=1) for k in keys]
        layer.update(Id=ps._uuid(),ParentId=fid,Order=i,Name=title+'  ·  #'+rgb.hex().upper(),Leds=rows,LayerBrush=brush)
        ps._set(layer['GeneralPropertyGroup'],BrushReference=dict(LayerBrushProviderId=brush['ProviderId'],
                                                                 BrushType=brush['BrushType'].rsplit('.',1)[1]))
        ps._set(brush['PropertyGroup'],Color='#ff'+rgb.hex())
        layers.append(layer)
    doc=dict(Id=uid,Name=name,IsFreshImport=False,Folders=[folder],Layers=layers)
    buf=BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('configuration.json',ps._encode(config));z.writestr('profile.json',ps._encode(doc))
    return buf.getvalue()
def export(path,title,pixels):
    file=Path(path).absolute()
    scenes.valid(file.suffix.casefold()=='.zip','Escolha um arquivo .zip.')
    ar.durable(file,archive(title,pixels))

def store_macro(path,title,macro):
    from . import vata_macro as m
    file=Path(path).absolute()
    scenes.valid(file.suffix.casefold()=='.lmacro','Use a extensão .lmacro.')
    ar.durable(file,ar.pack({'lumen':'K580-M1','name':scenes.label(title),'macro':m.check(macro)}))
def load_macro(path):
    from . import vata_macro as m
    data=ar.parse(ar.read(Path(path).absolute(),96000))
    scenes.valid(type(data) is dict and data.keys()=={'name','macro','lumen'} and data['lumen']=='K580-M1',
        'Escolha uma macro .lmacro do Lumen.')
    return scenes.label(data['name']),m.check(data['macro'])
