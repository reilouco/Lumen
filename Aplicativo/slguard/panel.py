"""Painel local. Abrir a janela só consulta os programas presentes."""
from __future__ import annotations
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
from slstudio import ui_local as tk,idioma
from slstudio.ui_local import messagebox
from .charts import BG,PANEL,FIELD,HOVER,FG,SOFT,TEAL,AMBER,EDGE,BLUE,CORAL,draw_curve,history
from .preview import format_number as num, simulate
from .policy import curve, valid
from .board import archive, evaluate, invalidate_report, read_report, save_report
from .xpert import inspect as inspect_xpert
from .curve_page import CurvePage
from . import telemetry
from .local import (STATE, REGISTER, RESULT, OUT, live_lc, observe, public,
                    get_binding, PROFILE)
from .windows import service_state, present_devices, radio_inventory
from .session import last_evidence, PanelPulse, approval_id
from .isolated import supervised
from .evidence import load_trace, graph_rows

HELP=OUT/'Guia SL LCD Controle.html'
POCKET=OUT/'SL LCD - Guia de bolso.pdf'


class App:
    def __init__(self,root,*,refresh=True,ratio=None):
        self.root=root
        idioma.startup()
        r=min(root.winfo_fpixels('1i')/96, (root.winfo_screenheight()-96)/722,
              (root.winfo_screenwidth()-60)/920,1.7)
        self.ratio=ratio or max(.76,r)
        self.q=lambda x:max(1,round(self.ratio*x))
        q=self.q
        self.callbacks=queue.SimpleQueue()
        self.pulse=PanelPulse()
        self.stop=threading.Event()
        self.shutdown=threading.Event()
        self.hold_read=threading.Event()
        self.closing=False
        self.mode=None
        self.alarm_seen=False
        self.page=0
        self.scenario=0
        self.devices=None
        self.celsius=None
        self.sample_time=0
        self.last_rx=None
        self.session_seen=0
        self.board=REGISTER.exists()
        self.hw={}
        self.observed=None
        self.report_window=None
        self.path=None
        self._evidence()
        root.title(idioma.tr('SL LCD  ·  Controle térmico'))
        root.configure(bg=BG)
        root.geometry(f'{q(914)}x{q(710)}')
        root.minsize(q(884),q(690))
        root.protocol('WM_DELETE_WINDOW',self.finish)
        self.main=self.box(root)
        self.main.pack(fill='both',expand=True,padx=q(25),pady=q(18))
        head=self.box(self.main)
        head.pack(fill='x')
        title=self.box(head)
        title.pack(side='left')
        self.label(title,'SL LCD   /   Controle térmico',25,FG,True).pack(anchor='w')
        self.label(title,'CPU AMD ou Intel    ·    SL Wireless LCD 120',13,SOFT).pack(anchor='w',pady=(q(3),0))
        self.button(head,'Guia',self.help).pack(side='right',padx=(q(12),0))
        self.check_button=self.button(head,'Conferir controle',self.handover,FIELD,TEAL,13)
        self.check_button.pack(side='right',padx=(q(10),0))
        self.badge=self.label(head,'  SOMENTE LEITURA  ',12,TEAL,True,FIELD)
        self.badge.pack(side='right',ipady=q(6))
        self.nav=self.box(self.main)
        self.nav.pack(fill='x',pady=(q(18),q(14)))
        self.pages=[]
        self.tabs=[]
        for i,k in enumerate(['Visão geral','Rotação e sensor','Novo cabo 4+2','Ensaios e falhas','Após a troca']):
            btn=self.button(self.nav,k,lambda j=i:self.show(j),BG,SOFT)
            btn.pack(side='left',padx=(0,q(6)))
            self.tabs.append(btn)
        self.tabs[4].pack_configure(before=self.tabs[3])
        self.stop_button=self.button(self.nav,'Encerrar sessão',self.cancel,CORAL,BG)
        foot=self.box(self.main)
        foot.pack(side='bottom',fill='x',pady=(q(10),0))
        self.dot=self.label(foot,'●',14,SOFT)
        self.dot.pack(side='left',padx=(0,q(6)))
        self.notice=self.label(foot,'Consultando o estado atual…',13,SOFT,wrap=814)
        self.notice.pack(side='left')
        self.deck=self.box(self.main)
        self.deck.pack(fill='both',expand=True)
        for build in (self.overview,self.controls,self.cable,self.tests):
            p=self.box(self.deck)
            self.pages.append(p)
            build(p)
        self.pages.append(self.box(self.deck))
        self.follow=CurvePage(self,self.pages[4])
        self.follow.sync(REGISTER)
        self.follow.service(None)
        self.restore_board()
        self.show(0)
        self._gates()
        if refresh:
            threading.Thread(target=self.worker,daemon=True,name='Leitura SL').start()
            self.root.after(70,self.drain)

    def box(self,parent,bg=None,**kw):
        return tk.Frame(parent,bg=bg or parent['bg'],bd=0,highlightthickness=0,**kw)

    def label(self,parent,text,size=14,color=FG,bold=False,bg=None,wrap=0):
        kw={'wraplength':self.q(wrap)} if wrap else {}
        return tk.Label(parent,text=text,font=('Segoe UI',-self.q(size),'bold' if bold else 'normal'),
            fg=color,bg=bg or parent['bg'],bd=0,highlightthickness=0,padx=0,pady=0,anchor='w',
            justify='left',**kw)

    def button(self,p,title,cmd,bg=FIELD,fg=FG,size=14):
        return tk.Button(p,text=title,command=cmd,bg=bg,fg=fg,activebackground=HOVER,
            activeforeground=FG,relief='flat',bd=0,highlightthickness=0,
            font=('Segoe UI',-self.q(size),'bold'),cursor='hand2',disabledforeground='#788aa6',
            padx=self.q(15),pady=self.q(8))

    def panel(self,p,px=18,py=15,**kw):
        return self.box(p,PANEL,padx=self.q(px),pady=self.q(py),**kw)

    def section(self,p,title):
        self.label(p,title,12,TEAL,True).pack(anchor='w',pady=(0,self.q(5)))

    def paragraph(self,p,txt,width,color=SOFT,top=6,size=14):
        k=self.label(p,txt,size,color,False,wrap=width)
        k.pack(anchor='w',pady=(self.q(top),0))
        return k

    def show(self,n):
        self.page=n
        if n==4:self.follow.sync(REGISTER)
        for i,p in enumerate(self.pages):
            p.pack_forget()
            self.tabs[i].configure(bg=FIELD if i==n else BG,fg=TEAL if i==n else SOFT)
        self.pages[n].pack(fill='both',expand=True)
        self.root.after_idle(self.repaint)

    def overview(self,p):
        q=self.q
        top=self.box(p)
        top.pack(fill='x')
        self.figures=[]
        self.sources=[]
        for n,t in enumerate(('PROCESSADOR','ROTAÇÃO DA SL','PWM DA SL')):
            top.columnconfigure(n,weight=1,uniform='stats')
            panel=self.panel(top,17,12)
            panel.grid(row=0,column=n,sticky='nsew',padx=(0,q(10) if n<2 else 0))
            self.label(panel,t,12,SOFT,True).pack(anchor='w')
            value=self.label(panel,'—',26,FG,True)
            value.pack(anchor='w',pady=q(3))
            note=self.label(panel,'Aguardando leitura',12,SOFT)
            note.pack(anchor='w')
            self.figures.append(value)
            self.sources.append(note)
        bottom=self.panel(p,17,12)
        bottom.pack(side='bottom',fill='x',pady=(q(10),0))
        self.label(bottom,'Se o computador travar',15,AMBER,True).pack(anchor='w')
        self.paragraph(bottom,'O Windows pode parar de enviar comandos. A curva da placa pode continuar funcionando com o cabo 4+2, mas ela não detecta um travamento. Forçar 100% nessa situação exige proteção externa.',810,top=3)
        row=self.box(p)
        row.pack(fill='both',expand=True,pady=(q(10),0))
        side=self.panel(row,17,16,width=q(289))
        side.pack(side='right',fill='y',padx=(q(10),0))
        side.pack_propagate(False)
        self.section(side,'CONEXÕES')
        self.route_label=self.label(side,'Cabo original',18,FG,True)
        self.route_label.pack(anchor='w')
        self.route_text=self.paragraph(side,'AIO_PUMP alimenta a fan. O cabo do dongle está no CPU_FAN.',245,top=5)
        self.usb=self.paragraph(side,'Verificando dispositivos USB…',245,BLUE,10,13)
        self.button(side,'Ver troca do cabo',lambda:self.show(2),FIELD,FG,13).pack(anchor='w',side='bottom',pady=(q(6),0))
        self.xpert=self.paragraph(side,'',245,SOFT,8,13)
        self.health=self.paragraph(side,'',245,AMBER,7,12)
        chart=self.panel(row,16,12)
        chart.pack(side='left',fill='both',expand=True)
        tt=self.box(chart)
        tt.pack(fill='x')
        self.curve_title=self.label(tt,'Proposta para o Q-Fan 4+2',17,FG,True)
        self.curve_title.pack(side='left')
        self.preview=self.label(tt,'Sem leitura',13,AMBER,True)
        self.preview.pack(side='right')
        self.plot=tk.Canvas(chart,bg=PANEL,highlightthickness=0,bd=0,height=q(152),width=q(420))
        self.plot.pack(fill='both',expand=True,pady=(q(6),0))
        self.plot.bind('<Configure>',lambda e:self.repaint())
        self.curve_caption=self.label(chart,'',12,SOFT,wrap=505)
        self.curve_caption.pack(anchor='w')

    def controls(self,p):
        q=self.q
        intro=self.panel(p,17,12)
        intro.pack(fill='x')
        self.label(intro,'Rotação fora do Studio',18,FG,True).pack(anchor='w')
        self.paragraph(intro,'Este painel acompanha leituras e registra a troca de cabo. Nenhum botão muda o PWM, a BIOS ou os serviços do L-Connect.',803,top=4)
        self.actions={}
        for tag,title,when,bt,action in [
          ('cabo','Cabo original · L-Connect','Mantenha o dongle e o L-Connect ativos. O Artemis pode definir duas cores pelo serviço da Lian Li. A rotação continua no L-Connect.','Ver leituras',lambda:self.show(0)),
          ('placa','Receptor 4+2 · Q-Fan','Valide o CPU_FAN na UEFI sem o dongle. Depois, o LCD usa o próprio USB. Os 40 LEDs externos ainda precisam do transmissor.','Validar o 4+2',lambda:self.show(2)),
          ('sensor','Temperatura independente','O Windows pedirá autorização para medir a CPU. A leitura é temporária e não envia comandos ao motor.','Ler só a CPU',lambda:self.start('sensor'))]:
            block=self.panel(p,17,12)
            block.pack(fill='x',pady=(q(9),0))
            btn=self.button(block,bt,action)
            btn.pack(side='right',padx=(q(9),0))
            self.actions[tag]=btn
            self.label(block,title,16,FG,True).pack(anchor='w')
            self.paragraph(block,when,610,SOFT,4,13)
        low=self.box(p)
        low.pack(fill='x',pady=(q(12),0))
        self.control_note=self.paragraph(low,'',817,AMBER,1,13)
        self.session_note=self.paragraph(low,'',817,SOFT,4,13)

    def cable(self,p):
        q=self.q
        row=self.box(p)
        row.pack(fill='both',expand=True)
        left=self.panel(row,18,16)
        left.place(x=0,y=0,relwidth=.51,relheight=1)
        self.section(left,'INSTALAÇÃO • COM O PC DESLIGADO DA TOMADA')
        self.label(left,'Receptor de quatro fios',19,FG,True).pack(anchor='w')
        for label,tx in [
          ('1    CPU_FAN  ·  principal','Use os quatro fios do novo receptor no lugar do cabo de rotação do dongle. Mantenha PWM, alerta de RPM e Full Speed para o primeiro teste.'),
          ('2    Auxiliar e USB da tela','Use os dois fios extras se faltar alimentação, conforme o manual. O USB do LCD é separado. Não altere a tensão do AIO_PUMP.'),
          ('3    Quando retirar o dongle','Primeiro confira o controle na UEFI. Depois, com o PC desligado, retire só o USB do dongle e repita o teste. Não desfaça o pareamento.')]:
            self.label(left,label,14,BLUE,True).pack(anchor='w',pady=(q(12),0))
            self.paragraph(left,tx,388,SOFT,3,13)
        self.profile_btn=self.button(left,'Registrar instalação 4+2',self.change_board,FIELD,FG,13)
        self.profile_btn.pack(side='bottom',anchor='w',pady=(q(5),0))
        if POCKET.is_file():
            self.button(left,'Guia de bolso em PDF',lambda:os.startfile(str(POCKET)),
                        FIELD,TEAL,13).pack(side='bottom',anchor='w',pady=(q(5),0))
        right=self.panel(row,18,16)
        right.place(relx=.525,y=0,relwidth=.475,relheight=1)
        self.section(right,'VERIFICAÇÃO MANUAL NA UEFI')
        self.label(right,'Funciona sem o dongle?',18,FG,True).pack(anchor='w')
        self.paragraph(right,'Leia o guia primeiro. Anote os valores estáveis. Pare se a CPU atingir 65 °C, a ventoinha parar ou o sinal de RPM sumir.',358,SOFT,5,13)
        self.edits=[]
        for cap in ['Full Speed  ·  RPM','75% PWM  ·  RPM','Volta a 100%  ·  RPM','Partida a frio a 100%  ·  RPM','Maior temperatura  ·  °C']:
            line=self.box(right)
            line.pack(fill='x',pady=(q(7),0))
            self.label(line,cap,13).pack(side='left')
            edit=tk.Entry(line,bg=FIELD,fg=FG,insertbackground=TEAL,justify='center',relief='flat',
                          bd=q(2),width=10,font=('Consolas',-q(14)))
            edit.pack(side='right')
            self.edits.append(edit)
        self.checked=tk.BooleanVar(value=False)
        tk.Checkbutton(right,text='Conferi a hélice e o PWM direto na UEFI, sem o dongle e sem o L-Connect.',
            variable=self.checked,bg=PANEL,fg=SOFT,activebackground=PANEL,activeforeground=FG,
            selectcolor=FIELD,justify='left',anchor='w',wraplength=q(309),padx=0,bd=0,highlightthickness=0,
            font=('Segoe UI',-q(13))).pack(anchor='w',pady=q(10))
        self.evaluate_btn=self.button(right,'Conferir leituras',self.verify_board,FIELD,FG,13)
        self.evaluate_btn.pack(anchor='w')
        self.board_note=self.paragraph(right,'Esses dados não comprovam a resposta a um travamento.',354,AMBER,8,13)
        for field in self.edits:
            field.bind('<KeyRelease>',self.changed_entry)
        self.checked.trace_add('write',self.changed_entry)

    def tests(self,p):
        q=self.q
        self.test_tabs=[]
        b=self.box(p)
        b.pack(fill='x',pady=(0,q(9)))
        for j,text in enumerate(['Proteção real','Curva real','Sem sensor','Sem RPM','Sem rádio','Calor','Suspensão','Sem painel']):
            button=self.button(b,text,lambda i=j:self.show_scenario(i),FIELD,SOFT,12)
            button.pack(side='left',padx=(0,q(5)))
            self.test_tabs.append(button)
        content=self.panel(p,18,14)
        content.pack(fill='both',expand=True)
        self.test_title=self.label(content,'',18,FG,True)
        self.test_title.pack(anchor='w')
        legend=self.box(content)
        legend.pack(fill='x',pady=(q(4),0))
        self.label(legend,'●   Rotação da fan',13,BLUE,True).pack(side='left')
        self.label(legend,'●   PWM solicitado',13,TEAL,True).pack(side='left',padx=q(20))
        self.echo_label=self.label(legend,'',13,CORAL,True)
        self.echo_label.pack(side='left')
        self.legend_caption=self.label(legend,'',12,SOFT)
        self.legend_caption.pack(side='right')
        self.test_plot=tk.Canvas(content,bg=PANEL,highlightthickness=0,bd=0,height=q(152),width=q(650))
        self.test_plot.pack(fill='both',expand=True,pady=q(10))
        self.test_plot.bind('<Configure>',lambda e:self.repaint())
        self.test_desc=self.label(content,'',14,SOFT,wrap=801)
        self.test_desc.pack(anchor='w')
        row=self.box(p)
        row.pack(fill='x',pady=(q(10),0))
        self.button(row,'Abrir registros',self.open_records,FIELD,FG,13).pack(side='left')
        self.label(row,'Somente visualização. As simulações não enviam comandos à fan.',13,SOFT).pack(side='right')
        self.show_scenario(0)

    def show_scenario(self,j):
        self.scenario=j
        for i,b in enumerate(self.test_tabs):
            b.configure(bg=HOVER if i==j else FIELD,fg=TEAL if i==j else SOFT)
        self.hist=[]
        self.mark=None
        self.echo_label.configure(text='- -   PWM lido na SL' if j in (0,1) else '')
        if j==0:
            rows=self.data
            self.legend_caption.configure(text='Leituras diretas do receptor')
            if rows:
                self.hist=graph_rows(rows)
                self.mark=next((float(x['segundos']) for x in rows if 'omitido' in x['estado']),None)
            if self.ev and self.ev.mode=='prova':
                ev=self.ev
                title=f'SL sem L-Connect    ·    {num(ev.rpm_peak)} RPM de pico'
                detail=(f'O PWM voltou a 100% em {num(ev.echoed-ev.dropout,3)} s após omitir a leitura da curva. '
                        f'A SL terminou em {num(ev.rpm_last)} RPM. Máxima da CPU de {num(ev.tmax,1)} °C. '
                        'O rádio e o Windows permaneceram ligados.')
            elif rows:
                title='Registro do último ensaio'
                detail='Não há uma validação completa da curva e da proteção. Confira o CSV antes de iniciar um novo ensaio.'
            else:
                title='Nenhum ensaio disponível'
                detail='Você pode examinar as simulações acima sem interagir com o hardware.'
        elif j==1:
            self.legend_caption.configure(text='Leituras diretas do receptor')
            self.hist=self.profile_plot
            title='Teste da curva em repouso'
            detail='Não há dados de uma sessão limitada com o perfil normal.'
            if self.hist:
                status=self.profile_meta
                title+='    ·    '+('concluído' if status.get('confirmed') else 'interrompido')
                t,r,p,e=self.hist[-1]
                detail=(f'Última leitura aos {num(t,3)} s. Giro de {num(r)} RPM, pedido de {num(p)}% e leitura de {num(e,1)}%. ')
                if status.get('alert'):detail+=str(status['alert'])[:105]+'. '
                if status.get('restored') is True:detail+='Retorno à curva do L-Connect confirmado.'
                if status.get('confirmed'):
                    self.mark=next((x[0] for x in self.hist if x[0]>=26 and x[2]==100),None)
        else:
            case=('sensor','rpm','radio','calor','suspensao','painel')[j-2]
            rows=simulate(case)
            self.hist=[(x['segundos'],x['rpm'],x['pwm']) for x in rows]
            self.mark=None if case=='calor' else 34 if case=='painel' else 32
            title=('Temperatura indisponível','Sem retorno de rotação','Sem comunicação com o rádio',
                   'CPU acima de 70 °C','Pausa longa no Windows','A janela parou de responder')[j-2]
            self.legend_caption.configure(text='Simulação • RPM ilustrativas')
            detail=('O controle pede o máximo e bloqueia novas reduções de giro até reiniciar a sessão.',
                'O pedido sobe a 100%. Se a hélice parou fisicamente, um comando pode não fazê-la voltar a girar.',
                'O programa pede o máximo, mas o receptor está inacessível. A rotação passa a ser desconhecida.',
                'O alvo atinge 100% a 70 °C. No modo por rádio, só volta a descer quando cai para 65 °C e passa o tempo de espera.',
                'O programa só percebe o intervalo quando volta a executar. Durante um congelamento, ele não consegue enviar comandos.',
                'Após dois segundos sem sinal da janela, o controle ativo pede 100% se o Windows e o rádio continuarem funcionando. A proteção fica ativa até encerrar a sessão.')[j-2]
        self.test_title.configure(text=title)
        self.test_desc.configure(text=detail)
        self.repaint()

    def _evidence(self):
        self.data=[]
        self.ev=None
        try:
            meta=json.loads(RESULT.read_text(encoding='utf-8'))
            rows=load_trace(STATE/'sessoes',meta)
            graph_rows(rows)
            self.data=rows
            self.ev=last_evidence(get_binding())
        except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
            pass
        self.profile_plot=[]
        self.profile_meta={}
        try:
            info=json.loads((STATE/'perfil.json').read_text(encoding='utf-8'))
            if info['mode']=='perfil' and info['id']==approval_id(get_binding()):
                self.profile_plot=graph_rows(load_trace(STATE/'sessoes',info))
                self.profile_meta=info
        except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
            pass

    def handover(self):
        if self.mode is not None or self.closing:return
        if self.report_window and self.report_window.winfo_exists():
            self.report_window.lift()
            return
        from . import handover,handover_view
        try:report=handover.inspect(REGISTER,observation=self.observed)
        except (OSError,ValueError,RuntimeError):
            report=handover.Result('inconclusivo','Consulta incompleta','Confira o CPU_FAN na UEFI e os serviços do Windows.',())
        self.report_window=handover_view.show(self,report)

    def _gates(self):
        inactive=self.mode is None
        self.check_button.configure(state='normal' if inactive else 'disabled')
        if not inactive:self.observed=None
        self.follow.sync(REGISTER)
        self.follow.set_busy(not inactive)
        self.actions['sensor'].configure(state='normal' if inactive else 'disabled')
        self.actions['placa'].configure(state='normal' if inactive else 'disabled')
        self.profile_btn.configure(state='normal' if inactive else 'disabled',
                    text='Voltar ao cabo original' if self.board else 'Registrar instalação 4+2')
        self.evaluate_btn.configure(state='normal' if inactive else 'disabled')
        self.route_label.configure(text='Modo placa  ·  4+2' if self.board else 'Original  ·  2 fios')
        self.route_text.configure(text='CPU_FAN recebe os quatro fios. A curva deve ser configurada na UEFI.' if self.board else
                    'AIO_PUMP alimenta a fan. O cabo de rotação do dongle está no CPU_FAN.')
        self.control_note.configure(text=('4+2 registrado. Confirme a curva do Q-Fan e verifique se o Fan Xpert não a substitui no Windows.' if self.board else
                  'Com dois fios, o CPU_FAN recebe o cabo do dongle. A rotação da SL deve ser conferida no receptor.'))
        self.session_note.configure(text='A curva de referência usa a temperatura do processador. Confira o giro no CPU_FAN após instalar o 4+2.')
        if inactive:
            self.health.configure(text='')
            self.stop_button.pack_forget()
            self.badge.configure(text='  MODO PLACA  ' if self.board else '  SOMENTE LEITURA  ',fg=TEAL)
            self.curve_title.configure(text='Referência para a UEFI' if self.board else 'Proposta para o Q-Fan 4+2')
            self.curve_caption.configure(text='Confira o PWM na UEFI. A aba Após a troca compara suas leituras do CPU_FAN.' if self.board else
                    'O L-Connect usa a própria curva em RPM. Aqui você vê o PWM proposto para o novo cabo.')
        else:
            self.stop_button.pack(side='right')
            self.stop_button.configure(state='normal',text='Encerrar sessão')
            self.badge.configure(text='  PREPARANDO  ',fg=AMBER)

    def repaint(self):
        if self.page==0 and hasattr(self,'plot'):
            draw_curve(self.plot,self.celsius,self.q)
        if self.page==3 and hasattr(self,'test_plot'):
            history(self.test_plot,self.hist,self.q,self.mark)

    def state(self,text,color=SOFT):
        self.dot.configure(fg=color)
        self.notice.configure(text=text,fg=color)

    def display(self,temp,rpm,pwm,source):
        self.celsius=temp if valid(temp,5,115) else None
        self.sample_time=time.monotonic()
        pct=pwm*100/255 if valid(pwm,0,255) else None
        values=(num(self.celsius,1)+' °C' if self.celsius is not None else '—',
                num(rpm)+' RPM' if valid(rpm,0,2500) else '—',
                num(pct,1)+'%' if pct is not None else '—')
        for i,fig in enumerate(self.figures):
            fig.configure(text=values[i],fg=CORAL if i==0 and self.celsius and self.celsius>=80 else FG)
        self.sources[0].configure(text=source if self.celsius is not None else 'Sem leitura confiável')
        self.sources[1].configure(text='Retorno do receptor' if rpm is not None else 'Confira na UEFI' if self.board else 'Sem retorno do rádio')
        self.sources[2].configure(text='Valor informado pela SL' if pct is not None else 'Sem telemetria de PWM')
        self.preview.configure(text=f'PWM proposto   {curve(self.celsius)}%' if self.celsius is not None else 'Sem leitura')
        self.repaint()

    def worker(self):
        fan=None
        next_profile=0.
        xp=None
        while not self.shutdown.is_set():
            if self.hold_read.is_set():
                fan=None
                self.shutdown.wait(.3)
                continue
            try:
                if xp is None or time.monotonic()>=next_profile:
                    xp=inspect_xpert()
                    next_profile=time.monotonic()+4.
                link=telemetry.snapshot(present_devices,service_state)
                self.callbacks.put(('hw',dict(link.devices(),xpert=xp)))
                if not link.ready:
                    fan=None
                    self.callbacks.put(('offline',None))
                else:
                    started=time.monotonic()
                    fan=fan or live_lc()
                    data=public(observe(fan))
                    if telemetry.current(link,started,present_devices,service_state):
                        self.callbacks.put(('lc',dict(data,started=started)))
                    else:
                        fan=None
                        self.callbacks.put(('offline',None))
            except Exception:
                fan=None
                self.callbacks.put(('offline',None))
            self.shutdown.wait(1.05)

    def radio_alert(self):
        if not self.alarm_seen and not self.closing:
            self.alarm_seen=True
            self.show(0)
            if self.root.state()=='iconic':self.root.deiconify()
            self.root.bell()

    def expire_rx(self):
        if self.last_rx is None or self.mode not in ('curva','livre'):return
        age=time.monotonic()-self.last_rx
        if 0<=age<=1.2:return
        # Apagar a confirmação mesmo se o painel aparecer depois de uma
        # pausa longa. O comando antigo não é uma nova leitura da hélice.
        self.health.configure(text='RPM sem atualização',fg=CORAL)
        if self.sample_time:
            self.display(None,None,None,'')
            self.sample_time=0
        if 0<=age<=2.:return
        self.badge.configure(text='  SEM RETORNO  ',fg=CORAL)
        self.state('Sem telemetria recente. Confira a refrigeração da CPU imediatamente.',CORAL)
        self.radio_alert()

    def handle(self,e):
        tag=e.get('kind')
        if tag in ('antes','volta','devolvendo'):
            self.last_rx=None
            self.health.configure(text='')
        if tag in ('antes','volta'):
            self.display(e['celsius'],e['rpm'],e['pwm'],'L-Connect')
            self.state('Conferindo o retorno à curva original…' if tag=='volta' else 'Conferindo a SL em repouso…',BLUE)
        elif tag=='autorizacao':
            self.state('Aguardando confirmação do Windows para ProtecaoSL.',AMBER)
        elif tag=='preparo':
            self.state('Conferindo o sensor antes de liberar o rádio. Mantenha o PC em repouso.',BLUE)
            self.display(e['celsius'],None,None,'CPU  ·  PawnIO')
        elif tag=='iniciando':
            self.state('Verificando o canal e a identidade do receptor…',BLUE)
        elif tag=='radio':
            if self.mode in ('curva','livre'):
                self.last_rx=e.get('fila_em',time.monotonic())-(e.get('novo_dado_ms',0)+e.get('atraso_painel_ms',0))/1000
                if not 0<=time.monotonic()-self.last_rx<=1.2:
                    self.expire_rx()
                    return
            self.badge.configure(text='  ENSAIO  ' if self.mode=='prova' else '  RÁDIO ATIVO  ',fg=TEAL)
            self.curve_title.configure(text='Curva local')
            self.curve_caption.configure(text='O pedido pode ficar acima da curva durante o teste ou a redução gradual.')
            self.display(e['tctl'],e['rpm'],e['pwm_lido'],'CPU  ·  PawnIO')
            target=f"   ·   pedido de {e['pedido']}%" if e['pedido'] is not None else ''
            if e['pedido'] is not None:
                self.preview.configure(text=f"Pedido atual    {e['pedido']}%")
            if e.get('protecao'):
                self.badge.configure(text='  PROTEÇÃO  ',fg=CORAL)
                self.state(e['estado']+target+'   ·   Confira o giro. Reinicie a sessão só após corrigir a causa.',CORAL)
                self.health.configure(text='Máximo confirmado pelo receptor' if e.get('maximo_conferido')
                                      else 'Confira a hélice e a temperatura!',fg=CORAL)
                self.radio_alert()
            else:
                self.health.configure(text='')
                self.state(e['estado']+target,TEAL)
        elif tag=='sensor':
            self.display(e['celsius'],None,None,'CPU  ·  PawnIO')
            self.badge.configure(text='  TCTL/TDIE  ',fg=BLUE)
            self.health.configure(text=f"{int(e['seconds'])} s  ·  {num(e['samples'])} amostras\nMaior intervalo   {num(e['longest'])} ms",
                                  fg=AMBER if e['longest']>1000 else TEAL)
            self.state('Apenas leitura da CPU. A curva do rádio pediria 100% após mais de 1,2 s sem um dado novo.',BLUE)
        elif tag=='sem_radio':
            self.last_rx=None
            self.display(None,None,None,'')
            self.preview.configure(text='Sem pedido confirmado')
            self.health.configure(text='Confira o giro da fan!',fg=CORAL)
            self.badge.configure(text='  SEM RETORNO  ',fg=CORAL)
            self.state('Sinal interrompido. Verificando a mesma SL por até 5 s. Confira a refrigeração agora.',CORAL)
            self.radio_alert()
        elif tag=='recuperando':
            self.last_rx=None
            self.display(None,None,None,'')
            self.health.configure(text='Confira o giro da fan!',fg=CORAL)
            self.badge.configure(text='  CURVA INTERROMPIDA  ',fg=CORAL)
            self.state('O processo da curva terminou. Conferindo o receptor para pedir somente 100%.',CORAL)
            self.radio_alert()
        elif tag=='devolvendo':
            self.stop_button.configure(state='disabled')
            self.state('Encerrando e conferindo o estado dos serviços…',AMBER)

    def drain(self):
        while True:
            try: kind,row=self.callbacks.get_nowait()
            except queue.Empty:break
            if kind=='event':self.handle(row)
            elif kind=='finished':
                self.session_done(*row)
                if self.closing:return
            elif self.mode is None:
                if kind=='hw':
                    self.hw=row
                    radio='1 dongle' if row['tx']==1 and row['rx']==1 else 'Sem par USB V1'
                    lcd='1 LCD' if row['lcd']==1 else 'LCD não detectado'
                    self.usb.configure(text=f'USB    {radio}  ·  {lcd}')
                    xp=row['xpert']
                    self.follow.service(xp)
                    self.xpert.configure(text=f'Fan Xpert {xp.version}  ·  {xp.service}\nCPU_FAN  ·  {xp.kind}',
                                         fg=AMBER if self.board and xp.caution else SOFT)
                elif kind=='lc':
                    paired=self.hw.get('tx')==self.hw.get('rx')==1
                    started=row.get('started',time.monotonic())
                    self.observed=row if paired else None
                    fresh=0<=time.monotonic()-started<telemetry.MAX_READ
                    if paired and fresh and telemetry.matches(row,self.board):
                        self.display(row['celsius'],row['rpm'],telemetry.pwm_value(row),'L-Connect  ·  leitura local')
                        self.sample_time=started
                        if row.get('mb') is True:
                            self.sources[2].configure(text='MB RPM Sync no L-Connect')
                    else:
                        self.display(None,None,None,'')
                    if time.monotonic()-self.session_seen>8:
                        issue=telemetry.advice(row,self.board)
                        if not paired or not fresh:
                            self.state('Sem retorno recente do dongle. Confira o giro da fan.',AMBER)
                        elif issue:
                            self.state(issue,CORAL if row.get('rpm')==0 else AMBER)
                        elif self.board:
                            self.show_board_status()
                        else:
                            self.state('L-Connect ativo. O painel apenas acompanha a fan.',TEAL)
                elif kind=='offline':
                    self.observed=None
                    self.display(None,None,None,'')
                    if time.monotonic()-self.session_seen>8:
                        if self.board:
                            self.show_board_status()
                        else:
                            self.state('Sem dados da SL. Confira a fan da CPU, o dongle e o L-Connect.',AMBER)
        if self.sample_time and not 0<=time.monotonic()-self.sample_time<telemetry.MAX_READ:
            self.display(None,None,None,'')
            self.sample_time=0
            if self.mode is None and not self.board:
                self.state('A leitura expirou. Confira o giro da fan da CPU e o L-Connect.',AMBER)
        self.expire_rx()
        self.pulse.mark()
        self.root.after(85,self.drain)

    def show_board_status(self):
        xp=self.hw.get('xpert')
        if not read_report(REGISTER).checked:
            self.state('Teste do cabo 4+2 pendente. Confira o giro e o PWM na UEFI. Controle antigo bloqueado.',AMBER)
        elif xp is not None:
            self.state(xp.advice,AMBER if xp.caution else BLUE)
        else:
            self.state('Modo 4+2. Verifique a rotação do CPU_FAN e a curva ativa na UEFI.',BLUE)

    def start(self,tag):
        if self.mode is not None or tag!='sensor':return
        msg='Abrir o leitor da CPU com autorização do Windows? Ele não assume o rádio nem muda os serviços.'
        if not messagebox.askokcancel('Iniciar sessão local?',msg,parent=self.root,icon='warning',default='cancel'):
            return
        self.stop.clear()
        self.alarm_seen=False
        self.pulse.mark()
        self.mode=tag
        self.hold_read.set()
        self._gates()
        self.show(0)
        self.state('Conferindo os pré-requisitos…',AMBER)
        def run():
            result=None
            problem=None
            def emit(e):
                if e['kind'] in ('sensor','radio') and self.callbacks.qsize()>8:
                    return
                if e['kind']=='radio':e=dict(e,fila_em=time.monotonic())
                self.callbacks.put(('event',e))
            try:result=supervised('sensor',emit,self.stop,pulse=self.pulse,protect_exit=False)
            except Exception as exc:
                problem='Autorização cancelada no Windows.' if getattr(exc,'winerror',0)==1223 else str(exc)
            self.callbacks.put(('finished',(tag,result,problem)))
        threading.Thread(target=run,daemon=False,name='Sessão protegida').start()

    def cancel(self):
        if self.mode:
            self.stop.set()
            self.stop_button.configure(state='disabled',text='Encerrando…')
            self.state('Aguarde a confirmação de saída.',AMBER)

    def session_done(self,tag,result,error):
        self.last_rx=None
        self.mode=None
        self.hold_read.clear()
        self.session_seen=time.monotonic()
        self._evidence()
        self.show_scenario(self.scenario)
        self._gates()
        if error:
            self.state(error[:180],CORAL)
            messagebox.showwarning('Sessão interrompida',error+'\n\nConfira a ventoinha e a temperatura. Se a fan do processador parar ou houver aquecimento, desligue o PC.',parent=self.root)
        elif tag=='prova':
            self.state('Ensaio confirmado. A curva original voltou.' if result['confirmed']
                        else 'Ensaio incompleto. Verifique os registros antes de iniciar a curva.',TEAL if result['confirmed'] else AMBER)
        elif tag=='curva':
            self.state('Fim da sessão. Retorno à curva do L-Connect conferido.',TEAL)
        elif tag=='livre':
            self.state('Sessão encerrada. Confira a rotação e mantenha uma forma de controle ativa.',AMBER)
        else:self.state(f"Leitor encerrado. {num(result['count'])} amostras. Maior intervalo de {num(result['max_gap_cpu_ms'])} ms.",SOFT)
        if self.closing:self.root.destroy()

    def restore_board(self):
        record=read_report(REGISTER)
        for i,entry in enumerate(self.edits):
            entry.delete(0,tk.END)
            if record.checked:
                entry.insert(0,str(record.values[i]).replace('.',','))
        self.checked.set(record.checked)
        self.board_note.configure(text=record.notice,fg=TEAL if record.checked else AMBER)

    def changed_entry(self,*args):
        self.board_note.configure(text='Confira as leituras para validar e salvar os dados atuais.' if self.board else
                                  'Registre a instalação apenas após a troca física.',fg=AMBER)

    def change_board(self):
        if self.mode:return
        if self.board:
            txt='O cabo original de dois fios foi reinstalado? Isto remove o bloqueio local do rádio. Não altera a placa.'
        else:
            txt='O receptor 4+2 já foi instalado? O programa bloqueará os comandos de rotação do cabo antigo. Isto não grava a curva na UEFI.'
        if not messagebox.askyesno('Confirmar o cabo instalado',txt,default='no',parent=self.root):return
        try:
            if self.board:
                archive(REGISTER)
            else:
                save_report(REGISTER)
        except (OSError,ValueError) as exc:
            messagebox.showwarning('Perfil não alterado','Não foi possível registrar a troca. Não inicie o rádio.\n'+str(exc),parent=self.root)
            return
        self.board=REGISTER.exists()
        self.display(None,None,None,'')
        self._gates()
        if self.board and self.checked.get():
            self.verify_board()
        elif self.board:
            self.board_note.configure(text='Troca registrada. Falta validar a resposta sem o dongle.',fg=AMBER)
        else:
            self.restore_board()
        self.state('Perfil local atualizado. A placa não foi alterada.',TEAL)

    def verify_board(self):
        if self.mode:return
        try:
            rpm=[int(e.get().strip()) for e in self.edits[:4]]
            temp=float(self.edits[4].get().strip().replace(',','.'))
            ok=self.checked.get()
            vals=(*rpm,temp)
            result,text=evaluate(vals,ok)
        except (ValueError,TypeError):
            result=False
            text='Preencha as quatro rotações em RPM e a temperatura em °C.'
        if result and self.board:
            try:
                save_report(REGISTER,vals)
                text='Medições salvas. Os dados indicam controle pelo cabo. Veja a aba Após a troca.'
            except (OSError,ValueError):
                result=False
                text='Falha ao salvar. Mantenha o modo placa e confira a pasta de registros.'
        if not result and self.board:
            try:
                if invalidate_report(REGISTER):
                    self.state('Nova conferência sem confirmação. O 4+2 voltou a pendente. O rádio antigo continua bloqueado.',AMBER)
            except (OSError,ValueError):
                text='Falha ao atualizar o registro. Pare as saídas do Studio e confira o cabo.'
                self.state('A aprovação antiga pode continuar gravada. Não use as saídas do Studio até conferir o arquivo.',CORAL)
        if result and not self.board:text+=' Registre o cabo para salvar.'
        self.board_note.configure(text=text,fg=TEAL if result else AMBER)
        self.follow.sync(REGISTER)

    def open_records(self):
        d=STATE/'sessoes'
        d.mkdir(exist_ok=True,parents=True)
        os.startfile(str(d))

    def help(self):
        if idioma.url(HELP).is_file():os.startfile(str(idioma.url(HELP)))
        else:messagebox.showinfo('Guia','Abra o guia na pasta de saída do projeto.',parent=self.root)

    def finish(self):
        if self.mode is None:
            self.shutdown.set()
            self.root.destroy()
        elif not self.closing:
            self.closing=True
            self.shutdown.set()
            self.cancel()
