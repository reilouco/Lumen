"""Sessão local e somente leitura do Spotify para Windows. Metadados nunca vão ao disco."""
from __future__ import annotations
from dataclasses import dataclass,field
import colorsys,io,struct,subprocess,threading,time
from pathlib import Path
from PIL import Image,ImageOps
from . import assets,aurora

HELPER=Path(__file__).with_name('SpotifySL.exe')
CHECK='7a73766e2083b81a86757d344790c97d51fc3c543441260d1355be3035a6dba9'
HEADER=struct.Struct('<4sIiiiiIIIIII')
FALLBACK=aurora.PALETTES['Jade']
SAME=0xffffffff

def palette_of(im):
    thumb=im.resize((42,42),Image.Resampling.BOX).quantize(colors=10)
    p=thumb.getpalette()
    def hsv(count,index):
        hue,sat,v=colorsys.rgb_to_hsv(*(c/255 for c in p[3*index:3*index+3]))
        return (count**.56 * (.16+sat)*(.24+v)*(1.12-.25*v),hue,sat,v)
    scores=sorted((hsv(*pair) for pair in thumb.getcolors()),reverse=True)
    _,h,s,v=scores[0]
    def distance(other):
        d=abs(other[1]-h)
        return min(d,1-d)
    other=max(scores,key=lambda z:z[0]*(.025+distance(z)))
    h2=other[1] if distance(other)>.06 and other[2]>.14 else (h+.105)%1
    if s<.075 and other[2]<.075:return ('#37445b','#97a8c0','#f4f8fc')
    def rgb(h,s,v):return '#'+bytes(round(x*255) for x in colorsys.hsv_to_rgb(h,s,v)).hex()
    return rgb(h,min(1,s+.14),.56),rgb(h,max(s,.58),.94),rgb(h2,min(.68,max(.34,other[2])),1)

def artwork(raw):
    if not raw:return None,FALLBACK
    try:
        with Image.open(io.BytesIO(raw),formats=('JPEG','PNG','WEBP','BMP')) as im:
            if not (8<=im.width<=4096 and 8<=im.height<=4096):return None,FALLBACK
            im.draft('RGB',(480,480))
            cover=ImageOps.fit(im.convert('RGB'),(400,400),method=Image.Resampling.LANCZOS)
            return cover,palette_of(cover)
    except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):return None,FALLBACK

@dataclass(frozen=True)
class Track:
    state:int=0
    title:str=''
    artist:str=''
    device:str=''
    volume:int=-1
    at:float=-1.
    duration:float=-1.
    rate:float=1.
    stamp:float=0.
    since:float=0.
    palette:tuple=FALLBACK
    cover:object=field(default=None,repr=False,compare=False)
    @property
    def playing(self):return self.state==2
    @property
    def id(self):return (self.title,self.artist)
    def position(self,now):
        if self.at<0 or self.duration<=0:return None
        return min(self.duration,self.at+(max(0.,now-self.stamp)*self.rate if self.playing else 0))

def read_packet(stream,previous,clock=time.monotonic):
    def take(n):
        block=stream.read(n)
        if len(block)!=n:raise EOFError()
        return block
    head=take(HEADER.size)
    magic,state,vol,rate,pos,dur,n,m,d,a,r,z=HEADER.unpack(head)
    if (magic!=b'SSP1' or state>3 or not -1<=vol<=100 or not 1<=rate<=4000 or
            n>4096 or m>4096 or d>2048 or (a!=SAME and a>3072*1024) or r or z):
        raise ValueError('Sessão de mídia inválida.')
    def text(length):
        return ' '.join(take(length).decode('utf-8','replace').replace('\0','').split())[:200]
    now=clock()
    title,artist,device=text(n),text(m),text(d)
    same=state in (1,2) and (title,artist)==previous.id
    since=previous.since if same and previous.since else now
    if a==SAME:cover,palette=(previous.cover,previous.palette) if same else (None,FALLBACK)
    else:cover,palette=artwork(take(a))
    if not 0<=pos<=dur or not 0<dur<=604800000:pos=dur=-1000
    if state not in (1,2):return Track(state=state,stamp=now)
    return Track(state,title,artist,device,vol,pos*.001,dur*.001,rate*.001,now,since,palette,cover)

class Spotify:
    """A thread dorme no pipe. Uma única sessão serve às regras, à criatura e ao LCD."""
    def __init__(self):
        self.item=Track()
        self.process=self.thread=None
        self.error=''
        self.next_try=0.
        self.failures=0
        self.closed=False
    def read(self,proc):
        try:
            while not self.closed and self.process is proc:
                item=read_packet(proc.stdout,self.item)
                if self.process is proc and not self.closed:
                    self.item=item
                    if item.state==3:self.error='A sessão de mídia do Windows não está acessível.'
                    else:self.error='';self.failures=0
        except (OSError,ValueError,EOFError):
            if self.process is proc and not self.closed:
                self.item=Track()
                if not self.error:self.error='A conexão do Spotify foi encerrada.'
        finally:
            proc.stdout.close()
            if self.process is proc and not proc.stdin.closed:
                try:proc.stdin.close()
                except OSError:pass
    def start(self):
        if HELPER.resolve()!=HELPER or HELPER.is_symlink() or assets.checksum(HELPER,2_000_000)!=CHECK:
            raise ValueError('Confira o arquivo SpotifySL.')
        proc=subprocess.Popen([str(HELPER),'--spotify'],cwd=str(HELPER.parent),stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        self.process=proc
        self.thread=threading.Thread(target=self.read,args=(proc,),daemon=True,name='SL · Spotify')
        self.thread.start()
    def tick(self,wanted,now):
        if self.closed:return
        if not wanted:
            if self.process:self.release()
            self.error='';self.failures=0;self.next_try=0.
            return
        if self.process:
            if self.process.poll() is None:return
            self.release()
            self.failures+=1
            self.next_try=now+(10 if self.failures<3 else 180)
        elif now>=self.next_try:
            try:self.start()
            except (OSError,ValueError):
                self.error='Confira a instalação do leitor SpotifySL.'
                self.next_try=now+180.
    def status(self):
        if self.error:return self.error
        if not self.process:return 'Leitor desligado'
        if not self.item.stamp:return 'Conectando ao Windows…'
        return ('Abra o Spotify para Windows','Em pausa','Tocando agora','Sessão indisponível')[self.item.state]
    def release(self):
        p=self.process
        self.process=None
        if p:
            try:p.stdin.close()
            except OSError:pass
            try:p.wait(.6)
            except subprocess.TimeoutExpired:
                try:p.terminate();p.wait(.35)
                except (OSError,subprocess.TimeoutExpired):pass
        if self.thread:self.thread.join(.2)
        self.thread=None;self.item=Track()
    def close(self):
        self.closed=True
        self.release()
