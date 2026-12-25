"""Intercâmbio dos vínculos do Lumen e cópias nativas de leitura do Artemis."""
from __future__ import annotations
from collections import defaultdict
from contextlib import closing
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from uuid import UUID
import hashlib,json,os,re,sqlite3,tempfile,unicodedata,zipfile
from PIL import Image
from slguard.local import unique_keys
from . import arquivo as ar, options as op, profiles as pr, paleta

DATABASE=pr.PORT_FILE.parent/'artemis.db'
MAX_PROFILE=32*1024*1024
MAX_BUNDLE=512*1024*1024

def require_id(pid):
    try:
        if str(UUID(pid))==pid:return pid
    except (ValueError,TypeError,AttributeError):pass
    raise ValueError('Identificador de perfil inválido.')

def refs(c):
    ids=set(c.links)|{k.partition('|')[0] for k in op.all_tags(c.studio)}|set(c.palettes)
    for scopes in c.indicators.values():ids.update(scopes)
    for rule in c.studio['life']['rules']:
        if rule['when'] in ('profile','leave'):ids.add(rule['arg'])
        if rule['require']:ids.add(rule['require'])
    return ids-{'base',paleta.BASE}

def meta(p):
    return {'name':p.name,'category':p.category}

def index(profiles,needed):
    return {p.id:meta(p) for p in profiles.items if p.id in needed}

def catalog(names):
    op.demand(type(names) is dict and len(names)<=12000,'Índice de perfis inválido.')
    for pid,v in names.items():
        require_id(pid)
        op.demand(type(v) is dict and set(v)=={'name','category'},'Metadados de perfil inválidos.')
        for k,size in [('name',110),('category',80)]:
            op.demand(type(v[k]) is str and len(v[k])<=size and not any(ord(ch)<32 for ch in v[k]),'Nome de perfil inválido.')
    return names

def normalize(s):
    return ' '.join(unicodedata.normalize('NFC',s).casefold().split())

def suggest(needed,names,profiles):
    # Reservar os IDs exatos antes de propor nomes. Nunca adivinhar entre homônimos.
    if not profiles.valid:return {}
    present={p.id for p in profiles.items}
    result={pid:pid for pid in needed if pid in present}
    taken=set(result)
    for exact in (True,False):
        targets=defaultdict(list)
        sources=defaultdict(list)
        def identity(v):
            return (normalize(v['name']),normalize(v['category']) if exact else '')
        for p in profiles.items:targets[identity(meta(p))].append(p.id)
        for pid in needed:
            if pid in names:sources[identity(names[pid])].append(pid)
        for key,ids in sources.items():
            dest=targets[key]
            if not key[0] or len(ids)!=1 or len(dest)!=1:continue
            if ids[0] not in result and dest[0] not in taken:
                result[ids[0]]=dest[0]
                taken.add(dest[0])
    return result

def validate_map(needed,mapping):
    op.demand(type(mapping) is dict and mapping.keys()<=set(needed),'Reveja os vínculos do Artemis.')
    selected=[require_id(mapping.get(pid,pid)) for pid in needed]
    op.demand(len(selected)==len(set(selected)),'Dois perfis apontam para o mesmo destino. Escolha um perfil diferente para cada um.')

def translate(doc,needed,mapping):
    validate_map(needed,mapping)
    out=deepcopy(doc)
    def tag(k):
        pid,sep,app=k.partition('|')
        return mapping.get(pid,pid)+sep+app
    def keys(d,k):
        if k in d:d[k]={tag(pid):v for pid,v in d[k].items()}
    keys(out,'links');keys(out,'paleta')
    for key in out.get('indicadores',{}):keys(out['indicadores'],key)
    st=out.get('studio',{})
    keys(st,'rules');keys(st,'looks');keys(st.get('lumen',{}),'bindings');keys(st.get('keyboard',{}),'bindings')
    for rule in st.get('life',{}).get('rules',[]):
        if rule['when'] in ('profile','leave'):rule['arg']=mapping.get(rule['arg'],rule['arg'])
        if rule.get('require'):rule['require']=mapping.get(rule['require'],rule['require'])
    return out

def member(pid):
    return 'Artemis/'+require_id(pid)+'.zip'

def check_entry(item,limit):
    op.demand(item and item.filename==item.orig_filename and item.compress_type==zipfile.ZIP_STORED
              and not item.flag_bits&1 and 0<item.file_size==item.compress_size<=limit and not item.is_dir(),
              'Formato de perfil não reconhecido.')

def check_profile(pid,config,profile,icon):
    # Ler apenas os documentos de dados. Nenhum efeito, vínculo externo ou código é executado.
    c=json.loads(config.decode('utf-8-sig'),object_pairs_hook=unique_keys)
    p=json.loads(profile.decode('utf-8-sig'),object_pairs_hook=unique_keys)
    op.demand(type(c) is dict and type(p) is dict and str(UUID(c['ProfileId']))==pid==str(UUID(p['Id']))
              and type(c['Name']) is str and type(p.get('Layers')) is list and type(p.get('Folders')) is list,
              'Os dados de um perfil do Artemis não conferem.')
    if icon:
        op.demand(len(icon)<=4_000_000,'Ícone do Artemis muito grande.')
        with Image.open(BytesIO(icon),formats=['PNG']) as im:
            op.demand(max(im.size)<=4096,'Ícone do Artemis inválido.')
            im.verify()
    return c['Name'][:110]

def checked_zip(pid,blob,digest,name):
    op.demand(len(blob)<=MAX_PROFILE and hashlib.sha256(blob).hexdigest()==digest,'Cópia de perfil do Artemis divergente.')
    with zipfile.ZipFile(BytesIO(blob)) as z:
        files=z.namelist()
        op.demand(len(files)==len(set(files)) and {'configuration.json','profile.json'}<=set(files)
                  <={'configuration.json','profile.json','icon.png'},'Arquivo desconhecido no perfil do Artemis.')
        for i in z.infolist():check_entry(i,4_000_000 if i.filename=='icon.png' else MAX_PROFILE)
        title=check_profile(pid,z.read('configuration.json'),z.read('profile.json'),z.read('icon.png') if 'icon.png' in files else b'')
        op.demand(title==name,'O nome do perfil do Artemis mudou.')
    return blob

def capture(z,names,stop,db=None):
    """O banco do Artemis só é aberto em modo de leitura. Só duas tabelas de perfis."""
    path=ar.regular(Path(db) if db is not None else DATABASE)
    op.demand(path.is_file(),'Banco do Artemis ausente. Desmarque a cópia dos ZIPs para exportar só o Lumen.')
    digests={};total=0
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2)) as conn:
            conn.execute('PRAGMA query_only=ON')
            rows=conn.execute('''SELECT c.ProfileConfiguration,c.Profile,c.Icon,p.Name
                FROM ProfileContainers c LEFT JOIN ProfileCategories p ON c.ProfileCategoryId=p.Id COLLATE NOCASE
                ORDER BY c.Id''')
            for conf,data,icon,category in rows:
                if stop and stop.is_set():raise ValueError('Exportação cancelada.')
                op.demand(len(digests)<2000 and type(conf) is str and type(data) is str,'Formato do Artemis incompatível.')
                config=conf.encode('utf8');profile=data.encode('utf8')
                pid=str(UUID(json.loads(conf,object_pairs_hook=unique_keys)['ProfileId']))
                op.demand(pid not in digests and len(config)+len(profile)+len(icon or b'')<MAX_PROFILE,'Perfil repetido ou muito grande.')
                title=check_profile(pid,config,profile,icon)
                stream=BytesIO()
                with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_STORED) as sub:
                    sub.writestr('configuration.json',config)
                    sub.writestr('profile.json',profile)
                    if icon:sub.writestr('icon.png',icon)
                raw=stream.getvalue();total+=len(raw)
                op.demand(total<=MAX_BUNDLE and len(raw)<=MAX_PROFILE,'Os perfis do Artemis excedem o limite.')
                names[pid]=dict(name=title,category=(category or '')[:80])
                z.writestr(member(pid),raw)
                digests[pid]=hashlib.sha256(raw).hexdigest()
    except (sqlite3.Error,KeyError,AttributeError,TypeError,UnicodeError) as exc:
        raise ValueError('Não foi possível ler os perfis do Artemis. Para exportar só o Lumen, desmarque a cópia dos ZIPs.') from exc
    return digests

def entries(z,extra):
    native=extra['native']
    op.demand(type(native) is dict and len(native)<=2000 and native.keys()<=extra['names'].keys(),'Índice de ZIPs incompleto.')
    files=set();total=0
    for pid,checks in native.items():
        op.demand(type(checks) is str and re.fullmatch('[a-f0-9]{64}',checks),'Assinatura do perfil inválida.')
        fname=member(pid)
        item=z.getinfo(fname)
        check_entry(item,MAX_PROFILE)
        total+=item.file_size;files.add(fname)
    op.demand(total<=MAX_BUNDLE,'O conjunto de perfis é grande demais.')
    return files

def read_profile(z,extra,pid):
    return checked_zip(pid,z.read(member(pid)),extra['native'][pid],extra['names'][pid]['name'])

def safe_name(t):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',t).strip(' .')[:68].rstrip(' .') or 'Perfil'

def write_profiles(z,extra,parent,stop=None):
    """Uma pasta nova e só ZIPs conferidos. A pessoa decide o que importar no Artemis."""
    parent=Path(parent).absolute()
    op.demand(parent.is_dir() and parent.resolve()==parent and not parent.is_symlink(),'Escolha uma pasta local.')
    op.demand(extra['native'],'Este arquivo não contém os ZIPs do Artemis.')
    entries(z,extra)
    destination=parent/'Perfis do Artemis'
    for i in range(2,10000):
        if not destination.exists() and not destination.is_symlink():break
        destination=parent/('Perfis do Artemis '+str(i))
    op.demand(not destination.exists() and not destination.is_symlink(),'Escolha uma pasta livre.')
    with tempfile.TemporaryDirectory(dir=parent,prefix='.lumen-') as tmp:
        folder=Path(tmp)/'perfis'
        folder.mkdir()
        for idx,pid in enumerate(extra['native'],1):
            if stop and stop.is_set():raise ValueError('Operação cancelada.')
            meta_=extra['names'][pid]
            filename=f"{idx:03} - "+safe_name(meta_['category'])[:28]+' - '+safe_name(meta_['name'])+'.zip'
            data=read_profile(z,extra,pid)
            with (folder/filename).open('xb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
        if stop and stop.is_set():raise ValueError('Operação cancelada.')
        op.demand(not destination.exists() and not destination.is_symlink(),'A pasta de destino mudou.')
        folder.rename(destination)
    return destination
