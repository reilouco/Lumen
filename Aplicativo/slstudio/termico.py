"""Avisos visuais do Lumen. Relógio monotônico e leituras em °C do painel existente."""
from dataclasses import dataclass
from math import cos,isfinite,tau

SOURCES=(('any','CPU ou GPU'),('cpu','Somente CPU'),('gpu','Somente GPU'),('both','CPU e GPU juntas'))
EFFECTS=(('strong','Pulso intenso'),('soft','Pulso suave'),('solid','Cor contínua'))
DEFAULTS=dict(enabled=False,source='any',cpu=80,gpu=80,delay=3,margin=4,cool=3,
              color='#ff0000',effect='strong',level=100,period=16,wake=True)
SENSORS=('cpu','gpu')
DEMO_SECONDS=6.
LOST_SECONDS=2.
GAP_SECONDS=3.

def validate(part):
    from . import options as op
    r=op.merge(DEFAULTS,part)
    op.demand(r['source'] in dict(SOURCES),'Escolha a origem do alerta.')
    op.demand(r['effect'] in dict(EFFECTS),'Escolha um efeito para o alerta.')
    for k,a,b in [('cpu',30,110),('gpu',30,110),('delay',0,120),('margin',1,20),
                  ('cool',1,60),('period',12,60),('level',10,100)]:
        op.number(r[k],a,b)
    op.rgb(r['color'])
    op.demand(max(bytes.fromhex(r['color'][1:]))>=48,'Escolha uma cor mais clara para o alerta.')
    return r

def config(g):
    return g.get('thermal',DEFAULTS)

def sensors(source):
    return (source,) if source in SENSORS else SENSORS

def valid(v):
    return float(v) if type(v) in (float,int) and isfinite(v) and 0<v<160 else None

@dataclass(frozen=True)
class Alert:
    # Pares de sensor, leitura em °C e limite. Uma leitura em falta nunca vale zero.
    rows:tuple
    start:float
    rgb:tuple
    effect:str
    period:float
    level:int
    demo:bool
    cooling:bool
    wake:bool
    @property
    def title(self):
        return ('Teste' if self.demo else 'Alerta térmico')+' · '+' + '.join(k.upper() for k,_,_ in self.rows)
    def gain(self,now):
        if self.effect=='solid':return self.level/100
        low=.20 if self.effect=='strong' else .65
        wave=(1+cos(tau*(now-self.start)/self.period))*.5
        return (low+(1-low)*wave)*self.level/100
    def color(self,now):
        gain=self.gain(now)
        return tuple(round(v*gain) for v in self.rgb)

def scene(cfg,rows,start,*,demo=False,cooling=False):
    return Alert(tuple(rows),start,tuple(bytes.fromhex(cfg['color'][1:])),cfg['effect'],
                 cfg['period']*.1,cfg['level'],demo,cooling,cfg['wake'])

def example(cfg,now):
    rows=[(k,cfg[k]+extra,cfg[k]) for k,extra in zip(sensors(cfg['source']),(6,3))]
    return scene(cfg,rows,now,demo=True)

class Point:
    def __init__(self):
        self.hot=self.cold=self.lost=None
        self.on=False
    def update(self,now,v,limit,cfg):
        if v is None:
            self.hot=self.cold=None
            if self.lost is None:self.lost=now
            if now-self.lost>=LOST_SECONDS:self.on=False
            return
        self.lost=None
        if v>=limit:
            self.cold=None
            if self.hot is None:self.hot=now
            if now-self.hot>=cfg['delay']:self.on=True
        else:
            self.hot=None
            if self.on and v<=limit-cfg['margin']:
                if self.cold is None:self.cold=now
                if now-self.cold>=cfg['cool']:self.on=False
            else:self.cold=None

class Watch:
    """Um pico de GPU não continua um pico de CPU. A prévia nunca escreve nos sensores."""
    def __init__(self):
        self.current=self.real=self.demo=None
        self.due=0.
        self.last=self.policy=None
        self.points={k:Point() for k in SENSORS}
        self.values={k:None for k in SENSORS}
    def start_demo(self,cfg,now):
        if self.real:return False
        self.demo=example(cfg,now)
        self.current=self.demo
        return True
    def cancel(self):
        self.demo=None
        self.current=self.real
    def sample(self,cfg,now,cpu,gpu):
        vs=self.values=dict(cpu=valid(cpu),gpu=valid(gpu))
        key=tuple(cfg[k] for k in ('enabled','source','cpu','gpu','delay','margin','cool'))
        if key!=self.policy or self.last is None or not 0<=now-self.last<=GAP_SECONDS:
            self.points={k:Point() for k in SENSORS}
            self.real=None
            self.policy=key
        self.last=now
        fields=sensors(cfg['source'])
        rows=[]
        if cfg['enabled']:
            for k in fields:
                point=self.points[k]
                point.update(now,vs[k],cfg[k],cfg)
                if point.on:rows.append((k,vs[k],cfg[k]))
            if cfg['source']=='both':
                # Só entrar com os dois limites sustentados ao mesmo tempo.
                if len(rows)<2 or (not self.real and not all(
                        self.points[k].hot is not None and now-self.points[k].hot>=cfg['delay'] for k in fields)):
                    rows=[]
        if rows:
            start=self.real.start if self.real else now
            cooling=not any(v is None for _,v,_ in rows) and (
                any if cfg['source']=='both' else all)(v<lim for _,v,lim in rows)
            self.real=scene(cfg,rows,start,cooling=cooling)
            self.demo=None
        else:self.real=None
        return self.select(now)
    def select(self,now):
        if self.demo and not 0<=now-self.demo.start<DEMO_SECONDS:self.demo=None
        self.current=self.real or self.demo
        return self.current
    def tick(self,a,cfg,now):
        if not cfg['enabled']:
            if self.real or self.policy is not None:
                self.real=self.policy=self.last=None
                self.due=0.
                self.points={k:Point() for k in SENSORS}
                self.values={k:None for k in SENSORS}
            return self.select(now)
        if now>=self.due or cfg!=getattr(self,'seen',None):
            self.seen=cfg.copy()
            self.due=now+.25
            try:
                data=a.input_values(panel=0,fields=sensors(cfg['source']))
                cpu,gpu=data.temp,data.gpu_temp
            except Exception:
                cpu=gpu=None
            return self.sample(cfg,now,cpu,gpu)
        return self.select(now)
