"""Cenas do K580PRO. Sem dados do fabricante, programas a executar ou entrada do teclado."""
from __future__ import annotations
from copy import deepcopy
from functools import lru_cache
import colorsys,math,re,uuid
from .vata_mapa import KEYS,INDEX,ZERO,GROUPS
from . import partituras

MODES={'solid':'Cor única','paint':'Por tecla','spectrum':'Barras de música','beat':'Pulso musical',
       'wave':'Onda','breathe':'Respiração','aurora':'Aurora','rainbow':'Arco-íris','gradient':'Degradê',
       'stars':'Constelação','artemis':'Artemis · por tecla','off':'Apagado','device':'Usar memória do teclado'}
MODES.update({'snow':'Neve ascendente','voice':'Voz · centro','stream':'Correnteza','flower':'Flor em movimento',
              'pearl':'Pérolas','moon':'Lua e nuvens','mountain':'Montanhas','rain':'Chuva de seda'})
MODES.update({'fx'+str(n):s for n,s in enumerate(partituras.NAMES,partituras.FIRST)})
PALETTES={'album':'Cores da capa','rainbow':'Espectro','personal':'Três cores','fixed':'Cor fixa'}
MUSICAL=('spectrum','beat','snow','voice','stream','flower','pearl','moon','mountain','rain')
DYNAMIC=('wave','breathe','aurora','rainbow','stars',*MUSICAL)
DEVICE_ID='K580PRO VATA-Redragon-K580RGB-PRO-Keyboard'
PAINTED='1'*104
NO_PAINT='0'*104
FPS=(30,40,50,60)
def valid(condition,reason='Ajuste de teclado inválido.'):
    if not condition:raise ValueError(reason)
def label(value):
    valid(type(value) is str and 0<len(value)<=42 and value==' '.join(value.split()) and
          all(c.isprintable() for c in value),'Use um nome de 1 a 42 caracteres.')
    return value
def exe(value):
    valid(isinstance(value,str) and value==value.strip() and
          re.fullmatch(r'[^:|\\/\x00-\x1f*?"<>]{1,140}\.exe',value,re.I),
          'Use apenas o nome do executável, como jogo.exe.')
    return value.casefold()
def scene(mode,light=80,colors=('#35e6cf','#735cff','#fb548b'),**kw):
    d=dict(mode=mode,light=light,colors=list(colors),speed=100,palette='personal',gain=115,fall=320,
           reverse=False,grid=ZERO.hex(),mask=NO_PAINT)
    d.update(kw)
    return d
def notifications():
    from .vata_eventos import defaults
    return defaults()
def fresh(game=None):
    if game is None:
        focus=set(GROUPS['WASD']+GROUPS['Setas']+GROUPS['Ações'])
        game=b''.join(b'\xff\xf2\x92' if k.id in focus else b'\x25\x26\x42' for k in KEYS)
    valid(isinstance(game,bytes) and len(game)==312)
    return dict(v=1,enabled=False,rate=40,normal='Branco suave',full='Jogo',music='Spotify',pin='',
        apps={},bindings={},scope=dict(models=False,party=False,events=False,music=False,thermal=True,rest=True),
        overrides={},alerts=notifications(),swatches=[],actions={},macros={},layers={},scenes={
        'Branco suave':scene('solid',15,('#ffffff','#92cafa','#dfbaff')),
        'Jogo':scene('paint',100,grid=game.hex(),mask=PAINTED),
        'Spotify':scene('spectrum',78,palette='album'),
        'Artemis':scene('artemis',100),
        'Onda violeta':scene('wave',80,('#321072','#aa58ff','#00e8ff')),
        'Aurora':scene('aurora',72),
        'Memória do teclado':scene('device',100),
        'Apagado':scene('off',0)})
def checked(item):
    valid(isinstance(item,dict) and set(item)==set(scene('solid')))
    valid(type(item['mode']) is str and item['mode'] in MODES and type(item['palette']) is str and item['palette'] in PALETTES)
    for k,lo,hi in [('light',0,100),('speed',10,300),('gain',20,250),('fall',80,900)]:
        valid(type(item[k]) is int and lo<=item[k]<=hi)
    valid(type(item['reverse']) is bool and type(item['colors']) is list and len(item['colors'])==3)
    for c in item['colors']:valid(type(c) is str and re.fullmatch(r'#[a-fA-F0-9]{6}',c))
    valid(type(item['grid']) is str and re.fullmatch(r'[a-fA-F0-9]{624}',item['grid']))
    valid(type(item['mask']) is str and re.fullmatch('[01]{104}',item['mask']))
    return item
def validate(raw):
    valid(isinstance(raw,dict) and raw.keys()==fresh().keys() and type(raw['v']) is int and raw['v']==1)
    valid(type(raw['enabled']) is bool and type(raw['rate']) is int and raw['rate'] in FPS)
    book=raw['scenes']
    valid(type(book) is dict and 1<=len(book)<=80,'Use de 1 a 80 cenas do teclado.')
    for name,item in book.items():label(name);checked(item)
    for k in ('normal','full','music','pin'):
        valid(type(raw[k]) is str and (raw[k] in book or k!='normal' and not raw[k]),'Cena de teclado ausente.')
    for k in ('apps','bindings'):
        entries=raw[k];valid(type(entries) is dict and len(entries)<=300)
        for tag,name in entries.items():
            valid(isinstance(tag,str) and type(name) is str and name in book)
            if k=='apps':valid(tag==exe(tag))
            else:valid(str(uuid.UUID(tag))==tag)
    from . import vata_eventos as ev,vata_macro as macro
    ev.validate(raw)
    valid(type(raw['swatches']) is list and len(raw['swatches'])<=16)
    for c in raw['swatches']:valid(type(c) is str and re.fullmatch(r'#[a-fA-F0-9]{6}',c))
    macro.validate(raw)
    return raw
def rename(cfg,old,new):
    new=label(new)
    valid(old in cfg['scenes'] and new not in cfg['scenes'],'Escolha outro nome para essa cena.')
    cfg['scenes']={new if k==old else k:v for k,v in cfg['scenes'].items()}
    for key in ('normal','full','music','pin'):
        if cfg[key]==old:cfg[key]=new
    if old in cfg['actions']:cfg['actions'][new]=cfg['actions'].pop(old)
    if old in cfg['layers']:cfg['layers'][new]=cfg['layers'].pop(old)
    for d in (cfg['apps'],cfg['bindings']):
        for k in d:
            if d[k]==old:d[k]=new
def without_scene(cfg,name):
    """Cria uma nova configuração validada. A confirmação fica a cargo da janela."""
    valid(name in cfg['scenes'],'Escolha uma cena salva.')
    valid(len(cfg['scenes'])>1,'Salve outra cena antes de excluir a última.')
    valid(name!=cfg['normal'],'Em Visão geral, escolha outra cena para Uso normal antes de excluir esta.')
    out=deepcopy(cfg)
    for tag in ('music','pin','full'):
        if out[tag]==name:out[tag]=''
    for tag in ('apps','bindings'):
        out[tag]={a:b for a,b in out[tag].items() if b!=name}
    for tag in ('scenes','actions','layers'):out[tag].pop(name,None)
    return validate(out)

def spotify_scene(cfg,name,info):
    # A cena pode estar fixa, em um .exe ou em um perfil do Artemis.
    # Outros efeitos musicais continuam disponíveis para o áudio geral.
    return info['mode'] in MUSICAL and bool(name) and (
        name==cfg.get('music') or name.casefold()=='spotify')

def music_sample(listener,now,paused=False):
    if paused:return None
    signal=listener.latest
    if (not signal or signal is getattr(listener,'silent_frame',None) or
        not 0<=now-signal[0]<.31):return None
    return signal if signal[1] or any(signal[2]) else None

def choose(cfg,app,profiles,full,playing):
    if app and app.casefold() in cfg['apps']:return cfg['apps'][app.casefold()],'Aplicativo'
    if cfg['pin']:return cfg['pin'],'Manual'
    for k in profiles:
        if k in cfg['bindings']:return cfg['bindings'][k],'Perfil do Artemis'
    if full and cfg['full']:return cfg['full'],'Tela cheia'
    if playing and cfg['music']:return cfg['music'],'Spotify em reprodução'
    return cfg['normal'],'Uso normal'

@lru_cache(maxsize=101)
def dim(v):return bytes((i*v+50)//100 for i in range(256))
@lru_cache(maxsize=192)
def rgb(palette):return tuple(bytes.fromhex(c[1:]) for c in palette)
def blend(a,b,t):
    t=min(1.,max(0.,t))
    return bytes((round(a[0]+(b[0]-a[0])*t),round(a[1]+(b[1]-a[1])*t),round(a[2]+(b[2]-a[2])*t)))
def tone(colors,u):
    a,b,c=colors
    if u<.5:return blend(a,b,u*2)
    return blend(b,c,u*2-1)
def _hue(u):return bytes(round(c*255) for c in colorsys.hsv_to_rgb(u%1,.89,1.))
_COORD=tuple(k.center for k in KEYS)
# 22 faixas da esquerda à direita. Uma tecla dupla pertence ao centro dela.
_BINS=tuple(round(x*21) for x,y in _COORD)
_Y=tuple(1-(k.y+k.h*.5-2)/21 for k in KEYS)
@lru_cache(maxsize=80)
def _row(colors,rainbow,reverse):
    return tuple(_hue(.70*x) if rainbow else tone(colors,x) for x in (tuple((21-i)/21 for i in range(22)) if reverse else tuple(i/21 for i in range(22))))
@lru_cache(maxsize=80)
def _overlay(mask,grid):
    data=bytes.fromhex(grid)
    return tuple((i*3,data[i*3:i*3+3]) for i,k in enumerate(mask) if k=='1')
@lru_cache(maxsize=2)
def _lanes(reverse):
    # Projeta as sete faixas físicas dos efeitos de gabinete sobre o teclado inteiro.
    starts=(0,12,20,32,40,52,64);sizes=(12,8,12,8,12,12,20)
    out=[]
    for x,y in _COORD:
        left=(1-x if reverse else x)*6
        a=int(left);b=a+1
        out.append((3*(starts[a]+round(y*(sizes[a]-1))),3*(starts[b]+round(y*(sizes[b]-1))),left-a))
    return tuple(out)
def rendered(info,now,*,levels=(),kick=0.,album=(),art=None):
    mode=info['mode'];light=info['light'];flip=info['reverse']
    if mode=='device':return None
    if mode=='off' or not light:return ZERO
    t=now*info['speed']*.01
    pal=tuple(info['colors'])
    if mode in MUSICAL and info['palette']=='album' and len(album)==3:pal=tuple(album)
    col=rgb(pal)
    if mode=='artemis':
        if not isinstance(art,bytes) or len(art)!=312:return None
        buf=art
    elif mode=='paint':buf=bytes.fromhex(info['grid'])
    elif mode=='solid':buf=col[0]*104
    elif mode=='gradient':
        row=_row(col,False,flip)
        buf=b''.join(row[i] for i in _BINS)
    elif mode=='breathe':
        buf=blend(bytes(3),col[0],.22+.78*(.5+.5*math.sin(1.7*t)))*104
    elif mode in MUSICAL:
        if info['palette']=='fixed':col=(col[0],)*3
        row=_row(col,info['palette']=='rainbow',flip)
        bars=levels if len(levels)==22 else (0.,)*22
        if not kick and not any(bars):
            # Sem som, só a base fixa e a pintura. Até Montanhas fica parada.
            buf=b''.join(row[i] for i in _BINS).translate(dim(14 if mode=='beat' else 4))
        elif mode=='beat':
            gain=min(100,max(0,int(14+86*max(kick,max(bars)*.6))))
            buf=b''.join(row[i] for i in _BINS).translate(dim(gain))
        elif mode not in ('spectrum','beat'):
            from .vata_eventos import music_pixels
            buf=music_pixels(mode,row,bars,kick,t,flip)
        else:
            highlights=tuple(blend(c,bytes((245,250,255)),.35) for c in row)
            out=bytearray()
            for i,y in zip(_BINS,_Y):
                v=bars[21-i if flip else i]
                power=int(max(4,min(100,50+600*(v-y)))) if v>.02 else 4
                out.extend((highlights[i] if v>.22 and abs(v-y)<.065 else row[i]).translate(dim(power)))
            buf=bytes(out)
    elif mode.startswith('fx'):
        source=partituras.frame(int(mode[2:]),pal,t)
        buf=b''.join(blend(source[a:a+3],source[b:b+3],w) for a,b,w in _lanes(flip))
    else:
        delta=-1 if flip else 1
        def pixel(i,x,y):
            if mode=='rainbow':return _hue(.86*x+.09*y-delta*.2*t)
            if mode=='stars':
                v=max(0.,math.cos(i*17.53+t*(.87+.047*(i%13))))**15
                return blend(bytes(3),col[i%3],.09+.91*v)
            phase=math.tau*(x-.31*t*delta+.11*y)
            if mode=='aurora':phase+=2*math.sin(3*y+t*.73)+.65*math.cos(6*x-1.42*t)
            return tone(col,.5+.5*math.cos(phase))
        buf=b''.join(pixel(i,x,y) for i,(x,y) in enumerate(_COORD))
    if mode!='paint' and '1' in info['mask']:
        buf=bytearray(buf)
        for offset,value in _overlay(info['mask'],info['grid']):buf[offset:offset+3]=value
        buf=bytes(buf)
    return buf if light==100 else buf.translate(dim(light))

class Equalizer:
    def __init__(self):
        self.last=0.;self.volume=[0.]*22;self.top=[.16]*22;self.low=[0.]*22
    def step(self,now,source,info):
        if not source or not 0<=now-source[0]<.31:
            if self.last:self.__init__()
            return (0.,)*22,0.
        if not self.last or not 0<=now-self.last<=1:self.__init__()
        dt=min(.12,max(.001,now-self.last));self.last=now
        _,kick,bands=source
        if len(bands)!=32:bands=(0.,)*32
        drop=dt*1000/info['fall'];fall=math.exp(-dt*.4);adapt=1-math.exp(-dt*1.25)
        gain=info['gain']*.01
        for i in range(22):
            p=i*31/21;k=int(p)
            a=bands[k];b=bands[min(31,k+1)]
            v=a+(b-a)*(p-k)
            self.top[i]=max(.12,v,self.top[i]*fall)
            self.low[i]+=(v-self.low[i])*adapt
            floor=min(self.low[i]*.72,self.top[i]*.77)
            value=.8*max(0,v-floor)/(self.top[i]-floor)+.2*v+kick*(.23 if i<5 else .035)
            self.volume[i]=min(1.,max(self.volume[i]-drop,value*gain))
        return self.volume,min(1,kick*gain)
