"""Edição local e confirmação explícita da imagem persistente da SL."""
from .widgets import *
from . import partida_lcd as boot,recorte_boot as rc
T=idioma.local

def _messages():
    return {
        'RESPOSTA':T('O LCD respondeu ao envio. Confira a imagem na próxima vez que ligar o PC.',
                     'The LCD replied. Check the image the next time you power on the PC.',
                     'Le LCD a répondu. Vérifiez l’image au prochain démarrage du PC.'),
        'TRANSFERIDO':T('Transferência USB concluída sem confirmação da memória. Confira ao ligar o PC.',
                         'USB transfer complete. Storage is unconfirmed. Check at the next power-on.',
                         'Transfert USB terminé. Écriture non confirmée. Vérifiez au prochain démarrage.'),
        'INCERTO':T('Envio incerto. Confira no próximo boot antes de tentar outra vez. Não há repetição automática.',
                     'Uncertain transfer. Check at power-on before trying again. There is no automatic retry.',
                     'Envoi incertain. Vérifiez au démarrage avant de réessayer. Aucun nouvel envoi automatique.'),
        'MODELO':T('Nada enviado. É preciso um único LCD SL Wireless 1.2 compatível.',
                    'Nothing sent. Connect exactly one supported SL Wireless 1.2 LCD.',
                    'Aucun envoi. Connectez un seul LCD SL Wireless 1.2 compatible.'),
        'DIFERENTE':T('Nada enviado. A imagem divergiu da prévia. Prepare uma nova imagem.',
                       'Nothing sent. The image differed from the preview. Prepare a new image.',
                       'Aucun envoi. L’image diffère de l’aperçu. Préparez une nouvelle image.'),
        'AGUARDE':T('Nada enviado. Aguarde a estabilização do LCD e confirme novamente.',
                    'Nothing sent. Wait for a stable LCD connection and confirm again.',
                    'Aucun envoi. Attendez la stabilisation du LCD et confirmez à nouveau.'),
        'EXPIRADO':T('Pedido cancelado. A sessão do LCD mudou ou expirou. Confirme novamente.',
                     'Request cancelled. The LCD session changed or expired. Confirm again.',
                     'Demande annulée. La session LCD a changé ou expiré. Confirmez à nouveau.'),
        'OCUPADO':T('Nada enviado. Outro aplicativo pode estar usando a tela.',
                    'Nothing sent. Another app may be using the display.',
                    'Aucun envoi. Une autre application utilise peut-être l’écran.')}

def _lumen():
    im=Image.new('RGB',(400,400),'#090d1c')
    mark=ui.mark(294)
    im.paste(mark,(53,53),mark)
    return im

class BootPages:
    def page_inicio_lcd(self,key):
        lcd=self.a.lcd
        slot=lcd.boot
        logo=boot.factory_logo()
        x,y=self.columns()
        left=self.panel(x,T('Prévia circular','Round preview','Aperçu circulaire'),
                        T('LCD   /   400 × 400 px','LCD   /   400 × 400 px','LCD   /   400 × 400 px'))
        size=278
        cv=self.canvas(left,size,size,bg=CARD)
        cv.configure(cursor='fleur')
        name=self.label(left,'',15,TEXT,True,anchor='center',top=2)
        self.label(left,T('Arraste a imagem para reposicionar.','Drag the image to reposition it.',
                          'Faites glisser l’image pour la déplacer.'),13,SOFT,anchor='center',bottom=10)
        state={'image':_lumen(),'angle':0,'x':0.,'y':0.,'fit':False,'drag':None,'player':None,
               'title':'Lumen','editor':None,'origin':None,'origin_title':'','cut':None,'source_path':None,'last_source':None,
               'loading':False,'lock':False,'dead':False,'result':'','tick':None}
        def locked():
            return state['dead'] or state['lock'] or state['editor'] is not None or self.job or slot.status()[0]
        def frame():
            return boot.crop(state['image'],zoom.get(),state['x'],state['y'],state['angle'],state['fit'])
        def redraw():
            self.picture(cv,frame(),size)
            set_text(name,crop(state['title'],37))
        def center():
            if locked():return
            state.update(x=0.,y=0.,angle=0,fit=False,drag=None)
            fit.configure(text=fit_title)
            zoom.set(100)
        def rotate():
            if locked():return
            state.update(angle=(state['angle']+1)%4,x=-state['y'],y=state['x'])
            redraw()
        def adjust():
            if locked():return
            state.update(fit=not state['fit'],x=0.,y=0.)
            fit.configure(text=T('Preencher','Fill','Remplir') if state['fit'] else fit_title)
            zoom.set(100)
        def drag(e):
            if locked() or not state['drag']:return
            ox,oy,x0,y0=state['drag']
            for k,v in (('x',x0+(e.x-ox)*400/self.q(size)),('y',y0+(e.y-oy)*400/self.q(size))):
                state[k]=max(-2000,min(2000,v))
            redraw()
        cv.bind('<ButtonPress-1>',lambda e:state.update(drag=(e.x,e.y,state['x'],state['y'])))
        cv.bind('<B1-Motion>',drag)
        cv.bind('<ButtonRelease-1>',lambda e:state.update(drag=None))
        zoom=self.slider(left,'Zoom',100,25,300,'%',on=redraw)
        zoom.widget=left.winfo_children()[-1]
        fit_title=T('Ajustar','Fit','Ajuster')
        fit,turn,reset=self.buttons(left,(fit_title,adjust),(T('Girar 90°','Rotate 90°','Tourner 90°'),rotate),
                            (T('Redefinir','Reset','Réinitialiser'),center),compact=True)
        sources=self.panel(y,T('Imagem de partida','Startup image','Image de démarrage'),
                           T('01   /   Escolha a fonte','01   /   Choose a source','01   /   Choisir la source'))
        def stop():
            player=state['player']
            state.update(player=None,loading=False)
            if player:player.close()
            if not state['dead']:play.configure(text=play_title)
        def dispose():
            state['dead']=True
            stop()
            if state['editor'] is not None:state['editor'].close()
            state['origin']=state['image']=None
            self.boot_form={}
        self.disposers.append(dispose)
        def select(im,title,*,loaded=False):
            if not loaded and locked():return
            stop()
            state.update(image=im.copy(),title=title,origin=None,cut=None,source_path=None)
            center()
            redraw()
            self.say(T('Prévia local. O LCD continua com a cena atual.','Local preview. The current LCD scene is unchanged.',
                       'Aperçu local. La scène du LCD reste inchangée.'),SOFT)
        def editor(source,title,box=None):
            if locked():return
            from .cortar_boot import CropWindow
            stop()
            def accepted(im,original,selection):
                if state['dead']:return
                select(im,T('Recorte salvo','Saved crop','Cadrage enregistré'))
                # Uma fotografia de muitos megapixels só fica em memória com o editor aberto.
                state.update(origin=original.path or original,cut=selection,origin_title=title,
                             source_path=original.path,last_source=original.path)
                local.configure(state='normal')
                self.say(T('Recorte salvo neste PC em 400 × 400 px. Para enviar, escolha Aplicar no boot.',
                           '400 × 400 crop saved on this PC. Choose Apply at power-on to send it.',
                           'Image enregistrée en 400 × 400. Choisissez Appliquer au démarrage pour l’envoyer.'))
            state['editor']=CropWindow(self,source,title,box,accepted,lambda:state.update(editor=None))
        def load():
            if locked():return
            path=filedialog.askopenfilename(parent=self.top,title=T('Escolher imagem','Choose image','Choisir une image'),
                  filetypes=[(T('Todas as imagens','All images','Toutes les images'),rc.FILTER),
                             (T('Todos os arquivos','All files','Tous les fichiers'),'*.*')])
            if not path or state['dead']:return
            stop()
            self.work(T('Abrindo imagem…','Opening image…','Ouverture de l’image…'),
                      lambda *_:rc.open_source(path),lambda source:editor(source,idioma.verbatim(Path(path).name)))
        def edit():
            if locked() or state['loading']:return
            stop()
            previous=state['origin']
            if isinstance(previous,Path):
                cut=state['cut']
                self.work(T('Reabrindo a imagem…','Reopening the image…','Réouverture de l’image…'),
                          lambda *_:rc.reopen(previous,cut),lambda pair:editor(pair[0],state['origin_title'],pair[1]))
            elif previous is not None:
                editor(previous,state['origin_title'],state['cut'])
            else:
                editor(rc.Source.create(frame()),state['title'])
        def recall():
            if locked():return
            image=rc.last()
            if image is None:
                local.configure(state='disabled')
                self.say(T('Recorte indisponível.','No saved crop.','Cadrage indisponible.'),WARM)
                return
            select(image,T('Recorte salvo','Saved crop','Cadrage enregistré'))
        def export():
            if locked() or state['loading']:return
            stop()
            dest=filedialog.asksaveasfilename(parent=self.top,
                    title=T('Salvar uma cópia em 400 × 400','Save a 400 × 400 copy','Enregistrer une copie en 400 × 400'),
                    defaultextension='.jpg',initialfile='Lumen - Boot 400x400',
                    filetypes=[(T('JPEG para o boot','Power-on JPEG','JPEG de démarrage'),'*.jpg *.jpeg'),('PNG','*.png')])
            if not dest or state['dead']:return
            orig=state['source_path']
            if orig is None:orig=state['last_source']
            path=rc.protect(dest,orig)
            frozen=frame()
            def exported(p):
                self.say(idioma.join(T('Cópia salva em 400 × 400 px   ·   ','400 × 400 copy saved   ·   ',
                                      'Copie enregistrée en 400 × 400   ·   '),idioma.verbatim(p.name)))
            self.work(T('Salvando a cópia…','Saving a copy…','Enregistrement de la copie…'),
                      lambda *_:rc.save_image(frozen,path,orig),exported)
        def current():
            if locked():return
            im,_,_,err=self.a.renderer.snapshot
            if im is None or err:return self.say(T('Aguarde a cena atual.','Wait for the current scene.',
                                                    'Attendez la scène actuelle.'),WARM)
            select(im,T('Quadro atual','Current frame','Image actuelle'))
        browse,grab=self.buttons(sources,(T('Abrir imagem…','Open image…','Ouvrir une image…'),load),
                       (T('Quadro atual','Current frame','Image actuelle'),current))
        edit_btn,export_btn=self.buttons(left,
              (T('Editar recorte…','Edit crop…','Recadrer…'),edit),
              (T('Exportar 400 × 400…','Export 400 × 400…','Exporter 400 × 400…'),export))
        local=self.btn(sources,T('Último recorte salvo','Last saved crop','Dernier cadrage enregistré'),recall,compact=True)
        if rc.last() is None:local.configure(state='disabled')
        black=T('Preto','Black','Noir')
        preset=[('Lumen',lambda:select(_lumen(),'Lumen'))]
        if logo is not None:preset.append(('Lian Li',lambda:select(logo,'Lian Li')))
        preset.append((black,lambda:select(Image.new('RGB',(400,400)),black)))
        self.buttons(sources,*preset,compact=True)
        self.line(sources,8,7)
        play_title=T('Reproduzir cena','Play scene','Lire la scène')
        pause_title=T('Usar este quadro','Use this frame','Utiliser cette image')
        def choose_scene():
            if locked():return
            if state['player']:stop()
            start_scene()
        def start_scene():
            if locked():return
            if state['player']:
                stop()
                return
            card=self.c.cards.get(choice.get())
            if not card:return
            from .layers import Decorator
            scene=card.scene(self.c.root)
            renderer=media.Renderer(lambda:self.a.inputs(panel=scene.face),lambda:scene,
                                     still_media=self.c.still_media,checked_media=self.c.checked_media,
                                     values_only=lambda:self.a.input_values(panel=scene.face))
            state.update(player=renderer,loading=True)
            renderer.stylist=Decorator(self.a,preview=True)
            renderer.notify(restart=True)
            play.configure(text=pause_title)
            until=time.monotonic()+30.
            last=[-1]
            def render():
                if state['player'] is not renderer:return
                if self.top.state() not in ('normal','zoomed') or lcd.sleep_mode or time.monotonic()>until:
                    stop()
                    return
                im,stamp,seq,err=renderer.snapshot
                if err:
                    stop()
                    self.say(err,BAD)
                    return
                if im and seq!=last[0]:
                    last[0]=seq
                    first=state['loading']
                    state.update(image=im,title=card.caption,loading=False,origin=None,cut=None,source_path=None)
                    if first:center()
                    redraw()
                self.later_on(72,render)
            render()
        choice=self.choose(sources,T('Quadro de uma cena','Frame from a scene','Image d’une scène'),self.cards(),
                           key or getattr(self.d.choice,'card','glitch'),choose_scene)
        play=self.btn(sources,play_title,start_scene,compact=True)
        usage=self.hint(sources,T('Animações ficam com um único quadro. GIFs abertos como arquivo usam o primeiro.',
                            'Animations use one still frame. GIF files open on the first frame.',
                            'Une seule image est conservée. Les fichiers GIF s’ouvrent sur la première image.'),
                  400,bottom=0)
        box=self.panel(y,T('Gravar na fan','Save to the fan','Enregistrer sur le ventilateur'),
                         T('02   /   Memória do LCD','02   /   LCD storage','02   /   Mémoire du LCD'))
        details=self.hint(box,T('A gravação substitui a imagem de inicialização. Os perfis, as luzes e a cena atual continuam iguais.',
                        'This replaces the power-on image. Your profiles, lights and active scene stay the same.',
                        'L’image de démarrage sera remplacée. Les profils, les lumières et la scène active restent inchangés.'),
                  400,bottom=3)
        info=self.label(box,'',13,GREEN,True,wrap=400,top=2)
        messages=_messages()
        def applying():
            if locked() or state['loading']:return
            session=slot.session(lcd)
            if not session or slot.status()[3]:
                refresh()
                return
            stop()
            frozen=frame()
            title=crop(state['title'],37)
            state['lock']=True
            zoom.widget.configure(state='disabled')
            save.configure(state='disabled')
            def unlock():
                if state['dead']:return
                state.update(lock=False,drag=None)
                zoom.widget.configure(state='normal')
                redraw()
                refresh()
            def prepared(item):
                if state['dead']:return
                state['lock']=True
                try:
                    if session!=slot.session(lcd):
                        self.say(messages['EXPIRADO'],WARM)
                        return
                    self.picture(cv,item.preview(),size)
                    self.top.update_idletasks()
                    prompt=T('Substituir a imagem de inicialização da fan por este quadro?',
                             'Replace the fan’s startup image with this frame?',
                             'Remplacer l’image de démarrage du ventilateur par cette image ?')
                    note=T('O visor pode pausar por alguns segundos. Mantenha o PC ligado. Confira o resultado na próxima vez que ligar o PC.\n\nO Lumen guarda até três imagens enviadas neste PC. A imagem anterior da fan não pode ser lida.',
                           'The LCD may pause for a few seconds. Keep the PC on. Check the result the next time you power on the PC.\n\nLumen keeps up to three sent images on this PC. It cannot read the previous image from the fan.',
                           'Le LCD peut se figer quelques secondes. Laissez le PC allumé. Vérifiez le résultat au prochain démarrage.\n\nLumen conserve jusqu’à trois images envoyées sur ce PC. Il ne peut pas lire l’ancienne image du ventilateur.')
                    if not self.yes(idioma.verbatim(f'{prompt}\n\n{title}   ·   JPEG   ·   400 × 400 px   ·   {len(item.jpeg)/1024:.1f} KiB\n\n{note}')):
                        self.say(T('Cancelado. Nenhuma gravação solicitada.','Cancelled. No write requested.',
                                   'Annulé. Aucune écriture demandée.'),SOFT)
                        return
                    if state['dead'] or not slot.offer(lcd,session,item):
                        self.say(messages['EXPIRADO'],WARM)
                        return
                    self.say(T('Enviando a imagem de partida…','Sending the startup image…',
                               'Envoi de l’image de démarrage…'),WARM)
                finally:unlock()
            self.work(T('Preparando a prévia JPEG…','Preparing the JPEG preview…',
                        'Préparation de l’aperçu JPEG…'),lambda *_:boot.prepare(frozen),prepared,cleanup=unlock)
        save=self.btn(box,T('Aplicar no boot…','Apply at power-on…','Appliquer au démarrage…'),applying,True)
        feedback=self.label(box,'',13,SOFT,wrap=395,bottom=0)
        def reflow(event):
            if event.width>self.q(100) and int(event.widget.cget('wraplength') or 0)!=event.width-self.q(3):
                event.widget.configure(wraplength=event.width-self.q(3))
        for label in (usage,details,info,feedback):label.bind('<Configure>',reflow)
        history=self.frame(left)
        def history_view():
            for child in history.winfo_children():child.destroy()
            try:items=boot.recent()[:3]
            except (OSError,ValueError):items=[]
            if not items:
                history.pack_forget()
                return
            history.pack(fill='x')
            self.line(history)
            self.title(history,T('Últimos envios deste PC','Recent transfers from this PC','Derniers envois de ce PC'))
            buttons=[]
            for _,ns,img in items:
                try:title=datetime.fromtimestamp(ns/1e9).strftime('%d/%m  %H:%M:%S')
                except (ValueError,OSError,OverflowError):continue
                buttons.append((title,lambda source=img,when=title:select(source,when)))
            if buttons:self.buttons(history,*buttons,compact=True)
        def refresh():
            if state['dead']:return
            busy,code,stored,wait,serial=slot.status()
            ready=slot.session(lcd) is not None
            if busy:
                msg=T('Enviando… Mantenha o PC ligado.','Sending… Keep the PC on.','Envoi… Laissez le PC allumé.')
            elif not ready:
                msg=T('Ative o LCD no Lumen e aguarde a conexão para gravar.','The LCD must be active in Lumen to save.',
                      'Le LCD doit être actif dans Lumen pour enregistrer.')
            elif wait:
                msg=idioma.verbatim(f"{T('Aguarde','Wait','Patientez')}  {wait} s")
            elif state['loading']:msg=T('Abrindo a cena…','Opening the scene…','Ouverture de la scène…')
            else:msg=T('LCD conectado   ·   Confirmação obrigatória','LCD connected   ·   Confirmation required',
                       'LCD connecté   ·   Confirmation requise')
            set_text(info,msg,GREEN if ready and not busy and not wait else WARM)
            new='normal' if ready and not (state['lock'] or self.job or busy or wait or state['loading']) else 'disabled'
            if new!=save.cget('state'):save.configure(state=new)
            if state['result']!=(busy,code,stored,serial):
                state['result']=(busy,code,stored,serial)
                text=messages.get(code,'')
                if code in boot.SENT and not stored:
                    text=idioma.verbatim(text+T(' Cópia local indisponível.',' Local copy unavailable.',' Copie locale indisponible.'))
                set_text(feedback,text, GREEN if code=='RESPOSTA' and stored else WARM)
                if text:self.say(text,GREEN if code=='RESPOSTA' and stored else WARM)
                if not busy:history_view()
            if state['tick'] is None:
                def tick():
                    state['tick']=None
                    refresh()
                state['tick']=self.later_on(250 if busy else 900,tick)
        self.boot_form=dict(state=state,choose=choice,play=play,grab=grab,save=save,zoom=zoom,turn=turn,
                            reset=reset,fit=fit,frame=frame,refresh=refresh,select=select,browse=browse,
                            edit=edit_btn,export=export_btn,local=local)
        redraw()
        refresh()
        if key and key in self.c.cards:start_scene()
