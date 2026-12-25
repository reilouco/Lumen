"""Conteúdo da área útil de Paleta do jogo. O anel pertence ao mostrador."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite
from uuid import UUID
from .gauges import Gauges, Stats

# As chaves são estáveis. Ordem de exibição e identidade do perfil são independentes.
DEFAULT=('fps','cpu','gpu')
MAXIMUM=4
BASE='padrao'

@dataclass(frozen=True)
class Field:
    name:str
    label:str
    unit:str
    color:str
    source:str=''

ICE='#80e1ff'
MINT='#64f2d3'
LILAC='#c2abff'
PEACH='#ffb68a'
WHITE='#f6faf8'
MISSING='#8491a8'
DIVIDER='#39415b'
DOT='#a996f2'

FIELDS={
    'cpu':    Field('CPU  ·  °C','CPU','°C',ICE),
    'gpu':    Field('GPU  ·  °C','GPU','°C',PEACH,'gpu'),
    'fps':    Field('FPS do jogo','FPS','',MINT,'fps'),
    'load':   Field('Uso da CPU','CPU','%',ICE),
    'gload':  Field('Uso da GPU','GPU','%',PEACH,'gpu'),
    'ram':    Field('RAM  ·  %','RAM','%',LILAC),
    'used':   Field('RAM  ·  GiB','RAM','GiB',LILAC,'mem'),
    'rpm':    Field('Giro da fan','RPM','',MINT),
    'pwm':    Field('PWM da fan','PWM','%',MINT),
    'clock':  Field('Relógio','HORA','',ICE),
    'uptime': Field('Tempo ligado','SESSÃO','',LILAC,'mem'),
    'leds':   Field('Quadros LED','LED','q/s',LILAC),
    'down':   Field('Download','REDE ↓','MiB/s',ICE,'net'),
    'up':     Field('Upload','REDE ↑','MiB/s',MINT,'net'),
    'free':   Field('Disco livre','LIVRE','GiB',PEACH,'disk'),
    'vram':   Field('VRAM  ·  MB','VRAM','MB',LILAC,'amd'),
    'hot':    Field('Ponto quente','HOT','°C',PEACH,'amd'),
    'watts':  Field('Chip da GPU','GPU','W',MINT,'amd'),
    'ms':     Field('Quadro  ·  ms','QUADRO','ms',ICE,'times'),
    'p99':    Field('P99  ·  30 s','P99','ms',LILAC,'times'),
}
PRESETS=(('Só CPU',('cpu',)),('CPU e GPU',('cpu','gpu')),('Jogo',DEFAULT),
         ('Sistema',('cpu','gpu','load','ram')))

def fields(selection):
    if (type(selection) not in (tuple,list) or not 1<=len(selection)<=MAXIMUM or
            not all(type(k) is str and k in FIELDS for k in selection) or len(set(selection))!=len(selection)):
        raise ValueError('Escolha de um a quatro dados diferentes para a Paleta do jogo.')
    return tuple(selection)

def validate(scopes):
    if type(scopes) is not dict or len(scopes)>2001:
        raise ValueError('Seleção da Paleta do jogo inválida.')
    output={}
    for key,order in scopes.items():
        if type(key) is not str or (key!=BASE and str(UUID(key))!=key):
            raise ValueError('Perfil inválido para a Paleta do jogo.')
        output[key]=fields(order)
    return output

def resolve(scopes,key=BASE):
    return scopes.get(key,scopes.get(BASE,DEFAULT))

def base_key(daily):
    key=daily.choice.card
    if isinstance(key,str) and key.startswith('mix_'):
        return daily.catalog.studio['mix'].get(key,{}).get('base',key)
    return key
def scene_scope(daily,key):
    if daily.manual or base_key(daily)!=key:return BASE
    director=getattr(daily,'director',None)
    action=getattr(director,'event',None)
    if action and action.rule.get('scene')==daily.choice.card:
        from .rituais import AMBILIGHT_ID
        if action.rule['id']==AMBILIGHT_ID:
            from .ambient import DISPLAY_PROFILE
            return action.rule['arg'] if action.rule['when']=='profile' else DISPLAY_PROFILE
    return daily.owner.id if daily.owner else BASE
def current(daily):
    scope=scene_scope(daily,'paleta')
    return resolve(daily.catalog.palettes,scope)

def sources(order):
    return {FIELDS[k].source for k in order} - {''}

def summary(order):
    return '   ·   '.join(FIELDS[k].name.replace('  ·  ',' ') for k in order)

class Extras:
    """Os grupos opcionais têm intervalos próprios. Trocar a seleção não força consultas por quadro."""
    def __init__(self):
        self.readers={}
    def read(self,order,clock):
        groups=sources(order)
        value=Stats()
        for source in ('mem','net','disk'):
            if source not in groups:continue
            if source not in self.readers:self.readers[source]=Gauges()
            data=self.readers[source].read(source,clock)
            if source=='mem':value=data
            elif source=='net':value=replace(value,down=data.down,up=data.up)
            else:value=replace(value,disk_total=data.disk_total,free=data.free,volume=data.volume)
        return value

def reading(key,v,stats,now):
    if key=='clock':return now.strftime('%H:%M')
    if key=='uptime':
        if stats.uptime is None or not isfinite(stats.uptime) or stats.uptime<0:return None
        h,m=divmod(int(stats.uptime//60),60)
        return f'{h:d}:{m:02d}' if h<100 else f'{h//24}d {h%24}h'
    if key=='used':
        if stats.total is None or stats.available is None:return None
        n=stats.total-stats.available
    elif key in ('down','up','free'):n=getattr(stats,key)
    elif key in ('vram','watts','hot','ms','p99'):n=getattr(v,key,None)
    else:
        n=getattr(v,{'cpu':'temp','gpu':'gpu_temp','fps':'game_fps','load':'load','gload':'gpu_load',
                     'ram':'memory','rpm':'rpm','pwm':'pwm','leds':'fps'}[key],None)
    if n is None or not isfinite(n) or n<0 or (key in ('fps','leds','gpu','cpu') and n<=0):return None
    if key in ('used','down','up','free','ms','p99') and n<99.95:
        if 0<n<.05:return '<0,1'
        return f'{n:.1f}'.replace('.',',')
    return str(round(n))

@dataclass(frozen=True)
class Cell:
    key:str
    text:str|None
    @property
    def spec(self):return FIELDS[self.key]

def cells(order,v,stats,now):
    return tuple(Cell(k,reading(k,v,stats,now)) for k in order)

def _item(f,item,x,y,style):
    # Área segura do anel de raio 132 px. Cada linha cabe em sua corda.
    field=item.spec
    active=item.text is not None
    value=item.text if active else '—'
    accent=field.color if active else MISSING
    label=field.label+('  '+field.unit if field.unit else '')
    number=WHITE if active else MISSING
    if style=='single':
        # O valor continua no centro geométrico para unidades e números de qualquer largura.
        f.text(200,121,field.label,26,accent,'mono',151)
        f.text(200,200,value,119,number,'digits',222)
        if field.unit:
            f.text(200,281,field.unit,29,accent,'digits',146)
        else:
            f.d.line((175,280,225,280),DIVIDER,2)
            f.circle(200,280,4,accent)
    elif style=='half':
        f.text(x,y-31,label,20,accent,'mono',151)
        f.text(x,y+13,value,59,number,'digits',184)
    elif style=='hero':
        f.text(x,114,label,20,accent,'mono',143)
        f.text(x,166,value,83,number,'digits',205)
    elif style=='small':
        f.text(x,y-23,label,16,accent,'mono',94)
        f.text(x,y+11,value,42,number,'digits',89)
    elif style=='compact':
        f.text(x,y-31,label,20,accent,'mono',95)
        f.text(x,y+13,value,59,number,'digits',96)

def paint(f):
    order=f.v.palette
    items=cells(order,f.v,f.info,f.now)
    n=len(items)
    def rule(y,w):
        f.d.line((200-w,y,200+w,y),DIVIDER,2)
        f.circle(200,y,3,DOT)
    if n==1:
        _item(f,items[0],200,200,'single')
    elif n==2:
        rule(200,88)
        for item,y in zip(items,(148,256)):_item(f,item,200,y,'half')
    elif n==3:
        if items[0].text is None and (items[1].text or items[2].text):
            # Sem jogo, dispensar o traço gigante. O par continua nas mesmas colunas.
            for item,x in zip(items[1:],(146,254)):_item(f,item,x,181,'compact')
            f.d.line((200,139,200,220),DIVIDER,2)
            rule(239,80)
            spec=items[0].spec
            f.text(200,268,(spec.label+' '+spec.unit).strip()+'   —',22,MISSING,'mono',152)
        else:
            _item(f,items[0],200,161,'hero')
            rule(217,94)
            f.d.line((200,229,200,282),DIVIDER,2)
            for item,x in zip(items[1:],(149,251)):_item(f,item,x,257,'small')
    else:
        f.d.line((200,119,200,281),DIVIDER,2)
        rule(200,98)
        for item,(x,y) in zip(items,((150,155),(250,155),(150,248),(250,248))):
            _item(f,item,x,y,'small')
