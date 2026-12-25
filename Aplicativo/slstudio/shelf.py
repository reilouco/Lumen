"""Biblioteca, vínculos e preferências integrados à janela do Lumen."""
from __future__ import annotations

from . import ui_local as tk
from .ui_local import ttk,filedialog,messagebox
from pathlib import Path
import time,unicodedata
from PIL import Image,ImageTk
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,FAINT,GREEN,VIOLET,WARM,BAD,set_text
from . import desktop,instruments,library as lib,media,motion,preview,lcscreen,fileiras,faces,loops
from .sequence_page import SequencePage
from . import measurements as measures, paleta
from . import idioma

def plain(text):
    return ''.join(ch for ch in unicodedata.normalize('NFD',text.casefold()) if not unicodedata.combining(ch))

from . import rituais
SPOTLIGHT=('arena_forja','necrose','glitch','singularidade','lumi','arena_duelo',
           'sharingan','spotify','musica','paleta','arena_neon','umbra')
FEATURED=tuple(dict.fromkeys((*SPOTLIGHT,'fluidez','cpu','orbita','horizonte','arco','draco',*loops.ESTREIAS,*loops.ARENA)))
def highlighted(cards,stars):
    return dict.fromkeys((*SPOTLIGHT[:2],*(k for k in cards if k in stars),*FEATURED,*cards))

def short(text,n):
    text=idioma.tr(text)
    return text if len(text)<=n else idioma.verbatim(text[:n-1].rstrip()+'…')

class Shelf:
    def __init__(self,daily):
        self.daily=daily
        self.a=a=daily.app
        self.c=c=daily.catalog
        self.top=a.box(a.root,24,88,1032,555,BG)
        self.top.place_forget()
        self.visible=False
        self.section=0
        self.pages=[a.box(self.top,0,57,1032,498,BG) for i in range(4)]
        self.tabs=[]
        for i,(name,x,w) in enumerate((('Coleção',0,103),('Perfis do Artemis',249,155),('Início e bandeja',410,147),('Sequência',109,134))):
            self.tabs.append(a.btn(self.top,name,lambda j=i:self.show(j),x,0,w,42))
        self.current=a.txt(self.top,'',563,0,282,43,13,SOFT,True,'e')
        self.rejoin=a.btn(self.top,'Retomar perfis',daily.resume_links,704,0,141,42)
        self.rejoin.place_forget()
        self.manual_visible=False
        self.switch=a.btn(self.top,'Ativar LCD',self.toggle,860,0,172,42,primary=True)
        self.grid_page=self.list_page=0
        self.selected=daily.choice.card
        self.edit_id=None
        self.requested=None
        self.metrics={}
        self.metric_due=0.
        self.last_profiles=None
        self.dialog=None
        self.renderer=None
        self.last_preview=None
        self.last_update=0
        self.draw_grid=True
        self.feedback=''
        self.imported=[]
        self.artwork={}
        self.search_after=None
        self.resetting=False
        self.fit=0
        self.angle=0
        self.build_media()
        self.build_links()
        self.build_settings()
        self.seq=SequencePage(self,self.pages[3])
        self._themes()
    def build_media(self):
        a=self.a
        left=a.box(self.pages[0],0,0,618,498)
        right=a.box(self.pages[0],632,0,400,498)
        self.themes=a.combo(left,(lib.ALL,),0,self.filter,16,15,184,37)
        self.types=a.combo(left,('Todos os tipos','Painéis','Animações','Importados','Favoritos'),0,self.filter,209,15,157,37)
        search=a.box(left,375,15,227,37,ENTRY)
        self.query=tk.StringVar()
        a.txt(search,'Buscar',10,0,51,37,13,SOFT,True)
        self.search=a.place(tk.Entry(search,bd=0,highlightthickness=0,textvariable=self.query,bg=ENTRY,fg=TEXT,
                                      font=a.font(14),insertbackground=GREEN),65,3,131,31)
        self.search.bind('<Escape>',lambda e:self.query.set(''))
        self.query.trace_add('write',self.search_event)
        a.btn(search,'×',lambda:self.query.set(''),197,1,29,34)
        self.total=a.txt(left,'',193,433,110,50,13,SOFT,True,'center')
        self.import_btn=a.btn(left,'+  Importar',self.import_media,16,438,158,40,primary=True)
        self.empty=a.txt(left,'Nenhuma cena encontrada.\nTente outro tema, tipo ou termo.',20,154,578,114,17,SOFT,False,'center')
        self.empty.place_forget()
        self.clear=a.btn(left,'Limpar filtros',self.clear_filters,309,438,136,40)
        self.cards=[]
        for i in range(6):
            x=16+(i%3)*198
            y=65+(i//3)*181
            cell=a.box(left,x,y,190,173,PANE)
            pic=a.place(tk.Label(cell,bg=PANE,bd=0,highlightthickness=0),41,9,108,108)
            title=a.txt(cell,'',6,119,178,25,15,TEXT,True,'center')
            desc=a.txt(cell,'',6,143,178,22,12,SOFT,False,'center')
            for w in (cell,pic,title,desc):
                w.configure(cursor='hand2')
                w.bind('<Button-1>',lambda e,j=i:self.pick(j))
                w.bind('<MouseWheel>',lambda e:self.paginate(-1 if e.delta>0 else 1))
            self.cards.append((cell,pic,title,desc))
        self.prev=a.btn(left,'‹',lambda:self.paginate(-1),457,442,41,38)
        self.num=a.txt(left,'',499,442,61,38,12,SOFT,True,'center')
        self.next=a.btn(left,'›',lambda:self.paginate(1),561,442,41,38)
        self.category=a.txt(right,'',42,11,316,26,12,GREEN,True,'center')
        self.star=a.btn(right,'☆',self.favorite,353,7,37,34)
        self.star.configure(font=('Segoe UI Symbol',-a.q(16)))
        self.image=a.place(tk.Label(right,bg=CARD,bd=0),88,41,224,224)
        self.caption=a.txt(right,'',16,270,368,34,21,TEXT,True,'center')
        self.sub=a.txt(right,'',12,306,376,25,14,SOFT,False,'center')
        self.form_btn=a.btn(right,'Escolher forma',self.toggle_forms,83,304,234,30)
        self.form_btn.configure(fg=GREEN)
        self.form_btn.place_forget()
        self.forms=None
        self.action=a.btn(right,'Aplicar no LCD',self.apply,19,342,177,44,primary=True)
        self.action.configure(disabledforeground=BG)
        self.add_slot=a.btn(right,'+  Sequência',self.enqueue,204,342,177,44)
        self.bind_btn=a.btn(right,'Vincular a perfil',self.link_card,19,396,140,35)
        self.edit_btn=a.btn(right,'Editor',self.edit_preview,166,396,95,35)
        self.manage=a.btn(right,'Organizar',self.organize,268,396,113,35)
        self.tip=self.note=a.txt(right,'',13,439,374,51,13,SOFT,False,'center',True)
    def build_links(self):
        a=self.a
        p=self.pages[1]
        left=a.box(p,0,0,505,498)
        right=a.box(p,519,0,513,498)
        self.rule_header=a.txt(left,'Perfis',20,13,310,33,18,TEXT,True)
        self.follow=a.toggle(left,'Seguir perfis',self.c.follow,self.follow_changed,344,16,150)
        a.line(left,18,55,469)
        self.rows=[]
        for i in range(8):
            row=a.box(left,12,65+i*46,481,42)
            tag=a.txt(row,'',9,0,19,41,17,GREEN,True,'center')
            title=a.txt(row,'',34,0,243,41,14,TEXT,True)
            name=a.txt(row,'',280,0,185,41,13,SOFT,False,'e')
            for w in (row,tag,title,name):
                w.configure(cursor='hand2')
                w.bind('<Button-1>',lambda e,j=i:self.select_rule(j))
                w.bind('<MouseWheel>',lambda e:self.turn_rules(-1 if e.delta>0 else 1))
            self.rows.append((row,tag,title,name))
        self.rule_note=a.txt(left,'',19,439,318,47,13,SOFT,False,'w',True)
        self.back=a.btn(left,'‹',lambda:self.turn_rules(-1),343,443,42,37)
        self.page_num=a.txt(left,'',388,443,57,37,13,SOFT,True,'center')
        self.more=a.btn(left,'›',lambda:self.turn_rules(1),447,443,42,37)
        self.ed_category=a.txt(right,'',22,12,464,27,12,GREEN,True)
        self.ed_label=a.txt(right,'',22,43,464,33,21,TEXT,True)
        a.txt(right,'Cena do LCD',22,87,270,23,14,SOFT,True)
        self.link_data=a.btn(right,'Editar dados…',lambda:a.edit_palette(self.edit_id or paleta.BASE,
                            list(self.c.cards)[max(0,self.scene.current())]),333,80,156,30)
        self.link_data.place_forget()
        self.scene=a.combo(right,('Escolher cena',),0,self.swatch,22,116,467,39)
        self.light_title=a.txt(right,'Efeito pelo L-Connect',22,168,466,24,14,SOFT,True)
        self.mode=a.combo(right,motion.NAMES,0,self.swatch,22,198,467,39)
        self.direct_mode=a.txt(right,'',22,198,467,39,15,GREEN,True)
        self.direct_mode.place_forget()
        self.route_seen=None
        card=a.box(right,22,254,467,99,PANE)
        self.sample=a.place(tk.Label(card,bg=PANE,bd=0),12,11,77,77)
        self.description=a.txt(card,'',103,5,349,89,13,SOFT,False,'w',True)
        self.save_link=a.btn(right,'Salvar vínculo',self.bind,22,367,257,45,primary=True)
        self.clear_link=a.btn(right,'Remover vínculo',self.unbind,289,367,200,45)
        self.notice=a.txt(right,'',22,423,468,64,13,SOFT,False,'w',True)
    def build_settings(self):
        a=self.a
        p=self.pages[2]
        left=a.box(p,0,0,509,498)
        right=a.box(p,523,0,509,498)
        a.txt(left,'Ao entrar no Windows',22,17,460,35,20,TEXT,True)
        try:startup=desktop.startup()
        except Exception:startup=False
        self.logon=a.toggle(left,'Abrir o Lumen na bandeja',startup,self.change_startup,22,57,463)
        self.tray=a.toggle(left,'Minimizar para a bandeja do sistema',self.c.tray,self.pref_changed,22,90,463)
        a.line(left,22,133,465)
        a.txt(left,'Cabo original  ·  2 fios',22,147,461,30,18,TEXT,True)
        self.leds=a.toggle(left,'Retomar os LEDs do Artemis',self.c.resume_leds,self.pref_changed,22,185,460)
        self.resume=a.toggle(left,'Retomar a cena do LCD',self.c.resume_lcd,self.pref_changed,22,218,461)
        a.line(left,22,262,465)
        a.txt(left,'Após a troca  ·  4+2',22,274,461,30,18,TEXT,True)
        self.direct={}
        for i,(name,label) in enumerate((('direct_leds','Retomar os 40 LEDs pelo dongle'),
                                         ('direct_lcd','Retomar o LCD pelo USB, mesmo sem dongle'))):
            self.direct[name]=a.toggle(left,label,bool(getattr(self.c,name)),
                                       lambda k=name:self.set_direct(k),22,310+32*i,462)
        self.start_hint=a.txt(left,'',23,383,461,96,14,SOFT,False,'w',True)
        a.txt(right,'Estado da integração',22,17,460,35,20,TEXT,True)
        panel=a.box(right,22,67,465,202,PANE)
        self.lines=[]
        for i,title in enumerate(('Artemis','Perfil','Luz da SL','LCD','Bandeja')):
            a.txt(panel,title,16,8+i*38,100,33,14,SOFT,True)
            self.lines.append(a.txt(panel,'',121,8+i*38,329,33,14,TEXT,True,'e'))
        self.control_title=a.txt(right,'Refrigeração pelo L-Connect',22,292,465,32,18,GREEN,True)
        self.control_info=a.txt(right,'',22,333,464,82,14,SOFT,False,'w',True)
        a.btn(right,'Guia de uso',a.help,22,433,205,41)
        a.btn(right,'Sair e restaurar',a.on_close,240,433,247,41)
    def show(self,section,*,requested=None):
        if self.forms and section!=0:self.forms.close()
        self.requested=requested
        if not self.visible:
            self.a.place(self.top,24,88,1032,555)
            self.top.lift()
            self.visible=True
            self.selected=self.daily.choice.card
            self.show_selection()
            set_text(self.a.library_btn,'Voltar')
        if section==0 and requested in self.c.cards:
            self.selected=requested
            self.show_selection()
        self.section=section
        self.pages[section].lift()
        for i,button in enumerate(self.tabs):
            button.configure(bg='#1a3b40' if i==section else CARD,fg=GREEN if i==section else SOFT)
        if section==1:
            current=self.daily.owner or self.daily.watch.state.first()
            self.rule_focus(current.id if current else '')
        if section==3:self.seq.open()
        if section==0:
            self.draw_grid=True
            self.new_preview()
        else:self.stop_renderer()
        self.update_screen()
    def hide(self):
        if self.forms:self.forms.close()
        self.cancel_search()
        self.top.place_forget()
        self.visible=False
        set_text(self.a.library_btn,'Biblioteca')
        self.stop_renderer()
        self.a.last_canvas=None
    def close(self):
        self.cancel_search()
        self.stop_renderer()
        if self.dialog and self.dialog.winfo_exists():self.dialog.destroy()
    def stop_renderer(self):
        if self.renderer:self.renderer.close()
        self.renderer=None
        self.last_preview=None
    def new_preview(self):
        if not self.selected or not self.visible or self.section!=0:
            self.stop_renderer()
            return
        self.last_preview=None
        self.preview_scene=self.c.cards[self.selected].scene(self.c.root)
        if self.share_preview():
            self.stop_renderer()
            return
        if not self.renderer:
            self.renderer=media.Renderer(lambda:self.a.inputs(panel=self.preview_scene.face),lambda:self.preview_scene,
                                         still_media=self.c.still_media,checked_media=self.c.checked_media,
                                         values_only=lambda:self.a.input_values(panel=self.preview_scene.face))
            if hasattr(self.a,'plus'):
                from .layers import Decorator
                self.renderer.stylist=Decorator(self.a,preview=True)
                self.renderer.notify(restart=True)
        else:self.renderer.notify()
    def share_preview(self):
        return (self.a.lcd.active() and self.a.pref.scene==self.preview_scene
                and not self.a.lcd.owns_video())
    def _themes(self):
        self.cancel_search()
        self.resetting=True
        self.themes.configure(values=[lib.ALL]+self.c.themes())
        self.themes.current(0)
        self.types.current(0)
        self.query.set('')
        self.resetting=False
        self.grid_page=0
        self.draw_grid=True
    def filtered(self):
        theme=self.themes.original()
        kind=self.types.current()
        words=plain(self.query.get()).split()
        matches=[]
        for c in self.c.cards.values():
            if theme!=lib.ALL and c.theme!=theme:continue
            if kind==1 and c.kind!='sensor' or kind==2 and c.kind not in ('gif','video'):continue
            if kind==3 and not c.user or kind==4 and c.id not in self.c.stars:continue
            if words:
                haystack=plain(idioma.searchable(c.name,c.theme,c.description,self.reading_detail(c),loops.keywords(c.id),
                               *(['Uso','Temperatura'] if c.id in measures.DEVICES else [])))
                if not all(w in haystack for w in words):continue
            matches.append(c)
        # A coleção principal tem uma única entrada para a família. Busca, tema e
        # favoritos continuam permitindo o acesso direto às formas individuais.
        if theme==lib.ALL and kind in (0,2) and not words:
            representative=self.selected if self.selected in loops.FORMAS else 'sharingan'
            rest=[c for c in matches if c.id not in loops.SHARINGAN]
            if kind==2:return [self.c.cards[representative]]+rest
            allowed={c.id for c in rest}|{representative}
            return [self.c.cards[v] for k in highlighted(self.c.cards,self.c.stars)
                    if (v:=representative if k=='sharingan' else k) in allowed and (k=='sharingan' or k not in loops.SHARINGAN)]
        return matches
    def clear_filters(self):
        self._themes()
        if self.selected in self.c.cards:self.show_selection()
        else:self.filter()
    def cancel_search(self):
        if self.search_after is not None:
            self.top.after_cancel(self.search_after)
            self.search_after=None
    def search_event(self,*_):
        if self.resetting:return
        self.cancel_search()
        self.search_after=self.top.after(160,self.filter)
    def filter(self):
        if self.forms:self.forms.close()
        self.cancel_search()
        self.grid_page=0
        rows=self.filtered()
        self.selected=rows[0].id if rows else ''
        self.draw_grid=True
        self.new_preview()
    def show_selection(self):
        self._themes()
        self.grid_page=next((i//6 for i,card in enumerate(self.filtered()) if card.id==self.selected),0)
    def paginate(self,step):
        n=max(0,(len(self.filtered())-1)//6)
        self.grid_page=min(n,max(0,self.grid_page+step))
        self.draw_grid=True
    def pick(self,index):
        rows=self.filtered()
        idx=index+6*self.grid_page
        if idx>=len(rows):return
        self.selected=rows[idx].id
        self.feedback=''
        self.draw_grid=True
        self.new_preview()
        self.update_screen()
    def toggle_forms(self):
        if self.selected not in loops.SHARINGAN:return
        if not self.forms:
            from .formas import Formas
            self.forms=Formas(self)
        if self.forms.visible:self.forms.close()
        else:self.forms.open()
    def photo(self,widget,base,size,bg):
        side=self.a.q(size)
        canvas=Image.new('RGB',(side,side),bg)
        canvas.paste(base.resize((side,side),Image.Resampling.LANCZOS),(0,0),preview.mask(side))
        widget.photo=ImageTk.PhotoImage(canvas)
        widget.configure(image=widget.photo)
    def reading_detail(self,card):
        if card.id in measures.DEVICES:
            return measures.description(card.id,measures.current(self.a.daily,card.id))
        if card.id in loops.ARENA:
            genre='FPS' if card.id=='arena_ion' else loops.ARENA[card.id]
            return f'{genre} · {loops.LOOPS[card.id][2]} s'
        return card.description
    def panel_values(self,key,selection=None):
        return self.a.input_values(panel=7+media.PANEL_KEYS.index(key),selection=selection)
    def artwork_for(self,card,scope=None):
        key=card.id
        if key=='lumi':
            from .dials import Dial
            from . import amostras
            cfg=self.c.studio['life']
            rev=('mascote',self.c.revision,idioma.CURRENT)
            if rev not in self.artwork:
                if len(self.artwork)>30:self.artwork.clear()
                sample=amostras.values(cfg,1.3,'calm',outfit=0)
                self.artwork[rev]=Dial('lumi').draw(sample,amostras.pixels(1.3),t=1.3)
            return self.artwork[rev]
        if isinstance(card,lib.Composition):
            from .palette_editor import EXAMPLE,EXAMPLE_STATS,EXAMPLE_PX
            from . import layers
            from datetime import datetime
            base=self.artwork_for(card.base).resize((400,400))
            return layers.draw(base,self.c.studio['mix'][key]['layers'],EXAMPLE,EXAMPLE_PX,datetime.now(),EXAMPLE_STATS,pulse=.8)
        if key in measures.INDEX:
            from .palette_editor import EXAMPLE,EXAMPLE_STATS,EXAMPLE_PX
            from .dials import Dial
            from datetime import datetime
            from dataclasses import replace
            if key=='paleta':
                order=paleta.resolve(self.c.palettes,scope or measures.active(self.a.daily,key))
                values=replace(EXAMPLE,palette=order)
            else:
                modes=measures.resolve(key,self.c.indicators.get(key,{}),scope or measures.active(self.a.daily,key))
                if key in instruments.PANELS:return instruments.draw(key,self.panel_values(key,modes))
                values=measures.apply(EXAMPLE,key,modes)
            return Dial(key).draw(values,EXAMPLE_PX,datetime.now(),1.5,EXAMPLE_STATS)
        if key in instruments.PANELS:return instruments.draw(key,self.panel_values(key))
        # Os cartazes da distribuição em português contêm letras rasterizadas.
        # Traduzir usando uma única amostra do próprio mostrador, sem ler sensores.
        if (idioma.CURRENT!='pt' or key in faces.HOLIDAYS or key=='glitch') and key in faces.MODELS and key not in rituais.SKIES:
            from . import ambipanel,amostras
            from datetime import datetime
            rev=(key,idioma.CURRENT,self.c.revision,datetime.now().date() if key in faces.HOLIDAYS else None)
            if rev not in self.artwork:
                if len(self.artwork)>30:self.artwork.clear()
                self.artwork[rev]=ambipanel.Preview().draw(self.c,card,self.c.studio['life'],scope,amostras.pixels(1.2),1.2)
            return self.artwork[rev]
        if card.id not in self.artwork:
            if card.id in loops.LOOPS or card.id in faces.MODELS:file=loops.ROOT/(card.id+'.png')
            elif card.id=='orbita':file=Path(__file__).with_name('orbita.png')
            else:file=self.c.root/(card.id+'.png')
            try:
                if file.resolve()!=file or file.is_symlink() or file.stat().st_size>2_000_000:
                    raise ValueError('Miniatura inválida.')
                with Image.open(file,formats=['PNG']) as im:
                    if im.width*im.height>1_000_000:raise ValueError('Miniatura muito grande.')
                    img=im.convert('RGB')
            except Exception:img=media.background()
            if len(self.artwork)>30:self.artwork.clear()
            self.artwork[card.id]=img
        return self.artwork[card.id]
    def update_metrics(self):
        # Só redesenha as leituras visíveis que mudaram. Reutiliza a última amostra.
        now=time.monotonic()
        if now<self.metric_due:return
        self.metric_due=now+1.5
        if not self.metrics:return
        for key,(pic,bg,old) in self.metrics.items():
            values=self.panel_values(key)
            value=(instruments.variant(key,values),media.dash(instruments.metric(key,values)))
            if old!=value:
                self.photo(pic,instruments.draw(key,values),108,bg)
                self.metrics[key]=(pic,bg,value)
    def grid(self):
        self.metrics.clear()
        all_cards=self.filtered()
        if not all_cards:self.a.place(self.empty,20,154,578,114)
        else:self.empty.place_forget()
        self.clear.configure(state='normal' if self.themes.current()>0 or self.types.current()>0 or self.query.get() else 'disabled')
        rows=all_cards[self.grid_page*6:][:6]
        pages=max(1,(len(all_cards)+5)//6)
        set_text(self.total,str(len(all_cards))+(' cenas' if len(all_cards)!=1 else ' cena'))
        set_text(self.num,f'{self.grid_page+1} / {pages}')
        self.prev.configure(state='normal' if self.grid_page else 'disabled')
        self.next.configure(state='normal' if self.grid_page+1<pages else 'disabled')
        for i,widgets in enumerate(self.cards):
            cell,pic,title,desc=widgets
            if i>=len(rows):
                cell.place_forget()
                continue
            card=rows[i]
            self.a.place(cell,16+(i%3)*198,65+(i//3)*181,190,173)
            chosen=card.id==self.selected
            color='#17373f' if chosen else PANE
            for w in widgets:w.configure(bg=color)
            cell.configure(highlightthickness=1,highlightbackground=GREEN if chosen else EDGE)
            if card.id in instruments.PANELS:
                values=self.panel_values(card.id)
                value=(instruments.variant(card.id,values),media.dash(instruments.metric(card.id,values)))
                self.metrics[card.id]=(pic,color,value)
                self.photo(pic,instruments.draw(card.id,values),108,color)
            else:self.photo(pic,self.artwork_for(card),108,color)
            name=loops.FORMAS.get(card.id,card.caption)
            detail='Sharingan · Giro contínuo' if card.id in loops.FORMAS else (
                '15 formas · Ciclo completo' if card.id=='sharingan' else
                self.reading_detail(card) if not card.user else card.theme)
            set_text(title,short(('★ ' if card.id in self.c.stars else '')+name,19),GREEN if chosen else TEXT)
            set_text(desc,short(detail,27))
        self.draw_grid=False
        if self.selected in loops.SHARINGAN:
            self.sub.place_forget()
            self.a.place(self.form_btn,83,304,234,30)
        else:
            self.form_btn.place_forget()
            self.a.place(self.sub,12,306,376,25)
        if self.forms:self.forms.update()
        for button in (self.star,self.bind_btn,self.edit_btn,self.add_slot):
            button.configure(state='normal' if self.selected else 'disabled')
        if not self.selected:
            self.manage.configure(state='disabled')
            self.image.configure(image='')
            for label in (self.category,self.caption,self.sub):set_text(label,'')
            return
        item=self.c.cards[self.selected]
        set_text(self.edit_btn,'Festas' if item.id in faces.HOLIDAYS else 'Eventos' if item.id in rituais.SCENES else 'Dados…' if item.id in measures.INDEX else 'Som…' if item.id=='musica' else
                 'Camadas' if item.id in self.c.studio['mix'] else 'Giro…' if item.id in loops.SHARINGAN else
                 'Emenda' if item.user and item.kind in ('video','gif') else 'Editor')
        set_text(self.star,'★' if self.selected in self.c.stars else '☆',WARM if self.selected in self.c.stars else SOFT)
        set_text(self.category,short(item.theme.upper(),32)+'    /    '+lib.EXTENSIONS[item.kind].upper())
        if item.id in loops.FORMAS:
            set_text(self.category,f'FORMA {loops.SHARINGAN.index(item.id):02} DE 15    /    GIRO CONTÍNUO')
        elif item.id=='sharingan':set_text(self.category,'CICLO COMPLETO    /    90 S')
        set_text(self.caption,short(item.caption,28))
        set_text(self.sub,self.reading_detail(item))
        self.manage.configure(state='normal')
        set_text(self.manage,'Organizar' if item.user else 'Ver galeria')
        if item.kind=='sensor' and (self.a.observe.last.board=='4+2 validado' or self.a.control.resident):
            hint='No USB direto, o Lumen desenha o painel. Um traço indica que o dado está indisponível.'
        elif item.kind=='sensor':hint='Prévia ilustrativa. O L-Connect desenha o painel do visor.'
        else:hint='O Lumen repete o clipe local sem áudio até a próxima troca.'
        set_text(self.tip,hint)
    def toggle(self):
        if lcscreen.pending() and not self.daily.live.busy() and not self.a.on_fan.busy():
            self.a.play_on_fan()
        else:self.daily.toggle()
    def apply(self):
        if not self.selected:return
        try:
            self.daily.set_fixed(self.c.cards[self.selected])
            self.feedback=''
            self.update_screen()
        except Exception as exc:self.a.warn(str(exc))
    def enqueue(self):
        if not self.selected:return
        key=self.selected
        self.show(3)
        self.seq.append(key)
    def favorite(self):
        if not self.selected:return
        try:
            self.c.change(stars=self.c.stars^{self.selected})
            if self.types.current()==4:self.filter()
            self.draw_grid=True
        except Exception as exc:self.a.warn(str(exc))
    def edit_preview(self):
        if self.selected in faces.HOLIDAYS:return self.a.plus.open('festas',self.selected)
        if self.selected in rituais.SCENES:
            target={'lumi':'criatura','recado':'festas','spotify':'spotify'}.get(self.selected,('paisagem',self.selected))
            return self.a.plus.open('eventos',target)
        if self.selected=='musica':return self.a.plus.open('musica')
        if self.selected in loops.SHARINGAN:return self.a.plus.open('iris',self.selected)
        item=self.c.cards.get(self.selected)
        if item and item.user and item.kind in ('video','gif'):return self.a.plus.open('video',item.id)
        if self.selected in self.c.studio['mix']:
            return self.a.plus.open('camadas',self.selected)
        if self.selected in measures.INDEX:return self.a.edit_palette(key=self.selected)
        self.daily.select(self.c.cards[self.selected],only_preview=True)
    def link_card(self):
        self.show(1,requested=self.selected)
    def _options(self):
        return [None]+list(self.daily.watch.state.items)
    def rule_focus(self,pid):
        options=self._options()
        index=next((i for i,p in enumerate(options) if p and p.id==pid),0)
        self.list_page=index//8
        self.select_rule(index%8)
    def turn_rules(self,step):
        self.list_page=max(0,min(self.list_page+step,(len(self._options())-1)//8))
        self.select_rule(0)
    def select_rule(self,i):
        options=self._options()
        at=self.list_page*8+i
        if at>=len(options):return
        p=options[at]
        self.edit_id=p.id if p else ''
        choice=self.c.links.get(self.edit_id,self.c.base)
        self.scene.configure(values=[idioma.join(short(c.caption,31),'   /   ',short(c.category,16)) for c in self.c.cards.values()])
        key=self.requested if self.requested in self.c.cards else choice.card
        self.scene.current(list(self.c.cards).index(key))
        self.mode.current(motion.CODES.index(choice.mode))
        set_text(self.ed_category,short(p.category.upper(),45) if p else 'QUANDO NENHUM VÍNCULO ESTÁ ATIVO')
        set_text(self.ed_label,short(idioma.verbatim(p.name),36) if p else 'Cena padrão')
        set_text(self.save_link,'Salvar vínculo' if p else 'Salvar padrão')
        if self.requested:
            set_text(self.notice,'Escolha o perfil à esquerda e salve. A cena selecionada na coleção acompanha a escolha.',GREEN)
        else:
            set_text(self.notice,('O perfil vinculado tem prioridade. Ao sair, a cena anterior continua do ponto em que parou.' if p else
                     'Ao salvar, a cena padrão entra em uso. A sequência continua salva.'),SOFT)
        self.swatch()
        self.render_rules()
    def render_rules(self):
        state=self.daily.watch.state
        self.last_profiles=state
        self.follow.set(self.c.follow)
        options=self._options()
        n=max(1,(len(options)+7)//8)
        self.list_page=min(n-1,self.list_page)
        visible=options[self.list_page*8:][:8]
        set_text(self.page_num,f'{self.list_page+1} / {n}')
        set_text(self.rule_header,f'{len(options)-1} perfis  ·  {len(self.c.links)} com vínculo' if state.valid else 'Artemis indisponível')
        self.back.configure(state='normal' if self.list_page>0 else 'disabled')
        self.more.configure(state='normal' if self.list_page+1<n else 'disabled')
        from collections import Counter
        names=Counter(p.name for p in state.items)
        for i,widgets in enumerate(self.rows):
            row,tag,label,scene=widgets
            if i>=len(visible):
                row.place_forget()
                continue
            self.a.place(row,12,65+i*46,481,42)
            entry=visible[i]
            key=entry.id if entry else ''
            rule=self.c.links.get(key) if entry else self.c.base
            active=(entry.active if entry else self.daily.owner is None) and state.valid
            for w in widgets:w.configure(bg='#1a3b40' if key==self.edit_id else CARD)
            set_text(tag,'●' if active else '·',GREEN if active else FAINT)
            line=short(idioma.verbatim(entry.name),29) if entry else 'Cena padrão'
            if entry and names[entry.name]>1:
                line=short(entry.name,12)+'  /  '+short(entry.category,13)
            set_text(label,line,GREEN if key==self.edit_id else TEXT)
            set_text(scene,'Sequência' if not entry and self.c.cycling else short(self.c.cards[rule.card].caption,22) if rule else '—',VIOLET if rule else FAINT)
        self.clear_link.configure(state='normal' if self.edit_id in self.c.links else 'disabled')
        set_text(self.rule_note,('●   Ativo no Artemis   /   ' + ('Seguindo' if self.c.follow else 'Pausado')) if state.valid
                 else 'Sem Web API. Vale a programação local.',GREEN if state.valid else WARM)
    def swatch(self):
        key=list(self.c.cards)[max(0,self.scene.current())]
        if key in measures.INDEX:self.a.place(self.link_data,333,80,156,30)
        else:self.link_data.place_forget()
        if self.requested:self.requested=key
        self.photo(self.sample,self.artwork_for(self.c.cards[key],self.edit_id or paleta.BASE),77,PANE)
        self.describe_route()

    def describe_route(self):
        direct=bool(self.a.control.resident or self.a.pref.mode)
        self.route_seen=direct,self.a.pref.tune.direct_groups
        if direct:
            self.mode.place_forget()
            self.mode.configure(state='disabled')
            self.a.place(self.direct_mode,22,198,467,39)
            set_text(self.light_title,'Divisão em Iluminação')
            size=fileiras.OPTIONS[fileiras.COUNTS.index(self.a.pref.tune.direct_groups)]
            set_text(self.direct_mode,size+'   ·   lados independentes')
            set_text(self.description,'O perfil escolhe a cena do LCD. As cores continuam no Artemis, com as fileiras independentes.')
            return
        self.direct_mode.place_forget()
        self.a.place(self.mode,22,198,467,39)
        set_text(self.light_title,'Efeito pelo L-Connect')
        self.mode.configure(state='readonly')
        desc='As cores interna e externa seguem o Artemis. Cada envio aguarda confirmação pelo rádio.'
        chosen=motion.CODES[max(0,self.mode.current())]
        if chosen==motion.ambient.TRAIL:
            desc='Uma cor de fundo e um ponto móvel em cada zona. As laterais são espelhadas. A posição é definida pela animação da fan.'
        elif chosen==motion.ambient.CINEMA:
            desc='Duas cores do Artemis sem rastro. Uma para a faixa interna e outra para a externa. As laterais são espelhadas.'
        elif chosen==motion.LIT_ONLY:
            desc='A cor de cada zona usa só os pontos acesos. Marcar mais pontos da mesma cor preserva o brilho. Os dois lados acendem juntos.'
        elif self.mode.current()>0:
            desc='A fan anima a paleta do Artemis. O movimento é local. As cores da tela podem chegar com atraso.'
        set_text(self.description,desc)
    def bind(self):
        try:
            mode=(self.c.links.get(self.edit_id,self.c.base).mode if self.a.control.resident or self.a.pref.mode
                  else motion.CODES[self.mode.current()])
            choice=self.c.choice(list(self.c.cards)[self.scene.current()],mode)
            if self.edit_id:self.c.bind(self.edit_id,choice)
            else:self.c.change(base=choice,cycling=False)
            self.requested=None
            self.daily.apply_program()
            self.render_rules()
            set_text(self.notice,'Salvo. '+('Ao ativar o LCD, a seleção seguirá o Artemis.' if self.c.follow else 'Marque Seguir perfis para ativar os vínculos.'),GREEN)
        except Exception as exc:self.a.warn(str(exc))
    def unbind(self):
        if not self.edit_id:return
        try:
            self.c.bind(self.edit_id,None)
            self.requested=None
            self.daily.apply_program()
            self.rule_focus(self.edit_id)
            set_text(self.notice,'Vínculo removido. A mídia continua na biblioteca.',GREEN)
        except Exception as exc:self.a.warn(str(exc))
    def follow_changed(self):
        try:
            self.c.change(follow=self.follow.get())
            self.daily.apply_program()
            self.render_rules()
        except Exception as exc:
            self.follow.set(self.c.follow)
            self.a.warn(str(exc))
    def change_startup(self):
        try:desktop.startup(self.logon.get())
        except Exception as exc:
            self.logon.set(not self.logon.get())
            self.a.warn(str(exc))
    def set_direct(self,name):
        try:self.daily.remember_direct(name,self.direct[name].get())
        except Exception as exc:
            self.direct[name].set(bool(getattr(self.c,name)))
            self.a.warn(str(exc))
    def pref_changed(self):
        try:
            self.c.change(tray=self.tray.get(),resume_leds=self.leds.get(),resume_lcd=self.resume.get())
        except Exception as exc:
            self.leds.set(self.c.resume_leds)
            self.resume.set(self.c.resume_lcd)
            self.tray.set(self.c.tray)
            self.a.warn(str(exc))
    def organize(self):
        if self.c.cards[self.selected].user:self.form(self.c.cards[self.selected],None)
        elif self.selected in loops.ARENA:self.a.open_doc('Arena SL.html')
        else:self.a.open_doc('Galeria LCD.html')
    def import_media(self):
        if self.daily.files.busy():
            self.daily.files.stop()
            return
        files=filedialog.askopenfilenames(title='Escolher imagens, GIFs ou vídeos',parent=self.a.root,
            filetypes=[('Imagens e vídeos',' '.join('*'+s for s in sorted(media.PICTURES|media.VIDEOS))),
                       ('Imagens',' '.join('*'+s for s in sorted(media.PICTURES))),('Vídeos',' '.join('*'+s for s in sorted(media.VIDEOS)))])
        if files:self.import_selection(files)
    def import_selection(self,files):
        from .cropper import Cutter
        try:return Cutter(self,files)
        except Exception as exc:self.a.warn(str(exc))
    def form(self,item,files=None):
        if not item:return self.import_selection(files)
        a=self.a
        p=a.parent()
        t=self.dialog=tk.Toplevel(p)
        t.configure(bg=CARD)
        t.transient(p)
        t.title('Lumen    •    Organizar')
        t.geometry(f'{a.q(470)}x{a.q(356)}{p.winfo_rootx()+(p.winfo_width()-a.q(470))//2:+d}{p.winfo_rooty()+(p.winfo_height()-a.q(356))//2:+d}')
        t.resizable(False,False)
        t.grab_set()
        t.bind('<Escape>',lambda *_:t.destroy())
        a.txt(t,'Organizar mídia',21,15,429,35,21,TEXT,True)
        a.txt(t,'Tema   /   escolha ou digite um novo nome',22,58,428,24,14,SOFT)
        theme=ttk.Combobox(t,style='SL.TCombobox',font=a.font(15),values=self.c.themes())
        theme.choose(item.theme)
        a.place(theme,22,88,425,39)
        theme.focus_set()
        a.txt(t,'Nome',22,139,420,23,14,SOFT)
        name=tk.Entry(t,bg=ENTRY,fg=TEXT,bd=0,insertbackground=GREEN,font=a.font(15))
        a.place(name,22,166,425,38)
        name.insert(0,item.name)
        a.txt(t,'Remover apaga só a cópia da biblioteca. O arquivo original é preservado.',22,219,420,57,14,SOFT,False,'w',True)
        a.btn(t,'Remover…',lambda:self.delete(item,t),22,294,123,40)
        def confirm():
            try:
                self.c.rename(item.id,name.get(),lib.clean_theme(theme.original()))
                self.show_selection()
                self.feedback='Nome e tema atualizados.'
                t.destroy()
            except Exception as exc:messagebox.showwarning('Lumen',str(exc),parent=t)
        a.btn(t,'Cancelar',t.destroy,157,294,120,40)
        a.btn(t,'Salvar',confirm,288,294,159,40,primary=True)
        t.bind('<Return>',lambda *_:confirm())
    def delete(self,item,t):
        if ((self.daily.live.busy() and self.daily.live.playing==item) or self.daily.choice.card==item.id or
            self.a.pref.scene.file==str(item.path(self.c.root))):
            return messagebox.showwarning('Lumen','Selecione outra cena no painel e no LCD antes de remover.',parent=t)
        if not messagebox.askyesno('Remover da biblioteca','Remover somente a cópia de “'+item.name+'”?',parent=t,default='no'):return
        try:
            self.stop_renderer()
            self.c.remove(item.id)
            self.selected=self.c.base.card
            self.show_selection()
            self.feedback='Mídia removida. O original foi preservado.'
            t.destroy()
        except Exception as exc:messagebox.showwarning('Lumen',str(exc),parent=t)
        finally:self.new_preview()
    def receive_imports(self):
        files=self.daily.files
        while not files.queue.empty():
            result=files.queue.get_nowait()
            if isinstance(result,lib.Card):
                try:
                    self.c.add(result)
                    self.imported.append(result.id)
                except Exception as e:
                    self.feedback='Falha ao salvar a coleção.'
                    if not self.a.exit_after:self.a.warn(str(e))
                    files.stop()
                continue
            count,repeated,errors,cancelled=result
            self.feedback=('Lote interrompido. ' if cancelled else '')+f'{len(self.imported)} adicionados  ·  {repeated} repetidos  ·  {len(errors)} falhas'
            if self.imported and not self.a.exit_after:
                self.selected=self.imported[0]
                self.show_selection()
                if self.visible and self.section==0:self.new_preview()
                if self.visible and self.section==1:self.rule_focus(self.edit_id)
            if errors and not self.a.exit_after:
                self.a.warn('Não importados\n\n'+'\n'.join(errors[:6])+('\n…' if len(errors)>6 else ''))
    def update_screen(self):
        d=self.daily
        a=self.a
        p=d.watch.state
        live=d.live
        native=d.native_lcd()
        playing=live.playing
        if native and self.c.cards[d.choice.card].scene(self.c.root)==a.pref.scene:
            playing=self.c.cards[d.choice.card]
        manual=d.manual is not None
        if self.manual_visible!=manual:
            self.manual_visible=manual
            self.a.place(self.current,563,0,134 if manual else 282,43)
            if manual:self.a.place(self.rejoin,704,0,141,42)
            else:self.rejoin.place_forget()
        text=short(d.name(),36)
        if playing:
            text=short(playing.name,16) if manual else short(text,18)+'   /   '+short(playing.name,16)
        if live.phase=='error':text='Confira o LCD' if manual else 'Confira a conexão do LCD'
        set_text(self.current,text,SOFT if live.phase!='error' else WARM)
        paused=d.swap_paused()
        pending=lcscreen.pending() and not live.busy() and not a.on_fan.busy()
        usb=a.lcd.active() and not a.lcd.simulation
        ready=d.usb_ready()
        set_text(self.switch,'Troca preparada' if paused and not live.busy() else 'Pausar USB' if usb else 'Restaurar GIF' if pending else 'Pausar LCD' if live.busy() else 'Preparar USB' if ready else 'Ativar LCD')
        self.switch.configure(bg=WARM if live.busy() or pending or usb else GREEN,state='disabled' if (paused and not live.busy()) or a.exit_after or a.on_fan.busy() else 'normal')
        if self.section==0:
            if self.draw_grid:self.grid()
            self.update_metrics()
            f=d.files
            set_text(self.import_btn,'Cancelar importação' if f.busy() else '+  Importar arquivos')
            note=f.progress or self.feedback or d.status or live.status
            if not note and d.owner:note='Perfil prioritário · '+d.owner.name+'. Ao sair, a cena anterior será retomada.'
            if not note and self.selected=='paleta':note='Use Dados para escolher até quatro leituras. O FPS aparece em tela cheia.'
            if not note and self.selected in measures.DEVICES:note='Use Dados para escolher temperatura ou uso em % neste modelo.'
            if not note and self.selected in faces.MODELS:note='Prévia ao vivo. Um traço indica um dado indisponível. As miniaturas usam valores de exemplo.'
            if not note and self.selected=='sharingan':note='Use Escolher forma para repetir um único desenho ou mantenha o ciclo com as 15 formas.'
            if not note and self.selected in loops.FORMAS:note='Uma volta a cada 15 s, sem trocar de forma. Use Aplicar no LCD para salvar a escolha.'
            if not note:note='Aplicar no LCD salva a cena como padrão. Um perfil vinculado do Artemis tem prioridade.'
            if live.phase=='error' or not self.c.loaded:note=live.status or d.status
            set_text(self.note,short(note,97),WARM if live.phase=='error' else SOFT)
            shared=self.selected and self.share_preview()
            if shared and self.renderer:self.stop_renderer()
            if self.selected and not shared and not self.renderer:self.new_preview()
            if shared or self.renderer:
                img,_,seq,bad=(self.a.renderer if shared else self.renderer).snapshot
                if img and self.last_preview!=seq:
                    self.photo(self.image,img,224,CARD)
                    self.last_preview=seq
                if bad:set_text(self.tip,short(bad,86),WARM)
            selected=self.selected==self.c.base.card and not self.c.cycling and not d.manual
            fixed=selected and (not native or d.usb_scene is not None or not self.c.follow)
            set_text(self.action,'Cena aplicada' if fixed else 'Aplicar no LCD')
            self.action.configure(state='disabled' if not self.selected or paused or fixed or pending or (usb and not native) else 'normal')
            item=self.c.cards.get(self.selected)
            editable=(self.selected in measures.INDEX or self.selected=='musica' or self.selected in loops.SHARINGAN
                      or self.selected in rituais.SCENES or self.selected in faces.HOLIDAYS
                      or self.selected in self.c.studio['mix'] or item and item.user and item.kind in ('video','gif'))
            self.edit_btn.configure(state='normal' if editable or (self.selected and not usb and not live.busy()) else 'disabled')
        if self.section==3:self.seq.refresh()
        if self.section==1 and self.route_seen!=(bool(a.control.resident or a.pref.mode),a.pref.tune.direct_groups):
            self.describe_route()
        if self.section==1 and (self.last_profiles!=p or d.repaint):
            if self.edit_id and not any(x.id==self.edit_id for x in p.items):self.rule_focus('')
            else:self.render_rules()
        if self.section==2:
            if paused:
                tip='Troca preparada. A retomada do cabo original está suspensa. Em Proteção, verifique o 4+2 ou desfaça a pausa.'
            elif a.observe.last.board=='4+2 validado':
                tip='Inicie cada saída manualmente uma vez. Depois da primeira resposta, marque a opção enquanto a saída estiver ativa. Vale para a próxima abertura.'
            elif a.observe.last.board=='4+2 pendente':
                tip='Falta registrar o teste da fan sem o dongle na UEFI. As duas saídas diretas continuam pausadas.'
            elif self.c.direct_leds or self.c.direct_lcd:
                tip='Há uma preferência do 4+2. Se voltou ao cabo original, desmarque as opções do 4+2 antes de reabrir o Lumen.'
            else:
                tip='As opções do 4+2 exigem verificação do CPU_FAN na UEFI. Com dois fios, a ativação do Núcleo é feita na aba Proteção.'
            set_text(self.start_hint,tip,WARM if paused else SOFT)
            if a.observe.last.board=='4+2 validado':
                title='Rotação pela placa  ·  4+2 registrado'
                body='O Lumen aguarda até 100 s e tenta cada saída uma vez. Se a conexão mudar, inicie manualmente. O X encerra o Lumen.'
            elif a.control.resident:
                title='Refrigeração pelo Núcleo SL'
                body='Ao sair do Lumen, os envios ao LCD e aos LEDs param. O Núcleo mantém a curva no serviço do Windows. Para voltar ao L-Connect, abra Proteção.'
            elif a.observe.last.board=='2 fios':
                title='Refrigeração pelo L-Connect'
                body='O Lumen aguarda o Artemis e o L-Connect por até 100 s. Fechar no X encerra o Lumen e tenta restaurar a cena anterior.'
            else:
                title='Confira a ligação da SL'
                body='A abertura na bandeja não muda o controle do giro. Consulte a aba Proteção antes de ativar as saídas.'
            set_text(self.control_title,title)
            set_text(self.control_info,body)
            frame,rate,err=a.src.native.status()
            s=a.out.state
            size=fileiras.OPTIONS[fileiras.COUNTS.index(a.pref.tune.direct_groups)]
            if a.control.connected:
                led=('Núcleo SL · '+size if a.control.driver.enabled and s.thermal else 'Núcleo SL · luz em pausa')
                if a.control.rgb_fault:led='RGB em pausa · confira Iluminação'
            elif a.control.native:led='Transferência em andamento'
            elif not a.out.busy():led='Pausada'
            elif a.out.mode==1:led=size+' pelo rádio'
            elif a.out.mode==2:led='Sessão independente'
            else:led=s.animation.label if s.animation else 'L-Connect · 2 zonas espelhadas'
            values=(f'{rate:.1f} fps na origem' if frame else 'Sem sinal',d.name(),led,
                    a.lcd.status if usb else 'L-Connect · '+live.playing.name if live.playing else 'Pausado' if not live.busy() else live.status,
                    'Disponível' if d.tray.ready else 'Indisponível')
            for w,value in zip(self.lines,values):set_text(w,short(value,43))
        d.repaint=False
    def tick(self):
        self.receive_imports()
        if self.renderer:self.renderer.pause(self.a.root.state()!='normal')
        if self.visible and self.a.root.state()=='normal' and (time.monotonic()-self.last_update>.06 or self.daily.repaint):
            self.last_update=time.monotonic()
            self.update_screen()

