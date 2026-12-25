"""Sessão deliberada com a SL original. Nunca selecionada pelo logon ou pelo Artemis."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import time
from slguard.local import REGISTER, STATE, get_binding, atomic
from slguard.protocol import require
from slguard.session import proven
from .artemis import find_processes
from .routing import Route, cooling_alert
from .sync import Output
from .service import old
from . import lcscreen

REPORT=STATE/'studio-independente.json'


def manual(app):
    return getattr(getattr(app,'control',None),'active',False) is True


class DirectOutput(Output):
    """Um único processo controla o motor e a luz. O monitor só libera o LCD."""
    independent=True
    def __init__(self,app,brief):
        # O preto é uma cor do compositor. Não reativar uma cena anterior
        # durante telas de carregamento ou camadas vazias do Artemis.
        self.black=1
        super().__init__(app.src,lambda:(app.pref.tune,self.black))
        self.video_profile=app.daily.video_profile
        self.screen=app.lcd
        self.brief=brief
        self.ending=False
        self.elapsed=0.
        self.released=False
        self.restored=False
        self.had_control=False
        self.screen_started=False
        self.acknowledged=0
        self.max_colors=0
        self.batches=0
        self.payload_frames=0
        self.lamp_first=self.lamp_last=0.
        self.left_right=False
        self.protection=False
        self.report=None

    def begin(self,mode):
        require(mode in ('curva','livre') and type(self.brief) is bool
                and (mode=='curva' or not self.brief),'Escolha uma sessão compatível com os serviços.')
        super().start(2,authorized_mode=mode)

    def start(self,*args,**kwargs):
        raise ValueError('Inicie manualmente em Proteção.')

    def screen_ready(self):
        s=self.state
        return bool(self.mode==2 and self.busy() and not self.ending and not self.stop_event.is_set()
                    and s.phase=='running' and s.thermal and not s.alarm and not s.interrupted
                    and s.rpm is not None and (600 if getattr(getattr(self,'latest',None),'relay',False) else 750)<=s.rpm<=2250 and s.temp is not None
                    and 0<=time.monotonic()-s.stamp<=1.2 and not REGISTER.exists())

    def release(self):
        self.ending=True
        self.screen.stop()

    def stop(self,*,return_light=False):
        self.release()
        super().stop(return_light=return_light)

    def publish(self,**values):
        # Contadores de comprovação do receptor, sem imagem ou amostras da tela.
        px=values.get('pixels')
        if px and len(px)==40:
            self.acknowledged+=1
            self.lamp_last=time.monotonic()
            if not self.lamp_first:self.lamp_first=self.lamp_last
            n=values.pop('packet_frames',1)
            self.payload_frames+=n
            self.batches+=int(n>1)
            self.max_colors=max(self.max_colors,len(set(map(tuple,px))))
            self.left_right |= px[:20]!=px[20:]
        super().publish(**values)

    def event(self,x,track):
        kind=x['kind']
        if kind=='radio':
            self.had_control |= x.get('pedido') is not None
            self.elapsed=x['segundos']
            if x.get('encerrando'):
                self.release()
                track.closing=True
            if x['protecao']:
                self.protection=True
                self.screen.stop()
        elif kind in ('sem_radio','recuperando'):
            self.protection=True
            self.screen.stop()
        elif kind in ('liberar_tela','devolvendo','volta','resultado'):
            self.release()

    def complete(self,result,track):
        self.release()
        self.released=result.get('supervisor') is True
        self.restored=self.released and result.get('restored') is True
        self.report=dict(data=datetime.now().isoformat(timespec='seconds'),curta=self.brief,
                         modo=self.authorized_mode,segundos=self.elapsed,amostras=result.get('count',0),
                         protecao=self.protection or result.get('painel_perdido',False),
                         luz_confirmada=self.acknowledged,maximo_cores=self.max_colors,
                         lotes=self.batches,quadros_rgb=self.payload_frames,
                         intervalo_rgb=round(self.lamp_last-self.lamp_first,3),
                         dados_diferentes_nos_lados=self.left_right,
                         cena_devolvida=bool(self.acknowledged and not track.need_restore and not track.pending),
                         quadros_usb=self.screen.sent if self.screen_started else 0,
                         respostas_lcd=self.screen.replies if self.screen_started else 0,
                         lcd_sem_resposta=self.screen.missed if self.screen_started else 0,
                         supervisor=self.released,servicos_restaurados=result.get('restored'))
        try:atomic(REPORT,self.report)
        except OSError:pass

    def deliver(self,mode,recover):
        require(mode==2 and not recover,'Sessão independente inválida.')
        try:super().deliver(mode,recover)
        except Exception as exc:
            self.release()
            try:
                atomic(REPORT,dict(data=datetime.now().isoformat(timespec='seconds'),curta=self.brief,
                       modo=mode,interrompida=True,motivo=str(exc)[:280],segundos=self.elapsed,
                       luz_confirmada=self.acknowledged,maximo_cores=self.max_colors,
                       lotes=self.batches,quadros_rgb=self.payload_frames,
                       dados_diferentes_nos_lados=self.left_right,
                       quadros_usb=self.screen.sent if self.screen_started else 0,
                       respostas_lcd=self.screen.replies if self.screen_started else 0,
                       lcd_sem_resposta=self.screen.missed if self.screen_started else 0))
            except OSError:pass
            raise
        finally:self.release()


def check_session(a,*,ready=False):
    """Revalidar após a devolução das sessões antigas, antes de pedir a elevação."""
    from .radio import standalone_mode, require_unsynced
    hw=a.observe.last
    d=a.daily
    require(d.enabled and a.loaded and d.catalog.loaded and not a.exit_after,
            'Abra o Lumen com as preferências e a biblioteca carregadas.')
    require(not REGISTER.exists() and hw.board=='2 fios' and hw.devices[:2]==(1,1)
            and not d.catalog.preparing_swap and not d.swap_dialog,
            'Use apenas a SL de dois fios com o dongle pareado e sem troca em andamento.')
    require(not (a.ryzen.busy() or a.on_fan.busy() or a.lcd.active() or a.clip.busy()
                 or d.files.busy() or (a.out.busy() and a.out.mode!=0)),
            'Encerre testes, leitor avulso, gravações e importações antes de iniciar.')
    require(not find_processes(('L-Connect 3.exe','LumaLi.exe','FanLCD.exe','SLStudioBridge.exe')),
            'Saia do aplicativo L-Connect pelo ícone da bandeja. Mantenha os serviços como estão.')
    require(proven(get_binding()),'Falta a comprovação da proteção da SL neste receptor.')
    mode=standalone_mode()
    if mode=='curva':
        require(not getattr(getattr(hw,'feedback',None),'relay',False),
                'Para repassar o CPU_FAN, use o Núcleo SL em Proteção.')
        warning=cooling_alert(hw)
        require(not warning,warning.advice if warning else '')
    if ready:
        require_unsynced()
        require(not (a.out.busy() or d.live.busy() or old.PENDING.is_file() or lcscreen.pending()),
                'Conclua a restauração da luz e da tela antes de trocar o controle.')
    return mode


class ManualSession:
    """Transição sem bloquear a janela e sem retomar o controle térmico sozinho."""
    def __init__(self,app):
        self.app=app
        self.phase=''
        self.driver=None
        self.normal=app.out
        self.resume=(False,False)
        self.note=''
        self.screen_pending=False
        self.screen_after=0.
        self.screen_limit=0.
        self.notified=False
        self.problem=False

    @property
    def active(self):
        return bool(self.phase)

    @property
    def warming(self):
        return self.phase=='direct' and self.screen_pending

    def link(self):
        ok=self.phase=='direct' and self.driver.screen_ready()
        return Route(2,'SL independente' if self.phase=='direct' else 'Transição da SL',
                     'Curva da CPU, quatro fileiras separadas do Artemis e LCD por USB. Parar encerra a sessão inteira.',
                     'Encerrando…',lights=ok,lcd=bool(ok and self.app.observe.last.devices[-1]==1))

    def toggle(self):
        a=self.app
        if self.active:
            self.stop()
            return
        try:
            mode=check_session(a)
        except Exception as exc:return a.warn(str(exc))
        # As duas ações têm nomes próprios. Nenhuma tecla de confirmação
        # genérica, janela oculta ou retomada no logon pode iniciar o motor.
        from . import ui_local as tk
        from .app import BG,CARD,TEXT,GREEN,SOFT,WARM
        w=tk.Toplevel(a.root)
        w.withdraw()
        w.title('Lumen   •   Controle independente')
        w.configure(bg=BG)
        w.transient(a.root)
        w.resizable(False,False)
        width,height=a.q(616),a.q(438)
        x=a.root.winfo_rootx()+(a.root.winfo_width()-width)//2
        y=a.root.winfo_rooty()+(a.root.winfo_height()-height)//2
        w.geometry(f'{width}x{height}+{max(0,x)}+{max(0,y)}')
        a.txt(w,'SL WIRELESS LCD     /     DOIS FIOS',24,15,552,22,12,GREEN,True)
        a.txt(w,'Controle independente',24,42,553,36,23,TEXT,True)
        a.txt(w,'A curva usa a temperatura da CPU. Os LEDs seguem o Artemis em quatro fileiras independentes. O LCD usa o USB próprio.',24,86,566,52,15,SOFT,False,'w',True)
        box=a.box(w,24,148,568,111,CARD)
        intro=('O Windows pedirá confirmação para pausar os dois serviços. Ao encerrar, o supervisor tentará restaurar o L-Connect. Pode haver uma breve pausa na troca.'
               if mode=='curva' else 'Os serviços estão parados ou ausentes. Ao sair, o Lumen tentará pedir 100%. Com dois fios e sem um controlador ativo, a curva não continuará funcionando.')
        a.txt(box,intro,16,6,536,72,14,TEXT,False,'w',True)
        a.txt(box,'Não há garantia de 100% se o Windows inteiro travar.',16,78,536,24,14,WARM,True)
        a.txt(w,('No primeiro uso, teste em repouso. A sessão curta termina a 65 °C. Permaneça junto do PC. Para encerrar, use Parar tudo.'
                 if mode=='curva' else 'A sessão exige confirmação do Windows. Confira a refrigeração antes de sair. A sessão não reinicia sozinha.'),24,270,565,59,14,SOFT,False,'w',True)
        def confirm(brief):
            w.destroy()
            if not brief and not a.ask('Assumir o motor até você encerrar a sessão? Esta opção exige o Windows ativo e não tem o limite de tempo do ensaio.\n\n'+intro):return
            try:self.request(mode,brief)
            except Exception as exc:a.warn(str(exc))
        a.btn(w,'Cancelar',w.destroy,24,353,136,51)
        a.btn(w,'Sessão contínua',lambda:confirm(False),171 if mode=='curva' else 379,353,210,51,primary=mode!='curva')
        if mode=='curva':a.btn(w,'Testar por 30 s',lambda:confirm(True),392,353,200,51,primary=True)
        w.bind('<Escape>',lambda e:w.destroy())
        w.deiconify()
        w.grab_set()


    def request(self,mode,brief):
        a=self.app
        require(not self.active and type(brief) is bool and (not brief or mode=='curva')
                and check_session(a)==mode,'A ligação mudou. Confira a SL antes de iniciar.')
        d=a.daily
        self.mode,self.brief=mode,brief
        self.problem=self.notified=False
        self.resume=(bool(a.out.busy() or d.auto_lights),bool(d.live.busy() or d.auto_lcd))
        d.auto_lights=d.auto_lcd=False
        d.direct.stop()
        self.phase='drain'
        self.deadline=time.monotonic()+26.
        self.note='Devolvendo o GIF e a luz antes de liberar o rádio…'
        d.live.stop()
        if a.out.busy():a.out.stop(return_light=True)
        a.actions_key=None

    def assign(self,out):
        a=self.app
        a.out=a.observe.out=a.lcd.motor=out
        a.actions_key=None
        a.stopping=False

    def start(self):
        a=self.app
        require(check_session(a,ready=True)==self.mode,'O estado do L-Connect mudou.')
        self.driver=DirectOutput(a,self.brief)
        self.phase='direct'
        self.assign(self.driver)
        a.pref=replace(a.pref,mode=1)
        a.row_header()
        a.src.set_cabinet(False)
        self.screen_pending=a.observe.last.devices[-1]==1
        self.screen_after=0.
        self.note=''
        self.driver.begin(self.mode)

    def stop(self,*,immediate=False):
        if not self.active:return
        if immediate:self.resume=(False,False)
        self.phase='ending'
        self.screen_pending=False
        a=self.app
        a.daily.detach_usb()
        a.lcd.stop()
        if self.driver:self.driver.stop(return_light=not immediate)
        a.stopping=True
        a.actions_key=None

    def tick_screen(self,now):
        a=self.app
        d=a.daily
        o=self.driver
        if not self.screen_pending or o.ending or not o.screen_ready():return
        if not self.screen_after:
            d.preview(d.catalog.cards[d.choice.card])
            a.renderer.notify()
            self.screen_after=now
            self.screen_limit=now+4.
            return
        im,stamp,seq,err=a.renderer.snapshot
        if err or now>=self.screen_limit:
            self.screen_pending=False
            a.lcd.status='Tela suspensa'
            a.lcd.detail=err or 'Sem prévia atual. A curva e os LEDs continuam.'
            return
        if im is None or stamp<self.screen_after or a.lcd.active():return
        self.screen_pending=False
        if d.catalog.cards[d.choice.card].scene(d.catalog.root)!=a.pref.scene:return
        d.usb_scene=a.pref.scene if d.catalog.follow or d.catalog.cycling or getattr(d,'enhanced',lambda:False)() else None
        a.lcd.start()
        o.screen_started=True

    def finish(self,reason=''):
        a=self.app
        d=a.daily
        o=self.driver
        safe=not (old.PENDING.is_file() or lcscreen.pending() or REGISTER.exists())
        if o:
            d.detach_usb()
            if o.state.phase=='error':reason=o.state.note
            if o.had_control and not o.restored:safe=False
            if o.restored and not reason:
                reason=(f'L-Connect restaurado. Luz confirmada {o.acknowledged} vezes. '
                        f'LCD com {o.report["quadros_usb"]} quadros USB.' if o.report else o.state.note)
            if self.mode=='livre' and not reason:reason='Sessão encerrada. Confira o giro. Não há curva ativa.'
            self.assign(self.normal)
        self.note=reason or 'Sessão cancelada.'
        self.problem=bool((o and o.state.phase=='error') or not safe or (reason and not o))
        self.phase=''
        self.driver=None
        self.screen_pending=False
        a.stopping=False
        a.actions_key=None
        a.select_connection()
        a.src.set_cabinet(bool(not a.pref.mode and d.video_profile()))
        if safe and not a.exit_after and self.mode=='curva':
            d.auto_lights,d.auto_lcd=self.resume
            d.limit=time.monotonic()+60.
        self.resume=(False,False)
        d.status=self.note

    def tick(self):
        if not self.active:return
        a=self.app
        now=time.monotonic()
        if self.phase=='drain':
            if now>=self.deadline:
                self.finish('As saídas anteriores ainda não foram liberadas. Sessão cancelada.')
            elif not (a.out.busy() or a.daily.live.busy()):
                try:self.start()
                except Exception as exc:self.finish(str(exc))
            return
        o=self.driver
        if o and o.busy():
            if self.phase=='direct' and self.screen_pending:
                try:self.tick_screen(now)
                except Exception as exc:
                    self.screen_pending=False
                    a.lcd.status='Tela suspensa'
                    a.lcd.detail=str(exc)[:155]
            warning=o.state.warning(now)
            if warning and not self.notified:
                self.notified=True
                self.notify('Confira a refrigeração agora. O Lumen perdeu a confirmação da curva.',True)
            return
        if a.lcd.active():
            a.lcd.stop()
            return
        if a.out.busy() or a.daily.live.busy():return
        self.finish()
        if not a.exit_after:self.notify(self.note,self.problem)

    def notify(self,note,urgent):
        from .notices import Notice
        from .routing import Alert
        if self.app.daily.tray.ready:
            self.app.daily.tray.display_notice(Notice(Alert('SL independente',note,note,urgent),True))
