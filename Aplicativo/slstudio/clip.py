"""Exportação explícita do conteúdo composto do LCD. Sem acesso à área de trabalho."""
from pathlib import Path
import math,os,subprocess,tempfile,threading,time
from .media import FPS,ffmpeg,HIDDEN
from .display import raw
from slguard.protocol import require

def destination(target,source):
    if str(target).startswith(('\\\\','//')):raise ValueError('Escolha uma pasta local.')
    p=Path(target).resolve()
    if not p.parent.is_dir() or str(p).startswith(('\\\\','//')) or p.suffix.lower()!='.mp4':
        raise ValueError('Escolha um MP4 em uma pasta local.')
    if source and Path(source).resolve()==p:raise ValueError('Use outro nome para preservar a mídia de origem.')
    if p.exists():raise ValueError('Escolha um nome novo para o vídeo.')
    return p

class Clip:
    """Amostra apenas o último quadro pronto. Um arquivo incompleto nunca vira vídeo de destino."""
    def __init__(self,renderer,*,seconds=6):
        self.renderer=renderer
        self.n=round(seconds*FPS)
        self.worker=None
        self.stop_event=threading.Event()
        self.status=''
        self.progress=0
        self.failed=False
        self.saved=False
        self.proc=None
    def busy(self):return bool(self.worker and self.worker.is_alive())
    def start(self,target,source=''):
        if self.busy():raise ValueError('Uma exportação já está em andamento.')
        p=destination(target,source)
        self.stop_event=threading.Event()
        self.status='Preparando o vídeo…';self.failed=False;self.progress=0;self.saved=False
        self.worker=threading.Thread(target=self.run,args=(p,),daemon=False,name='SL · exportar clipe')
        self.worker.start()
    def stop(self):
        self.stop_event.set()
        proc=self.proc
        if proc and proc.poll() is None:
            try:proc.terminate()
            except OSError:pass
    def run(self,p):
        tmp=process=None
        done=threading.Event()
        try:
            executable=ffmpeg()
            handle,name=tempfile.mkstemp(suffix='.mp4',prefix='.slstudio-',dir=p.parent)
            tmp=Path(name);os.close(handle)
            command=[executable,'-hide_banner','-nostdin','-loglevel','error','-y','-f','rawvideo',
                     '-pix_fmt','bgr24','-s:v','400x400','-r',str(FPS),'-i','pipe:0','-an','-sn',
                     '-c:v','libx264','-threads','2','-preset','veryfast','-crf','17','-pix_fmt','yuv420p',
                     '-movflags','+faststart',str(tmp)]
            process=self.proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                                               stderr=subprocess.DEVNULL,creationflags=HIDDEN)
            def watch():
                if not done.wait(self.n/FPS+6) and process.poll() is None:
                    try:process.terminate()
                    except OSError:pass
            threading.Thread(target=watch,daemon=True,name='SL · limite da exportação').start()
            start=time.monotonic()
            for i in range(self.n):
                if self.stop_event.wait(max(0,start+i/FPS-time.monotonic())):break
                image,stamp,_,error=self.renderer.snapshot
                require(not error and image is not None and 0<=time.monotonic()-stamp<1.6,
                        'A prévia parou. O clipe foi descartado.')
                process.stdin.write(raw(image))
                self.progress=i+1
                self.status=f'Exportando o LCD a {FPS} fps   ·   {self.progress*100//self.n}%'
            process.stdin.close()
            require(process.wait(3)==0 and self.progress==self.n and not self.stop_event.is_set() and
                    tmp.stat().st_size>100,'A gravação foi interrompida.')
            # O Windows recusa substituir o destino se outro arquivo surgir durante a gravação.
            if p.exists():raise FileExistsError()
            tmp.rename(p)
            self.saved=True
            self.status=f'Vídeo salvo em MP4   ·   400 × 400   /   {FPS} fps, sem som.'
        except Exception as exc:
            self.failed=not self.stop_event.is_set()
            self.status=('Exportação cancelada.' if not self.failed else 'O vídeo não foi salvo. Confira a mídia, a pasta e o espaço livre.')
        finally:
            done.set()
            if process:
                try:
                    if process.poll() is None:process.kill();process.wait(1.0)
                    process.stdin.close()
                except (OSError,ValueError,subprocess.SubprocessError):pass
            self.proc=None
            if tmp:
                try:tmp.unlink(missing_ok=True)
                except OSError:pass
