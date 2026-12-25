"""Preferências visuais por modelo e por vínculo, sem substituir leituras de telemetria."""
from __future__ import annotations
from dataclasses import replace
from uuid import UUID
from . import faces,paleta

TEMP='temp'
LOAD='uso'
BOTH='ambos'
LABEL={TEMP:'Temperatura  °C',LOAD:'Uso  %',BOTH:'Ambos'}
SYMBOL={TEMP:'°C',LOAD:'%',BOTH:'°C + %'}
# Todos os mostradores que possuem um valor de temperatura da CPU ou GPU.
DEVICES={
    'cpu-rpm':('cpu',),'cpu':('cpu',),'gpu':('gpu',),'reator':('cpu','gpu'),
    'hiper':('gpu',),'mascote':('cpu',),'duelo':('cpu','gpu'),'lotus':('gpu',),
    'escaravelho':('gpu',),'tacometro':('cpu',),'sistema':('cpu','gpu'),'deco':('cpu',)
}
PAIR={'hiper','escaravelho','sistema','deco'}
FIXED={2:'cpu-rpm',7:'cpu',10:'gpu'}
INDEX={key:i for i,key in FIXED.items()}
INDEX.update({k:i for i,k in enumerate(faces.KEYS,faces.NATIVE) if k in DEVICES or k=='paleta'})
BY_FACE={i:k for k,i in INDEX.items()}
TITLES={'cpu-rpm':'CPU e RPM','cpu':'Núcleo','gpu':'Cobalto'}
def title(key):
    return TITLES[key] if key in TITLES else faces.MODELS[key].title
def options(key):
    return (TEMP,LOAD,BOTH) if key in PAIR else (TEMP,LOAD)
def initial(key):
    return (BOTH if key in PAIR else TEMP,)*len(DEVICES[key])
def checked(key,selection):
    if (type(selection) not in (tuple,list) or len(selection)!=len(DEVICES[key]) or
            not all(type(mode) is str and mode in options(key) for mode in selection)):
        raise ValueError('Confira as unidades de '+title(key)+'.')
    return tuple(selection)
def validate(by_model):
    if type(by_model) is not dict or not by_model.keys()<=DEVICES.keys():
        raise ValueError('Modelo de dados inválido.')
    cleaned={}
    for key,scopes in by_model.items():
        if type(scopes) is not dict or len(scopes)>2001:raise ValueError('Perfil inválido para '+title(key)+'.')
        result={}
        for scope,modes in scopes.items():
            if type(scope) is not str or (scope!=paleta.BASE and str(UUID(scope))!=scope):
                raise ValueError('Vínculo de dados inválido.')
            result[scope]=checked(key,modes)
        if result:cleaned[key]=result
    return cleaned
def resolve(key,scopes,scope):
    return scopes.get(scope,scopes.get(paleta.BASE,initial(key)))
def active(daily,key):
    return paleta.BASE if key=='cpu-rpm' else paleta.scene_scope(daily,key)
def current(daily,key):
    return resolve(key,daily.catalog.indicators.get(key,{}),active(daily,key))
def description(key,modes):
    return '   ·   '.join(d.upper()+' '+SYMBOL[m] for d,m in zip(DEVICES[key],modes,strict=True))
def apply(data,key,modes):
    return replace(data,**{d+'_mode':m for d,m in zip(DEVICES[key],modes,strict=True)})
def read(data,device):
    if getattr(data,device+'_mode',TEMP)==LOAD:
        return (data.load if device=='cpu' else data.gpu_load),'%'
    return (data.temp if device=='cpu' else data.gpu_temp),'°'
def mode(data,device,default=TEMP):
    return getattr(data,device+'_mode','') or default
