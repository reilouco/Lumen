"""Uso mensurável, avisos do visor e transferência das escolhas visuais."""
from .widgets import *
from . import vault,performance,insights,layers
from .palette_editor import EXAMPLE
from slguard.local import atomic
def formatted(value,unit='',digits=1):
    return '—' if value is None else f'{value:.{digits}f}'.replace('.',',')+unit

class ToolPages:
    def page_jogo(self,key):
        x,y=self.columns()
        g=self.general
        p=self.panel(x,'Ao sair de tela cheia','Resumo do jogo')
        report=self.check(p,'Mostrar um resumo no LCD',g['summary'])
        flags={}
        for k,title in (('fps','FPS médio, quadro mais longo e P99'),('cpu','Pico de temperatura da CPU'),('gpu','Pico de temperatura da GPU')):
            flags['report_'+k]=self.check(p,title,g['report_'+k])
        duration=self.slider(p,'Tempo no visor',g['summary_time'],3,90,' s')
        self.hint(p,'Aguarda pelo menos 5 s fora da tela cheia. O FPS usa o PresentMon só com a opção ativa ou um mostrador que peça esse dado.',373)
        self.buttons(p,('Painel Fluidez',lambda:self.gallery('fluidez')),('Paleta do jogo',lambda:self.gallery('paleta')),compact=True)
        last=self.panel(x,'Última sessão')
        history=self.hint(last,'',380)
        def show():
            r=self.s.sessions.report
            set_text(history,'O resumo fica na memória até você sair do Lumen.' if not r else '\n'.join(r.text().splitlines()[1:]))
        self.every(1000,show)
        def export():
            r=self.s.sessions.report
            op.demand(r,'Ainda não há uma sessão concluída.')
            name=filedialog.asksaveasfilename(parent=self.top,title='Exportar resumo',filetypes=[('Texto','*.txt')],defaultextension='.txt',initialfile=idioma.local('Sessão SL.txt','SL session.txt','Session SL.txt'))
            if name:
                path=Path(name)
                op.demand(path.suffix.lower()=='.txt' and path.resolve()==path and not path.is_symlink(),'Escolha um arquivo de texto.')
                path.write_text(idioma.tr(r.text())+'\n',encoding='utf-8-sig')
                self.say('Resumo exportado.')
        self.btn(last,'Exportar resumo…',export,compact=True)
        p=self.panel(y,'Aviso temporário','Somente no LCD')
        alert=self.check(p,'Ativar aviso visual',g['alerts'])
        options=[(k,v.name) for k,v in paleta.FIELDS.items() if k not in ('clock','uptime')]
        metric=self.choose(p,'Indicador',options,g['metric'])
        a,b=self.split(p)
        threshold=self.entry(a,'Limite ≥',g['threshold'])
        color=self.color(b,'Cor',g['alert_color'])
        hold=self.slider(p,'Persistência da condição',g['hold'],1,120,' s')
        visible=self.slider(p,'Duração máxima',g['duration'],2,60,' s')
        missing=self.check(p,'Avisar também na falta de leitura',g['missing'])
        clear=self.check(p,'Retirar assim que o valor normalizar',g['clear_early'])
        self.hint(p,'Uma ocorrência gera um aviso. Para avisar de novo, a condição precisa mudar. A proteção da CPU continua no Núcleo.',375)
        def save():
            new=dict(summary=report.get(),alerts=alert.get(),metric=metric.get(),hold=hold.get(),duration=visible.get(),
                     missing=missing.get(),threshold=integer(threshold,'limite'),clear_early=clear.get(),
                     summary_time=duration.get(),alert_color=color.get(),**{k:v.get() for k,v in flags.items()})
            self.update_general(new)
        self.btn(p,'Salvar resumo e aviso',save,True)
        self.line(p)
        amd=self.label(p,'Dados da Radeon',15,TEXT,True)
        numbers=self.hint(p,'VRAM, ponto quente e potência do chip também estão disponíveis em Camadas e na Paleta do jogo.',366)
        def amd_values():
            v=self.a.input_values(panel=0,fields=('hot','watts','vram'))
            set_text(numbers,'VRAM   '+formatted(v.vram,' MB',0)+'   ·   Hotspot   '+formatted(v.hot,' °C',0)+'   ·   Chip   '+formatted(v.watts,' W',0))
        def once():
            if not self.s.enabled:return self.say('Amostra de hardware desativada neste ambiente.',SOFT)
            amd_values();self.later_on(730,amd_values);self.later_on(1730,amd_values)
        self.btn(p,'Ler a Radeon uma vez',once,compact=True)
    def page_diagnostico(self,key):
        a=self.a;meter=self.s.meter
        meter.reset()
        from .service_usage import ServiceUsage
        service=ServiceUsage()
        self.disposers.append(service.close)
        x,y=self.columns((10,11))
        info=self.panel(x,'Caminho da cor e do LCD','Agora')
        rows=[]
        for title in ('Artemis  /  entrada','Cliente  /  quadros enviados','Receptor  /  lotes confirmados','Quadros nos lotes','USB  /  quadros do visor','USB  /  respostas'):
            l,r=self.split(info,(7,3),top=1,bottom=3)
            self.label(l,title,14,SOFT)
            rows.append(self.label(r,'—',14,GREEN,True,anchor='e'))
        self.line(info)
        cache=self.label(info,'',14,TEXT,True,wrap=360)
        self.hint(info,'O receptor confirma lotes. Esses contadores não medem a frequência física dos LEDs. Uma cor estável pode dispensar novos envios.',374)
        status=self.panel(x,'Pausas e recuperação')
        note=self.hint(status,'',368)
        reg=self.hint(status,'',372,tone=WARM)
        channels=self.hint(status,'',368)
        def retry():
            self.s.retry();self.say(self.s.notes)
        self.buttons(status,('Retomar LCD',retry),('Ver proteção',lambda:self.go_home(3)))
        self.hint(status,'Se o envio falhar, o Lumen tenta retomar a cena no mesmo visor. As tentativas ficam mais espaçadas até a conexão voltar. Uma pausa manual é respeitada.',367)
        used=self.panel(y,'Consumo no PC')
        for col,text in zip(self.split(used,(4,3,3)),('PROCESSO','CPU','MEMÓRIA')):
            self.label(col,text,12,FAINT,True)
        cells=[]
        for i in range(6):
            parts=self.split(used,(4,3,3))
            cells.append([self.label(p,'',14,TEXT if k==0 else GREEN,True,bottom=3) for k,p in enumerate(parts)])
        self.hint(used,'CPU total do PC por processo e memória em uso. Traço indica dado ausente. ¹ Contadores do Windows, fora do custo da cena.',369)
        self.line(used,3,6)
        self.label(used,'Cenas observadas nesta sessão',14,TEXT,True)
        history=self.listbox(used,3)
        f=self.panel(y,'Limite do LCD')
        a1,a2=self.split(f,(3,2))
        selection=self.choose(a1,'Aplicar em',[('','Padrão para o LCD'),*self.cards()],key or self.d.choice.card,lambda:load())
        rate=self.choose(a2,'Quadros/s',[],None)
        def load():
            k=selection.get()
            active=self.conf['rates'].get(k,0) if k else self.general['fps']
            rate.options(([(0,'Herdar')] if k else [])+[(5,'5   ·   mínimo'),(10,'10   ·   leve'),(12,'12   ·   médio'),(15,'15   ·   fluido')],active)
        def save():
            k=selection.get()
            if k:self.commit(op.tweak(self.conf,'rates',k,rate.get() or None),refresh=False)
            else:self.update_general(dict(fps=rate.get()))
        self.btn(f,'Salvar limite do LCD',save,True)
        self.hint(f,'O ajuste vale só para o visor. A cadência do Artemis e dos LEDs continua independente.',396)
        load()
        def render():
            now=time.monotonic()
            values,speeds,label,rate_in,pause=meter.sample(a,now)
            service.fill(values,getattr(a.out,'session_pid',None),now)
            points=(rate_in,*speeds) if speeds else (rate_in,None,None,None,None,None)
            for cell,n in zip(rows,points):set_text(cell,formatted(n,' /s'))
            for n,row in enumerate(cells):
                k,cpu,ram=values[n] if n<len(values) else ('',None,None)
                for cell,text in zip(row,(k,formatted(cpu,'%',3) if k else '',formatted(ram,' MiB') if k else '')):set_text(cell,text)
            set_text(cache,crop(label,68))
            msg=('Última pausa    '+formatted(pause[0],' s')+'\n'+crop(pause[1],116) if pause else 'Sem pausa registrada nesta sessão.')
            if self.s.lcd_attempts:
                msg+='\nLCD  ·  '+str(self.s.lcd_recovered)+' retomadas  /  '+str(self.s.lcd_attempts)+' tentativas'
            if self.s.pending and self.s.lcd_request and not a.control.screen_pending and self.s.g['recover'] and not a.lcd.user_stop:
                msg+='\nNova tentativa em '+str(max(1,round(self.s.pending-now)))+' s'
            set_text(note,msg)
            kb=self.s.keyboard
            counters=self.s.mix.continuity if self.s.mix.ack else None
            parts=[]
            if counters:
                held,lost,conflicts=counters
                parts.append(idioma.join('Artemis   ·   ',str(held),' quadros preservados   /   ',str(lost),' interrupções'))
                if conflicts:parts.append(idioma.join('Atualizações de mapa adiadas   ·   ',str(conflicts)))
            if kb.enabled:
                parts.append(idioma.join('Teclado','   ·   ',kb.status))
                if kb.reconnections:parts.append(idioma.join('Reconexões do teclado   ·   ',str(kb.reconnections)))
            set_text(channels,idioma.verbatim('\n'.join(parts)))
            issue=getattr(a.renderer.stylist,'error','') or getattr(getattr(a.src,'optics',None),'failed','') or getattr(a.game_meter,'error','')
            failure=a.lcd.detail if a.lcd.status=='Tela suspensa' else ''
            set_text(reg,failure or issue or self.s.notes or a.lcd.status,WARM if issue or failure else GREEN)
            text=[]
            for (scene,method,fps),(n,t,total,high) in reversed(meter.rows.items()):
                card=self.c.cards.get(scene)
                if card and t>0:text.append(crop(card.caption,17)+'   ·   '+str(fps)+'   ·   '+formatted(total/t,'%',3)+'   ·   '+formatted(high,' MiB',0))
            if not text:text=['Aguardando uma segunda amostra…']
            if tuple(map(idioma.tr,text))!=history.get(0,'end'):
                scroll=history.yview();history.delete(0,'end')
                for msg in text:history.insert('end',msg)
                if scroll:history.yview_moveto(scroll[0])
        self.every(1250,render)
        self.disposers.append(meter.reset)
    def apply_tune(self,tune,light):
        a=self.a
        old=a.pref
        a.pref=replace(old,tune=tune,lcd_light=light)
        for ctrl,v in zip(a.sliders,(tune.level,tune.red,tune.green,tune.blue,round(tune.gamma*100))):ctrl.set(v)
        for ctrl,v in zip(a.swaps,(tune.swap,tune.flip,tune.opposite,tune.light)):ctrl.set(v)
        a.samples.current(tune.sampling);a.lcd_light.current(light//25)
        a.change_tune();a.change_light()
        if self.s.enabled:a.pref.save()
        self.s.saved_key=None
    def restore_result(self,result,revision,section='backup'):
        try:return self._restore_result(result,revision,section)
        finally:vault.release(result[0])
    def _restore_result(self,result,revision,section):
        from . import portavel as transfer,arquivo as ar
        prepared,tune=result
        c=self.c;a=self.a
        op.demand(c.revision==revision,'A biblioteca mudou. Confira a cópia novamente antes de continuar.')
        op.demand(not self.d.files.busy(),'Aguarde a importação de mídias.')
        old=a.pref
        before=vault.validate(vault.visual(c),c.root)
        growth=self.s.life.growth
        director=self.d.director
        progress=getattr(prepared,'_progress',None)
        positions=getattr(prepared,'_positions',None)
        before._progress=growth.record() if progress is not None else None
        before._positions=transfer.positions(c,director) if positions is not None else None
        transfer.check_destination(c,growth,prepared)
        def finish():
            try:
                if tune:self.apply_tune(*tune)
                if positions is not None:ar.save_aux(c.root,ar.LISTS,positions)
                transfer.install_progress(c,growth,progress)
            except Exception:
                # A volta também inclui a calibração, o mascote e as posições das listas.
                failures=[]
                actions=[lambda:vault.commit(c,before)]
                if tune:actions.append(lambda:self.apply_tune(old.tune,old.lcd_light))
                if positions is not None:actions.append(lambda:ar.save_aux(c.root,ar.LISTS,before._positions))
                if progress is not None:actions.append(lambda:transfer.install_progress(c,growth,before._progress))
                for action in actions:
                    try:action()
                    except Exception as exc:failures.append(exc)
                if failures:raise ValueError('Falha ao voltar a uma das cópias. Confira Configurações › Recuperação.') from failures[0]
                raise
        changed=vault.visual(before)!=vault.visual(prepared)
        vault.commit(c,prepared,after=finish)
        self.last_transfer=(c.revision,before,(old.tune,old.lcd_light) if tune else None)
        if positions is not None:
            director.restore()
            director.checkpoint=deepcopy(positions)
        if positions is not None or before.studio['lists']!=prepared.studio['lists']:
            director.queues.clear()
        if progress is not None:self.s.life.next=0.
        if changed or tune or positions is not None:
            director.hold=None
            self.publish()
        else:
            self.a.renderer.notify()
        self.open(section)
        self.say('Dados restaurados. A inicialização do Windows e o controle da fan foram preservados.')
    def page_backup(self,key):
        from .pages_transferencia import build
        return build(self)
