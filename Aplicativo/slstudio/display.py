"""Um processo separado só para o LCD. O modo simulado não enumera nem abre USB."""
from __future__ import annotations
import io,os,subprocess,threading,time
from .assets import checksum
from pathlib import Path
from PIL import Image
from .media import HIDDEN,SIZE,FPS,terminate
from .artemis import find_processes
from slguard.windows import service_state
from slguard.board import read_report
from slguard.local import REGISTER
from slguard.protocol import require
from slguard.windows import present_devices,lcd_instance
from . import resume,partida_lcd
ROOT=Path(__file__).resolve().parent/'bin'/'Quadros'
CACHE_FRAMES=1350
MAX_JPEG=101888
CACHE_BYTES=540*MAX_JPEG  # Mesmo teto de bytes do cache anterior.
MANIFEST={
    "FanLCD-LICENSE.txt": "122c65682f250ecd2946ba5940eb833d64c782abd7c51603593ebca32f45ee65",
    "System.ServiceProcess.ServiceController.dll": "bcd63c1f1e896e84056f3d7047e483b5feaa80fa890267f54d8594c71894dff2",
    "TelaSL.deps.json": "2b62b3b4ffb68870092bbc18e4b8aca8d70626aee11ae728028eab648c5fa884",
    "TelaSL.dll": "5d9cf760fa4e16494dadfeed8f6afda9f76c88a06dca5589bca830f1647a66b0",
    "TelaSL.exe": "cf236e85a28a5961ce34027ae69c877485086e59c327c668570b6aa1d3095d9f",
    "TelaSL.runtimeconfig.json": "96bc2946dff8790400d652ec7f8de7bb043e954980d59470c112788b68a1fbd3",
    "runtimes/win/lib/net10.0/System.ServiceProcess.ServiceController.dll": "ea5a19f84a144a74962d5060e63f65e10ecb32614f70acad33ddf7cfdb28f2c1"
}
def exe():
    for name,digest in MANIFEST.items():
        path=ROOT/name
        require(not path.is_symlink() and path.resolve()==path and path.is_file()
                and checksum(path,16_777_216)==digest,'O componente local do LCD mudou. Reinstale a cópia verificada.')
    return str(ROOT/'TelaSL.exe')

def inventory():
    info=subprocess.run([exe(),'--inventario'],stdin=subprocess.DEVNULL,capture_output=True,timeout=6,creationflags=HIDDEN,check=False)
    parts=info.stdout.decode('ascii').strip().split()
    if info.returncode!=0 or len(parts)!=4 or parts[0]!='SL' or parts[2]!='LIVRE':raise RuntimeError('Confirme o driver WinUSB do LCD.')
    return int(parts[1]),parts[3]=='1'

def raw(frame):
    require(frame.mode=='RGB' and frame.size==(400,400),'Dimensões inválidas para o LCD.')
    return frame.tobytes('raw','BGR')
def jpeg_test(frame):
    p=subprocess.run([exe(),'--amostra'],input=raw(frame),capture_output=True,timeout=6,creationflags=HIDDEN,check=True)
    require(0<len(p.stdout)<=101888,'JPEG acima do limite da tela.')
    return p.stdout

def check_idle():
    # O LCD não herda os critérios do transmissor. Um programa de controle de
    # PWM isolado não ocupa este WinUSB. O processo do LCD também verifica.
    for n in ('LConnectService','LConnectServiceWatcher'):
        require(service_state(n) in ('parado','ausente'),'O L-Connect ainda pode estar usando a tela. Só a prévia está disponível.')
    names=('L-Connect-Service','L-Connect-Service-Watcher','L-Connect 3','FanLCD','LumaLi',
           'WirelessCanvasRGB','LianLi-Bridge','lianli-daemon','SLStudioBridge')
    require(not find_processes(n+'.exe' for n in names),'Outro programa pode estar usando o LCD.')

def ready(motor):
    from .independent import DirectOutput
    from .resident import ResidentOutput
    if type(motor) in (DirectOutput,ResidentOutput):
        require(motor.screen_ready(),'Aguarde a partida do controle independente e a confirmação do giro.')
        report=None
    else:report=read_report(REGISTER)
    if report is not None and not report.checked:
        raise ValueError('Para liberar o LCD físico, confirme o controle da fan pelo CPU_FAN na UEFI.')
    if motor.state.alarm:raise ValueError('A proteção térmica está ativa.')
    check_idle()
    require(present_devices()['lcd']==1,'Conecte uma única tela USB da SL Wireless LCD 120.')
    count,free=inventory()
    require(count==1 and free,'LCD ocupado ou sem WinUSB. Confira os aplicativos abertos.')
    return report
class LCDInterrupted(RuntimeError):
    """Falha da sessão de quadros. O USB pode continuar enumerado no Windows."""

class Pipe:
    def __init__(self,simulate=True):
        self.simulate=simulate
        self.proc=None
        self.count=0
        self.last=0.
        self.pending=None
        self.light=0
        self.applied=None
        self.other_seen=self.other_missed=0
        self.expired=False
        self.cached=0
        self.epoch=0
    def open(self):
        require(self.proc is None,'O processo do LCD já está em uso.')
        self.pending=time.monotonic()+5.
        self.proc=subprocess.Popen([exe(),'--simular' if self.simulate else '--tela'],stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=str(ROOT),creationflags=HIDDEN)
        require(self.proc.stdout.readline(80).strip()==b'PRONTO 400 400','Falha ao iniciar o componente do LCD.')
        self.pending=None
    def push(self,frame):
        result=self._transfer(b'\x01'+raw(frame))
        # 01 envia o JPEG e também descarta TODO o cache no TelaSL.
        self.epoch+=1
        self.cached=0
        return result
    def cache(self,frame,first):
        if not first and not 0<self.cached<CACHE_FRAMES:
            raise LCDInterrupted('O ciclo anterior do LCD foi liberado.')
        result=self._transfer((b'\x02' if first else b'\x03')+raw(frame))
        if first:self.epoch+=1
        self.cached=1 if first else self.cached+1
        return result
    def replay(self,index):
        require(type(index) is int and 0<=index<CACHE_FRAMES,'Posição de vídeo inválida.')
        if index>=self.cached:raise LCDInterrupted('O ciclo do LCD já foi liberado.')
        return self._transfer(bytes((4,index)) if index<256 else b'\x06'+index.to_bytes(2,'little'))
    def _transfer(self,data):
        require(type(self.light) is int and self.light in (0,25,50,75,100),'Brilho de tela inválido.')
        target=self.light
        change=target and self.applied!=target
        if change:data=bytes((5,target))+data
        self.pending=time.monotonic()+(5 if self.count==0 else 3.25 if change else 2.)
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
            words=self.proc.stdout.readline(128).strip().split()
        except OSError as exc:
            raise LCDInterrupted('O componente do LCD demorou a responder.' if self.expired else
                                 'A comunicação com o componente do LCD foi interrompida.') from exc
        if not words:
            code=self.proc.poll()
            note='' if code is None else ' (código '+str(code)+')'
            raise LCDInterrupted('O componente do LCD demorou a responder.' if self.expired else
                                 'O componente do LCD encerrou sem devolver o quadro'+note+'.')
        if words and words[0]==b'ERRO':
            raise ValueError({b'ALVO':'LCD não identificado com segurança.',b'USB':'O LCD deixou de responder.',
                            b'OCUPADO':'A tela foi ocupada por outro aplicativo.',b'FORMATO':'Quadro de tela inválido.'}.get(words[-1],'A tela recusou o quadro.'))
        require(len(words)==(5 if self.simulate else 7) and words[0]==(b'SIMULADO' if self.simulate else b'ENVIADO') and
                int(words[1])==self.count+1 and 0<int(words[2])<=MAX_JPEG,'Resposta inesperada do componente do LCD.')
        if not self.simulate:
            seen,missed,self.other_seen,self.other_missed=map(int,words[3:])
            require(min(seen,missed,self.other_seen,self.other_missed)>=0 and seen+missed==self.count+1,
                    'Contagem de quadros do LCD incompatível.')
        self.applied=target
        self.count+=1
        self.last=time.monotonic()
        self.pending=None
        return tuple(map(int,words[1:5]))
    def abort(self):
        terminate(self.proc)
    def close(self):
        p=self.proc
        if not p:return
        try:
            if p.poll() is None:
                try:p.stdin.write(b'\0');p.stdin.flush()
                except OSError:pass
                try:p.wait(1.3)
                except subprocess.TimeoutExpired:self.abort();p.wait(1.)
        finally:
            for file in (p.stdin,p.stdout):
                try:file.close()
                except OSError:pass
            self.proc=None
            self.pending=None
    def __enter__(self):
        try:self.open();return self
        except BaseException:self.close();raise
    def __exit__(self,*args):self.close()

class VideoLoop:
    """Enquanto a janela está oculta, a tela pode reutilizar os JPEGs de um ciclo."""
    def __init__(self,key,checked_media=None,offset=0.):
        self.key=key
        self.checked_media=checked_media
        self.offset=offset
        self.tail=False
        self.reader=None
        self.size=0
        self.cached_bytes=0
        self.position=0
        self.repeating=False
        self.epoch=None
        self.fps=FPS
        self.long=False
        self.replays=0
    @staticmethod
    def select(renderer,hidden):
        if not hidden:return None
        from . import media
        if not isinstance(renderer,media.Renderer):return None
        conf=renderer.options()
        if conf.ring or conf.face not in (4,6) or conf.layout or getattr(renderer,'dynamic',False):return None
        path=media.DEMO if conf.face==6 else conf.file
        if not path or Path(path).suffix.lower() not in media.VIDEOS:return None
        if conf.face==4 and renderer.still_media and renderer.still_media(path):return None
        return conf,renderer.revision,path
    def advance(self,seconds):
        # Em um ciclo já comprimido, ir direto à posição atual sem escoar
        # quadros vencidos. Nunca pular enquanto o cache é construído.
        if self.repeating and self.size>1 and 0<seconds<8:
            count=int(seconds*self.fps)
            if count:self.position=(self.position+count)%self.size
            return count
        return 0
    def push(self,pipe,valid):
        from . import media
        conf,revision,path=self.key
        if not self.long and self.size and self.epoch!=getattr(pipe,'epoch',None):
            # Um quadro avulso, por exemplo o preto do repouso, pode ter
            # invalidado o ciclo. Reconstruir sem pedir um índice inexistente.
            self.close()
            self.size=self.cached_bytes=self.position=0
            self.long=self.tail=self.repeating=False
            self.epoch=None
        if not self.repeating:
            if self.reader is None:
                opts={'offset':self.offset} if self.offset else {}
                if self.fps!=FPS:opts['fps']=self.fps
                self.reader=media.Movie((self.checked_media or media.validate_file)(path),conf.fit,once=not self.long,**opts)
                self.tail=bool(self.offset and self.reader.tail)
                self.offset=0.
            try:
                current=self.reader.next()
            except StopIteration:
                self.close()
                if self.tail:
                    self.tail=False
                    return self.push(pipe,valid) if valid() else None
                if not self.size:raise ValueError('O vídeo está vazio.')
                if self.long:
                    # Vídeos maiores continuam por fluxo sem encher a memória.
                    self.reader=media.Movie((self.checked_media or media.validate_file)(path),conf.fit,fps=self.fps)
                    current=self.reader.next()
                else:self.repeating=True
        if not valid():return None
        if self.repeating:
            result=pipe.replay(self.position)
            self.position=(self.position+1)%self.size
            self.replays+=1
            return result
        frame=media.compose(current,conf,None) if conf.title or conf.angle else current
        if self.tail:return pipe.push(frame)
        # Reservar espaço para um quadro de tamanho máximo antes de pedir a compressão.
        if not self.long and self.size<CACHE_FRAMES and self.cached_bytes<=CACHE_BYTES-MAX_JPEG:
            result=pipe.cache(frame,self.size==0)
            self.epoch=getattr(pipe,'epoch',None)
            self.cached_bytes+=result[1]
            self.size+=1
            return result
        self.long=True
        return pipe.push(frame)
    def close(self):
        if self.reader:
            self.reader.close()
            self.reader=None

class LCD:
    def __init__(self,render,motor):
        self.render=render
        self.boot=partida_lcd.Slot()
        self.hidden=False
        self.sleep_mode=''
        self.last_device=None
        self.user_stop=False
        self.light=0
        self.cycle=None
        self.reused=0
        self.motor=motor
        self.status='Apenas prévia'
        self.stop_event=threading.Event()
        self.worker=None
        self.detail=''
        self.pipe=None
        self.sent=self.replies=self.missed=0
        self.other_seen=self.other_missed=0
        self.last_reply=0.
        self.confirmed_scene=None
        self.validated=None
        self.reconnecting=None
        self.opening=None
        self.simulation=False
        self.direct_key=''
    def owns_video(self):
        c=self.cycle
        return c is not None and self.hidden and not getattr(self.render,'dynamic',False) and self.render.options()==c.key[0] and self.render.revision==c.key[1]
    def active(self):return self.worker is not None and self.worker.is_alive()
    def start(self,*,simulate=False,expected=None):
        if self.active():return
        if type(simulate) is not bool:raise ValueError('Modo de tela inválido.')
        require(expected is None or (not simulate and resume.valid(expected)),'Retomada do LCD inválida.')
        self.direct_key=''
        self.simulation=simulate
        previous=self.validated or self.opening or self.reconnecting
        if simulate or self.user_stop or (previous and previous[0] is not self.motor):
            self.opening=self.validated=self.reconnecting=None
        self.user_stop=False
        self.status='Preparando simulação…' if simulate else 'Conferindo a tela…'
        self.detail='';self.sent=self.replies=self.missed=self.reused=0
        self.other_seen=self.other_missed=0
        self.last_reply=0.
        self.confirmed_scene=None
        self.stop_event=threading.Event()
        self.worker=threading.Thread(target=self._delivery,args=(simulate,expected),daemon=False,name='SL · tela USB')
        self.worker.start()
    def _delivery(self,simulate,expected):
        if simulate:return self.run(simulate,expected)
        from .cadencia import worker_priority
        with worker_priority():self.run(simulate,expected)
    def watch(self,pipe,done):
        delay=.16
        while not done.wait(delay):
            deadline=pipe.pending
            delay=.16
            if deadline is None:continue
            left=deadline-time.monotonic()
            if left>0:
                # O próximo quadro pode ter um prazo menor que o primeiro.
                delay=min(1.,left)
            elif pipe.pending==deadline and not done.is_set():
                pipe.expired=True
                pipe.abort()
                return
    def run(self,simulate,expected=None):
        done=threading.Event()
        try:
            board=None if simulate else ready(self.motor)
            device=None if simulate else lcd_instance()
            session=None if simulate or board is not None else self.motor
            def streaming():
                return (session is None or session is self.motor and
                        (not session.state.alarm and session.screen_ready() or
                         getattr(session,'continuing_screen',lambda:False)()))
            resume_device=getattr(session,'resume_device',None)
            if self.reconnecting:
                owner,original=self.reconnecting
                require(session is owner and device==original,
                        'A conexão do LCD mudou. Confira a tela e inicie manualmente.')
            if resume_device:
                require(device==resume_device,'O LCD mudou durante a reconexão. Confira a tela e inicie manualmente.')
            if not simulate:self.last_device=device
            require(session is None or expected is None,'O LCD independente exige uma sessão manual.')
            token='' if board is None else resume.lcd_key(board,device)
            resume.verify(expected,token)
            require(self.render.snapshot[0] is not None,'Espere a prévia ou escolha uma mídia válida.')
            # Só depois de validar a instância, o driver e a exclusividade.
            # Uma falha no primeiro envio ainda pode ser recuperada, mas
            # nunca anunciar um quadro no visor antes da resposta de fato.
            if session is not None and not self.user_stop and not self.validated:
                self.opening=(session,device)
            pipe=self.pipe=Pipe(simulate=simulate)
            last=-1;check=0.;last_valid=time.monotonic()
            deadline=0.
            held=False
            sleeping=''
            threading.Thread(target=self.watch,args=(pipe,done),daemon=True,name='SL · limite LCD').start()
            with pipe:
                progress=time.monotonic()
                while not self.stop_event.is_set():
                    now=time.monotonic()
                    if not simulate:
                        if session is not None and session is self.motor and getattr(session,'holding_screen',lambda:False)():
                            # Pausar também os lembretes do JPEG, sem perder o ciclo em cache.
                            if not held:
                                held=True
                                self.status='LCD em espera'
                                self.detail='Último quadro mantido até o Núcleo confirmar a leitura da CPU.'
                            self.stop_event.wait(.2)
                            continue
                        if held:
                            check_idle()
                            held=False
                            check=deadline=0.
                            last_valid=progress=now
                        if session is None:
                            require(not self.motor.state.alarm,'Tela suspensa. Confira a refrigeração.')
                        else:
                            require(streaming(),'Controle encerrado ou sem confirmação recente. Tela liberada.')
                        if now>=check:
                            # O componente do LCD revalida os dois serviços e os
                            # aplicativos incompatíveis antes de cada envio vencido.
                            # Evitar outra varredura de processos no mesmo ciclo.
                            if session is None:require(read_report(REGISTER)==board and board.checked,'A ligação do cabo mudou.')
                            else:require(not REGISTER.exists(),'A ligação do cabo mudou.')
                            require(lcd_instance()==device,'Conexão USB do LCD alterada.')
                            check=now+.65
                    if self.light or getattr(pipe,'applied',None):pipe.light=self.light
                    if self.sleep_mode and not simulate:
                        if self.sleep_mode!=sleeping:
                            self.confirmed_scene=None
                            sleeping=self.sleep_mode
                            if sleeping=='Apagar LCD':
                                if self.cycle:
                                    self.cycle.close()
                                    self.cycle=None
                                pipe.push(Image.new('RGB',(SIZE,SIZE)))
                            self.status='LCD em economia'
                        self.stop_event.wait(.4)
                        continue
                    if sleeping:
                        last=-1;last_valid=progress=now;deadline=0.;sleeping=''
                    if not simulate and now-progress>8.:
                        raise LCDInterrupted('O LCD ficou sem confirmar novos quadros.')
                    if self.boot.pending is not None and not simulate and (session is None or
                            session is self.motor and not session.state.alarm and session.screen_ready()):
                        self.boot.process(self,pipe,device)
                        # O próximo envio já usa a cena mais recente. O comando de
                        # partida nunca substitui um quadro nem entra no cache.
                        now=last_valid=time.monotonic()
                        deadline=0.
                        if self.stop_event.is_set():break
                    rate=getattr(self.render,'rate',FPS)
                    # A Galeria só marca como exibida a cena que recebeu resposta.
                    # Use o mesmo envio normal, sem novas consultas ao USB.
                    target=self.render.options() if hasattr(self.render,'options') else None
                    revision=getattr(self.render,'revision',None)
                    key=VideoLoop.select(self.render,self.hidden)
                    if self.cycle and self.cycle.key!=key:
                        self.cycle.close()
                        self.cycle=None
                        last=-1;last_valid=now
                        deadline=0.
                    output=None
                    if key is not None:
                        if self.cycle is None:
                            self.cycle=VideoLoop(key,getattr(self.render,'checked_media',None),self.render.offset(key[0]))
                            self.cycle.fps=rate
                        def valid():
                            return (self.owns_video() and not self.stop_event.is_set() and
                                    (simulate or streaming()))
                        if deadline and now>=deadline+1/rate and self.cycle.repeating:
                            deadline+=self.cycle.advance(now-deadline)/self.cycle.fps
                        try:output=self.cycle.push(pipe,valid)
                        except (OSError,ValueError,RuntimeError) as exc:
                            # Só descartar uma falha de leitura de uma seleção já
                            # substituída. Erros de transporte invalidam a sessão.
                            if pipe.pending is not None or isinstance(exc,LCDInterrupted) or valid():raise
                            self.cycle.close()
                            self.cycle=None
                            last=-1;last_valid=now;deadline=0.
                            continue
                        if self.cycle.repeating and output:self.reused+=1
                    else:
                        im,t,seq,err=self.render.snapshot
                        require(not err,err)
                        if im is None or not 0<=now-t<=1.3:
                            require(now-last_valid<2.,'A prévia parou de responder.')
                            self.stop_event.wait(.04);continue
                        last_valid=now
                        if seq!=last or now-pipe.last>=1.5:
                            if self.stop_event.is_set():break
                            if revision!=getattr(self.render,'revision',None) or (target is not None and target!=self.render.options()):
                                continue
                            if not streaming():
                                self.stop_event.wait(.04)
                                continue
                            # Repetir uma imagem parada sem transferir 480 kB e
                            # comprimir o mesmo JPEG a cada lembrete do visor.
                            output=pipe.replay(0) if seq==last and getattr(pipe,'cached',1) else pipe.cache(im,True)
                            last=seq
                    if output:
                        count,n,seen,miss=output
                        self.direct_key=token
                        self.sent=count
                        if seen>self.replies:
                            self.last_reply=progress=time.monotonic()
                            if session is not None and not self.user_stop and not self.validated:
                                self.validated=(session,device)
                            self.opening=self.reconnecting=None
                            if not simulate and target is not None and revision==getattr(self.render,'revision',None) and target==self.render.options():
                                self.confirmed_scene=(target,revision)
                        self.replies,self.missed=seen,miss
                        self.other_seen=getattr(pipe,'other_seen',0)
                        self.other_missed=getattr(pipe,'other_missed',0)
                        self.status='Simulando LCD' if simulate else 'Tela USB em uso'
                        self.detail=(f'{count} quadros  ·  {n/1024:.1f} kB por quadro'.replace('.',',')+
                                     ('  ·  Sem envio ao USB.' if simulate else ''))
                    deadline=max(deadline,now-1/rate)+1/rate if deadline else now+1/rate
                    self.stop_event.wait(max(.002,deadline-time.monotonic()))
            self.status='Simulação encerrada' if simulate else 'Tela liberada'
            self.detail='Nenhum quadro foi enviado ao USB.' if simulate else 'A última imagem pode permanecer no LCD.'
        except Exception as e:
            self.status='Simulação suspensa' if simulate else 'Tela suspensa'
            self.detail=str(e)[:180] if isinstance(e,(ValueError,RuntimeError)) else 'USB ocupado ou desconectado. Confira o LCD.'
        finally:
            done.set();self.pipe=None
            self.boot.cancel()
            if self.cycle:
                self.cycle.close()
                self.cycle=None
    def stop(self):
        self.user_stop=True
        self.boot.cancel()
        self.opening=self.validated=self.reconnecting=None
        self.stop_event.set()
        cycle=self.cycle
        reader=cycle.reader if cycle else None
        if reader:terminate(reader.p)

def export(path,frame):
    """Exporta somente a prévia escolhida pelo usuário."""
    p=Path(path)
    if p.suffix.lower() not in ('.jpg','.jpeg','.png'):raise ValueError('Escolha PNG ou JPG.')
    if frame is None:raise ValueError('Ainda não há uma prévia.')
    data=io.BytesIO()
    if p.suffix.lower()=='.png':frame.save(data,format='PNG');payload=data.getvalue()
    else:payload=jpeg_test(frame)
    p.write_bytes(payload)
