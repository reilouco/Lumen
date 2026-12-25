"""Edição e transporte da fila do LCD. O relógio de execução pertence a Daily."""
import math
import time
from . import ui_local as tk
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,FAINT,GREEN,VIOLET,WARM,set_text
from . import program,loops,idioma

def short(text,n):
    text=idioma.tr(text)
    return text if len(text)<=n else idioma.verbatim(text[:n-1].rstrip()+'…')

class SequencePage:
    ROWS=5
    def __init__(self,shelf,page):
        self.s=shelf
        self.a=a=shelf.a
        self.c=shelf.c
        self.d=shelf.daily
        self.index=-1
        self.key=None
        self.page=0
        self.keys=[]
        self.rows=[]
        self.last=None
        self.tick_at=0.
        l=a.box(page,0,0,588,498)
        r=a.box(page,602,0,430,498)
        self.title=a.txt(l,'Minha sequência',20,10,322,37,20,TEXT,True)
        self.length=a.txt(l,'',342,11,225,36,14,SOFT,True,'e')
        self.empty=a.txt(l,'Escolha uma cena à direita e clique em Adicionar.\nVocê também pode usar + Sequência na coleção.',35,116,518,110,16,SOFT,False,'center')
        self.games=a.btn(l,f'Adicionar os {len(loops.ARENA)} jogos',self.add_games,164,230,260,40)
        self.games.place_forget()
        for i in range(self.ROWS):
            row=a.box(l,14,55+62*i,560,57,PANE)
            num=a.txt(row,'',4,0,43,57,14,SOFT,True,'center')
            pic=a.place(tk.Label(row,bg=PANE,bd=0),49,6,45,45)
            title=a.txt(row,'',109,4,311,27,16,TEXT,True)
            sub=a.txt(row,'',109,30,313,21,13,SOFT)
            dur=a.txt(row,'',421,0,121,57,16,VIOLET,True,'e')
            group=(row,num,pic,title,sub,dur)
            for w in group:
                w.configure(cursor='hand2')
                w.bind('<Button-1>',lambda e,j=i:self.select(self.page*self.ROWS+j))
                w.bind('<MouseWheel>',lambda e:self.turn(-1 if e.delta>0 else 1))
            self.rows.append(group)
        self.up=a.btn(l,'↑  Subir',lambda:self.move(-1),14,380,104,37)
        self.down=a.btn(l,'↓  Descer',lambda:self.move(1),124,380,104,37)
        self.delete=a.btn(l,'Retirar',self.remove,234,380,113,37)
        self.prev=a.btn(l,'‹',lambda:self.turn(-1),415,380,42,37)
        self.pages=a.txt(l,'',458,380,72,37,13,SOFT,True,'center')
        self.next=a.btn(l,'›',lambda:self.turn(1),531,380,42,37)
        self.hint=a.txt(l,'',18,432,553,51,13,SOFT,False,'w',True)
        self.mode=a.txt(r,'',21,10,392,27,12,GREEN,True)
        self.playing=a.txt(r,'',21,37,392,32,20,TEXT,True)
        self.time=a.txt(r,'',21,70,392,25,13,SOFT)
        self.track=a.box(r,21,104,388,5,EDGE)
        self.bar=a.box(self.track,0,0,1,5,GREEN)
        self.backward=a.btn(r,'‹',lambda:self.skip(-1),21,125,43,40)
        self.forward=a.btn(r,'›',lambda:self.skip(1),71,125,43,40)
        self.start=a.btn(r,'Iniciar sequência',self.activate,122,125,287,40,primary=True)
        self.start.configure(disabledforeground=BG)
        self.fixed=a.btn(r,'',self.fixed_mode,21,173,388,36)
        a.line(r,21,225,388)
        self.editor=a.txt(r,'Cena',21,235,389,27,15,TEXT,True)
        self.scene=a.combo(r,('Escolher cena',),0,self.suggest,21,267,388)
        a.txt(r,'Duração em segundos',21,316,230,31,14,SOFT)
        self.seconds=tk.StringVar(value='30')
        box=tk.Entry(r,textvariable=self.seconds,bg=ENTRY,fg=TEXT,insertbackground=GREEN,relief='flat',
                     highlightthickness=1,highlightbackground=EDGE,highlightcolor=GREEN,font=a.font(16,True),justify='center')
        a.place(box,271,315,138,35)
        box.bind('<Return>',lambda e:self.save(self.index<0))
        self.add=a.btn(r,'+  Adicionar',lambda:self.save(True),21,365,182,41)
        self.edit=a.btn(r,'Alterar item',lambda:self.save(False),211,365,198,41)
        a.txt(r,'As cenas se repetem na ordem da lista. Um perfil vinculado pausa a sequência. Ao sair, ela volta de onde parou.',21,416,387,69,13,SOFT,False,'w',True)

    def options(self):
        self.keys=list(self.c.cards)
        self.scene.configure(values=[idioma.join(short(c.caption,30),'   /   ',short(c.category,16)) for c in self.c.cards.values()])

    def open(self):
        self.options()
        self.select(min(max(0,self.index),len(self.c.slots)-1))
        if self.index<0 and self.s.selected in self.keys:
            self.scene.current(self.keys.index(self.s.selected))
            self.suggest()
        self.last=None
        self.refresh(True)

    def suggest(self):
        k=self.keys[self.scene.current()]
        self.seconds.set(str(loops.LOOPS[k][2] if k in loops.SHARINGAN or k in loops.ARENA or k in loops.ESTREIAS else 30))

    def add_games(self):
        if self.c.slots:return
        self.options()
        items=[program.Slot(k,loops.LOOPS[k][2]) for k in loops.ARENA]
        self.write(items,0,None)

    def append(self,k):
        self.options()
        self.scene.current(self.keys.index(k))
        self.suggest()
        self.save(True)

    def select(self,index):
        if index>=len(self.c.slots):return
        self.index=index
        if index>=0:
            s=self.c.slots[index]
            self.page=index//self.ROWS
            self.scene.current(self.keys.index(s.card))
            self.seconds.set(str(s.seconds))
        else:
            self.page=0
            self.scene.current(0)
            self.suggest()
        self.last=None
        self.refresh(True)

    def turn(self,step):
        page=self.page+step
        if 0<=page and page*self.ROWS<len(self.c.slots):self.select(page*self.ROWS)

    def write(self,slots,focus,keep):
        try:
            self.d.set_slots(slots,bool(slots and self.c.cycling),keep=keep)
            self.select(focus)
        except Exception as exc:self.a.warn(str(exc))

    def move(self,step):
        i=self.index
        j=i+step
        slots=list(self.c.slots)
        if i<0 or j<0 or j>=len(slots):return
        slots[i],slots[j]=slots[j],slots[i]
        k=self.d.course.index
        self.write(slots,j,j if k==i else i if k==j else k)

    def remove(self):
        if self.index<0:return
        slots=list(self.c.slots)
        del slots[self.index]
        k=self.d.course.index
        self.write(slots,min(self.index,len(slots)-1),None if k==self.index else k-int(k>self.index))

    def save(self,add):
        text=self.seconds.get().strip()
        if not (text.isdecimal() and len(text)<=5 and program.MIN<=int(text)<=program.MAX):
            return self.a.warn('Escolha de 3 a 86.400 segundos inteiros por item.')
        if self.scene.current()<0:return
        s=program.Slot(self.keys[self.scene.current()],int(text))
        items=list(self.c.slots)
        keep=self.d.course.index
        if add:
            items.append(s)
            self.write(items,len(items)-1,keep)
        elif self.index>=0:
            if keep==self.index and items[keep].card!=s.card:keep=None
            items[self.index]=s
            self.write(items,self.index,keep)

    def activate(self):
        if not self.c.slots:return
        try:
            self.d.set_slots(self.c.slots,True)
            self.refresh(True)
        except Exception as exc:self.a.warn(str(exc))

    def fixed_mode(self):
        try:
            self.d.set_fixed(self.c.cards[self.c.base.card])
            self.refresh(True)
        except Exception as exc:self.a.warn(str(exc))

    def skip(self,step):
        if not self.c.cycling or self.d.owner:return
        try:self.d.apply_program(step=step)
        except Exception as exc:self.a.warn(str(exc))
        self.refresh(True)

    def refresh(self,force=False):
        now=time.monotonic()
        if not force and now<self.tick_at:return
        self.tick_at=now+.25
        c=self.c
        d=self.d
        track=d.course
        items=c.slots
        if len(self.keys)!=len(c.cards):self.options()
        n=len(items)
        mark=track.index if c.cycling else -1
        key=(mark,items,c.base.card,self.page,self.index,d.owner,c.follow)
        if self.last!=key:
            self.last=key
            set_text(self.title,'Minha sequência')
            set_text(self.length,('1 cena' if n==1 else f'{n} cenas')+'   ·   '+program.duration(sum(s.seconds for s in items)))
            if n:
                self.empty.place_forget()
                self.games.place_forget()
            else:
                self.a.place(self.empty,35,116,518,110)
                self.a.place(self.games,164,230,260,40)
            for j,group in enumerate(self.rows):
                row,num,pic,label,theme,duration=group
                i=j+self.ROWS*self.page
                if i>=n:
                    row.place_forget()
                    continue
                self.a.place(row,14,55+62*j,560,57)
                bg='#17383f' if i==self.index else PANE
                for widget in group:widget.configure(bg=bg)
                row.configure(highlightthickness=1,highlightbackground=GREEN if i==self.index else EDGE)
                card=c.cards[items[i].card]
                set_text(num,'●' if i==mark else f'{i+1:02d}',GREEN if i==mark else FAINT)
                self.s.photo(pic,self.s.artwork_for(card),45,bg)
                set_text(label,short(card.caption,34))
                set_text(theme,short(card.theme,31))
                set_text(duration,program.duration(items[i].seconds))
            pages=max(1,(n+self.ROWS-1)//self.ROWS)
            set_text(self.pages,f'{self.page+1} / {pages}')
            for button,active in ((self.up,self.index>0),(self.down,0<=self.index<n-1),
                                  (self.delete,n),(self.prev,self.page),(self.next,self.page+1<pages),
                                  (self.edit,n),(self.start,n),(self.forward,n>1 and c.cycling and not d.owner),
                                  (self.backward,n>1 and c.cycling and not d.owner)):
                button.configure(state='normal' if active else 'disabled')
            set_text(self.start,'Reiniciar sequência' if c.cycling else 'Iniciar sequência')
            set_text(self.editor,f'Editar item {self.index+1} ou adicionar' if n else 'Adicionar cena')
            set_text(self.fixed,'Aplicar cena padrão   ·   '+short(c.cards[c.base.card].name,26))
        active=bool(d.usb_scene is not None or d.live.busy() or d.native_lcd())
        if d.owner:
            state='PRIORIDADE DO ARTEMIS'
            detail=short(idioma.verbatim(d.owner.name),42)
        elif c.cycling:
            state=f'SEQUÊNCIA   /   {mark+1:02d} DE {n:02d}'
            detail='Em repetição'
        else:
            state='CENA PADRÃO'
            detail='Até a próxima troca de perfil' if c.follow else 'Reprodução contínua'
        if not active:state+='   ·   LCD EM PAUSA'
        set_text(self.mode,state,VIOLET if d.owner else GREEN)
        set_text(self.playing,short(c.cards[d.choice.card].caption,30))
        if c.cycling and track.items:
            left=track.remaining(now)
            frac=min(1.,max(0.,1-left/track.items[track.index].seconds))
            self.a.place(self.bar,0,0,max(1,388*frac),5)
            if d.owner:detail=short(detail,22)+'   ·   fila pausada em '+program.duration(math.ceil(left))
            else:detail=program.duration(math.ceil(left))+' restantes   ·   segue '+short(c.cards[items[(mark+1)%n].card].name,23)
        else:self.bar.place_forget()
        set_text(self.time,detail)
        set_text(self.hint,('Salvo automaticamente. Retirar uma cena da sequência preserva o arquivo na coleção.'
                             if active else 'Escolhas salvas. Para enviar ao visor, use o botão do LCD na parte superior.'))
