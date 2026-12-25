"""Calibração visual usando o gradiente já presente no Lumen. Sem portas ou sondas."""
from dataclasses import replace
from .color import index_map, css
from .geometry import palette, TRACKS
from .wire import physical

# Cada linha pergunta a cor no alto de uma barra física, olhando pelo vidro.
LABELS=('Interna esquerda','Interna direita','Externa esquerda','Externa direita')
ENDS=((0,11,20,31),(12,19,32,39))


def flags(code):
    return bool(code&1),bool(code&2),bool(code&4)


def observed_map(left,right):
    if any(type(x) is not int or x not in range(4) for x in (left,right)):
        raise ValueError('Escolha as quatro cores do alto.')
    if left//2==right//2:
        raise ValueError('Os dois lados da mesma faixa precisam vir de lados diferentes do gradiente.')
    return index_map(left>=2,bool(left%2),bool((left^right)&1))


def observed_picks(answers):
    if len(answers)!=4:raise ValueError('Confira as quatro fileiras.')
    inside=observed_map(*answers[:2])
    outside=observed_map(*answers[2:])
    return tuple((inside if i%20<12 else outside)[i] for i in range(40))


def correction(tune,answers):
    # A cor observada já inclui a orientação anterior. Inverter a observação
    # antes de compor, inclusive se a direita e a esquerda já foram trocadas.
    observed=observed_picks(answers)
    old=index_map(tune.swap,tune.flip,tune.opposite,tune.outer_xor)
    corrected=tuple(observed.index(n) for n in old)
    codes=[]
    for endpoint in ENDS:
        code=next(k for k in range(8) if all(index_map(*flags(k))[i]==corrected[i] for i in endpoint))
        codes.append(code)
    swap,flip,opposite=flags(codes[0])
    fixed=replace(tune,swap=swap,flip=flip,opposite=opposite,outer_xor=codes[0]^codes[1])
    if index_map(swap,flip,opposite,fixed.outer_xor)!=corrected:
        raise ValueError('Confira a ordem das fileiras antes de aplicar.')
    return fixed


def situation(app,baseline):
    # Só a sessão já ativa sabe se a saída direta está disponível. O painel
    # não abre a conexão, não inicia a luz e não consulta a fan.
    out=app.out
    hw=app.observe.last
    state=out.state
    native=bool(getattr(out,'native',False) and out.mode==2 and hw.board=='2 fios')
    if hw.services:
        return 'Prévia. O L-Connect agrupa os dois lados em duas zonas. A orientação individual exige a saída direta.'
    if not native and hw.board!='4+2 validado':
        return 'Prévia. Conecte o Núcleo SL ou use a saída direta com o cabo 4+2 validado para orientar as fileiras.'
    if native and not (app.control.connected and app.control.mode=='servico' and app.control.driver is out
                       and out.verb=='servico' and out.enabled):
        return 'Prévia. Para aplicar, a luz do Núcleo precisa estar ativa fora do teste temporário.'
    if app.pref.source!=3 or app.src.index!=3 or baseline.direct_groups!=40:
        return 'Para aplicar, use Gradiente de teste em Iluminação e escolha 40 LEDs em Fileiras. Volte aqui após a confirmação.'
    expected=physical(baseline.map(palette()))
    absent=state.count<1
    if native:
        # Um lote em movimento pode terminar com a paleta. Exigir a cena
        # estática completa confirmada, sem outra escrita aguardando retorno.
        r=out.latest
        if r and r.retained:absent=False
        confirmed=(r and r.ready and not r.result and r.still and not r.paused and state.thermal and
                   r.scenes==state.count and r.pixels==bytes(c for rgb in expected for c in rgb))
    else:
        confirmed=out.mode==1 and state.direct_key
    if (hw.services is not False or hw.devices[:2]!=(1,1) or not confirmed
            or not out.busy() or out.stop_event.is_set() or state.phase!='running'
            or state.alarm or state.interrupted or absent
            or baseline!=app.pref.tune
            or state.pixels!=expected):
        return 'Falta a confirmação do gradiente pela saída direta. A prévia continua disponível.'
    sample=physical(baseline.adjust_rgb(palette()))
    if any(len({sample[i] for i in ends})!=4 for ends in ENDS):
        return 'Há cores indistinguíveis com este brilho. Confira os ganhos e o nível em Calibração.'
    return ''


class Panel:
    def __init__(self,app):
        from . import ui_local as tk
        from PIL import Image,ImageTk
        from .app import TEXT,SOFT,GREEN,ENTRY,CARD
        self.a=app
        self.base=app.pref.tune
        self.answers=[None]*4
        self.images=[]
        self.buttons=[]
        self.palette=palette()
        self.left=app.box(app.left,0,0,446,555)
        self.right=p=app.box(app.pages[2],0,0,568,497)
        app.txt(self.left,'Vista pelo vidro',21,10,224,37,18,TEXT,True)
        app.txt(self.left,'40 PONTOS',270,12,153,32,12,GREEN,True,'e')
        self.canvas=app.place(tk.Canvas(self.left,bg=CARD,bd=0,highlightthickness=0,cursor='crosshair'),23,48,400,400)
        self.canvas.bind('<Motion>',self.hover)
        self.canvas.bind('<Leave>',lambda _:self.label(None))
        self.info=app.txt(self.left,'',15,452,416,30,14,TEXT,True,'center')
        app.txt(self.left,'Passe o mouse pelas barras para ver os endereços.',14,483,418,39,13,SOFT,False,'center')
        app.txt(p,'Orientar as fileiras',23,6,365,39,19,TEXT,True)
        app.btn(p,'Voltar',self.hide,450,9,96,33)
        app.txt(p,'Para cada fileira, marque a cor que aparece no alto. A linha fina é a externa. A linha com pontas diagonais é a interna.',23,51,522,53,14,SOFT,False,'w',True)
        for row,name in enumerate(LABELS):
            y=117+row*50+(8 if row>1 else 0)
            app.txt(p,name,23,y,148,42,14,TEXT,True)
            if row==2:app.line(p,24,y-9,520)
            group=[]
            for choice,index in enumerate(ENDS[row//2]):
                icon=ImageTk.PhotoImage(Image.new('RGB',(app.q(15),app.q(20)),self.palette[index]),master=app.root)
                self.images.append(icon)
                button=app.btn(p,'  Fan'+str(index+1),lambda i=row,j=choice:self.pick(i,j),171+choice*95,y,89,40)
                button.configure(image=icon,compound='left',font=app.font(13,True))
                group.append(button)
            self.buttons.append(group)
        self.status=app.txt(p,'',23,337,522,76,14,SOFT,False,'w',True)
        app.btn(p,'Limpar escolhas',self.clear,23,426,161,46)
        self.use=app.btn(p,'Aplicar e voltar ao Artemis',self.apply,196,426,349,46,primary=True)
        self.draw()

    def clear(self):
        self.answers=[None]*4
        self.draw()

    def pick(self,row,choice):
        self.answers[row]=choice if self.answers[row]!=choice else None
        self.draw()

    def signature(self):
        hw=self.a.observe.last
        out=self.a.out
        r=getattr(out,'latest',None) if getattr(out,'native',False) else None
        return (hw.board,hw.services,hw.devices[:2],out.state.phase,out.state.count,
                self.a.pref.tune,self.a.src.index,out.stop_event.is_set(),bool(out.busy()),
                out.mode,getattr(out,'enabled',False),self.a.control.connected,
                out.state.thermal,out.state.interrupted,out.state.alarm,
                (r.ready,r.still,r.paused,r.scenes,r.pixels) if r else None)

    def refresh(self):
        if self.signature()!=self.last:self.draw()

    def draw(self):
        from PIL import ImageTk
        from .app import TEXT,GREEN,BG,WARM,ENTRY,SOFT
        from .preview import paint_leds
        a=self.a
        q=a.q
        self.last=self.signature()
        orders=list(range(40))
        error=''
        for i,k in enumerate(self.answers):
            if k is None:continue
            track=TRACKS[(i%2)*2+i//2]
            origin=TRACKS[(k//2)*2+i//2]
            for j,n in zip(track,origin[::-1] if k%2 else origin):
                orders[j]=n
        self.order=orders
        for row,group in enumerate(self.buttons):
            for choice,bt in enumerate(group):
                selected=choice==self.answers[row]
                bt.configure(bg=GREEN if selected else ENTRY,fg=BG if selected else TEXT,
                             relief='solid' if selected else 'flat')
        self.result=None
        if None not in self.answers:
            try:self.result=correction(self.base,self.answers)
            except ValueError as exc:error=str(exc)
        note=situation(a,self.base)
        ready=not note and self.result is not None
        self.status.configure(text=error or note or ('Confira a prévia com a fan antes de aplicar.' if ready else
                              'Selecione uma cor por fileira para calcular a orientação.'),fg=WARM if error else SOFT if note else GREEN)
        self.use.configure(state='normal' if ready else 'disabled',bg=GREEN if ready else ENTRY)
        px=tuple(self.palette[j] for j in orders)
        canvas=self.canvas
        canvas.delete('all')
        self.image=ImageTk.PhotoImage(paint_leds(px,None,q(400)),master=a.root)
        canvas.create_image(0,0,image=self.image,anchor='nw')
        for x,t in ((44,1),(137,0),(263,2),(356,3)):
            for y,j in ((36,0),(364,-1)):
                idx=orders[TRACKS[t][j]]
                canvas.create_rectangle(q(x-25),q(y-12),q(x+25),q(y+12),fill=BG,outline=css(self.palette[idx]),width=max(1,q(1.4)))
                canvas.create_text(q(x),q(y),text='Fan'+str(idx+1),fill=TEXT,font=a.font(12,True))
        canvas.create_text(q(200),q(166),text='GRADIENTE',fill=SOFT,font=a.font(12,True))
        canvas.create_text(q(200),q(200),text='Prévia' if any(k is not None for k in self.answers) else 'Referência',
                           fill=TEXT,font=a.font(20,True))
        canvas.create_text(q(200),q(234),text=f'{sum(k is not None for k in self.answers)} de 4 fileiras',fill=GREEN,font=a.font(13))
        self.label(None)

    def label(self,index):
        if index is None:
            word='O mapa original vai de Fan1 a Fan40.'
        else:
            src=self.order[index]
            side=('interna' if index%20<12 else 'externa')+(' esquerda' if index<20 else ' direita')
            word=f'Fan{src+1}   ·   {side}   ·   {css(self.palette[src]).upper()}'
        if self.info['text']!=word:self.info.configure(text=word)

    def hover(self,event):
        from .preview import nearest
        self.label(nearest(event.x/self.a.ratio,event.y/self.a.ratio))

    def apply(self):
        a=self.a
        if self.result is None or situation(a,self.base):
            self.draw()
            return
        selected=self.result
        self.hide()
        a.pref=replace(a.pref,tune=selected)
        for flag,value in zip(a.swaps,(selected.swap,selected.flip,selected.opposite,selected.light)):
            flag.set(value)
        a.origin.current(0)
        a.change_source()
        a.change_tune()

    def hide(self):
        self.a.orientation_panel=None
        self.left.destroy()
        self.right.destroy()
        self.images.clear()
        self.image=None
