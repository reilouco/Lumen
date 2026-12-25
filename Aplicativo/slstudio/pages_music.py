"""A oficina inicia com uma demonstração silenciosa. O microfone nunca faz parte da seleção."""
from .widgets import *
from . import visualizer as viz,geometry

ABOUT={
 'Espectro':'32 bandas de frequência em barras radiais. O grave expande o centro.',
 'Pulso':'O núcleo cresce no ataque do grave. Anéis se afastam a cada impulso.',
 'Vinil':'O disco gira com o som. A cápsula e a borda respondem ao ritmo.',
 'Ondas':'As frequências modulam as curvas. A batida aumenta a amplitude.',
 'Aurora':'As bandas desenham luzes sobre as montanhas. A lua pulsa no grave.',
 'Órbita':'Quatro trajetórias seguem graves, médios e agudos. Cada esfera reage à própria faixa.'}
class MusicPages:
    def page_visual(self,key):
        x,y=self.columns((11,10))
        self.preview_audio=False
        info=self.panel(x,'Prévia da música','LCD   /   400 × 400',pad=14)
        art=self.canvas(info,353,353,CARD)
        note=self.label(info,'',14,GREEN,True,anchor='center')
        legend=self.hint(info,'',408)
        def preview():
            if not self.s.enabled:return self.say('Áudio do sistema indisponível neste ambiente de demonstração.',SOFT)
            self.preview_audio=not self.preview_audio
            if self.preview_audio and self.s.music and self.s.music.error:self.s.music.retry()
            set_text(toggle,'Voltar à demonstração' if self.preview_audio else 'Ouvir saída do PC')
        toggle,reset=self.buttons(info,('Ouvir saída do PC',preview),('Reconectar som',lambda:reconnect()),compact=True)
        def reconnect():
            if self.s.music:self.s.music.retry()
            if not self.preview_audio:preview()
        self.hint(info,'A prévia começa com batidas simuladas. A saída real é lida só durante a prévia ativa, uma cena musical ou a camada Batida. Sem gravação ou microfone.',412,tone=FAINT)
        p=self.panel(y,'Preset musical')
        def choices():return [('','Padrão da música'),*personal(sorted(self.conf['named_music']))]
        pick=self.choose(p,'Editar',choices(),key or self.s.rule.get('score',''),lambda:load())
        title=self.entry(p,'Nome para guardar outra versão')
        style=self.choose(p,'Visual',op.AUDIO)
        intensity=self.slider(p,'Sensibilidade',100,20,250)
        a,b=self.split(p)
        color=self.color(a,'Primeira cor',op.MUSIC['color'])
        accent=self.color(b,'Segunda cor',op.MUSIC['accent'])
        auto=self.check(p,'Usar a paleta dos dois lados da SL',True)
        self.hint(p,'As cores deste preset valem no modo Como no modelo. Em Cores você também pode sincronizar o LCD e os LEDs.',375)
        self.hint(p,'Salvar guarda o visual. Na Galeria, escolha Música e o destino.',362)
        def form():
            return op.music(dict(style=style.get(),sensitivity=intensity.get(),color=color.get(),
                                 accent=accent.get(),artemis=auto.get()))
        def load():
            name=pick.get();title.set(name)
            item=self.conf['named_music'].get(name,self.conf['music'])
            style.put(item['style']);intensity.set(item['sensitivity'])
            color.set(item['color']);accent.set(item['accent']);auto.set(item['artemis'])
        def save():
            name=clean(title.get())
            op.demand(not name or name==pick.get() or name not in self.conf['named_music'],'Escolha outro nome ou abra o preset existente.')
            data=deepcopy(self.conf)
            if name:
                op.name(name);data['named_music'][name]=form()
            else:data['music']=form()
            self.commit(data,refresh=False,msg='Preset musical salvo.')
            pick.options(choices(),name)
            self.s.saved_key=None
        def remove():
            k=pick.get()
            op.demand(k,'O padrão não pode ser excluído.')
            self.commit(op.tweak(self.conf,'named_music',k,None))
            pick.options(choices());load()
        self.buttons(p,('Salvar preset',save,True),('Excluir',remove))
        self.line(p)
        def send():
            save()
            self.open('galeria',('musica',pick.get()))
        self.btn(p,'Salvar e ir à Galeria',send)
        last=[None]
        def frame():
            config=form();t=time.monotonic()
            if self.preview_audio:
                audio=self.s.sound(config)
                px=self.a.mapped(self.a.src.status()[0])
                if px:
                    from .optics import logical
                    px=logical(px,self.a.pref.tune)
                listener=self.s.music
                message=listener.status if listener else 'Preparando saída…'
                if message=='Recebendo música' and t-listener.last_packet>.5:message='Silêncio'
            else:
                audio=viz.sample(t,config)
                from .lumen_music import choose_palette
                tones=choose_palette(self.conf['lumen'],self.s.life.current,config,t,audio[0],True)
                if tones:audio=audio[0],audio[1],dict(config,artemis=False,color=tones[0],accent=tones[2],tones=tones)
                px=None
                message='Demonstração sem som'
            set_text(note,message,GREEN)
            set_text(toggle,'Voltar à demonstração' if self.preview_audio else 'Ouvir saída do PC')
            set_text(legend,ABOUT[config['style']])
            inactive=not (audio[0] or any(audio[1]))
            state=(config,px,inactive)
            if not inactive or state!=last[0]:
                self.picture(art,viz.frame(t,audio,px),353)
            last[0]=state
        load();self.every(480 if self.general['reduce_motion'] else 67,frame)
        self.disposers.append(lambda:setattr(self,'preview_audio',False))
