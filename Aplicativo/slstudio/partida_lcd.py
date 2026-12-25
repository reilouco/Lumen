"""Imagem de partida do visor, independente de cenas e da retomada de sessão."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib,io,math,re,subprocess,threading,time
from PIL import Image
from . import arquivo as ar,idioma

T=idioma.local
SIZE=400
MAX_JPEG=100_000
LOGO_SHA='2ce33dcec96cd4ed77b02b2f9b298dbd883c1ff9ee68558eb49f6168476b2e3e'
HISTORY=re.compile(r'([0-9]{20})-([a-f0-9]{64})\.png')
SENT=('RESPOSTA','TRANSFERIDO')
BLOCKED=('MODELO','OCUPADO','DIFERENTE','AGUARDE')
def folder():
    return ar.BASE/'InicioLCD'

def read_image(path):
    from .recorte_boot import read_image as decode
    return decode(path)

def factory_logo():
    """Uma cópia do logotipo desta SL, nunca uma leitura da memória da fan."""
    try:
        blob=ar.read(folder()/'lian-li.png',ar.MIB)
        if ar.sha(blob)==LOGO_SHA:
            with Image.open(io.BytesIO(blob),formats=('PNG',)) as src:
                im=Image.new('RGB',src.size)
                im.paste(src.convert('RGB'),mask=src.convert('RGBA').getchannel('A'))
                return im
    except (OSError,ValueError):pass
    return None

def recent():
    """Retornar apenas imagens locais com nome, conteúdo e dimensões válidos."""
    root=folder()
    if not root.is_dir():return []
    items=[]
    for p in sorted(ar.regular(root).glob('*.png'),reverse=True):
        m=HISTORY.fullmatch(p.name)
        if not m:continue
        try:
            blob=ar.read(p,600_000)
            if ar.sha(blob)!=m[2]:continue
            with Image.open(io.BytesIO(blob),formats=('PNG',)) as f:
                if f.size==(SIZE,SIZE) and f.mode=='RGB':
                    items.append((p,int(m[1]),f.copy()))
        except (OSError,ValueError,Image.DecompressionBombError):continue
    return items

def remember(pixels):
    """Guardar a entrada exata do codificador para não recomprimir um JPEG já degradado."""
    img=Image.frombytes('RGB',(SIZE,SIZE),pixels,'raw','BGR')
    buf=io.BytesIO()
    img.save(buf,format='PNG',compress_level=2)
    raw=buf.getvalue()
    sha=ar.sha(raw)
    old=recent()
    stamp=max(time.time_ns(),old[0][1]+1 if old else 0)
    target=folder()/f'{stamp:020d}-{sha}.png'
    if old and old[0][0].stem.endswith(sha):return
    ar.durable(target,raw)
    if ar.sha(ar.read(target,600_000))!=sha:raise OSError()
    keep=ar.MAX_VERSIONS-1
    for p,_,_ in old:
        if p.stem.endswith(sha) or not keep:ar.regular(p).unlink(missing_ok=True)
        else:keep-=1

def crop(source,zoom=100,x=0.,y=0.,angle=0,fit=False):
    """Deslocamentos em pixels do visor. A mesma transformação serve à prévia e ao envio."""
    if angle not in range(4) or not 25<=zoom<=400 or not all(math.isfinite(v) for v in (x,y)):
        raise ValueError('Enquadramento inválido.')
    img=source if angle==0 else source.transpose((None,Image.Transpose.ROTATE_270,
            Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90)[angle])
    scale=SIZE/(max(img.size) if fit else min(img.size))*zoom/100
    side=SIZE/scale
    x0=(img.width-side)/2-x/scale
    y0=(img.height-side)/2-y/scale
    if not x and not y and img.size==(SIZE,SIZE) and zoom==100:return img.copy()
    # Reduzir com filtro de área para preservar texto fino e evitar serrilhados.
    if scale<1. and x0>=0 and y0>=0 and x0+side<=img.width and y0+side<=img.height:
        return img.resize((SIZE,SIZE),Image.Resampling.LANCZOS,box=(x0,y0,x0+side,y0+side))
    # Amostrar só a área visível, inclusive em panoramas e com ampliação.
    return img.transform((SIZE,SIZE),Image.Transform.EXTENT,(x0,y0,x0+side,y0+side),
                         resample=Image.Resampling.BICUBIC,fillcolor='black')

@dataclass(frozen=True,slots=True)
class Photo:
    pixels:bytes
    jpeg:bytes
    def preview(self):
        with Image.open(io.BytesIO(self.jpeg),formats=('JPEG',)) as im:
            if im.size!=(SIZE,SIZE):raise ValueError('400 × 400')
            return im.convert('RGB')

def prepare(frame):
    from . import display
    pixels=display.raw(frame)
    try:
        data=subprocess.run([display.exe(),'--amostra-inicio'],input=pixels,capture_output=True,
                            timeout=6,creationflags=display.HIDDEN,check=True).stdout
        if not 0<len(data)<=MAX_JPEG:raise ValueError()
        item=Photo(pixels,data)
        item.preview()
        return item
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        raise ValueError(T('Não foi possível preparar a imagem. Escolha outra.',
                           'Could not prepare this image. Choose a different one.',
                           'Préparation impossible. Choisissez une autre image.')) from exc

def transmit(pipe,photo):
    """Único chamador real é o consumidor do LCD, entre dois quadros. Sem repetição."""
    from .display import LCDInterrupted
    if type(photo) is not Photo or len(photo.pixels)!=SIZE*SIZE*3 or not 0<len(photo.jpeg)<=MAX_JPEG:
        raise ValueError('Imagem inválida.')
    message=b'\xb7LUMEN:BOOT:1'+hashlib.sha256(photo.jpeg).digest()+photo.pixels
    pipe.pending=time.monotonic()+7.
    try:
        if pipe.proc.stdin.write(message)!=len(message):raise OSError()
        pipe.proc.stdin.flush()
        words=pipe.proc.stdout.readline(128).strip().split()
        if len(words)!=3 or words[0]!=b'INICIO':raise ValueError()
        code,length=words[1].decode('ascii'),int(words[2])
        if code in BLOCKED:
            if length!=0 and (code!='MODELO' or length!=len(photo.jpeg)):raise ValueError()
        elif length!=len(photo.jpeg) or code not in (('SIMULADO',) if pipe.simulate else (*SENT,'INCERTO')):
            raise ValueError()
        return code
    except (OSError,ValueError,AttributeError) as exc:
        raise LCDInterrupted('A comunicação com o componente do LCD foi interrompida.') from exc
    finally:
        pipe.pending=None

@dataclass(slots=True)
class Request:
    pipe:object
    device:str
    photo:Photo
    deadline:float

class Slot:
    """Uma autorização para uma única sessão USB. A retomada normal jamais grava."""
    def __init__(self):
        self.lock=threading.Lock()
        self.pending=None
        self.busy=False
        self.after=0.
        self.result=''
        self.saved=False
        self.count=0
    @staticmethod
    def session(lcd):
        pipe=lcd.pipe
        if (not pipe or lcd.simulation or pipe.simulate or not lcd.active() or lcd.user_stop
                or lcd.stop_event.is_set() or lcd.sleep_mode or not lcd.last_device
                or lcd.motor.state.alarm or getattr(lcd.render,'thermal',None) is not None
                or not lcd.replies or not 0<=time.monotonic()-lcd.last_reply<=3.):
            return None
        return pipe,lcd.last_device
    def _expire(self):
        if self.pending and self.pending.deadline<time.monotonic():
            self.pending=None
            self.result='EXPIRADO'
    def status(self):
        with self.lock:
            self._expire()
            wait=max(0,math.ceil(self.after-time.monotonic()))
            return self.busy or self.pending is not None,self.result,self.saved,wait,self.count
    def offer(self,lcd,session,photo):
        with self.lock:
            self._expire()
            if (self.pending or self.busy or time.monotonic()<self.after or not session
                    or session!=self.session(lcd) or type(photo) is not Photo):return False
            self.result=''
            self.saved=False
            self.pending=Request(*session,photo,time.monotonic()+3.)
            return True
    def cancel(self):
        with self.lock:
            if self.pending:
                self.pending=None
                self.result='EXPIRADO'
    def process(self,lcd,pipe,device):
        from . import display
        with self.lock:
            self._expire()
            job=self.pending
            if job is None:return
            self.pending=None
            self.busy=True
        code='EXPIRADO'
        saved=False
        attempted=False
        try:
            if job.pipe is not pipe or device!=job.device or pipe.simulate:return
            try:
                display.check_idle()
                if display.lcd_instance()!=device:return
            except (OSError,RuntimeError,ValueError):
                code='OCUPADO'
                return
            if time.monotonic()>job.deadline or self.session(lcd)!=(pipe,device):return
            # Consumido antes do primeiro byte, mesmo se o transporte falhar.
            attempted=True
            code='INCERTO'
            code=transmit(pipe,job.photo)
            if code in SENT:
                try:
                    remember(job.photo.pixels)
                    saved=True
                except (OSError,ValueError,OverflowError,RuntimeError):pass
        finally:
            with self.lock:
                if attempted:self.after=time.monotonic()+10.
                self.result=code
                self.saved=saved
                self.count+=1
                self.busy=False
