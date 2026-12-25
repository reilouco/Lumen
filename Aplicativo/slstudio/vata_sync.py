"""A mesma fonte de luz do gabinete, reprojetada na geometria ANSI."""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from . import vata_cenas as scenes

@dataclass(frozen=True)
class Shared:
    group:str
    title:str
    start:float
    kind:str
    value:object
    amount:int
    @property
    def musical(self):return self.kind=='music'
    @property
    def moving(self):return self.kind!='pixels'

def included(cfg,group,title,why,draft=None,preview=False):
    """O veto ou a inclusão individual vence a preferência herdada.

    None consulta o ajuste salvo. -1 escolhe o grupo, inclusive se o
    rascunho do editor estiver removendo uma exceção já salva.
    """
    if why=='Aplicativo':return False
    choice=cfg['overrides'].get(group+'/'+title,-1) if draft is None else draft
    if choice!=-1:return choice is True
    return cfg['scope'][group] and (preview or why in ('Uso normal','Spotify em reprodução'))

def select(s,cfg,now,why):
    # O compositor já verificou alerta, repouso e prévia exclusiva do teclado.
    if why=='Aplicativo':return None
    mix=s.mix
    testing=bool(mix.preview_preset)
    draft=getattr(mix,'preview_keyboard',None) if testing else None
    festival=mix.festival
    # Uma regra só para o gabinete não deve trocar o teclado que segue
    # uma festa. A participação do teclado continua sendo a da própria festa.
    if getattr(getattr(s,'direct',None),'app_led',''):
        act=getattr(getattr(s.life,'current',None),'action',None)
        if not (act and act.rule.get('holiday') and act.alive(now)):return None
        life=s.life.cfg
        if not life['enabled'] or not life['lights'] or not life['intensity']:return None
        from . import festas
        k=act.rule['scene'];d=festas.details(life,k,act)
        festival=(k,d,act.start,d['amount']*life['intensity']*.01,False,act.end or now+1)
    if festival and now<festival[-1]:
        k,d,start,amount,_,_=festival
        if k!='@track':
            if k=='glitch':
                if included(cfg,'models','Glitch',why):return Shared('models','Glitch',start,'glitch',None,round(amount))
            else:
                from . import festas
                action=getattr(getattr(getattr(s,'life',None),'current',None),'action',None)
                manual=bool(action and action.demo and action.start==start and action.rule.get('scene')==k)
                choice=action.rule.get('party_keyboard') if manual else None
                if not included(cfg,'party',k,why,choice,manual):return None
                return Shared('party',festas.DAYS[k].title,start,'party',(k,d),round(amount))
            return None
        preset=d[0]
        if included(cfg,'models',preset.name,why,draft,testing):
            return Shared('models',preset.name,start,'fx',(preset.effect,tuple(preset.colors),preset.speed),round(amount))
        return None
    p=mix.active
    if p.flags&(1|2|16|32) and (mix.preview_preset or mix.from_book or p.flags&1):
        ps=mix.preview_preset or mix.from_book
        name=ps.name if ps else 'Barras musicais'
        group='models' if ps else 'music'
        if not included(cfg,group,name,why,draft,testing):return None
        if p.flags&1:return Shared(group,name,0.,'music',p,p.strength)
        if p.flags&16:return Shared(group,name,0.,'fx',(p.effect,tuple(p.palette),p.speed),p.strength)
        if ps and ps.mode==0:return Shared(group,name,0.,'pixels',p.pixels,100)
    signal=s.life.keyboard_light
    if signal:
        name,effect,start,amount,pal=signal
        if included(cfg,'events',name,why):
            return Shared('events',name,start,'fx',(effect,tuple(pal),100),round(amount))
    return None

@lru_cache(maxsize=24)
def _strip(rgba):
    out=bytearray(len(rgba)//4*3)
    for i in range(3):out[i::3]=rgba[i::4]
    return bytes(out)
def _project(source):
    return b''.join(scenes.blend(source[a:a+3],source[b:b+3],w) for a,b,w in scenes._lanes(False))
@lru_cache(maxsize=24)
def _photo(rgba):
    return _project(b''.join(rgba[i:i+3] if rgba[i+3] else bytes(3) for i in range(0,336,4)))
def render(shared,now,levels,kick):
    t=max(0.,now-shared.start)
    amount=max(0,min(100,shared.amount));data=shared.value
    if shared.kind=='party':
        from . import festas,festa_luz
        key,d=data
        count=festas.midnight(d,festas.datetime.now()) if key==festas.NEWYEAR else 0
        return _strip(festa_luz.frame(key,t,amount,d['color'],'keyboard',count))
    if shared.kind=='glitch':
        from . import glitch
        return _project(_strip(glitch.frame(now,amount)))
    if shared.kind=='pixels':return _photo(data)
    if shared.kind=='music':
        info=scenes.scene('spectrum',amount,data.tones(now,kick),reverse=bool(data.flip))
        return scenes.rendered(info,now,levels=levels,kick=kick)
    from . import solo,partituras
    effect,pal,speed=data
    if effect>=partituras.FIRST:
        if effect==9 and speed==100:t=now
        return _project(partituras.frame(effect,pal,t*speed*.01,amount))
    return solo.effect(104,scenes.PAINTED,pal,effect,t*speed*.01,amount,kick)
