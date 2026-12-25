"""Dados portáteis do Lumen. Sem caminhos, credenciais ou autorizações de dispositivo."""
from copy import deepcopy
from dataclasses import dataclass
import time
from . import arquivo as ar,organismo,options as op,perfis_portateis as pp,library as lib

GROUPS=('Mídias e modelos','Listas e favoritos','Perfis e indicadores','LEDs e estilos',
        'Ajustes e eventos','Aparência do mascote','Nível, XP e conquistas')
PET=('creature','nickname','skin','persona','costume','tint','level','automatic','rest','night','morning','sync_buddy')
MASCOT=5
PROGRESS=6

def buddy(data):
    g=organismo.Growth()
    g.load_record(organismo.portable_record(data))
    return g

def describe(data):
    g=buddy(data)
    return f'Nível {g.level} · {g.xp} XP · {len(g.earned)} de {len(organismo.MEDALS)} conquistas'

def positions(c,direct=None,now=None):
    """Combina a fila ao vivo com posições guardadas de listas que ainda existem."""
    from .director import signature
    now=time.monotonic() if now is None else now
    if direct is not None and direct.checkpoint is not None:
        saved=direct.checkpoint
    else:
        saved=ar.auxiliary(c.root,ar.LISTS)
    result={}
    for name,spec in c.studio['lists'].items():
        if not spec['remember']:continue
        queue=direct.queues.get(name) if direct is not None else None
        if queue and queue[0]==spec:result[name]=queue[1].snap(now)
        elif name in saved and saved[name]['id']==signature(spec):result[name]=deepcopy(saved[name])
    return result

def capture(c,growth,profiles,direct=None):
    if growth.error and not growth.target:
        raise ValueError('O progresso está protegido. Confira Recuperação antes de criar a cópia.')
    g=growth.record()
    return dict(growth=g,names=pp.index(profiles,pp.refs(c)),native={},positions=positions(c,direct),
                models=[v.id for v in lib.BUILTIN])

def check(extra,other):
    from .director import signature
    op.demand(type(extra) is dict and set(extra)=={'names','native','growth','positions','models'},
              'Informações de transferência incompatíveis.')
    organismo.portable_record(extra['growth'])
    pp.catalog(extra['names'])
    models=extra['models']
    op.demand(type(models) is list and len(models)<=3000 and
              all(type(s) is str and 0<len(s)<=100 for s in models) and len(models)==len(set(models)),
              'Índice de modelos inválido.')
    table=extra['positions']
    op.demand(type(table) is dict,'Posições das sequências inválidas.')
    ar.aux_decoder(ar.LISTS)(table)
    for n,r in table.items():
        spec=other.studio['lists'].get(n)
        op.demand(spec and spec['remember'] and set(r)=={'id','index','elapsed','order'} and
                  r['id']==signature(spec) and len(r['order'])==len(spec['items']) and
                  r['elapsed']<=spec['items'][r['order'][r['index']]][1],'Posição incompatível com a lista.')
    if len(ar.pack(table))>ar.LIMITS[ar.LISTS]:raise ValueError('Muitas posições de reprodução.')

@dataclass
class Review:
    version:int
    signature:str
    extra:dict
    needed:set
    lines:list
    details:list
    name:str
    def binding(self,profiles):
        return pp.suggest(self.needed,self.extra.get('names',{}),profiles)
    def title(self,pid):
        item=self.extra.get('names',{}).get(pid)
        return (item['name']+' / '+item['category']) if item else 'Perfil '+pid[:8]

def app_count(c):
    s=c.studio
    return len(set(s.get('applications',{})).union(s.get('keyboard',{}).get('apps',{})))

def summary(c,other,extra):
    def row(label,reader):
        return label+'    '+str(reader(c))+'  →  '+str(reader(other))
    result=[
        row('Cena padrão',lambda x:x.cards[x.base.card].name),
        row('Mídias e modelos próprios',lambda x:sum(v.user for v in x.cards.values())+len(x.studio['mix'])),
        row('Efeitos salvos',lambda x:len(x.studio['lumen']['book'])),
        row('Vínculos com o Artemis',lambda x:len(pp.refs(x))),
        row('Listas e favoritos',lambda x:len(x.studio['lists'])+len(x.stars)),
        row('Eventos',lambda x:len(x.studio['life']['rules']))]
    if app_count(c) or app_count(other):result.append(row('Por aplicativo',app_count))
    if extra:
        result.append('ZIPs nativos do Artemis    '+str(len(extra['native'])))
        missing=set(extra['models'])-{v.id for v in lib.BUILTIN}
        if missing:result.append(f'Atualize o Lumen para obter mais {len(missing)} modelos integrados.')
    return result

def attach(result,extra,selected):
    result._progress=deepcopy(extra['growth']) if extra and PROGRESS in selected else None
    result._positions=deepcopy(extra['positions']) if extra and 1 in selected else None

def check_destination(c,growth,prepared):
    if getattr(prepared,'_progress',None) is None:return
    op.demand(not growth.target or growth.target==c.archive.file(ar.LIFE),'O mascote pertence a outra biblioteca.')
    op.demand(growth.target or not c.archive.live,'Progresso atual protegido. Confira a recuperação e reabra o programa.')
    organismo.portable_record(prepared._progress)
    if growth.dirty and growth.target:
        growth.flush()
        op.demand(not growth.dirty,'O progresso atual não pôde ser salvo. Nada foi importado.')
    # Na primeira gravação, o nível local também deve poder ser recuperado.
    if not c.archive.file(ar.LIFE).exists():
        c.archive.write(ar.LIFE,growth.record(),organismo.progress)

def install_progress(c,growth,record):
    if record is None:return
    organismo.portable_record(record)
    c.archive.write(ar.LIFE,record,organismo.progress)
    growth.load_record(record)
