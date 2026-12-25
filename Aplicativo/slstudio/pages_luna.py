"""Guarda o nome e a skin separadamente do progresso."""
from .widgets import *
from . import luna,organismo,amostras,rituais,coreografia as cg
from .dials import Dial
from .cards import Tile

class LunaPages:
    def page_criatura(self,key):
        self._life_criatura(key)
    def page_luna(self,key):
        cfg=self.life_settings
        a,b=self.columns((12,9))
        table=self.row(a)
        self.label(table,'Coleção chibi    /    12 skins',17,TEXT,True,bottom=11)
        grid=self.row(table)
        cards={}
        skin=[cfg['skin']]
        def select(n):
            skin[0]=n
            for other,t in cards.items():t.state('chosen',n==other)
            set_text(caption,n,luna.ACCENTS[luna.NAMES.index(n)])
            render()
        for i,k in enumerate(luna.NAMES[:-1]):
            col=i%4
            grid.columnconfigure(col,weight=1,uniform='chibi')
            tile=Tile(self,grid,97,lambda k=k:select(k))
            tile.grid(row=i//4,column=col,sticky='new',padx=(self.q(7) if col else 0,0),pady=(0,self.q(9)))
            tile.change(luna.sprite(k,size=self.q(125)),k,chosen=k==skin[0],round_lcd=False)
            cards[k]=tile
        self.buttons(a,('Skin clássica',lambda:select('Clássica')),('Personalidade e itens',lambda:self.open('criatura')),compact=True)
        self.hint(a,'Trocar de skin mantém o nome, o nível e as conquistas. Escolha um acessório em Personalidade e itens.',435,top=6)
        box=self.panel(b,pad=14)
        caption=self.label(box,skin[0],17,luna.ACCENTS[luna.NAMES.index(skin[0])],True,anchor='center')
        canvas=self.canvas(box,214,214,CARD)
        buddy=self.s.life.current.buddy
        xp=self.label(box,'',13,SOFT,True,anchor='center')
        def reset():
            nonlocal start
            start=time.monotonic()
            render()
        mood=self.choose(box,'Simular reação',[('actual','Estado atual'),('all','Passeio pelas 9 reações')]+list(organismo.MOODS.items()),'actual',reset)
        def demo():
            state=emotion_now()
            if skin[0]!=self.life_settings['skin'] or clean(name.get())!=self.life_settings['nickname']:
                raise ValueError('Salve o nome e a skin antes de testar no visor.')
            self._try(rituais.make('manual',organismo.MOODS[state],scene='lumi',arg=state,effect='Sem efeito'),7)
        self.buttons(box,('Testar reação  ·  7 s',demo),('Encerrar teste',self._cancel_try),compact=True)
        name=self.entry(box,'Nome do mascote',cfg['nickname'])
        row=self.row(box)
        self.btn(row,'Eclipse',lambda:name.set('Eclipse'),side='right',compact=True,size=13)
        self.btn(row,'Luna',lambda:name.set('Luna'),side='right',compact=True,size=13)
        self.label(row,'Sugestões',13,SOFT,top=8)
        self.hint(box,'Ou digite um nome personalizado.',300)
        def save(show=False):
            nick=clean(name.get())
            op.demand(nick,'Digite um nome ou escolha uma sugestão.')
            op.name(nick,48)
            self._save_life(dict(self.life_settings,skin=skin[0],nickname=nick),idioma.join(idioma.verbatim(nick),'    ·    ',skin[0],'    /    Alterações salvas.'))
            set_text(self.head,'Mascote   ·   '+crop(nick,22))
            if show:self.open('galeria','lumi')
        self.buttons(box,('Salvar',save,True),('Salvar e ir à Galeria',lambda:save(True)))
        self.hint(box,'A Galeria permite escolher onde exibir o mascote.',355,bottom=0)
        start=time.monotonic();dial=Dial('lumi')
        def emotion_now():
            emotion=mood.get()
            if emotion=='all':return cg.DEMO[int((time.monotonic()-start)/4.5)%len(cg.DEMO)]
            return self.s.life.current.buddy.mood if emotion=='actual' else emotion
        def render():
            buddy=self.s.life.current.buddy
            t=time.monotonic()-start if not self.general['reduce_motion'] else 1.1
            emotion=emotion_now()
            tmp=dict(cfg,skin=skin[0],nickname=clean(name.get())[:48] or '…')
            chosen=rituais.COSTUMES.index(tmp['costume'])
            v=amostras.values(tmp,t,emotion,level=buddy.level,fraction=buddy.fraction,
                              outfit=chosen-1 if chosen else min(buddy.level-1,4))
            self.picture(canvas,dial.draw(v,amostras.pixels(t),t=t),214)
            set_text(xp,f'Nível {buddy.level}    ·    {buddy.xp} XP    ·    '+organismo.MOODS[emotion])
        name.trace_add('write',lambda *_:self.call(render))
        self.every(83 if not self.general['reduce_motion'] else 1200,render)
        self.luna_form=dict(name=name,mood=mood,tiles=cards,skin=skin,select=select,save=save,reset=reset,demo=demo)
