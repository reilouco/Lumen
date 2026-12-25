"""Esquema de personalização. Os valores aqui nunca chegam ao controle de PWM."""
from __future__ import annotations
from copy import deepcopy
from uuid import UUID
import re
from .color import Tune
from . import repouso

FIELDS=('cpu','gpu','fps','load','gload','ram','used','rpm','pwm','clock','uptime','leds','down','up','free','vram','hot','watts','ms','p99')
AUDIO=('Espectro','Pulso','Vinil','Ondas','Aurora','Órbita')
FONTS=('Segoe UI','Consolas','Arial','Georgia')
LIGHTS=(-1,0,25,50,75,100)
MIX=re.compile('mix_[a-f0-9]{32}')
APP=re.compile(r'[^\\/:*?"<>|\x00-\x1f]{1,120}\.exe',re.I)
DEFAULT_ROW=[100,100,100,100,100]
ROW_NAMES=('Interna esquerda','Externa esquerda','Interna direita','Externa direita')
THEME=dict(font=FONTS[0],primary='#f3f8ff',secondary='#69e3cb',size=48,small=23,stroke=1,width=8)
MUSIC=dict(style=AUDIO[0],sensitivity=100,color='#62e5cb',accent='#bc89ff',artemis=True)
LOOK=dict(rows=[DEFAULT_ROW[:] for _ in range(4)],level=100,low=0,high=0,flash=0,delay=0,mask='')
GENERAL=dict(enter=650,leave=650,close=False,daily=False,keys=False,summary=False,summary_time=10,
             alerts=False,metric='gpu',threshold=85,hold=4,duration=6,missing=True,
             schedule=False,day=480,night=1350,day_led=100,night_led=25,day_lcd=100,night_lcd=25,
             sleep='Manter',fps=15,quick=[],recover=True,alert_color='#ffb973',clear_early=False,
             report_cpu=True,report_gpu=True,report_fps=True,start_tray=True,manual_tray=False,
             welcome='hoje',remember_size=True,reduce_motion=False,**repouso.DEFAULTS)
RULE=dict(scene='',playlist='',lcd=-1,hours=True,style='',ring=False,beat=False,score='')
LAYER=dict(kind='Dado',field='fps',text='',x=200,y=200,size=42,color='#ffffff',opacity=100,
           font=FONTS[0],stroke=1,width=9,diameter=376,show=True,caption=True)
def fresh():
    from . import rituais,presets
    return dict(v=1,rules={},looks={},masks={},lists={},mix={},styles={},general=deepcopy(GENERAL),
                music=deepcopy(MUSIC),named_music={},rates={},life=rituais.fresh(),lumen=presets.fresh())
def demand(test,reason='Personalização inválida.'):
    if not test:raise ValueError(reason)
def number(v,lo,hi):
    demand(type(v) is int and lo<=v<=hi,'Use um inteiro de '+str(lo)+' a '+str(hi)+'.')
def name(v,n=42,empty=False):
    demand(type(v) is str and (0 if empty else 1)<=len(v)<=n and v==' '.join(v.split()) and
           not any(ord(ch)<32 for ch in v),'Nome ou texto inválido. Use até '+str(n)+' caracteres.')
def rgb(v):
    demand(type(v) is str and re.fullmatch('#[a-fA-F0-9]{6}',v),'Escolha uma cor RGB, como #69e3cb.')
def merge(base,part):
    demand(type(part) is dict and part.keys()<=base.keys(),'Opção não reconhecida.')
    r={**deepcopy(base),**part}
    for k,v in base.items():demand(type(r[k]) is type(v),'Valor inválido em '+k+'.')
    return r
def scope(tag):
    name(tag,164)
    pid,sep,app=tag.partition('|')
    demand(pid=='base' or str(UUID(pid))==pid,'Identidade do perfil inválida.')
    if sep:demand(APP.fullmatch(app) and app==app.casefold(),'Informe só o nome do programa, como jogo.exe.')
def look(item):
    r=merge(LOOK,item)
    demand(len(r['rows'])==4)
    for row in r['rows']:
        demand(type(row) is list and len(row)==5)
        for v in row[:4]:number(v,0,100)
        number(row[4],50,250)
    for k,a,b in [('level',0,100),('low',0,50),('high',r['low'],80),('flash',0,100),('delay',0,95)]:number(r[k],a,b)
    return r
def style(item):
    r=merge(THEME,item)
    demand(r['font'] in FONTS)
    rgb(r['primary']);rgb(r['secondary'])
    for k,a,b in [('size',15,112),('small',9,66),('stroke',0,5),('width',1,32)]:number(r[k],a,b)
    return r
def music(item):
    r=merge(MUSIC,item)
    number(r['sensitivity'],20,250)
    demand(r['style'] in AUDIO)
    rgb(r['color']);rgb(r['accent'])
    return r
def layer(item):
    r=merge(LAYER,item)
    demand(r['kind'] in ('Dado','Texto','Anel SL','Anel','Batida','Medidor') and
           r['field'] in FIELDS and r['font'] in FONTS)
    for k,a,b in [('x',0,400),('y',0,400),('size',9,130),('opacity',0,100),('width',1,40),('stroke',0,6),('diameter',16,400)]:
        number(r[k],a,b)
    name(r['text'],54,True);rgb(r['color'])
    return r
def general(item,cards):
    demand(type(item) is dict)
    r=merge(GENERAL,{k:v for k,v in item.items() if k not in ('thermal','language')})
    if 'language' in item:
        from .idioma import CHOICES
        demand(type(item['language']) is str and item['language'] in CHOICES,'Idioma inválido.')
        if item['language']!='auto':r['language']=item['language']
    if 'thermal' in item:
        from . import termico
        r['thermal']=termico.validate(item['thermal'])
    repouso.validate(r)
    demand(not r['quiet_scene'] or r['quiet_scene'] in cards,'Escolha outra cena na rotina de repouso antes de remover esta.')
    for k,a,b in [('enter',0,15000),('leave',0,15000),('summary_time',3,90),('threshold',1,10000),
                  ('hold',1,120),('duration',2,60),('day',0,1439),('night',0,1439),('day_led',0,100),('night_led',0,100)]:
        number(r[k],a,b)
    demand(r['day']!=r['night'] or not r['schedule'],'Use horários diferentes para dia e noite.')
    demand(r['metric'] in FIELDS and r['metric'] not in ('clock','uptime'))
    rgb(r['alert_color'])
    demand(not r['summary'] or any(r[k] for k in ('report_cpu','report_gpu','report_fps')),'Escolha pelo menos um indicador para o resumo.')
    demand(r['fps'] in (5,10,12,15) and r['day_lcd'] in LIGHTS[2:] and r['night_lcd'] in LIGHTS[2:])
    demand(r['sleep'] in ('Manter','Escurecer','Pausar LCD','Apagar LCD'))
    demand(len(r['quick'])<=3 and all(type(k) is str and (k in cards or not k) for k in r['quick']),'Atalho para cena ausente.')
    demand(r['welcome'] in ('hoje','galeria','leds','perfis','luna','musica','avancado'),'Escolha a página inicial.')
    return r
def validate(data,cards):
    """Os cartões derivados só podem referenciar uma cena original. Não há ciclos."""
    r=merge(fresh(),deepcopy({k:v for k,v in data.items() if k not in ('keyboard','applications')}))
    if 'keyboard' in data:
        from .vata_cenas import validate as validate_keyboard
        r['keyboard']=validate_keyboard(deepcopy(data['keyboard']))
    demand(r['v']==1,'Versão da personalização incompatível.')
    clients=set(k for k in cards if not MIX.fullmatch(k))
    for k,maximum in [('rules',2000),('looks',2000),('masks',100),('lists',100),('mix',150),('styles',80),('named_music',50)]:
        demand(len(r[k])<=maximum,'Limite atingido em '+k+'.')
    for k,item in r['mix'].items():
        demand(MIX.fullmatch(k) and type(item) is dict and set(item)=={'name','base','layers','style'})
        name(item['name'],52)
        demand(item['base'] in clients,'O fundo da composição está ausente.')
        demand(type(item['layers']) is list and len(item['layers'])<=16,'São até 16 camadas por composição.')
        item['layers']=[layer(p) for p in item['layers']]
        demand(type(item['style']) is str and (not item['style'] or item['style'] in r['styles']),'Estilo usado por uma composição.')
    clients.update(r['mix'])
    demand(all(k in clients and type(n) is int and n in (5,10,12,15) for k,n in r['rates'].items()),'Ritmo do visor inválido ou mídia ausente.')
    r['general']=general(r['general'],clients)
    for k,items in r['masks'].items():
        name(k)
        demand(type(items) is list and len(items)==40)
        for m in items:number(m,0,100)
    for k,item in r['looks'].items():
        scope(k)
        r['looks'][k]=look(item)
        key=r['looks'][k]['mask']
        demand(not key or key in r['masks'],'Máscara em uso ou ausente.')
    for k,item in r['styles'].items():
        name(k);r['styles'][k]=style(item)
    for k,item in r['lists'].items():
        name(k)
        demand(type(item) is dict and set(item)=={'items','shuffle','remember'} and
               type(item['remember']) is bool and type(item['shuffle']) is bool and
               type(item['items']) is list and 0<len(item['items'])<=150,'Use de 1 a 150 itens em cada lista.')
        for slot in item['items']:
            demand(type(slot) is list and len(slot)==2 and slot[0] in clients,'Uma cena da lista está ausente.')
            number(slot[1],3,86400)
    for tag,item in r['rules'].items():
        scope(tag)
        only=isinstance(item,dict) and 'only_lcd' in item
        r['rules'][tag]=v=merge(dict(RULE,only_lcd=False) if only else RULE,item)
        if only and not v['only_lcd']:v.pop('only_lcd')
        demand(not v['scene'] or v['scene'] in clients,'Uma cena do perfil está ausente.')
        demand(not v['playlist'] or v['playlist'] in r['lists'],'Lista vinculada ausente.')
        demand(not v['style'] or v['style'] in r['styles'],'Estilo vinculado ausente.')
        demand(not v['score'] or v['score'] in r['named_music'],'Preset musical ausente.')
        demand(v['lcd'] in LIGHTS and not (v['scene'] and v['playlist']),'Escolha uma cena ou uma lista.')
    for k,item in r['named_music'].items():
        name(k);r['named_music'][k]=music(item)
    r['music']=music(r['music'])
    from . import rituais,presets
    r['life']=rituais.validate(r['life'],clients)
    r['lumen']=presets.validate(r['lumen'])
    if 'applications' in data:
        from .vata_cenas import exe
        apps=data['applications']
        demand(type(apps) is dict and len(apps)<=300,'Use até 300 aplicativos.')
        for key,entry in apps.items():
            demand(exe(key)==key and type(entry) is dict and set(entry)=={'lcd','led'})
            lcd,led=entry['lcd'],entry['led']
            demand(type(lcd) is str and type(led) is str and (lcd or led))
            demand(not lcd or lcd in clients,'Cena vinculada a um aplicativo. Confira a página Por aplicativo.')
            demand(not led or led=='@artemis' or led in r['lumen']['book'],
                   'Efeito vinculado a um aplicativo. Confira a página Por aplicativo.')
        if apps:r['applications']=deepcopy(apps)
    return r
def all_tags(data):
    return data['rules'].keys()|data['looks'].keys()|data.get('lumen',{}).get('bindings',{}).keys()|data.get('keyboard',{}).get('bindings',{}).keys()
def pick(data,kind,tag,default):
    items=data[kind]
    parent=tag.partition('|')[0]
    return items.get(tag,items.get(parent,items.get('base',default)))
def tweak(data,group,k,value):
    updated=deepcopy(data)
    if value is None:updated[group].pop(k,None)
    else:updated[group][k]=value
    return updated
