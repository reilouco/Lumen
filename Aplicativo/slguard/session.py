"""Sessões finitas. Esta camada não altera o modo de inicialização de nenhum serviço."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import threading
import time

from .local import (STATE, RESULT, REGISTER, live_lc, observe, public, validate_live,
                    get_binding, atomic, save_trace, fan_xpert, WORK)
from .broker import Broker
from .engine import Controller, Temperature
from .windows import (tick, ExclusiveRadio, service_state, other_controllers, ensure_free,
                      radio_inventory, present_devices)
from .protocol import Unsafe, require
from .policy import valid, curve
from .evidence import audit,load_trace,original_trace

NAMES=('LConnectService','LConnectServiceWatcher')


class PanelPulse:
    """Só a fila gráfica renova o pulso. A thread do rádio observa sem bloquear."""
    def __init__(self):
        self.mark()

    def mark(self):
        self.last=tick()

    def recent(self):
        return 0 <= tick()-self.last <= 2.0


def stamp():
    return datetime.now().isoformat(timespec='seconds')


def bring_back(b, previous, emit):
    deadline=tick()+30
    ok=0
    last=None
    problem='O serviço ainda não voltou.'
    fan=None
    while tick()<deadline:
        time.sleep(.65)
        try:
            if not all(service_state(n)=='ativo' for n in NAMES):
                continue
            fan=fan or live_lc()
            row=observe(fan)
            require(row['binding']==b and row['mb'] is False and fan.curve==previous and
                    valid(row['rpm'],650,2300) and valid(row['celsius'],5,79.99),
                    'O perfil ou as leituras ainda não voltaram.')
            last=public(row)
            emit(dict(kind='volta',**last))
            ok+=1
            if ok>=3:
                return last
        except Exception as e:
            problem=str(e)[:230]
            fan=None
            ok=0
    raise Unsafe('Retorno não confirmado. Confira a refrigeração agora. '+problem)


def preflight(binding):
    require(tuple(map(len,radio_inventory()))==(1,1),
            'O par de interfaces WinUSB V1 não está disponível.')
    require(all(service_state(n)=='ativo' for n in NAMES), 'O L-Connect precisa estar ativo no início.')
    require(not other_controllers()-{'L-Connect-Service.exe','L-Connect-Service-Watcher.exe'},
            'Feche outros programas de controle de rotação.')
    require(not REGISTER.exists(),'A troca de receptor foi registrada. Não usar o perfil antigo.')
    f=live_lc()
    require(f.curve and len(f.curve)>=3,'Curva original indisponível.')
    samples=[]
    for i in range(3):
        if i:time.sleep(.45)
        row=observe(f)
        validate_live(row,binding)
        samples.append(public(row))
    return f, samples


def approval_id(b):
    return hashlib.sha256(b.fan+b.master+bytes([b.channel,b.slot])).hexdigest()


def last_evidence(b):
    try:
        x=json.loads(RESULT.read_text(encoding='utf-8'))
        if (x['id']!=approval_id(b) or x['restored'] is not True or x.get('protocol')!=1
                or x.get('alert') or x.get('details')!='Fim da janela'
                or x.get('direct_count',0)<3 or x.get('peak',0)<1700):
            return None
        rows=load_trace(STATE/'sessoes',x)
        ev=audit(rows, x['mode'])
        if x['count']!=ev.count or x['peak']!=ev.rpm_peak or not ev.ok:
            return None
        if 'supervisor' in x:
            if x['supervisor'] is not True or x.get('confirmed') is not True:return None
        elif not original_trace(WORK/'metrics'/'prova-sl-193416.jsonl',x,rows):
            return None
        return ev
    except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return None


def proven(b):
    verified=last_evidence(b)
    return bool(verified and verified.mode=='prova' and not REGISTER.exists())


def check_owner(b):
    # lstat também bloqueia um registro incompleto ou um link quebrado.
    # Erros de acesso diferentes de arquivo ausente devem cancelar a operação.
    try:
        REGISTER.lstat()
    except FileNotFoundError:
        pass
    else:
        raise Unsafe('Troca de receptor registrada. Acesso ao cabo antigo bloqueado.')
    require(get_binding()==b,'Vínculo da SL alterado. Confira a refrigeração.')
    ensure_free()


def finishing_service(elapsed):
    """O SCM pode acusar Stopped antes da última liberação do WinUSB."""
    busy={name.casefold() for name in other_controllers()}
    if not busy:return False
    known={'l-connect-service.exe','l-connect-service-watcher.exe'}
    require(busy<=known,'Outro controlador de ventoinhas está em execução.')
    require(all(service_state(n)=='parado' for n in NAMES),
            'O serviço voltou antes de liberar o rádio. Controle independente cancelado.')
    require(0<=elapsed<1.,'O processo do L-Connect não liberou o USB a tempo.')
    return True


def session(mode,emit,stop,*,pulse=None,lighting=None):
    # Somente a sessão explícita do Studio pode compartilhar uma janela ociosa.
    # 'luz' compartilha somente o ensaio limitado do supervisor e nunca altera a
    # evidência anterior da curva. O comando de rotação fica travado em 100%.
    visual=mode=='luz'
    # O ensaio integrado usa a mesma curva real da sessão manual. O supervisor
    # elevado impõe sozinho a janela de 38 s e o corte de 65 °C do perfil.
    short=getattr(lighting,'brief',False) is True
    require(not short or mode=='curva','O ensaio integrado exige retorno ao L-Connect.')
    require((lighting is None and not visual) or
            (mode in ('curva','livre','luz') and lighting is not None and pulse is not None),
            'Essa sessão não admite saída de iluminação.')
    require(mode in ('ensaio','prova','perfil','curva','livre','sensor','luz'),'Sessão inválida.')
    trial=mode in ('ensaio','prova','luz')
    full=mode in ('ensaio','luz')
    proof=mode=='prova'
    profile=mode=='perfil'
    timed=mode in ('ensaio','prova','perfil','curva','luz')
    b=get_binding() if mode!='sensor' else None
    if mode in ('curva','livre','perfil','luz'):
        require(proven(b),'Verifique primeiro o ensaio de 100% com o cabo original.')
    if mode=='livre':
        ensure_free()
    baseline=[]
    old=None
    if timed:
        old,baseline=preflight(b)
        emit(dict(kind='antes',**baseline[-1]))
    elif mode=='livre':
        require(not REGISTER.exists(),'O perfil da placa está selecionado.')
    records=[]
    total_samples=0
    error=None
    granted=False
    returned=False
    restored=None
    result={}
    peak=0
    max_confirmed=0
    up=down=emergency=0
    longest_gap=0
    alert=None
    engine=radio=None
    t0=None
    active_since=None
    outcome='Sem sessão'
    finish=None
    tick_prev=None
    fault_replies=0
    prior_fault=False
    try:
        with Broker() as link:
            engine=radio=None
            try:
                emit(dict(kind='autorizacao'))
                link.launch('ensaio' if visual else 'perfil' if short else mode)
                event=link.receive(6.)
                if event.get('state') in ('fim','alerta'):
                    raise Unsafe(event.get('failure') or 'Falha ao iniciar o leitor.')
                require(event.get('state')=='pronto','Canal de proteção inesperado.')
                s=Temperature.from_json(event['sample'],tick())
                if timed or mode=='livre':
                    started=s.stamp
                    n=1
                    while s.stamp-started<5.2 or n<10:
                        require(not stop.is_set(), 'Verificação de repouso interrompida.')
                        event=link.receive(1.3)
                        require(event.get('state')=='pronto',event.get('failure') or 'Falha no sensor.')
                        new=Temperature.from_json(event['sample'],tick(),s)
                        require(new.stamp-s.stamp<=1.,'Leitura de partida lenta demais.')
                        s=new
                        n+=1
                        emit(dict(kind='preparo',celsius=round(s.degrees,2),amostras=n))
                        require(not pulse or pulse.recent(),'Painel sem resposta antes da sessão.')
                if timed:
                    row=observe(old)
                    validate_live(row,b)
                    if proof:
                        require(row['pwm']<=190 and row['rpm']<=1550, 'Aguarde a rotação em repouso.')
                    if profile:
                        require(80<=row['pwm']<=150 and row['rpm']<=1300,'O perfil precisa de repouso abaixo de 59% de PWM.')
                    require(abs(row['celsius']-s.degrees)<9 and tick()-s.stamp<1.4,
                            'As leituras de partida não conferem.')
                require(not stop.is_set(),'Sessão cancelada.')
                require(not pulse or pulse.recent(),'Painel sem resposta antes da sessão.')
                if mode!='sensor':
                    require(not REGISTER.exists(),'A instalação do receptor mudou durante o preparo.')
                if mode=='livre':
                    ensure_free()
                if trial and not visual:
                    atomic(RESULT,dict(confirmed=False,started=stamp()))
                t0=tick()
                link.send('G')
                granted=True
                emit(dict(kind='iniciando'))
                synthetic_panel=PanelPulse() if profile else None
                tmp=None
                while not stop.is_set():
                    event=link.receive(1.65 if active_since is not None else 11.5)
                    state=event['state']
                    if state=='alerta':
                        alert=event.get('failure')
                        raise Unsafe(alert or 'Alerta do supervisor.')
                    if state=='fim':
                        returned=event.get('restored') is True
                        finish=event
                        raise Unsafe(event.get('failure') or 'O supervisor encerrou a sessão.')
                    if state=='pronto':continue
                    missing=(state=='emergencia' and mode in ('curva','livre') and engine is not None
                             and (engine.active or engine.silence is not None))
                    require(state=='ativo' or missing, 'Estado de proteção desconhecido.')
                    now=tick()
                    if active_since is None:
                        active_since=now
                    elapsed=now-active_since
                    last=tmp
                    tmp=None if missing else Temperature.from_json(event['sample'],now,tmp)
                    gap=round(1000*(tmp.stamp-last.stamp)) if last and tmp else 0
                    longest_gap=max(longest_gap,gap)
                    if mode=='sensor':
                        require(not pulse or pulse.recent(),'A janela parou de responder. Leitor encerrado.')
                        link.send('K')
                        total_samples+=1
                        emit(dict(kind='sensor',celsius=round(tmp.degrees,2),seconds=elapsed,
                                  samples=total_samples,longest=longest_gap))
                        continue
                    if trial and elapsed>=(17.8 if proof else 9.6):break
                    if short:
                        require(tmp is not None and tmp.degrees<min(65,tmp.trip),'Sessão curta encerrada pela proteção térmica.')
                        if elapsed>=29.:break
                        if elapsed>=26.5:lighting.closing=True
                    if profile:
                        if elapsed>=33.5:break
                        require(tmp.degrees<min(65,tmp.trip),'Ensaio da curva encerrado pelo limite térmico.')
                        if elapsed<25.:synthetic_panel.mark()
                    if radio is None:
                        if mode=='curva' and getattr(lighting,'own',False) is True and finishing_service(elapsed):
                            # Esperar somente pelo próximo evento do sensor. Sem
                            # portas abertas, sem K fictício e sem ignorar outro dono.
                            require(tmp is not None and tmp.degrees<min(57,tmp.trip-2) and pulse.recent(),
                                    'Partida cancelada enquanto o USB estava ocupado.')
                            continue
                        radio=ExclusiveRadio(b,full_only=full)
                        radio.__enter__()
                        engine=Controller(radio,full_only=full,proof=proof,
                                          recover=mode in ('curva','livre'),owner_check=lambda:check_owner(b),
                                          recontact=mode=='livre',cancelled=stop.is_set)
                    engine.verify_owner()
                    real_panel=pulse is None or pulse.recent()
                    # O botão Parar pode ter chegado durante a espera do sensor.
                    # Saia pelo pedido final de 100%, sem reduzir mais um ciclo ou
                    # classificar a parada voluntária como uma falha da janela.
                    if mode in ('curva','livre') and stop.is_set():break
                    if profile:
                        require(real_panel,'Painel indisponível durante o ensaio normal.')
                        require(tick()-active_since<34.,'Fim da janela do ensaio.')
                    panel_ok=real_panel and (not profile or synthetic_panel.recent())
                    r,d=engine.read_step(tmp,tick,panel_ok=panel_ok)
                    if r is None:
                        require(mode=='livre' and engine.silence is not None and not engine.active,
                                'Retorno ausente fora da janela de confirmação da SL.')
                        prior_fault=False
                        fault_replies=0
                        link.send('K')
                        # As lacunas também entram no histórico, sem fabricar
                        # leituras, pedidos de PWM ou confirmações de rotação.
                        now=tick()
                        wait=dict(segundos=round(now-active_since,3),tctl=round(tmp.degrees,3) if tmp else None,
                                  rpm=None,pwm_lido=None,pedido=None,novo_dado_ms=None,
                                  cpu_idade_ms=round((now-tmp.stamp)*1000) if tmp else None,intervalo_cpu_ms=gap,
                                  estado='Sem confirmação da SL',protecao=True,novo_retorno=False,
                                  maximo_conferido=False)
                        records.append(wait)
                        total_samples+=1
                        if len(records)>7200:del records[:1200]
                        emit(dict(kind='sem_radio',**wait))
                        continue
                    if profile:
                        if d.write is None:
                            require(80<=r.pwm<=150 and 900<=r.rpm<=1300,'Rotação de partida fora da faixa do ensaio.')
                        require((not d.fault and panel_ok) or (not panel_ok and d.fault and
                                d.reason=='Painel sem resposta' and d.write==100),d.reason)
                    now=tick()
                    link.send('K')
                    changed=tick_prev!=r.tick
                    if changed:
                        if d.write==100 and r.rpm>=1600 and r.pwm>=250:
                            max_confirmed+=1
                        tick_prev=r.tick
                    peak=max(peak,r.rpm)
                    line=dict(segundos=round(now-active_since,3),tctl=round(tmp.degrees,3) if tmp else None,
                              rpm=r.rpm,pwm_lido=r.pwm,pedido=d.write,
                              novo_dado_ms=round((now-engine.last_change)*1000),
                              cpu_idade_ms=round((now-tmp.stamp)*1000) if tmp else None,intervalo_cpu_ms=gap,
                              estado=d.reason,protecao=d.fault)
                    if mode in ('curva','livre'):
                        # O retorno é recebido ANTES do pedido atual. Só uma amostra
                        # posterior e distinta pode confirmar uma ordem de proteção.
                        if engine.reacquired or not d.fault or not prior_fault:fault_replies=0
                        elif changed:
                            fault_replies=(fault_replies+1 if r.pwm==255 and r.rpm>=1600 else 0)
                        line.update(novo_retorno=changed,maximo_conferido=fault_replies>=3)
                        prior_fault=d.fault and d.write==100
                    records.append(line)
                    total_samples+=1
                    if not trial and len(records)>7200:del records[:1200]
                    outgoing=dict(kind='radio',**line)
                    if short:outgoing['encerrando']=bool(lighting.closing)
                    if engine.reacquired:outgoing['vinculo_reconfirmado']=True
                    if mode=='livre':
                        # Apenas IPC local. Não gravar identificadores no histórico de RPM.
                        outgoing['_origem']=(approval_id(b),r.tick)
                    emit(outgoing)
                    if (lighting is not None and engine.active and panel_ok and pulse.recent()
                            and tmp and d.ready and not d.fault and not stop.is_set()
                            and 0 <= tick()-tmp.stamp < .48 and 0 <= tick()-engine.last_change < .45
                            and r.rpm>=750 and abs(r.pwm-round(2.55*d.write))<=14
                            and (tmp.degrees<min(70,tmp.trip) or (r.rpm>=1600 and r.pwm>=250))):
                        # A decisão, a telemetria e o pulso K sempre têm precedência.
                        engine.verify_owner()
                        if not visual:
                            lighting.after_motor(radio,r)
                        elif elapsed<8.95 and max_confirmed>=2 and d.write==100 and r.rpm>=1600 and r.pwm>=250 and tmp.degrees<min(65,tmp.trip):
                            lighting.full_step(radio,r,elapsed)
                require(engine is None or engine.silence is None,
                        'Sessão encerrada sem reconfirmar a SL. Confira a refrigeração imediatamente.')
                outcome='Interrompido pelo usuário' if stop.is_set() else 'Fim da janela'
            finally:
                try:
                    if engine is not None:
                        closing=engine.active
                        sent=engine.stop()
                        require(not closing or sent,'Falha ao pedir máximo na saída. Confira a refrigeração.')
                finally:
                    if radio is not None:radio.close()
                    if short or (lighting is not None and mode in ('curva','livre')):
                        # Pedir ao painel a liberação do USB do LCD antes da
                        # devolução dos serviços, sem nunca esperar pelo visor.
                        try:emit(dict(kind='liberar_tela'))
                        except Exception:pass
                    if visual:
                        # Apenas sinaliza a thread do LCD. Nunca aguarda a tela para devolver os serviços.
                        try:lighting.end()
                        except Exception:pass
                    if granted and finish is None:
                        try:
                            link.send('D')
                            until=tick()+22.
                            while tick()<until:
                                packet=link.receive(max(.15,until-tick()))
                                if packet.get('state')=='alerta':
                                    alert=packet.get('failure')
                                if packet.get('state')=='fim':
                                    returned=packet.get('restored') is True
                                    finish=packet
                                    break
                        except (OSError,Unsafe):
                            pass
                    if granted:emit(dict(kind='devolvendo',returned=returned))
    except BaseException as e:
        error=e
    finally:
        if timed and granted:
            try:restored=bring_back(b,old.curve,emit)
            except Exception as e:error=e
        # O supervisor pode já ter retomado os serviços ao chegarmos ao
        # último pedido. Conservar a causa primária em caso de conflito.
        supervisor_error=alert or (finish or {}).get('failure')
        if supervisor_error:
            details=str(error) if error else ''
            error=Unsafe(str(supervisor_error)+(' • '+details if details and supervisor_error not in details else ''))
        if granted and not returned and not restored and error is None:
            error=Unsafe('O supervisor não confirmou o encerramento.')
        path=save_trace(mode,records)
        ev=None
        if (trial or profile) and not error and not stop.is_set():
            try:
                ev=audit(records,'ensaio' if visual else mode)
                up,down,emergency=ev.high,ev.reduced,ev.emergency
            except (Unsafe,TypeError,ValueError,KeyError) as exc:
                error=exc
        result=dict(protocol=1,kind='resultado',mode=mode,when=stamp(),id=approval_id(b) if b else None,
                    count=total_samples,saved_count=len(records),direct_count=max_confirmed,peak=peak,
                    high=up,reduced=down,emergency=emergency,max_gap_cpu_ms=longest_gap,alert=alert,
                    supervisor=returned,
                    restored=bool(restored) if timed else None,
                    confirmed=bool(not error and (trial or profile) and ev and ev.ok and not stop.is_set()
                                   and restored and returned),
                    details=str(error) if error else outcome,
                    file=path.name if path else None)
        if trial and not visual and granted:atomic(RESULT,result)
        if profile and granted:atomic(STATE/'perfil.json',result)
        if granted and mode in ('curva','livre') and error and records:
            atomic(RESULT,dict(confirmed=False,reason='Nova validação necessária após falha do rádio.'))
        if getattr(lighting,'own',False) is True:
            try:atomic(STATE/'controle-studio.json',{k:v for k,v in result.items() if k!='id'})
            except OSError:pass
        emit({k:v for k,v in result.items() if k!='id'})
    if error:raise error
    return result
