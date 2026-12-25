"""Níveis transitórios da saída padrão. O Lumen só recebe pacotes de 40 bytes, nunca PCM."""
from __future__ import annotations
from pathlib import Path
import time,threading,subprocess
from . import assets,media
HELPER=Path(__file__).with_name('PulsoSL.exe')
CHECK='4d877deec782135185a1345450fab2bd0851ae5075bbe67ce93257007f7480b1'
ZERO=(0.,)*32

def unpack(packet):
    if len(packet)!=40 or packet[:4]!=b'SLM\x01' or packet[4]>3:
        raise ValueError('Resposta inválida da análise de áudio.')
    return packet[4],packet[5]/255.,packet[6]/255.,packet[7],tuple(k/255. for k in packet[8:])

class Listener:
    """A leitura bloqueante dorme no pipe. Iniciar e encerrar pelo relógio já usado pelo Lumen."""
    def __init__(self,wake=None):
        self.wake=wake;self.on_levels=None
        self.until=0.;self.process=None;self.thread=None
        self.status='Análise inativa'
        self.latest=None;self.closed=False;self.error=False;self.releasing=0.
        self.last_packet=0.;self.serial=0
        self.silent_frame=None
    @property
    def pid(self):
        p=self.process
        return p.pid if p is not None and p.poll() is None else None
    def request(self,config,now=None):
        if self.closed:return 0.,ZERO,config
        now=time.monotonic() if now is None else now
        self.until=now+.65
        value=self.latest
        if not value:return 0.,ZERO,config
        stamp,kick,levels=value
        if now-stamp>.32:return 0.,ZERO,config
        factor=(config['sensitivity']*.01)*max(0.,min(1.,(.32-(now-stamp))/.22))
        return min(1.,kick*factor),tuple(min(1.,v*factor) for v in levels),config
    def read(self,proc):
        try:
            while not self.closed:
                block=proc.stdout.read(40)
                if not block:break
                flag,kick,energy,serial,bands=unpack(block)
                if self.process is not proc or self.releasing:break
                if flag:
                    self.latest=None
                    self.status=('','Saída conectada','Sem saída compatível','Mudando de saída')[flag]
                    continue
                now=time.monotonic()
                first=energy>0 and (self.status!='Recebendo música' or now-self.last_packet>.3)
                self.serial=serial;self.last_packet=now
                sample=(now,kick,bands)
                # O pulso do analisador pode ter cauda mesmo com energia zero.
                # Marcar o pacote antes de publicá-lo para a tarefa do teclado.
                if not energy:self.silent_frame=sample
                self.latest=sample
                if self.on_levels is not None:
                    self.on_levels(now,kick,energy,bands)
                self.status='Recebendo música' if energy>0 else 'Silêncio'
                if first and self.wake is not None:self.wake.set()
        except (OSError,ValueError):
            if not self.closed and not self.releasing:self.error=True
        finally:
            proc.stdout.close()
            if self.process is proc and not self.closed and not self.releasing:
                self.latest=None
                self.error=True
                self.status='Análise indisponível. Tente reconectar.'
    def launch(self):
        if HELPER.resolve()!=HELPER or HELPER.is_symlink() or assets.checksum(HELPER,2_000_000)!=CHECK:
            raise ValueError('Auxiliar de áudio ausente ou alterado.')
        p=subprocess.Popen([str(HELPER),'--saida'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                     cwd=str(HELPER.parent),creationflags=media.HIDDEN|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        self.process=p;self.status='Conectando à saída…'
        self.thread=threading.Thread(target=self.read,args=(p,),daemon=True,name='Lumen · níveis de áudio')
        self.thread.start()
    def release(self,now):
        if self.process and not self.releasing:
            self.latest=None;self.releasing=now
            try:self.process.stdin.close()
            except OSError:pass
    def tick(self,now):
        if self.closed:return
        p=self.process
        if p:
            if p.poll() is not None:
                if not self.releasing:self.error=True
                if not p.stdin.closed:p.stdin.close()
                self.releasing=0.;self.process=None;self.latest=None
            elif self.releasing:
                if now-self.releasing>1.3:
                    try:p.terminate()
                    except OSError:pass
                return
            elif now>self.until or self.error:self.release(now)
            return
        if now>=self.until:
            self.status='Análise inativa';self.error=False;self.until=0.
        elif not self.error:
            try:self.launch()
            except Exception:
                self.status='Confira o auxiliar PulsoSL.';self.error=True
    def retry(self):
        self.release(time.monotonic());self.error=False
    def close(self):
        self.closed=True
        self.release(time.monotonic())
        if self.process is not None:
            try:self.process.wait(.7)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:self.process.wait(.5)
                except subprocess.TimeoutExpired:pass
        if self.thread:self.thread.join(.35)
        self.process=None;self.latest=None
