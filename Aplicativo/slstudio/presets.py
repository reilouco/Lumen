"""Um ajuste de luz vira uma cópia editável do Artemis. Nunca abre o banco para gravação."""
from __future__ import annotations
from copy import deepcopy
from . import partituras as fx
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import json, os, struct, tempfile, unicodedata, uuid, zipfile

MODES=('Cores por LED','Barras musicais','Efeito animado')
START=(0,12,20,32,40,52,64)
COUNT=(12,8,12,8,12,12,20)
LANES=('Fan · interna esquerda','Fan · externa esquerda','Fan · interna direita','Fan · externa direita','Memória 1','Memória 2','Fita')
BANDS=(range(0,40),range(40,52),range(52,64),range(64,84))
ALL='1'*84
def lane(k):
    return next(i for i in range(6,-1,-1) if START[i]<=k)
def label(k):
    i=lane(k)
    return f'{LANES[i]} · {k-START[i]+1:02d}'
def safe_title(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFC',str(s))
                            if c.isprintable() and c not in '\\/:*?"<>|').split())[:48].encode('utf-8')[:168].decode('utf-8','ignore').strip(' .')

@lru_cache(maxsize=1)
def _base():
    return json.loads(Path(__file__).with_name('artemis-modelo.json').read_text(encoding='utf-8'))

def _hex(rgb):
    if not isinstance(rgb,str) or len(rgb)!=7 or rgb[0]!='#' or any(x not in '0123456789abcdefABCDEF' for x in rgb[1:]):
        raise ValueError('Use uma cor no formato #RRGGBB.')
    return int(rgb[1:],16)

def _encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))

def _uuid():
    return str(uuid.uuid4())

def _set(group,**values):
    for p in group['Properties']:
        if p['Identifier'] in values:p['Value']=_encode(values[p['Identifier']])

TUNING=('sensitivity','fall','trail','background','style','flip')
def capture(cfg):
    return tuple(cfg[k] for k in TUNING)
def response(cfg,p):
    return dict(cfg,**dict(zip(TUNING,p.tuning))) if p and p.mode==1 and p.tuning else cfg
def check_tuning(values):
    if type(values)!=tuple or len(values)!=6:raise ValueError('Ajustes das barras inválidos.')
    sens,fall,trail,bg,style,flip=values
    if (type(trail)!=bool or style not in STRIPS or
        not all(type(v)==int and lo<=v<=hi for v,lo,hi in
                ((sens,30,220),(fall,120,1100),(bg,0,100),(flip,0,127)))):
        raise ValueError('Ajustes das barras fora do intervalo permitido.')

@dataclass(frozen=True)
class Preset:
    title:str
    mode:int
    mask:str
    pixels:tuple[str,...]
    colors:tuple[str,str,str]
    effect:int=1
    intensity:int=100
    speed:int=100
    split:bool=False
    source:str='Degradê personalizado'
    tuning:tuple=()
    def __post_init__(self):
        if self.tuning:
            if self.mode!=1:raise ValueError('Só barras musicais usam ajustes de resposta.')
            check_tuning(self.tuning)
        if not safe_title(self.title):raise ValueError('Dê um nome ao perfil.')
        if (len(self.mask)!=84 or not set(self.mask)<={'0','1'} or '1' not in self.mask):raise ValueError('Escolha pelo menos um LED.')
        if (self.mode not in range(3) or self.effect not in range(1,fx.LAST+1) or self.intensity not in range(101) or self.speed not in range(401)
              or len(self.pixels)!=84 or len(self.colors)!=3):raise ValueError('Revise o ajuste de iluminação.')
        for c in (*self.pixels,*self.colors):_hex(c)
        if self.source not in SOURCES:raise ValueError('Escolha uma origem para as cores.')
    @property
    def name(self):return safe_title(self.title)
    def rgba(self):
        return b''.join(bytes.fromhex(c[1:])+bytes((255 if m=='1' else 0,)) for c,m in zip(self.pixels,self.mask))
    def packet(self,request,stamp):
        """Pedido fechado. Não transporta ZIP, script, caminho, atalho ou nome de plugin."""
        title=self.name.encode('utf-8')
        raw=bytearray(576)
        struct.pack_into('<4sIQ16s9I',raw,0,b'LXP1',request,stamp,uuid.uuid4().bytes_le,self.mode,
                         self.effect,self.intensity,self.speed,int(self.split),*map(_hex,self.colors),len(title))
        raw[72:72+len(title)]=title
        raw[240:]=self.rgba()
        return raw
    def _sets(self):
        points=[i for i,x in enumerate(self.mask) if x=='1']
        if self.mode==0 or self.split:
            for k in points:yield label(k),[k]
        elif self.mode==1:
            for i,name in enumerate(LANES):
                sub=[k for k in points if lane(k)==i]
                if sub:yield name,sub
        else:yield self.name,points
    def documents(self):
        b=_base()
        uid,fid=_uuid(),_uuid()
        c=dict(b['config'],Name=self.name,ProfileId=uid,MaterialIcon='Equalizer' if self.mode==1 else 'Palette')
        folder=dict(b['root'],Id=fid,ParentId=uid)
        layers=[]
        for i,(name,indices) in enumerate(self._sets(),1):
            layer=deepcopy(b['layer'])
            brush=deepcopy(b['brushes'][self.mode])
            if self.mode==2 and self.effect>=fx.FIRST:
                brush['BrushType']='Artemis.Plugins.Devices.SL40.TrackBrush'
            layer.update(Id=_uuid(),ParentId=fid,Order=i,Name=name,Leds=[b['leds'][k] for k in indices],LayerBrush=brush)
            _set(layer['GeneralPropertyGroup'],BrushReference=dict(LayerBrushProviderId=brush['ProviderId'],BrushType=brush['BrushType'].rsplit('.',1)[1]))
            palette=['#ff'+x[1:].lower() for x in self.colors]
            if self.mode==0:_set(brush['PropertyGroup'],Color='#ff'+self.pixels[indices[0]][1:].lower())
            elif self.mode==1:_set(brush['PropertyGroup'],Intensity=self.intensity,Color=palette[0])
            else:_set(brush['PropertyGroup'],Style=self.effect,First=palette[0],Second=palette[1],Third=palette[2],Speed=self.speed,Intensity=self.intensity)
            layers.append(layer)
        return c,dict(Id=uid,Name=self.name,IsFreshImport=False,Folders=[folder],Layers=layers)
    def archive(self):
        buf=BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            for f,doc in zip(('configuration.json','profile.json'),self.documents()):z.writestr(f,_encode(doc))
        return buf.getvalue()
    def save(self,path):
        path=Path(path)
        if path.suffix.casefold()!='.zip':raise ValueError('Escolha um arquivo .zip.')
        data=self.archive()
        from .arquivo import durable
        durable(path.absolute(),data)


ROUTES=('Música e Spotify','Só o modelo Música','Qualquer som do PC','Apenas perfis vinculados')
STRIPS=('Do centro às pontas','De uma ponta à outra','Faixas de frequência')
SOURCES=('Espectro','Cor fixa','Degradê personalizado','Ciclo de cores','No ritmo','Cores da capa','Cores do modelo',
         'Neon','Aurora','Céu de verão','Magma','Ultravioleta')
LCD_SOURCES=('Como no modelo','Mesmas cores dos LEDs',*SOURCES)
THEMES={'Neon':('#22e2d3','#816cf6','#ff72aa'),'Aurora':('#17d79b','#44dbff','#c3f4a0'),
        'Céu de verão':('#1576f9','#70ceff','#fce980'),'Magma':('#dc204e','#ff882b','#ffea86'),
        'Ultravioleta':('#5345ef','#d645fa','#ff80ba')}
def magma():
    # O desenho deriva de três amostras de lava. A faixa de luz sobe pelos
    # filetes e o âmbar atravessa a fita na base, mesmo sem áudio.
    colors=('#811309','#ff5406','#ffb336')
    return Preset('Magma',2,ALL,gradient(colors),colors,effect=8,intensity=100,speed=82)


# Os nomes são sugestões editáveis. Nunca substituir um ajuste criado pelo usuário.
@lru_cache(maxsize=1)
def _factory():
    book={}
    def add(p):
        book[p.name]=as_dict(p)
    add(magma())
    for i,(name,code,pal,duration) in enumerate(fx.TRACKS,fx.FIRST):
        add(Preset(name,2,ALL,gradient(pal),pal,effect=i))
    for title,effect,c,level,speed in (
        ('Aurora boreal',1,('#009478','#0bceb9','#8072ff'),94,69),
        ('Onda solar',2,('#82172c','#ff6705','#fff5a8'),100,122),
        ('Órbita SL',3,('#13116c','#aa23e7','#56fafa'),92,85),
        ('Confete de ouro',4,('#5e1c76','#dc5835','#ffe485'),90,88),
        ('Fôlego noturno',5,('#050d25','#285e99','#8299d5'),47,43),
        ('Vaga-lumes',6,('#055140','#04222f','#caff77'),98,85),
        ('Vinil',7,('#fa4658','#8743d7','#1b9ff5'),83,109)):
        add(Preset(title,2,ALL,gradient(c),c,effect=effect,intensity=level,speed=speed))
    for i,(title,source,tone,style,rate) in enumerate((
        ('Barras · Espectro','Espectro','Neon',0,100),
        ('Barras · Capa da música','Cores da capa','Aurora',0,100),
        ('Barras · Frequências','Degradê personalizado','Ultravioleta',2,100),
        ('Barras · Pulso','No ritmo','Magma',1,125),
        ('Barras · Ciclo','Ciclo de cores','Céu de verão',0,90),
        ('Barras · Gelo','Cor fixa','Céu de verão',1,100))):
        c=THEMES[tone] if source!='Cor fixa' else ('#69dcff',)*3
        add(Preset(title,1,ALL,gradient(c),c,speed=rate,source=source,
                   tuning=(112,315,i!=5,4,STRIPS[style],0)))
    return book

def collection():
    return deepcopy(_factory())

def with_collection(cfg):
    """Retorna uma nova configuração. Um nome já usado, até com outra caixa, é preservado."""
    book=dict(cfg['book'])
    names={k.casefold() for k in book}
    for k,item in collection().items():
        if len(book)>=120:break
        if k.casefold() not in names:book[k]=item
    return dict(cfg,book=book)

def standard(style):
    if style>=fx.FIRST:return fx.defaults(style)
    for info in _factory().values():
        if info['mode']==2 and info['effect']==style:return tuple(info['colors'])
    return THEMES['Neon']

def fresh():
    return dict(bars=True,route=ROUTES[0],source='Espectro',colors=list(THEMES['Neon']),mask=ALL,flip=0,style=STRIPS[0],
                lcd_source='Como no modelo',lcd_colors=list(THEMES['Neon']),rate=100,lcd_rate=100,
                amount=100,background=0,sensitivity=100,fall=335,trail=True,full=False,book=collection(),bindings={},pin='',auto=True,offline=True)
def as_dict(p):
    data=dict(mode=p.mode,mask=p.mask,pixels=list(p.pixels),colors=list(p.colors),effect=p.effect,intensity=p.intensity,
              speed=p.speed,split=p.split,source=p.source)
    if p.tuning:data['tuning']=list(p.tuning)
    return data
def get(title,item):
    return Preset(title,item['mode'],item['mask'],tuple(item['pixels']),tuple(item['colors']),item['effect'],item['intensity'],item['speed'],item['split'],item['source'],tuple(item.get('tuning',())))
def validate(raw):
    from .options import merge,demand,name,number,scope,rgb
    d=merge(fresh(),raw)
    demand(d['route'] in ROUTES and d['style'] in STRIPS and d['source'] in SOURCES,'Escolha uma opção de música disponível.')
    demand(d['lcd_source'] in LCD_SOURCES and len(d['lcd_colors'])==3,'Escolha as cores do LCD.')
    for c in d['lcd_colors']:rgb(c)
    for k in ('rate','lcd_rate'):number(d[k],5,300)
    demand(len(d['colors'])==3 and len(d['mask'])==84 and set(d['mask'])<={'0','1'} and '1' in d['mask'],'Escolha os LEDs da música.')
    for c in d['colors']:rgb(c)
    for k,a,b in [('flip',0,127),('amount',0,100),('background',0,100),('sensitivity',30,220),('fall',120,1100)]:number(d[k],a,b)
    demand(len(d['book'])<=120 and len(d['bindings'])<=2000,'A biblioteca de luz atingiu o limite.')
    for k,item in d['book'].items():
        name(k,48)
        demand(safe_title(k)==k and type(item) is dict and set(item)-{'tuning'}=={'mode','colors','mask','pixels','effect','intensity','speed','split','source'})
        if 'tuning' in item:demand(type(item['tuning']) is list and len(item['tuning'])==6)
        demand(type(item['pixels']) is list and type(item['colors']) is list and type(item['mask']) is str and type(item['split']) is bool)
        for t,a,b in [('mode',0,2),('effect',1,fx.LAST),('speed',0,400),('intensity',0,100)]:number(item[t],a,b)
        get(k,item)
    demand(not d['pin'] or d['pin'] in d['book'],'O perfil de luz aplicado não existe mais.')
    for k,v in d['bindings'].items():
        scope(k)
        demand(type(v) is str and v in d['book'],'Um vínculo usa um perfil de luz ausente.')
    return d
def find(d,tag,active,exe=''):
    if d['pin']:return d['pin']
    if not d['auto']:return ''
    bindings=d['bindings']
    for pid in active:
        if exe and pid+'|'+exe in bindings:return bindings[pid+'|'+exe]
        if pid in bindings:return bindings[pid]
    if exe and 'base|'+exe in bindings:return bindings['base|'+exe]
    if tag in bindings and (tag.startswith('base|') or tag.partition('|')[0] in active):return bindings[tag]
    return bindings.get('base','')
def gradient(colors,flip=0,orientation=0,along=False):
    """As posições de cada memória e filete seguem o mapa, mesmo quando a ordem dos IDs é invertida."""
    palette=[bytes.fromhex(c[1:]) for c in colors]
    def blend(t):
        j=0 if t<=.5 else 1
        f=t*2-j
        return '#'+bytes(round(a*(1-f)+b*f) for a,b in zip(palette[j],palette[j+1])).hex()
    result=[]
    for i,n in enumerate(COUNT):
        rev=((flip^orientation)>>i)&1
        if i<6:rev=not rev
        for j in range(n):
            t=(n-1-j if rev else j)/(n-1)
            if along:t=(len(result))/83
            result.append(blend(t))
    return tuple(result)

