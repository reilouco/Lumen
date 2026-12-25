"""Configuração do alerta global. A amostra só existe na memória da sessão."""
from .widgets import *
from . import termico as th,termico_art as art

class ThermalPages:
    def page_termico(self,key=None):
        s=self.s
        watch=s.heat
        g=th.config(self.general)
        left,right=self.columns((11,10))
        panel=self.panel(left,'Quando avisar','Temperatura',pad=14)
        inputs={}
        inputs['enabled']=self.check(panel,'Ativar alerta nos LEDs e no LCD',g['enabled'])
        inputs['source']=self.choose(panel,'Disparar por',th.SOURCES,g['source'],lambda:update())
        row=self.split(panel,(1,1,1))
        for col,k,title in zip(row,('cpu','gpu','delay'),('CPU  ·  °C','GPU  ·  °C','Espera  ·  s')):
            inputs[k]=self.entry(col,title,g[k])
        help_=self.hint(panel,'',415,bottom=4)
        self.line(panel,5,7)
        self.label(panel,'Voltar à cena atual',16,TEXT,True,bottom=1)
        x,y=self.split(panel)
        inputs['margin']=self.entry(x,'Queda abaixo do limite  ·  °C',g['margin'])
        inputs['cool']=self.entry(y,'Manter a queda por  ·  s',g['cool'])
        recovery=self.hint(panel,'',415,bottom=2)
        inputs['wake']=self.check(panel,'Permitir o alerta durante o repouso programado',g['wake'])
        live=self.panel(left,'Leituras atuais',pad=14)
        readout=self.label(live,'',17,GREEN,True)
        note=self.hint(live,'',414,bottom=1)
        self.hint(live,'O alerta usa °C mesmo se sua cena mostrar uso em %. A curva da fan continua no Núcleo.',414,top=6,bottom=0)
        panel=self.panel(right,'Fan, memórias, fita e LCD','Prévia',pad=14)
        view=self.canvas(panel,224,224,CARD)
        xx,yy=self.split(panel,(3,2))
        inputs['effect']=self.choose(xx,'Efeito nos LEDs e no aro',th.EFFECTS,g['effect'],lambda:update())
        inputs['color']=self.color(yy,'Cor',g['color'],lambda:update())
        xx,yy=self.split(panel,(3,2),top=5)
        inputs['level']=self.slider(xx,'Pico nos LEDs',g['level'],10,100)
        ticks=sorted(set((12,16,20,24,30,40,50,60,g['period'])))
        inputs['period']=self.choose(yy,'Ciclo',[(t,('%.1f s'%(t/10)).replace('.',',')) for t in ticks],g['period'])
        status=self.hint(panel,'',382,bottom=5)
        marks={'start':None,'hits':0,'count':0,'lcd':False,'last':None,'was':False,'replies':0,'draft':None}
        def settings():
            fields={k:v.get() for k,v in inputs.items()}
            for k,name in [('cpu','CPU'),('gpu','GPU'),('delay','duração'),('margin','queda'),('cool','retorno')]:
                fields[k]=integer(inputs[k],name)
            return th.validate(fields)
        def output(now):
            s.plan(now)
            s.mix.tick(s,now)
        def stop():
            if watch.demo:
                watch.cancel()
                if not s.closed:output(time.monotonic())
        def save():
            cfg=settings()
            stop()
            self.update_general(dict(thermal=cfg),'Alerta térmico salvo.' if cfg['enabled'] else 'Alerta térmico desativado.')
            now=time.monotonic()
            if s.enabled:watch.tick(self.a,cfg,now)
            output(now)
            update()
        def demo():
            if watch.demo:
                stop();update()
                return
            cfg=settings()
            now=time.monotonic()
            op.demand(watch.start_demo(cfg,now),'O alerta real já está ativo. Espere a temperatura baixar.')
            marks.update(start=now,hits=0,count=0,lcd=False,replies=self.a.lcd.replies,draft=cfg)
            s.mix.colors=None
            output(now)
            update()
        run,apply=self.buttons(panel,('Testar por 6 s',demo),('Salvar alerta',save,True))
        self.thermal_form=dict(inputs=inputs,save=save,demo=demo,marks=marks,status=status)
        self.disposers.append(stop)
        def update():
            now=time.monotonic()
            a=self.a;heat=watch.current
            mode=inputs['source'].get()
            for k in th.SENSORS:
                field=inputs[k].widget
                option='normal' if k in th.sensors(mode) else 'disabled'
                if field.cget('state')!=option:field.configure(state=option,disabledbackground=CARD,disabledforeground=FAINT)
            cycle=inputs['period'].widget
            state='disabled' if inputs['effect'].get()=='solid' else 'readonly'
            if str(cycle.cget('state'))!=state:cycle.configure(state=state)
            cfg=th.config(s.g)
            names=th.sensors(cfg['source'])
            values=watch.values
            def measured(k):
                return k.upper()+'   '+(f'{values[k]:.0f} °C' if values[k] is not None else '—')
            active=cfg['enabled']
            set_text(readout,'      /      '.join(map(measured,names)) if active else 'Monitoramento desativado',GREEN if active else SOFT)
            if watch.real:msg='Resfriando' if watch.real.cooling else watch.real.title
            elif watch.demo:msg='Teste visual com valores simulados. Os sensores continuam em uso.' if active else 'Teste com valores simulados.'
            elif not active:msg='Ative e salve para acompanhar a temperatura.'
            else:
                pending=[k.upper() for k in names if values[k] is None]
                hot=[k.upper() for k in names if watch.points[k].hot is not None]
                if pending:msg='Aguardando leitura de '+' e '.join(pending)+'.'
                elif hot:msg='No limite · '+' e '.join(hot)+' · aguardando a condição.'
                else:msg='Monitorando · '+dict(th.SOURCES)[cfg['source']]+' · '+str(cfg['delay'])+' s'
            set_text(note,msg)
            testing=watch.demo is not None
            if marks['was']!=testing:
                run.configure(text='Encerrar teste' if testing else 'Testar por 6 s')
                marks['was']=testing
            try:draft=settings()
            except ValueError as exc:
                set_text(help_,str(exc),WARM)
                return
            key=(tuple(draft.values()),heat)
            if key!=marks['last'] or heat and heat.effect!='solid':
                marks['last']=key
                # A prévia fica quieta durante a edição. O movimento só começa no teste ou no disparo real.
                shown=heat or th.example(draft,now)
                self.picture(view,art.draw(shown,now),224)
            set_text(help_,{'cpu':'A CPU precisa atingir o limite pelo tempo indicado.',
                            'gpu':'A GPU precisa atingir o limite pelo tempo indicado.',
                            'any':'Cada sensor conta seu próprio tempo. Basta um atingir o limite e permanecer nele ou acima.',
                            'both':'Os dois precisam permanecer juntos no limite ou acima pelo tempo indicado.'}[mode],SOFT)
            who=[k.upper()+' ≤ '+str(draft[k]-draft['margin'])+' °C' for k in th.sensors(mode)]
            bounds=idioma.tr(' ou ' if mode=='both' else ' e ').join(who)
            text='Cada sensor volta separadamente. ' if mode=='any' else ''
            if mode=='any' and draft['cpu']==draft['gpu']:
                bounds='Até '+str(draft['cpu']-draft['margin'])+' °C'
            set_text(recovery,text+bounds+' por '+str(draft['cool'])+' s.')
            if testing:
                ack=s.mix.ack
                if ack and ack.flags&10==10 and s.mix.colors and now-watch.demo.start>.35:
                    marks['count']=max(marks['count'],ack.count)
                    color=s.mix.colors[0]
                    rgb=bytes.fromhex(color[1:])
                    target=watch.demo.rgb
                    scale=max(rgb)/max(target)
                    if color!='#141624' and scale>0 and all(abs(x-scale*y)<3 for x,y in zip(rgb,target)):
                        marks['hits']=max(marks['hits'],s.mix.colors.count(color))
                if (a.lcd.active() and not a.lcd.simulation and a.lcd.replies>marks['replies']
                        and a.lcd.confirmed_scene==(a.pref.scene,a.renderer.revision) and a.renderer.thermal is watch.demo):
                    marks['lcd']=True
                text=f"Teste · faltam {max(1,math.ceil(th.DEMO_SECONDS-(now-watch.demo.start)))} s"
            elif watch.real:text='O aviso real tem prioridade sobre o teste.'
            elif marks['draft']==draft:
                leds=str(marks['hits'])+' LEDs no Artemis' if marks['hits'] else 'Cor sem confirmação'
                text='Teste encerrado · '+leds+(' · LCD respondeu' if marks['lcd'] else ' · LCD sem confirmação')
            else:text='Teste sem aquecer o PC. A cena volta automaticamente.'
            set_text(status,text)
        self.every(240,update)
