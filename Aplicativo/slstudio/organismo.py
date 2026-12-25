"""Evolução local. Só totais de tempo e conquistas, sem histórico de programas ou faixas."""
from __future__ import annotations
from dataclasses import dataclass
import colorsys,random
from .rituais import COSTUMES
from .gatilhos import in_window
from . import arquivo as ar

RANKS=(0,10,40,120,300,600,1080,1800,3000,4800)
MEDALS={
    'awake':('Bom começo','5 min de atividade','active',300),
    'music':('No ritmo','10 min com Spotify','music',600),
    'pilot':('Piloto','20 min em tela cheia','game',1200),
    'sunset':('Coruja','30 min à noite','night',1800),
    'partner':('Companhia','24 horas de atividade','active',86400),
    'marathon':('Explorador','10 horas em tela cheia','game',36000),
    'disc':('Discoteca','5 horas com Spotify','music',18000)}
MOODS={'calm':'Curioso','sleep':'Dormindo','play':'Modo jogo','music':'Dançando','warm':'Com calor',
       'hello':'Boas-vindas','prize':'Celebrando','bye':'Até logo','sky':'Cometa'}
def tones(tint):
    c=tuple(x/255 for x in bytes.fromhex(tint[1:]))
    h,s,v=colorsys.rgb_to_hsv(*c)
    shade=lambda hue,sat,val:'#'+bytes(round(x*255) for x in colorsys.hsv_to_rgb(hue%1,sat,val)).hex()
    return shade(h+.125,.76,.53),shade(h,min(.86,max(.32,s)),max(.74,v)),shade(h-.128,.4,1.)

@dataclass(frozen=True)
class Buddy:
    name:str='Luna'
    mood:str='calm'
    level:int=1
    fraction:float=0.
    xp:int=0
    outfit:int=0
    persona:str='Curioso'
    tint:str='#61e1d5'
    medal:str=''
    active:int=0
    game:int=0
    music:int=0
    gone:bool=False
    @property
    def unlocked(self):return min(5,self.level)
    @property
    def colors(self):return tones(self.tint)

COUNTERS=('active','music','game','night')

def progress(doc):
    if type(doc) is not dict:raise ValueError('Progresso inválido.')
    if type(doc.get('version')) is int and doc['version']>1:raise ar.Future('Progresso de outra versão.')
    if type(doc.get('version')) is not int or doc['version']!=1:raise ValueError('Progresso inválido.')
    for k in (*COUNTERS,'visit'):
        v=doc.get(k,0 if k=='visit' else -1)
        if type(v) is not int or not 0<=v<=10**10:raise ValueError('Total inválido.')
    tails=doc.get('fractions',{})
    if (type(tails) is not dict or not tails.keys()<=set(COUNTERS) or
            any(type(x) not in (int,float) or not 0<=x<1 for x in tails.values())):
        raise ValueError('Fração de tempo inválida.')
    return doc

def portable_record(doc):
    progress(doc)
    if not doc.keys()<=set(COUNTERS)|{'version','visit','fractions'}:
        raise ValueError('Campo de progresso desconhecido.')
    return doc

class Growth:
    def __init__(self,root=None,randomizer=None):
        self.target=(root/'vida-local.json') if root else None
        self.totals=dict.fromkeys(COUNTERS,0.)
        self.earned=[]
        self.last=None
        self.dirty=False;self.save_at=0.
        self.rng=randomizer or random
        self.visit=0
        self.error=''
        self.store=ar.Archive(root) if root else None
        if self.target:
            found=self.store.load(ar.LIFE,progress,lambda _:None)
            if found.result:
                self.load_record(found.result)
            if found.readonly:self.target=None;self.error=found.notice
        if not self.visit:self.schedule()
        if self.target and found.recovered and found.fresh:
            self.dirty=True
            self.flush()
    def load_record(self,data):
        progress(data)
        tails=data.get('fractions',{})
        self.totals={k:float(data[k])+tails.get(k,0.) for k in COUNTERS}
        self.earned=[k for k,(_,_,counter,n) in MEDALS.items() if self.totals[counter]>=n]
        self.visit=data.get('visit',0)
        if not self.visit:self.schedule()
        self.last=None;self.save_at=0.;self.dirty=False;self.error=''
    def record(self):
        # Preservar o XP exato mesmo ao exportar entre dois salvamentos de 90 s.
        data=dict(version=1,visit=self.visit,**{k:int(self.totals[k]) for k in COUNTERS})
        tails={k:self.totals[k]-data[k] for k in COUNTERS if self.totals[k]!=data[k]}
        if tails:data['fractions']=tails
        return portable_record(data)
    def schedule(self):
        self.visit=int(self.totals['active'])+self.rng.randint(45*60,135*60)
    @property
    def xp(self):
        t=self.totals
        return int((t['active']+.35*t['music']+.5*t['game'])/60)
    @property
    def level(self):return sum(n<=self.xp for n in RANKS)
    def step(self,config,m,load=0):
        dt=0 if self.last is None else m.now-self.last
        if not 0<=dt<=3:dt=0
        self.last=m.now
        current=self.level
        signals=set()
        cfg=config
        is_night=in_window(cfg['night'],cfg['morning'],m.local.hour*60+m.local.minute)
        idle=m.idle>=cfg['rest']*60 and not (m.playing or m.song.playing)
        live=not idle and not m.quiet and cfg['creature']
        if live and dt:
            self.totals['active']+=dt
            if m.playing:self.totals['game']+=dt
            if m.song.playing:self.totals['music']+=dt
            if is_night:self.totals['night']+=dt
            self.dirty=True
            if self.level!=current:signals.add('level')
            for key,(_,_,counter,n) in MEDALS.items():
                if self.totals[counter]>=n and key not in self.earned:
                    self.earned.append(key)
                    signals.add('medal')
            if self.totals['active']>=self.visit:
                signals.add('rare');self.schedule()
            if signals or m.now>=self.save_at:self.flush();self.save_at=m.now+90
        persona=cfg['persona']
        tired=is_night and persona!='Noturno' and m.idle>35
        mood='calm'
        if cfg['automatic']:
            if idle or m.quiet:mood='sleep'
            elif m.playing:mood='play'
            elif m.song.playing:mood='music'
            elif load is not None and load>=80:mood='warm'
            elif tired:mood='sleep'
        tier=self.level
        progress=(self.xp-RANKS[tier-1])/(RANKS[tier]-RANKS[tier-1]) if tier<len(RANKS) else 1.
        chosen=COSTUMES.index(cfg['costume'])
        if chosen==0:chosen=min(tier,5)
        if chosen>tier:chosen=1
        stats=self.totals
        buddy=Buddy(cfg['nickname'],mood,tier,progress,self.xp,chosen-1,persona,cfg['tint'],
                    MEDALS[self.earned[-1]][0] if self.earned else '',int(stats['active']),
                    int(stats['game']),int(stats['music']),not cfg['creature'])
        return buddy,signals
    def flush(self):
        if not self.target or not self.dirty:return
        try:
            if self.target.resolve()!=self.target or self.target.is_symlink():raise ValueError()
            self.store.write(ar.LIFE,self.record(),progress)
            self.dirty=False;self.error=''
        except (OSError,ValueError):self.error='Não foi possível salvar o progresso local.'
