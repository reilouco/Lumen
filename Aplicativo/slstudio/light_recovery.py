"""Retomada limitada do RGB no canal aberto do serviço. Não acessa o USB."""
from collections import deque


class LightRecovery:
    """Distingue a pausa interna do Núcleo de uma pausa escolhida pelo usuário."""
    RETRY=(.60,2.4)

    def __init__(self):
        self.since=self.stable=self.next=None
        self.last_frame=None
        self.tries=0
        self.requests=self.recovered=self.conflicts=0
        self.pending=False
        self.proof=None
        self.recent=deque(maxlen=3)
        self.started=None

    def inactive(self):
        self.since=self.stable=self.next=self.last_frame=None
        self.pending=False
        self.tries=0

    def wants(self,now,r,source):
        # Na R4 uma mudança vista durante uma sequência já reconhecida pode
        # ser a volta ao efeito padrão do receptor. O serviço tem o par USB
        # exclusivo. Permitir uma só reposição após checar os outros programas.
        m=getattr(r,'motion',None)
        if m and m.reason==2 and (getattr(r,"feedback",None) or self.tries or self.recent and now-self.recent[-1]<60 or
                m.active or m.echoes<2 or m.batches<8 or m.unexpected<2 or not r.relay):
            self.since=self.last_frame=None
            return False
        # Só contar retornos e quadros novos, inclusive o preto de uma camada vazia.
        if (not r or r.mode!=0 or not r.ready or not r.paused or r.cause or r.wake==1 or
                m and m.reason==3 or
                r.age>.8 or not r.first_curve or r.temp>=7000 or source.index!=0):
            self.since=self.last_frame=None
            return False
        self.stable=None
        if self.next is not None and now<self.next:return False
        if self.tries>=len(self.RETRY):
            # Só com a telemetria da R12 ou superior e depois de falha de transporte. A
            # identificação de outro efeito ou uma pausa do usuário prevalece.
            w=getattr(r,'watch',None)
            if (not m or m.reason not in (1,4,5,6,7,8) or not w or w.pending or
                    not r.relay or not r.confirmed_relay or not self.recent or
                    now-self.recent[-1]<min(120.,30.*2**min(2,self.tries-2))):
                return False
            cpu=w.cpu
            if cpu is None or cpu>=70:return False
        if len(self.recent)==self.recent.maxlen and now-self.recent[0]<60.:
            return False
        f,_,error=source.status()
        if error or f is None or f.pid<=0 or not 0<=f.age<160 or len(f.data)!=120:
            self.since=self.last_frame=None
            return False
        if self.since is None or self.last_frame[0]!=f.pid:
            self.since=now
            self.last_frame=(f.pid,f.seq,r.when)
            return False
        # Na primeira perda de eco de uma animação estabelecida, uma
        # leitura nova do serviço e um quadro distinto bastam. Mantém
        # o recuo, as verificações de dono e o limite de três por minuto.
        delay=self.RETRY[0]
        w=getattr(r,'watch',None)
        if (not self.tries and m and m.reason==1 and m.echoes>=2 and not m.unexpected
                and w and not w.pending and r.confirmed_relay and r.temp<6500):
            cpu=w.cpu
            if cpu is not None and 5<=cpu<65:delay=.30
        return (now-self.since>=delay and f.seq!=self.last_frame[1]
                and r.when>self.last_frame[2])

    def defer(self,now):
        # Sem insistir a cada quadro se houver outro controlador.
        self.since=self.last_frame=None
        self.conflicts+=1
        self.next=now+min(60.,10.*self.conflicts)

    def requested(self,now,automatic):
        if automatic:
            self.recent.append(now)
            self.tries+=1
        else:self.tries=0
        self.since=self.last_frame=self.stable=None
        self.next=now+self.RETRY[1]
        self.pending=True
        self.started=now
        self.requests+=1

    def confirm(self,now,r,proofs,profile):
        # A liberação do canal, sozinha, não prova que o receptor aceitou
        # os pixels. Exigir o último quadro de um lote do perfil corrente.
        if not self.pending and not self.tries:return False
        if not r.ready or r.paused:
            self.stable=None
            return False
        if self.pending:
            if not r.pixels or profile is None:return False
            if not any(k==profile and px==r.pixels and
                       (r.scenes>before or r.retained and r.still) for k,px,before in proofs):
                return False
            self.proof={'tempo_ms':round(1000*(now-self.started)),'cena':r.scenes,
                        'mantida':r.retained,'pontos':len(r.pixels)//3,
                        'lados_distintos':r.pixels[:60]!=r.pixels[60:]}
            self.recovered+=1
            self.pending=False
            self.stable=now
            return True
        if self.stable is None:self.stable=now
        if now-self.stable>=8.:
            self.tries=0
            self.next=self.stable=None
        return False

    def summary(self):
        return dict(pedidos_retomada_rgb=self.requests,retomadas_rgb_confirmadas=self.recovered,
                    ultimo_retorno_rgb=self.proof,retomadas_adiadas=self.conflicts)
