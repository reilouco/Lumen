"""A oficina só abre o codificador ao salvar. A reprodução usa a cópia pronta."""
from .widgets import *
from . import films,loops
from contextlib import closing

class FilmPages:
    def discard_video(self,item):
        if not isinstance(item,library.Card) or not item.user or item.id in self.c.cards:return
        path=item.checked(self.c.root)
        thumbnail=path.with_suffix('.png')
        path.unlink(missing_ok=True)
        if thumbnail.resolve()==thumbnail and not thumbnail.is_symlink():thumbnail.unlink(missing_ok=True)
    def publish_video(self,item):
        try:self.c.add(item)
        except Exception:
            self.discard_video(item)
            raise
        self.publish(False)
        self.latest_film=item.id
        self.say(idioma.join('Salvo em ',item.category,'   ·   ',item.caption,'. Use Ver cena para exibir ou vincular ao Artemis.'))
    def film_card(self):
        op.demand(self.latest_film in self.c.cards,'Salve a cópia primeiro.')
        self.gallery(self.latest_film)
    def page_iris(self,key):
        x,y=self.columns()
        self.latest_film=''
        left=self.panel(x,'Formas da íris','Até 15 no mesmo ciclo')
        choices=list(loops.FORMAS)
        order=[choices.index(key)] if key in choices else [0,7,10,14]
        buttons=[]
        selected=self.label(left,'',13,GREEN,True)
        def flip(n):
            if n in order:order.remove(n)
            else:order.append(n)
            draw()
        def choose(all):
            order[:]=range(15) if all else []
            draw()
        def draw():
            set_text(selected,('Ordem    '+'  ›  '.join(f'{k+1:02d}' for k in order[:8])+('  …' if len(order)>8 else '')) if order else 'Escolha pelo menos uma forma.')
            for i,button in enumerate(buttons):
                col='#1e514e' if i in order else PANE
                button.configure(bg=col,fg=GREEN if i in order else SOFT)
        for j in range(3):
            parts=self.split(left,(1,1,1,1,1),gap=5,bottom=5)
            for i,p in enumerate(parts):
                n=j*5+i
                with Image.open(loops.ROOT/(choices[n]+'.png'),formats=['PNG']) as im:
                    photo=ImageTk.PhotoImage(im.resize((self.q(57),self.q(57)),Image.Resampling.LANCZOS),master=self.top)
                button=tk.Button(p,text=f'{n+1:02d}',compound='top',image=photo,font=self.font(12,True),bd=0,pady=4,
                                  activebackground='#244553',activeforeground=GREEN,cursor='hand2',command=lambda k=n:flip(k))
                button.image=photo;button.pack(fill='x')
                buttons.append(button)
        draw()
        self.buttons(left,('Todas',lambda:choose(True)),('Limpar',lambda:choose(False)),compact=True)
        self.hint(left,'Clique na ordem desejada. Marque uma única forma para manter o desenho em rotação contínua.',383)
        form=self.panel(x,pad=13)
        a,b=self.split(form)
        direction=self.choose(a,'Sentido',[(1,'Horário'),(-1,'Anti-horário')],1)
        tint=self.color(b,'Cor da íris','#ff1426')
        speed=self.slider(form,'Uma volta em',15,3,30,' s')
        hold=self.slider(form,'Tempo por forma',6,4,30,' s')
        view=self.panel(y,'Movimento contínuo')
        cv=self.canvas(view,275,275,CARD)
        with Image.open(loops.ROOT/((key if key in choices else choices[0])+'.png'),formats=['PNG']) as im:
            self.picture(cv,im.convert('RGB'),275)
        duration=self.hint(view,'',375,tone=GREEN)
        def specs():
            return dict(shapes=tuple(order),seconds=speed.get(),direction=direction.get(),color=tint.get(),hold=hold.get())
        def timing():
            n=len(order)
            t=(speed.get() if n==1 else min(hold.get(),90//max(n,1)))
            set_text(duration,(str(t*n)+' s de ciclo   ·   '+(str(t)+' s por forma' if n>1 else 'uma forma')+
                               '   ·   giro constante') if n else 'Selecione uma forma.')
        play=[None,0.,None]
        def frame():
            timing()
            if play[0] and play[2]!=specs():play[0]=None;set_text(try_btn,'Atualizar prévia')
            if play[0]:
                movie=play[0]
                t=round((time.monotonic()-play[1])*30)%movie.length
                self.picture(cv,Image.fromarray(movie.frame(t)),275)
        def preview():
            if play[0]:play[0]=None;set_text(try_btn,'Reproduzir prévia');return
            config=specs()
            def start(movie):
                play[:]=[movie,time.monotonic(),config]
                set_text(try_btn,'Pausar prévia')
                self.say('Prévia no Lumen. O vídeo salvo usa 30 quadros por segundo.')
            self.work('Preparando a íris…',lambda stop,p:films.Iris(**config),start)
        try_btn=self.btn(view,'Reproduzir prévia',preview)
        self.hint(view,'Transição suave com até 90 s por ciclo. O Lumen prepara o giro uma vez e usa a cópia na reprodução.',379)
        name=self.entry(view,'Nome na biblioteca',idioma.tr('Sharingan · meu ciclo'))
        def save():
            options=specs();title=library.clean(name.get(),64);root=self.c.root
            play[0]=None;set_text(try_btn,'Reproduzir prévia')
            self.work('Preparando animação…',lambda cancel,report:films.Iris(**options).save(root,title,cancel,report),
                      self.publish_video,discard=self.discard_video)
        self.buttons(view,('Salvar cópia',save,True),('Ver cena',self.film_card))
        self.every(67,frame)
    def page_video(self,key):
        self.latest_film=''
        x,y=self.columns()
        left=self.panel(x,'Encontre o ponto de corte')
        cards=self.cards(only=lambda c:c.kind in ('video','gif') and not isinstance(c,library.Composition) and c.user)
        def change():
            sel=selector.get()
            title.set(idioma.join(crop(self.c.cards[sel].caption,49),idioma.local(' · emenda',' · loop edit',' · raccord')) if sel else idioma.tr('Meu vídeo'))
            start.set('1');end.set('')
            for cv in (first,last,cvloop):cv.delete('frame')
            preview[0]=[]
            set_text(summary,'Clique em Sugerir corte para comparar as extremidades.')
        selector=self.choose(left,'Escolha uma cópia importada',cards,key,change)
        def add():
            self.gallery()
            if not self.job:self.d.page.import_media()
        self.btn(left,'Importar GIF ou vídeo…',add,compact=True)
        self.hint(left,'A biblioteca prepara uma cópia sem som, com 400 × 400 pixels. Volte aqui após importar.',375)
        a,b=self.split(left)
        first=self.canvas(a,158,158);last=self.canvas(b,158,158)
        start=self.entry(a,'Primeiro quadro','1')
        end=self.entry(b,'Último quadro','')
        summary=self.hint(left,'',378,tone=GREEN)
        def item():
            op.demand(selector.get() in self.c.cards,'Importe um GIF ou vídeo antes de continuar.')
            return self.c.cards[selector.get()]
        def suggest():
            card=item();root=self.c.root
            def scan(stop,_):
                with closing(films.Clip(root,card)) as clip:return clip.suggest(stop)
            def render(values):
                if selector.get()!=card.id:return
                lo,hi,n,a,b=values
                self.picture(first,a,158);self.picture(last,b,158);start.set(str(lo+1));end.set(str(hi))
                set_text(summary,f'{n} quadros na cópia   ·   {n/30:.2f} s   ·   corte sugerido'.replace('.',','))
                self.say('Ajuste os dois limites antes de gerar a emenda, se quiser.')
            self.work('Comparando o início e o fim…',scan,render)
        self.btn(left,'Sugerir corte',suggest,True)
        config=self.panel(x,pad=13)
        a,b=self.split(config,(3,2))
        method=self.choose(a,'Como fechar o ciclo',films.METHODS,films.METHODS[2])
        fade=self.entry(b,'Fusão  ·  ms','400')
        self.hint(config,'A fusão aceita 100 a 2.000 ms e usa no máximo um terço do trecho. Ida e volta preserva as duas pontas.',365)
        view=self.panel(y,'Prévia da emenda')
        cvloop=self.canvas(view,283,283,CARD)
        preview=[[],0.]
        feedback=self.hint(view,'',377)
        def run():
            if preview[0]:
                n=int((time.monotonic()-preview[1])*30)%len(preview[0])
                self.picture(cvloop,preview[0][n],283)
        def make(save):
            card=item();root=self.c.root
            lo=integer(start,'primeiro quadro')-1;hi=integer(end,'último quadro')
            style=method.get()
            ms=integer(fade,'fusão') if style==films.METHODS[2] else 0
            if ms:op.number(ms,100,2000)
            preview[0]=[]
            txt=library.clean(title.get(),64) if save else ''
            def work(stop,progress):
                with closing(films.Clip(root,card)) as clip:
                    size,overlap=clip.prepare(lo,hi,style,ms/1000)
                    if save:return clip.save(root,txt,lo,hi,style,ms/1000,stop,progress)
                    a=Image.fromarray(clip.get(lo));b=Image.fromarray(clip.get(hi-1))
                    frames=[]
                    for fr in clip.output(lo,hi,style,overlap,True):
                        films.check(stop)
                        frames.append(Image.fromarray(fr).resize((283,283),Image.Resampling.BILINEAR))
                    return size,frames,a,b
            def show(data):
                if save:return self.publish_video(data)
                if selector.get()!=card.id:return
                size,seq,a,b=data
                self.picture(first,a,158);self.picture(last,b,158)
                preview[:]=[seq,time.monotonic()]
                set_text(feedback,f'{size/30:.2f} s no resultado. A prévia repete só a emenda.'.replace('.',',',1))
                self.say('Compare o fim com o começo. A cópia selecionada continua intacta.')
            self.work('Preparando a cópia…' if save else 'Preparando emenda…',work,show,
                      discard=self.discard_video if save else None)
        self.buttons(view,('Ver emenda',lambda:make(False)),('Pausar',lambda:preview.__setitem__(0,[])),compact=True)
        self.line(view)
        title=self.entry(view,'Nome da nova cópia')
        self.buttons(view,('Salvar cópia',lambda:make(True),True),('Ver cena',self.film_card))
        self.hint(view,'A prévia usa poucos quadros na memória. Para ver a animação completa, abra a cópia salva na Biblioteca.',365)
        change()
        if not cards:set_text(summary,'Nenhuma mídia pessoal disponível. Importe um arquivo para começar.',WARM)
        self.every(66,run)
