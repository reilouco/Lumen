"""Sessão independente da janela. Só os modos manuais curva e livre passam por aqui.

O motor, a verificação de identidade e o leitor da CPU ficam do lado do
processo de controle. A janela não fornece temperatura, RPM, PWM nem comandos
USB. Envia só o próprio pulso, parada e, no Studio, as cores calculadas.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import struct
import time
from . import session as live
from .protocol import require, Unsafe
from .policy import valid
from .windows import tick

CTX=mp.get_context('spawn')
# O relógio de referência é o mesmo do supervisor e inclui a suspensão do PC.
MAX_PULSE=2.0
RESPONSE_AGE=1.1
EXIT_LIMIT=5.
INTERVAL=.050


class Messages:
    """Anel de um escritor. Uma janela congelada nunca segura o laço térmico."""
    def __init__(self,count,width):
        self.count=count
        self.width=width
        self.lock=CTX.Lock()
        self.buffer=CTX.RawArray('B',8+count*width)
        self.seen=0

    def send(self,data):
        raw=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
        require(0<len(raw)<=self.width-4,'Mensagem interna fora do limite.')
        if not self.lock.acquire(timeout=.002):return False
        try:
            seq=struct.unpack_from('<Q',self.buffer,0)[0]
            loc=8+self.width*(seq%self.count)
            struct.pack_into('<I',self.buffer,loc,len(raw))
            memoryview(self.buffer).cast('B')[loc+4:loc+4+len(raw)]=raw
            struct.pack_into('<Q',self.buffer,0,seq+1)
            return True
        finally:self.lock.release()

    def take(self):
        if not self.lock.acquire(timeout=.002):return []
        try:
            total=struct.unpack_from('<Q',self.buffer,0)[0]
            base=max(self.seen,total-self.count)
            data=[]
            view=memoryview(self.buffer).cast('B')
            for n in range(base,total):
                loc=8+self.width*(n%self.count)
                size=struct.unpack_from('<I',self.buffer,loc)[0]
                require(0<size<=self.width-4,'Mensagem incompleta do processo de controle.')
                data.append(bytes(view[loc+4:loc+4+size]))
            self.seen=total
        finally:self.lock.release()
        return [json.loads(chunk) for chunk in data]


class Link:
    def __init__(self):
        self.input=Messages(1,768)
        self.output=Messages(32,4096)
        self.final=Messages(1,4096)


class Sender:
    """O pulso da janela é renovado pelo laço gráfico, nunca por esta classe."""
    def __init__(self,link,pulse,stop,lamp,exit_guard=None):
        self.link=link
        self.exit_guard=exit_guard
        self.pulse=pulse
        self.stop=stop
        self.lamp=lamp
        self.sampler=getattr(lamp,'sampler',None) if getattr(link,'own',False) else None
        self.last=self.last_gui=None
        self.expired=False
        self.last_report=0.

    def update(self,now):
        gui=self.pulse.last
        if self.last is None and not self.stop.is_set() and (not valid(gui,0,now+.03) or now-gui>.5):
            return False  # Ainda não há sessão. Aguarde o próximo pulso da janela.
        if not valid(gui,0,now+.03):
            self.expired=True
            gui=0.
        if (now-gui>MAX_PULSE or (self.last is not None and
            (not 0<=now-self.last<=MAX_PULSE or not 0<=gui-self.last_gui<=MAX_PULSE))):
            self.expired=True
        self.last=now
        self.last_gui=gui
        frame=None
        closing=False
        if self.lamp is not None:
            closing=bool(self.lamp.closing)
            if not (self.expired or self.stop.is_set() or closing):
                try:
                    if self.sampler is not None:frame=self.sampler.read()
                    if frame is None:
                        value=self.lamp.selector.read()
                        if value=='escuro':frame='escuro'
                        elif value:frame=bytes(v for rgb in value[0] for v in rgb).hex()
                        if frame not in (None,'escuro') and len(frame)!=240:frame=None
                except Exception:
                    # Perda de cor não pode derrubar a leitura de temperatura.
                    frame=None
        return self.link.input.send([now,gui,self.expired,self.stop.is_set(),closing,frame,self.last_report])

    def delay(self):
        return self.sampler.delay(INTERVAL) if self.sampler is not None else INTERVAL

    def drain(self,emit):
        for at,kind,values,flags in self.link.output.take():
            if kind=='evento':
                proof=values.pop('_origem',None)
                if self.exit_guard is not None:self.exit_guard.observe(at,values,proof)
            if flags is not None and self.lamp is not None:
                self.lamp.enabled,self.lamp.need_restore,pending=flags
                self.lamp.pending=True if pending else None
            if (kind=='luz' or values.get('kind')=='radio') and not 0<=tick()-at<RESPONSE_AGE:
                continue  # Um quadro antigo não pode autorizar o LCD após a volta da janela.
            if kind=='luz' and self.lamp is not None:
                if values.get('pixels') is not None:
                    from slstudio.color import verify
                    values['pixels']=verify(values['pixels'])
                self.lamp.emit(**values)
            elif kind=='evento':
                telemetry=values.get('kind')=='radio'
                if telemetry:values['atraso_painel_ms']=round(1000*(tick()-at))
                emit(values)
                if telemetry or values.get('kind')=='sem_radio':self.last_report=at


class Watch:
    """Relógio, sinal do processo pai e confirmação posterior à perda do painel."""
    def __init__(self,link,alive,*,clock=tick):
        self.link=link
        self.clock=clock
        self.alive=alive
        self.sent=self.gui=None
        self.latched=False
        self.requested=False
        self.frame=None
        self.lamp=None
        self.armed=False
        self.armed_at=None
        self.ack=0.
        self.orphan=None
        self.high=0
        self.tripped=False
        self.confirmed=False
        self.stopped_by_timeout=False

    def handshake(self):
        # Exigir uma passagem real pelo laço gráfico DEPOIS da criação do
        # processo, ainda sem UAC, pausa de serviço ou acesso ao dongle.
        since=self.clock()
        while 0<=self.clock()-since<3.:
            self.poll(starting=True)
            require(not self.requested and self.orphan is None and not self.latched,
                    'Partida cancelada ou painel sem resposta. Nada iniciado.')
            if self.gui is not None and self.gui>since and self.sent>since and self.recent():return
            time.sleep(.015)
        raise Unsafe('O painel não confirmou a partida. Nada iniciado.')

    def poll(self,*,starting=False):
        if self.orphan is not None:return
        if not self.alive():
            self.latched=True
            self.orphan=self.clock()
            self.high=0
            self.tripped=self.confirmed=False
            return
        try:
            messages=self.link.input.take()
            if messages:
                sent,gui,expiry,stop,closing,frame,ack=messages[0]
                now=self.clock()
                require(valid(sent,0,now) and valid(gui,0,sent+.03) and valid(ack,self.ack,sent) and
                        all(type(f) is bool for f in (expiry,stop,closing)),
                        'Pulso inválido do painel.')
                if self.sent is not None and (sent<self.sent or gui<self.gui):
                    self.latched=True
                self.sent,self.gui,self.ack=sent,gui,ack
                self.latched|=expiry
                self.requested|=stop
                if self.lamp is not None:
                    self.lamp.closing|=closing
                    self.frame=frame
        except (ValueError,TypeError,OverflowError,RecursionError):
            self.latched=True
            self.frame=None
        now=self.clock()
        if starting:return
        # O fluxo inverso também precisa estar vivo. Um painel que envia pulsos
        # mas deixou de receber telemetria não pode manter a curva em redução.
        no_return=self.armed and now-max(self.armed_at,self.ack)>MAX_PULSE
        if (self.sent is None or not 0<=now-self.sent<=MAX_PULSE
                or not 0<=now-self.gui<=MAX_PULSE or no_return):
            self.latched=True

    def recent(self):
        self.poll()
        return not self.latched and not self.requested

    def is_set(self):
        self.poll()
        if self.requested:return True
        if self.orphan is None:return False
        if not self.armed or self.high>=3:return True
        # A sessão do usuário acabou. Dê tempo para solicitar e conferir o máximo
        # antes de devolver os serviços. Não deixe um controle órfão permanente.
        self.stopped_by_timeout=self.clock()-self.orphan>=EXIT_LIMIT
        return self.stopped_by_timeout

    def read(self):
        if (not self.recent() or self.sent is None or self.clock()-self.sent>.5
                or self.frame is None):return None
        if self.frame=='escuro' or type(self.frame) is list:return 'escuro'
        require(type(self.frame) is str and len(self.frame)==240,'Quadro de luz inválido.')
        px=bytes.fromhex(self.frame)
        require(len(px)==120,'Quadro incompleto de luz.')
        return tuple(struct.iter_unpack('BBB',px)),None

    def post(self,kind,data):
        if self.orphan is not None:return
        lamp=self.lamp
        flags=None if lamp is None else [lamp.enabled,lamp.need_restore,lamp.pending is not None]
        self.link.output.send([self.clock(),kind,data,flags])

    def light(self,**values):
        self.post('luz',values)

    def event(self,item):
        if item['kind']=='sem_radio':
            self.high=0
            self.tripped=self.confirmed=False
        elif item['kind']=='radio':
            if item.get('pedido') is not None and not self.armed:
                self.armed=True
                self.armed_at=self.clock()
            if item.get('vinculo_reconfirmado'):
                self.high=0
                self.tripped=self.confirmed=False
            if item['protecao'] and item['pedido']==100:
                # A leitura que causou o pedido não comprova a resposta a ele.
                if self.tripped and item.get('novo_retorno'):
                    if item['pwm_lido']==255 and item['rpm']>=1600:self.high+=1
                    else:self.high=0
                    self.confirmed=self.high>=3
                self.tripped=True
        self.post('evento',item)

    def summary(self):
        return dict(processo_separado=True,painel_perdido=self.latched,
                    painel_encerrado=self.orphan is not None,maximo_solicitado=self.tripped,
                    maximo_conferido=self.confirmed,prazo_esgotado=self.stopped_by_timeout)


def _run_control(mode,watch,rgb):
    if rgb:
        from slstudio.radio import Tracking,require_unsynced
        from slstudio.wire import Effect
        require_unsynced()
        b=live.get_binding()
        local=getattr(watch.link,'own',False) and mode=='livre'
        previous=Effect.from_local() if local else Effect.from_disk(b)
        watch.lamp=Tracking(b,previous,watch,watch.light)
        watch.lamp.brief=getattr(watch.link,'brief',False)
        watch.lamp.own=getattr(watch.link,'own',False)
        if getattr(watch.link,'own',False):
            from slstudio.shared_rgb import attach
            attach(watch.lamp,watch)
    watch.handshake()
    require(watch.recent() and not watch.is_set(),'A janela não está respondendo. A sessão não começou.')
    return live.session(mode,watch.event,watch,pulse=watch,lighting=watch.lamp)


def _entry(link,mode,rgb):
    """Só pode ser usado como filho de uma sessão iniciada com confirmação."""
    parent=mp.parent_process()
    require(parent is not None,'Falta o processo do painel.')
    watch=Watch(link,parent.is_alive)
    answer=None
    problem=None
    try:
        require(mode in ('curva','livre') and type(rgb) is bool,'Modo independente inválido.')
        answer=_run_control(mode,watch,rgb)
    except Exception as exc:
        problem='Autorização cancelada no Windows.' if getattr(exc,'winerror',0)==1223 else str(exc)[:480]
        problem=problem or 'Falha ao finalizar a sessão térmica.'
    if answer is not None:
        answer=dict(answer,**watch.summary())
    # O pai só lê esta caixa após o encerramento. Não depende da leitura da fila.
    link.final.send([answer,problem])


def _join(proc,link,sender,emit):
    try:
        while proc.is_alive():
            sender.update(tick())
            sender.drain(emit)
            proc.join(sender.delay())
        proc.join()
        sender.drain(emit)
        result=link.final.take()
        if not result and sender.exit_guard is not None and not sender.expired:
            saved=sender.exit_guard.after_exit(proc,sender.stop,sender.pulse,emit)
            if saved is not None:raise Unsafe(saved.message())
        require(proc.exitcode==0 and len(result)==1,
                'Perda do processo de controle. Confira a refrigeração e o L-Connect imediatamente.')
        answer,problem=result[0]
        if problem:raise Unsafe(problem)
        require(isinstance(answer,dict) and answer.get('supervisor') is True,
                'Saída sem confirmação do supervisor. Confira o giro e os serviços.')
        return answer
    finally:
        if proc.is_alive():
            # Mesmo em falha da interface, nunca matar o processo que controla o motor.
            sender.stop.set()
            while proc.is_alive():
                sender.update(tick())
                proc.join(INTERVAL)
        proc.close()


def supervised(mode,emit,stop,*,pulse,lighting=None,protect_exit=False):
    if mode not in ('curva','livre'):
        return live.session(mode,emit,stop,pulse=pulse,lighting=lighting)
    require(isinstance(pulse,live.PanelPulse) and pulse.recent() and not stop.is_set(),
            'A janela não está disponível para iniciar o controle.')
    exit_guard=None
    if mode=='livre' and protect_exit is True:
        from .recovery import ExitGuard
        exit_guard=ExitGuard()
    link=Link()
    link.own=getattr(lighting,'own',False) is True
    if link.own:link.input=Messages(1,3072)
    link.brief=getattr(lighting,'brief',False) is True
    require(not link.brief or (link.own and mode=='curva'),'Modo de ensaio sem retorno.')
    sender=Sender(link,pulse,stop,lighting,exit_guard)
    proc=CTX.Process(target=_entry,args=(link,mode,lighting is not None),daemon=False,
                     name='SL · controle térmico')
    proc.start()
    return _join(proc,link,sender,emit)
