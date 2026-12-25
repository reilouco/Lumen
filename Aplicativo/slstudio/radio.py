"""Rádio RGB endereçado. A saída com 4+2 não carrega o controle térmico."""
from __future__ import annotations
from contextlib import contextmanager, ExitStack
from collections import deque
from dataclasses import dataclass
import threading,time
from slguard.local import WORK
from slguard.windows import (_Port,radio_inventory,ensure_free,tick,service_state)
from slguard.local import REGISTER, get_binding
from slguard.board import read_report
from slguard.protocol import Binding,parse_rx,require,Unsafe,check_tx,SL_TYPE,clock_packet
from .locking import exclusive,singleton
from .selection import Selector
from .fileiras import direct as direct_pixels
from .wire import Effect,packets,validate_block,physical
from .artemis import find_processes
from . import rgbstream as video
from . import resume
MOTOR='SL-LCD-Controle-JMR-1'
NO_OTHER='Feche o painel SL LCD Controle antes de iniciar uma sessão conjunta.'
RX_QUERY=b'\x10\x01'+bytes(62)
BUDGET=.158

def check_idle():
    ensure_free()
    names=('LumaLi.exe','FanLCD.exe','L-Connect 3.exe','SLStudioBridge.exe')
    require(not find_processes(names),'Feche os outros aplicativos de controle da SL antes de prosseguir.')

def require_unsynced():
    require(all(not (WORK/folder/'restaurar.json').exists() for folder in ('estado-sl','estado-sl2')),
            'Recupere a luz da última sessão do Sync antes de continuar.')

def validate_wire(row):
    # Bits 5 e 4 são as linhas PWM e FG. O bit 6 é a sincronização *da luz*.
    require((row.flags & 0x30)==0x30 and not row.flags&0x40,
            'Falta a telemetria dos fios PWM e FG, ou a placa já controla a iluminação.')
    require(750<=row.rpm<=2250 and row.tick>1,'Confira rotação e sinal da SL antes da sincronização.')
    return row

def identify(reply,master):
    # A primeira lista vem só da interface RX. Não selecionar ou cadastrar
    # aparelhos com endereço de origem ausente, alheio ou duvidoso.
    require(type(master) is bytes and len(master)==6 and master not in (bytes(6),b'\xff'*6),
            'Identidade do dongle inválida.')
    require(type(reply) is bytes and 4<=len(reply)<=512 and reply[0]==16 and
            reply[1]<=10 and len(reply)>=4+42*reply[1],'Lista de receptores inválida.')
    require(reply[1],'O dongle ainda não detectou a SL. Confira a alimentação e o receptor LCD 4+2.')
    records=[reply[i:i+42] for i in range(4,4+42*reply[1],42)]
    require(all(row[41]==28 for row in records),'Registro incompleto do RX.')
    owned=[row for row in records if row[6:12]==master and row[18]!=255]
    def sl(row):
        return row[18:20]==b'\0\1' and row[24:28]==SL_TYPE
    if not owned:
        visible=[row for row in records if sl(row) and row[:6] not in (bytes(6),b'\xff'*6,master)
                 and int.from_bytes(row[14:18],'big')>1]
        if len(visible)>1:
            raise Unsafe('Mais de uma SL visível. Identifique a sua no L-Wireless SYNC Setup antes de parear. Nenhum vínculo foi alterado.')
        if visible:
            addr=visible[0][6:12]
            if addr==bytes(6):
                raise Unsafe('Há uma SL sem vínculo. Confirme se é a sua no L-Wireless SYNC Setup do L-Connect antes de parear. Nada enviado à fan.')
            if addr not in (b'\xff'*6,visible[0][:6]):
                raise Unsafe('Há uma SL vinculada a outro dongle. Confira o controlador no L-Wireless SYNC Setup. Nenhum vínculo foi alterado.')
    require(len(owned)==1 and sl(owned[0]),
            'Confirme o vínculo de uma única SL Wireless LCD 120 neste dongle.')
    r=owned[0]
    b=Binding(r[:6],master,r[12],r[13])
    return validate_wire(parse_rx(reply,b))

def send(tx,b,effect,original,*,clock=time.perf_counter,sleep=time.sleep):
    """Janela curta. A lista é recalculada antes de cada bloco e não vem da interface."""
    blocks=packets(b,effect,original=original)
    t0=clock()
    for rep,index in enumerate((0,0,0,0,1)):
        require(0<=clock()-t0<BUDGET,'A janela de cor expirou.')
        block=validate_block(b,blocks[index],effect,index,original)
        for part in block:
            require(0<=clock()-t0<BUDGET,'O USB demorou a responder. Luz suspensa.')
            tx._out(part)
            sleep(.001)
        if rep<3:sleep(.020)
    return clock()-t0

def send_board(tx,b,effect,original,*,clock=time.perf_counter,sleep=time.sleep,shared=False):
    """Um lote por janela. O orçamento do USB também vale no modo compartilhado."""
    if type(effect) is not video.Burst:
        return send(tx,b,effect,original,clock=clock,sleep=sleep)
    require(type(original) is Effect and original.key!=effect.key,'Cena de retorno incompatível.')
    original.validate(replay=True)
    stream=effect.packets(b,shared=shared)
    started=clock()
    for i,part in enumerate(stream):
        require(0<=clock()-started<BUDGET,'Tempo de transmissão RGB excedido. Confira a luz.')
        tx._out(part)
        sleep(.001)
        if i in (3,7,11):sleep(.020)
    return clock()-started

class AnimationClock:
    """Sincroniza a cena em movimento com o TX. Uso restrito à saída 4+2."""
    def __init__(self,b,stop,*,clock=time.monotonic,sleep=time.sleep):
        self.b=b
        self.stop=stop
        self.clock=clock
        self.sleep=sleep
        self.due=0.
        self.tick=None

    def sync(self,tx,row,scene):
        # Sem mensagem de manutenção de PWM. Só depois de o RX comunicar
        # a cena do Lumen, no mesmo fluxo de E/S dos relatórios de cor.
        now=self.clock()
        if (self.stop.is_set() or now<self.due or row.tick==self.tick
                or type(scene) is not video.Burst):
            return
        validate_wire(row)
        require(row.who==self.b and row.effect==scene.key,
                'Receptor ou animação diferente da sessão.')
        frames=clock_packet(self.b)
        # Barreira exclusiva do RGB. Proibir inclusive o comando de máximo
        # e o formato antigo do relógio com dados de sensores.
        require(type(frames) is tuple and len(frames)==4 and
                all(type(p) is bytes and len(p)==64 and p[:4]==bytes((16,i,self.b.channel,255))
                    for i,p in enumerate(frames)) and
                b''.join(p[4:] for p in frames)==
                b'\x12\x14'+bytes(6)+self.b.master+b'\x14'*50+bytes(176),
                'Pulso de animação inválido.')
        for part in frames:
            require(0<=self.clock()-now<BUDGET,'Tempo de sincronização da animação excedido.')
            tx._out(part)
            self.sleep(.001)
        self.due=now+1.
        self.tick=row.tick


class Tracking:
    """Uma cena em trânsito. O quadro seguinte será sempre o mais recente."""
    def __init__(self,b,original,selector,emit,*,clock=time.monotonic,writer=send,feed=None,animation_clock=None):
        self.b=b
        self.original=original
        self.original.validate(replay=True)
        self.selector=selector
        self.emit=emit
        self.clock=clock
        self.writer=writer
        self.feed=feed
        self.animation_clock=animation_clock
        self.suspended=False
        self.previous=None
        self.pending=None
        self.confirmed=0
        self.stamps=deque(maxlen=12)
        self.age=0.
        self.retry=0
        self.last=0.
        self.enabled=True
        self.need_restore=False
        self.issue=None
        self.waiting=False
        self.handled=False
        self.matched=False
        self.closing=False
    def accept(self,r):
        require(r.who==self.b,'A SL mudou de identidade.')
        now=self.clock()
        if self.pending:
            e,px,ts=self.pending
            if r.effect==e.key:
                self.stamps.append(now)
                self.need_restore=e!=self.original
                self.previous=e
                self.pending=None
                self.confirmed+=1
                self.retry=0
                period=(len(self.stamps)-1)/max(.001,now-self.stamps[0])
                note='40 LEDs confirmados pelo receptor.' if self.need_restore else 'Luz anterior confirmada.'
                if type(e) is video.Burst:
                    if self.feed:self.feed.confirmed(e.scene.count,now-ts)
                    note=f'Lote RGB confirmado   ·   {e.scene.count} quadros a 32 fps nominais.'
                if self.suspended:note='Lote sem retorno. Cena anterior confirmada. Reinicie a luz para tentar novamente.'
                self.emit(note=note,
                          delay=round(1000*(now-ts)),rate=period,count=self.confirmed,pixels=px,light_stamp=now,
                          **({'packet_frames':e.scene.count} if type(e) is video.Burst and getattr(self,'own',False) else {}))
            elif r.effect not in {self.original.key,self.previous.key}:
                raise Unsafe('O efeito mudou fora do Lumen. Controle da luz suspenso.')
        if not self.pending:
            require(r.effect==(self.previous or self.original).key,'A luz do receptor diverge da cópia local. Confira o efeito estático no L-Connect.')
            self.previous=self.previous or self.original
            self.matched=True
    def push(self,tx,e,px):
        now=self.clock()
        self.pending=(e,px,now)
        self.need_restore=True
        self.handled=True
        self.writer(tx,self.b,e,self.original)
        self.last=now

    def advance(self,tx,r,*,closing=False,alone=False):
        self.accept(r)
        now=self.clock()
        if self.pending:
            e,px,ts=self.pending
            if closing and e!=self.original:
                if now-ts<.50:return
                self.retry=0
                self.push(tx,self.original,None)
            elif type(e) is video.Burst and now-ts>=1.8:
                # A identidade já foi conferida. Não reenviar uma cena de vídeo antiga.
                self.suspended=True
                self.push(tx,self.original,None)
            elif now-ts>=1.8:
                require(self.retry<1,'O receptor não confirmou o efeito. Verifique a iluminação.')
                self.retry+=1
                self.push(tx,e,px)
            return
        if closing or (self.animation_clock and self.animation_clock.stop.is_set()):
            if self.need_restore:self.push(tx,self.original,None)
            return
        gap=.110 if self.feed and self.feed.active else .20
        if self.suspended or now-self.last<gap:return
        try:
            command=self.feed.next() if self.feed else None
        except ValueError as exc:
            # Falha da fonte antes de qualquer escrita. Só devolver uma
            # cena ainda reconhecida no receptor. Nunca repetir o último lote.
            self.issue=str(exc)
            self.suspended=True
            if self.need_restore:self.push(tx,self.original,None)
            return
        if command is video.HOLD:return
        if command is not None:
            # Não sincronizar por causa de uma animação antiga. Há um lote
            # novo, o anterior foi aceito e não há outro receptor visível.
            if self.animation_clock:
                if not self.feed.valid() or self.animation_clock.stop.is_set():return
                if (alone and self.need_restore and type(self.previous) is video.Burst
                        and type(command[0]) is video.Burst):
                    self.animation_clock.sync(tx,r,self.previous)
                    if not self.feed.valid() or self.animation_clock.stop.is_set():return
            elif self.feed and not self.feed.valid():return
            self.present(tx,*command)
            return
        try:
            req=self.selector.read()
        except ValueError as exc:
            self.issue=str(exc)
            req=None
        if req=='escuro':
            if type(self.previous) is not video.Burst:return
            req=None
        if not req:
            if self.need_restore:self.push(tx,self.original,None)
            elif not self.waiting:
                self.emit(note=self.issue or 'Sem cor há 3 s. Luz original em uso.',rate=0,pixels=None)
                self.waiting=True
            return
        px,_=req
        self.present(tx,Effect.live(px),physical(px))
    def present(self,tx,e,px):
        self.waiting=False
        self.issue=None
        require(e.key!=self.original.key,'O identificador do quadro coincide com o efeito inicial.')
        if e==self.previous:return
        require(e.key!=self.previous.key,'O identificador de duas cores coincidiu.')
        self.push(tx,e,px)

    def after_motor(self,radio,r):
        if not self.enabled:return
        try:
            require(r.old_wiring and radio.identity==self.b and r.who==self.b and
                    radio._confirmed and not radio._full_only,'Janela da SL indisponível.')
            if self.feed:self.feed.attach(radio)
            self.advance(radio._tx,r,closing=self.closing)
        except Exception as e:
            # Um erro de luz não encerra a curva. O próprio controle tratará falhas de rádio.
            self.enabled=False
            self.emit(note='Luz suspensa. '+str(e)[:150],rate=0,pixels=None)

@contextmanager
def pair():
    check_idle()
    txs,rxs=radio_inventory()
    require(len(txs)==len(rxs)==1,'A iluminação precisa do dongle L-Wireless V1 pareado.')
    with ExitStack() as stack:
        rx=_Port(rxs[0],1); stack.callback(rx.close)
        tx=_Port(txs[0],0); stack.callback(tx.close)
        check_idle()
        yield tx,rx

class BoardProbe:
    def __init__(self,rx,b,clock=time.monotonic):
        self.rx=rx;self.b=b;self.clock=clock
        self.tick=None;self.steps=0
        self.since=clock()
        self.alone=False
    def read(self):
        self.alone=False
        raw=self.rx.query(RX_QUERY,512)
        r=validate_wire(parse_rx(raw,self.b))
        now=self.clock()
        require(0<=now-self.since<1.6,'Sem telemetria recente do receptor 4+2.')
        if self.tick!=r.tick:
            require(self.tick is None or 0<((r.tick-self.tick)&0xffffffff)<16000,'O receptor reiniciou.')
            self.steps+=1;self.tick=r.tick;self.since=now
            self.alone=raw[1]==1
        return r

@dataclass(frozen=True,repr=False)
class SceneConsent:
    # Vínculo apenas em memória. Válido para um único estado observado do receptor.
    binding:Binding
    initial:bytes
    replacement:Effect
    expires:float

    def accepts(self,r,fallback,now):
        return (self.binding==r.who and self.initial==r.effect and self.replacement==fallback
                and self.expires-120<=now<self.expires)

class NewScene(Unsafe):
    def __init__(self,r,replacement):
        super().__init__('O efeito atual é desconhecido. Nada enviado. Inicie de novo para escolher se quer substituir a luz pela cena salva.')
        self.offer=SceneConsent(r.who,r.effect,replacement,time.monotonic()+120.)

def board_scene(tx,probe,r,approved,stop,emit):
    if approved is not None:
        require(type(approved) is SceneConsent and approved.binding==r.who and approved.initial==r.effect,
                'Aparelho ou efeito diferente da confirmação. Nada foi enviado.')
    try:
        initial=Effect.from_disk(r.who)
    except (OSError,ValueError,TypeError,KeyError):
        initial=None
    if initial is not None and initial.key==r.effect:return initial,r
    # Durante a troca de receptor, um perfil desconhecido nunca é substituído
    # sem consentimento explícito e uma segunda verificação das condições.
    local=Effect.from_local()
    local.validate(replay=True)
    if local.key==r.effect:return local,r
    if approved is None:raise NewScene(r,local)
    require(type(approved) is SceneConsent and approved.accepts(r,local,time.monotonic()),
            'O receptor, o efeito ou o prazo de confirmação mudou. Nenhuma luz foi enviada.')
    check_idle()
    require(read_report(REGISTER).checked and not stop.is_set(),'Confirmação do cabo cancelada.')
    fresh=probe.read()
    require(approved.accepts(fresh,local,time.monotonic()) and not stop.is_set(),
            'A iluminação mudou. Nada foi substituído.')
    emit(note='Aplicando a cena estática autorizada para o receptor novo…')
    send(tx,r.who,local,local)
    until=time.monotonic()+2.1
    while time.monotonic()<until:
        if stop.wait(.11):break
        ensure_free()
        row=probe.read()
        if row.effect==local.key:return local,row
        require(row.effect==r.effect,'Outro programa mudou a cena. Confira a SL.')
    raise Unsafe('O receptor não confirmou a cena de saída. Verifique a iluminação.')

def board_run(tx,rx,owner,sel,emit,stop,*,approved=None,profile=None,expected=None):
    r0=identify(rx.query(RX_QUERY,512),owner)
    b=r0.who
    probe=BoardProbe(rx,b)
    def master():
        response,begin,end=tx.query(bytes((17,b.channel))+bytes(62),64,timed=True)
        return check_tx(response,b),begin,end
    first=master()
    limit=time.monotonic()+3.8
    while probe.steps<3:
        if stop.wait(.07):return
        require(time.monotonic()<limit,'Sem três leituras distintas da SL.')
        r=probe.read()
    anchor=video.Anchor.from_queries(first,master())
    check_idle()
    if stop.is_set():return
    last_report=read_report(REGISTER)
    require(last_report.checked,'O registro do cabo mudou.')
    key=resume.radio_key(last_report,b)
    resume.verify(expected,key)
    require(expected is None or approved is None,'A retomada não substitui efeitos desconhecidos.')
    initial,r=board_scene(tx,probe,r,approved,stop,emit)
    with ExitStack() as stack:
        feed=None
        if profile is not None:
            feed=video.Feed(sel,profile,anchor)
            stack.callback(feed.close)
        track=Tracking(b,initial,sel,emit,writer=send_board,feed=feed,
                       animation_clock=AnimationClock(b,stop) if feed else None)
        track.accept(r)
        emit(note='Receptor 4+2 identificado. O PWM fica com a placa.',rpm=r.rpm,stamp=time.monotonic(),direct_key=key)
        end=None
        while True:
            t=time.monotonic()
            if stop.is_set() and end is None:end=t+4.4
            require(end is None or t<end,'A luz anterior não foi confirmada a tempo.')
            ensure_free()
            require(read_report(REGISTER)==last_report,'O registro do cabo mudou.')
            r=probe.read()
            emit(rpm=r.rpm,stamp=t)
            if stop.is_set() and end is None:end=time.monotonic()+4.4
            track.advance(tx,r,closing=end is not None,alone=probe.alone)
            if (end is not None or track.suspended) and not track.need_restore and not track.pending:break
            if feed and feed.active and end is None and not track.pending and not track.suspended:
                remaining=max(0.,.110-(time.monotonic()-track.last))
                if remaining>0 and stop.wait(remaining):continue
                if not stop.is_set():feed.wake.wait(video.SPAN)
            else:
                # Primeiro retorno logo após concluir o lote. Se o receptor
                # ainda não o aceitou, não pressionar a porta com novas tentativas.
                just_sent=(track.pending and type(track.pending[0]) is video.Burst and track.last>=t)
                if (not just_sent and feed and feed.active and end is None and track.pending
                        and type(track.pending[0]) is video.Burst and not feed.wake.is_set()):
                    # Se a primeira leitura ainda é da cor anterior, esperar
                    # pelo próximo lote. Nunca bloquear a fila por mais 210 ms.
                    feed.wake.wait(.21)
                    continue
                remaining=.005 if just_sent else max(0.,(.21 if track.pending else .20)-(time.monotonic()-t))
                if end is not None:time.sleep(remaining)
                else:stop.wait(remaining)
        require(not track.suspended,(track.issue or 'Lote sem retorno.')+' Luz original em uso. A curva continua na placa.')
        emit(note='Luz original em uso. A rotação continua na placa.',rpm=None)

def board_output(out):
    require(read_report(REGISTER).checked,'Antes do modo 4+2, registre a verificação na UEFI em SL LCD Controle.')
    from . import native_link
    require(native_link.service() is None or native_link.parked(),
            'Em Proteção, pause o Núcleo antes de usar a saída direta pelo 4+2.')
    require_unsynced()
    with exclusive(),singleton(MOTOR,NO_OTHER),pair() as (tx,rx):
        # O rádio pode ter outro receptor depois da troca. O dongle já conhecido precisa ser o mesmo.
        try:
            board_run(tx,rx,get_binding().master,Selector(out.source,out.options,map_bytes=direct_pixels),out.publish,out.stop_event,
                      approved=out.authorized_mode,profile=getattr(out,"video_profile",None),
                      expected=getattr(out,"expected",None))
        except NewScene as e:
            out.offer=e.offer
            raise

def standalone_mode():
    states={service_state(n) for n in ('LConnectService','LConnectServiceWatcher')}
    if states=={'ativo'}:return 'curva'
    if states<=set(('ausente','parado')):return 'livre'
    raise Unsafe('Estado misto de serviços. Confira o L-Connect e o Watcher.')

def coordinated_output(out):
    from slguard import session as thermal
    from slguard.isolated import supervised
    require(not REGISTER.exists(),'A troca do cabo foi registrada. Não use o modo de dois fios.')
    require_unsynced()
    b=get_binding()
    require(thermal.proven(b),'Verifique antes a proteção do motor no SL LCD Controle.')
    mode=standalone_mode()
    require(mode==out.authorized_mode,'Os serviços mudaram de estado. Confira o modo antes de continuar.')
    own=getattr(out,'independent',False) is True
    if own:
        require(not find_processes(('L-Connect 3.exe',)),'Feche o aplicativo L-Connect pela bandeja.')
        require(not out.brief or mode=='curva','O ensaio integrado precisa de retorno ao L-Connect.')
    original=Effect.from_local() if own and mode=='livre' else Effect.from_disk(b)
    if own and mode=='curva':original.save_local()
    selector=Selector(out.source,out.options,map_bytes=direct_pixels) if own else Selector(out.source,out.options)
    track=Tracking(b,original,selector,out.publish)
    track.own=own
    track.brief=own and out.brief
    if own:
        from .shared_rgb import Sampler
        track.sampler=Sampler(selector,out.video_profile)
    out.pulse=thermal.PanelPulse()
    strong=0
    ready=False
    controlled=False
    def monitor(x):
        nonlocal strong,ready,controlled
        k=x['kind']
        if own:out.event(x,track)
        if k=='radio':
            controlled |= x.get('pedido') is not None
            if x['protecao'] or x.get('encerrando') or out.stop_event.is_set() or out.return_light_until is not None:ready=False
            elif not ready and x.get('novo_retorno'):
                high=x['pedido']==100 and x['rpm']>=1600 and x['pwm_lido']==255
                strong=strong+1 if high else 0
                ready=strong>=3 and x['segundos']>=2.
            age=max(x.get('novo_dado_ms') or 0,x.get('cpu_idade_ms') or 0)+x.get('atraso_painel_ms',0)
            out.publish(thermal=ready,stamp=time.monotonic()-age/1000,rpm=x['rpm'],temp=x['tctl'],
                        cooling=x['estado'],alarm=x['protecao'],full_confirmed=bool(x.get('maximo_conferido')))
            if x['protecao']:
                detail='100% confirmado em três retornos.' if x.get('maximo_conferido') else 'Pedido de 100%. Confira o giro.'
                out.publish(note='Proteção ativa. Luz suspensa. '+detail,rate=0.,pixels=None)
            if out.return_light_until is not None:
                track.closing=True
                if (time.monotonic()>=out.return_light_until or not track.enabled or x['protecao']
                        or (track.pending is None and not track.need_restore)):
                    out.stop_event.set()
                else:out.publish(note='Restaurando a cena de luz. A curva ainda está ativa.')
        elif k in ('preparo','antes','autorizacao','iniciando'):
            out.publish(note={'preparo':'Verificando amostras da CPU…','autorizacao':'Aguardando confirmação do Windows…',
                        'antes':'Conferindo estado anterior…','iniciando':'Confirmando a rotação máxima…'}[k])
        elif k=='sem_radio':
            ready=False
            strong=0
            out.publish(thermal=False,stamp=0.,alarm=True,rpm=None,temp=None,
                        cooling='Sem retorno da SL',full_confirmed=False,rate=0.,pixels=None,
                        note='Conferindo o mesmo receptor por até 5 s. Verifique a refrigeração agora.')
            if out.return_light_until is not None:out.stop_event.set()
        elif k=='recuperando':
            out.publish(thermal=False,stamp=0.,alarm=True,rpm=None,temp=None,
                        cooling='Curva interrompida',full_confirmed=False,rate=0.,pixels=None,interrupted=True,
                        note='Conferindo o receptor para pedir apenas 100%. Confira o giro da fan.')
        elif k in ('devolvendo','volta','liberar_tela'):
            out.publish(note='Encerrando o controle supervisionado…',thermal=False,cooling='',stamp=0.,
                        alarm=False,full_confirmed=False,rpm=None,temp=None)
        elif k=='resultado':
            note='Curva do L-Connect restaurada.' if x.get('restored') else 'Sessão encerrada. Confira a rotação da SL.'
            if track.need_restore:note+=' Confira a luz, o último quadro pode permanecer.'
            out.publish(thermal=False,rpm=None,temp=None,note=note,cooling='',alarm=False,full_confirmed=False)
    with exclusive(),singleton(MOTOR,NO_OTHER):
        try:
            result=supervised(mode,monitor,out.stop_event,pulse=out.pulse,lighting=track,protect_exit=mode=='livre')
            if own:out.complete(result,track)
        except Exception:
            # Na sessão livre não há serviço anterior para retomar o controle.
            # Mantenha o aviso após a saída, inclusive na perda persistente de sinal.
            if controlled and mode=='livre':
                out.publish(thermal=False,stamp=0.,alarm=True,rpm=None,temp=None,
                            cooling='Curva interrompida',full_confirmed=False,rate=0.,
                            pixels=None,interrupted=True)
            raise
