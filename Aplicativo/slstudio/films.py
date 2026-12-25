"""Oficina de vídeo. Bibliotecas numéricas são carregadas apenas para preparar a mídia."""
from __future__ import annotations
from functools import lru_cache
import math,hashlib,threading,subprocess
from uuid import uuid4
from PIL import Image
from . import options as op,library,loops,media,assets

TEX='8d2d6ecda4f9cef33064c39fad49d6a0b05c0bb370b16580b0b2ff03d3352e19'
METHODS=('Corte direto','Ida e volta','Fusão curta')
def check(stop):
    if stop and stop.is_set():raise ValueError('Preparo cancelado.')
def encode(root,name,theme,frames,length,stop,progress):
    op.number(length,3,2700)
    library.folder(root)
    name=library.clean(name,64)
    theme=library.clean_theme(theme)
    key=uuid4().hex
    target=root/(key+'.mp4')
    thumb=target.with_suffix('.png')
    op.demand(not any(p.exists() or p.is_symlink() for p in (target,thumb)),'Arquivo já existente.')
    args=[media.ffmpeg(),'-hide_banner','-loglevel','error','-nostdin','-n','-threads','1','-filter_threads','1',
          '-f','rawvideo','-pix_fmt','rgb24','-s','400x400','-framerate','30','-i','pipe:0',
          '-map','0:v:0','-an','-sn','-dn','-map_metadata','-1','-map_chapters','-1','-frames:v',str(length),
          '-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-crf','15','-maxrate','2350k',
          '-bufsize','3600k','-movflags','+faststart',str(target)]
    complete=False
    try:
        check(stop)
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              creationflags=media.HIDDEN|subprocess.BELOW_NORMAL_PRIORITY_CLASS) as proc:
            limit=threading.Timer(180.,media.terminate,(proc,))
            limit.daemon=True;limit.start()
            try:
                for i in range(length):
                    check(stop)
                    pix=next(frames)
                    if i==0:Image.fromarray(pix).resize((164,164),Image.Resampling.LANCZOS).save(thumb)
                    if i%10==0:progress(f'Preparando vídeo   ·   {i*100//length}%')
                    proc.stdin.write(pix.tobytes())
                proc.stdin.close()
                op.demand(proc.wait(timeout=12)==0,'Não foi possível gravar o vídeo.')
            finally:
                limit.cancel();media.terminate(proc)
        check(stop)
        digest=assets.checksum(target)
        op.demand(abs(media.clip_length(target)-length/30)<.12,'Vídeo incompleto.')
        card=library.Card(key,name,theme,'video',digest,hashlib.sha256(('sl-'+digest).encode()).hexdigest())
        complete=True
        return card
    finally:
        if hasattr(frames,'close'):frames.close()
        if not complete:
            for p in (target,thumb):
                if p.resolve()==p:p.unlink(missing_ok=True)

class Iris:
    """Fibras e tinta giram juntas. Reflexo do vidro estacionário e transições periódicas."""
    def __init__(self,shapes,seconds=15,direction=1,color='#ff1426',hold=6):
        op.demand(1<=len(shapes)<=15 and len(set(shapes))==len(shapes) and
                  all(type(k) is int and k in range(15) for k in shapes),'Selecione uma ou mais formas.')
        op.number(seconds,3,30)
        op.number(hold,4,30)
        op.rgb(color)
        op.demand(direction in (-1,1))
        self.shapes=tuple(shapes)
        self.step=direction*360./(30*seconds)
        self.block=(seconds if len(shapes)==1 else min(hold,90//len(shapes)))*30
        self.length=self.block*len(shapes)
        self.fade=0 if len(shapes)==1 else min(48,self.block//3)
        path=loops.ROOT/'iris-sl.npz'
        op.demand(path.resolve()==path and assets.checksum(path)==TEX,'Os moldes mudaram. Confira a instalação.')
        import cv2 as cv,numpy as np
        cv.setNumThreads(1)
        self.cv=cv
        with np.load(path,allow_pickle=False) as pack:
            base,self.glass,self.shadow=[pack[f'arr_{i}'] for i in range(3)]
            self.masks={k:pack['arr_'+str(3+k)] for k in self.shapes}
        rr=np.array(list(bytes.fromhex(color[1:])),dtype='float32')
        op.demand(max(rr)>=45,'Escolha uma cor visível para a íris.')
        gray=np.min(base,axis=2,keepdims=True).astype('float32')
        red=np.maximum(0.,base[:,:,:1].astype('float32')-gray)
        # Recolorir a componente da íris, conservando as variações de luz.
        self.base=np.clip(gray+red*(rr/255.)+.18*(base.astype('float32')-gray)*[0,1,1],0,255).astype('uint8')
        self.ready={}
    def pose(self,k,frame):
        cv=self.cv
        if k not in self.ready:
            if len(self.ready)>=3:self.ready.pop(next(iter(self.ready)))
            m=cv.cvtColor(self.masks[k],cv.COLOR_GRAY2RGB)
            self.ready[k]=cv.add(cv.multiply(self.base,cv.bitwise_not(m),scale=1/255),
                                 cv.multiply(self.shadow,m,scale=1/255))
        matrix=cv.getRotationMatrix2D((299.5,299.5),-self.step*frame,1.)
        return cv.warpAffine(self.ready[k],matrix,(600,600),flags=cv.INTER_LINEAR,borderValue=(3,1,9))
    def frame(self,i):
        cv=self.cv
        k,t=divmod(i%self.length,self.block)
        pix=self.pose(self.shapes[k],t)
        if self.fade and t>=self.block-self.fade:
            v=(t-self.block+self.fade)/self.fade
            w=v*v*(3-2*v)
            other=self.pose(self.shapes[(k+1)%len(self.shapes)],t-self.block)
            pix=cv.addWeighted(pix,1-w,other,w,0.)
        glass=cv.addWeighted(pix,1+.013*(1-math.cos(6*math.pi*t/self.block)),self.glass,1.,0.)
        return cv.resize(glass,(400,400),interpolation=cv.INTER_AREA)
    def save(self,root,name,stop,progress):
        return encode(root,name,'Sharingan',map(self.frame,range(self.length)),self.length,stop,progress)

class Clip:
    """Abre somente cópias H.264 preparadas pela biblioteca. Blocos de até 24 quadros."""
    def __init__(self,root,card):
        op.demand(card.kind in ('video','gif') and not isinstance(card,library.Composition),'Escolha um vídeo ou GIF importado.')
        p=card.checked(root)
        import cv2 as cv
        cv.setNumThreads(1)
        self.cv=cv
        self.cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
        self.frames=round(self.cap.get(cv.CAP_PROP_FRAME_COUNT))
        self.at=0
        if not (self.cap.isOpened() and abs(self.cap.get(cv.CAP_PROP_FPS)-30)<.05 and
                self.cap.get(cv.CAP_PROP_FRAME_WIDTH)==400 and self.cap.get(cv.CAP_PROP_FRAME_HEIGHT)==400 and
                6<=self.frames<=2702):
            self.close()
            raise ValueError('É preciso uma cópia com ao menos seis quadros, 400 × 400 e 30 fps. Use Importar arquivos.')
    def close(self):self.cap.release()
    def get(self,i):
        op.demand(0<=i<self.frames,'Trecho fora do vídeo.')
        if i!=self.at:op.demand(self.cap.set(self.cv.CAP_PROP_POS_FRAMES,i),'Não foi possível buscar esse quadro.')
        ok,frame=self.cap.read()
        op.demand(ok,'Falha ao ler o quadro.')
        self.at=i+1
        return self.cv.cvtColor(frame,self.cv.COLOR_BGR2RGB)
    def suggest(self,stop):
        cv=self.cv
        width=min(24,max(1,self.frames//8))
        def block(start):
            result=[]
            for n in range(start,start+width):
                check(stop)
                result.append(cv.resize(self.get(n),(36,36),interpolation=cv.INTER_AREA))
            return result
        first=block(0);last=block(self.frames-width)
        scores=[(cv.norm(a,b,cv.NORM_L1)/3888+.05*(i+width-1-j),i,self.frames-width+j+1)
                  for i,a in enumerate(first) for j,b in enumerate(last)]
        score,lo,hi=min(scores)
        return lo,hi,self.frames,Image.fromarray(self.get(lo)),Image.fromarray(self.get(hi-1))
    def prepare(self,lo,hi,mode,seconds):
        op.demand(mode in METHODS)
        op.number(lo,0,self.frames-5);op.number(hi,lo+5,self.frames)
        n=hi-lo
        fade=min(n//3,round(seconds*30)) if mode==METHODS[2] else 0
        if mode==METHODS[2]:op.demand(1<=fade<=60,'Use uma fusão de 0,1 a 2 s.')
        size=2*n-2 if mode==METHODS[1] else n-fade
        op.demand(size<=2700,'O resultado ultrapassa 90 s. Encurte o trecho selecionado.')
        return size,fade
    def output(self,lo,hi,mode,fade,preview=False):
        if preview:
            # Janela curta dos dois lados da emenda do resultado.
            if mode==METHODS[1]:
                for n in range(min(hi-2,lo+18),lo,-1):yield self.get(n)
            else:
                start=max(lo+fade,hi-fade-18)
                for n in range(start,hi-fade):yield self.get(n)
                for m in self.blend(lo,hi,fade):yield m
            for n in range(lo+fade,min(hi-fade,lo+fade+18)):yield self.get(n)
            return
        for n in range(lo+fade,hi-fade):yield self.get(n)
        if mode==METHODS[1]:
            end=hi-1
            while end>lo+1:
                begin=max(lo+1,end-24)
                yield from reversed([self.get(i) for i in range(begin,end)])
                end=begin
        else:yield from self.blend(lo,hi,fade)
    def blend(self,lo,hi,fade):
        if not fade:return
        heads=[self.get(i) for i in range(lo,lo+fade)]
        for i in range(fade):
            w=(i+1)/(fade+1)
            w=w*w*(3-2*w)
            yield self.cv.addWeighted(self.get(hi-fade+i),1-w,heads[i],w,0.)
    def save(self,root,name,lo,hi,mode,seconds,stop,progress):
        n,fade=self.prepare(lo,hi,mode,seconds)
        return encode(root,name,'Meus vídeos',self.output(lo,hi,mode,fade),n,stop,progress)
