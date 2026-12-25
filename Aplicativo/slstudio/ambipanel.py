"""Seleção do LCD durante o Ambilight. A prévia usa dados de exemplo e não abre o USB."""
from dataclasses import replace
from datetime import datetime
import unicodedata
from . import idioma
from . import ambient,amostras,faces,instruments,layers,library,measurements,paleta,rituais as rr
from .dials import Dial
from .paisagens import border

RULE_ID=rr.AMBILIGHT_ID
DISPLAY=ambient.DISPLAY_PROFILE
ALL='Todos'
PARTS=('Dados e relógios','Composições','Paisagens','Música e mascote','Mídia')
def simple(text):
    return ''.join(v for v in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(v))
def group(card):
    if isinstance(card,library.Composition):return PARTS[1]
    if card.id in rr.SKIES:return PARTS[2]
    if card.id in ('lumi','recado','spotify','musica'):return PARTS[3]
    if card.kind=='sensor':return PARTS[0]
    return PARTS[4]
def base(card):
    return card.base if isinstance(card,library.Composition) else card
def items(c):
    result=[]
    for card in c.cards.values():
        k=base(card).id
        label=card.name
        if k=='fluidez':label+='  ·  FPS e tempo de quadro'
        elif k=='paleta':label+='  ·  Indicadores'
        tag=group(card)
        desc=base(card).description
        if k in ('fluidez','paleta'):desc+=' fps'
        if k in instruments.PANELS or k in measurements.INDEX:desc+=' '+k
        mix=c.studio['mix'].get(card.id,{})
        for it in mix.get('layers',()):
            if it.get('field') in paleta.FIELDS:desc+=' '+paleta.FIELDS[it['field']].name
        result.append((card.id,label,tag,simple(idioma.searchable(label,card.theme,desc,tag,base(card).description))))
    return sorted(result,key=lambda r:(PARTS.index(r[2]),simple(idioma.tr(r[1]))))
def listing(all_items,part=ALL,query=''):
    q=simple(query).split()
    return [(k,title) for k,title,g,text in all_items if (part==ALL or part==g) and all(t in text for t in q)]

def settings(cfg,selected,trigger,active):
    # A regra reservada conserva os ajustes avançados feitos no editor de eventos.
    rules=cfg['rules'].copy()
    old=next((x for x in rules if x['id']==RULE_ID),None)
    r=dict(old or rr.presets()[10])
    when='profile' if trigger else 'game'
    if (r['when'],r['arg'])!=(when,trigger):
        r.update(when=when,arg=trigger,scope=rr.POLICIES[0],require='',delay=0,cooldown=0,seconds=0)
    if not old or old['name'] in ('Paisagem no jogo','Ambilight no LCD'):
        r.update(name='Ambilight no LCD',delay=0,cooldown=0,seconds=0)
    r.update(enabled=bool(active),scene=selected)
    if old:rules[rules.index(old)]=r
    elif active:rules.append(r)
    return dict(cfg,sky=selected if selected in rr.SKIES else cfg['sky'],rules=rules)

class Preview:
    """Uma cena em cache. Sem leitores de jogo, GPU, som, Spotify ou vídeo."""
    def __init__(self):
        self.tag=None
        self.dial=self.poster=None
    def draw(self,c,card,cfg,scope,px,t,*,mood='play'):
        from .pages_editor import design,DEMO,EXAMPLE_STATS
        k=base(card).id
        mix=c.studio['mix'].get(card.id,{})
        theme=c.studio['styles'].get(mix.get('style'))
        if self.tag!=k:
            self.dial=Dial(k) if k in faces.MODELS else None
            self.poster=design(c,base(card)) if not self.dial and k not in instruments.PANELS else None
            self.tag=k
        v=replace(amostras.values(cfg,t,mood),times=DEMO.times,hot=DEMO.hot,vram=DEMO.vram,
                  watts=DEMO.watts,theme=theme,aligned=False)
        if k=='musica':
            from .visualizer import sample
            v=replace(v,music=sample(t,c.studio['music']))
        if k=='paleta':v=replace(v,palette=paleta.resolve(c.palettes,scope))
        elif k in measurements.INDEX:
            v=measurements.apply(v,k,measurements.resolve(k,c.indicators.get(k,{}),scope))
        now=datetime.now()
        if self.dial:img=self.dial.draw(v,px,now,t=t,stats=EXAMPLE_STATS)
        elif self.poster is not None:img=self.poster.copy()
        else:img=instruments.draw(k,v)
        if v.life.expand(k):img=border(img,px,cfg['depth'])
        if mix:img=layers.draw(img,mix['layers'],v,px,now,EXAMPLE_STATS,theme,v.music[0])
        return img
