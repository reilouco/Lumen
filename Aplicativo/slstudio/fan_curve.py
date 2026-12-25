"""Pontos da curva. O serviço valida de novo todos os valores e calcula o comando."""
from __future__ import annotations
import time,struct,uuid
from functools import lru_cache
from dataclasses import dataclass
from slguard.protocol import require

DEFAULT=((45,40),(55,45),(60,50),(65,60),(70,70),(75,85),(80,100))
MIN_C=25
MAX_COUNT=10
SIZE=24

def lower(temp):
    return max(40,100-4*(80-temp))

def validate(nodes):
    require(type(nodes) is tuple and 2<=len(nodes)<=MAX_COUNT,'Use de 2 a 10 pontos, incluindo o limite fixo.')
    old,previous=MIN_C-1,40
    for i,node in enumerate(nodes,1):
        require(type(node) is tuple and len(node)==2 and all(type(v) is int for v in node),
                f'Preencha o ponto {i} com dois números inteiros.')
        c,p=node
        require(MIN_C<=c<=80 and (c<80 or i==len(nodes)),f'No ponto {i}, use uma temperatura de 25 a 79 °C.')
        require(c>old,f'O ponto {i} deve ficar acima de {old} °C.')
        require(lower(c)<=p<=100,f'A {c} °C, use de {lower(c)} a 100% de PWM.')
        require(p>=previous,f'O ponto {i} precisa de pelo menos {previous}% para manter a curva crescente.')
        old,previous=c,p
    require(nodes[-1]==(80,100),'O ponto final é fixo em 80 °C e 100%.')
    return nodes

def encode(nodes):
    validate(nodes)
    return bytes([len(nodes)]+[v for pair in nodes for v in pair]).ljust(SIZE,b'\0')

@lru_cache(maxsize=24)
def decode(raw):
    require(type(raw) is bytes and len(raw)==SIZE and 2<=raw[0]<=MAX_COUNT and
            not any(raw[1+2*raw[0]:]),'Formato de curva incompatível.')
    return validate(tuple((raw[i],raw[i+1]) for i in range(1,2*raw[0],2)))

def percent(nodes,c):
    if not 5<=c<80:return 100
    if c<=nodes[0][0]:return nodes[0][1]
    for (x,a),(y,b) in zip(nodes,nodes[1:]):
        if c<=y:
            if c==y:return b
            return min(100 if a==100 else 99,int(a+(c-x)*(b-a)/(y-x)+.5))
    return 100

def adjust(nodes,index,c,p):
    """Conter o arraste entre os vizinhos. Campos numéricos exibem erro em vez de corrigir."""
    if index<0 or index>=len(nodes)-1:return nodes
    old,previous=nodes[index-1] if index else (MIN_C-1,40)
    end,top=nodes[index+1]
    c=max(old+1,min(end-1,int(c)))
    p=max(previous,lower(c),min(top,int(p)))
    return validate(nodes[:index]+((c,p),)+nodes[index+1:])

def insert(nodes,at=None):
    require(len(nodes)<MAX_COUNT,'O limite é de 10 pontos.')
    temps={c for c,p in nodes}
    if at is None:
        # Dividir o trecho editável mais longo. Em empate, preferir o mais quente.
        xs=([MIN_C-1] if nodes[0][0]>MIN_C else [])+[c for c,p in nodes]
        at=max(((b-a,a,b) for a,b in zip(xs,xs[1:]) if b-a>=2))[1:]
        at=sum(at)//2
    c=min((x for x in range(MIN_C,80) if x not in temps),key=lambda x:abs(x-at))
    return validate(tuple(sorted(nodes+((c,percent(nodes,c)),))))

@dataclass(frozen=True)
class Receipt:
    points:tuple
    fallback:bool
    applied:tuple
    temp:int
    guard:int
    pct:int
    header:int
    pwm:int
    phase:int
    stage:int

def request(before=None,after=None):
    if before is None and after is None:return b'SLQ1'+bytes(60)
    return b'SLQ1\x01\0\0\0'+encode(before)+encode(after)+bytes(8)

def reply(raw,after=None):
    require(len(raw)==64 and raw[:4]==b'SLC1' and raw[5] in (0,1) and not any(raw[6:8]),
            'Resposta inválida do editor de curva.')
    errors={1:'O Núcleo recusou os pontos. Confira os limites.',
            2:'A curva mudou desde a abertura. Feche e reabra o editor para atualizar os pontos.',
            3:'O serviço está em transição. Tente de novo após a reconexão.',
            4:'Falha ao gravar no Windows. A curva em uso foi preservada.'}
    require(raw[4]==0,errors.get(raw[4],'Não foi possível confirmar a configuração.'))
    nodes=decode(raw[8:32])
    require(after is None or nodes==after and not raw[5],'A gravação ainda não foi confirmada.')
    active=decode(raw[32:56]) if any(raw[32:56]) else ()
    return Receipt(nodes,bool(raw[5]),active,*struct.unpack_from('<H6B',raw,56))

def exchange(pid,before=None,after=None,*,model=''):
    """Uma transação solicitada pelo usuário. O canal de iluminação fica livre."""
    from . import native_link as link
    data=request(before,after)
    require(type(pid) is int and pid>0,'Núcleo indisponível.')
    if model:
        require(uuid.UUID(model).hex==model,'Simulação inválida.')
    else:
        require((link.USE14 or link.EDITION13 or link.EDITION12 or link.EDITION11) and link.proven(True) and link.service()==pid,
                'Reconecte o Lumen ao Núcleo para editar a curva.')
    end=time.monotonic()+1.
    while True:
        try:
            handle=(link.win.CreateFile(r'\\.\pipe\SLStudio.Curva.v1.'+model,0x100003,0,0,3,0x40110000,0)
                    if model else link.service_channel(editor=True))
            break
        except OSError as exc:
            if exc.winerror not in (2,231) or time.monotonic()>=end:raise
            time.sleep(.06)
    try:
        owner=link.D()
        link.checked(link._server(handle,link.C.byref(owner)))
        require(owner.value==pid and (model or link.service()==pid),'O serviço mudou durante a edição.')
        item,err=link.win.WriteFile(handle,data,True)
        require(link._wait(item,err)==64,'A solicitação não foi entregue.')
        item,err=link.win.ReadFile(handle,64,True)
        require(link._wait(item,err)==64,'Confirmação incompleta. Recarregue a curva.')
        return reply(bytes(item.getbuffer()),after)
    finally:link.win.CloseHandle(handle)
