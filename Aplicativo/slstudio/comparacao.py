"""Leitura sob demanda. Não usa o rádio, o LCD, capturas de tela ou timers."""
from __future__ import annotations
from dataclasses import dataclass
from struct import iter_unpack
from time import strftime
from .color import Tune,css,index_map,verify
from .geometry import RECTS,TRACKS,WIDTH,HEIGHT
from .service import predicted
from .rgbstream import mapped
from . import fileiras

@dataclass(frozen=True,slots=True)
class Column:
    name:str
    origin:str
    pixels:tuple|None
    @property
    def rows(self):
        if self.pixels is None:return None
        return tuple(sum(any(self.pixels[i]) for i in row) for row in TRACKS)

@dataclass(frozen=True,slots=True)
class Reading:
    cards:tuple[Column,Column,Column]
    order:tuple
    detail:str
    at:str=''
    def mapped_card(self,card):
        # A inversão do exemplo afeta só o Núcleo. A seleção do Artemis
        # continua realçada na mesma posição do exemplo de duas zonas.
        return card==1 or (card==2 and bool(self.at))
    def address(self,card:int,logical:int):
        return self.order.index(logical) if self.mapped_card(card) else logical
    def logical(self,card:int,wire:int):
        return self.order[wire] if self.mapped_card(card) else wire
    def in_cabinet(self,k):
        card=self.cards[k]
        if not self.mapped_card(k):return card
        return Column(card.name,card.origin,fileiras.cabinet(card.pixels,self.order))

def calculate(data,tune):
    if data is None:return None
    return tuple(iter_unpack('BBB',mapped(data,tune)))

def sample(numbers,*,swapped=False):
    numbers=tuple(numbers)
    if not numbers or any(type(i) is not int or not 1<=i<=40 for i in numbers):
        raise ValueError('Escolha endereços de Fan1 a Fan40.')
    raw=tuple((255,31,43) if i+1 in numbers else (0,0,0) for i in range(40))
    tune=Tune(swap=swapped)
    out=calculate(bytes(c for rgb in raw for c in rgb),tune)
    repeated=predicted(tune.pair(raw,lit_only=True),(64,64))
    detail=('Trocar lados desloca os pontos para o lado oposto e mantém a quantidade acesa. Na coluna do L-Connect, a cor se repete em toda a zona. O exemplo fica apenas na janela.'
            if swapped else 'Exemplo estático. O modo fixo repete a cor nos dois lados da zona. O Núcleo preserva cada endereço. Os códigos mostram o RGB de cada etapa, com o brilho realçado no desenho.')
    return Reading((Column('Seleção','Exemplo no Artemis',raw),
                    Column('Núcleo SL','Exemplo  ·  lados trocados' if swapped else 'Prévia  ·  40 LEDs',out),
                    Column('L-Connect','Prévia  ·  2 zonas fixas',repeated)),fileiras.order(tune),detail)

def read(app):
    f=app.src.status()[0]
    data=f.data if f is not None and 0<=f.age<=1500 else None
    raw=None if data is None else tuple(iter_unpack('BBB',data))
    tune=app.pref.tune
    order=index_map(tune.swap,tune.flip,tune.opposite,tune.outer_xor)
    output=app.out
    s=output.state
    native=bool(getattr(output,'native',False))
    status=getattr(output,'latest',None) if native else None
    reply=None
    tag='Sem retorno disponível'
    if (output.busy() and s.phase=='running' and not output.stop_event.is_set() and
        not s.alarm and not s.interrupted and s.pixels and (s.count or native and status and status.retained)):
        if not native:
            reply=verify(s.pixels)
            tag=('Efeito  ·  quadro inicial' if s.animation else 'L-Connect  ·  2 zonas') if output.mode==0 else 'Rádio direto'
        elif (status and status.ready and not status.paused and s.thermal and
              status.scenes==s.count and status.pixels==bytes(c for rgb in s.pixels for c in rgb)):
            reply=verify(s.pixels)
            tag='Núcleo  ·  cena mantida' if status.retained else 'Núcleo  ·  cor estática' if status.still else 'Núcleo  ·  fim do lote'
    info=('A entrada e a última cena reconhecida podem ser de instantes diferentes. O retorno do rádio identifica a cena. Confira a posição física pelo vidro.'
          if reply else 'O último retorno ainda não está disponível. A prévia usa as opções atuais, sem transmitir cores ao dispositivo.')
    if raw is None:info='Sem entrada recente. Selecione um exemplo ou atualize a leitura quando a origem estiver ativa.'
    n=tune.direct_groups
    return Reading((Column('Entrada',('Artemis','Fita ASUS','ASUS e Corsair','Gradiente')[app.src.index],raw),
                    Column('Núcleo SL','Prévia  ·  '+('40 LEDs' if n==40 else f'{n} grupos'),calculate(data,tune)),
                    Column('Última cena',tag,reply)),order,info,strftime('%H:%M:%S'))

class Panel:
    def __init__(self,a):
        from . import ui_local as tk
        from .app import BG,CARD,TEXT,GREEN,SOFT
        self.a=a
        self.point=37
        self.isolated=False
        self.swapped=self.by_wire=False
        w=self.window=tk.Toplevel(a.root)
        w.withdraw()
        w.title('Lumen    •    Comparar LEDs')
        w.configure(bg=BG)
        w.transient(a.root)
        w.resizable(False,False)
        width,height=a.q(930),a.q(622)
        x=a.root.winfo_rootx()+(a.root.winfo_width()-width)//2
        y=a.root.winfo_rooty()+(a.root.winfo_height()-height)//2
        w.geometry(f'{width}x{height}+{max(0,x)}+{max(0,y)}')
        a.txt(w,'Comparar LEDs',24,12,490,40,25,TEXT,True)
        self.badge=a.txt(w,'',530,19,376,27,13,GREEN,True,'e')
        a.txt(w,'Clique em um ponto ou use as setas para seguir o endereço nas três colunas. A iluminação do PC continua como está.',
              25,53,885,32,14,SOFT)
        self.parts=[]
        for k in range(3):
            bg=a.box(w,24+298*k,99,286,354,CARD)
            title=a.txt(bg,'',8,8,270,30,18,TEXT,True,'center')
            desc=a.txt(bg,'',8,38,270,23,13,SOFT,False,'center')
            cv=a.place(tk.Canvas(bg,bg=CARD,bd=0,highlightthickness=0,cursor='hand2'),12,65,262,244)
            cv.bind('<Button-1>',lambda e,c=k:self.click(c,e))
            detail=a.txt(bg,'',5,312,276,36,14,TEXT,True,'center')
            self.parts.append((title,desc,cv,detail))
        self.info=a.txt(w,'',26,462,873,70,15,SOFT,False,'w',True)
        self.focus=a.btn(w,'Simular Fan38',self.single,24,552,164,44)
        a.btn(w,'Simular 38 a 40',self.three,200,552,177,44)
        a.btn(w,'Ler cores atuais',self.refresh,391,552,198,44,primary=True)
        self.switch=a.btn(w,'Trocar lados',self.toggle,601,552,152,44)
        a.btn(w,'Fechar',w.destroy,765,552,141,44)
        w.bind('<Escape>',lambda e:w.destroy())
        for key,d in (('Left',-1),('Right',1),('Up',-1),('Down',1)):
            w.bind('<'+key+'>',lambda e,delta=d:self.select((self.point+delta)%40))
        self.refresh()
        w.deiconify()
        w.focus_set()
    def refresh(self):
        self.isolated=self.swapped=self.by_wire=False
        self.data=read(self.a)
        self.draw()
    def single(self):
        self.isolated=True
        self.data=sample((self.point+1,),swapped=self.swapped)
        self.draw()
    def three(self):
        self.point=37
        self.isolated=self.swapped=False
        self.data=sample((38,39,40))
        self.draw()
    def toggle(self):
        if self.data.at:
            self.by_wire=not self.by_wire
        else:
            self.swapped=not self.swapped
            self.data=sample((self.point+1,) if self.isolated else (38,39,40),swapped=self.swapped)
        self.draw()
    def select(self,i):
        self.point=i
        if self.isolated:self.data=sample((i+1,),swapped=self.swapped)
        self.draw()
        return 'break'
    def click(self,column,event):
        for i,(l,t,r,b) in enumerate(self.boxes):
            if l-2<=event.x<=r+2 and t-1<=event.y<=b+1:
                return self.select(i if self.data.at and not self.by_wire else self.data.logical(column,i))
    def draw(self):
        from .app import BG,TEXT,GREEN,SOFT,EDGE
        a=self.a
        q=a.q
        spatial=self.data.at and not self.by_wire
        if self.data.at:
            self.switch.configure(text='Ordem do rádio' if spatial else 'Ver no mapa')
            self.badge.configure(text=('MAPA DO ARTEMIS' if spatial else 'ORDEM DO RÁDIO')+'    /    '+self.data.at)
            note=('A prévia e a resposta seguem a orientação configurada no Lumen.' if spatial else
                  'A entrada segue o Artemis. As outras colunas mostram a ordem dos endereços no rádio.')
            self.info.configure(text=note+' '+self.data.detail)
        else:
            self.switch.configure(text='Desfazer troca' if self.swapped else 'Trocar lados')
            self.badge.configure(text='EXEMPLO    /    SEM ENVIO')
            self.info.configure(text=self.data.detail)
        self.focus.configure(text=f'Simular Fan{self.point+1}')
        self.boxes=[(q(15+232*x/WIDTH),q(4+236*y/HEIGHT),
                     q(15+232*(x+w)/WIDTH),q(4+236*(y+h)/HEIGHT)-1) for x,y,w,h in RECTS]
        for k,(title,desc,cv,label) in enumerate(self.parts):
            card=self.data.in_cabinet(k) if spatial else self.data.cards[k]
            title.configure(text=card.name)
            desc.configure(text=card.origin)
            cv.delete('all')
            address=self.data.address(k,self.point)
            addr=self.point if spatial else address
            px=card.pixels
            def text(y,value,c=SOFT,size=13,bold=False):
                cv.create_text(q(131),q(y),text=value,fill=c,font=a.font(size,bold),anchor='center')
            if px is None:
                text(121,'Sem dados',SOFT,15)
            else:
                x,y,z,t=card.rows
                text(77,f'{x+y+z+t} / 40',TEXT,23,True)
                text(103,'pontos com cor')
                wire=k and self.data.at and not spatial
                text(142,('Banco 1' if wire else 'Esquerda')+f'   {x+y} / 20',GREEN,13,True)
                text(166,('Banco 2' if wire else 'Direita')+f'   {z+t} / 20',GREEN,13,True)
            for i,bounds in enumerate(self.boxes):
                c=px[i] if px is not None else (0,0,0)
                color=css(tuple(min(255,t*(4 if k else 1)) for t in c)) if any(c) else BG
                cv.create_rectangle(*bounds,fill=color,outline=TEXT if i==addr else EDGE,width=q(2) if i==addr else 1)
            pos='Fan'+str(self.point+1)
            if k and self.data.at and (address!=self.point or not spatial):
                pos+=f'  ·  Rádio {address+1}'
            elif not self.data.at:pos='Fan'+str(addr+1)
            label.configure(text=pos+'    ·    '+(css(px[addr]).upper() if px else '—'))

def show(app):
    panel=getattr(app,'comparison',None)
    if panel is not None and panel.window.winfo_exists():
        panel.window.deiconify()
        panel.window.lift()
        panel.refresh()
    else:
        app.comparison=panel=Panel(app)
        def release(event):
            if event.widget is panel.window:app.comparison=None
        panel.window.bind('<Destroy>',release)
    return panel
