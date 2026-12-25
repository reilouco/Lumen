"""Mapa ao vivo e simulação local das quatro fileiras."""
from .widgets import *
from . import geometry,fileiras,optics,wire,color,ambient
from struct import iter_unpack

def rgb(p):
    return '#%02x%02x%02x'%tuple(p)
def flatten(px):return bytes(y for x in px for y in x)
def unflatten(data):return tuple(iter_unpack('BBB',data))
def mapped(px,tune):return optics.logical(fileiras.direct(flatten(px),tune),tune)
def sample(field,x,y,t):
    # A mesma frente passa pela SL, RAM e fita. X e Y estão no mapa do Artemis.
    d=(x+0.12*y-t*181)%475
    q=max(0.,1-abs(d-86)/58)
    z=max(0.,1-abs(d-205)/62)
    return (round(18+208*z),round(21+206*q),round(45+202*q+90*z))
def simulated(t,mode):
    if mode=='Branco neutro':return ((212,212,212),)*84
    if mode=='Varredura':
        points=(*geometry.CENTERS,*((i*20+9,280) for i in range(20)),
                *((189+j*20,i*20+9) for j in range(2) for i in range(12)))
        return tuple(sample(i,x,y,t) for i,(x,y) in enumerate(points))
    return (*geometry.palette(),*((111,84+7*i,210) for i in range(20)),*geometry.palette()[0:12],*geometry.palette()[20:32])

def mark(p):
    return ('#122339' if sum(p)>340 else '#e1ecff')
class Cabinet:
    def __init__(self,h,parent,*,w=406,edit=False):
        self.h=h;self.cv=cv=h.canvas(parent,w,323)
        self.edit=edit;self.items=[]
        self.px=[None]*84
        self.selection=set();self.hot=-1;self.change=None
        self.guide=[]
        self.q=q=h.q
        ox=(w-400)//2
        cv.create_oval(q(ox+56),q(86),q(ox+180),q(210),outline='#31485e',width=q(2),fill='#0f1f30')
        cv.create_text(q(ox+118),q(137),text='SL LCD',font=h.font(15,True),fill=TEXT)
        cv.create_text(q(ox+118),q(159),text='40   /   LED',font=h.font(11),fill=SOFT)
        for cx,label in ((118,'SL   ·   lado do vidro'),(290,'RAM 1'),(350,'RAM 2')):
            cv.create_text(q(ox+cx),q(15),text=label,font=h.font(12,True),fill=SOFT)
        def rect(x,y,a,b,i):
            x+=ox
            box=cv.create_rectangle(q(x),q(y),q(x+a),q(y+b),fill=PANE,outline='#34516d',width=1)
            txt=None
            if i<40:
                txt=cv.create_text(q(x+a/2),q(y+b/2),text=str(i+1),font=h.font(10,True),fill=SOFT)
            self.items.append((box,txt))
            self.guide.append((x,y,x+a,y+b))
        for i,(x,y,wid,hi) in enumerate(geometry.RECTS):
            outer=geometry.ORDER[i][1] is False
            xx=13 if outer and x<86 else 207 if outer else 36+(x-11)*.987
            if not outer and x>86:xx-=4
            rect(xx,y+29,19,17 if not outer else 19,i)
        for i in range(20):rect(i*20+2,285,16,14,i+40)
        for j in range(2):
            for i in range(12):rect(274+j*60,29+i*20,32,17,60+i+j*12)
        cv.create_text(q(ox+200),q(312),text='FITA   /   1  →  20     •     vista linear do Artemis',fill=SOFT,font=h.font(12))
        self.tip=h.hint(parent,'Passe o mouse para ver o endereço e a cor.',396,tone=GREEN)
        cv.bind('<Motion>',self.hover)
        if edit:
            cv.bind('<Button-1>',self.press)
            cv.bind('<B1-Motion>',self.drag)
    def where(self,e):
        x=e.x/self.h.a.ratio;y=e.y/self.h.a.ratio
        return next((i for i,(l,t,r,b) in enumerate(self.guide) if l-1<=x<=r+1 and t-1<=y<=b+1),-1)
    def hover(self,e):
        self.hot=self.where(e);self.describe()
    def describe(self):
        i=self.hot
        if i<0:return
        if i<40:msg=fileiras.label(i,40)
        elif i<60:msg='OpenRGB    ·    Fita '+str(i-39)
        else:msg='OpenRGB    ·    RAM '+str(1+(i-60)//12)+'  /  '+str((i-60)%12+1)
        p=self.px[i]
        set_text(self.tip,msg+'    '+(rgb(p).upper() if p is not None else 'sem leitura'))
    def press(self,e):
        i=self.where(e)
        if 0<=i<40:
            self.add=i not in self.selection
            self.drag(e)
    def drag(self,e):
        i=self.where(e)
        if not (0<=i<40) or not hasattr(self,'add'):return
        if self.add:self.selection.add(i)
        else:self.selection.discard(i)
        self.select(self.selection);self.hover(e)
    def select(self,items):
        self.selection=set(items)
        for i,(box,_) in enumerate(self.items[:40]):
            self.cv.itemconfigure(box,outline=GREEN if i in self.selection else '#34516d',width=self.q(2) if i in self.selection else 1)
        if self.change:self.change()
    def paint(self,colors):
        for i,((box,text),p) in enumerate(zip(self.items,colors)):
            if self.px[i]==p:continue
            self.cv.itemconfigure(box,fill=rgb(p) if p is not None else PANE)
            if text:self.cv.itemconfigure(text,fill=mark(p) if p is not None else SOFT)
        self.px=colors
        self.describe()

class LightPages:
    def source_for(self,mode,now):
        if mode in ('Artemis ao vivo','Lote confirmado'):
            f,rate,_=self.a.src.status()
            extra=self.a.src.surroundings() or (None,)*44
            if mode=='Lote confirmado':
                out=self.a.out
                last=getattr(out,'cached',None)
                if last and getattr(out,'last_confirmed',None):
                    return (*optics.logical(last,self.a.pref.tune),*extra),'Lote '+str(out.last_confirmed[0])+'   ·   amostra RGB do receptor'
                return ((None,)*40+tuple(extra),'Sem lote confirmado nesta conexão.')
            if f and 0<=f.age<1200:
                return (*f.pixels,*extra),f'Entrada   ·   {rate:.1f} quadros/s   ·   projeção local'
            return ((None,)*40+tuple(extra),'Aguardando uma amostra do Artemis.')
        return simulated(now,mode),'Simulação na janela    ·    nenhum envio'
    def enable_map(self):
        if self.s.enabled:
            self.a.src.cabinet_preview(True)
            self.disposers.append(lambda:self.a.src.cabinet_preview(False))
    def page_ambilight(self,key):
        x,y=self.columns((11,10))
        panel=self.panel(x,'Prévia da calibração')
        self.btn(panel,'LCD, FPS e dados no Ambilight',lambda:self.open('ambield'),compact=True)
        self.enable_map()
        source=self.choose(panel,'Origem',['Gradiente','Artemis ao vivo','Varredura','Branco neutro'],'Gradiente')
        cab=Cabinet(self,panel)
        caption=self.hint(panel,'',415)
        test=self.check(panel,'Comparar com a entrada sem os ajustes locais',False)
        self.hint(panel,'O atraso só pode retardar a SL. Se ela já acender depois da RAM, deixe em zero. A simulação não mede o tempo físico do rádio.',405)
        data=[None];current=[0];cache=[None,None]
        ctrl=self.panel(y,'Fileiras da SL')
        scope=self.scope(ctrl,lambda:load(),key)
        if key and key not in dict(scope.items):
            scope.options([*scope.items,(key,'Nova exceção   /   '+key.partition('|')[2])],key)
        row=self.choose(ctrl,'Fileira',[*enumerate(op.ROW_NAMES)],0,lambda:switch())
        fields=[]
        for i,(name,lo,hi) in enumerate((('Intensidade',0,100),('Vermelho',0,100),('Verde',0,100),('Azul',0,100),('Gama × 100',50,250))):
            fields.append(self.slider(ctrl,name,100,lo,hi,'%' if i!=4 else ''))
        level=self.slider(ctrl,'Brilho das quatro fileiras',100)
        self.buttons(ctrl,('Zerar correções',lambda:reset()),('Copiar às quatro',lambda:copy()),compact=True)
        low=self.panel(y,'Sombras, clarões e sincronia')
        z,w,h=self.split(low,(1,1,1))
        black=self.entry(z,'Apagar ≤',0);high=self.entry(w,'Religar ≥',0);delay=self.entry(h,'Atraso · ms',0)
        flash=self.slider(low,'Reduzir picos brancos',0)
        mask=self.choose(low,'Máscara',[('','Sem máscara'),*self.conf['masks']])
        self.hint(low,'Para o preto, comece em 5 e 9. Use 0 nos dois para o modo fiel. Atraso de 0 a 95 ms.',365)
        def flush():
            data[0]['rows'][current[0]]=[v.get() for v in fields]
        def display():
            for widget,v in zip(fields,data[0]['rows'][current[0]]):widget.set(v)
        def switch():
            flush();current[0]=row.get();display()
        def copy():
            flush()
            data[0]['rows']=[data[0]['rows'][current[0]][:] for _ in range(4)]
            self.say('Valores copiados na prévia. Salve para aplicar.',SOFT)
        def reset():
            data[0]['rows'][current[0]]=op.DEFAULT_ROW[:]
            display()
        def load():
            data[0]=deepcopy(op.pick(self.conf,'looks',scope.get(),op.LOOK));s=data[0]
            display();level.set(s['level'])
            for item,key in [(black,'low'),(high,'high'),(delay,'delay'),(flash,'flash')]:item.set(s[key])
            mask.put(s['mask'])
        def form():
            flush()
            return op.look(dict(data[0],level=level.get(),low=integer(black,'apagar'),high=integer(high,'religar'),
                                 flash=flash.get(),delay=integer(delay,'atraso'),mask=mask.get()))
        def save():
            self.commit(op.tweak(self.conf,'looks',scope.get(),form()),msg='Calibração aplicada ao escopo escolhido. Os 40 endereços foram mantidos.')
        def clear():
            self.commit(op.tweak(self.conf,'looks',scope.get(),None),msg='Ajuste local retirado. Usando a calibração herdada.');load()
        self.buttons(low,('Salvar ajustes',save,True),('Herdar do geral',clear))
        shortcut=self.panel(x,'Aplicação')
        self.buttons(shortcut,('Salvar ajustes',save,True),('Máscaras',lambda:self.open('gabinete',scope.get())))
        def preview():
            now=time.monotonic()
            try:cfg=form()
            except ValueError as exc:
                set_text(caption,str(exc),WARM);return
            original,msg=self.source_for(source.get(),now)
            if original[0] is not None and not test.get():
                item=(cfg,source.get())
                if cache[0]!=item:
                    cache[:]=[deepcopy(item),optics.Optics(cfg,self.conf['masks'].get(cfg['mask']))]
                px=unflatten(cache[1].input(flatten(original[:40]),now))
                original=(*mapped(px,self.a.pref.tune),*original[40:])
            cab.paint(original)
            set_text(caption,msg,GREEN)
        load();self.every(50,preview)
    def page_gabinete(self,key):
        x,y=self.columns((11,10))
        panel=self.panel(x,'Fan, memória e fita')
        self.enable_map()
        source=self.choose(panel,'Origem',['Artemis ao vivo','Lote confirmado','Gradiente','Varredura','Branco neutro'],
                           'Artemis ao vivo' if self.s.enabled else 'Gradiente')
        cab=Cabinet(self,panel,edit=True)
        status=self.hint(panel,'',415)
        self.hint(panel,'Clique ou arraste na SL para marcar pontos. O lote confirmado é uma amostra do receptor. As cores da RAM e da fita vêm do OpenRGB.',406)
        self.hint(panel,'O modo de comparação ignora a máscara em edição. O desenho preserva o mapa linear da fita do Artemis.',407,tone=FAINT)
        mask=[100]*40
        panel2=self.panel(y,'Máscara por endereço')
        scope=self.scope(panel2,lambda:load())
        if key and key in dict(scope.items):scope.put(key)
        def options():return [('','＋   Nova máscara'),*self.conf['masks']]
        chooser=self.choose(panel2,'Editar máscara',options(),'',lambda:load(True))
        name=self.entry(panel2,'Nome')
        a,b=self.split(panel2)
        lo=self.entry(a,'Fan inicial',1);hi=self.entry(b,'Fan final',12)
        def select():
            f=integer(lo);l=integer(hi);op.number(f,1,40);op.number(l,f,40)
            cab.select(range(f-1,l))
        self.buttons(panel2,('Marcar intervalo',select),('Limpar seleção',lambda:cab.select([])),compact=True)
        current=self.label(panel2,'',13,GREEN)
        value=self.slider(panel2,'Brilho dos pontos selecionados',45)
        def edit(set_to=None):
            op.demand(cab.selection,'Marque pelo menos um LED da SL.')
            for i in cab.selection:mask[i]=value.get() if set_to is None else set_to
            summary()
        self.buttons(panel2,('Aplicar à prévia',edit),('Apagar',lambda:edit(0)),('100%',lambda:edit(100)),compact=True)
        compare=self.check(panel2,'Comparar sem a máscara em edição',False)
        def summary():
            count=sum(v!=100 for v in mask)
            set_text(current,f'{len(cab.selection)} marcados    ·    {count} com brilho ajustado')
        cab.change=summary
        def load(chosen=False):
            if not chosen:chooser.put(op.pick(self.conf,'looks',scope.get(),op.LOOK)['mask'])
            k=chooser.get()
            mask[:]=self.conf['masks'].get(k,[100]*40)
            name.set(k)
            cab.select([])
        def save():
            k=clean(name.get());op.name(k)
            op.demand(k not in self.conf['masks'] or k==chooser.get(),'Selecione a máscara para editar ou use outro nome.')
            data=op.tweak(self.conf,'masks',k,mask[:]);t=scope.get()
            data['looks'][t]=dict(op.pick(self.conf,'looks',t,op.LOOK),mask=k)
            self.commit(data,msg='Máscara salva e vinculada. As demais fileiras mantêm seus ajustes.')
            chooser.options(options(),k);compare.set(False)
        def unlink():
            t=scope.get()
            self.commit(op.tweak(self.conf,'looks',t,dict(op.pick(self.conf,'looks',t,op.LOOK),mask='')),msg='Máscara desvinculada.')
            load()
        self.buttons(panel2,('Salvar e vincular',save,True),('Desvincular',unlink))
        self.hint(panel2,'Uma máscara pode ser reutilizada. Alterações no mesmo nome valem para todos os vínculos.',365)
        def render():
            raw,msg=self.source_for(source.get(),time.monotonic())
            if source.get()!='Lote confirmado' and raw[0] is not None and not compare.get():
                p=tuple(tuple(round(v*mask[i]/100) for v in c) for i,c in enumerate(raw[:40]))
                raw=(*p,*raw[40:])
            cab.paint(raw)
            set_text(status,msg,SOFT)
        load();self.every(66,render)
