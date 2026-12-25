"""Página de conferência da curva. Usa unicamente anotações feitas pelo usuário."""
from __future__ import annotations

from slstudio import ui_local as tk

from . import followup
from .board import read_report,Report
from .charts import FIELD,FG,SOFT,TEAL,AMBER,BLUE,CORAL


class CurvePage:
    def __init__(self, app, page):
        self.app = app
        self.board = None
        self.demo = False
        self.paused = False
        self.dirty = False
        self.busy = False
        self.note = None
        self.path = None
        q = app.q
        intro = app.panel(page,17,11)
        intro.pack(fill='x')
        title = app.box(intro)
        title.pack(fill='x')
        app.label(title,'O giro mudou depois de iniciar o Windows?',17,FG,True).pack(side='left')
        self.context = app.label(title,'',12,TEAL,True)
        self.context.pack(side='right')
        app.paragraph(intro,'Com a curva de 60% a 40 °C, 75% a 55 °C e 100% a 70 °C, anote valores estáveis de CPU e CPU_FAN. No Windows, veja o monitor do AI Suite 3. Deixe vazia a linha sem leitura. Não force carga.',802,SOFT,4,13)
        self.ref = app.paragraph(intro,'',802,BLUE,5,13)
        panel = app.panel(page,17,10)
        panel.pack(fill='x',pady=(q(9),0))
        grid = app.box(panel)
        grid.pack(fill='x')
        for col,(caption,width) in enumerate(zip(('MOMENTO','CPU  ·  °C','CPU_FAN  ·  RPM','ALVO PWM','GIRO DE REFERÊNCIA'),(2,1,1,1,2))):
            grid.columnconfigure(col,weight=width,uniform='entries')
            app.label(grid,caption,12,TEAL,True).grid(row=0,column=col,sticky='w' if col in (0,4) else '',pady=(0,q(4)))
        self.cells = []
        self.labels = []
        for i,name in enumerate(followup.STEPS,1):
            app.label(grid,name,13,FG).grid(row=i,column=0,sticky='w')
            pair = []
            for j in (1,2):
                v = tk.StringVar(master=page)
                e = tk.Entry(grid,textvariable=v,bg=FIELD,fg=FG,insertbackground=TEAL,
                             disabledbackground=FIELD,disabledforeground=FG,justify='center',
                             relief='flat',bd=q(2),width=10,font=('Consolas',-q(14)))
                e.grid(row=i,column=j,pady=q(3))
                pair.append((v,e))
                v.trace_add('write',self.changed)
            self.cells.append(pair)
            target = app.label(grid,'—',13,SOFT,True)
            target.grid(row=i,column=3)
            stat = app.label(grid,'—',13,SOFT)
            stat.grid(row=i,column=4,sticky='w')
            self.labels.append((target,stat))
        self.tip = app.paragraph(panel,'',802,SOFT,5,12)
        band = app.box(page)
        band.pack(side='bottom',fill='x',pady=(q(8),0))
        self.action = app.button(band,'Salvar anotações',self.save,FIELD,FG,13)
        self.action.pack(side='left')
        self.other = app.button(band,'Ver exemplo',self.toggle,FIELD,TEAL,13)
        self.other.pack(side='left',padx=(q(8),0))
        self.saved = app.label(band,'',12,SOFT,wrap=458)
        self.saved.pack(side='right')
        box = app.panel(page,17,11)
        box.pack(fill='both',expand=True,pady=(q(9),0))
        self.result = app.label(box,'',14,FG,True,wrap=806)
        self.result.pack(anchor='w')
        self.variation = app.paragraph(box,'',806,BLUE,4,13)
        self.caution = app.paragraph(box,'',806,AMBER,4,12)

    def sync(self,path,force=False):
        board = read_report(path)
        if not force and self.board==board and self.path==path:
            return
        self.path = path
        self.board = board
        self.demo = False
        self.note = followup.load(path,board)
        self.fill(self.note.readings)

    def fill(self,rows):
        self.paused = True
        try:
            for pair,row in zip(self.cells,rows):
                fields = ('','') if row is None else (f'{row.celsius:g}'.replace('.',','),str(row.rpm))
                for (value,_),s in zip(pair,fields):
                    value.set(s)
        finally:
            self.paused = False
        self.dirty = False
        self.render()

    def changed(self,*args):
        if not self.paused:
            self.dirty = True
            self.render()

    def toggle(self):
        if self.busy:
            return
        if self.board.checked:
            self.sync(self.path,True)
            return
        self.demo = not self.demo
        demo = ((44,1210),(45,1898),(47,1906),(50,1896))
        self.fill(tuple(followup.Reading(*p) for p in demo) if self.demo else self.note.readings)

    def service(self,xp):
        if xp is None:
            msg = 'Perfil do Fan Xpert indisponível. Só as RPM observadas ajudam a conferir o giro.'
        elif xp.service=='ativo' and xp.kind=='máximo salvo':
            msg = 'Fan Xpert ativo com 100% fixo salvo no CPU_FAN. O perfil salvo pode ser diferente do que a placa está usando.'
        else:
            msg = xp.advice
        self.caution.configure(text=msg,fg=AMBER if xp is None or xp.caution else SOFT)

    def set_busy(self,busy):
        self.busy = busy
        if self.board is not None:
            self.render()

    def render(self):
        board = self.board
        examples = self.demo
        if examples:
            board = Report(True,(1903,1460,1892,1885,54.0))
        enabled = self.board.checked and not self.busy
        for pair in self.cells:
            for _,e in pair:
                e.configure(state='normal' if enabled else 'disabled')
        self.action.configure(state='normal' if enabled and self.dirty else 'disabled')
        self.other.configure(state='disabled' if self.busy else 'normal',
            text=('Desfazer edição' if self.dirty else 'Reler arquivo') if self.board.checked
                 else 'Sair do exemplo' if examples else 'Ver exemplo')
        self.context.configure(text='EXEMPLO  ·  SIMULAÇÃO' if examples else
                              'HISTÓRICO MANUAL' if board.checked else 'AGUARDANDO O 4+2',
                              fg=AMBER if examples or not board.checked else BLUE)
        msg = ('Dados fictícios. Nenhum registro será alterado.' if examples else
               'Alterações locais ainda não salvas.' if self.dirty else
               self.note.notice or ('Último registro em '+self.note.date+'.' if self.note.date else 'Sem anotações.'))
        self.saved.configure(text=msg,fg=AMBER if examples or self.dirty or self.note.notice else SOFT)
        self.tip.configure(text='O alvo vem da curva proposta. Pare a conferência em repouso a 65 °C ou se o giro sumir. Se a hélice parar, desligue o PC.')
        self.variation.configure(text='')
        for target,stat in self.labels:
            target.configure(text='—',fg=SOFT)
            stat.configure(text='—',fg=SOFT)
        if not board.checked:
            self.ref.configure(text='Para liberar o registro, confirme o controle da fan na UEFI na aba Novo cabo 4+2.')
            self.result.configure(text='Com o cabo de dois fios, o CPU_FAN pode indicar um giro diferente do que a SL informa. Use a leitura do receptor.',fg=FG)
            self.variation.configure(text='O exemplo mostra como reconhecer um giro de máximo no Windows mesmo com a CPU fria.')
            return
        start,mid,back,cold,_ = board.values
        group = (start,back,cold)
        self.ref.configure(text=f'Referências da UEFI   •   a 75%   {mid} RPM      •      a 100%   {min(group)} a {max(group)} RPM')
        rows = []
        errors = []
        for name,pair,labels in zip(followup.STEPS,self.cells,self.labels):
            try:
                rows.append(followup.parse(*(v.get() for v,_ in pair)))
            except ValueError as exc:
                errors.append(f'{name} • {exc}')
                rows.append(None)
                labels[1].configure(text='Conferir a linha',fg=AMBER)
        out = followup.review(board,rows)
        for row,labels,stat in zip(rows,self.labels,out.rows):
            if row:
                labels[0].configure(text=f'{row.target}%',fg=BLUE)
                shade = CORAL if stat.code in ('stop','hot','range','low') else TEAL if stat.code=='below' else AMBER
                labels[1].configure(text=stat.caption,fg=shade)
        color = dict(alert=CORAL,review=AMBER,info=FG,pending=SOFT)[out.level]
        if errors:
            self.action.configure(state='disabled')
            if out.level!='alert':
                self.result.configure(text=errors[0],fg=AMBER)
                return
        elif not any(rows):
            self.action.configure(state='disabled')
        self.result.configure(text=out.message,fg=color)
        self.variation.configure(text=out.changes)
        return tuple(rows) if not errors else None

    def save(self):
        if self.busy or self.demo or not self.board.checked or not self.dirty:
            return
        rows = self.render()
        if not rows or not any(rows):
            return
        try:
            self.note = followup.save(self.path,self.board.receipt,rows)
            if not self.note.date:
                raise ValueError('Sem confirmação de leitura do histórico. Confira o registro.')
        except (ValueError,OSError) as exc:
            self.saved.configure(text=str(exc) if isinstance(exc,ValueError) else 'Não foi possível salvar o histórico.',fg=CORAL)
            return
        self.dirty = False
        self.render()

