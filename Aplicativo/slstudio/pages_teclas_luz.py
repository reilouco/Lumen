"""Editor RGB por tecla com prévia local, pincel e exportação."""
from __future__ import annotations
from .widgets import *
from . import vata_cenas as sc,vata_arquivo as files,presets
from .vata_mapa import INDEX,GROUPS,ZERO
from .vata_painel import Board
from .pages_teclado import unique_name

class KeyboardLights:
    def page_teclas_luz(self,key):
        cfg=self.kb_copy();book=cfg['scenes'];engine=self.kb
        hint=''
        if isinstance(key,tuple):key,hint=key
        if key not in book:key=cfg['pin'] or (engine.title if engine.title in book else cfg['normal'])
        saved=book[key];mask=list(saved['mask']);grid=bytearray.fromhex(saved['grid'])
        history=[];future=[];eq=sc.Equalizer();selected=[hint];record=[None];last=[None]
        swatches=list(cfg['swatches'])
        p=self.panel(self.body,pad=14)
        a,b,c=self.split(p,(7,7,6),gap=8)
        def switch():
            if value()!=saved and not self.yes('Abrir outra cena e descartar as mudanças da prévia?'):
                current.put(key);return
            self.open('teclas_luz',current.get())
        current=self.choose(a,'Cena',personal(book),key,switch)
        name=self.entry(b,'Nome',key)
        def remove():
            # O alvo é a cena salva no seletor, nunca o texto de uma cópia em edição.
            fresh=self.kb_copy()
            updated=sc.without_scene(fresh,key)
            prompt=idioma.join('Excluir a cena “',idioma.verbatim(key),'” e os vínculos dela? As macros continuam na biblioteca.')
            if not self.yes(prompt):return
            if fresh!=self.kb_copy():raise ValueError('A biblioteca mudou. Abra a cena novamente.')
            self.kb_save(updated)
            engine.cancel()
            self.open('teclas_luz',updated['pin'] or updated['normal'],back=True)
            self.say('Cena excluída.')
        self.title(c,'Biblioteca')
        duplicate,delete=self.split(c,(1,1),gap=6)
        self.btn(duplicate,'Duplicar',lambda:name.set(unique_name(book,clean(name.get())+' cópia')),compact=True,pady=0)
        self.btn(delete,'Excluir',remove,accent=BAD,compact=True,pady=0)
        def value():
            return sc.checked(dict(mode=mode.get(),light=light.get(),colors=[c.get() for c in colors],speed=speed.get(),
                palette=palette.get(),gain=gain.get(),fall=fall.get(),reverse=reverse.get(),grid=grid.hex(),mask=''.join(mask)))
        def drawn(item,now):
            if item['mode']=='device':return engine.snapshot.grid if engine.snapshot else None
            if item['mode']=='artemis':return sc.rendered(item,now,art=engine.art)
            bands=();kick=0.;album=()
            if item['mode'] in sc.MUSICAL:
                song=self.s.life.player.item
                paused=sc.spotify_scene(cfg,key,item) and not song.playing
                signal=sc.music_sample(self.s.music,now,paused)
                bands,kick=eq.step(now,signal,item)
                if song.playing and song.cover is not None and self.s.life.cfg['cover']:album=song.palette
            return sc.rendered(item,now,levels=bands,kick=kick,album=album)
        def tip(k):
            i=INDEX.get(k or selected[0])
            sample='—' if i is None else str(k or selected[0])+'   #'+board.frame[3*i:3*i+3].hex().upper()
            set_text(status,sample+'     ·     '+str(mask.count('1'))+' / 104')
        def change(keys,how,save=True):
            if mode.get() in ('device','artemis','off'):
                if mode.get()=='off':light.set(100)
                mode.put('solid' if mode.get()=='off' else 'paint')
                previous[0]=mode.get()
                if mode.get()=='solid':colors[0].set('#000000')
            if save:
                history.append((bytes(grid),mask[:]))
                if len(history)>60:history.pop(0)
                future.clear()
            for k in keys:
                i=INDEX[k]
                if how==1:
                    mask[i]='1';grid[3*i:3*i+3]=bytes.fromhex(brush.get()[1:])
                else:
                    mask[i]='0';grid[3*i:3*i+3]=bytes(3)
            draw(True)
        def paint(k,button,moving):
            selected[0]=k
            if tool.get()=='drop':
                i=INDEX[k]*3;brush.set('#'+board.frame[i:i+3].hex());tool.put('paint')
            else:change([k],3 if tool.get()=='erase' else button,not moving)
            tip(k)
        board=Board(self,p,pick=paint,hover=tip,drag=True)
        a,b=self.split(p,(5,3),gap=8)
        extra=self.label(a,'',12,SOFT,wrap=580,bottom=0)
        status=self.label(b,'',12,GREEN,True,anchor='e',bottom=0)
        def draw(force=False):
            now=time.monotonic();item=value();what=item['mode']
            if not force and item==last[0] and what not in sc.DYNAMIC and what not in ('device','artemis') and not what.startswith('fx'):return
            last[0]=item
            frame=drawn(item,now);record[0]=frame
            board.paint(frame,[selected[0]] if selected[0] else ())
            msg='Arraste para pintar. Botão direito apaga a marca.'
            if what=='device':msg='Prévia do mapa salvo na memória.'
            if what=='artemis':msg='Quadro do Artemis.' if frame else 'Aguardando o mapa do Artemis.'
            if what=='paint':msg='Mapa fixo. Apagar uma tecla deixa o LED preto.'
            if what in sc.MUSICAL:
                if sc.spotify_scene(cfg,key,item) and not self.s.life.player.item.playing:
                    msg='Spotify parado. A iluminação fica estática.'
                else:msg='Áudio atual' if sc.music_sample(self.s.music,now) else 'Aguardando áudio.'
            set_text(extra,msg)
            tip(board.hot)
        def store(pin=False,rename=False):
            item=value();title=sc.label(clean(name.get()));old=current.get()
            fresh=self.kb_copy();other=fresh['scenes']
            if title!=old:sc.valid(title not in other,'Este nome já existe. Use um nome diferente para a cópia.')
            if rename and title!=old:
                sc.rename(fresh,old,title);other=fresh['scenes']
            other[title]=item;fresh['swatches']=swatches[:]
            if pin:fresh['pin']=title;engine.cancel()
            self.kb_save(fresh)
            self.open('teclas_luz',title)
            self.say('Cena fixa. Use “Automático” na página Teclado para retomar as regras.' if pin else 'Cena salva.')
        def test():
            self.kb_need();engine.show(value(),8,scene_name=key);self.say('Prévia no teclado por oito segundos.')
        self.buttons(p,('Testar 8 s',test),('Parar prévia',engine.cancel),('Salvar',store),('Salvar e usar',lambda:store(True),True),compact=True)
        x,y=self.columns()
        q=self.panel(x,'Movimento e cor','EFEITO')
        previous=[saved['mode']]
        def modechange():
            current=mode.get()
            if previous[0]=='paint' and current!='paint' and '0' not in mask:
                history.append((bytes(grid),mask[:]))
                future.clear();mask[:]=sc.NO_PAINT
                self.say('O efeito ocupa o teclado inteiro. A pintura continua em “Por tecla”.')
            if current=='paint' and previous[0]!='paint' and '1' not in mask:
                mask[:]=['1' if any(grid[p:p+3]) else '0' for p in range(0,312,3)]
            if previous[0]=='off' and current!='off' and not light.get():light.set(100)
            previous[0]=current
            draw(True)
        mode=self.choose(q,'Tipo',list(sc.MODES.items()),saved['mode'],modechange)
        light=self.slider(q,'Brilho',saved['light']);speed=self.slider(q,'Velocidade',saved['speed'],10,300)
        reverse=self.check(q,'Inverter direção',saved['reverse'])
        colors=[self.color(a,str(i+1),saved['colors'][i]) for i,a in enumerate(self.split(q,(1,1,1),gap=6))]
        self.hint(q,'A cor única usa a primeira amostra. Em movimento, as teclas pintadas preservam a própria cor.')
        q=self.panel(x,'Resposta ao som','MÚSICA')
        palette=self.choose(q,'Origem das cores',list(sc.PALETTES.items()),saved['palette'])
        gain=self.slider(q,'Sensibilidade',saved['gain'],20,250)
        fall=self.slider(q,'Suavização',saved['fall'],80,900,' ms')
        self.hint(q,'Sem capa, valem as três cores do efeito. A cena Spotify só reage ao áudio durante a reprodução.')
        r=self.panel(y,'Cor por tecla','PINCEL')
        a,b=self.split(r,(1,1))
        tool=self.choose(a,'Ferramenta',[('paint','Pintar'),('erase','Apagar'),('drop','Conta-gotas')])
        brush=self.color(b,'Pincel',saved['colors'][0])
        group=self.choose(r,'Grupo',list(GROUPS))
        self.buttons(r,('Pintar grupo',lambda:change(GROUPS[group.get()],1)),('Apagar grupo',lambda:change(GROUPS[group.get()],3)),compact=True)
        def undo(source,target):
            if not source:return
            target.append((bytes(grid),mask[:]));data,flags=source.pop();grid[:]=data;mask[:]=flags;draw(True)
        self.buttons(r,('Desfazer',lambda:undo(history,future)),('Refazer',lambda:undo(future,history)),compact=True)
        def read():
            state=self.kb_need()
            history.append((bytes(grid),mask[:]));future.clear()
            grid[:]=state.grid;mask[:]=sc.PAINTED;mode.put('paint');previous[0]='paint';light.set(100);draw(True)
            self.say('Mapa do teclado copiado para a prévia. Salve para guardar.')
        self.buttons(r,('Usar mapa do teclado',read),('Limpar pintura',lambda:change(GROUPS['Todas'],3)),compact=True)
        self.line(r)
        palette_frame=self.row(r)
        def swash():
            for child in palette_frame.winfo_children():child.destroy()
            for i,v in enumerate(swatches):
                palette_frame.columnconfigure(i%8,weight=1,uniform='cor')
                cv=tk.Canvas(palette_frame,bg=v,highlightthickness=0,bd=0,width=1,height=self.q(20),cursor='hand2')
                cv.grid(row=i//8,column=i%8,padx=2,pady=2,sticky='ew')
                cv.bind('<Button-1>',lambda e,c=v:brush.set(c))
        def save_color(add):
            val=brush.get().lower()
            if val in swatches:swatches.remove(val)
            if add:swatches.insert(0,val);del swatches[16:]
            self.kb_set(swatches=swatches[:]);swash()
        swash()
        self.buttons(r,('Guardar cor',lambda:save_color(True)),('Retirar cor',lambda:save_color(False)),compact=True)
        r=self.panel(y,'Biblioteca e cópias','ARQUIVOS')
        def import_file():
            path=filedialog.askopenfilename(parent=self.top,filetypes=[('Lumen','*.luz')])
            if not path:return
            title,item=files.load(path)
            fresh=self.kb_copy();title=unique_name(fresh['scenes'],title);fresh['scenes'][title]=item
            self.kb_save(fresh);self.open('teclas_luz',title);self.say('Cena importada. As regras atuais foram preservadas.')
        def export(art=False):
            title=sc.label(clean(name.get()));ext='.zip' if art else '.luz'
            path=filedialog.asksaveasfilename(parent=self.top,initialfile=presets.safe_title(title)+ext,
                defaultextension=ext,filetypes=[('Artemis' if art else 'Lumen','*'+ext)])
            if not path:return
            if art:
                frame=record[0]
                sc.valid(frame is not None,'Aguarde a chegada das cores.')
                files.export(path,title,frame)
            else:files.store(path,title,value())
            self.say('Cópia salva.')
        self.buttons(r,('Renomear',lambda:store(False,True)),('Excluir',remove),compact=True)
        self.buttons(r,('Importar .luz',import_file),('Exportar .luz',export),compact=True)
        self.btn(r,'Exportar quadro para o Artemis…',lambda:export(True),compact=True)
        self.hint(r,'O ZIP reúne as teclas por cor em camadas editáveis. Para preservar a animação, use o arquivo .luz.')
        self.every(86,draw)
