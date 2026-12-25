"""Conferência sob demanda. Não abre a fan, conecta ao serviço ou muda a instalação."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as C
from ctypes import wintypes as W
import time
from slguard.windows import D,P,PTR,fn,service_state,tick_ms
from slguard.handover import start_type
from slguard.local import REGISTER
from . import native_link as link,fileiras
from struct import iter_unpack
from .artemis import find_processes

# WTS_CURRENT_SESSION, WTSSessionInfo e WTSINFOW conforme o SDK do Windows.
# Só usamos os dois campos de tempo. O cabeçalho, os nomes e os demais
# campos nunca são copiados, decodificados, exibidos ou salvos.
class _Timing(C.Structure):
    _fields_=[('_unused',D*8),('_skip',W.WCHAR*(32+17+21)),('_times',C.c_int64*3),
              ('logon',C.c_int64),('current',C.c_int64)]

def _login(before,after,logon,current,wall):
    if (not 0<=after-before<=250 or not 0<logon<=current or
            abs(current-wall)>20_000_000):return None
    age=(current-logon)//10000
    at=(before+after)//2-age
    return at if 0<at<=after else None

def login_tick():
    """Estimativa em ms desde o boot para comparar com o mesmo relógio do Núcleo."""
    api=C.WinDLL('wtsapi32.dll',use_last_error=True,winmode=0x800)
    query=fn(api,'WTSQuerySessionInformationW',W.BOOL,P,D,D,PTR(P),PTR(D))
    free=fn(api,'WTSFreeMemory',None,P)
    data=P()
    size=D()
    begin=tick_ms()
    if not query(None,0xffffffff,24,C.byref(data),C.byref(size)):return None
    try:
        if not data.value or size.value!=C.sizeof(_Timing):return None
        info=_Timing.from_address(data.value)
        return _login(begin,tick_ms(),info.logon,info.current,time.time_ns()//100+116444736000000000)
    finally:
        if data.value:free(data)

@dataclass(frozen=True,slots=True)
class Facts:
    package:bool=False
    proof:bool=False
    installed:bool=False
    alive:bool=False
    auto:bool=False
    vendor:str='desconhecido'
    curve:bool=False
    duty:int=0
    rpm:int=0
    first:int=0
    before:bool=False
    login:int|None=None
    wake:int=0
    input:bool=False
    groups:int=0
    pixels:bytes=b''
    lcd:int=0
    error:bool=False
    changed:bool=False
    relay:bool=False
    header:int=0
    reopen:int=0
    pause:str=''
    retained:bool=False
    focused:bool=False

def vendor():
    names=('LConnectServiceWatcher','LConnectService')
    states=tuple((service_state(k),start_type(k)) for k in names)
    if any(v=='ativo' for v,_ in states) or find_processes(('L-Connect 3.exe',)):return 'ativo'
    if all(v==('ausente','ausente') for v in states):return 'ausente'
    if all(v in (('ausente','ausente'),('parado','desativado')) for v in states):return 'desativado'
    return 'desconhecido'

def scene_for(a,o,r,frame):
    if (not o.enabled or r.paused or r.retained or not r.scenes or
            len(r.pixels)!=120 or not o.state.pixels or o.state.count!=r.scenes or
            r.pixels!=bytes(c for color in o.state.pixels for c in color)):
        return False
    current=(0,frame.pid,a.pref.tune,o.profile())
    return any(key==current and pixels==r.pixels and before<r.scenes
               for key,pixels,before in o.input_proofs)

def sample(control):
    a=control.app
    if REGISTER.exists() or a.daily.catalog.preparing_swap:return Facts(changed=True)
    try:
        package=bool(link.verified())
        proof=package and link.proven()
    except (OSError,ValueError,RuntimeError):package=proof=False
    try:
        pid=link.service()
        auto=bool(pid and start_type(link.SERVICE)=='automático')
        company=vendor()
        fx=dict(package=package,proof=proof,installed=pid is not None,alive=bool(pid),
                auto=auto,vendor=company,groups=a.pref.tune.direct_groups)
        o=control.driver if control.connected else None
        if not (o and pid and o is a.out and o.verb=='servico' and o.session_pid==pid
                and o.busy() and not o.ending and not o.stop_event.is_set()):
            return Facts(**fx)
        try:login=login_tick()
        except (OSError,ValueError,AttributeError):login=None
        f=a.src.status()[0] if a.src.index==0 else None
        s=a.lcd
        if link.service()!=pid or o.session_pid!=pid or REGISTER.exists():
            return Facts(error=True)
        r=o.latest
        if not (r and r.mode==0 and r.ready and 0<r.first_curve<=r.when and
                abs((r.pct*255+50)//100-r.pwm)<=14 and o.screen_ready() and
                not a.exit_after and not a.daily.catalog.preparing_swap):
            return Facts(**fx)
        lcd=(s is o.screen and s.motor is o and s.active() and o.screen_started and
             not s.simulation and not s.stop_event.is_set() and s.sent>0 and s.replies>0 and
              s.last_reply>0 and 0<=time.monotonic()-s.last_reply<=2.6)
        art=bool(f and f.pid>0 and 0<=f.age<500 and len(f.data)==120)
        out=art and scene_for(a,o,r,f)
        keep=False
        if art and o.enabled and r.retained and getattr(r,'still',False) and not r.paused and len(r.pixels)==120:
            # Ao retomar uma cor fixa, conferir os 120 bytes já calibrados.
            # Uma coincidência não substitui o recibo de um novo envio.
            from .rgbstream import mapped
            keep=mapped(f.data,a.pref.tune)==r.pixels
        pixels=b''
        if out:
            spatial=fileiras.cabinet(tuple(iter_unpack('BBB',r.pixels)),fileiras.order(a.pref.tune))
            pixels=bytes(c for color in spatial for c in color)
        return Facts(**fx,curve=True,duty=r.pct,rpm=r.rpm,first=r.first_curve,before=r.before_studio,
                     login=login,wake=r.wake,input=art,pixels=pixels,lcd=s.replies if lcd else 0,retained=keep,
                     relay=getattr(r,'relay',False),header=getattr(r,'header',0),
                     focused=getattr(r,'focused',False),
                     reopen=getattr(getattr(o,'transfers',None),'openings',0),
                     pause=getattr(getattr(o,'transfers',None),'reason',''))
    except (OSError,RuntimeError,ValueError,TypeError):
        return Facts(error=True)

@dataclass(frozen=True,slots=True)
class Item:
    name:str
    status:str
    detail:str
    ok:bool=False

def assess(f):
    demo=f.error or f.changed
    original=f.vendor=='ativo'
    sole=f.vendor in ('ausente','desativado')
    installed=f.installed and f.alive and f.auto
    before=f.curve and f.before and f.login is not None and 0<f.first<f.login-2000
    led=f.curve and f.input and f.groups==40 and len(f.pixels)==120
    different=led and f.pixels[:60]!=f.pixels[60:]
    if different:
        pairs=tuple(f.pixels[n:n+3]!=f.pixels[n+60:n+63] for n in range(0,60,3))
        comparison=f'Pares diferentes no envio  ·  {sum(pairs[:12])}/12 internos e {sum(pairs[12:])}/8 externos.'
    rows=(
        Item('Teste térmico','Aprovado' if f.proof else 'Pendente',
             'Proteção ativa com leitura dedicada da CPU.' if f.curve and f.proof and f.focused else
             'Proteção ativa com leitura geral da CPU.' if f.curve and f.proof and (link.EDITION3 or link.EDITION4 or link.EDITION5 or link.EDITION6 or link.EDITION7 or link.EDITION8 or link.EDITION9 or link.EDITION10 or link.EDITION11 or link.EDITION12 or link.EDITION13 or link.USE14) else
             'Prova válida para esta versão e este receptor.' if f.proof else
             'Teste o máximo, a redução e o retorno a 100%.' if f.package else 'Confira os arquivos do Núcleo.',f.proof),
        Item('Partida do serviço','Automática' if installed else 'Pendente',
             'O serviço está em execução e inicia com o Windows.' if installed else
             'Verifique o serviço instalado em Gerir Núcleo.' if f.installed else
             'A instalação fica disponível após o teste térmico.',installed),
        Item('L-Connect',{'ativo':'Em uso','ausente':'Ausente','desativado':'Parado'}.get(f.vendor,'Conferir'),
             'Os serviços originais estão ausentes.' if f.vendor=='ausente' else
             'Serviços originais desativados. Aplicativo fechado.' if sole else
             'O aplicativo ou um serviço original continua ativo.' if original else
             'Confira os serviços originais e a abertura no login.',sole),
        Item('CPU_FAN via dongle' if f.relay else 'Curva da CPU','Em uso' if f.curve else 'Sem leitura',
             f'Dongle {round(f.header*100/255)}%  ·  pedido {f.duty}%  ·  {f.rpm} RPM.' if f.curve and f.relay else
             f'Comando de {f.duty}% e retorno de {f.rpm} RPM.' if f.curve else
             'Sem confirmação recente pelo serviço do Núcleo.',f.curve),
        Item('Antes do login','Indício' if before else 'Pendente',
             'O horário da curva antecede o login desta sessão.' if before else
             'Curva anterior ao Lumen. Login sem comprovação.' if f.before else
             'Confira após iniciar o Windows com o Núcleo ativo.',before),
        Item('Após suspensão','Confirmada' if f.wake==2 else 'Pendente',
             'O serviço voltou a seguir o CPU_FAN.' if f.wake==2 and f.relay else
             'O serviço voltou a confirmar a curva da CPU.' if f.wake==2 else
             'Reconhecendo a SL depois da suspensão.' if f.wake==1 else
             'Aguarde uma retomada normal do Windows.',f.curve and f.wake==2),
        Item('40 LEDs','Lados distintos' if different else 'Cena recebida' if led else
             'Cena mantida' if f.retained and f.groups==40 else 'Pendente',
             comparison if different else
             'Cores iguais nesta cena. A separação segue em aberto.' if led else
             'Combina com a seleção atual, sem novo envio ao rádio.' if f.retained and f.groups==40 else
             'Selecione 40 LEDs para conferir os pontos individuais.' if f.curve and f.groups!=40 else
             'Aguarde uma cena do Artemis com o Núcleo conectado.',different),
        Item('LCD direto','Resposta' if f.lcd else 'Pendente',
             (f'{f.lcd} respostas  ·  última pausa em {f.pause.lower()}.' if f.lcd and f.reopen>1 and f.pause else
             ('Uma resposta USB nesta reprodução.' if f.lcd==1 else f'{f.lcd} respostas USB na reprodução atual.') if f.lcd else
             'Aguarde o envio pelo USB próprio da tela.'),f.curve and bool(f.lcd)))
    if demo:
        message=('Use Verificar 4+2 em Proteção para acompanhar a troca.' if f.changed else
                 'O estado da instalação mudou ou ficou indisponível. Confira a refrigeração.')
        return (),message
    if f.installed and not f.alive:next_step='O Núcleo está parado. Confira a refrigeração da CPU e abra Gerir Núcleo.'
    elif f.alive and not sole:next_step='Confira os serviços e o rádio. Evite dois controladores ativos ao mesmo tempo.'
    elif f.alive and (not installed or not f.curve):next_step='Confirme a refrigeração e a conexão do Lumen em Gerir Núcleo.'
    elif not f.installed and sole:next_step='Confira o giro. Para iniciar sem L-Connect, use Lumen · Conexões → Configurar a SL.'
    elif not f.package:next_step='Confira a instalação do Lumen. O pacote do Núcleo está indisponível.'
    elif not f.proof and f.installed:next_step='Versão ou vínculo sem prova válida. Confira o Núcleo instalado antes de continuar.'
    elif not f.proof:next_step='Para a primeira ativação use Configurar a SL em Conexões. Para migrar do L-Connect, use Testar e restaurar.'
    elif not f.installed:next_step='A curva passou no teste. Ativar no Windows faz a transferência assistida.'
    elif not (before and f.wake==2):next_step='Conserve a opção de retorno ao L-Connect até conferir a partida e a retomada.'
    elif not different or not f.lcd:next_step='Conserve a opção de retorno até confirmar uma cena com lados diferentes e o LCD.'
    else:next_step='Sinais presentes. Confira a posição das luzes, a fluidez e a imagem no visor.'
    return rows,next_step

def trial_summary(raw):
    """Histórico para consulta. A prova de autorização continua só no Núcleo."""
    from datetime import datetime
    def number(x,low=0,high=2**31-1):
        if type(x)!=int or not low<=x<=high:raise ValueError()
        return x
    def array(xs,limits):
        if type(xs)!=list or len(xs)!=len(limits):raise ValueError()
        return tuple(number(x,0,k) for k,x in zip(limits,xs))
    if raw['operacao']!='testar' or raw['versao_nucleo']!=link.DIGEST:raise ValueError()
    at=datetime.strptime(raw['inicio_local'],'%Y-%m-%dT%H:%M:%S%z')
    result=raw['resultado']
    if result is not None:number(result,0,2**32-1)
    why=number(raw['codigo_motivo'],0,len(link.ISSUE)-1)
    if why and result==1:raise ValueError()
    n=number(raw['amostras_motor'])
    peak=raw['cpu_maxima']
    if peak is not None and (type(peak) not in (int,float) or not 0<peak<=115):raise ValueError()
    pct=raw['menor_comando_pct']
    relay=raw.get('via_cpu_fan') is True
    if pct is not None:number(pct,40 if relay else 60,100)
    temp=(f'Pico de {peak:.1f} °C'.replace('.',',') if peak else 'Sem leitura')
    temp+=f'  ·  menor pedido de {pct}%' if pct else ''
    led=raw['ultima_cena_artemis']
    left=right='Sem nova cena do Artemis confirmada.'
    diff='Aguardando uma cena reconhecida do Artemis.'
    scene='Nenhum envio do Artemis associado ao retorno.'
    grouped='Sem registro'
    if led is not None:
        count=number(led['cena'],1,number(raw['cenas_confirmadas']))
        level=number(led['grupos'])
        if level not in (4,8,16,40):raise ValueError()
        grouped='40 LEDs' if level==40 else f'{level} grupos'
        delay=number(led['tempo_ms'])
        scene=f'Cena {count}  ·  retorno em {delay} ms  ·  último quadro'
        li,le,ri,re=array(led['com_cor'],(12,8,12,8))
        pi,pe=array(led['pares_diferentes'],(12,8))
        if not (abs(li-ri)<=pi<=li+ri and abs(le-re)<=pe<=le+re):raise ValueError()
        left=f'{li}/12 internos e {le}/8 externos com cor.'
        right=f'{ri}/12 internos e {re}/8 externos com cor.'
        diff=f'{pi}/12 internos e {pe}/8 externos com cores distintas.'
    frames=number(raw['quadros_usb'])
    seen=number(raw['respostas_usb'])
    missed=number(raw['falhas_usb'])
    screen=(f'Quadros {frames}  ·  respostas {seen}  ·  sem resposta {missed}' if raw.get('somente_quadros_usb') is True else
            f'{frames} quadros  ·  {seen} respostas USB incluindo início  ·  {missed} ausentes')
    ok=result==1
    rows=(
        Item('Teste térmico','Concluído' if ok else 'Incompleto',
             ('CPU_FAN via dongle e retorno a 100% confirmados.' if relay else 'A curva e a volta a 100% passaram no teste.') if ok else
             link.ISSUE[why] or 'Confira o resultado do teste abaixo.',ok),
        Item('CPU',f'{n} amostras' if n else 'Sem dados',temp,bool(peak)),
        Item('L-Connect','Restaurado' if result in (1,2) else 'Conferir',
             'O ensaio terminou com os serviços originais ativos.' if result in (1,2) else
             'Verifique o controlador e a refrigeração da CPU.',result in (1,2)),
        Item('Artemis',grouped,scene,bool(led)),
        Item('Esquerda',f'{li+le}/20' if led else 'Sem registro',left,bool(led)),
        Item('Direita',f'{ri+re}/20' if led else 'Sem registro',right,bool(led)),
        Item('Pares diferentes',f'{pi+pe}/20' if led else 'Sem registro',diff,bool(led)),
        Item('LCD direto','Resposta' if seen else 'Sem retorno',screen,bool(seen)))
    footer=('Consulte o estado atual para conferir a aprovação desta montagem.' if ok else
            link.RESULT.get(result,'Encerramento sem confirmação. Confira a refrigeração da CPU.'))
    return at.strftime('%d/%m/%Y    ·    %H:%M:%S'),rows,footer

def upgrade_summary(raw):
    """Registro de uma atualização concluída. Nunca é usado para autorizar ações."""
    from datetime import datetime
    def bounded(x,lo,hi,*,integer=False):
        if type(x) not in ((int,) if integer else (int,float)) or not lo<=x<=hi:
            raise ValueError()
        return x
    def count(k):return bounded(raw[k],0,4096,integer=True)
    if (raw['edicao']!=link.UPDATE_DIGEST or raw['simulado'] is not False or
            count('resultado')!=4 or count('saida')!=4 or count('motivo') or
            not all(raw[k] is True for k in ('novo_aprovado','servico_ativo','volta_ao_maximo')) or
            raw['pausa_rgb'] is not False):
        raise ValueError()
    at=datetime.strptime(raw['inicio'],'%Y-%m-%dT%H:%M:%S%z')
    peak=bounded(raw['pico_c'],5,65)
    rpm=bounded(raw['rpm_maxima'],1600,2250,integer=True)
    matches=bounded(count('retornos_cpu_fan'),3,4096)
    saved=count('leituras_recuperadas')
    sides=count('cenas_com_lados_distintos')
    m=raw['medicao']
    duration=bounded(m['intervalo_s'],.1,10)
    def rate(k,v):
        n=bounded(m[k],0,1024,integer=True)
        measured=bounded(m[v],0,100)
        if abs(n/duration-measured)>.01:raise ValueError()
        return n,measured
    sent,tx=rate('submetidos','quadros_por_s_enviados')
    echoes,seen=rate('quadros_em_lotes_com_eco','quadros_por_s_com_eco')
    def decimal(x):return f'{x:.2f}'.replace('.',',')
    rows=(
        Item('Teste térmico','Concluído','CPU_FAN via dongle e retorno a 100% confirmados.',True),
        Item('CPU',decimal(peak)+' °C',f'Pico durante o teste  ·  {saved} leituras recuperadas.',True),
        Item('Núcleo SL','Atualizado','O serviço assumiu a curva após o ensaio.',True),
        Item('CPU_FAN',f'{matches} retornos','A resposta do receptor acompanhou a placa.',True),
        Item('Proteção',f'{rpm} RPM','Máximo confirmado após simular a leitura ausente.',True),
        Item('Envio USB',decimal(tx)+' q/s',f'{sent} quadros em {decimal(duration)} s de movimento.',tx>=30),
        Item('Lotes com eco',decimal(seen)+' q/s',f'{echoes} quadros em cenas identificadas pelo rádio.',bool(echoes)),
        Item('Cores distintas',f'{sides} cenas','Cenas reconhecidas com diferenças entre os lados.',bool(sides)))
    return (at.strftime('%d/%m/%Y    ·    %H:%M:%S'),rows,
            'O envio mede os dados entregues ao dongle. O retorno identifica o lote e não mede a fluidez visível na fan.')

def sensor_summary(raw,expected=None):
    """Evidência de transferência para uma versão específica do Núcleo."""
    if expected is None:expected=link.SENSOR_DIGEST
    from datetime import datetime
    def numeric(k,lo,hi,decimal=False):
        x=raw[k]
        if type(x) not in ((int,float) if decimal else (int,)) or not lo<=x<=hi:
            raise ValueError()
        return x
    if (raw['edicao']!=expected or raw['simulado'] is not False or
            not all(raw[k] is True for k in ('novo_aprovado','servico_ativo','leitor_dedicado','volta_ao_maximo'))):
        raise ValueError()
    for k in ('resultado','saida'):numeric(k,4,4)
    numeric('motivo',0,0)
    numeric('pid_atual',1,2**32-1)
    numeric('comparacoes',3,3)
    at=datetime.strptime(raw['inicio'],'%Y-%m-%dT%H:%M:%S%z')
    n=numeric('amostras_antes_da_troca',100,256)
    error=numeric('maior_diferenca_c',0,2.50,True)
    delay=numeric('intervalo_maximo_ms',1,900)
    peak=numeric('pico_c',5,65,True)
    rpm=numeric('rpm_maxima',1600,2400)
    ret=numeric('retornos_cpu_fan',3,4096)
    def degrees(v):return f'{v:.2f} °C'.replace('.',',')
    rows=(
        Item('Leitor da CPU','Dedicado','Temperatura do processador via sensor local.',True),
        Item('Comparação',degrees(error),'Maior diferença entre os leitores em três pares.',True),
        Item('Núcleo SL','Atualizado','O serviço assumiu o controle após a validação.',True),
        Item('Antes da troca',f'{n} amostras','O serviço anterior manteve o giro nesta etapa.',True),
        Item('Maior intervalo',f'{delay} ms','Tempo entre leituras na etapa de comparação.',True),
        Item('Pico da CPU',degrees(peak),'Maior temperatura observada no ensaio.',True),
        Item('CPU_FAN',f'{ret} retornos','O receptor confirmou o PWM com o piso de proteção.',True),
        Item('Proteção',f'{rpm} RPM','Volta a 100% com ausência de leitura simulada.',True))
    return (at.strftime('%d/%m/%Y    ·    %H:%M:%S'),rows,
            'O Núcleo confirmou o pedido pelo dongle e o retorno a 100% com ausência de leitura simulada. O supervisor mediu a temperatura real.')

def history():
    import json
    from slguard.local import STATE
    records=[(STATE/'nucleo-testar.json',trial_summary)]
    if link.EDITION13 and link.DIGEST==link.CONTINUITY_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio13-real.json',
                          lambda raw:sensor_summary(raw,link.CONTINUITY_DIGEST)))
    elif link.EDITION12 and link.DIGEST==link.STABLE_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio12-real.json',
                          lambda raw:sensor_summary(raw,link.STABLE_DIGEST)))
    elif link.EDITION11 and link.DIGEST==link.EDITOR_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-curva11-real.json',
                          lambda raw:sensor_summary(raw,link.EDITOR_DIGEST)))
    elif link.EDITION10 and link.DIGEST==link.CURVE_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-curva10-real.json',
                          lambda raw:sensor_summary(raw,link.CURVE_DIGEST)))
    elif link.EDITION9 and link.DIGEST==link.RADIO9_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio9-real.json',
                          lambda raw:sensor_summary(raw,link.RADIO9_DIGEST)))
    elif link.EDITION8 and link.DIGEST==link.RADIO8_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio8-real.json',
                          lambda raw:sensor_summary(raw,link.RADIO8_DIGEST)))
    elif link.EDITION7 and link.DIGEST==link.RADIO7_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio7-real.json',
                          lambda raw:sensor_summary(raw,link.RADIO7_DIGEST)))
    elif link.EDITION6 and link.DIGEST==link.RADIO_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-radio-real.json',
                          lambda raw:sensor_summary(raw,link.RADIO_DIGEST)))
    elif link.EDITION5 and link.DIGEST==link.ECHO_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-eco-real.json',
                          lambda raw:sensor_summary(raw,link.ECHO_DIGEST)))
    elif link.EDITION4 and link.DIGEST==link.MOTION_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-cadencia-real.json',
                          lambda raw:sensor_summary(raw,link.MOTION_DIGEST)))
    elif link.EDITION3 and link.DIGEST==link.SENSOR_DIGEST:
        records.insert(0,(STATE.parent/'SLStudio'/'ensaio-sensor-real.json',sensor_summary))
    elif link.EDITION2:
        records.append((STATE.parent/'SLStudio'/'ensaio-fluxo-real.json',upgrade_summary))
    for path,decode in records:
        try:
            with path.open('rb') as f:
                data=f.read(16385)
            if len(data)<=16384:return decode(json.loads(data))
        except (ValueError,TypeError,KeyError,IndexError,OSError,OverflowError,RecursionError):continue
    return None


def show(control,parent):
    from . import ui_local as tk
    from .app import BG,CARD,PANE,TEXT,SOFT,GREEN,WARM,BAD
    a=control.app
    w=tk.Toplevel(parent)
    w.withdraw()
    w.configure(bg=BG)
    w.title('Lumen    •    Progresso da migração')
    w.transient(parent)
    w.resizable(False,False)
    width,height=a.q(748),a.q(622)
    x=parent.winfo_rootx()+(parent.winfo_width()-width)//2
    y=parent.winfo_rooty()+(parent.winfo_height()-height)//2
    w.geometry(f'{width}x{height}+{max(0,x)}+{max(0,y)}')
    a.txt(w,'NÚCLEO SL     /     CABO DE DOIS FIOS',24,14,372,20,12,GREEN,True)
    stamp=a.txt(w,'',412,14,312,21,13,SOFT,False,'e')
    title=a.txt(w,'Progresso da migração',24,37,692,38,25,TEXT,True)
    caption=a.txt(w,'Veja o que já funciona sem o L-Connect. Esta consulta não envia comandos à fan.',
          24,76,697,23,14,SOFT)
    panel=a.box(w,24,112,700,336,CARD)
    step=a.txt(w,'',24,459,697,50,15,TEXT,True,'w',True)
    a.txt(w,'O retorno do rádio identifica a cena. Só olhando a fan dá para confirmar a posição das luzes, a fluidez do movimento e a imagem do LCD.',
          24,511,693,44,14,SOFT,False,'w',True)
    def refresh(past=False):
        if past:
            value=history()
            if value is None:return refresh()
            at,rows,note=value
            title.configure(text='Último teste registrado')
            caption.configure(text='Registro do teste de dois fios. O estado atual aparece em uma consulta separada.')
            stamp.configure(text=at)
            history_button.configure(text='Estado atual',command=refresh)
            alert=not rows[2].ok
        else:
            title.configure(text='Progresso da migração')
            caption.configure(text='Veja o que já funciona sem o L-Connect. Esta consulta não envia comandos à fan.')
            facts=sample(control)
            rows,note=assess(facts)
            stamp.configure(text='Leitura local    ·    '+time.strftime('%H:%M:%S'))
            history_button.configure(text='Último teste',command=lambda:refresh(True),
                                     state='normal' if history() else 'disabled')
            alert=facts.error or (facts.installed and not facts.alive) or (
                not facts.installed and facts.vendor in ('ausente','desativado'))
        for child in panel.winfo_children():child.destroy()
        if not rows:
            a.txt(panel,'Troca de receptor' if facts.changed else 'Leitura indisponível',
                  25,116,650,40,20,WARM if facts.changed else BAD,True,'center')
            a.txt(panel,'A conferência de dois fios foi suspensa.',25,160,650,34,15,SOFT,False,'center')
        for i,row in enumerate(rows):
            bar=a.box(panel,0,42*i,700,42,PANE if i%2 else CARD)
            a.txt(bar,row.name,14,0,151,42,14,TEXT,True)
            color=GREEN if row.ok else WARM
            a.txt(bar,row.status,166,0,124,42,14,color,True)
            a.txt(bar,row.detail,295,0,396,42,14,SOFT,False,'w',True)
        step.configure(text=note,fg=BAD if alert else TEXT)
    def close(*_):
        w.destroy()
        if parent.winfo_exists():
            parent.grab_set()
            parent.focus_set()
    a.btn(w,'Fechar',close,24,565,123,40)
    a.btn(w,'Abrir guia',lambda:a.open_doc('NucleoSL/Guia.html'),157,565,140,40)
    history_button=a.btn(w,'Último teste',lambda:refresh(True),355,565,180,40)
    a.btn(w,'Atualizar',refresh,546,565,178,40,primary=True)
    w.bind('<Escape>',close)
    w.protocol('WM_DELETE_WINDOW',close)
    refresh()
    w.deiconify()
    w.grab_set()
    return w
