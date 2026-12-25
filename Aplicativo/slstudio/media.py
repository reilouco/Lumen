"""Leitor local 400×400. A reprodução é silenciosa. O envio é feito à parte."""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime
import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import math, os, subprocess, threading, time, io, warnings
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageChops
from slguard.windows import KERNEL, fn, PTR
from .color import verify, css
from .geometry import ORDER,palette
from . import faces,framing,paleta,measurements
from . import idioma

SIZE=400
FPS=15
PICTURES={'.jpg','.jpeg','.png','.gif','.webp','.bmp','.apng','.tif','.tiff'}
VIDEOS={'.mp4','.m4v','.mov','.mkv','.avi','.webm'}
FACES=('Relógio','CPU e memória','CPU e RPM  ·  °C ou %','Cores do Artemis','Foto, GIF ou vídeo','Ambiente da SL','Órbita SL  ·  vídeo de exemplo')
PANEL_KEYS=('cpu','load','rpm','gpu','gpu-load')
FACES+=('Núcleo  ·  CPU  °C ou %','Pulso  ·  CPU  %','Turbina  ·  SL  RPM','Cobalto  ·  GPU  °C ou %','Horizonte  ·  GPU  %')
FACES+=tuple(p.title+'  ·  '+(' e '.join(k.upper() for k in measurements.DEVICES[key])+'  °C ou %'
              if key in measurements.DEVICES else p.detail) for key,p in faces.MODELS.items())
DEMO=Path(__file__).resolve().parents[1]/'Órbita SL.mp4'
FITS=('Preencher','Encaixar')
ANGLES=('0°','90°','180°','270°')
DIAS=('SEG','TER','QUA','QUI','SEX','SÁB','DOM')
MESES=('JAN','FEV','MAR','ABR','MAI','JUN','JUL','AGO','SET','OUT','NOV','DEZ')
DARK='#080e18';INK='#eef5ff';MUTED='#9aafc9';ACCENT='#60e2cb';YELLOW='#ffc687'
HIDDEN=getattr(subprocess,'CREATE_NO_WINDOW',0)

@dataclass(frozen=True)
class Screen:
    face:int=0
    file:str=''
    fit:int=0
    angle:int=0
    ring:bool=True
    title:str=''
    layout:str=''
    def __post_init__(self):
        from .options import MIX
        if type(self.layout) is not str or self.layout and not MIX.fullmatch(self.layout):
            raise ValueError('Composição inválida.')
        if (any(type(x)!=int for x in (self.face,self.fit,self.angle)) or not isinstance(self.file,str)
                or self.face not in range(len(FACES)) or self.fit not in (0,1) or self.angle not in range(4)):
            raise ValueError('Opção de tela inválida.')
        if not isinstance(self.title,str) or len(self.title)>22 or type(self.ring)!=bool:
            raise ValueError('Use uma legenda de até 22 caracteres.')

@lru_cache(maxsize=40)
def font(size,bold=True):
    return ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/('segoeuib.ttf' if bold else 'segoeui.ttf')),size)
def label(d,xy,string,size,color=INK,bold=True,limit=340):
    string=idioma.tr(string)
    while size>10 and d.textlength(string,font=font(size,bold))>limit:size-=2
    d.text(xy,string,font=font(size,bold),anchor='mm',fill=color)
def xy(i,n,r):
    a=math.tau*i/n
    return (round(200+r*math.sin(a)),round(200-r*math.cos(a)))
def arc_at(i):
    # O arco esquerdo percorre o lado esquerdo do círculo de cima para baixo.
    sign,inner,row,n=ORDER[i]
    step=180/n
    start=90+step*(n-1-row) if sign<0 else -90+step*row
    return (23 if inner else 9),start+.65,start+step-.65
ARCS=tuple(arc_at(i) for i in range(40))
def ring(d,px):
    for (inset,a,b),rgb in zip(ARCS,px,strict=True):
        d.arc((inset,inset,399-inset,399-inset),a,b,fill=rgb,width=10)

def ambient(px):
    # Quatro faixas da SL, das externas às internas. Só usa amostras RGB do
    # dispositivo virtual. Nenhuma captura de monitor ou de janela.
    if not px:return background().copy()
    colors=verify(px)
    strip=Image.new('RGB',(SIZE,4))
    for y,row in enumerate((colors[12:20],colors[:12],colors[20:32],colors[32:])):
        ramp=Image.new('RGB',(len(row),1))
        ramp.putdata(row)
        strip.paste(ramp.resize((SIZE,1),Image.Resampling.BILINEAR),(0,y))
    return strip.resize((SIZE,SIZE),Image.Resampling.BILINEAR).transpose(Image.Transpose.TRANSPOSE)

def caption(im,text):
    if not text.strip():return
    overlay=Image.new('RGBA',(400,400))
    d=ImageDraw.Draw(overlay)
    size=26
    while size>11 and d.textlength(text,font=font(size))>254:size-=1
    half=round(min(137,d.textlength(text,font=font(size))/2+18))
    d.rounded_rectangle((200-half,243,200+half,291),22,fill=(4,9,15,191))
    label(d,(200,265),idioma.verbatim(text),size,INK,limit=252)
    im.paste(overlay,(0,0),overlay)
@lru_cache(maxsize=1)
def background():
    im=Image.new('RGB',(SIZE,SIZE),DARK);d=ImageDraw.Draw(im)
    for i in range(200,2,-3):
        q=int(16*((200-i)/200)**1.35)
        d.ellipse((200-i,200-i,200+i,200+i),fill=(8+q//3,14+q,24+q))
    return im

def meter(d,percent,clr):
    d.arc((36,36,363,363),150,390,fill='#1d3043',width=16)
    if percent is not None and percent>0:
        d.arc((36,36,363,363),150,150+min(1,percent/100)*240,fill=clr,width=16)

@dataclass(frozen=True)
class Values:
    load:int|None=None
    memory:int|None=None
    rpm:int|None=None
    temp:float|None=None
    gpu_temp:float|None=None
    gpu_load:int|None=None
    pwm:int|None=None
    fps:float|None=None
    profile:str=''
    game_fps:float|None=None
    palette:tuple[str,...]=paleta.DEFAULT
    cpu_mode:str=''
    gpu_mode:str=''
    vram:int|None=None
    hot:int|None=None
    watts:int|None=None
    ms:float|None=None
    p99:float|None=None
    times:tuple=()
    music:object=None
    life:object=None
    theme:object=None
    aligned:bool=False

class Memory(C.Structure):
    _fields_=[('size',W.DWORD),('used',W.DWORD),('other',C.c_uint64*7)]
class LocalCounters:
    """System CPU time and memory use, without admin or a driver."""
    def __init__(self):self.prev=None
    def read(self):
        idle,kernel,user=C.c_ulonglong(),C.c_ulonglong(),C.c_ulonglong()
        load=ram=None
        if fn(KERNEL,'GetSystemTimes',W.BOOL,*([PTR(C.c_ulonglong)]*3))(C.byref(idle),C.byref(kernel),C.byref(user)):
            total=kernel.value+user.value
            if self.prev and total>self.prev[0]:
                load=min(100,max(0,round(100*(1-(idle.value-self.prev[1])/(total-self.prev[0])))))
            self.prev=(total,idle.value)
        memory=Memory();memory.size=C.sizeof(memory)
        if fn(KERNEL,'GlobalMemoryStatusEx',W.BOOL,PTR(Memory))(C.byref(memory)) and memory.used<=100:
            ram=memory.used
        return load,ram

def dash(n,suffix=''):return '—' if n is None else str(round(n))+suffix

def face(config,values,px,now=None):
    now=now or datetime.now()
    px=verify(px) if px is not None else None
    if config.face>=faces.NATIVE:
        from .dials import Dial
        return Dial(faces.KEYS[config.face-faces.NATIVE]).draw(values,px,now)
    im=background().copy();d=ImageDraw.Draw(im)
    if config.face>=7:
        from .instruments import draw
        return draw(PANEL_KEYS[config.face-7],values)
    if config.face==0:
        for i in range(60):
            d.line((xy(i,60,150 if i%5==0 else 158),xy(i,60,163)),fill=MUTED if i%5==0 else '#32455e',width=3 if i%5==0 else 2)
        d.ellipse([a-6 for a in xy(now.second,60,156)]+[a+6 for a in xy(now.second,60,156)],fill=ACCENT)
        label(d,(200,116),idioma.verbatim(config.title) or idioma.calendar(now,'   '),22,ACCENT,limit=220)
        label(d,(200,188),now.strftime('%H:%M'),88)
        label(d,(200,269),now.strftime('%S'),38,MUTED,False)
    elif config.face==1:
        meter(d,values.load,ACCENT)
        label(d,(200,104),idioma.verbatim(config.title) or 'USO DA CPU',21,ACCENT,limit=180)
        label(d,(200,184),dash(values.load,'%'),90)
        label(d,(200,268),'MEMÓRIA',17,MUTED)
        label(d,(200,305),dash(values.memory,'%'),37)
    elif config.face==2:
        value,symbol=measurements.read(values,'cpu')
        usage=symbol=='%'
        hot=value is not None and value>=(90 if usage else 70)
        c=YELLOW if hot else ACCENT
        meter(d,value,c)
        label(d,(200,103),idioma.verbatim(config.title) or ('USO DA CPU' if usage else 'PROCESSADOR'),20,c,limit=196)
        label(d,(200,180),dash(value,'%' if usage else '°C'),84)
        if usage and values.rpm is None:
            label(d,(200,268),'MEMÓRIA',17,MUTED)
            label(d,(200,309),dash(values.memory,'%'),40)
        elif values.rpm is None and values.load is not None:
            label(d,(200,268),'USO DA CPU',17,MUTED)
            label(d,(200,309),dash(values.load,'%'),40)
        else:
            label(d,(200,268),'SL   /   RPM',17,MUTED)
            label(d,(200,309),dash(values.rpm),40)
    elif config.face==3:
        if px:
            for i,c in enumerate(px):
                u,a,z=ARCS[i]
                margin=42 if u==9 else 76
                d.arc((margin,margin,399-margin,399-margin),a,z,fill=c,width=5+round(max(c)*.10))
        label(d,(200,155),idioma.verbatim(config.title) or 'ARTEMIS',18,ACCENT,limit=185)
        label(d,(200,206),str(len(set(px))) if px else '—',64)
        label(d,(200,264),'CORES' if px and len(set(px))!=1 else ('COR' if px else 'SEM SINAL'),16,MUTED)
    elif config.face==5:
        im=ambient(px)
        if not px:label(ImageDraw.Draw(im),(200,185),'SEM SINAL',24,MUTED)
    else:
        label(d,(200,171),'MÍDIA LOCAL',21,ACCENT)
        label(d,(200,221),'Escolha um arquivo',23)
    return im

def fit_frame(im,fit,crop=None):
    converted=framing.source_rgb(im)
    if crop is not None:return crop.picture(converted)
    target=(SIZE,SIZE)
    if fit==0:return ImageOps.fit(converted,target,method=Image.Resampling.LANCZOS)
    return ImageOps.pad(converted,target,method=Image.Resampling.LANCZOS,color='black')

def compose(im,conf,px):
    if im.mode!='RGB' or im.size!=(SIZE,SIZE):raise ValueError('Formato de tela inesperado.')
    im=im.copy()
    if conf.face in (4,5,6):caption(im,conf.title)
    if conf.ring and px is not None:ring(ImageDraw.Draw(im),verify(px))
    if conf.angle:im=im.transpose((None,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90)[conf.angle])
    return im
def validate_file(path):
    if not path or not isinstance(path,(str,Path)) or str(path).startswith(('\\\\','//')):raise ValueError('Escolha um arquivo local.')
    p=Path(path).resolve(strict=True)
    if str(p).startswith(('\\\\','//')) or not p.is_file() or p.suffix.lower() not in PICTURES|VIDEOS:
        raise ValueError('Formato de mídia não reconhecido.')
    return p

def ffmpeg():
    import imageio_ffmpeg as mod
    root=Path(mod.__file__).resolve().parent/'binaries'
    exe=Path(mod.get_ffmpeg_exe()).resolve()
    if exe.parent!=root or not exe.is_file() or exe.suffix.lower()!='.exe':raise ValueError('FFmpeg local indisponível.')
    return str(exe)


def terminate(process):
    """Interromper apenas o processo filho capturado, mesmo durante o fechamento."""
    if process is not None:
        try:
            if process.poll() is None:process.terminate()
        except (OSError,ValueError):pass


class ReadDeadline:
    """Um vigia por decodificador. Dorme durante a leitura e quando está ocioso."""
    def __init__(self,process,timeout=6.):
        self.process=process
        self.timeout=timeout
        self.until=None
        self.closed=self.expired=self.awake=False
        self.signal=threading.Event()
        self.lock=threading.Lock()
        self.worker=threading.Thread(target=self._watch,name='SL · limite do vídeo',daemon=True)
        self.worker.start()
    def _watch(self):
        left=None
        while True:
            self.signal.wait(left)
            with self.lock:
                self.signal.clear()
                if self.closed:return
                left=None if self.until is None else self.until-time.monotonic()
                self.awake=left is not None
                if left is not None and left<=0:
                    self.expired=True
                    break
        terminate(self.process)
    def read(self,size):
        with self.lock:
            if self.closed or self.expired:raise ValueError('Leitor de vídeo indisponível.')
            self.until=time.monotonic()+self.timeout
            # Um único despertar por janela, sem criar um timer por quadro.
            if not self.awake:
                self.awake=True
                self.signal.set()
        try:
            data=self.process.stdout.read(size)
        except OSError as exc:
            if self.expired:raise ValueError('O decodificador de vídeo parou de responder.') from exc
            raise
        finally:
            with self.lock:self.until=None
        if self.expired:raise ValueError('O decodificador de vídeo parou de responder.')
        return data
    def close(self):
        with self.lock:
            self.closed=True
            self.signal.set()


def clip_length(path):
    """Ler só mvhd do MP4 preparado. Sem analisar todos os quadros nem abrir processos."""
    try:
        with Path(path).open('rb') as f:
            end=f.seek(0,2)
            pos=0
            for _ in range(64):
                if pos+8>end:break
                f.seek(pos)
                size=int.from_bytes(f.read(4),'big')
                kind=f.read(4)
                if size==1:size=int.from_bytes(f.read(8),'big')
                if size<8 or pos+size>end:break
                if kind==b'moov':
                    end=pos+size
                    pos=f.tell()
                    continue
                if kind==b'mvhd':
                    ver=f.read(1)
                    if ver not in (b'\0',b'\1'):break
                    n=8 if ver==b'\1' else 4
                    f.seek(3+2*n,1)
                    unit=int.from_bytes(f.read(4),'big')
                    frames=int.from_bytes(f.read(n),'big')
                    if unit and frames and 0<frames/unit<=100:return frames/unit
                    break
                pos+=size
    except (OSError,ValueError):pass
    return 0.

class Movie:
    def __init__(self,path,fit,*,once=False,offset=0.,fps=FPS):
        self.fps=fps
        length=clip_length(path) if offset>.06 else 0
        seek=min(offset%length,max(0.,length-2/FPS)) if length else 0.
        self.tail=seek>=1/FPS
        self.repeat_from_start=(path,fit) if self.tail and not once else None
        self.once=once or self.tail
        self.p=None
        self.duration=1/fps
        self.count=0
        self.still=False
        scale='scale=400:400:force_original_aspect_ratio='
        form='increase:flags=lanczos,crop=400:400' if not fit else 'decrease:flags=lanczos,pad=400:400:(ow-iw)/2:(oh-ih)/2:color=black'
        args=[ffmpeg(),'-nostdin','-hide_banner','-loglevel','error','-threads','2','-filter_threads','1',
              '-protocol_whitelist','file,pipe','-format_whitelist','mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi',
              '-stream_loop','0' if self.once else '-1',*(['-ss',f'{seek:.6f}'] if self.tail else []),
                '-i',str(path),'-map','0:v:0','-an','-sn','-dn','-vf',f'fps={fps},'+scale+form+',setsar=1',
              '-f','rawvideo','-pix_fmt','rgb24','-threads','1','pipe:1']
        self.p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=HIDDEN)
        try:self.limit=ReadDeadline(self.p)
        except BaseException:
            terminate(self.p)
            self.p.stdout.close()
            self.p.wait(1.)
            raise
    def next(self):
        data=self.limit.read(SIZE*SIZE*3)
        if not data and self.once and (self.count or self.tail) and self.p.wait(timeout=1.)==0:
            if self.repeat_from_start:
                # O primeiro trecho começa na posição salva. Nos ciclos seguintes
                # o FFmpeg percorre o filme inteiro, inclusive a abertura.
                count=self.count
                path,fit=self.repeat_from_start
                self.close()
                self.__init__(path,fit,fps=self.fps)
                self.count=count
                return self.next()
            raise StopIteration
        if len(data)!=SIZE*SIZE*3:raise ValueError('Não foi possível ler o vídeo. Tente MP4 com H.264.')
        self.count+=1
        return Image.frombytes('RGB',(SIZE,SIZE),data)
    def close(self):
        if self.p is not None:
            self.limit.close()
            terminate(self.p)
            try:
                try:self.p.wait(1)
                except subprocess.TimeoutExpired:self.p.kill();self.p.wait(1)
            finally:self.p.stdout.close()

class Picture:
    def __init__(self,path,fit,crop=None):
        self.fit=fit
        self.crop=crop
        self.duration=1.
        self.count=0
        self.im=Image.open(path,formats=['PNG','JPEG','GIF','WEBP','BMP','TIFF'])
        if self.im.width*self.im.height>40_000_000:
            self.close()
            raise ValueError('Para a tela, selecione uma imagem de até 40 megapixels.')
        self.still=not getattr(self.im,'is_animated',False)
        self.index=int(self.im.format=='PNG' and self.im.info.get('default_image',False) and not self.still)
        self.first=self.index
    def next(self):
        try:self.im.seek(self.index)
        except EOFError:
            self.index=self.first
            self.im.seek(self.index)
        if self.im.width*self.im.height>40_000_000:
            raise ValueError('Um quadro ultrapassou o limite de 40 megapixels.')
        output=fit_frame(self.im,self.fit,self.crop)
        self.duration=1. if self.still else max(.012,min(60.,float(self.im.info.get('duration',100) or 100)/1000))
        self.count+=1
        if not self.still:self.index+=1
        return output
    def close(self):self.im.close()

def reader(path,fit=0,*,offset=0.,fps=FPS):
    p=validate_file(path)
    if p.suffix.lower() in VIDEOS:return Movie(p,fit,offset=offset,fps=fps)
    return Picture(p,fit)

class Renderer:
    """Composição fora da janela e da malha térmica. Só mantém o quadro mais recente."""
    def __init__(self,get_state,options,*,paused=False,still_media=None,checked_media=None,values_only=None):
        self.values_only=values_only
        self.still_media=still_media
        self.checked_media=checked_media
        self._rendered=(None,0,(None,0.,0,''))
        self.get_state=get_state
        self.options=options
        self.stop=threading.Event()
        self.wake=threading.Event()
        self.running=None
        self.paused=paused
        self.revision=0
        self.rate=FPS
        self.dynamic=False
        self.thermal=None
        self.stylist=None
        self.offset=lambda scene:0.
        self.worker=threading.Thread(target=self.loop,daemon=True,name='SL · composição LCD')
        self.worker.start()
    @property
    def snapshot(self):
        # A mídia anterior pode continuar na memória enquanto a próxima abre.
        # Nunca a apresente como se fosse parte da nova seleção.
        scene,revision,frame=self._rendered
        if scene!=self.options() or revision!=self.revision:
            return (None,0.,frame[2],'')
        return frame
    def inputs(self,conf):
        # Sem o anel, o relógio e os arquivos não usam sensores nem o mapa RGB.
        extra=faces.model(conf.face)
        if not conf.ring and extra and extra.needs in ('festas','glitch'):return None,Values()
        if not conf.ring and conf.face not in (3,5) and not (extra and extra.needs=='rgb'):
            if conf.face in (0,4,6):return None,None
            if self.values_only is not None:return None,self.values_only()
        return self.get_state()
    def pause(self,value):
        if self.paused!=value:
            self.paused=value
            self.wake.set()
    def notify(self,restart=False):
        if restart:self.revision+=1
        self.wake.set()
    def close(self):
        self.stop.set();self.wake.set()
        current=self.running
        if isinstance(current,Movie):terminate(current.p)
        self.worker.join(1.5)
    def loop(self):
        media=key=latest=last=dial=None;seq=0;bad=None
        deadline=0.
        try:
            while not self.stop.is_set():
                if self.paused:
                    if media:
                        media.close()
                        media=key=self.running=None
                    self.wake.wait()
                    self.wake.clear()
                    continue
                start=time.monotonic()
                conf=self.options()
                new=(conf.face,conf.file,conf.fit,self.revision)
                silent_music=False
                try:
                    alert=self.thermal
                    if alert is not None:
                        # O aviso também funciona com vídeo em cache, cena sem
                        # sensores ou mídia com erro. Não compor duas cenas.
                        from .termico_art import draw
                        if media:media.close()
                        media=self.running=key=dial=bad=latest=None
                        stamp=('thermal',alert,conf.angle,new[-1],conf)
                        pulse=alert.effect!='solid'
                        if pulse or stamp!=last:
                            fr=draw(alert,start,conf.angle)
                            seq+=1;last=stamp
                        else:fr=self._rendered[2][0]
                        if self.options()==conf and self.revision==new[-1] and self.thermal is not None:
                            self._rendered=(conf,new[-1],(fr,time.monotonic(),seq,''))
                        span=1/self.rate if pulse else .30
                        self.wake.wait(max(.002,start+span-time.monotonic()));self.wake.clear()
                        continue
                    if new!=key:
                        if media:media.close()
                        last=latest=media=bad=dial=None;key=new;deadline=0.
                        if conf.face>=faces.NATIVE:
                            from .dials import Dial
                            dial=Dial(faces.KEYS[conf.face-faces.NATIVE])
                            dial.start=start-self.offset(conf)
                        if conf.face==4 and conf.file:
                            media=reader(self.checked_media(conf.file) if self.checked_media else conf.file,conf.fit,offset=self.offset(conf),fps=self.rate)
                            if self.still_media and self.still_media(conf.file):
                                latest=media.next()
                                media.close()
                                media=None
                        elif conf.face==6:media=reader(self.checked_media(DEMO) if self.checked_media else DEMO,conf.fit,offset=self.offset(conf),fps=self.rate)
                        self.running=media
                    if bad:
                        self._rendered=(conf,new[-1],(None,time.monotonic(),seq,bad[:155]))
                        # Só uma troca de cena ou uma nova revisão libera a mídia com falha.
                        self.wake.wait();self.wake.clear()
                        continue
                    px,values=self.inputs(conf)
                    decorator=self.stylist
                    if decorator:
                        try:px,values=decorator.prepare(conf,px,values,start)
                        except Exception:
                            decorator.error='Os dados extras não estão disponíveis.'
                            decorator=None
                    if media:
                        if latest is None or (not media.still and start>=deadline):
                            latest=media.next()
                            deadline=max(deadline,start-.14)+media.duration if deadline else start+media.duration
                            if not media.still:
                                for _ in range(4):
                                    if deadline>start:break
                                    latest=media.next()
                                    deadline+=media.duration
                    now=datetime.now()
                    if conf.face==faces.MUSIC and (values.music is None or
                            not values.music[0] and not any(values.music[1])):
                        silent_music=True
                        value_key=('silêncio',px if values.music and values.music[2]['artemis'] else None)
                    elif dial is not None and dial.key=='spotify' and values.life and not values.life.song.playing:
                        # Sem faixa ou em pausa, o desenho só muda com os dados do
                        # Spotify e as opções da cena. Manter o envio USB normal.
                        v=values.life
                        value_key=('pausa',id(v.config),v.song.id,v.song.state,v.song.at,v.song.duration,
                                   id(v.song.cover),v.song.palette)
                        silent_music=True
                    elif dial is not None and dial.key=='fluidez':
                        # Sem jogo ou entre relatórios do PresentMon, o gráfico não muda.
                        # Reutilizar o último desenho sem deixar vencer seu carimbo USB.
                        value_key=(values.game_fps,values.ms,values.p99,values.times)
                    elif dial is not None:
                        value_key=seq
                    elif conf.face>=7:
                        from .instruments import metric
                        # A tela mostra unidades inteiras. Não redesenhar um painel
                        # idêntico para cada centésimo de grau recebido.
                        value_key=(dash(metric(PANEL_KEYS[conf.face-7],values)),values.cpu_mode,values.gpu_mode)
                    elif conf.face==1:value_key=values.load,values.memory
                    elif conf.face==2:
                        value_key=values.cpu_mode,measurements.read(values,'cpu'),values.rpm,(
                            (values.memory if values.cpu_mode=='uso' else values.load) if values.rpm is None else None)
                    else:value_key=None
                    stamp=(conf,media.count if media else None,value_key,
                            now.replace(microsecond=0) if conf.face==0 else None,px if conf.ring or conf.face in (3,5) else None)
                    if decorator:
                        try:stamp+=(decorator.stamp(px,values,now),)
                        except Exception:decorator=None
                    if last!=stamp:
                        base=dial.draw(values,px,now) if dial else latest or face(conf,values,px,now)
                        fr=compose(base,conf,px) if not dial or conf.angle or conf.ring else base
                        if decorator and not decorator.error:
                            try:fr=decorator.finish(fr,px,values,now)
                            except Exception:decorator.error='Camada pausada. Confira a composição.'
                        if self.options()==conf and self.revision==new[-1]:
                            seq+=1;last=stamp
                            self._rendered=(conf,new[-1],(fr,time.monotonic(),seq,''))
                    elif self._rendered[2][0] is not None:
                        self._rendered=(conf,new[-1],(self._rendered[2][0],time.monotonic(),seq,''))
                except Exception as exc:
                    bad=str(exc) if isinstance(exc,ValueError) else 'Não foi possível abrir a mídia local. Confira o formato e o caminho.'
                    self._rendered=(conf,new[-1],(None,time.monotonic(),seq,bad[:155]))
                    if media:media.close()
                    media=self.running=None
                animated=conf.ring or conf.face in (3,5) or (media is not None and not media.still) or (
                          self.stylist and self.stylist.fast())
                # O visor USB pede um carimbo recente, mesmo se a imagem for a mesma.
                # Painéis e imagens sem anel só precisam acompanhar os sensores.
                period=1/self.rate if animated else 1/min(self.rate,dial.meta.fps) if dial else .32
                if silent_music and not conf.ring and not (self.stylist and self.stylist.fast()):
                    # A primeira nota também desperta o compositor pelo pipe.
                    period=max(period,.22)
                self.wake.wait(max(.002,start+period-time.monotonic()));self.wake.clear()
        finally:
            if media:media.close()
            self.running=None
