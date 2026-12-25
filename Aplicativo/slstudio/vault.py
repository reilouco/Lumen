"""Pacotes visuais locais. O leitor nunca extrai diretórios, scripts nem parâmetros de serviço."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import asdict,dataclass
from contextlib import contextmanager
import hashlib,json,os,tempfile,zipfile,shutil
from pathlib import Path
from slguard.local import unique_keys
from . import library as lib, options as op, assets, arquivo as ar, reserva_midia as mid
from . import perfis_portateis as pp,portavel as travel
from .color import Tune
from .media import clip_length
from PIL import Image

GROUPS=('Mídias e composições','Listas e favoritos','Perfis e dados','Iluminação e estilo','Preferências visuais')
VISUAL=('cards','base','links','follow','slots','cycling','stars','paleta','indicadores','studio')
LIMIT=6*1024**3

def visual(c):
    doc=c.document()
    return {k:doc[k] for k in VISUAL if k in doc}

def photo(c):
    return {'version':1,**visual(c),'tray':True,'resume_leds':False,'resume_lcd':False}
def validate(doc,root):
    test=lib.Catalog(root,load=False)
    test._decode({'version':1,'tray':True,'resume_leds':False,'resume_lcd':False,**doc})
    return test

def export(c,tune,light,path,stop=None,*,transfer=None,native=False,db=None):
    """Pacote de dados da biblioteca. ZIPs do Artemis exigem uma escolha explícita."""
    p=Path(path).absolute()
    op.demand(p.suffix.lower()=='.slpack' and p.resolve()==p and not p.is_symlink(),'Use um arquivo .slpack.')
    op.demand(p.parent.is_dir(),'Pasta inexistente.')
    package={'sl':1,'collection':visual(c),'tune':asdict(tune),'lcd':light,'files':{}}
    op.demand(not native or transfer is not None,'Selecione um pacote de transferência.')
    if transfer is not None:
        extra=deepcopy(transfer)
        package.update(sl=2,transfer=extra)
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix='.sl-',delete=False) as t:tmp=Path(t.name)
    try:
        total=0
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_STORED) as target:
            for card in tuple(c.cards.values()):
                if not card.user:continue
                video=card.checked(c.root)
                for f in (video,video.with_suffix('.png')):
                    if stop and stop.is_set():raise ValueError('Exportação cancelada.')
                    if f.suffix=='.png' and not f.is_file():continue
                    op.demand(f.resolve()==f and not f.is_symlink(),'Mídia fora da biblioteca.')
                    blob=ar.read(f,32_000_000 if f==video else 2_000_000)
                    total+=len(blob)
                    op.demand(total<=LIMIT,'O pacote deve ter no máximo 6 GiB.')
                    package['files'][f.name]=ar.sha(blob)
                    op.demand(f!=video or package['files'][f.name]==card.digest,'Uma mídia mudou durante a exportação.')
                    target.writestr(f.name,blob)
                    del blob
            if transfer is not None:
                extra['native']=pp.capture(target,extra['names'],stop,db) if native else {}
                travel.check(extra,c)
            index=json.dumps(package,ensure_ascii=False,allow_nan=False).encode()
            op.demand(len(index)<=MAX_INDEX,'Índice do pacote muito grande.')
            target.writestr('conteudo.json',index)
        if stop and stop.is_set():raise ValueError('Exportação cancelada.')
        with zipfile.ZipFile(tmp) as z:parse(z,c.root)
        with tmp.open('rb+') as finished:os.fsync(finished.fileno())
        if stop and stop.is_set():raise ValueError('Exportação cancelada.')
        ar._replace(tmp,ar.regular(p))
        return len(extra['native']) if transfer is not None else 0
    finally:tmp.unlink(missing_ok=True)

MAX_INDEX=10_000_000

def parse(z,root):
    try:return _parse(z,root)
    except (AttributeError,KeyError,IndexError,TypeError,OverflowError,UnicodeError,RecursionError,json.JSONDecodeError,
            zipfile.BadZipFile) as exc:
        raise ValueError('O pacote está incompleto ou tem um formato incompatível.') from exc

def _parse(z,root):
    items=z.infolist()
    op.demand(1<=len(items)<=6001 and len({i.filename for i in items})==len(items),'Índice do pacote inválido.')
    op.demand(sum(i.file_size for i in items)<=LIMIT+MAX_INDEX+pp.MAX_BUNDLE,'Pacote muito grande.')
    for item in items:
        op.demand(item.compress_type==zipfile.ZIP_STORED and item.file_size==item.compress_size and not item.flag_bits&1
                  and item.filename==item.orig_filename and not item.is_dir(),'Formato não suportado.')
    op.demand(z.getinfo('conteudo.json').file_size<=MAX_INDEX,'Índice muito grande.')
    obj=ar.parse(z.read('conteudo.json'))
    keys={'sl','collection','files','tune','lcd'}
    if obj['sl']==2:keys.add('transfer')
    op.demand(set(obj)==keys and type(obj['sl']) is int and obj['sl'] in (1,2),'Versão de pacote incompatível. Atualize o Lumen.')
    doc=obj['collection']
    op.demand(type(doc) is dict and doc.keys()<=set(VISUAL),'O pacote contém opções incompatíveis.')
    other=validate(doc,root)
    native=set()
    if 'transfer' in obj:
        travel.check(obj['transfer'],other)
        native=pp.entries(z,obj['transfer'])
    tune=Tune(**obj['tune'])
    op.demand(type(obj['lcd']) is int and obj['lcd'] in op.LIGHTS[1:],'Brilho inválido.')
    expected={k for k,v in other.cards.items() if v.user}
    files=obj['files']
    op.demand(type(files) is dict and set(z.namelist())=={'conteudo.json',*files,*native},'Arquivos inesperados.')
    op.demand({k+'.mp4' for k in expected}<=files.keys()<={k+ext for k in expected for ext in ('.mp4','.png')},
              'Há mídias não declaradas, repetidas ou ausentes.')
    op.demand(sum(z.getinfo(k).file_size for k in files)<=LIMIT,'Mídias acima do limite de 6 GiB.')
    for name,digest in files.items():
        limit=32_000_000 if name.endswith('.mp4') else 2_000_000
        op.demand(0<z.getinfo(name).file_size<=limit and lib.DIGEST.fullmatch(digest),'Mídia inválida.')
        if name.endswith('.mp4'):op.demand(other.cards[name[:-4]].digest==digest,'Cópia divergente.')
    return obj,other,tune

def summarize(c,other,tune,light):
    return ((sum(v.user for v in c.cards.values()),len(c.studio['mix'])),(len(c.studio['lists']),len(c.stars)),
            (len(c.links),len(c.studio['rules'])),(len(c.studio['looks']),len(c.studio['styles'])),
            (c.studio['general']['fps'],c.studio['music']['style']))

def compare(c,show,tune,light,profiles):
    before,after=summarize(c,None,tune,light),summarize(show,None,tune,light)
    labels=('mídias / composições','listas / favoritos','vínculos / regras','ajustes / estilos','fps / música')
    lines=[label+'    '+str(x[0])+' / '+str(x[1])+'  →  '+str(y[0])+' / '+str(y[1]) for label,x,y in zip(labels,before,after)]
    lines.append('Cena padrão    '+c.cards[c.base.card].name+'  →  '+show.cards[show.base.card].name)
    lines.append('Eventos do Lumen    '+str(len(c.studio['life']['rules']))+'  →  '+str(len(show.studio['life']['rules'])))
    lines.append('Efeitos salvos    '+str(len(c.studio['lumen']['book']))+'  →  '+str(len(show.studio['lumen']['book'])))
    if travel.app_count(c) or travel.app_count(show):
        lines.append('Por aplicativo    '+str(travel.app_count(c))+'  →  '+str(travel.app_count(show)))
    lines.append('Ajuste RGB do pacote    '+str(tune.level)+'%   ·   LCD '+(str(light)+'%' if light else 'original'))
    if profiles.valid:
        ids=set(show.links)|{k.split('|')[0] for k in op.all_tags(show.studio)}|set(show.palettes)
        for by_profile in show.indicators.values():ids.update(by_profile)
        for rule in show.studio['life']['rules']:
            if rule['when'] in ('profile','leave'):ids.add(rule['arg'])
            if rule['require']:ids.add(rule['require'])
        missing=ids-{p.id for p in profiles.items}-{'base',lib.paleta.BASE}
        if missing:lines.append('Perfis ausentes no Artemis    '+', '.join(k[:8] for k in sorted(missing)))
    else:lines.append('Artemis indisponível. Vínculos ainda não comparados.')
    return lines
def inspect(c,path,profiles):
    preview=review(c,path,profiles)
    return preview.lines,preview.signature

def verify_files(z,obj,stop=None,progress=None):
    """Conferir antes de oferecer a restauração, inclusive arquivos já presentes no destino."""
    extra=obj.get('transfer',{})
    native=extra.get('native',{})
    count=len(native)+len(obj['files'])
    def check(i):
        if stop and stop.is_set():raise ValueError('Conferência cancelada.')
        if progress and count:progress(i,count)
    for i,(name,sha) in enumerate(obj['files'].items()):
        check(i)
        with z.open(name) as f:
            calculated=hashlib.file_digest(f,'sha256').hexdigest()
        op.demand(calculated==sha,'Uma mídia do pacote está danificada. Escolha outra cópia.')
    for i,pid in enumerate(native,len(obj['files'])):
        check(i)
        pp.read_profile(z,extra,pid)
    check(count)

def review(c,path,profiles,stop=None,progress=None):
    try:
        with zipfile.ZipFile(path) as z:
            obj,other,tune=parse(z,c.root)
            verify_files(z,obj,stop,progress)
            extra=obj.get('transfer',{})
            lines=compare(c,other,tune,obj['lcd'],profiles)
            if extra:lines.append('Mascote    '+other.studio['life']['nickname']+' · '+travel.describe(extra['growth']))
            return travel.Review(obj['sl'],ar.sha(z.read('conteudo.json')),extra,pp.refs(other),lines,
                                 travel.summary(c,other,extra),other.studio['life']['nickname'])
    except (zipfile.BadZipFile,KeyError,AttributeError,TypeError,RecursionError,EOFError) as exc:
        raise ValueError('Cópia incompleta ou danificada. Escolha outro arquivo .slpack.') from exc

def separate(c,path,signature,parent,stop=None):
    with zipfile.ZipFile(path) as z:
        obj,other,tune=parse(z,c.root)
        op.demand(signature==ar.sha(z.read('conteudo.json')),'O pacote mudou. Confira-o novamente.')
        op.demand(obj.get('transfer'),'O pacote antigo não inclui os perfis nativos.')
        return pp.write_profiles(z,obj['transfer'],parent,stop)

def restore_apps(target,source):
    """O grupo de perfis restaura as três saídas, mantendo permissões locais."""
    incoming=source.get('applications')
    if incoming:target['applications']=deepcopy(incoming)
    else:target.pop('applications',None)
    keys=source.get('keyboard',{})
    apps=keys.get('apps',{})
    if not apps:
        if 'keyboard' in target:target['keyboard']['apps']={}
        return
    from . import vata_cenas as scenes
    if 'keyboard' not in target:target['keyboard']=scenes.fresh()
    keyboard=target['keyboard']
    book=keyboard['scenes']
    # A cor pode ter sido editada no outro PC. Não substituir o Jogo local
    # nem importar comandos, macros, permissões ou a opção de gravar no rádio.
    names={}
    for name in sorted(set(apps.values())):
        item=keys['scenes'][name]
        candidate=name
        n=1
        while candidate in book and book[candidate]!=item:
            n+=1
            suffix=' ('+str(n)+')'
            candidate=name[:42-len(suffix)].rstrip()+suffix
        if candidate not in book:
            op.demand(len(book)<80,'Use de 1 a 80 cenas do teclado.')
            book[candidate]=deepcopy(item)
        names[name]=candidate
    keyboard['apps']={exe:names[name] for exe,name in apps.items()}

def changes(c,other,selected,*,portable=False):
    """Mesclar mídias. Trocar só os conjuntos marcados. Referências ausentes impedem o commit."""
    op.demand(selected and all(type(i) is int and 0<=i<(7 if portable else 5) for i in selected),'Marque pelo menos uma seção.')
    data=deepcopy(visual(c))
    data['studio']=a=deepcopy(c.studio)
    b=other.studio
    if 0 in selected:
        originals={card['id']:card for card in data['cards']}
        for key,card in other.cards.items():
            if not card.user:continue
            if key in originals:op.demand(originals[key]['digest']==card.digest,'Uma mídia local tem outro conteúdo.')
            originals[key]=asdict(card)
        data['cards']=list(originals.values())
        a['mix'].update(b['mix'])
        for mix in b['mix'].values():
            if mix['style']:a['styles'].setdefault(mix['style'],b['styles'][mix['style']])
    if 1 in selected:
        data.update(slots=[asdict(s) for s in other.slots],cycling=other.cycling,stars=sorted(other.stars))
        a['lists']=b['lists']
    if 2 in selected:
        data.update(links={k:asdict(v) for k,v in other.links.items()},base=asdict(other.base),
                    follow=other.follow,paleta=other.palettes,indicadores=other.indicators)
        a['rules']=b['rules']
        restore_apps(a,b)
    if 3 in selected:
        a.update(looks=b['looks'],masks=b['masks'],styles={**a['styles'],**b['styles']},lumen=deepcopy(b['lumen']))
    if 4 in selected:
        a.update(general=b['general'],music=b['music'],named_music=b['named_music'],rates=b['rates'])
        if not portable:a['life']=b['life']
    if portable:
        for key,value in b['life'].items():
            if (travel.MASCOT if key in travel.PET else 4) in selected:
                a['life'][key]=deepcopy(value)
    return validate(data,c.root)

def prepare(c,path,selected,signature,stop=None,*,mapping=None):
    """Primeiro verificar todas as cópias, sem substituir mídia ou catálogo existentes."""
    lib.folder(c.root)
    directory=tempfile.TemporaryDirectory(dir=c.root,prefix='.entrada-',ignore_cleanup_errors=True)
    try:
        return stage(c,path,selected,signature,directory,stop,mapping)
    except BaseException:
        directory.cleanup()
        raise

def stage(c,path,selected,signature,directory,stop,mapping=None):
    name=directory.name
    with zipfile.ZipFile(path) as z:
        obj,other,tune=parse(z,c.root)
        op.demand(signature==hashlib.sha256(z.read('conteudo.json')).hexdigest(),'O pacote mudou. Confira-o novamente.')
        extra=obj.get('transfer')
        if mapping:other=validate(pp.translate(obj['collection'],pp.refs(other),mapping),c.root)
        result=changes(c,other,selected,portable=bool(extra))
        travel.attach(result,extra,selected)
        ready=[]
        if 0 in selected:
            for file,digest in obj['files'].items():
                if stop and stop.is_set():raise ValueError('Restauração cancelada.')
                dest=c.root/file
                op.demand(dest.resolve()==dest and not dest.is_symlink(),'Destino incorreto.')
                if dest.exists():
                    op.demand(assets.checksum(dest)==digest,'Mídia com mesmo nome e outro conteúdo.')
                    continue
                temp=Path(name)/file
                with z.open(file) as src,temp.open('xb') as out:shutil.copyfileobj(src,out,262144)
                op.demand(assets.checksum(temp)==digest,'Conteúdo incorreto no pacote.')
                if temp.suffix=='.png':
                    with Image.open(temp,formats=['PNG']) as im:
                        op.demand(max(im.size)<=800,'Miniatura inválida.')
                        im.verify()
                else:
                    with temp.open('rb') as f:op.demand(f.read(12)[4:8]==b'ftyp','Não é um MP4 da biblioteca.')
                    op.demand(0<lib.media.clip_length(temp)<=91,'Duração de vídeo inválida.')
                ready.append((temp,dest))
        if stop and stop.is_set():raise ValueError('Restauração cancelada.')
        result._incoming=(directory,ready)
    return result,(tune,obj['lcd']) if 3 in selected else None

def release(prepared):
    incoming=getattr(prepared,'_incoming',None)
    if incoming:
        prepared._incoming=None
        incoming[0].cleanup()

def commit(c,prepared,*,after=None):
    op.demand(c.root==prepared.root,'A biblioteca escolhida mudou.')
    linked=[]
    try:
        pending=getattr(prepared,'_incoming',None)
        for temp,dest in (pending[1] if pending else ()):
            op.demand(temp.resolve()==temp and dest.resolve()==dest and not dest.exists(),'Destino alterado. Confira o pacote de novo.')
            os.link(temp,dest)
            linked.append((temp,dest))
        publish(c,prepared,linked)
        if after is not None:after()
    except BaseException:
        for source,dest in reversed(linked):
            try:
                if dest.stem in c.cards:continue
                if not dest.is_symlink() and dest.resolve()==dest and os.path.samefile(source,dest):dest.unlink()
            except OSError:pass
        raise
    finally:release(prepared)

def publish(c,prepared,linked):
    for v in prepared.cards.values():
        if not v.user:continue
        p=v.path(c.root)
        if not p.exists() and not mid.recover(v,c.archive):
            q=c.root/'.ultima-remocao'/p.name
            op.demand(q.is_file() and q.resolve()==q and not q.is_symlink() and assets.checksum(q)==v.digest,
                      'A cópia de '+v.name+' não está mais disponível.')
            os.link(q,p)
            linked.append((q,p))
            im=q.with_suffix('.png');dst=p.with_suffix('.png')
            if im.is_file() and im.resolve()==im and dst.resolve()==dst and not dst.exists() and not dst.is_symlink():
                os.link(im,dst)
                linked.append((im,dst))
        if v.id not in c.cards:v.checked(c.root)
    keys='base links follow stars slots cycling palettes indicators cards studio'.split()
    c.change(**{k:getattr(prepared,k) for k in keys})
def previous(c):
    op.demand(c.previous.resolve()==c.previous and c.previous.is_file(),'Nenhuma edição disponível para desfazer.')
    result=lib.Catalog(c.root,load=False)
    result._decode(ar.parse(ar.read(c.previous,ar.LIMITS[ar.UNDO])))
    return result
