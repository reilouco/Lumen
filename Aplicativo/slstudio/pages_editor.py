"""Edição não destrutiva no espaço de 400 × 400 do visor."""
from .widgets import *
from uuid import uuid4
from . import layers,dials,faces,loops,instruments,measurements,geometry
from .palette_editor import EXAMPLE,EXAMPLE_STATS,EXAMPLE_PX

DEMO=replace(EXAMPLE,hot=71,vram=3562,watts=112,p99=13.7,ms=8.3,times=tuple(8+.7*math.sin(n)+6*(n%21==0) for n in range(84)))
def design(c,card,*,theme=None,mask=False,t=1.,fixed=None):
    k=card.id
    v=replace(DEMO,theme=theme,aligned=mask)
    if k in faces.MODELS:
        if k=='paleta':v=replace(v,palette=paleta.resolve(c.palettes))
        if k in faces.HOLIDAYS:
            from .vida import default_snapshot
            v=replace(v,life=replace(default_snapshot(),config=c.studio['life']))
        return dials.Dial(k).draw(v,EXAMPLE_PX,datetime.now(),t=t,stats=EXAMPLE_STATS)
    if k in instruments.PANELS:return instruments.draw(k,v)
    if fixed is not None:return fixed
    if k in loops.LOOPS:p=loops.ROOT/(k+'.png')
    elif k=='orbita':p=Path(__file__).with_name('orbita.png')
    else:p=c.root/(k+'.png')
    try:
        if p.resolve()!=p or p.stat().st_size>2_000_000:raise ValueError()
        with Image.open(p,formats=['PNG']) as source:
            op.demand(source.width*source.height<=1_000_000)
            return source.convert('RGB').resize((400,400),Image.Resampling.LANCZOS)
    except Exception:return media.background()
def styles(c):return [('','Estilo do modelo'),*personal(sorted(c.studio['styles']))]
def layer_title(item):
    if item['kind']=='Texto':return idioma.verbatim(item['text']) or 'Texto'
    if item['kind'] in ('Dado','Medidor'):return item['kind']+'   /   '+paleta.FIELDS[item['field']].name
    return item['kind']
def active(values):
    return [k for k,it in enumerate(values) if it['show'] and it['opacity']]
def nearest(items,x,y,selected=-1):
    hits=[]
    for i in active(items):
        row=items[i]
        dx=x-row['x'];dy=y-row['y'];size=row['size']
        if row['kind'] in ('Dado','Texto'):
            candidate=abs(dy) if abs(dx)<max(36,min(150,size*3)) and abs(dy)<=max(size*.63,13) else 1000
        else:candidate=abs(math.hypot(dx,dy)-(row['diameter']-row['width'])*.5)
        if candidate<=max(14,row['width']*.85):hits.append((candidate,i!=selected,-i))
    if hits:return -min(hits)[2]

class EditorPages:
    def page_camadas(self,key):
        x,y=self.columns((11,10))
        presets=list(self.conf['mix'].items())
        chosen=key if key in self.conf['mix'] else ''
        start=self.conf['mix'].get(chosen)
        bgkey=(start['base'] if start else key if key in self.c.cards else 'orbita')
        items=deepcopy(start['layers']) if start else [op.layer(dict(kind='Dado',field='fps',size=30,y=269,color='#bbe8fb')),
                op.layer(dict(kind='Anel SL',diameter=388,width=8))]
        focus=[0 if items else -1]
        busy=[False];dirty=[True];drag=[None]
        viewer=[None];backdrop=[None,None]
        def stop():
            if viewer[0] is not None:
                viewer[0].close();viewer[0]=None;dirty[0]=True
            if run_btn.winfo_exists():run_btn.configure(text='Reproduzir fundo')
        self.disposers.append(stop)
        def backgrounds():return self.cards(only=lambda c:not isinstance(c,library.Composition))
        def choices_mix():return [('','＋   Nova composição'),*((k,idioma.verbatim(v['name'])) for k,v in self.conf['mix'].items())]
        p=self.panel(x,pad=12)
        pick=self.choose(p,'Composição',choices_mix(),chosen,lambda:self.open('camadas',pick.get()))
        u,v=self.split(p,(4,3))
        base=self.choose(u,'Fundo',backgrounds(),bgkey,lambda:reload())
        style=self.choose(v,'Estilo do fundo',styles(self.c),start['style'] if start else '',lambda:reload())
        cv=self.canvas(p,400,400,CARD)
        cv.configure(cursor='fleur')
        notice=self.label(p,'Dados de exemplo    ·    400 × 400',13,SOFT)
        def animate():
            if viewer[0]:return stop()
            card=self.c.cards[base.get()]
            config=card.scene(self.c.root)
            if config.face not in (4,6) or card.kind=='image':return self.say('Para fundos estáticos ou painéis, veja a composição salva na Biblioteca.',SOFT)
            viewer[0]=media.Renderer(lambda:(EXAMPLE_PX,DEMO),lambda:config,checked_media=self.c.checked_media,
                                      still_media=self.c.still_media,values_only=lambda:DEMO)
            run_btn.configure(text='Pausar fundo')
        run_btn,guide=self.buttons(p,('Reproduzir fundo',animate),('Alternar guia',lambda:margin()))
        guides=[True]
        def margin():
            guides[0]=not guides[0];dirty[0]=True
            cv.delete('margem');cv.delete('centro')
        def reload():
            stop()
            backdrop[0]=None;dirty[0]=True
        info=self.panel(x,pad=13)
        name=self.entry(info,'Nome para salvar',start['name'] if start else idioma.tr('Minha composição'))
        def save(copy=False):
            flush()
            k=chosen if chosen and not copy else 'mix_'+uuid4().hex
            title=clean(name.get())
            if copy and start and title==start['name']:title=str(crop(idioma.verbatim(title),44))+idioma.tr(' · cópia')
            mix=dict(name=title,base=base.get(),layers=deepcopy(items),style=style.get())
            op.demand(all(v['name']!=title or x==k for x,v in self.conf['mix'].items()),'Escolha um nome diferente para esta composição.')
            self.commit(op.tweak(self.conf,'mix',k,mix),refresh=k==self.d.choice.card)
            self.open('camadas',k)
            self.say('Composição na Biblioteca. Use Ver cena para escolher onde exibir.')
        def remove():
            op.demand(chosen,'Escolha uma composição salva.')
            if not self.yes('Excluir esta composição? O fundo continuará disponível.'):return
            op.demand(chosen!=self.d.choice.card and chosen!=self.c.base.card and all(v.card!=chosen for v in self.c.links.values()),
                      'Escolha outra cena e retire os vínculos antes de excluir.')
            new=op.tweak(self.conf,'mix',chosen,None)
            new['rates'].pop(chosen,None)
            self.commit(new,stars=self.c.stars-{chosen})
            self.open('camadas')
            self.say('Composição removida. A mídia original foi preservada.')
        self.buttons(info,('Salvar',save,True),('Salvar cópia',lambda:save(True)),('Excluir',remove))
        self.hint(info,'As alterações na prévia só vão para a biblioteca ao salvar. O número da camada determina a ordem. A última fica por cima.',414)
        side=self.panel(y,pad=13)
        box=self.listbox(side,4,on=lambda:select())
        def describe():
            box.delete(0,'end')
            for n,it in enumerate(items):
                box.insert('end',idioma.join(f'{n+1:02d}     ',('' if it['show'] else '○   '),crop(layer_title(it),32)))
            if focus[0]>=0:box.selection_set(focus[0]);box.see(focus[0])
        def add():
            flush()
            op.demand(len(items)<16,'Use até 16 camadas.')
            it=op.layer(dict(kind='Dado',field='cpu',x=200,y=200,size=34))
            items.append(it);focus[0]=len(items)-1;load()
        def move(inc):
            flush()
            i=focus[0]
            if i<0:return
            if inc==0:
                items.pop(i);focus[0]=min(i,len(items)-1)
            elif 0<=i+inc<len(items):
                items.insert(i+inc,items.pop(i));focus[0]+=inc
            load()
        self.buttons(side,('Adicionar',add,True),('Subir',lambda:move(-1)),('Descer',lambda:move(1)),('Excluir',lambda:move(0)),compact=True)
        a,b=self.split(side)
        kind=self.choose(a,'Tipo',['Dado','Texto','Anel SL','Anel','Batida','Medidor'],'Dado')
        metric=self.choose(b,'Indicador',[(k,v.name) for k,v in paleta.FIELDS.items()],'fps')
        words=self.entry(side,'Texto ou legenda')
        a,b,c=self.split(side,(1,1,1))
        xpos=self.entry(a,'Posição X','200');ypos=self.entry(b,'Posição Y','200')
        pointsize=self.entry(c,'Letra · px','42')
        a,b=self.split(side)
        family=self.choose(a,'Tipografia',op.FONTS)
        tone=self.color(b,'Cor','#ffffff')
        a,b,c=self.split(side,(1,1,1))
        diameter=self.entry(a,'Diâmetro','376');width=self.entry(b,'Espessura','9');stroke=self.entry(c,'Contorno','1')
        opacity=self.slider(side,'Opacidade',100)
        a,b=self.split(side)
        show=self.check(a,'Visível',True);caption=self.check(b,'Legenda',True)
        primary,open_saved=self.buttons(side,('Salvar cena',save,True),('Ver cena',lambda:show_saved()))
        def show_saved():
            op.demand(chosen,'Salve a composição primeiro.')
            self.gallery(chosen)
        values=dict(x=xpos,y=ypos,size=pointsize,diameter=diameter,width=width,stroke=stroke)
        flags=dict(show=show,caption=caption,opacity=opacity,color=tone)
        selectors=dict(kind=kind,field=metric,font=family)
        def flush():
            i=focus[0]
            if i<0 or busy[0]:return
            opts={k:integer(v,k) for k,v in values.items()}
            opts.update({k:v.get() for k,v in {**selectors,**flags}.items()})
            opts['text']=clean(words.get())
            item=op.layer(opts)
            if item!=items[i]:
                changed=layer_title(items[i])!=layer_title(item) or items[i]['show']!=item['show']
                items[i]=item
                if changed:describe()
                dirty[0]=True
        def load():
            busy[0]=True
            try:
                ix=focus[0]
                v=items[ix] if ix>=0 else op.LAYER
                for k,var in {**values,**flags,**selectors}.items():setvar(var,v[k])
                words.set(v['text'])
                describe()
            finally:busy[0]=False;dirty[0]=True
        def select():
            ids=box.curselection()
            if ids and ids[0]!=focus[0]:
                flush();focus[0]=ids[0];load()
        def start_drag(e):
            flush()
            px=e.x/self.a.ratio;py=e.y/self.a.ratio
            i=nearest(items,px,py,focus[0])
            if i is None:return
            focus[0]=i;load();drag[0]=(px-items[i]['x'],py-items[i]['y'])
        def motion(e):
            if drag[0] is None or focus[0]<0:return
            dx,dy=drag[0]
            for inp,pos in ((xpos,e.x/self.a.ratio-dx),(ypos,e.y/self.a.ratio-dy)):
                inp.set(str(round(max(0,min(400,pos)))))
            flush();paint()
        cv.bind('<Button-1>',lambda e:self.call(start_drag,e))
        cv.bind('<B1-Motion>',lambda e:self.call(motion,e))
        cv.bind('<ButtonRelease-1>',lambda _:drag.__setitem__(0,None))
        def paint():
            try:flush()
            except ValueError as ex:
                set_text(notice,str(ex),WARM);dirty[0]=True;return
            k=base.get()
            theme=self.conf['styles'].get(style.get())
            aligned=any(it['kind']=='Anel SL' and it['show'] for it in items)
            marker=(k,style.get(),aligned)
            if backdrop[0]!=marker:
                backdrop[:]=[marker,design(self.c,self.c.cards[k],theme=theme,mask=aligned)]
                dirty[0]=True
            im=backdrop[1]
            if viewer[0]:
                fr,_,_,error=viewer[0].snapshot
                if error:stop();return self.say(error,BAD)
                if fr is not None:im=fr;dirty[0]=True
            if not dirty[0]:return
            dirty[0]=False
            target=items[focus[0]] if focus[0]>=0 else None
            if target and target['kind'] in ('Texto','Dado') and not layers.contrast(im,target):
                set_text(notice,'Contraste baixo. Aumente o contorno ou mude a cor.',WARM)
            else:set_text(notice,'Dados de exemplo    ·    400 × 400    ·    '+str(len(items))+' / 16 camadas',SOFT)
            art=layers.draw(im,items,DEMO,EXAMPLE_PX,datetime.now(),EXAMPLE_STATS,theme,.73)
            self.picture(cv,art,400,guide=guides[0])
            cv.delete('centro')
            if guides[0] and target:
                u,v=self.q(target['x']),self.q(target['y'])
                cv.create_oval(u-5,v-5,u+5,v+5,outline='#f4fffe',width=1,tags='centro')
        load();self.every(85,paint)
    def page_estilos(self,key):
        x,y=self.columns((11,10))
        p=self.panel(x,'Prévia de leitura')
        display=self.choose(p,'Painel de referência',self.cards(only=lambda c:c.kind=='sensor' and not isinstance(c,library.Composition) and c.id!='musica'),'paleta')
        cv=self.canvas(p,400,400,CARD)
        contrast=self.hint(p,'',410)
        self.hint(p,'Números de exemplo. Os mostradores mantêm os limites de cada área para proteger a leitura dos dados.',405)
        form=self.panel(y,'Estilo compartilhado')
        def choices():return [('','＋   Novo estilo'),*personal(sorted(self.conf['styles']))]
        pick=self.choose(form,'Editar',choices(),key,lambda:load())
        name=self.entry(form,'Nome')
        font=self.choose(form,'Fonte',op.FONTS)
        a,b=self.split(form)
        primary=self.color(a,'Leitura','#ffffff')
        secondary=self.color(b,'Detalhes',GREEN)
        big=self.slider(form,'Escala principal',48,15,112,'')
        small=self.slider(form,'Escala secundária',23,9,66,'')
        width=self.slider(form,'Espessura dos arcos',8,1,32,'')
        stroke=self.slider(form,'Contorno do texto',1,0,5,'')
        dest=self.choose(form,'Aplicar ao salvar',[('','Apenas guardar'),*self.tags()])
        props=dict(font=font,primary=primary,secondary=secondary,size=big,small=small,width=width,stroke=stroke)
        def spec():return op.style({k:v.get() for k,v in props.items()})
        def load():
            name.set(pick.get())
            t=self.conf['styles'].get(pick.get(),op.THEME)
            for k,v in props.items():setvar(v,t[k])
        def save():
            k=clean(name.get());op.name(k)
            op.demand(k not in self.conf['styles'] or k==pick.get(),'Escolha outro nome ou selecione o estilo para editar.')
            data=op.tweak(self.conf,'styles',k,spec())
            t=dest.get()
            if t:data['rules'][t]=dict(op.pick(data,'rules',t,op.RULE),style=k)
            self.commit(data,msg='Estilo salvo. Você também pode usá-lo em Camadas e Perfis e jogos.')
            pick.options(choices(),k)
        def remove():
            k=pick.get();op.demand(k,'Selecione um estilo.')
            self.commit(op.tweak(self.conf,'styles',k,None))
            pick.options(choices());load()
        self.buttons(form,('Salvar estilo',save,True),('Excluir',remove))
        before=[None]
        def paint():
            v=spec()
            state=display.get(),v
            if state==before[0]:return
            before[0]=state
            im=design(self.c,self.c.cards[display.get()],theme=v)
            self.picture(cv,im,400)
            background=im.crop((135,150,265,261)).resize((1,1)).getpixel((0,0))
            ok=min(abs(layers.luminance(bytes.fromhex(v[k][1:]))-layers.luminance(background)) for k in ('primary','secondary'))>=65
            set_text(contrast,'Contraste estimado    ·    '+('bom' if ok else 'baixo. Confira as cores e o contorno.'),GREEN if ok else WARM)
        load();self.every(125,paint)
