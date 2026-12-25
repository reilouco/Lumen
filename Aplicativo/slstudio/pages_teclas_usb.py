"""Matriz de teclas e memória persistente. O teclado só recebe edições confirmadas."""
from __future__ import annotations
from .widgets import *
from . import vata_cenas as sc,vata_memoria as mem
from .vata_mapa import KEYS,BY_ID,ZERO
from .vata_painel import Board

def desc(layer,key,value):
    if value==mem.original(layer,key):
        if layer=='base' and key.startswith('G') and len(key)==2:return 'Macro interna '+key
        if key=='FN' and value:return 'Fn física'
    return mem.description(value,layer)
def _queue(h,page,key=None):
    k=h.kb
    if not k.busy:return
    def step():
        if k.busy:h.later_on(210,step);return
        ok,text=k.outcome or (False,'Conexão interrompida.')
        if ok:h.open(page,key)
        h.say(text,GREEN if ok else WARM)
    h.later_on(230,step)
class KeyboardUsb:
    def page_teclas_funcoes(self,key):
        cfg=self.kb_copy();k=self.kb
        scope=cfg['pin'] or (k.title if k.title in cfg['scenes'] else cfg['normal'])
        target,layer='G1','base'
        picking=isinstance(key,tuple) and len(key)==4 and key[-1]=='fn2'
        if isinstance(key,tuple):scope,layer,target=key[:3]
        if scope not in cfg['scenes']:scope=cfg['normal']
        if target not in BY_ID:target='G1'
        state=k.snapshot
        panel=self.panel(self.body,pad=13)
        a,b,c=self.split(panel,(3,3,2),gap=8)
        pending={};chosen=[target];explicit=[not picking]
        def page_key():return (owner.get(),which.get(),chosen[0])
        def switch():
            if pending and not self.yes('Abrir outra camada e descartar as mudanças que ainda não foram salvas?'):
                owner.put(scope);which.put(layer);return
            self.open('teclas_funcoes',page_key())
        owner=self.choose(a,'Conjunto salvo com a cena',personal(cfg['scenes']),scope,switch)
        which=self.choose(b,'Camada',list(mem.LAYERS.items()),layer,switch)
        def reload():
            if pending and not self.yes('Descartar as alterações da prévia e reler o teclado?'):return
            k.submit();_queue(self,'teclas_funcoes',page_key())
        self.title(c,'Dispositivo');self.btn(c,'Reler teclado',reload,compact=True,pady=0)
        def choose_key(name,*_):
            chosen[0]=name;explicit[0]=True;keymenu.put(name);view()
        def mapped(name):
            return mem.at(getattr(state,layer),name) if state else mem.original(layer,name)
        def view():
            name=chosen[0];prior=mapped(name);val=pending.get(name,prior)
            text=desc(layer,name,prior)
            if val!=prior:text+='  →  '+desc(layer,name,val)
            set_text(status,mem.LAYERS[layer]+'   /   '+name+'   ·   '+text,GREEN if name in pending else TEXT)
            set_text(count,str(len(pending))+' alterações')
            colors=b''.join(b'\xff\xb5\x50' if key.id in pending else b'\x5c\xe0\xbf' if mapped(key.id)!=mem.original(layer,key.id) else b'\x45\x5b\x87' for key in KEYS)
            board.paint(colors,(name,*[t for t in pending if t.startswith('G')]))
            lines.delete(0,'end')
            for n,v in pending.items():lines.insert('end',idioma.verbatim(n+'     →     '+desc(layer,n,v)))
        board=Board(self,panel,extra=True,pick=choose_key)
        x,y=self.split(panel,(5,2))
        status=self.label(x,'',14,TEXT,True,wrap=625);count=self.label(y,'',13,WARM,True,anchor='e')
        self.kb_monitor(panel)
        if layer=='fn2':
            assigned=[n for n in BY_ID if state and mem.at(state.base,n)==mem.CODES['Função Fn2']]
            if assigned:
                self.hint(panel,idioma.join('Segure para usar Fn2','   ·   ',idioma.verbatim(', '.join(assigned))),950,tone=GREEN)
            elif state:
                self.hint(panel,'Fn2 está sem tecla de acesso. A tecla Fn do K580PRO aciona Fn1. Você pode preparar os atalhos de Fn2 antes de escolher uma tecla.',950,tone=VIOLET)
            else:
                self.hint(panel,'Fn2 é uma segunda camada. Para usá-la, atribua “Função Fn2” a uma tecla livre em Normal. A tecla Fn impressa no teclado continua acionando Fn1.',950,tone=VIOLET)
            def go_trigger():
                if pending and not self.yes('Abrir outra camada e descartar as mudanças que ainda não foram salvas?'):return
                self.open('teclas_funcoes',(owner.get(),'base',assigned[0] if assigned else chosen[0],'fn2'))
            self.btn(panel,'Escolher tecla de acesso a Fn2',go_trigger,compact=True)
        elif picking:
            self.hint(panel,'Escolha uma tecla livre no mapa. Ao gravar, ela passa a acionar Fn2 e perde a função normal. Para desfazer, use Restaurar tecla e grave a lista.',950,tone=WARM)
        elif layer=='tap':
            self.hint(panel,'Tap troca a função com um toque curto. Defina a sensibilidade em Memória. Segure a tecla para usar sua função normal.',950)
        else:self.hint(panel,'Clique na tecla que deseja mudar. Os pontos em verde têm funções diferentes das originais. A fileira superior também pode ser selecionada.',920)
        left,right=self.columns()
        p=self.panel(left,'Atribuir função','MAPA DE TECLAS')
        keymenu=self.choose(p,'Tecla de origem',personal(BY_ID),target,lambda:choose_key(keymenu.get()))
        families={'keyboard':'Teclado e combinações','macro':'Atalhos de macro','mouse':'Mouse','media':'Multimídia','command':'Comandos e funções'}
        items={'keyboard':personal(v for v in mem.CODES if v not in mem.COMMANDS and v not in mem.MEDIA and v not in mem.MOUSE),
               'mouse':list(mem.MOUSE),'media':list(mem.MEDIA),'command':list(mem.COMMANDS),
               'macro':[(f'F{i}',f'F{i}   ·   '+('G'+str(i-12)+' sugerida' if i<=17 else 'Atalho livre')) for i in range(13,25)]}
        def refresh():
            kind=family.get()
            default='F'+str(int(chosen[0][1:])+12) if kind=='macro' and chosen[0] in ('G1','G2','G3','G4','G5') else None
            value.options(items[kind],default)
            for box in flags:
                box.set(False);box.widget.configure(state='normal' if kind=='keyboard' else 'disabled')
        family=self.choose(p,'Categoria',list(families.items()),'macro' if target in ('G1','G2','G3','G4','G5') else 'keyboard',refresh)
        value=self.choose(p,'Enviar',items['keyboard'])
        flags=[]
        for names in (('Ctrl','Shift','Alt','Win'),('Ctrl D','Shift D','Alt D','Win D')):
            for a,n in zip(self.split(p,(1,1,1,1),gap=2),names):flags.append(self.check(a,n,False))
        refresh()
        if picking:
            family.put('command');refresh();value.put('Função Fn2')
        def assign(default=False):
            name=chosen[0]
            sc.valid(default or explicit[0] or value.get()!='Função Fn2','Escolha uma tecla livre no mapa.')
            sc.valid(name not in (mem.RESERVED if layer=='fn' else mem.FIXED),'Tecla protegida para manter o acesso às funções do teclado.')
            code=mem.original(layer,name) if default else mem.combo(value.get(),sum(1<<j for j,v in enumerate(flags) if v.get()))
            if state:mem.assign(state,layer,{name:code})
            if code==mapped(name):pending.pop(name,None)
            else:pending[name]=code
            view()
        self.buttons(p,('Restaurar tecla',lambda:assign(True)),('Adicionar à lista',assign,True),compact=True)
        self.hint(p,'D indica o modificador direito. Para uma macro do Lumen, atribua F13 a G1, por exemplo, e escolha F13 em Atalhos.')
        p=self.panel(right,'Revisar e gravar','ALTERAÇÕES')
        def select():
            if lines.curselection():choose_key(list(pending)[lines.curselection()[0]])
        lines=self.listbox(p,6,select)
        def remove():
            if not lines.curselection():return
            del pending[list(pending)[lines.curselection()[0]]];view()
        def save():
            local=self.kb_copy();pages=local['layers'].setdefault(scope,{})
            sc.valid(bool(pending),'Adicione uma alteração à lista.')
            pages[layer]=dict(pending)
            self.kb_save(local,'Lista salva. A memória do teclado continua como estava.')
        def restore():
            local=self.kb_copy()
            data=local['layers'].get(scope,{}).get(layer)
            sc.valid(bool(data),'Nenhuma lista guardada nesta cena e camada.')
            pending.clear();pending.update(data);view()
        self.buttons(p,('Retirar da lista',remove),('Abrir lista',restore),compact=True)
        self.btn(p,'Guardar lista na cena',save,compact=True)
        self.hint(p,'O Lumen troca luzes e macros automaticamente. Para evitar gravações repetidas, o mapa físico só muda ao confirmar a gravação.')
        def send():
            sc.valid(bool(pending),'Adicione uma alteração à lista.')
            sc.valid(self.kb_need() is state,'Releia o teclado antes de gravar.')
            req=mem.assign(state,layer,pending)
            text='Gravar no K580PRO em '+mem.LAYERS[layer]+'?\n'+'\n'.join(f'{n} → {desc(layer,n,v)}' for n,v in list(pending.items())[:12])
            if len(pending)>12:text+='\n… e mais '+str(len(pending)-12)
            if len(req.changes)>1:text+='\nA tecla de função também será atualizada em Fn1 e Fn2. Ela passa a agir como modificador.'
            if any(n.startswith('G') and len(n)==2 for n in pending):text+='\nG1 a G5 deixam de chamar sua macro interna quando remapeadas. Restaure a tecla para voltar.'
            self.kb_write(text,req);_queue(self,'teclas_funcoes',page_key())
        self.btn(p,'Gravar lista no teclado',send,True)
        self.buttons(p,('Macros',lambda:self.open('teclas_macros')),('Desfazer gravação',lambda:self.open('teclas_usb')),compact=True)
        view()
    def page_teclas_usb(self,key):
        k=self.kb;state=k.snapshot;cfg=self.kb_copy()
        top=self.panel(self.body,pad=14)
        a,b=self.split(top,(5,2))
        self.label(a,'K580PRO VATA   /   ANSI US',15,TEXT,True)
        self.kb_monitor(a)
        def reread():
            if k.attached:k.submit();_queue(self,'teclas_usb')
            else:k.reconnect();self.later_on(1000,lambda:self.open('teclas_usb'))
        self.btn(b,'Reler teclado',reread,compact=True)
        self.hint(top,'Troca de mapas em 2,4 GHz ativa. A última cena fixa fica no teclado. Para mudar essa opção, abra Visão geral.' if k.profiles else 'As opções desta página ficam gravadas no teclado. As outras abas podem mudar a luz ao vivo sem regravar a memória.',900,bottom=0)
        if not state:
            self.hint(top,'Ative o controle e conecte o K580PRO por USB ou 2,4 GHz.',900,tone=WARM)
            self.btn(top,'Voltar ao teclado',lambda:self.open('teclado'),True)
            return
        s=state.settings
        def confirm(message,**kwargs):
            sc.valid(self.kb_need() is state,'A leitura mudou. Reabra a página antes de gravar.')
            req=mem.native(state,**kwargs)
            self.kb_write(message,req);_queue(self,'teclas_usb')
        x,y=self.columns()
        p=self.panel(x,'Repouso sem fio','SOMENTE EM 2,4 GHz')
        current=mem.SLEEP.get(s[24],str(s[24]*30)+' s')
        choices=list(mem.SLEEP.items())
        if s[24] not in mem.SLEEP:choices.insert(0,(s[24],current))
        sleep=self.choose(p,'Apagar os LEDs após',choices,s[24])
        self.hint(p,'O teclado conta o tempo sem digitar. Uma tecla reacende a luz. Pelo cabo, o repouso automático fica desativado.')
        def sleep_save():
            value=sleep.get()
            if value==s[24]:
                self.say('O teclado já usa esses valores.');return
            confirm('Alterar só o repouso sem fio?'+ '\n'+current+'  →  '+mem.SLEEP[value],sleep=value)
        self.btn(p,'Salvar repouso sem fio',sleep_save,True,compact=True)
        p=self.panel(x,'Digitação','PREFERÊNCIAS DO TECLADO')
        debounce=self.choose(p,'Filtro de repetição (debounce)',[(n,'Estágio '+str(n)) for n in range(1,6)],min(5,s[3]+1))
        self.hint(p,'Um estágio maior ajuda se um toque estiver produzindo duas letras.')
        tap=self.check(p,'Usar a camada Tap',bool(s[22]))
        sensitivity=self.slider(p,'Sensibilidade do toque',max(10,min(127,s[22] or 127)),10,127,'')
        self.hint(p,'Tap pode mudar a digitação. Revise as teclas que reagirão a um toque curto em Funções.')
        def input_save():
            changes=dict(tap=sensitivity.get() if tap.get() else 0,debounce=debounce.get())
            confirm('Salvar filtro e Tap?\nFiltro  ·  '+str(debounce.get())+'\nTap  ·  '+(str(sensitivity.get()) if tap.get() else 'desligado'),**changes)
        self.btn(p,'Salvar digitação',input_save,True)
        self.btn(p,'Revisar Tap',lambda:self.open('teclas_funcoes',(cfg['pin'] or cfg['normal'],'tap','W')),compact=True)
        p=self.panel(y,'Luz sem o Lumen','EFEITOS INTERNOS')
        def mode_set():
            m=mode.get();idx=58+2*(18 if m==21 else max(0,m-1))
            level.put(min(4,s[idx]));speed.put(min(4,s[idx+1]>>4));color.put(s[idx+1]&7)
            for obj,blocked in ((level,m==0),(speed,m in (0,1,21)),(color,m in (0,3,15,21))):
                obj.widget.configure(state='disabled' if blocked else 'readonly')
        mode=self.choose(p,'Efeito ao sair do Lumen',list(mem.EFFECTS.items()),s[10],mode_set)
        a,b=self.split(p)
        level=self.choose(a,'Brilho',[(i,f'{i} / 4') for i in range(5)])
        speed=self.choose(b,'Velocidade',[(i,f'{i} / 4') for i in range(5)])
        color=self.choose(p,'Cor interna',list(mem.NATIVE_COLORS.items()))
        mode_set()
        def effect():
            m=mode.get()
            confirm('Gravar o efeito “'+mem.EFFECTS[m]+'” na memória do teclado?',mode=m,level=level.get(),speed=speed.get(),color=color.get())
        self.btn(p,'Gravar efeito interno',effect,True)
        self.btn(p,'Ver memória agora',lambda:self.kb.show(sc.scene('device'),8),compact=True)
        self.hint(p,'Para manter o efeito interno visível, escolha “Memória do teclado” como cena em uso.')
        p=self.panel(y,'Mapa de cores','104 TECLAS')
        names=[n for n,i in cfg['scenes'].items() if i['mode'] in ('solid','paint','gradient','off')]
        if names:
            selection=self.choose(p,'Cena estática',personal(names),cfg['full'])
            def paint():
                name=selection.get()
                frame=sc.rendered(cfg['scenes'][name],0)
                confirm('Substituir o mapa de 104 cores do teclado pela cena “'+name+'”?',grid=frame,level=4)
            self.btn(p,'Gravar 104 cores',paint,compact=True)
            self.hint(p,'Substitui o mapa personalizado do teclado. As cenas do Lumen são preservadas.')
        else:self.hint(p,'Crie uma cena estática em Iluminação para poder gravá-la.')
        p=self.panel(x,'Voltar a uma cópia','ÚLTIMAS TRÊS GRAVAÇÕES')
        history=mem.history(self.c.root)
        if history:
            saved=self.choose(p,'Alteração a desfazer',[(i,row['when']+'  ·  '+row['title']) for i,row in enumerate(history)])
            def revert():
                sc.valid(self.kb_need() is state,'Releia o teclado antes de desfazer.')
                req=mem.undo(self.c.root,saved.get(),state)
                self.kb_write('Desfazer as alterações de '+history[saved.get()]['when']+'?',req);_queue(self,'teclas_usb')
            self.btn(p,'Desfazer alteração',revert,compact=True)
        self.hint(p,'Cada gravação salva os valores anteriores e confere a resposta do teclado. As cópias ficam só neste PC.' if history else 'A primeira cópia aparecerá aqui quando você gravar uma alteração pelo Lumen.')
        self.btn(p,'Retomar luz automática',lambda:self.kb_manual(''),compact=True)
        p=self.panel(x,'K580PRO VATA','INFORMAÇÕES DO DISPOSITIVO')
        self.label(p,'ANSI US   ·   104 LEDs',14,GREEN,True)
        self.hint(p,'O Lumen usa as mesmas cenas e teclas nas duas conexões. Em 2,4 GHz, efeitos com muitas cores usam uma paleta reduzida.')
        self.hint(p,'Para desfazer uma tecla, use Funções → Restaurar tecla. Fn + Esc no teclado restaura padrões de fábrica e pode apagar personalizações. Guarde seus mapas antes.')
        self.btn(p,'Idioma, bandeja e inicialização',lambda:self.open('ajustes'),compact=True)
