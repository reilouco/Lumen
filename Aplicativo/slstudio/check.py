"""Relatório sem identificadores, sem gravações e sem abrir o rádio ou o LCD."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,os,time
from .artemis import Stream
from .state import State,Preferences,ambilight_locked,ResourceReader
from . import feedback
from .routing import route as choose,cooling_alert
from .service import old,levels,predicted,actual,active_points
from .display import inventory,Pipe
from . import lcscreen
from .sync import palette
from .media import Screen,Values,face,ffmpeg
from .wire import physical,Effect
from .color import Tune,zones,SAMPLINGS
from slguard.board import read_report
from slguard import handover,telemetry
from slguard.followup import summary as after_install
from slguard.xpert import calibration,inspect as inspect_xpert
from slguard.windows import service_state,present_devices
from slguard.local import get_binding,REGISTER
from slguard.session import last_evidence,NAMES
from slguard.broker import APP,DIGEST
from .ryzen_pipe import verified as sensor_verified
from slguard.policy import curve,Guard,Route,Sample

def active_frame():
    src=Stream().start()
    try:
        until=time.monotonic()+1.65
        while time.monotonic()<until:
            f,fps,msg=src.status()
            if f and fps>0:break
            time.sleep(.045)
        return {'ativo':bool(f),'fps':round(fps,1),'LEDs':len(f.pixels) if f else 0,
                'pontos_com_cor':active_points(f.pixels) if f else None,
                'origem_preta':not any(f.data) if f else None,
                'Ambilight_bloqueado':ambilight_locked()}
    finally:src.close()

def lights():
    f=ResourceReader()
    data=f.sensors()
    status=f.last_group
    sample=None
    if data.get('pwm') is False and data.get('fg') is False:
        sample=feedback.reading(data,status)
    from .motion import Animation,EFFECTS
    actions=old.actions(f)
    br=levels(actions)
    effect=f.effect()
    match=status['effect_index']==effect['effect_index']
    mode=actions[0]['SLV3Mode']
    info={}
    if match and not status.get('changingEffect') and len(actions)==1 and mode in EFFECTS and mode!=3:
        try:
            a=Animation.accepted(mode,effect)
            info=dict(efeito=EFFECTS[mode].split(' · ')[0],quadros=a.length,passos_auxiliares=len(a.indexes),
                      fps_nominais_interna_externa=[round(x,2) for x in a.rates],
                      mudanças_por_segundo_programadas=[round(x,2) for x in a.changes],
                      método='Tempos e cores do arquivo, sem medição óptica ou de fps do Ambilight.')
        except (RuntimeError,ValueError,TypeError,KeyError):pass
    static=None
    if match and not status.get('changingEffect') and actions and all(a['SLV3Mode']==3 for a in actions):
        try:
            meta=old.metadata(effect)
            if meta['unique']==1:static=active_points(actual(effect))
        except (RuntimeError,ValueError,TypeError,KeyError):pass
    return {'SL_RPM':data['rpm'],'CPU_°C':data.get('cpu') if feedback.valid_temp(data.get('cpu')) else None,
            'brilho_0_a_255':br,'observação_da_curva':sample.report() if sample else None,
            'sinal_PWM':data.get('pwm'),'sinal_FG':data.get('fg'),
            'sincronizar_RPM':data.get('mb'),'sincronizar_RGB':status.get('IsSyncMbLight'),
            'efeito_coincide':match,'animação_local':info or None,
            'pontos_com_cor_no_efeito_fixo_confirmado':static,
            'cena_anterior_guardada_para_restaurar':old.PENDING.is_file() or old.LEGACY.is_file()}

def evidence():
    b=get_binding()
    ev=last_evidence(b)
    r={'arquivo_do_supervisor_confere':hashlib.sha256(APP.read_bytes()).hexdigest().upper()==DIGEST,
       'arquivo_do_leitor_ryzen_confere':sensor_verified(),
       'prova_anterior':bool(ev and ev.mode=='prova' and ev.ok),
       'cabo_4+2_registrado':REGISTER.exists(),'4+2_validado_manualmente':read_report(REGISTER).checked,
       'travamento_completo_comprovado':False}
    if r['prova_anterior']:
        r.update(pico_RPM=ev.rpm_peak,volta_ao_máximo_s=round(ev.echoed-ev.dropout,3) if ev.echoed is not None and ev.dropout is not None else None)
    if not REGISTER.exists():
        try:Effect.from_disk(b);r['cópia_estática']=True
        except Exception:r['cópia_estática']=False
    return r

def collection():
    from . import library,desktop,profiles
    c=library.Catalog()
    summary=dict(catálogo_válido=c.loaded,mídias_locais=sum(x.user for x in c.cards.values()),
                 vínculos=len(c.links),seguir_perfis=c.follow,logon=desktop.startup(),
                 minimizar_na_bandeja=c.tray,retomar_luz=c.resume_leds,retomar_visor=c.resume_lcd,
                 pausa_para_troca=c.preparing_swap)
    try:summary['perfis_disponíveis']=len(profiles.read_profiles())
    except Exception:summary['perfis_disponíveis']=None
    if lcscreen.pending():
        try:
            r=json.loads(lcscreen.RECEIPT.read_text('utf-8'))
            if r.get('version')==2:
                matching=r.get('observed')==lcscreen.read_setting()[1] and not r.get('proposed')
                summary['visor_confere_com_registro']=matching
                if matching and r.get('active'):summary['visor']=r['active'].get('panel','vídeo')
        except Exception:summary['visor_confere_com_registro']=None
    return summary

def nucleus():
    from . import native_link
    pid=native_link.service()
    try: intact=bool(native_link.verified())
    except (OSError,ValueError,RuntimeError):intact=False
    return {'pacote_íntegro':intact, 'teste_da_versão':bool(intact and native_link.proven()),
            'registrado':pid is not None, 'iniciado':bool(pid),
            'cpu_fan_via_dongle':native_link.approved_relay() if intact else None,
            'telemetria':'Use Proteção para conferir o retorno da fan. Este diagnóstico não ocupa o canal do Lumen.'}

def diagnostic():
    result={'operação':'Somente leitura. Sem envio ao hardware ou mudança de serviços.'}
    def add(key,read):
        try:result[key]=read()
        except Exception as e:result[key]={'indisponível':type(e).__name__}
    add('Artemis',active_frame)
    add('biblioteca',collection)
    add('interfaces_USB',present_devices)
    add('serviços',lambda:{n:service_state(n) for n in NAMES})
    add('núcleo',nucleus)
    hardware=result['interfaces_USB']
    latest=None
    if hardware.get('tx')==hardware.get('rx')==1 and all(result['serviços'].get(n)=='ativo' for n in NAMES):
        def observed():
            nonlocal latest
            link=telemetry.Link(tuple(hardware[n] for n in ('tx','rx','lcd')),tuple(result['serviços'][n] for n in NAMES))
            started=time.monotonic()
            value=lights()
            if not telemetry.current(link,started,present_devices,service_state):
                return {'inconclusivo':'O dongle ou serviço mudou, ou a resposta expirou.'}
            row=dict(wire=value.get('sinal_PWM'),fg=value.get('sinal_FG'),mb=value.get('sincronizar_RPM'),rpm=value.get('SL_RPM'))
            latest=dict(row,started=started)
            board=REGISTER.exists()
            if not telemetry.matches(row,board):
                for key in ('SL_RPM','CPU_°C','Ryzen_°C','observação_da_curva'):value.pop(key,None)
            via=(value.get('observação_da_curva') or {}).get('CPU_FAN_via_dongle_RPM')
            value['aviso_de_rotação']=None if via and not board and type(row['rpm']) is int and 0<row['rpm']<=2250 else telemetry.advice(row,board) or None
            return value
        add('L-Connect',observed)
    add('conferência_do_controle',lambda:handover.inspect(REGISTER,observation=latest).summary())
    add('proteção',evidence)
    add('perfil_salvo_no_Windows',lambda:inspect_xpert().summary())
    def tuning():
        t=calibration()
        return dict(estado=t.status,arquivo=t.modified,pontos_RPM=t.values,pontos_PWM_RPM=t.pwm,
                    interpretação=t.advice)
    add('calibração_Fan_Xpert',tuning)
    add('comparação_manual_pós_troca',lambda:after_install(REGISTER))
    def screen():
        n,free=inventory()
        return {'LCDs_WinUSB':n,'sem_aplicativo_concorrente':free}
    add('tela',screen)
    def split():
        tx,rx,lcd=(hardware[n] for n in ('tx','rx','lcd'))
        svcs=tuple(result['serviços'][n] for n in NAMES)
        running=True if all(x=='ativo' for x in svcs) else False if all(x in ('ausente','parado') for x in svcs) else None
        board='4+2 validado' if read_report(REGISTER).checked else ('4+2 pendente' if REGISTER.exists() else '2 fios')
        info=result.get('núcleo',{})
        if board=='2 fios' and info.get('registrado'):
            ready=bool(info['iniciado'] and info.get('teste_da_versão') and running is False and tx==rx==1)
            message=('Confira as RPM e o retorno do receptor na aba Proteção.' if ready else
                     'Confira os serviços, o dongle e o giro da fan da CPU imediatamente.')
            return dict(saida='Núcleo SL',comandos_de_motor=False,escreve_bios=False,
                        leds_externos_candidatos='40 individuais' if ready else 'prévia',
                        lcd_usb_candidato=bool(ready and lcd==1 and result['tela'].get('sem_aplicativo_concorrente')),
                        leds_externos_exigem_rádio=True,lcd_exige_dongle=False,
                        executa_sessão_de_controle_da_CPU=False,nota=message)
        lc=result.get('L-Connect',{})
        if running and tx==rx==1 and not all(lc.get(k) is (board!='2 fios') for k in ('sinal_PWM','sinal_FG')):
            board='Verificar cabo'
        drive=lc.get('observação_da_curva')
        # A consulta é pontual. A janela detecta atraso apenas com leituras sucessivas.
        header=drive.get('CPU_FAN_via_dongle_RPM') if drive else None
        sample=feedback.Feedback(not drive['temperatura_disponível'],not drive['sincronização_PWM_desligada'] and not header,
                                 stale=drive['dados_gerais_vencidos_ou_sem_data'],header=header) if drive else None
        observed=State((tx,rx,lcd),running,board,updated=time.monotonic(),
                       vals=Values(rpm=lc.get('SL_RPM')),warning=lc.get('aviso_de_rotação') or '',feedback=sample)
        out=choose(observed).report()
        alert=cooling_alert(observed)
        out['alerta_de_refrigeração']=alert.advice if alert else None
        if alert:
            out.update(saida=alert.badge,nota=alert.advice,leds_externos_candidatos='prévia')
        elif board=='2 fios' and running and lc.get('efeito_coincide') and lc.get('animação_local'):
            effect=lc['animação_local']['efeito']
            out.update(saida=f'{effect} · L-Connect',leds_externos_candidatos='paleta e animação local',
                       nota='O receptor confirmou a animação armazenada na fan. As taxas das faixas não medem a frequência das trocas de paleta pelo rádio.')
        out['lcd_usb_candidato']=bool(out['lcd_usb_candidato'] and result['tela'].get('LCDs_WinUSB')==1
                                       and result['tela'].get('sem_aplicativo_concorrente'))
        out['restauração_de_GIF_pendente']=lcscreen.pending()
        eligible=(not alert and not lcscreen.pending() and board=='2 fios' and running is True and tx==rx==lcd==1
                  and type(lc.get('SL_RPM')) is int and lc['SL_RPM']>0 and lc.get('sincronizar_RPM') is False
                  and lc.get('sincronizar_RGB') is False)
        if eligible:
            try:lcscreen.gif_path(lcscreen.read_setting()[1])
            except (OSError,ValueError,TypeError,KeyError,AttributeError):eligible=False
        out['teste_temporário_via_L_Connect_candidato']=eligible
        out['leds_externos_exigem_rádio']=True
        out['rotação_da_placa_confirmada_no_Windows']=False
        out['executa_sessão_de_controle_da_CPU']=False
        try:
            Effect.from_local().validate(replay=True)
            out['cópia_estática_independente']=True
        except (ValueError,OSError,KeyError,TypeError):
            out['cópia_estática_independente']=False
        return out
    add('saídas_do_Studio',split)
    add('vídeo_local',lambda:bool(ffmpeg()))
    add('preferências',lambda:'válidas' if Preferences.load() else 'padrão')
    return result

def simulate():
    """Usa apenas dados gerados. O processo TelaSL em modo simulado não enumera dispositivos."""
    px=palette()
    rows={}
    for i,name in enumerate(SAMPLINGS):
        t=Tune(sampling=i)
        pair=t.pair(t.map(px))
        rows[name]=zones(predicted(pair,(64,64)))
    direct=Effect.live(px)
    raw=direct.validate()
    demo=Guard(Route.RADIO)
    cmd=demo.update(None,1.)
    with Pipe(simulate=True) as pipe:
        counts=[pipe.push(face(Screen(face=k),Values(load=22,memory=45,rpm=1240,temp=46),px))[1] for k in range(4)]
    return {'operação':'Simulação local. Nenhum dado enviado à fan.',
            'LEDs':len(px),'duas_cores_em_25%':rows,'cores_diretas':len(set(physical(px))),
            'bytes_RGB':len(raw),'quatro_quadros_JPEG_em_bytes':counts,
            'curva_por_°C':{t:curve(t) for t in (40,55,70)},'pedido_sem_sensor':cmd.write}

def main(simulated=False):
    data=simulate() if simulated else diagnostic()
    print(json.dumps(data,ensure_ascii=False,indent=2))
    return int(any(isinstance(v,dict) and 'indisponível' in v for v in data.values()))
