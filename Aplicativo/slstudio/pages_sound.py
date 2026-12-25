"""Música no gabinete e no LCD. A simulação fica no editor, separada do áudio real."""
from .widgets import *
from . import presets as ps,visualizer,lumen_music,idioma
from .caseview import RigView,lit
from .pages_cabinet import music_preset,suggested
from .cards import toggle,link

HELP={
    'Espectro':'Três tons do arco-íris percorrem as barras de baixo para cima.',
    'Cor fixa':'Só o primeiro tom é usado. A altura acompanha o som, sem pico branco.',
    'Degradê personalizado':'Escolha as cores da base, do meio e do topo nas amostras abaixo.',
    'Ciclo de cores':'Muda o tom de todo o conjunto continuamente.',
    'No ritmo':'As batidas acentuam a passagem entre as três cores escolhidas.',
    'Cores da capa':'Usa a capa atual do Spotify. Se ela faltar, usa as três cores abaixo.',
    'Cores do modelo':'Segue as duas cores do visual de música com uma ponta clara.',
    'Como no modelo':'Respeita as cores e a opção do Artemis no próprio visual do LCD.',
    'Mesmas cores dos LEDs':'Sincroniza a paleta do visor com as barras do gabinete.'}
def gradient(h,p):
    cv=tk.Canvas(p,bg=CARD,bd=0,highlightthickness=0,height=h.q(24),width=1)
    cv.pack(fill='x',pady=(h.q(5),h.q(5)))
    cv.recent=None
    def paint(c):
        w=cv.winfo_width()
        if w<10 or cv.recent==(w,c):return
        cv.recent=(w,c)
        row=Image.new('RGB',(3,1));row.putdata([tuple(ui.rgb(x)) for x in c])
        stripe=Image.new('RGB',(w,h.q(19)),CARD)
        strip=row.resize((round(w*1.5),h.q(19)),Image.Resampling.BILINEAR)
        stripe.paste(strip,(-round(w*.25),0))
        mask=Image.new('L',stripe.size);ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h.q(19)-1),h.q(8),fill=255)
        stripe.putalpha(mask)
        cv.im=ImageTk.PhotoImage(stripe,master=cv)
        cv.delete('all');cv.create_image(w/2,h.q(12),image=cv.im)
    return paint

class SoundPages:
    def page_musica(self,key):
        x,y=self.columns((11,11))
        editing=isinstance(key,ps.Preset) and key.mode==1
        cfg=self.conf['lumen']
        if editing:
            cfg=dict(ps.response(cfg,key),mask=key.mask,source=key.source,rate=key.speed,amount=key.intensity,colors=list(key.colors))
        mix=self.s.mix
        body=self.panel(x,pad=14)
        top=self.row(body)
        switch=self.btn(top,'',lambda:switch_input(),side='right',size=12,compact=True,pady=0)
        switch.configure(width=self.q(140))
        note=self.label(top,'Prévia',16,TEXT,True,top=3)
        rig=RigView(self,body,width=366,edit=True)
        state={'live':bool(self.s.enabled),'last':None,'mask':list(cfg['mask']),'stroke':'0','flip':cfg['flip'],'level':None}
        self.disposers.append(mix.cancel)
        def switch_input():
            if not self.s.enabled:return self.say('O áudio está desativado nesta prévia local.',SOFT)
            state['live']=not state['live']
            if state['live'] and self.s.music.error:self.s.music.retry()
            update_button()
        def update_button():switch.configure(text='Simular batidas' if state['live'] else 'Ouvir som do PC')
        update_button()
        spot=self.label(body,'Selecione os LEDs no mapa ou use os grupos.',13,SOFT,anchor='center')
        def mark(i,first):
            if first:state['stroke']='1' if state['mask'][i]=='0' else '0'
            state['mask'][i]=state['stroke']
            render()
        rig.hit=mark
        rig.hover=lambda i:set_text(spot,ps.label(i) if i>=0 else 'Selecione os LEDs no mapa ou use os grupos.')
        def group(ids):
            mask=state['mask']
            v='1' if any(mask[i]=='0' for i in ids) else '0'
            for i in ids:mask[i]=v
            render()
        self.buttons(body,('Todos',lambda:group(range(84))),('Fan',lambda:group(range(40))),
                     ('Memórias',lambda:group(range(40,64))),('Fita',lambda:group(range(64,84))),compact=True)
        message=self.hint(body,'',355,top=5)
        self.buttons(body,('Testar por 8 s',lambda:self._trial_light(preset(),read())),('Encerrar prévia',mix.cancel),compact=True)
        q=self.panel(y,pad=14)
        if editing:
            self.label(q,crop(idioma.verbatim(key.name),28),16,GREEN,True)
            self.hint(q,'Editando o rascunho. As alterações só afetam este perfil depois de salvá-lo no editor.',375,bottom=8)
            enable=tk.BooleanVar(q,cfg['bars'])
            route=tk.StringVar(q,cfg['route'])
            full=tk.BooleanVar(q,cfg['full'])
        else:
            enable=toggle(self,q,'Barras musicais',cfg['bars'],'Adapta a resposta ao volume que chega do PC.')
            route=self.choose(q,'Quando acender',ps.ROUTES,cfg['route'])
            full=toggle(self,q,'Também em tela cheia',cfg['full'],'Desative para priorizar o Ambilight nos jogos.')
        style=self.choose(q,'Fita inferior',ps.STRIPS,cfg['style'])
        u,v=self.split(q,gap=15,top=5)
        sens=self.slider(u,'Sensibilidade',cfg['sensitivity'],30,220)
        level=self.slider(v,'Intensidade',cfg['amount'])
        fall=self.slider(u,'Queda',cfg['fall'],120,1100,' ms')
        base=self.slider(v,'Fundo',cfg['background'])
        trail=self.check(q,'Manter a marca do pico no alto',cfg['trail'])
        self.line(q,4,4)
        band=gradient(self,q)
        def read():
            return dict(cfg if editing else self.conf['lumen'],bars=enable.get(),route=route.get(),mask=''.join(state['mask']),flip=state['flip'],
                        style=style.get(),full=full.get(),amount=level.get(),background=base.get(),sensitivity=sens.get(),
                        fall=fall.get(),trail=trail.get())
        def save():
            data=read()
            if editing:return self.open('leds',preset())
            self.commit(dict(self.conf,lumen=data),refresh=False,msg='Ajustes musicais salvos. A prévia simulada fica apenas na janela.')
            mix.cancel()
        def preset():
            if editing:
                data=read()
                return replace(key,mask=data['mask'],intensity=data['amount'],tuning=ps.capture(data))
            item=music_preset(read(),suggested('Minhas barras',self.conf['lumen']['book']))
            self.led_suggestion=(item.name,'Minhas barras')
            return item
        if editing:self.buttons(q,('Voltar com ajustes',save,True),('Cancelar',lambda:self.open('leds',key)))
        else:
            self.buttons(q,('Salvar ajustes',save,True),('Cores da música',lambda:self.open('cores')))
            self.btn(q,'Abrir no editor de LEDs',lambda:self.open('leds',preset()),compact=True,size=13)
        directions=self.panel(y,'Sentido das barras')
        self.hint(directions,'O plugin lê a posição dos LEDs no Artemis. Inverta só uma coluna se ela subir do lado errado.',360)
        def flip():
            state['flip']=sum(1<<j for j,v in enumerate(rev) if v.get())
            render()
        left,right=self.split(directions)
        rev=[self.check(left if i<4 else right,n.replace('Fan · ','').capitalize(),bool(cfg['flip']&(1<<i)),flip)
             for i,n in enumerate(ps.LANES)]
        instructions=self.panel(x,'O que move cada barra')
        self.hint(instructions,'O Lumen separa o áudio em 32 faixas. Os quatro filetes e as duas memórias recebem regiões diferentes. A fita pode abrir do centro, correr de ponta a ponta ou mostrar as frequências.',367)
        self.hint(instructions,'A altura usa o nível recente da própria faixa. Música baixa mantém o movimento. No silêncio, as barras descem até o fundo escolhido.',367)
        self.hint(instructions,'A prévia lê a saída de som do Windows. O microfone não é usado. O teste no gabinete só utiliza som real.',367)
        self.buttons(instructions,('Reconectar áudio',lambda:self.s.music.retry()),
                     ('Ver vídeo com som',lambda:self.a.open_doc('Lumen - Barras musicais.mp4')),compact=True)
        bars=lumen_music.Bars()
        start=time.monotonic()
        def render():
            config=read();now=time.monotonic();t=now-start
            if state['live']:
                kick,bands,_=self.s.music.request(op.MUSIC,now)
                energy=max(bands)
                status=self.s.music.status
                if status=='Recebendo música':status='Áudio do PC' if energy else 'Silêncio'
            else:
                kick,bands,_=visualizer.sample(t)
                energy=.62
                status='Simulação'
            set_text(note,crop(status or 'Aguardando…',23),GREEN if state['live'] else SOFT)
            palette=lumen_music.choose_palette(config,self.s.life.current,self.s.scores,now,kick)
            heights,peaks=bars.step(now,kick,energy,bands,config['sensitivity'],config['fall'],config['trail'] and config['source']!='Cor fixa')
            count=config['mask'].count('1')
            raw=lit(palette,heights,config['mask'],ps.STRIPS.index(config['style']),state['flip'],mix.orientation,
                    config['background'],peaks,config['amount'])
            rig.paint(raw,state['mask'])
            st=(count,config['source'])
            if st!=state['last']:
                rig.mark('MÚSICA',f'{count} LEDs',crop(config['source'],16));state['last']=st
            band(palette)
            msg=(mix.status or 'Prévia local')+'   ·   '+str(count)+' de 84 LEDs'
            if not count:msg='Selecione pelo menos um LED para salvar.'
            elif mix.preview_preset:msg='Teste no gabinete   ·   '+str(max(0,math.ceil(mix.preview_until-now)))+' s'
            elif self.conf['lumen']['pin']:msg='Luz aplicada   ·   '+self.conf['lumen']['pin']+'   /   Para voltar, use Retomar automático em Editor de LEDs.'
            set_text(message,msg)
        self.bars_form=dict(cfg=read,save=save,preset=preset,sens=sens,fall=fall,enabled=enable,route=route,rev=rev,mark=mark,group=group,style=style,rig=rig)
        self.every(390 if self.general['reduce_motion'] else 66,render)
    def page_cores(self,key):
        parents=self.columns()
        cfg=self.conf['lumen'];forms=[]
        for i,parent in enumerate(parents):
            lcd=bool(i);tag='lcd_' if lcd else ''
            panel=self.panel(parent,'Música e Spotify' if lcd else 'Barras do gabinete','LCD' if lcd else 'LEDs')
            source=self.choose(panel,'Origem das cores',ps.LCD_SOURCES if lcd else ps.SOURCES,cfg[tag+'source'],lambda:draw())
            sample=gradient(self,panel)
            helptext=self.hint(panel,'',350)
            colors=[self.color(p,t,v) for p,t,v in zip(self.split(panel,(1,1,1),gap=7),
                      ('Primeira',idioma.local('Segunda','Second','Deuxième'),'Terceira') if lcd else ('Base','Meio','Topo'),cfg[tag+'colors'])]
            rate=self.slider(panel,'Velocidade da troca',cfg[tag+'rate'],5,300)
            self.hint(panel,'A velocidade afeta Espectro, Ciclo de cores e No ritmo.',355)
            self.line(panel)
            self.title(panel,'Paletas rápidas')
            for n,palette in enumerate(ps.THEMES.items()):
                title,samples=palette
                def use(s=source,k=title,swatches=samples,boxes=colors):
                    for v,c in zip(boxes,swatches):v.set(c)
                    s.put('Degradê personalizado');draw()
                row=self.row(panel,0,2)
                for c in reversed(samples):
                    chip=tk.Canvas(row,width=self.q(31),height=self.q(25),highlightthickness=0,bd=0,bg=CARD,cursor='hand2')
                    chip.pack(side='right',padx=(self.q(2),0))
                    ui.rounded(chip,0,0,self.q(31),self.q(25),self.q(6),c)
                    chip.bind('<Button-1>',lambda e,fn=use:self.call(fn))
                self.btn(row,title,use,size=13,compact=True,pady=0)
            forms.append((source,colors,rate,sample,helptext))
        def read():
            d=deepcopy(self.conf['lumen'])
            for prefix,(s,c,r,_,_) in zip(('','lcd_'),forms):
                d.update({prefix+'source':s.get(),prefix+'colors':[v.get() for v in c],prefix+'rate':r.get()})
            return d
        def draw():
            c=read();t=time.monotonic();kick=self.s.mix.kick
            live=self.s.life.current
            for i,(selector,colors,rate,sample,legend) in enumerate(forms):
                src=selector.get()
                palette=lumen_music.choose_palette(c,live,self.s.scores,t,kick,bool(i))
                if not palette:palette=lumen_music.base_palette('Cores do modelo',(),live,self.s.scores)
                sample(palette)
                message=HELP.get(src,'Use as amostras abaixo para personalizar esta paleta.')
                if src=='Cores da capa':
                    if not live.config['cover']:message='Capa desativada em Spotify. Usando as cores abaixo.'
                    elif live.song.cover is None:message='Capa indisponível agora. Usando as cores abaixo.'
                    else:message='A capa está disponível. As três cores abaixo servem de reserva.'
                set_text(legend,message)
        def save():
            self.commit(dict(self.conf,lumen=read()),refresh=False,msg='Cores da música salvas para o gabinete e o LCD.')
            self.s.saved_key=None
        def align():forms[1][0].put('Mesmas cores dos LEDs');draw()
        self.buttons(self.body,('Salvar cores',save,True),('Igualar as cores',align),('Editar visual do LCD',lambda:self.open('visual')))
        self.hint(self.body,'Cada cena aplica a paleta aos elementos que ela desenha. O Spotify preserva a arte da capa. Os efeitos salvos podem ter sua própria paleta.',800)
        self.colors_form=dict(led=forms[0],lcd=forms[1],read=read,save=save,align=align)
        self.every(480 if self.general['reduce_motion'] else 125,draw)
