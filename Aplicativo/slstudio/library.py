"""Biblioteca por temas em %LOCALAPPDATA%. Só cópias já prontas para o visor."""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass,asdict,replace
import hashlib,os,re,subprocess,threading,time
from pathlib import Path
from queue import SimpleQueue
from uuid import UUID,uuid4
from PIL import Image,ImageOps

from slguard.local import read_config
from . import arquivo as ar, reserva_midia
from slguard.protocol import require
from . import media,instruments,effects,assets,faces,loops,program,framing,paleta
from . import measurements,options,idioma

HOME=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'Biblioteca'
EXTENSIONS={'image':'Imagem','gif':'Animação','video':'Vídeo','sensor':'Ao vivo'}
DEFAULT_THEME='Meus arquivos'
ALL='Todos os temas'
SOURCE_LIMIT=300*1024*1024
SECONDS=framing.MAX_TIME
TARGET_FPS=30
KEY=re.compile('[a-f0-9]{32}')
DIGEST=re.compile('[a-f0-9]{64}')

def folder(root):
    root.mkdir(exist_ok=True,parents=True)
    require(root.resolve()==root and not root.is_symlink() and not root.is_junction(),'Pasta da biblioteca inesperada.')

def clean(text,n):
    if not isinstance(text,str):raise ValueError('Informe um nome.')
    value=' '.join(text.split())
    require(0<len(value)<=n,'Use um nome de 1 a '+str(n)+' caracteres.')
    return value

def clean_theme(name):
    result=clean(name,32)
    require(result.casefold()!=ALL.casefold(),'Escolha outro nome para o tema.')
    return result

@dataclass(frozen=True)
class Card:
    id:str
    name:str
    theme:str
    kind:str
    digest:str=''
    source:str=''
    @property
    def user(self):return bool(KEY.fullmatch(self.id))
    @property
    def caption(self):
        if self.user or isinstance(self,Composition):return idioma.verbatim(self.name)
        if self.id=='cpu':return idioma.local(self.name,'Core','Cœur')
        return idioma.tr(self.name)
    @property
    def category(self):
        return idioma.verbatim(self.theme) if self.user and self.theme!=DEFAULT_THEME else idioma.tr(self.theme)
    def path(self,root):
        if self.id=='orbita':return media.DEMO
        if self.id in loops.LOOPS:
            p=loops.ROOT/(self.id+'.mp4')
            require(p.resolve()==p and not p.is_symlink(),'Local da animação inválido.')
            return p
        require(self.user,'Escolha uma mídia da biblioteca.')
        p=root/(self.id+'.mp4')
        require(p.resolve()==p and not p.is_symlink(),'Local de mídia inválido.')
        return p
    def checked(self,root):
        p=self.path(root)
        try:ok=assets.checksum(p)==self.digest
        except (OSError,ValueError,RuntimeError):ok=False
        if not ok and self.user:
            ok=reserva_midia.recover(self,ar.Archive(root),replace=True)
        require(ok,'A mídia não passou pela conferência. Selecione outra cena ou restaure o arquivo.')
        return p
    def scene(self,root):
        if self.id in instruments.PANELS:return media.Screen(face=7+media.PANEL_KEYS.index(self.id),ring=False)
        if self.id in faces.MODELS:return media.Screen(face=faces.NATIVE+faces.KEYS.index(self.id),ring=False)
        if self.id=='orbita':return media.Screen(face=6,ring=False)
        return media.Screen(face=4,file=str(self.path(root)),ring=False)
    @property
    def description(self):
        if self.id in faces.MODELS:return faces.MODELS[self.id].detail
        if self.id in loops.LOOPS:return f'{loops.LOOPS[self.id][2]} s  ·  400 × 400'
        if self.kind=='sensor':return instruments.PANELS[self.id].subtitle
        return EXTENSIONS[self.kind]+'  ·  400 × 400'

BUILTIN=(Card('orbita','Órbita SL','Universo','video',assets.DEMO_SHA),)+tuple(
    Card(k,p.label,'Sistema','sensor') for k,p in instruments.PANELS.items())
BUILTIN+=tuple(Card(k,title,theme,'video',sha) for k,(title,theme,_,sha) in loops.LOOPS.items())
BUILTIN+=tuple(Card(k,face.title,face.theme,'sensor') for k,face in faces.MODELS.items())

@dataclass(frozen=True)
class Composition(Card):
    base:Card|None=None
    @property
    def description(self):return 'Composição · '+self.base.name
    def path(self,root):return self.base.path(root)
    def checked(self,root):return self.base.checked(root)
    def scene(self,root):return replace(self.base.scene(root),layout=self.id)

def compose_cards(cards,studio):
    c={k:v for k,v in cards.items() if not isinstance(v,Composition)}
    for key,item in studio['mix'].items():
        base=c[item['base']]
        c[key]=Composition(key,item['name'],'Composições',base.kind,base=base)
    return c

def decode_card(data):
    card=Card(**data)
    require(card.user and card.kind in ('image','gif','video') and DIGEST.fullmatch(card.digest)
            and DIGEST.fullmatch(card.source) and card.name==clean(card.name,64)
            and card.theme==clean_theme(card.theme),'Entrada inválida na biblioteca.')
    return card

@dataclass(frozen=True)
class Choice:
    card:str
    mode:int=3

class Catalog:
    def __init__(self,root=HOME,*,load=True):
        self.root=root
        self.path=root/'colecao.json'
        self.cards={a.id:a for a in BUILTIN}
        self.links={}
        self.palettes={}
        self.indicators={}
        self.base=Choice('orbita')
        self.slots=()
        self.cycling=False
        self.stars=frozenset()
        self.follow=True
        self.resume_leds=False
        self.resume_lcd=False
        self.direct_leds=''
        self.direct_lcd=''
        self.preparing_swap=False
        self.tray=True
        self.loaded=True
        self.studio=options.fresh()
        self.previous=root/'colecao.anterior.json'
        self.recovered=False
        self.revision=0
        self.archive=ar.Archive(root)
        self.storage_warning=''
        self.readonly=False
        self._file_hash=None
        self._last={}
        if load:self._load()
    def _candidate(self,doc):
        blank=Catalog(self.root,load=False)
        blank._decode(doc)
        return blank
    def _salvage(self,damaged):
        # Sem versão íntegra, conservar apenas partes que o leitor normal aceita.
        # Nunca inferir autorizações USB, de sessão, de conexão ou de serviço.
        empty=Catalog(self.root,load=False)
        if not damaged or type(damaged.get('version')) is not int or damaged['version']!=1:return empty
        start=empty.document()
        cards=damaged.get('cards',[])
        if type(cards) is list:
            seen=set()
            for row in cards[:2000]:
                try:item=decode_card(row)
                except Exception:continue
                if item.id not in seen:start['cards'].append(row)
                seen.add(item.id)
        def accept(key,value):
            candidate=dict(start,**{key:value})
            try:self._candidate(candidate)
            except Exception:return False
            start.update(candidate)
            return True
        studio=damaged.get('studio',{})
        if type(studio) is dict and not accept('studio',studio):
            for k in ('styles','masks','named_music','mix','lists','general','looks','rules','music','rates','life','lumen'):
                if k in studio:accept('studio',dict(start.get('studio',{}),**{k:studio[k]}))
        for key in ('base','links','slots','stars','paleta','indicadores','follow','tray','preparing_swap'):
            if key in damaged:accept(key,damaged[key])
        return self._candidate(start)
    def _load(self):
        found=self.archive.load(ar.COL,self._candidate,self._salvage,second=ar.UNDO)
        restored=found.result
        self.__dict__.update(restored.__dict__)
        self.readonly=found.readonly
        self._file_hash=found.current
        self.recovered=found.recovered
        self.storage_warning=found.notice
        self._last=self.document()
        if not self.readonly:self.archive.maintain()
        if found.recovered and found.fresh and not found.readonly:
            try:
                self.save()
                self.recovered=True
            except (OSError,ValueError):
                self.archive.note(ar.COL,'A biblioteca está em memória. Verifique a pasta antes de fechar.')
        if found.current and not found.readonly:
            # Tentar reparar a cópia de desfazer só se estiver danificada ou ausente.
            try:
                self._candidate(ar.parse(ar.read(self.previous,ar.LIMITS[ar.UNDO])))
            except ar.Future:pass
            except Exception:
                try:
                    if self.previous.is_file():
                        self.archive.isolate(self.previous,ar.read(self.previous,ar.LIMITS[ar.UNDO]))
                    self.archive._undo(ar.pack(self.document()))
                except (ValueError,OSError):pass
        if not self.readonly:
            reserva_midia.ensure(self.cards,self.archive)
            reserva_midia.prune(self.cards,self.archive)
    def _decode(self,doc):
        if type(doc.get('version')) is int and doc['version']>1:raise ar.Future('Versão de biblioteca mais recente.')
        require(type(doc['version']) is int and doc['version']==1 and type(doc['cards']) is list
                and len(doc['cards'])<=2000 and type(doc['links']) is dict and len(doc['links'])<=2000,
                'Confira a versão da biblioteca.')
        for data in doc['cards']:
            c=decode_card(data)
            require(c.id not in self.cards,'Identificador repetido.')
            self.cards[c.id]=c
        self.studio=options.validate(doc.get('studio',{}),self.cards)
        self.cards=compose_cards(self.cards,self.studio)
        self.base=self.choice(**doc['base'])
        entries=doc.get('slots',[])
        require(type(entries) is list and len(entries)<=program.LIMIT,'Sequência inválida.')
        self.slots=tuple(program.Slot(**v) for v in entries)
        self.cycling=doc.get('cycling',False)
        program.validate(self.slots,self.cycling,self.cards)
        stars=doc.get('stars',[])
        require(type(stars) is list and all(k in self.cards for k in stars),'Favoritos inválidos.')
        self.stars=frozenset(stars)
        self.palettes=paleta.validate(doc.get('paleta',{}))
        self.indicators=measurements.validate(doc.get('indicadores',{}))
        for pid,row in doc['links'].items():
            identity=str(UUID(pid))
            require(identity not in self.links,'Vínculo de perfil repetido.')
            self.links[identity]=self.choice(**row)
        # A preferência antiga de duas zonas nunca habilita uma porta direta.
        for key in ('direct_leds','direct_lcd'):
            token=doc.get(key,'')
            if type(token) is str and DIGEST.fullmatch(token):setattr(self,key,token)
        doc.setdefault('preparing_swap',False)
        for k in ('resume_leds','resume_lcd','follow','tray','preparing_swap'):
            require(type(doc[k]) is bool,'Preferência inválida.')
            setattr(self,k,doc[k])
    def checked_media(self,file):
        """Conferir a cópia ao abrir o decodificador, inclusive na bandeja."""
        if isinstance(file,(str,Path)) and file:
            item_path=Path(file)
            if item_path.parent==self.root and item_path.suffix=='.mp4':
                item=self.cards.get(item_path.stem)
                if item and item.user and item_path==item.path(self.root):return item.checked(self.root)
        p=media.validate_file(file)
        if p==media.DEMO:
            return self.cards['orbita'].checked(self.root)
        if p.parent==loops.ROOT or Path(file).absolute().parent==loops.ROOT:
            require(p.stem in loops.LOOPS and p==loops.ROOT/(p.stem+'.mp4') and Path(file).absolute()==p,
                    'Escolha uma animação do Lumen.')
            return self.cards[p.stem].checked(self.root)
        if p.parent==self.root or Path(file).absolute().parent==self.root:
            card=self.cards.get(p.stem)
            require(card is not None and card.user and p==self.root/(card.id+'.mp4')
                    and Path(file).absolute()==p,'Escolha uma cópia válida da biblioteca.')
            return card.checked(self.root)
        return p
    def still_media(self,file):
        # A cópia para o L-Connect é um vídeo mesmo para uma foto. No PC,
        # basta o primeiro quadro do arquivo preparado pelo importador.
        path=Path(file)
        item=self.cards.get(path.stem)
        return bool(item and item.user and item.kind=='image' and path==self.root/(item.id+'.mp4'))
    def choice(self,card,mode=3):
        require(card in self.cards and type(mode) is int and mode in effects.EFFECTS,'Revise a cena e o efeito.')
        return Choice(card,mode)
    def document(self):
        require(self.loaded,'Verifique os arquivos da biblioteca em Configurações › Recuperação.')
        require(len(self.links)<=2000,'A biblioteca atingiu o limite de vínculos.')
        program.validate(self.slots,self.cycling,self.cards)
        require(self.stars<=self.cards.keys(),'Favorito inexistente.')
        data=dict(version=1,cards=[asdict(c) for c in self.cards.values() if c.user],
                  links={p:asdict(c) for p,c in self.links.items()},base=asdict(self.base),
                  follow=self.follow,resume_leds=self.resume_leds,resume_lcd=self.resume_lcd,tray=self.tray,
                  preparing_swap=self.preparing_swap,slots=[asdict(s) for s in self.slots],
                  cycling=self.cycling,stars=sorted(self.stars))
        if self.palettes:data['paleta']=paleta.validate(self.palettes)
        if self.indicators:data['indicadores']=measurements.validate(self.indicators)
        if self.studio!=options.fresh():data['studio']=options.validate(self.studio,self.cards)
        for key in ('direct_leds','direct_lcd'):
            token=getattr(self,key)
            if token:
                require(type(token) is str and DIGEST.fullmatch(token),'Retomada direta inválida.')
                data[key]=token
        return data
    def save(self):
        require(not self.readonly,'Arquivo preservado. Confira a recuperação e o acesso à pasta da biblioteca.')
        data=self.document()
        visual=('cards','base','links','follow','slots','cycling','stars','paleta','indicadores','studio')
        changed=any(self._last.get(k)!=data.get(k) for k in visual)
        if data['cards']!=self._last.get('cards',[]):
            old_ids={r['id'] for r in self._last.get('cards',[])}
            reserva_midia.ensure(self.cards,self.archive,only=set(self.cards)-old_ids)
        before=self._file_hash
        stamp=self.archive.write(ar.COL,data,self._candidate,expected=before,previous=changed)
        self._file_hash=stamp
        self._last=data
        self.recovered=False
        if before!=stamp:
            self.revision+=1
            reserva_midia.prune(self.cards,self.archive)
    def change(self,**kwargs):
        if not self.path.exists() and not self.previous.exists() and self.loaded and not self.readonly:
            self.archive._undo(ar.pack(self.document()))
        if 'cards' in kwargs and 'studio' not in kwargs and self.studio['mix']:
            kwargs['studio']=self.studio
        if 'studio' in kwargs:
            cards=kwargs.get('cards',self.cards)
            kwargs['studio']=options.validate(kwargs['studio'],cards)
            kwargs['cards']=compose_cards(cards,kwargs['studio'])
        prior={k:getattr(self,k) for k in kwargs}
        try:
            for k,v in kwargs.items():setattr(self,k,v)
            self.save()
        except BaseException:
            for k,v in prior.items():setattr(self,k,v)
            raise
    def bind(self,pid,choice):
        pid=str(UUID(pid))
        links=dict(self.links)
        if choice:links[pid]=self.choice(choice.card,choice.mode)
        else:links.pop(pid,None)
        extra={}
        rule=self.studio['rules'].get(pid)
        if rule and (rule['playlist'] or rule['scene']):
            extra=dict(studio=options.tweak(self.studio,'rules',pid,dict(rule,scene='',playlist='')))
        self.change(links=links,**extra)
    def add(self,card):
        require(len(self.cards)<2000,'A biblioteca está cheia.')
        require(card.user and card.id not in self.cards,'Entrada repetida.')
        card=decode_card(asdict(card))
        card.checked(self.root)
        self.change(cards=dict(self.cards,**{card.id:card}))
    def rename(self,key,name,theme):
        card=self.cards[key]
        require(card.user,'Modelos do Lumen têm tema fixo.')
        card=replace(card,name=clean(name,64),theme=clean_theme(theme))
        self.change(cards=dict(self.cards,**{key:card}))
    def remove(self,key):
        card=self.cards[key]
        require(card.user and self.base.card!=key and all(c.card!=key for c in self.links.values()),
                'Remova os vínculos e mude o padrão antes de retirar este arquivo.')
        require(all(s.card!=key for s in self.slots),'Retire o item da sequência primeiro.')
        require(all(rule['lcd']!=key for rule in self.studio.get('applications',{}).values()),
                'Cena vinculada a um aplicativo. Confira a página Por aplicativo.')
        cards=dict(self.cards)
        del cards[key]
        # Desfazer conserva uma única remoção, sem referência ao arquivo de origem.
        hold=self.root/'.ultima-remocao'
        folder(hold)
        awaiting=[]
        for ext in ('.mp4','.png'):
            p=self.root/(key+ext);q=hold/p.name
            if not p.is_file():continue
            require(p.resolve()==p and q.resolve()==q and not p.is_symlink() and not q.is_symlink(),'Local de mídia inválido.')
            if ext=='.mp4':require(assets.checksum(p)==card.digest,'Cópia divergente. Arquivo preservado.')
            if q.exists():
                require(os.path.samefile(p,q),'Já existe outra versão da cópia removida.')
            else:os.link(p,q)
            awaiting.append(q)
        data=options.tweak(self.studio,'rates',key,None)
        try:self.change(cards=cards,stars=self.stars-{key},studio=data)
        except Exception:
            for q in awaiting:q.unlink(missing_ok=True)
            raise
        for q in hold.iterdir():
            if (q not in awaiting and q.suffix in ('.png','.mp4') and KEY.fullmatch(q.stem)
                    and q.is_file() and q.resolve()==q and not q.is_symlink()):
                try:q.unlink()
                except OSError:pass
        # O original escolhido pelo usuário nunca é apagado.
        for ext in ('.mp4','.png'):
            p=self.root/(key+ext)
            if p.is_file() and p.resolve()==p and not p.is_symlink():
                try:
                    if ext=='.png' or assets.checksum(p)==card.digest:p.unlink()
                except OSError:pass
    def themes(self):return sorted({c.theme for c in self.cards.values()},key=str.casefold)
    def resolve(self,profiles):
        p=profiles.owner(self.links) if self.follow else None
        return (p,self.links[p.id]) if p else (None,self.base)

def filters(fit,angle):
    return framing.Crop(fit,angle).video_filter()

class Importer:
    """Uma conversão por vez. Mantém a ordem e não bloqueia a interface."""
    def __init__(self,root):
        self.root=root
        self.queue=SimpleQueue()
        self.thread=None
        self.stop_event=threading.Event()
        self.progress=''
        self.process=None
    def busy(self):return self.thread and self.thread.is_alive()
    def start(self,paths,theme,fit,angle,known,*,plans=None):
        require(not self.busy(),'Aguarde a importação.')
        theme=clean_theme(theme)
        require(0<len(paths)<=150,'Escolha no máximo 150 arquivos por vez.')
        require(fit in (0,1) and angle in range(4),'Enquadramento inválido.')
        paths=tuple(paths)
        plans=tuple(plans) if plans is not None else (framing.Crop(fit,angle),)*len(paths)
        require(len(paths)==len(plans) and all(type(p) is framing.Crop for p in plans),'Revise os recortes do lote.')
        self.stop_event.clear()
        self.thread=threading.Thread(target=self._batch,args=(paths,theme,plans,set(known)),
                                     daemon=False,name='SL · biblioteca local')
        self.thread.start()
    def stop(self):
        self.stop_event.set()
        media.terminate(self.process)
    def _batch(self,paths,theme,plans,known):
        errors=[]
        repeats=0
        count=0
        for n,raw in enumerate(paths,1):
            if self.stop_event.is_set():break
            self.progress=f'Convertendo {n} de {len(paths)}  ·  '+Path(raw).name[:38]
            try:
                plan=plans[n-1]
                card=self.prepare(raw,theme,plan.fit,plan.angle,known,plan=plan)
                if card:
                    self.queue.put(card)
                    known.add((card.source,theme))
                    count+=1
                else:repeats+=1
            except Exception as exc:
                if not self.stop_event.is_set():
                    msg=str(exc) if isinstance(exc,ValueError) else 'Não consegui preparar este arquivo.'
                    errors.append(Path(raw).name[:46]+' — '+msg[:115])
        self.progress=''
        self.queue.put((count,repeats,errors,self.stop_event.is_set()))
    def prepare(self,raw,theme,fit,angle,known=(),*,plan=None):
        folder(self.root)
        plan=framing.Crop(fit,angle) if plan is None else plan
        require(type(plan) is framing.Crop,'Recorte inválido.')
        p=media.validate_file(raw)
        require(0<p.stat().st_size<=SOURCE_LIMIT,'Limite de 300 MB por arquivo.')
        with p.open('rb') as f:h=hashlib.file_digest(f,'sha256')
        h.update(bytes([plan.fit,plan.angle])+plan.stamp())
        source=h.hexdigest()
        if (source,theme) in known:return None
        key=uuid4().hex
        target=self.root/(key+'.mp4')
        thumb=self.root/(key+'.png')
        require(not any(p.exists() or p.is_symlink() for p in (target,thumb)),'Identificador de mídia já utilizado.')
        complete=False
        pict=p.suffix.lower() in media.PICTURES
        try:
            args=[media.ffmpeg(),'-hide_banner','-loglevel','error','-nostdin','-n','-threads','2','-filter_threads','1']
            if pict:
                args+=['-f','rawvideo','-pix_fmt','rgb24','-s','400x400','-framerate',str(TARGET_FPS),'-i','pipe:0']
            else:
                args+=['-protocol_whitelist','file,pipe','-format_whitelist','mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi',
                    '-ss',f'{plan.start:.6f}','-i',str(p),'-vf','fps=30,'+plan.video_filter()]
            args+=['-map','0:v:0','-an','-sn','-dn','-map_metadata','-1','-map_chapters','-1','-t',f'{plan.length:.6f}',
                   '-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-crf','16','-maxrate','2400k',
                   '-bufsize','3600k','-movflags','+faststart',str(target)]
            with subprocess.Popen(args,stdin=subprocess.PIPE if pict else subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL,creationflags=media.HIDDEN) as proc:
                self.process=proc
                # O timeout de wait() sozinho não cobre uma escrita bloqueada em stdin.
                timer=threading.Timer(75.,media.terminate,(proc,)) if pict else None
                try:
                    if timer:
                        timer.daemon=True
                        timer.start()
                    require(not self.stop_event.is_set(),'Importação cancelada.')
                    kind=self._frames(p,plan,proc) if pict else 'video'
                    if pict:proc.stdin.close()
                    require(proc.wait(timeout=55)==0 and not self.stop_event.is_set(),'Mídia incompleta ou incompatível.')
                finally:
                    if timer:timer.cancel()
                    media.terminate(proc)
                    self.process=None
            digest=assets.checksum(target)
            with closing(media.Movie(target,0)) as movie:
                img=movie.next()
                img.resize((164,164),Image.Resampling.LANCZOS).save(thumb)
            require(not self.stop_event.is_set(),'Importação cancelada.')
            name=clean(p.stem[:64],64)
            card=Card(key,name,clean_theme(theme),kind,digest,source)
            complete=True
            return card
        finally:
            if not complete:
                for file in (target,thumb):
                    try:file.unlink(missing_ok=True)
                    except OSError:pass
    def _frames(self,p,plan,proc):
        start=time.monotonic()
        frames=0
        seconds=0.
        with closing(media.Picture(p,plan.fit,crop=plan)) as reader:
            while not self.stop_event.is_set():
                require(time.monotonic()-start<70,'Tempo máximo de conversão excedido.')
                try:reader.im.seek(reader.index)
                except EOFError:break
                if not reader.still and seconds<plan.start:
                    dt=max(.012,min(60.,float(reader.im.info.get('duration',100) or 100)/1000))
                    if seconds+dt<=plan.start:
                        seconds+=dt
                        reader.index+=1
                        continue
                frame=reader.next()
                seconds+=reader.duration
                out=frame.tobytes()
                visible=min(plan.length,seconds if reader.still else seconds-plan.start)
                needed=max(1,round(visible*TARGET_FPS))
                while frames<needed and not self.stop_event.is_set():
                    proc.stdin.write(out)
                    frames+=1
                if reader.still or seconds>=plan.start+plan.length:break
            require(frames>0 or self.stop_event.is_set(),'O início fica depois do fim da animação.')
            return 'image' if reader.still else 'gif'

