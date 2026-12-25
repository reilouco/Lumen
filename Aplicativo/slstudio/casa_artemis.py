"""Catálogo MQTT e troca reversível dos perfis de iluminação na API do Artemis."""
from __future__ import annotations
from dataclasses import dataclass,field
import http.client,time,unicodedata
from contextlib import closing
from uuid import UUID
from .ambient import DISPLAY_PROFILE

def text(name):
    return ' '.join(''.join(i if not unicodedata.category(i).startswith('C') else ' ' for i in str(name)).split())[:146]

def _norm(name):
    return ''.join(x for x in unicodedata.normalize('NFKD',name.casefold()) if x.isalnum())
_RESERVED=frozenset(map(_norm,('Overlays','Overlay','Sobreposições','Sobreposição','Applications','Applications & Games',
    'Apps & Games','Apps','Aplicativos','Aplicativos e jogos','Jogos','Games','Jogos e aplicativos','System',
    'Sistema','Automático','Automáticos','Automations','Automações','Jeux','Applications et jeux','Superpositions')))
def reserved(p):
    return (p.id==DISPLAY_PROFILE or _norm(p.category) in _RESERVED or
            _norm(p.name) in ('alertadetemperatura','displayledfullscreen','thermalalert'))
def permits(p,cfg):
    return (bool(p.category_id) and not reserved(p) and not p.category_suspended and not p.missing
            and p.category_id not in cfg.excluded)
@dataclass(frozen=True)
class Options:
    # Imutável depois de publicar. Nunca se resolve um índice antigo no catálogo novo.
    labels:dict=field(default_factory=dict)
    keys:dict=field(default_factory=dict)
    @classmethod
    def make(cls,entries):
        rows=[(k,text(n) or k[:20],text(t)) for k,n,t in entries]
        from collections import Counter
        counts=Counter(n.casefold() for k,n,t in rows)
        values={}
        used={'none','unknown','unavailable'}
        for key,name,group in rows:
            base=name if counts[name.casefold()]==1 else (name+' · '+group)[:200]
            label=base
            if label.casefold() in used:label=base+' · '+key[:8]
            i=2
            while label.casefold() in used:
                label=base+' · '+key[:8]+' #'+str(i)
                i+=1
            used.add(label.casefold())
            values[key]=label
        labels=dict(sorted(values.items(),key=lambda item:item[1].casefold()))
        return cls(labels,{v:k for k,v in labels.items()})

def profile_options(items,cfg):
    return Options.make((p.id,p.name,p.category) for p in items if permits(p,cfg))
def lcd_options(cards):
    return Options.make((k,c.caption,c.category) for k,c in cards.items())
def device_state(items,cfg):
    return next((p.id for p in items if p.active and permits(p,cfg)),'')
def suspend(address,pid,paused):
    # Leitor valida a origem. Não há URL, nome de arquivo ou comando vindo do MQTT.
    if not address or address[0] not in ('localhost','127.0.0.1','::1') or str(UUID(pid))!=pid:
        raise ValueError('Destino local inválido.')
    body=b'suspend=true' if paused else b'suspend=false'
    with closing(http.client.HTTPConnection(*address,timeout=1.5)) as conn:
        conn.request('POST','/profiles/suspend/'+pid,body,{'Content-Type':'application/x-www-form-urlencoded'})
        res=conn.getresponse()
        if not 200<=res.status<300:raise ValueError('O Artemis recusou a troca.')
        res.read(4096)

@dataclass
class Swap:
    """Roda na thread do observador existente. Só uma consulta extra durante uma troca estável."""
    config:object=field(repr=False)
    key:str
    label:str
    until:float
    done:bool=False
    result:str='pending'
    def run(self,reader,stop,send=suspend):
        touched=[]
        address=None
        def read():
            items=reader.read()
            if address is not None and address!=reader.address:raise ValueError()
            return {p.id:p for p in items if permits(p,self.config)}
        def change(p,paused):
            if stop.is_set() or time.monotonic()>self.until:raise TimeoutError()
            touched.append(p)
            send(address,p.id,paused)
        try:
            if stop.is_set() or time.monotonic()>self.until:
                self.result='expired';return
            before=read()
            address=reader.address
            if (self.key not in before or
                    profile_options(before.values(),self.config).labels.get(self.key)!=self.label):
                self.result='stale';return
            target=before[self.key]
            old=[p for p in before.values() if p.active and p.id!=self.key]
            if len(old)>24:
                self.result='conflict';return
            # A confirmação da nova cena vem antes de suspender a anterior.
            if target.suspended:change(target,False)
            for delay in (0.,.09,.21,.38,.55):
                if delay and stop.wait(delay):raise TimeoutError()
                current=read()
                if current[self.key].active:break
            else:
                self.result='condition'
                raise ValueError()
            for item in old:
                if item.id not in current:raise ValueError()
                if current[item.id].active:change(item,True)
            for delay in (0.,.12,.32):
                if delay and stop.wait(delay):raise TimeoutError()
                current=read()
                if current[self.key].active and all(not p.active for k,p in current.items() if k!=self.key):
                    self.result='ok'
                    return
            self.result='conflict'
            raise ValueError()
        except Exception:
            if self.result=='pending':self.result='error'
            if not touched:return
            # Restaurar apenas os GUIDs que mudamos e que ainda pertencem ao mesmo grupo.
            try:
                now=read()
                for p in reversed(touched):
                    actual=now.get(p.id)
                    if actual and p.category_id==actual.category_id and actual.suspended!=p.suspended:
                        send(address,p.id,p.suspended)
                now=read()
                if any(p.id not in now or p.suspended!=now[p.id].suspended for p in touched):
                    self.result='restore'
            except Exception:self.result='restore'
