"""Persistência local do Lumen. Nenhum acesso a dispositivos, serviços ou rede."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import hashlib,json,os,re,tempfile,threading,time
from slguard.local import unique_keys

BASE=Path(os.environ['LOCALAPPDATA'])/'SLStudio'
LIB=BASE/'Biblioteca'
COL='colecao.json'
UNDO='colecao.anterior.json'
PREF='preferencias.json'
LIFE='vida-local.json'
DAYS='dias-de-eventos.json'
LISTS='retomada-listas.json'
WINDOW='janela-lumen.json'
LIMITS={COL:4_000_000,UNDO:4_000_000,PREF:16384,LIFE:4096,DAYS:16384,LISTS:500_000,WINDOW:500}
NAMES={COL:'Biblioteca e perfis',UNDO:'Desfazer',PREF:'Preferências',LIFE:'Progresso do mascote',
       DAYS:'Datas dos eventos',LISTS:'Posição das listas',WINDOW:'Janela'}
MAX_VERSIONS=3
MIB=1024**2
MEDIA_LIMIT=256*MIB
MEDIA_COUNT=512
QUARANTINE_LIMIT=32*MIB
MAX_BAD=3
INVALID=(ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,RecursionError)
_FNAME=re.compile(r'([0-9]{20})-([a-f0-9]{64})\.json')
_BAD=re.compile(r'[0-9]{20}-[a-f0-9]{64}-(?:[a-z0-9.-]{1,60})')
_LOCK=threading.RLock()
_NOTES={}
class Future(ValueError):
    """Uma edição nova do aplicativo deve abrir este arquivo."""
class Conflict(ValueError):
    """Uma edição válida chegou de outra instância."""
def sha(blob):
    return hashlib.sha256(blob).hexdigest()
def regular(p):
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink() or p.is_junction():
        raise OSError('Pasta ou arquivo redirecionado. O Lumen preservou o destino.')
    return p
def directory(p):
    regular(p)
    p.mkdir(parents=True,exist_ok=True)
    return regular(p)
def read(p,limit):
    for delay in (0.,.025,.075,.15):
        if delay:time.sleep(delay)
        try:
            with regular(p).open('rb') as f:raw=f.read(limit+1)
            break
        except PermissionError as exc:
            if delay==.15 or getattr(exc,'winerror',None) not in (None,32,33):raise
    if len(raw)>limit:raise ValueError('Arquivo maior que o limite.')
    return raw
def reject_number(_):raise ValueError('Número inválido.')
def parse(raw):
    try:
        data=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique_keys,parse_constant=reject_number)
        if type(data) is not dict:raise ValueError('Estrutura inválida.')
        # Strings incompletas e infinitos resultantes de expoentes também falham aqui.
        pack(data)
        return data
    except RecursionError as exc:raise ValueError('Estrutura muito profunda.') from exc
def pack(doc):
    return json.dumps(doc,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')
def _replace(temp,dest):
    if os.name=='nt':
        move=C.WinDLL('kernel32',use_last_error=True).MoveFileExW
        move.argtypes=W.LPCWSTR,W.LPCWSTR,W.DWORD
        move.restype=W.BOOL
        if not move(str(temp),str(dest),0x1|0x8):raise C.WinError(C.get_last_error())
    else:
        os.replace(temp,dest)
        fd=os.open(str(dest.parent),os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
def durable(p,blob):
    """Publicar na mesma pasta só após persistir e conferir o temporário."""
    if type(blob) is not bytes:raise TypeError('Conteúdo inválido.')
    with _LOCK:
        p=regular(Path(p))
        directory(p.parent)
        f=tempfile.NamedTemporaryFile(dir=p.parent,prefix='.lumen-',suffix='.partial',delete=False)
        tmp=Path(f.name)
        try:
            with f:
                if f.write(blob)!=len(blob):raise OSError('Gravação incompleta.')
                f.flush()
                os.fsync(f.fileno())
            if read(tmp,len(blob))!=blob:raise OSError('Falha ao conferir a gravação.')
            for delay in (0.,.025,.075,.15):
                if delay:time.sleep(delay)
                try:
                    _replace(tmp,regular(p))
                    break
                except PermissionError as exc:
                    if delay==.15 or getattr(exc,'winerror',None) not in (None,5,32,33):raise
        finally:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass
def cleanup(base):
    # Após uma interrupção só descartar temporários próprios já abandonados.
    cutoff=time.time()-600
    try:
        for x in regular(base).glob('.lumen-*.partial'):
            if (re.fullmatch(r'\.lumen-[a-z0-9_]{8}\.partial',x.name) and not x.is_symlink()
                    and x.is_file() and x.stat().st_mtime<cutoff):
                try:regular(x).unlink()
                except OSError:pass
    except OSError:pass
def tag(t):
    return datetime.fromtimestamp(t/1_000_000_000).strftime('%d/%m/%Y   %H:%M:%S')
@dataclass(frozen=True)
class Version:
    path:Path
    stamp:int
    digest:str
    @property
    def title(self):return tag(self.stamp)+'   ·   '+self.digest[:6]
    def data(self,size):
        raw=read(self.path,size)
        if sha(raw)!=self.digest:raise ValueError('Cópia com conteúdo diferente do original.')
        return raw
@dataclass
class Opened:
    result:object
    current:str=''
    recovered:bool=False
    readonly:bool=False
    notice:str=''
    fresh:bool=False

class Archive:
    """A cópia de desfazer e o arquivo ativo não fazem parte do histórico rotativo."""
    def __init__(self,root):
        self.root=Path(root)
        self.live=self.root==LIB
        parent=self.root.parent if self.live else self.root
        self.home=parent/('Recuperacao' if self.live else '.lumen-reserva')
        self.prefs=parent/PREF
        self.history=self.home/'Versoes'
        self.retired=set()
        self.bad=self.home/'Isolados'
    def file(self,name):
        if name not in LIMITS:raise ValueError('Grupo desconhecido.')
        return self.prefs if name==PREF else self.root/name
    @property
    def limit(self):return MAX_VERSIONS
    def signature(self,name,raw):
        """Conferir a estrutura no leitor real. Espaçamento e BOM não criam versões."""
        data=parse(raw)
        normalized=sha(pack(data))
        if name==COL:
            from .library import Catalog
            Catalog(self.root,load=False)._decode(data)
        elif name==PREF:
            from .state import Preferences
            Preferences.decode(data)
        elif name==LIFE:
            from .organismo import progress
            progress(data)
        else:aux_decoder(name)(data)
        return normalized
    def note(self,name,reason):
        with _LOCK:
            if len(_NOTES)>64:_NOTES.clear()
            _NOTES.setdefault(self.home,{})[name]=reason
    def clear_note(self,key):
        with _LOCK:_NOTES.get(self.home,{}).pop(key,None)
    @property
    def notes(self):
        with _LOCK:return tuple(dict.fromkeys(_NOTES.get(self.home,{}).values()))
    def maintain(self):
        with _LOCK:
            for directory in (self.root,self.prefs.parent,self.home,self.bad,self.home/'Midias',self.home/'Programa-MSI'):
                cleanup(directory)
            for key in LIMITS:
                if key==UNDO:continue
                try:
                    cleanup(self.history/key[:-5])
                    self._trim(key)
                except (OSError,ValueError):
                    self.note('limite','Não foi possível aplicar o limite de versões. Confira as permissões.')
    def versions(self,name):
        if name not in LIMITS:raise ValueError('Grupo desconhecido.')
        base=regular(self.history/name[:-5])
        if not base.is_dir():return []
        result=[]
        for f in base.iterdir():
            m=_FNAME.fullmatch(f.name)
            if m and not f.is_symlink() and f.is_file() and int(m[1])<10**19:
                result.append(Version(f,int(m[1]),m[2]))
        return sorted(result,key=lambda x:x.stamp,reverse=True)
    def _trim(self,name):
        # Sempre verificar a assinatura, o formato e as regras do grupo antes
        # de contar uma versão. Só excluir entradas criadas por esta rotina.
        seen=set()
        for v in self.versions(name):
            try:fp=self.signature(name,v.data(LIMITS[name]))
            except OSError:
                self.note('limite','Uma cópia está em uso. A limpeza será retomada no próximo salvamento.')
                continue
            except Future:continue
            except INVALID:fp=None
            except Exception:
                self.note('limite','Não foi possível validar uma cópia. O arquivo foi mantido.')
                continue
            if fp and fp not in seen and len(seen)<MAX_VERSIONS:
                seen.add(fp)
            else:
                if fp and name==COL:
                    # Remover apenas mídias de versões válidas que chegaram ao fim.
                    doc=parse(v.data(LIMITS[name]))
                    self.retired.update(x['digest'] for x in doc['cards'])
                regular(v.path).unlink(missing_ok=True)
    def snapshot(self,name,raw):
        if name==UNDO or name not in LIMITS or len(raw)>LIMITS[name]:raise ValueError('Tipo ou tamanho de cópia inválido.')
        fp=sha(raw)
        try:key=self.signature(name,raw)
        except Exception as exc:raise ValueError('Esta cópia não passou pela validação.') from exc
        with _LOCK:
            existing=self.versions(name)
            if len(existing)>MAX_VERSIONS:
                self._trim(name)
                existing=self.versions(name)
                if len(existing)>MAX_VERSIONS:raise OSError('Há cópias em uso. Aguarde para criar outra.')
            if existing:
                try:
                    if self.signature(name,existing[0].data(LIMITS[name]))==key:return existing[0]
                except (*INVALID,OSError):pass
            stamp=max(time.time_ns(),existing[0].stamp+1 if existing else 0)
            p=self.history/name[:-5]/f'{stamp:020}-{fp}.json'
            durable(p,raw)
            v=Version(p,stamp,fp)
            v.data(LIMITS[name])
            if existing:self._trim(name)
            return v
    def remember(self,name,raw):
        try:
            v=self.snapshot(name,raw)
            self.clear_note('copia-'+name)
            return v
        except (OSError,ValueError):
            self.note('copia-'+name,'Cópia de '+NAMES[name].lower()+' pendente. Confira o espaço e o acesso à pasta.')
    def isolate(self,p,raw):
        """Guardar a falha fora do histórico íntegro, inclusive antes de um reparo."""
        if not _BAD.fullmatch('0'*20+'-'+'0'*64+'-'+p.name):raise ValueError('Tipo inesperado.')
        fp=sha(raw)
        with _LOCK:
            directory(self.bad)
            same=[x for x in self.bad.iterdir() if _BAD.fullmatch(x.name) and not x.is_symlink() and x.is_file()
                  and x.name.endswith('-'+fp+'-'+p.name)]
            if not any(x.stat().st_size==len(raw) and read(x,len(raw))==raw for x in same):
                target=self.bad/f'{time.time_ns():020}-{fp}-{p.name}'
                durable(target,raw)
                if read(target,len(raw))!=raw:raise OSError('Falha ao separar o original.')
            size=0
            for i,f in enumerate(sorted((x for x in self.bad.iterdir() if _BAD.fullmatch(x.name) and x.is_file()
                                         and not x.is_symlink()),reverse=True)):
                size+=f.stat().st_size
                if i>=MAX_BAD or size>QUARANTINE_LIMIT:regular(f).unlink(missing_ok=True)
    def load(self,name,decode,default,*,second=None):
        with _LOCK:return self._open(name,decode,default,second)
    def _open(self,name,decode,default,second):
        p=self.file(name);maximum=LIMITS[name]
        raw=None;missing=False;read_error=False;future=False
        try:
            raw=read(p,maximum)
            result=decode(parse(raw))
        except FileNotFoundError:missing=True
        except Future:future=True
        except OSError:read_error=True
        except INVALID:pass
        except Exception:read_error=True
        else:
            self.remember(name,raw)
            self.clear_note('bloqueio-'+name)
            return Opened(result,sha(raw))
        # Tentar cada versão no máximo uma vez. Cada candidato usa uma
        # instância nova, inclusive se o inválido já continha dados parciais.
        try:backups=self.versions(name)
        except OSError:
            backups=[]
            self.note('arquivo-'+name,'Histórico indisponível. Confira o acesso à pasta de recuperação.')
        result=None;replacement=None;source='';prior=False
        for version in backups:
            try:
                x=version.data(maximum)
                result=decode(parse(x))
            except Exception:continue
            source='uma versão verificada'
            replacement=x
            break
        if replacement is None and second:
            try:
                x=read(self.file(second),maximum)
                prior=True
                result=decode(parse(x))
                replacement=x
                source='a cópia anterior'
            except FileNotFoundError:pass
            except Exception:prior=True
        if missing and not backups and not prior and replacement is None:
            self.clear_note('bloqueio-'+name)
            return Opened(default(None),fresh=True)
        if replacement is None:
            damaged=None
            if raw:
                try:damaged=parse(raw)
                except (ValueError,TypeError):pass
            try:result=default(damaged)
            except Exception:result=default(None)
            source='os dados recuperáveis e valores iniciais' if damaged else 'os valores iniciais'
        readonly=future or read_error or (raw is None and not missing)
        current=sha(raw) if raw is not None else ''
        if readonly:self.note('bloqueio-'+name,'Gravação de '+NAMES[name].lower()+' protegida. Reabra o Lumen após liberar o arquivo.')
        note=NAMES[name]+' em uso com '+source+'.'
        if future:note='Arquivo de outra versão preservado. Abra com um Lumen compatível.'
        if readonly and not future:note+=' O original não pôde ser lido. Gravação protegida.'
        if replacement is not None and name==COL and (getattr(result,'direct_leds','') or getattr(result,'direct_lcd','')):
            result.direct_leds=result.direct_lcd=''
            replacement=pack(result.document())
        if not readonly:self.clear_note('bloqueio-'+name)
        if not readonly and replacement is not None:
            try:
                self.repair(name,raw,replacement)
                current=sha(replacement)
                self.remember(name,replacement)
            except (OSError,ValueError):note+=' Recuperação em memória. Arquivo preservado.'
        self.note(name,note)
        return Opened(result,current,True,readonly,note,not replacement)
    def repair(self,name,damaged,replacement):
        p=self.file(name)
        if damaged is not None:
            self.isolate(p,damaged)
            if read(p,LIMITS[name])!=damaged:raise Conflict('O arquivo mudou. Reabra o Lumen.')
        elif p.exists():raise Conflict('A configuração apareceu em outra instância.')
        durable(p,replacement)
    def write(self,name,data,validate,*,expected=None,previous=False):
        """Aprimorar o histórico sem misturar desfazer, dados novos e arquivos ruins."""
        p=self.file(name)
        raw=pack(data)
        if len(raw)>LIMITS[name]:raise ValueError('Configuração muito grande.')
        validate(parse(raw))
        with _LOCK:
            if 'bloqueio-'+name in _NOTES.get(self.home,{}):
                raise Conflict('O arquivo está protegido. Reabra o Lumen após liberar o acesso.')
            try:old=read(p,LIMITS[name])
            except FileNotFoundError:old=None
            if old==raw:
                self.remember(name,raw)
                return sha(raw)
            if old is not None:
                try:validate(parse(old))
                except Future:raise
                except INVALID:self.isolate(p,old)
                else:
                    if expected is not None and sha(old)!=expected:
                        raise Conflict('A configuração foi editada em outra janela. Reabra o Lumen para atualizar.')
                    self.remember(name,old)
                    if previous:self._undo(old)
            if old is None and p.exists():raise Conflict('Arquivo criado em outra janela. Reabra o Lumen.')
            if old is not None and read(p,LIMITS[name])!=old:raise Conflict('O arquivo mudou durante a gravação.')
            durable(p,raw)
            self.remember(name,raw)
            return sha(raw)
    def _undo(self,raw):
        try:
            p=self.file(UNDO)
            if not p.exists() or read(p,LIMITS[UNDO])!=raw:durable(p,raw)
        except (OSError,ValueError):self.note('desfazer','Não foi possível atualizar a cópia de desfazer.')



def aux_decoder(name):
    def decode(d):
        if name==DAYS:
            from datetime import date
            if len(d)>200 or any(not re.fullmatch('[a-f0-9]{32}',k) or type(v) is not str or date.fromisoformat(v).isoformat()!=v for k,v in d.items()):
                raise ValueError('Data de evento inválida.')
        elif name==WINDOW:
            if type(d['max']) is not bool or any(type(d[k]) is not int or not 1<=d[k]<=100000 for k in ('w','h')):
                raise ValueError('Dimensões inválidas.')
        elif name==LISTS:
            if len(d)>100:raise ValueError('Muitas filas.')
            for row in d.values():
                order=row['order'];index=row['index'];elapsed=row['elapsed']
                if (not re.fullmatch('[a-f0-9]{64}',row['id']) or type(order) is not list or
                    not 1<=len(order)<=150 or any(type(n) is not int for n in order) or
                    sorted(order)!=list(range(len(order))) or type(index) is not int or
                    index not in range(len(order)) or type(elapsed) not in (int,float) or not 0<=elapsed<=86400):
                    raise ValueError('Posição inválida.')
        else:raise ValueError('Tipo inválido.')
        return d
    return decode

def auxiliary(root,name):
    store=Archive(root)
    default={'w':1240,'h':842,'max':False} if name==WINDOW else {}
    found=store.load(name,aux_decoder(name),lambda _:default)
    if found.recovered and found.fresh and not found.readonly:
        try:store.write(name,found.result,aux_decoder(name),expected=found.current)
        except (OSError,ValueError):store.note(name,NAMES[name]+' em memória. Arquivo preservado.')
    return found.result
def save_aux(root,name,data):
    return Archive(root).write(name,data,aux_decoder(name))

