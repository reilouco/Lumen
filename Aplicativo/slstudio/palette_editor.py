"""Escolhas de dados por modelo e perfil. O rascunho não muda a saída USB."""
from __future__ import annotations
from datetime import datetime
import math
from . import ui_local as tk
from .ui_local import ttk,messagebox
from PIL import Image,ImageTk

from . import dials,faces,gauges,media,paleta,preview
from . import measurements as measures
from .app import BG,CARD,PANE,ENTRY,EDGE,TEXT,SOFT,GREEN,FAINT,VIOLET,WARM,set_text

WIDTH,HEIGHT=966,584
EXAMPLE=media.Values(load=28,memory=57,rpm=1240,temp=54,gpu_temp=67,gpu_load=84,pwm=59,
                     fps=60,game_fps=144,vram=4688,hot=78,watts=93,ms=6.9,p99=13.1)
EXAMPLE_STATS=gauges.Stats(31.8,13.7,242,13568,1862.,472.1,17.4,.95)
EXAMPLE_PX=tuple(tuple(round(132+106*math.sin(i*.27+j*math.tau/3)) for j in range(3)) for i in range(40))

class PaletteEditor:
    def __init__(self,a,scope=None,key='paleta'):
        self.app=a
        self.key=key
        self.custom=key=='paleta'
        self.index=measures.INDEX[key]
        self.model=measures.title(key)
        daily=a.daily
        self.catalog=c=daily.catalog
        self.draft=dict(c.palettes if self.custom else c.indicators.get(key,{}))
        self.dial=dials.Dial(key) if self.index>=faces.NATIVE else None
        self.timer=None
        self.sample=False
        self.dead=False
        self.picture=None
        root=a.parent() if hasattr(a,'parent') else a.root
        q=a.q
        self.win=w=tk.Toplevel(root)
        w.withdraw()
        w.title('Lumen    •    '+self.model)
        w.resizable(False,False)
        w.configure(bg=BG)
        w.transient(root)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.close())
        w.bind('<Control-s>',lambda e:self.commit())
        if not a.save_on_close:w.attributes('-alpha',root.attributes('-alpha'))
        x=root.winfo_rootx()+(root.winfo_width()-q(WIDTH))//2
        y=root.winfo_rooty()+(root.winfo_height()-q(HEIGHT))//2
        w.geometry(f'{q(WIDTH)}x{q(HEIGHT)}+{x}+{y}' if x>=0 and y>=0 else f'{q(WIDTH)}x{q(HEIGHT)}')
        a.txt(w,self.model,24,13,266,38,24,TEXT,True)
        a.txt(w,'Dados no centro do LCD' if self.custom else 'Indicadores do LCD',25,51,260,23,14,SOFT)
        a.txt(w,'Configuração',305,10,258,23,13,SOFT,True)
        names={p.id:p.name for p in daily.watch.state.items}
        keys=[pid for pid,v in c.links.items() if v.card==key]
        if scope and scope!=paleta.BASE and scope not in keys:keys.append(scope)
        self.scopes=[paleta.BASE,*keys]
        labels=['Padrão da Paleta' if self.custom else 'Padrão deste modelo']
        for k in keys:
            name=names.get(k) or 'Perfil '+k[:8]
            if list(names.values()).count(name)>1:name=name[:35]+'  ·  '+k[:6]
            labels.append(name if len(name)<=46 else name[:45]+'…')
        if not scope:scope=measures.active(daily,key)
        self.pick_scope=ttk.Combobox(w,values=labels,state='readonly',style='SL.TCombobox',font=a.font(14))
        self.pick_scope.current(self.scopes.index(scope) if scope in self.scopes else 0)
        self.pick_scope.bind('<<ComboboxSelected>>',lambda e:self.changed_scope())
        self.pick_scope.bind('<MouseWheel>',lambda e:'break')
        a.place(self.pick_scope,305,36,462,36)
        self.reset=a.btn(w,'Usar padrão',self.inherit,779,36,163,36)
        left=a.box(w,24,90,349,408)
        right=a.box(w,387,90,555,408)
        self.heading=a.txt(left,'PRÉVIA AO VIVO',17,12,175,27,13,GREEN,True)
        self.switch=a.btn(left,'Ver exemplo',self.example,208,10,125,32)
        self.image=a.place(tk.Label(left,bg=CARD,bd=0,highlightthickness=0),17,51,315,315)
        self.layout=a.txt(left,'',9,368,331,31,14,SOFT,False,'center')
        if self.custom:self.build_palette(a,right)
        else:self.build_units(a,right)
        self.note=a.txt(w,'',24,506,552,65,13,SOFT,False,'w',True)
        self.cancel=a.btn(w,'Cancelar',self.close,588,517,132,46)
        self.save=a.btn(w,'Salvar e aplicar',self.commit,732,517,210,46,primary=True)
        self.redraw()
        self.tick()
        w.deiconify()
        w.lift()
        w.grab_set()
        w.focus_set()
    def build_palette(self,a,right):
        a.txt(right,'O que exibir',18,10,250,30,18,TEXT,True)
        self.count=a.txt(right,'',309,10,228,30,14,GREEN,True,'e')
        self.buttons={}
        for i,k in enumerate(paleta.FIELDS):
            self.buttons[k]=a.btn(right,'',lambda key=k:self.toggle(key),
                                  18+(i%3)*175,43+(i//3)*28,169,25)
            self.buttons[k].configure(font=a.font(13,True))
        self.order_label=a.txt(right,'Ordem',18,241,115,23,14,SOFT,True)
        self.guide=a.txt(right,'',126,241,411,23,13,SOFT,False,'e')
        self.chips=[]
        for i in range(4):
            self.chips.append(a.btn(right,'',lambda j=i:self.prioritize(j),18+131*i,270,125,35))
        a.line(right,18,318,519)
        a.txt(right,'Combinações',18,324,515,25,14,SOFT,True)
        self.presets=[]
        for i,(name,order) in enumerate(paleta.PRESETS):
            self.presets.append(a.btn(right,name,lambda keys=order:self.choose(keys),
                                      18+i*131,356,125,36))
    def build_units(self,a,right):
        a.txt(right,'Dados do painel',22,15,486,34,21,TEXT,True)
        devices=measures.DEVICES[self.key]
        modes=measures.options(self.key)
        self.buttons={}
        self.readings=[]
        hint=('Escolha uma unidade para cada componente.' if len(devices)==2 else
              'Escolha uma leitura ou mantenha as duas.' if len(modes)==3 else
              'Escolha a leitura que o visor deve destacar.')
        a.txt(right,hint,22,50,510,25,14,SOFT)
        for i,k in enumerate(devices):
            y=(92+121*i) if len(devices)==2 else 135
            color=paleta.ICE if k=='cpu' else paleta.PEACH
            a.txt(right,'Processador  ·  CPU' if k=='cpu' else 'Placa de vídeo  ·  GPU',22,y,245,30,16,color,True)
            self.readings.append(a.txt(right,'',274,y,258,30,15,TEXT,True,'e'))
            for j,mode in enumerate(modes):
                gap=173 if len(modes)==3 else 260
                b=a.btn(right,measures.LABEL[mode],lambda device=i,m=mode:self.set_measure(device,m),
                        22+j*gap,y+40,gap-9,48)
                self.buttons[i,mode]=b
        a.line(right,22,330,510)
        a.txt(right,'A mudança afeta somente a exibição deste modelo. A curva da fan e os outros painéis permanecem iguais.',
              22,337,510,61,14,SOFT,False,'w',True)
    def set_measure(self,i,mode):
        selection=list(self.order)
        selection[i]=mode
        self.draft[self.scope]=measures.checked(self.key,selection)
        self.redraw()
    @property
    def scope(self):return self.scopes[self.pick_scope.current()]
    @property
    def order(self):
        if self.custom:return paleta.resolve(self.draft,self.scope)
        return measures.resolve(self.key,self.draft,self.scope)
    def changed_scope(self):
        self.pick_scope.selection_clear()
        self.redraw()
    def choose(self,order):
        self.draft[self.scope]=paleta.fields(order)
        self.redraw()
    def inherit(self):
        self.draft.pop(self.scope,None)
        self.redraw()
    def example(self):
        self.sample=not self.sample
        set_text(self.switch,'Ver ao vivo' if self.sample else 'Ver exemplo')
        set_text(self.heading,'EXEMPLO' if self.sample else 'PRÉVIA AO VIVO',WARM if self.sample else GREEN)
        self.redraw()
    def toggle(self,key):
        order=self.order
        if key in order:
            if len(order)>1:self.choose(tuple(v for v in order if v!=key))
        elif len(order)<paleta.MAXIMUM:self.choose(order+(key,))
    def prioritize(self,index):
        order=self.order
        if 0<index<len(order):self.choose((order[index],)+order[:index]+order[index+1:])
    def redraw(self):
        order=self.order
        n=len(order)
        global_scope=self.scope==paleta.BASE
        set_text(self.reset,'Restaurar inicial' if global_scope else 'Usar padrão')
        self.reset.configure(state='normal' if self.scope in self.draft else 'disabled')
        if not self.custom:
            for (device,mode),b in self.buttons.items():
                active=order[device]==mode
                b.configure(bg='#1a3b40' if active else ENTRY,fg=GREEN if active else SOFT,
                            text=('✓   ' if active else '')+measures.LABEL[mode])
            set_text(self.layout,measures.description(self.key,order))
            own=self.scope in self.draft
            text=('Os perfis sem ajuste próprio seguem o padrão deste modelo.' if global_scope else
                  'Este perfil tem uma seleção própria.' if own else 'O perfil acompanha o padrão do modelo.')
            if not global_scope and (self.scope not in self.catalog.links or self.catalog.links[self.scope].card!=self.key):
                text='Depois de salvar os dados, salve também o vínculo do modelo com este perfil.'
            elif self.sample:text+=' Os números de exemplo só aparecem nesta janela.'
            else:text+=' Um traço indica que o dado ainda não está disponível.'
            set_text(self.note,text,SOFT)
            return
        set_text(self.count,'Remova um para trocar' if n==4 else f'{n} de 4 selecionados')
        for k,b in self.buttons.items():
            selected=k in order
            spec=paleta.FIELDS[k]
            set_text(b,(str(order.index(k)+1)+'   ' if selected else '+   ')+spec.name)
            disabled=n==4 and not selected or n==1 and selected
            b.configure(bg='#23364b' if selected else ENTRY,fg=spec.color if selected else SOFT,
                        disabledforeground=spec.color if selected else '#7488a3',
                        state='disabled' if disabled else 'normal',relief='flat',bd=0)
        for i,b in enumerate(self.chips):
            if i>=n:
                b.place_forget()
                continue
            self.app.place(b,18+131*i,270,125,35)
            spec=paleta.FIELDS[order[i]]
            set_text(b,f'{i+1}   {spec.label} {spec.unit}'.strip(),spec.color)
            b.configure(bg=PANE,disabledforeground=spec.color,state='normal' if i else 'disabled')
        for i,(_,keys) in enumerate(paleta.PRESETS):
            self.presets[i].configure(bg='#1a3b40' if order==keys else ENTRY,fg=GREEN if order==keys else SOFT)
        set_text(self.guide,'Clique em um dado abaixo para colocá-lo primeiro.' if n>1 else 'Adicione outro dado para dividir o espaço.')
        set_text(self.layout,('Número central','Duas linhas','Destaque e dois valores','Quatro leituras')[n-1])
        text=('Os perfis sem ajuste próprio seguem o padrão.' if global_scope else
              'Este perfil tem uma seleção própria.' if self.scope in self.draft else
              'Este perfil acompanha o padrão da Paleta.')
        if self.sample:text+=' Os números de exemplo só aparecem nesta janela.'
        elif 'fps' in order:text+=' Sem quadros de um aplicativo em tela cheia, o FPS mostra um traço.'
        elif 'leds' in order:text+=' Quadros LED mede a atualização da iluminação.'
        else:text+=' Um traço indica que o dado ainda não está disponível.'
        if not global_scope and (self.scope not in self.catalog.links or self.catalog.links[self.scope].card!='paleta'):
            text='Depois de salvar os dados, salve também o vínculo da Paleta com este perfil.'
        set_text(self.note,text,SOFT)
    def tick(self):
        self.timer=None
        if self.dead:return
        a=self.app
        if self.win.state()=='normal' and self.win.winfo_viewable():
            order=self.order
            if self.sample:
                from dataclasses import replace
                values=replace(EXAMPLE,palette=order) if self.custom else measures.apply(EXAMPLE,self.key,order)
                pixels=EXAMPLE_PX
            else:
                pixels,values=a.inputs(panel=self.index,selection=order)
                if self.custom and 'fps' in order and a.game_meter.error:
                    set_text(self.note,a.game_meter.error+' Os outros dados continuam disponíveis.',WARM)
            if not self.custom:
                for d,label in zip(measures.DEVICES[self.key],self.readings):
                    temp,load=(values.temp,values.load) if d=='cpu' else (values.gpu_temp,values.gpu_load)
                    set_text(label,media.dash(temp,' °C')+'     /     '+media.dash(load,' %'))
            conf=a.pref.scene if a.pref.scene.face==self.index else media.Screen(self.index,ring=False)
            if self.dial:frame=self.dial.draw(values,pixels,datetime.now(),stats=EXAMPLE_STATS if self.sample else None)
            else:frame=media.face(conf,values,pixels)
            if conf.angle or conf.ring:frame=media.compose(frame,conf,pixels)
            size=a.q(315)
            canvas=Image.new('RGB',(size,size),CARD)
            canvas.paste(frame.resize((size,size),Image.Resampling.BILINEAR),(0,0),preview.mask(size))
            if self.picture is None:
                self.picture=ImageTk.PhotoImage(canvas,master=self.win)
                self.image.configure(image=self.picture)
            else:self.picture.paste(canvas)
        self.timer=self.win.after(94,self.tick)
    def commit(self):
        try:
            if self.custom:
                self.catalog.change(palettes=paleta.validate(self.draft))
            else:
                changes=dict(self.catalog.indicators)
                changes[self.key]=self.draft
                self.catalog.change(indicators=measures.validate(changes))
        except (ValueError,OSError,RuntimeError,TypeError) as exc:
            messagebox.showwarning(self.model,'Não foi possível salvar. '+str(exc),parent=self.win)
            return
        a=self.app
        a.palette_controls()
        if a.pref.scene.face==self.index:a.renderer.notify()
        d=a.daily
        if d.live.busy() and d.choice.card==self.key and self.key in ('cpu','gpu'):
            d.live.change(d.service_card(self.catalog.cards[self.key]))
        page=a.daily.page
        if page:
            if page.renderer and page.selected==self.key:page.renderer.notify()
            page.draw_grid=True
            if page.selected==self.key:page.feedback='Dados salvos. A tela usa as leituras reais.'
            if page.section==1:page.swatch()
        self.close()
    def close(self):
        if self.dead:return
        self.dead=True
        if self.timer:self.win.after_cancel(self.timer)
        self.app.palette_editor=None
        self.win.grab_release()
        self.win.destroy()
        self.picture=None
