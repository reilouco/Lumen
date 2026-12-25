"""Editor de sequências do teclado. O gravador existe apenas nesta página."""
from __future__ import annotations
from .widgets import *
from . import vata_cenas as sc,vata_macro as m,vata_memoria as mem
from .pages_teclado import unique_name

def event_key(event):
    alias={'Control_L':'LCtrl','Control_R':'RCtrl','Alt_L':'LAlt','Alt_R':'RAlt','Shift_L':'LShift',
        'Shift_R':'RShift','Return':'Enter','KP_Enter':'NEnter','Super_L':'LWin','Super_R':'RWin',
        'Win_L':'LWin','Win_R':'RWin','KP_Divide':'N/','KP_Add':'N+','KP_Subtract':'N-',
        'KP_Multiply':'N*','KP_Decimal':'N.'}
    if event.keysym in alias:return alias[event.keysym]
    return next((k for k,v in m.VK.items() if v==event.keycode),None)
def describe(row):
    op,value=row[:2]
    if op=='pause':return f'{value} ms'
    if op=='move':return f'X {value:+}    Y {row[2]:+}'
    if op=='wheel':return str(value)+' ↕'
    return ('↓  ' if op in ('down','md') else '↑  ')+value

class Capture:
    """Somente teclas enviadas ao painel focado, sem caracteres, títulos ou conteúdo externo."""
    def __init__(self,steps,clock=time.monotonic):
        self.steps=steps;self.clock=clock;self.active=False;self.held={};self.last=None
    def begin(self,delay=None):
        self.active=True;self.delay=delay;self.last=None;self.held.clear()
    def push(self,op,key):
        if not self.active:return
        if key=='Esc':self.finish();return
        if op in ('down','md') and key in self.held:return
        if op in ('up','mu') and key not in self.held:return
        if len(self.steps)+2*len(self.held)+4>512:self.finish();return
        now=self.clock()
        if self.last is not None:
            duration=self.delay if self.delay is not None else min(60000,round((now-self.last)*1000))
            if duration:self.steps.append(['pause',duration])
        self.steps.append([op,key]);self.last=now
        if op in ('down','md'):self.held[key]='up' if op=='down' else 'mu'
        elif op in ('up','mu'):self.held.pop(key,None)
    def finish(self):
        if not self.active:return
        self.active=False
        for key,op in reversed(self.held.items()):self.steps.append([op,key])
        self.held.clear()

class KeyboardMacros:
    def page_teclas_macros(self,key):
        cfg=self.kb_copy();book=cfg['macros'];engine=self.kb.macros
        current=key if key in book else ''
        item=deepcopy(book.get(current,m.new()));steps=item['steps']
        rec=Capture(steps)
        p=self.panel(self.body,pad=14)
        a,b,c=self.split(p,(4,3,3),gap=8)
        def switch():
            if dirty() and not self.yes('Abrir outra macro e descartar esta edição?'):
                library.put(current);return
            self.open('teclas_macros',library.get())
        book=dict(sorted(book.items(),key=lambda i:(i[1]['group'].casefold(),i[0].casefold())))
        library=self.choose(a,'Biblioteca',[('','＋  Nova macro')]+[(n,idioma.verbatim(v['group']+'   /   '+n)) for n,v in book.items()],current,switch)
        name=self.entry(b,'Nome',current or unique_name(book,'Nova macro'));orig=name.get()
        folder=self.entry(c,'Pasta',item['group'])
        a,b,c=self.split(p,(4,3,3),gap=8)
        mode=self.choose(a,'Repetição',list(m.MODES.items()),item['mode'])
        count=self.entry(b,'Vezes',str(item['count']))
        interval=self.entry(c,'Entre ciclos (ms)',str(item['interval']))
        def data():
            return dict(mode=mode.get(),group=clean(folder.get()),count=integer(count,'Vezes'),
                        interval=integer(interval,'Entre ciclos'),steps=deepcopy(steps))
        def dirty():
            try:return name.get()!=orig or data()!=book.get(current,m.new())
            except ValueError:return True
        def save(copy=False):
            finish()
            title=sc.label(clean(name.get()));entry=m.check(data())
            if copy and (title==current or title in book):title=unique_name(book,title+' cópia')
            sc.valid(title not in book or title==current,'Esse nome já está em uso.')
            fresh=self.kb_copy()
            if current and current!=title and not copy:
                fresh['macros'].pop(current,None)
                for table in fresh['actions'].values():
                    for k,v in table.items():
                        if v==current:table[k]=title
            fresh['macros'][title]=entry
            self.kb_save(fresh);self.open('teclas_macros',title)
            self.say('Macro salva. Confira e ative os atalhos neste PC para executar.')
        def remove():
            sc.valid(current in book,'Escolha uma macro salva.')
            if self.yes('Excluir “'+current+'” e seus atalhos do Lumen?'):
                del cfg['macros'][current]
                for scope,rows in cfg['actions'].items():cfg['actions'][scope]={k:v for k,v in rows.items() if v!=current}
                self.kb_save(cfg);self.open('teclas_macros');self.say('Macro excluída.')
        self.buttons(p,('Salvar macro',save,True),('Salvar cópia',lambda:save(True)),('Excluir',remove),('Atalhos e G1–G5',lambda:self.open('teclas_atalhos',current)),compact=True)
        a,b=self.columns()
        q=self.panel(a,'Gravar sequência','CAPTURA LOCAL')
        timing=self.choose(q,'Intervalo entre entradas',[('real','Medir os intervalos'),('fixed','Usar intervalo fixo'),('none','Sem intervalos')],'real')
        gap=self.entry(q,'Intervalo fixo (ms)','50')
        self.hint(q,'A gravação vale só dentro da área abaixo. Esc ou a saída do foco encerra a captura. Use apenas comandos que deseja guardar.')
        pad=tk.Label(q,text='Área de gravação',height=3,bd=0,highlightthickness=1,bg=BG,fg=SOFT,
                     highlightbackground=EDGE,highlightcolor=GREEN,font=self.font(14,True),takefocus=True)
        pad.pack(fill='x',pady=self.q(5))
        def stop_rec():
            rec.finish();engine.paused=False
        self.disposers.append(stop_rec)
        def finish(*_):
            if rec.active:stop_rec()
            engine.paused=False
            pad.configure(text='Área de gravação',fg=SOFT,bg=BG)
            update()
            return 'break'
        def begin():
            delay=None
            if timing.get()=='fixed':
                delay=integer(gap,'intervalo');sc.valid(1<=delay<=60000,'Use de 1 a 60.000 ms.')
            if timing.get()=='none':delay=0
            sc.valid(len(steps)<508,'A lista está cheia.')
            if rec.active:finish();return
            engine.paused=True;engine.release()
            pad.focus_set()
            rec.begin(delay);pad.configure(text='●  Gravando aqui   ·   Esc para parar',fg='#ffd6cf',bg='#52283a')
        def dispatch(op,value):
            if rec.active and pad.focus_get() is pad and value is not None:
                rec.push(op,value)
                if rec.active:update()
                else:finish()
            return 'break'
        pad.bind('<FocusOut>',finish)
        pad.bind('<KeyPress>',lambda e:dispatch('down',event_key(e)))
        pad.bind('<KeyRelease>',lambda e:dispatch('up',event_key(e)))
        for j,k in ((1,'Esquerdo'),(2,'Meio'),(3,'Direito')):
            pad.bind('<ButtonPress-'+str(j)+'>',lambda e,n=k:dispatch('md',n))
            pad.bind('<ButtonRelease-'+str(j)+'>',lambda e,n=k:dispatch('mu',n))
        pad.bind('<MouseWheel>',lambda e:dispatch('wheel',1 if e.delta>0 else -1))
        self.buttons(q,('Gravar',begin,True),('Parar',finish),compact=True)
        self.hint(q,'O gravador acrescenta ações ao final da lista. Cliques e rolagem só entram dentro da área de gravação. Para gravar Tab ou Esc como ações, use a inclusão manual.')
        r=self.panel(b,'Sequência','AÇÕES')
        summary=self.label(r,'',13,GREEN,True)
        def pick():
            if not box.curselection():return
            row=steps[box.curselection()[0]]
            kind.put(row[0]);load()
            if row[0] in ('up','down','md','mu'):arg.put(row[1])
            else:first.set(str(row[1]))
            if len(row)>2:second.set(str(row[2]))
        box=self.listbox(r,9,pick)
        def update(idx=None):
            index=idx if idx is not None else (box.curselection()[0] if box.curselection() and not rec.active else len(steps)-1)
            box.delete(0,'end')
            elapsed=0
            for i,row in enumerate(steps,1):
                box.insert('end',idioma.verbatim(f'{i:03d}     {elapsed:>6} ms      '+describe(row)))
                if row[0]=='pause':elapsed+=row[1]
            if steps:
                index=min(max(0,index),len(steps)-1)
                box.selection_set(index);box.see(index)
            total=sum(x[1] for x in steps if x[0]=='pause')
            set_text(summary,str(len(steps))+' / 512   ·   '+str(total)+' ms')
        def change(d):
            if rec.active:finish()
            if not box.curselection():return
            i=box.curselection()[0]
            if not d:steps.pop(i);update(i)
            elif 0<=i+d<len(steps):
                steps[i],steps[i+d]=steps[i+d],steps[i];update(i+d)
        def clear():
            if not steps or not self.yes('Esvaziar a lista em edição?'):return
            finish();steps.clear();update()
        self.buttons(r,('↑',lambda:change(-1)),('↓',lambda:change(1)),('Retirar',lambda:change(0)),('Limpar',clear),compact=True)
        self.hint(r,'Cada tecla ou botão pressionado deve ter uma ação correspondente para soltar. O Lumen confere isso ao salvar.')
        q=self.panel(a,'Inserir ou editar','AÇÃO MANUAL')
        def load():
            typ=kind.get();mouse=typ in ('md','mu')
            arg.options(list(m.MOUSE) if mouse else personal(m.VK),None if mouse else 'A')
            arg.widget.configure(state='readonly' if typ in ('down','up','md','mu') else 'disabled')
            first.widget.configure(state='normal' if typ in ('move','pause','wheel') else 'disabled')
            second.widget.configure(state='normal' if typ=='move' else 'disabled')
            first.set('100' if typ=='pause' else '1');second.set('0')
        kind=self.choose(q,'Tipo de ação',list(m.KINDS.items()),'down',load)
        arg=self.choose(q,'Tecla ou botão',personal(m.VK),'A')
        x,y=self.split(q)
        first=self.entry(x,'ms, passos ou X','100');second=self.entry(y,'Y','0');load()
        def add(replace=False):
            if rec.active:finish()
            op=kind.get()
            row=[op,arg.get()] if op in ('down','up','md','mu') else [op,integer(first)]
            if op=='move':row.append(integer(second))
            m.check_step(row)
            i=box.curselection()[0] if box.curselection() else len(steps)-1
            if replace:
                sc.valid(i>=0,'Escolha uma ação.');steps[i]=row
            else:
                sc.valid(len(steps)<512,'A lista está cheia.');i+=1;steps.insert(i,row)
            update(i)
        def double(event):
            pick()
            if not box.curselection():return
            op=steps[box.curselection()[0]][0]
            target=first.widget if op in ('wheel','pause','move') else arg.widget
            target.focus_set()
            if op in ('wheel','pause','move'):target.selection_range(0,'end')
        box.bind('<Double-Button-1>',double)
        self.buttons(q,('Inserir após',add),('Substituir',lambda:add(True)),compact=True)
        r=self.panel(b,'Conferir sem executar','REVISÃO')
        self.hint(r,'A simulação percorre as ações aqui na janela, sem enviar teclas ou cliques ao Windows.')
        text=self.label(r,'',15,VIOLET,True,wrap=370)
        def simulate():
            finish();entry=m.check(data())
            total=sum(r[1] for r in steps if r[0]=='pause')
            text.configure(text=str(len(steps))+' ações   /   '+str(total)+' ms')
            self.say('Sequência válida. Nenhuma tecla enviada.')
            pos=[0];token=object();self._macro_demo=token
            def next_row():
                if self._macro_demo is not token or rec.active:return
                if pos[0]>=len(entry['steps']):set_text(text,'Fim da simulação',GREEN);return
                i=pos[0];row=entry['steps'][i];pos[0]+=1
                set_text(text,f'{i+1}   ·   '+describe(row))
                self.later_on(max(100,min(1500,row[1])) if row[0]=='pause' else 130,next_row)
            next_row()
        self.buttons(r,('Simular um ciclo',simulate),('Salvar',save,True),compact=True)
        self.hint(r,'Repita o atalho ou mude de janela para interromper. Em “Até outra tecla”, solte o atalho para começar. O Lumen detecta o próximo toque sem ler qual tecla foi usada.')
        f=self.panel(a,'Trocar macros','ARQUIVOS')
        def bring():
            from . import vata_arquivo as files
            finish()
            if dirty() and not self.yes('Abrir outra macro e descartar esta edição?'):return
            path=filedialog.askopenfilename(parent=self.top,filetypes=[('Lumen','*.lmacro')])
            if not path:return
            title,record=files.load_macro(path)
            fresh=self.kb_copy();title=unique_name(fresh['macros'],title)
            fresh['macros'][title]=record;self.kb_save(fresh)
            self.open('teclas_macros',title);self.say('Macro importada sem atalho. Revise as ações antes de vincular.')
        def send():
            from . import vata_arquivo as files,presets
            finish();title=sc.label(clean(name.get()));record=m.check(data())
            path=filedialog.asksaveasfilename(parent=self.top,initialfile=presets.safe_title(title)+'.lmacro',
                        defaultextension='.lmacro',filetypes=[('Lumen','*.lmacro')])
            if path:
                files.store_macro(path,title,record)
                self.say('Cópia salva.')
        self.buttons(f,('Importar .lmacro',bring),('Exportar .lmacro',send),compact=True)
        self.hint(f,'O arquivo inclui as ações e os intervalos. A autorização e os atalhos ficam neste PC.')
        update()
    def page_teclas_atalhos(self,key):
        cfg=self.kb_copy();book=cfg['macros'];engine=self.kb.macros;k=self.kb
        x,y=self.columns()
        p=self.panel(x,'Atalho por cena','MACROS DO LUMEN')
        selected=self.choose(p,'Macro',personal(book),key)
        scope=self.choose(p,'Usar em',[('','Todas as cenas')]+personal(cfg['scenes']))
        hot=self.choose(p,'Atalho de ativação',list(m.HOT),'F13')
        self.hint(p,'Use F13 a F17 para as teclas G1 a G5 ou escolha uma combinação sem alterar a memória do teclado. Um atalho de cena substitui o geral enquanto ela estiver ativa.')
        def bind():
            sc.valid(bool(selected.get()),'Crie uma macro primeiro.')
            row=cfg['actions'].setdefault(scope.get(),{})
            if hot.get() in row and not self.yes('Substituir a macro deste atalho?'):return
            row[hot.get()]=selected.get()
            self.kb_save(cfg);self.open('teclas_atalhos',selected.get());self.say('Confira a lista e ative os atalhos neste PC.')
        self.btn(p,'Vincular atalho',bind,True)
        self.buttons(p,('Nova macro',lambda:self.open('teclas_macros')),('Editar',lambda:self.open('teclas_macros',selected.get())),compact=True)
        r=self.panel(y,'Configurar a fileira G','G1  →  F13     /     G5  →  F17')
        g=self.choose(r,'Botão do teclado',[(i,f'G{i}   →   F{12+i}') for i in range(1,6)])
        self.hint(r,'Os botões G vêm ligados a macros internas. Para usá-los com as cenas do Lumen, grave o atalho correspondente uma vez. Isso muda a função do botão mesmo fora do Lumen.')
        def setg(back=False):
            state=self.kb_need();name='G'+str(g.get());trigger='F'+str(g.get()+12)
            dest=mem.original('base',name) if back else mem.combo(trigger)
            req=mem.assign(state,'base',{name:dest})
            self.kb_write(('Devolver '+name+' à sua macro interna?' if back else 'Gravar '+name+' como '+trigger+'? A macro interna desse botão deixa de ser acionada até restaurar.'),req)
            if not back:hot.put(trigger)
        self.btn(r,'Gravar botão selecionado',setg,compact=True)
        self.btn(r,'Restaurar botão original',lambda:setg(True),compact=True)
        self.kb_monitor(r)
        self.hint(r,'Para gravar sem o Lumen em um botão original, pressione REC, depois G1 a G5, digite a sequência e pressione REC novamente. Isso substitui a macro interna desse botão.')
        p=self.panel(self.body,'Atalhos e permissão local','ESTE PC')
        rows=[(s,h,n) for s,v in cfg['actions'].items() for h,n in v.items()]
        def inspect():
            if not box.curselection():return
            s,h,n=rows[box.curselection()[0]];scope.put(s);hot.put(h);selected.put(n)
        box=self.listbox(p,max(2,min(len(rows),7)),inspect)
        for s,h,n in rows:box.insert('end',idioma.verbatim((s or 'Todas')+'    ·    '+h+'     →     '+n+'    /    '+m.MODES[book[n]['mode']]))
        def unbind():
            sc.valid(bool(box.curselection()),'Escolha um atalho.')
            s,h,n=rows[box.curselection()[0]];del cfg['actions'][s][h]
            self.kb_save(cfg);self.open('teclas_atalhos',n)
        label=self.label(p,'',14,GREEN,True,wrap=900)
        def refresh():
            if not engine.armed:status='Atalhos desativados'
            elif engine.conflicts:status='Atalho já ocupado   ·   '+', '.join(engine.conflicts)
            elif not k.attached:status='Aguardando o teclado'
            elif engine.running:status=engine.status
            else:status='Atalhos autorizados neste PC   ·   '+str(len(engine.keys))+' na cena atual'
            set_text(label,status,GREEN if engine.armed and not engine.conflicts else WARM)
        def approve():
            sc.valid(rows,'Vincule uma macro a um atalho primeiro.')
            sc.valid(cfg==self.conf.get('keyboard'),'A configuração mudou. Reabra a página.')
            if self.yes('Ativar os atalhos desta lista neste PC? Eles enviam comandos ao aplicativo em foco, inclusive quando o Lumen está na bandeja. Revise as sequências importadas antes de ativar.'):
                engine.approve(cfg);refresh()
        self.hint(p,'Os atalhos são do Windows e respondem a qualquer teclado enquanto o K580PRO estiver conectado. Repita o atalho ou mude de janela para interromper. Uma alteração nas macros ou nos vínculos exige nova aprovação.',900)
        self.buttons(p,('Ativar neste PC',approve,True),('Desativar',engine.disable),('Interromper',engine.stop),('Retirar vínculo',unbind),compact=True)
        self.every(350,refresh)
