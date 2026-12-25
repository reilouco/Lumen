"""Entrada única para levar uma coleção a outro computador e conferir a restauração."""
from .widgets import *
from . import vault,portavel as tr,perfis_portateis as pp,luna

def build(h):
    left,right=h.columns((10,12))
    s=h.s
    state={'data':None,'mapping':{},'available':{},'file':None,'revision':None}
    current=h.frame(left)
    current.pack(fill='x')
    c=h.c
    panel=h.panel(current,'Levar para outro PC','01    /    Exportar',pad=14)
    life=c.studio['life']
    profile=life['nickname']
    skin=life['skin']
    if skin in luna.NAMES[:-1]:
        a,b=h.split(panel,(3,10),gap=8)
        cv=h.canvas(a,78,78,CARD)
        h.picture(cv,luna.sprite(skin,size=h.q(88)),78,round_lcd=False)
    else:b=panel
    h.label(b,idioma.join(idioma.verbatim(profile),'   ·   ',skin),16,TEXT,True,top=3,wrap=292)
    progress=h.label(b,'',14,GREEN,True,wrap=303)
    def reading():
        g=s.life.growth
        set_text(progress,f'Nível {g.level}   ·   {g.xp} XP   ·   {len(g.earned)} conquistas')
    h.every(1500,reading)
    h.line(panel,2,9)
    parts=(('Cenas do LCD',len(c.cards)),('Mídias e criações próprias',sum(v.user for v in c.cards.values())+len(c.studio['mix'])),
           ('Efeitos salvos',len(c.studio['lumen']['book'])),('Vínculos do Artemis',len(pp.refs(c))),
           ('Regras de eventos',len(c.studio['life']['rules'])))
    for title,n in parts:
        a,b=h.split(panel,(5,1))
        h.label(a,title,14,SOFT)
        h.label(b,str(n),14,GREEN,True,anchor='e')
    h.hint(panel,'Inclui também ajustes, listas, favoritos, dados dos modelos, música, repouso e alertas.',387,top=4)
    native=h.check(panel,'Incluir os perfis nativos do Artemis em ZIP',bool(s.enabled and pp.DATABASE.is_file()))
    h.hint(panel,'Esses ZIPs podem conter atalhos, caminhos e código dos efeitos. Arquivos externos ficam no PC de origem.',385)
    def export():
        file=filedialog.asksaveasfilename(title='Levar o Lumen para outro PC',parent=h.top,defaultextension='.slpack',
                initialfile='Lumen '+datetime.now().strftime('%Y-%m-%d')+'.slpack',filetypes=[('Transferência do Lumen','*.slpack')])
        if not file:return
        op.demand(not h.d.files.busy(),'Aguarde a importação de mídias.')
        op.demand(not h.c.readonly,'Confira a recuperação antes de exportar uma biblioteca protegida.')
        pref=h.a.pref
        snapshot=vault.validate(vault.visual(h.c),h.c.root)
        extra=tr.capture(h.c,s.life.growth,h.d.watch.state,h.d.director)
        include=native.get()
        def ready(count):
            if h.closed:return
            opstate=str(count)+' ZIPs do Artemis' if count else 'Perfis do Lumen'
            set_text(saved,'Salvo · '+crop(Path(file).name,40)+'\n'+opstate+' · '+tr.describe(extra['growth']),GREEN)
            h.say('Pacote conferido e salvo. Leve o .slpack ao outro PC.')
        h.work('Conferindo e exportando as mídias…',
            lambda stop,p:vault.export(snapshot,pref.tune,pref.lcd_light,file,stop,transfer=extra,native=include),ready)
    h.btn(panel,'Exportar biblioteca…',export,True)
    saved=h.hint(panel,'Guarde o .slpack em um local privado. Ele inclui suas mídias e nomes dos jogos configurados.',385,bottom=0)
    undo=h.panel(current,'Recuperação',pad=13)
    def revert():
        token=getattr(h,'last_transfer',None)
        if token and token[0]==h.c.revision:
            old,tune=token[1:]
        else:
            old=vault.previous(h.c)
            tune=None
        change=' Também serão restaurados o nível e o XP anteriores.' if getattr(old,'_progress',None) is not None else ''
        if not h.yes('Recuperar a edição anterior da biblioteca e dos ajustes?'+change):return
        h.restore_result((old,tune),h.c.revision)
    h.buttons(undo,('Desfazer edição',revert),('Histórico de backups',lambda:h.open('recuperacao')),compact=True)
    if c.storage_warning:h.hint(undo,c.storage_warning,tone=WARM)
    editor=h.frame(left)
    area=h.panel(right,'Carregar neste PC','02    /    Importar',pad=14)
    def choose():
        file=filedialog.askopenfilename(parent=h.top,title='Abrir transferência do Lumen',
                                        filetypes=[('Pacote do Lumen','*.slpack')])
        if not file:return
        revision=h.c.revision
        snapshot=vault.validate(vault.visual(h.c),h.c.root)
        profiles=h.d.watch.state
        def ready(result):
            state.update(file=file,data=result,revision=revision)
            show_result()
        h.work('Conferindo o pacote…',lambda stop,p:vault.review(snapshot,file,profiles,stop,p),ready)
    h.btn(area,'Escolher arquivo .slpack…',choose)
    intro=h.frame(area);intro.pack(fill='x')
    h.hint(intro,'Aceita pacotes de transferência e cópias visuais de versões anteriores.',467)
    h.line(intro)
    h.label(intro,'No outro computador',16,TEXT,True,bottom=8)
    for num,title,body in (
        ('1','Abra esta versão do Lumen','Transfira o arquivo .slpack e selecione-o aqui. Você verá as diferenças antes de aplicar.'),
        ('2','Confira os perfis do Artemis','Se faltarem perfis, salve os ZIPs do pacote, importe os desejados no Artemis e atualize os vínculos aqui.'),
        ('3','Escolha o que importar','Você pode recuperar tudo ou só alguns grupos, como o progresso do mascote. A biblioteca guarda uma cópia para desfazer.')):
        line=h.row(intro,top=5)
        h.label(line,num+'    '+title,14,GREEN,True)
        h.hint(line,body,401,bottom=10)
    h.line(intro)
    h.hint(intro,'A conexão dos dispositivos, a curva da fan, o serviço, as permissões e o início com o Windows ficam neste PC.',456,tone=SOFT,bottom=0)
    detail=h.frame(area)
    title=h.label(detail,'',15,GREEN,True,top=3,wrap=465)
    incoming=h.label(detail,'',14,TEXT,True,wrap=475)
    info=h.hint(detail,'',468)
    binding=h.hint(detail,'',462,tone=WARM)
    def separate():
        folder=filedialog.askdirectory(parent=h.top,title='Onde criar a pasta com os perfis do Artemis?',mustexist=True)
        if not folder:return
        result=state['data'];file=state['file']
        def done(path):
            h.say('ZIPs conferidos e salvos em '+str(path))
            set_text(binding,'Importe os ZIPs desejados no Artemis. Depois clique em “Vínculos” e “Atualizar do Artemis”.',GREEN)
        h.work('Conferindo os perfis do Artemis…',lambda stop,p:vault.separate(c,file,result.signature,folder,stop),done)
    editbtn,zipbtn=h.buttons(detail,('Vínculos…',lambda:edit()),('Salvar ZIPs do Artemis…',separate),compact=True)
    h.line(detail,8,7)
    h.label(detail,'O que importar',16,TEXT,True)
    a,b=h.split(detail,(1,1))
    options=[h.check(a if i<4 else b,label,True) for i,label in enumerate(tr.GROUPS)]
    caution=h.hint(detail,'',468,top=4)
    def restore():
        result=state['data']
        op.demand(result is not None,'Primeiro escolha um arquivo .slpack.')
        file=state['file'];revision=state['revision']
        op.demand(h.c.revision==revision,'A coleção mudou. Escolha o arquivo outra vez.')
        selected=[i for i,v in enumerate(options) if v.get()]
        op.demand(selected,'Escolha pelo menos um grupo.')
        mapping=dict(state['mapping'])
        if any(i in selected for i in (2,3,4)):
            pp.validate_map(result.needed,mapping)
            watch=h.d.watch.state
            if mapping:
                op.demand(watch.valid and set(mapping.values())<={p.id for p in watch.items},
                          'Os perfis locais mudaram. Abra Vínculos e atualize a lista.')
        else:mapping={}
        msg='Importar os grupos marcados de “'+crop(Path(file).name,72)+'”? Os ajustes desses grupos serão substituídos.'
        if tr.PROGRESS in selected:
            x=tr.buddy(result.extra['growth']);g=s.life.growth
            msg+=f'\n\nMascote · nível {g.level} ({g.xp} XP) → nível {x.level} ({x.xp} XP).'
            if x.xp<g.xp:msg+=' O progresso deste PC será reduzido.'
            if set(g.earned)-set(x.earned):msg+=' O pacote não contém todas as suas conquistas.'
        if len(result.needed)>len(mapping) and any(i in selected for i in (2,3,4)):
            msg+='\n\nOs vínculos sem destino ficam guardados com os IDs de origem.'
        if not h.yes(msg):return
        snapshot=vault.validate(vault.visual(h.c),h.c.root)
        h.work('Conferindo mídias, ajustes e vínculos…',
               lambda stop,p:vault.prepare(snapshot,file,selected,result.signature,stop,mapping=mapping),
               lambda value:h.restore_result(value,revision),discard=lambda item:vault.release(item[0]))
    h.btn(detail,'Aplicar grupos selecionados',restore,True)
    h.hint(detail,'Adiciona mídias e substitui os ajustes marcados. Os ZIPs nativos são separados e nunca são executados pelo Lumen.',472,tone=FAINT,bottom=0)
    def bind_info():
        result=state['data'];count=len(result.needed)
        zips=len(result.extra.get('native',{}))
        msg=f'Artemis   ·   {len(state["mapping"])} de {count} vínculos reconhecidos   ·   {zips} ZIPs'
        set_text(binding,msg,GREEN if len(state['mapping'])==count else WARM)
        editbtn.configure(state='normal' if count else 'disabled')
        zipbtn.configure(state='normal' if zips else 'disabled')
    def relink():
        result=state['data']
        profiles=h.d.watch.state
        state['available']={v.id:v for v in profiles.items} if profiles.valid else {}
        state['mapping']=result.binding(profiles)
        bind_info()
    def back():
        editor.pack_forget()
        current.pack(fill='x')
    def show_result():
        back()
        intro.pack_forget()
        detail.pack(fill='x')
        result=state['data']
        set_text(title,crop(idioma.verbatim(Path(state['file']).name),54))
        set_text(info,'\n'.join(result.details[:6]+result.details[7:]))
        relink()
        modern=bool(result.extra)
        for i,v in enumerate(options):
            v.widget.configure(state='normal' if i<5 or modern else 'disabled')
            v.set(i<5 or modern)
        if modern:
            record=result.extra['growth'];g=tr.buddy(record)
            set_text(incoming,idioma.join(idioma.verbatim(result.name),'   ·   ',tr.describe(record)))
            lower=g.xp<s.life.growth.xp or not set(s.life.growth.earned)<=set(g.earned)
            if lower:options[tr.PROGRESS].set(False)
            set_text(caution,'O pacote tem menos XP ou conquistas. Desmarquei a importação do progresso para preservar o seu.' if lower
                     else 'Os números à esquerda são deste PC. À direita estão os do pacote.',WARM if lower else SOFT)
        else:
            set_text(incoming,'Cópia visual anterior · progresso não incluído')
            set_text(caution,'Esta versão guarda a aparência em Ajustes e eventos. O XP atual será preservado.',WARM)
    def edit():
        result=state['data']
        current.pack_forget()
        for w in editor.winfo_children():w.destroy()
        editor.pack(fill='x')
        panel=h.panel(editor,'Vínculos do Artemis','Conferência',pad=14)
        h.hint(panel,'O Lumen compara o ID, depois o nome e a categoria. Confira cada destino ou mantenha o ID original se ainda faltar um perfil.',365)
        def refresh():
            relink();edit()
        h.btn(panel,'Atualizar do Artemis',refresh,compact=True)
        h.hint(panel,'Atualizar refaz as sugestões com os perfis disponíveis.',374)
        rows=sorted(result.needed,key=lambda k:(result.title(k).casefold(),k))
        box=h.listbox(panel,min(8,max(3,len(rows))),on=lambda:select())
        def profile_title(pid):
            value=result.title(pid)
            return idioma.verbatim(value) if pid in result.extra.get('names',{}) else idioma.tr(value)
        def redraw(idx):
            box.delete(0,'end')
            for pid in rows:
                box.insert('end',idioma.verbatim(('  ✓   ' if pid in state['mapping'] else '  ○   ')+crop(profile_title(pid),43)+'   ·   '+pid[:6]))
            box.selection_set(idx);box.see(idx)
        target=h.choose(panel,'Destino neste PC',[('', 'Manter o ID original')]+[
            (v.id,idioma.verbatim(v.label+'  ·  '+v.id[:6])) for v in state['available'].values()],'',lambda:assign())
        desc=h.hint(panel,'',368)
        def index_():
            selected=box.curselection()
            return selected[0] if selected else 0
        def select():
            pid=rows[index_()]
            target.put(state['mapping'].get(pid,''))
            set_text(desc,idioma.join('Origem · ',profile_title(pid),'\n',idioma.verbatim(pid)))
        def assign():
            i=index_();pid=rows[i]
            value=target.get()
            mapping=dict(state['mapping'])
            if value:mapping[pid]=value
            else:mapping.pop(pid,None)
            try:pp.validate_map(result.needed,mapping)
            except ValueError:
                select();raise
            state['mapping']=mapping
            redraw(i);select();bind_info()
        redraw(0);select()
        h.btn(panel,'Concluir conferência',back,True)
        h.hint(panel,'Os destinos escolhidos entram em vigor ao aplicar os grupos.',370)
        state.update(box=box,target=target,assign=assign,select=select)
    h.transfer_form=dict(state=state,options=options,native=native,export=export,choose=choose,restore=restore,
                         separate=separate,revert=revert,edit=edit,back=back,show=show_result,relink=relink)
    h.disposers.append(lambda:setattr(h,'transfer_form',None))
