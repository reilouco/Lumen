"""Uso diário. A janela decide a preferência. Cada saída tem um único responsável."""
from __future__ import annotations

import time
from dataclasses import replace
from . import desktop,library,profiles,motion,lcscreen,playback,ambient
from .routing import route,cooling_alert
from .independent import manual
from . import resume,program,measurements
from . import director,options,idioma
from .notices import CoolingNotices
from slguard.local import REGISTER

PAUSE_REASON='Troca preparada. Em Proteção, verifique o 4+2 ou desfaça a pausa se ainda estiver com o cabo original.'

class Daily:
    def __init__(self,app,*,enabled=False,background=False):
        self.app=app
        self.enabled=enabled
        self.catalog=library.Catalog(load=enabled)
        self.director=director.Director(self)
        self.live=playback.Live(self.catalog.root)
        self.files=library.Importer(self.catalog.root)
        self.watch=profiles.Watch(enabled)
        self.tray=desktop.Tray(enabled)
        self.notices=CoolingNotices(time.monotonic())
        self.last=profiles.Switch()
        self.course=program.Position()
        self.course.configure(self.catalog.slots if self.catalog.cycling else (),self.catalog.base.card)
        self.unavailable=None
        self.playhead=None
        self.bookmark=None
        if hasattr(app,'renderer'):app.renderer.offset=self.offset
        self.owner=None
        self.choice=self.catalog.base
        self.manual=None
        self.page=None
        self.repaint=True
        self.usb_scene=None
        self.pending_lcd=None
        self.pending_start=None
        self.ryzen_session=None
        self.applying_link=False
        self.status=self.catalog.storage_warning
        self.limit=time.monotonic()+100
        self.direct=resume.Pending.from_catalog(self.catalog) if enabled else resume.Pending()
        original=enabled and not (self.direct.leds or self.direct.lcd)
        self.auto_lights=original and self.catalog.resume_leds
        self.auto_lcd=original and self.catalog.resume_lcd
        self.background=bool(enabled and background)
        self.initialized=False
        self.swap_dialog=False
        self.app.out.style=lambda:self.choice.mode
        self.app.out.video_profile=self.video_profile
        if enabled:
            app.root.bind('<Unmap>',self.unmap,add='+')
            app.root.bind('<Control-b>',lambda e:self.app.plus.open('galeria'))
            app.root.bind('<Control-B>',lambda e:self.app.plus.open('galeria'))
    @property
    def open(self):return self.page and self.page.visible
    def unmap(self,event):
        if event.widget is self.app.root and not self.app.exit_after:
            self.app.root.after_idle(self._hide)
    def _hide(self):
        r=self.app.root
        if self.catalog.tray and self.tray.ready and r.state()=='iconic':r.withdraw()
    def restore(self):
        if self.app.exit_after:return
        self.background=False
        self.app.root.deiconify()
        self.app.root.lift()
        self.app.root.focus_set()
    def library(self,section=None):
        if self.app.exit_after:return
        if self.page is None:
            from .shelf import Shelf
            self.page=Shelf(self)
        if self.open and section is None:self.page.hide()
        else:self.page.show(0 if section is None else section)
    def video_profile(self):
        # Sem leitura de widgets nesta função. O rádio recebe o mapa completo da SL.
        owner=self.owner
        choice=self.choice
        if (owner and owner.id==ambient.DISPLAY_PROFILE and self.catalog.follow
                and not self.manual and choice.mode in ambient.MODES):
            return owner.id,choice.mode
        return None
    def name(self):
        if self.manual:return 'Escolha manual'
        extra=getattr(self,'director',None)
        if isinstance(extra,director.Director):
            if extra.active and extra.active.event:return extra.active.reason
            if extra.hold:return extra.until(time.monotonic())
            if extra.running and extra.active:return idioma.verbatim(extra.active.playlist+' · '+str(extra.running.index+1))
        if self.owner:return idioma.verbatim(self.owner.name)
        if self.catalog.cycling is True and not (isinstance(extra,director.Director) and extra.active
                and extra.active.choice.card!=self.catalog.base.card):
            return f'Sequência {self.course.index+1}/{len(self.catalog.slots)}'
        profile=self.watch.state.first() if self.catalog.follow else None
        return idioma.verbatim(profile.name) if profile else 'Cena padrão'
    def offset(self,scene):
        # A thread do decodificador lê uma única referência imutável.
        point=self.playhead
        if not point or point[0]!=scene:
            mark=getattr(self,'bookmark',None)
            return mark[1] if mark and mark[0]==scene else 0.
        return max(0.,time.monotonic()-point[1])
    def read_selection(self,instant=False,*,now=None,step=0,restart=False):
        if now is None:now=time.monotonic()
        c=self.catalog
        snapshot=self.watch.state
        extra=getattr(self,'director',None)
        if c.follow and not snapshot.valid and not instant and self.owner and not (
                extra and (extra.app_lcd or extra.hold or extra.rest or extra.event or (extra.active and extra.active.event))):
            if self.unavailable is None:self.unavailable=now
            if now-self.unavailable<3.:
                self.last.accept(None,now)
                return
        else:self.unavailable=None
        if extra and extra.wanted():
            return extra.select(snapshot,now,instant,step,restart)
        profile,choice=c.resolve(snapshot)
        active=profile or (snapshot.first() if c.follow and snapshot.valid else None)
        key=(active.id if active else '',choice,c.follow)
        accepted=self.last.accept(key,now)
        if instant:self.last.current=key
        change=instant or accepted
        if not change:
            if self.manual or not self.initialized:return
            # Concluir a confirmação do perfil sem interromper a cena em curso.
            profile=self.owner
            choice=self.choice if profile else c.base
        else:
            self.manual=None
            self.course.configure(c.slots if c.cycling else (),c.base.card,restart=restart)
        playing=self.usb_scene is not None or bool(self.live.busy())
        if not playing:self.playhead=None
        elif self.playhead is None:
            target=c.cards[self.choice.card].scene(c.root)
            self.playhead=(target,now-(0. if self.owner else self.course.elapsed(now)))
        moved=self.course.advance(now,playing and not profile,step)
        if not change and (not moved or profile):return
        if not profile:choice=replace(c.base,card=self.course.current)
        card=c.cards[choice.card]
        if self.native_lcd() and card.kind!='sensor' and card.id!=self.choice.card:
            try:card.checked(c.root)
            except (OSError,ValueError,RuntimeError) as exc:
                self.status='Mídia indisponível. '+str(exc)
                self.owner=None
                self.initialized=True
                return
        previously=self.owner
        self.owner=profile
        self.initialized=True
        target=card.scene(c.root)
        if not profile:
            self.playhead=(target,now-self.course.elapsed(now)) if playing else None
        elif not previously or previously.id!=profile.id or self.choice.card!=choice.card:
            self.playhead=(target,now) if playing else None
        self.apply_choice(choice)
        self.status=''
    def apply_program(self,*,restart=False,step=0):
        """A edição da programação não inicia uma saída USB parada."""
        if hasattr(self,'director'):self.director.remote=None
        a=self.app
        native=self.native_lcd()
        if native:self.usb_scene=a.pref.scene
        self.read_selection(True,step=step,restart=restart)
        card=self.catalog.cards[self.choice.card]
        if native and not (self.catalog.follow or self.catalog.cycling or self.enhanced()):
            self.preview(card)
            self.detach_usb()
        elif not (a.on_fan.busy() or a.clip.busy() or a.lcd.active() or self.live.busy()):
            self.preview(card)
        if self.owner:self.status='Prioridade de '+self.owner.name+'. Depois, a programação será retomada.'
        elif not (native or self.live.busy()):self.status='Escolha salva. Use Preparar USB para iniciar o visor.'
        else:self.status=('Sequência ativa. ' if self.catalog.cycling else 'Cena aplicada. ')+card.name
    def enhanced(self):
        return bool(getattr(self,'director',None) and self.director.links())
    def clear_default(self):
        if not hasattr(self,'director'):return {}
        self.director.hold=None
        studio=self.catalog.studio
        original=studio['rules'].get('base')
        if not original or not (original['playlist'] or original['scene']):return {}
        return dict(studio=options.tweak(studio,'rules','base',dict(original,playlist='',scene='')))
    def prepare_selection(self):
        """Calcular a escolha sem publicar durante uma perda breve do mesmo visor."""
        waiting=not self.native_lcd() and self._same_display()
        previous=self.usb_scene
        if waiting:self.usb_scene=None
        try:self.apply_program()
        finally:
            if waiting:self.usb_scene=previous
        return waiting
    def set_fixed(self,card):
        if card.kind!='sensor':card.checked(self.catalog.root)
        self.catalog.change(base=replace(self.catalog.base,card=card.id),cycling=False,**self.clear_default())
        self.pending_lcd=self.pending_start=None
        waiting=self.prepare_selection()
        if waiting and self.choice.card==card.id and self.app.pref.scene!=card.scene(self.catalog.root):
            self._wait_for_display(card,automatic=True)
    def set_slots(self,items,start,*,keep=None):
        was=self.catalog.cycling
        previous=self.course.elapsed(time.monotonic())
        self.catalog.change(slots=tuple(items),cycling=start,**(self.clear_default() if start else {}))
        if was and start and keep is not None and 0<=keep<len(items):
            self.course.configure(self.catalog.slots,self.catalog.base.card)
            self.course.index=keep
            self.course.saved=min(previous,items[keep].seconds)
            self.apply_program()
        elif was or start:self.apply_program(restart=True)
        else:self.repaint=True
    def swap_paused(self):
        # O registro independente da UEFI, e somente ele, muda a rota.
        return (self.catalog.preparing_swap and
                self.app.observe.last.board not in ('4+2 validado','4+2 pendente'))
    def prepare_swap(self):
        if getattr(getattr(self.app,'control',None),'resident',False) is True:
            return self.app.control.prepare_swap()
        if manual(self.app):return
        a=self.app
        if a.exit_after or self.swap_dialog:return
        if not self.enabled or not self.catalog.loaded:return a.warn('Confira a biblioteca antes de preparar a troca.')
        if REGISTER.exists():return a.open_guard()
        if self.files.busy() or a.clip.busy() or a.on_fan.busy() or a.lcd.active() or a.ryzen.busy():
            return a.warn('Conclua a importação, a gravação ou o teste manual antes de preparar a troca.')
        pause=not self.catalog.preparing_swap
        question=('Preparar a troca do cabo?\n\nVou parar as luzes e o LCD do Lumen, tentar restaurar a cena anterior e suspender a retomada do cabo original. A biblioteca e os perfis serão mantidos. O giro continua no L-Connect.\n\nAguarde a parada e desligue o PC antes de trocar o cabo. Depois confira o CPU_FAN na UEFI e registre as medições em Verificar 4+2.'
                  if pause else 'O cabo original continua instalado?\n\nO Lumen voltará a permitir as saídas pelo L-Connect. A retomada automática só ocorre na próxima abertura, conforme suas preferências.')
        if not pause and (a.observe.last.board!='2 fios' or cooling_alert(a.observe.last)):
            return a.warn('Confira a ligação original, o dongle, os serviços e o giro antes de retirar a pausa.')
        self.swap_dialog=True
        try:
            if not a.ask(question) or a.exit_after:return
            if REGISTER.exists():return a.warn('O registro do cabo mudou. Confira a montagem.')
            if not pause and (a.observe.last.board!='2 fios' or cooling_alert(a.observe.last)):
                return a.warn('A leitura da ligação original mudou. A pausa continua ativa.')
            try:self.catalog.change(preparing_swap=pause)
            except Exception:return a.warn('Não consegui salvar a preferência de troca. Nenhuma saída foi alterada.')
            self.auto_lights=self.auto_lcd=False
            self.direct.stop()
            if pause:a.stop_all()
            self.status=PAUSE_REASON if pause else 'Pausa cancelada. Inicie as saídas ou aguarde a próxima abertura.'
            a.actions_key=None
        finally:self.swap_dialog=False
    def remember_direct(self,channel,enable):
        # Alterar esta preferência nunca inicia um dispositivo.
        if channel not in ('direct_leds','direct_lcd') or type(enable) is not bool:
            raise ValueError('Preferência de retomada desconhecida.')
        label='a iluminação pelo Artemis' if channel=='direct_leds' else 'o LCD pelo USB'
        value=''
        if enable:
            value=resume.confirmed(self.app,channel)
            if not (self.enabled and value and REGISTER.exists()):
                raise ValueError('Depois de conferir o 4+2 na UEFI, inicie '+label+' manualmente. '
                                 'Aguarde a primeira confirmação e marque a opção com a saída ativa.')
        self.catalog.change(**{channel:value})
        if channel=='direct_leds':self.direct.leds=''
        else:self.direct.cancel_lcd()
        self.status='Preferência salva para a próxima abertura.'
        self.repaint=True
    def native_lcd(self):
        a=self.app
        return ((getattr(getattr(a,'control',None),'connected',False) is True or
                  (not manual(a) and self.enabled and a.observe.last.board=='4+2 validado'))
                and self.usb_ready() and a.lcd.active() and not a.lcd.simulation
                and not (a.on_fan.busy() or a.clip.busy() or a.exit_after))
    def resume_links(self):
        self.pending_lcd=None
        self.pending_start=None
        if not self.watch.state.valid:
            self.status='Aguarde a conexão com o Artemis. A escolha manual continua ativa.'
            return
        try:
            if not self.catalog.follow:self.catalog.change(follow=True)
            if hasattr(self,'director'):self.director.hold=self.director.remote=None
            if self.native_lcd():self.usb_scene=self.app.pref.scene
            self.read_selection(True)
        except Exception as exc:self.app.warn(str(exc))
    def service_card(self,card):
        if card.id in ('cpu','gpu') and measurements.current(self,card.id)==('uso',):
            return replace(card,id=card.id+'-uso')
        return card
    def apply_choice(self,choice):
        a=self.app
        card=self.catalog.cards[choice.card]
        # O mapa ampliado só vale para a regra de tela cheia deste gabinete.
        # Outros perfis e o modo manual conservam a fonte que foi escolhida.
        wide=bool(choice.mode in ambient.MODES and self.owner and self.owner.id==ambient.DISPLAY_PROFILE
                  and not self.manual and not a.pref.mode and self.catalog.follow)
        a.src.set_cabinet(wide)
        self.choice=choice
        if choice.card in measurements.INDEX and hasattr(a,'palette_controls'):
            a.palette_controls()
        if self.page:self.page.draw_grid=True
        self.repaint=True
        a.actions_key=None
        if a.effect.current()!=motion.CODES.index(choice.mode):a.effect.current(motion.CODES.index(choice.mode))
        if self.live.busy():
            self.live.change(self.service_card(card))
        if self.usb_scene is not None:
            # A programação pode ser reavaliada enquanto o Núcleo ainda
            # segura o LCD. Só resume_display conclui a seleção pendente.
            if (self.pending_lcd and self.pending_lcd[5] and self.pending_lcd[3]==card
                    and self.pending_lcd[4]==self._waiting_context()):return
            if self.usb_follows():
                self.applying_link=True
                try:
                    self.preview(card)
                    self.usb_scene=a.pref.scene
                finally:self.applying_link=False
            else:self.detach_usb()
        elif not (a.on_fan.busy() or a.clip.busy() or a.lcd.active()) and (self.live.busy() or self.auto_lcd):
            self.preview(card)
    def usb_ready(self):
        if manual(self.app):return self.app.control.link().lcd
        return self.enabled and not self.live.busy() and route(self.app.observe.last).lcd
    def usb_follows(self):
        # Nenhuma abertura de porta. Uma mudança manual devolve o controle ao editor.
        a=self.app
        return (self.usb_scene is not None and a.lcd.active() and not a.lcd.simulation
                and self.usb_scene==a.pref.scene and not (a.on_fan.busy() or a.clip.busy())
                and (self.catalog.follow or self.catalog.cycling or self.enhanced()) and (self.usb_ready() or
                     (manual(a) and getattr(a.control,'connected',False) is True and
                      a.lcd.motor is a.control.driver and
                      (getattr(a.control.driver,'holding_screen',lambda:False)() is True or
                       getattr(a.control.driver,'continuing_screen',lambda:False)() is True))))
    def sensor_session(self):
        # O consentimento vale para este envio USB, nunca para a próxima abertura.
        if self.choice.card=='cpu' and not self.manual and self.usb_follows():
            return self.app.lcd.worker
        return None
    def detach_usb(self):
        self.usb_scene=None
        if self.ryzen_session is not None:
            self.ryzen_session=None
            if self.app.ryzen.busy():self.app.ryzen.stop()
    def match_usb(self):
        c=self.catalog
        return ((c.follow or c.cycling or self.enhanced()) and c.loaded and self.usb_ready() and
                self.app.pref.scene==c.cards[self.choice.card].scene(c.root))
    def prepare_usb(self,card):
        self.direct.cancel_lcd()
        # Só abre a prévia. O botão do editor faz a confirmação física e revalida o cabo.
        a=self.app
        if a.lcd.active() or a.on_fan.busy() or a.clip.busy():return
        self.auto_lcd=False
        if self.choice.card!=card.id:
            self.director.manual_only=True
            self.manual=replace(self.choice,card=card.id)
            self.apply_choice(self.manual)
        self.preview(card)
        self.restore()
        a.show(1)
    def preview(self,card):
        a=self.app
        conf=card.scene(self.catalog.root)
        if a.pref.scene==conf:return
        a.face.current(conf.face)
        a.fit.current(conf.fit)
        a.angle.current(conf.angle)
        a.ring.set(conf.ring)
        a.keep.set(False)
        if a.title.get():
            # A escrita dispara o observador da legenda. Atualizar a cena inteira uma só vez abaixo.
            a.loading_scene=True
            try:a.title.set('')
            finally:a.loading_scene=False
        if conf.layout:a.change_lcd(conf.file,layout=conf.layout)
        else:a.change_lcd(conf.file)
    def update_effect(self,mode):
        c=self.catalog
        try:
            new=replace(self.choice,mode=mode)
            if self.manual:
                self.manual=new
                self.apply_choice(new)
            elif self.owner:
                c.bind(self.owner.id,new)
                self.read_selection(True)
            else:
                c.change(base=replace(c.base,mode=mode))
                self.read_selection(True)
        except Exception as exc:
            self.app.effect.current(motion.CODES.index(self.choice.mode))
            self.app.warn(str(exc))
    def _waiting_context(self):
        # O pedido pertence à cena que se vê e aos perfis ativos no clique.
        # Nem uma edição posterior nem uma nova sessão devem herdar esse pedido.
        state=self.watch.state
        active=tuple(p.id for p in state.items if p.active) if self.catalog.follow and state.valid else ()
        return (self.app.pref.scene,self.choice,self.manual,self.catalog.base,self.catalog.follow,
                self.catalog.cycling,active,self.director.hold,self.director.rest,
                getattr(self.director.active,'key',None),self.director.event)
    def _same_display(self):
        a=self.app
        lcd=a.lcd
        ctrl=getattr(a,'control',None)
        return bool(getattr(ctrl,'connected',False) is True and ctrl.driver is not None
                    and lcd.motor is ctrl.driver and lcd.worker is not None and lcd.active()
                    and not (lcd.simulation or lcd.user_stop or lcd.stop_event.is_set() or
                             a.exit_after or self.swap_paused() or a.on_fan.busy() or a.clip.busy()
                             or self.live.busy() or getattr(ctrl.driver,'ending',False)))
    def _wait_for_display(self,card,*,automatic=False,only_lcd=False):
        if not self._same_display():return False
        if card.user:card.checked(self.catalog.root)
        lcd=self.app.lcd
        self.pending_only=only_lcd
        self.pending_lcd=(time.monotonic()+15.,lcd.worker,lcd.motor,card,self._waiting_context(),automatic)
        self.status='LCD em espera. A última escolha vale por até 15 s nesta sessão.'
        return True
    def _end_wait(self,message,ok=False):
        self.status=message
        hub=getattr(getattr(self.app,'plus',None),'hub',None)
        if hub and not hub.closed and hub.page in ('luna','criatura','galeria','hoje','controles','perfis'):
            hub.lcd_message(message,ok)
    def resume_display(self,now):
        pending=self.pending_lcd
        if pending is None:return
        deadline,worker,motor,card,context,automatic=pending
        lcd=self.app.lcd
        if (now>=deadline or lcd.worker is not worker or lcd.motor is not motor or not self._same_display()
                or context!=self._waiting_context() or self.catalog.cards.get(card.id)!=card):
            self.pending_lcd=None
            self._end_wait('A espera pelo LCD terminou. A troca não foi aplicada. Escolha a cena de novo se desejar.')
            return
        if not self.native_lcd():return
        self.pending_lcd=None
        try:
            if card.user:card.checked(self.catalog.root)
            if automatic:
                self.preview(card)
                self.usb_scene=self.app.pref.scene if self.catalog.follow or self.catalog.cycling or self.enhanced() else None
                self.status='Cena retomada no LCD · '+card.name
            else:self._choose_native(card,only_lcd=self.pending_only)
        except (OSError,ValueError,RuntimeError) as exc:
            self._end_wait('Não foi possível aplicar a cena. '+str(exc))
        else:self._end_wait(self.status,True)
    def _choose_native(self,card,*,only_lcd=False):
        a=self.app
        self.direct.cancel_lcd()
        if hasattr(self,'director'):self.director.user_selected()
        self.director.manual_only=only_lcd
        self.manual=replace(self.choice,card=card.id)
        # Reutilizar o mesmo compositor. Só o worker existente pode enviar ao USB.
        self.usb_scene=None
        self.apply_choice(self.manual)
        self.preview(card)
        self.usb_scene=a.pref.scene if self.catalog.follow or self.catalog.cycling or self.enhanced() else None
        self.status=('Cena selecionada para o LCD até a próxima mudança de perfil.' if self.catalog.follow
                     else 'Cena manual no LCD. Use Retomar perfis para seguir o Artemis.')
    def lcd_blocker(self):
        a=self.app
        if a.exit_after:return 'O Lumen está encerrando.'
        if a.clip.busy():return 'Há uma gravação em andamento. Conclua ou pare a gravação para trocar a cena.'
        if a.on_fan.busy():return 'Encerre a prévia pelo L-Connect antes de trocar a cena.'
        if a.lcd.active():
            if a.lcd.simulation:return 'Encerre a simulação do LCD antes de trocar a cena.'
            if a.lcd.user_stop or a.lcd.stop_event.is_set():return 'A saída do LCD está encerrando. Aguarde a liberação do visor.'
            ctrl=getattr(a,'control',None)
            if getattr(ctrl,'connected',False) is True and a.lcd.motor is not ctrl.driver:
                return 'A sessão do visor mudou. Aguarde a reconexão do LCD.'
        return ''
    def _start_here(self,card):
        """Preparar só o compositor. A abertura física continua na rota validada do aplicativo."""
        a=self.app
        if a.lcd.sleep_mode or self.director.rest:
            self.status='O LCD está em repouso. A programação será retomada ao voltar.'
            return False
        if not self.usb_ready() or a.lcd.active() or self.swap_paused() or self.live.busy():
            self.status='Visor indisponível. Confira a conexão em Sistema.'
            return False
        if manual(a) and not a.control.connected:
            self.status='Aguarde o fim da transferência do Núcleo.'
            return False
        self.direct.cancel_lcd()
        self.auto_lcd=False
        self.preview(card)
        if getattr(a.control,'screen_pending',False):
            self.status='O Núcleo está iniciando o LCD.'
            return True
        # A janela técnica fica oculta. O refresh normal acorda o compositor
        # apenas enquanto aguarda um quadro da seleção correta.
        self.pending_start=(time.monotonic()+5.,a.lcd.worker,a.lcd.motor,card,
                            a.pref.scene,self._waiting_context())
        a.renderer.notify()
        self.status='Preparando o LCD · '+card.name
        return True
    def start_display(self,now):
        pending=self.pending_start
        if not pending:return
        end,worker,motor,card,scene,context=pending
        a=self.app
        if a.lcd.active():
            self.pending_start=None
            return
        if (now>=end or self.lcd_blocker() or a.lcd.sleep_mode or self.director.rest or
                a.lcd.worker is not worker or a.lcd.motor is not motor or self.live.busy() or
                a.pref.scene!=scene or context!=self._waiting_context() or self.swap_paused() or
                self.catalog.cards.get(card.id)!=card or not self.usb_ready() or
                (manual(a) and (not a.control.connected or a.control.driver is not motor or
                 getattr(motor,'ending',False) or getattr(motor,'resume_device',None)))):
            self.pending_start=None
            self._end_wait('A abertura do LCD foi cancelada. Confira a conexão e aplique a cena novamente.')
            return
        im,stamp,_,err=a.renderer.snapshot
        if not err and (im is None or not 0<=time.monotonic()-stamp<=1.3):return
        self.pending_start=None
        if err:return self._end_wait('A cena não abriu. '+str(err))
        # Mantém as verificações de identidade do USB e a confirmação do
        # primeiro uso com o cabo 4+2. Nunca alternar uma saída já em uso.
        if not a.lcd.active() and self.usb_ready():a.toggle_screen()
        if a.lcd.active() and not a.lcd.simulation:self._end_wait('Iniciando o LCD · '+card.name,True)
        else:self._end_wait('O LCD não foi iniciado. Aplique novamente quando estiver pronto.')
    def show_current(self):
        """Um clique explícito pode iniciar o visor. Edições de outros perfis não iniciam saídas."""
        a=self.app
        card=self.catalog.cards[self.choice.card]
        self.pending_lcd=self.pending_start=None
        issue=self.lcd_blocker()
        if issue:self.status=issue;return False
        if self.director.rest or a.lcd.sleep_mode:
            self.status='LCD em repouso. A cena entrará ao retomar.'
            return False
        if self.native_lcd():
            self.preview(card)
            self.usb_scene=a.pref.scene if self.catalog.follow or self.catalog.cycling or self.enhanced() else None
        elif a.lcd.active():
            if self._wait_for_display(card,automatic=True):return False
            self.status='O LCD está em uso por outra sessão. Confira a conexão em Sistema.'
            return False
        elif self.usb_ready():return self._start_here(card)
        elif not self.live.busy():
            if manual(a) or not self.enabled:
                self.status='Visor indisponível. Confira a conexão em Sistema.'
                return False
            if not self.can_begin(quiet=True):return False
            self.begin()
        self.status='Cena selecionada · '+card.name
        return True
    def select(self,card,*,only_preview=False,only_lcd=False):
        a=self.app
        self.pending_lcd=self.pending_start=None
        active=a.lcd.active()
        issue=self.lcd_blocker()
        if not issue and active and only_preview:
            issue='O LCD está ativo. Use a galeria para exibir uma cena ou pare a saída para editar.'
        elif not issue and not only_preview and (self.director.rest or a.lcd.sleep_mode):
            issue='O LCD está em repouso. Tente de novo ao voltar.'
        elif not issue and not only_preview and self.native_lcd():
            if card.user:
                try:card.checked(self.catalog.root)
                except (OSError,ValueError,RuntimeError) as exc:
                    self.status=str(exc)
                    return False
            self._choose_native(card,only_lcd=only_lcd)
            return True
        elif not issue and active:
            if self._wait_for_display(card,only_lcd=only_lcd):return False
            issue='O LCD está ocupado ou sem confirmação da sessão. Confira a conexão em Sistema.'
        if issue:
            self.status=issue
            if only_preview:a.warn(issue)
            return False
        self.direct.cancel_lcd()
        if only_preview:
            self.preview(card)
            self.page.hide()
            a.show(1)
            return True
        if self.usb_ready():
            if manual(a) and not a.control.connected:
                self.status='Aguarde o fim da transferência do Núcleo.'
                return False
            if card.kind!='sensor':card.checked(self.catalog.root)
            self._choose_native(card,only_lcd=only_lcd)
            return self._start_here(card)
        if manual(a):
            self.status='O visor ainda não está disponível. Confira a conexão em Sistema.'
            return False
        if not self.live.busy() and not self.can_begin(quiet=True):return False
        if hasattr(self,'director'):self.director.user_selected()
        self.director.manual_only=only_lcd
        self.manual=replace(self.choice,card=card.id)
        self.apply_choice(self.manual)
        if not self.live.busy():self.begin()
        self.status=('Seleção manual até mudar o perfil vinculado ou retomar os vínculos.'
                     if self.catalog.follow else 'Seleção manual. Retome os perfis para voltar à troca automática.')
        return True
    def can_begin(self,*,quiet=False):
        if manual(self.app):return False
        if self.swap_paused():
            self.status=PAUSE_REASON
            if not quiet:self.app.warn(PAUSE_REASON)
            return False
        a=self.app
        if a.on_fan.busy() or a.clip.busy() or a.lcd.active():
            issue='Pare o teste, a simulação ou a gravação antes de iniciar a biblioteca.'
        elif self.choice.card.startswith('mix_') or self.choice.card in ('musica','fluidez'):
            issue='Esta cena usa o compositor do Lumen. Selecione a saída USB independente.'
        elif not lcscreen.available(a.observe.last):
            issue='Confira o L-Connect, o cabo original e a conexão da tela. Após a migração, use a aba LCD.'
        else:return True
        self.status=issue
        if not quiet:a.warn(issue)
        return False
    def begin(self):
        if self.swap_paused() or manual(self.app):return
        self.auto_lcd=False
        card=self.catalog.cards[self.choice.card]
        self.preview(card)
        self.live.start(self.service_card(card))
        self.app.actions_key=None
        self.status=''
    def toggle(self):
        self.pending_lcd=self.pending_start=None
        self.auto_lcd=False
        self.direct.cancel_lcd()
        if self.live.busy():
            self.live.stop()
            self.app.actions_key=None
            return
        if self.app.lcd.active() and not self.app.lcd.simulation:
            if manual(self.app) and self.app.control.connected:self.app.control.pause_screen()
            self.detach_usb()
            self.app.lcd.stop()
            return
        if self.usb_ready():return self.prepare_usb(self.catalog.cards[self.choice.card])
        if self.can_begin():
            try:self.begin()
            except Exception as exc:self.app.warn(str(exc))
    def startup(self,now):
        if manual(self.app):return
        if self.direct.leds or self.direct.lcd:
            # Cada transmissor confere o registro do cabo e o dispositivo
            # antes da primeira escrita. A pausa de troca bloqueia o cabo antigo.
            self.direct.advance(self,now,route(self.app.observe.last,now))
            return
        if not (self.auto_lights or self.auto_lcd):return
        if self.swap_dialog:return
        if self.catalog.preparing_swap:
            self.auto_lights=self.auto_lcd=False
            self.status=PAUSE_REASON if self.swap_paused() else 'Controle pela placa. Confira a ligação em Proteção.'
            return
        a=self.app
        hw=a.observe.last
        if now>self.limit or REGISTER.exists():
            self.auto_lights=self.auto_lcd=False
            self.status='Retomada cancelada. Confira a montagem e inicie as saídas pelo painel.'
            return
        if not self.initialized or not self.enabled or not self.catalog.loaded or not a.loaded:return
        if not self.watch.state.valid or cooling_alert(hw) or hw.board!='2 fios' or not hw.services:return
        if self.auto_lights and a.pref.source==0 and route(hw).lights and a.src.status()[0]:
            self.auto_lights=False
            if not a.out.busy():
                try:a.out.start(0)
                except (ValueError,RuntimeError) as exc:self.status=str(exc)
        if self.auto_lcd and lcscreen.available(hw) and self.can_begin(quiet=True):
            self.auto_lcd=False
            if not self.live.busy():
                try:self.begin()
                except Exception as exc:self.status=str(exc)
    def tick(self):
        a=self.app
        if a.exit_after:return
        if self.background and (self.tray.ready or self.tray.failed):
            self.background=False
            if self.tray.ready:a.root.withdraw()
            else:a.plus.reopen()
        for event in self.tray.poll():
            if event=='quit':
                if hasattr(a,'plus') and a.plus.life.goodbye():return
                a.on_close()
                return
            if event=='open':
                a.plus.reopen()
                continue
            if event in ('leds','musica','luna','ajustes','library','recuperacao','perfis','repouso','festas'):
                a.plus.open('galeria' if event=='library' else event)
                continue
            if hasattr(a,'plus') and event in ('quick0','quick1','quick2','forward','back','automatic','hub','eventos',
                                               'lcd+','lcd-','led+','led-','normal'):
                a.plus.event(event)
                continue
            if event in ('protection','nucleo'):
                if a.plus.hub:a.plus.hub.hide()
                self.restore()
                if self.open:self.page.hide()
                a.show(3)
                if event=='nucleo' and (not a.control.active or a.control.connected):
                    if a.observe.last.board=='2 fios' and not self.swap_paused():
                        a.control.toggle()
            if event=='lights':a.start_stop()
            if event=='screen':self.toggle()
            if event=='stop':a.stop_all()
        if self.enabled:
            if self.usb_scene is not None and not self.usb_follows():self.detach_usb()
            if self.ryzen_session is not None:
                if not a.ryzen.busy():self.ryzen_session=None
                elif self.usb_scene is None or self.ryzen_session is not a.lcd.worker:self.detach_usb()
            now=time.monotonic()
            if self.tray.ready:
                ctrl=getattr(a,'control',None)
                resident=getattr(ctrl,'resident',False) is True
                if resident:
                    notice=self.notices.update(a.observe.last,now,simulation=manual(a),
                            resident=True,service_issue=ctrl.service_issue)
                else:notice=self.notices.update(a.observe.last,now,simulation=a.out.mode==2)
                if notice:self.tray.display_notice(notice)
            self.read_selection()
            if self.pending_lcd:self.resume_display(time.monotonic())
            if self.pending_start:self.start_display(time.monotonic())
            self.startup(now)
        if self.page:self.page.tick()
    def stop(self):
        self.pending_lcd=self.pending_start=None
        self.auto_lights=self.auto_lcd=False
        self.direct.stop()
        self.detach_usb()
        self.live.stop()
        self.files.stop()
    def close(self):
        if hasattr(self,'director'):self.director.close()
        self.watch.close()
        if self.page:
            # Ao sair, publicar as cópias já prontas que aguardavam a próxima pintura.
            if not self.files.busy():self.page.receive_imports()
            self.page.close()
        self.tray.close()

