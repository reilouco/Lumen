"""Seletor visual do Sharingan. Apenas a ação explícita na coleção altera a saída."""
from . import loops
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,GREEN,set_text

class Formas:
    def __init__(self,shelf):
        self.s=shelf
        a=self.a=shelf.a
        self.panel=a.box(shelf.pages[0],0,0,618,498)
        self.panel.place_forget()
        self.visible=False
        self.options={}
        self.last=None
        a.txt(self.panel,'Formas do Sharingan',18,8,305,34,21,TEXT,True)
        a.txt(self.panel,'Escolha uma forma para ver o giro na prévia.',19,40,567,25,14,SOFT)
        cycle=a.btn(self.panel,'Ciclo completo',lambda:self.pick('sharingan'),342,13,157,36)
        self.options['sharingan']=cycle
        self.back=a.btn(self.panel,'Voltar',self.close,507,13,93,36)
        for i,(key,title) in enumerate(loops.FORMAS.items()):
            x=15+(i%5)*119
            y=76+(i//5)*136
            b=a.btn(self.panel,title,lambda k=key:self.pick(k),x,y,111,127)
            b.configure(compound='top',font=a.font(13,True),highlightthickness=1,
                        highlightcolor=GREEN,activebackground='#254253',takefocus=True)
            self.options[key]=b
            for event,step in (('<Right>',1),('<Left>',-1),('<Down>',5),('<Up>',-5)):
                b.bind(event,lambda e,j=i,delta=step:self.move(j,delta))
        for key,b in self.options.items():
            b.bind('<Escape>',lambda e:self.close())
            b.bind('<Return>',lambda e,k=key:self.pick(k))
        self.back.bind('<Escape>',lambda e:self.close())
        self.back.bind('<Return>',lambda e:self.close())

    def move(self,index,delta):
        key=loops.SHARINGAN[1+(index+delta)%len(loops.FORMAS)]
        self.options[key].focus_set()
        return 'break'

    def open(self):
        self.s.cancel_search()
        self.visible=True
        self.a.place(self.panel,0,0,618,498)
        self.panel.lift()
        self.update()
        self.options[self.s.selected].focus_set()

    def close(self):
        if not self.visible:return
        self.visible=False
        self.panel.place_forget()
        set_text(self.s.form_btn,'Escolher forma')
        self.s.form_btn.focus_set()

    def update(self):
        if not self.visible:return
        key=self.s.selected
        if key not in self.options:
            self.close()
            return
        set_text(self.s.form_btn,'Voltar à coleção')
        if self.last==key:return
        for k,b in self.options.items():
            if self.last is not None and k not in (self.last,key):continue
            active=(k==key)
            if k=='sharingan':
                b.configure(bg=GREEN if active else ENTRY,fg=BG if active else TEXT)
            else:
                bg='#17373f' if active else PANE
                b.configure(bg=bg,fg=GREEN if active else TEXT,highlightbackground=GREEN if active else EDGE)
                self.s.photo(b,self.s.artwork_for(self.s.c.cards[k]),89,bg)
        self.last=key

    def pick(self,key):
        if key not in self.options or not self.visible:return
        self.options[key].focus_set()
        if self.s.selected==key:return
        self.s.selected=key
        self.s.feedback=''
        rows=self.s.filtered()
        idx=next((i for i,c in enumerate(rows) if c.id==key),None)
        if idx is None:self.s.show_selection()
        else:self.s.grid_page=idx//6
        self.s.draw_grid=True
        self.s.new_preview()
        self.s.update_screen()
