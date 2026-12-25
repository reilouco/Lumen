"""Seletor local compartilhado, com entrada hexadecimal e cores recentes da sessão."""
from .widgets import *

def parse(raw):
    text=raw.strip().removeprefix('#')
    if len(text)==3:text=''.join(c*2 for c in text)
    if len(text)!=6 or any(x not in 'abcdefABCDEF0123456789' for x in text):
        raise ValueError('Use #RRGGBB ou #RGB, por exemplo #63E5CB.')
    return '#'+text.upper()

def show(h,field):
    if getattr(h,'picker',None) and h.picker.winfo_exists():h.picker.lift();return
    q=h.q
    dlg=h.picker=tk.Toplevel(h.top)
    dlg.title('Escolher cor  ·  Lumen')
    dlg.transient(h.top);dlg.resizable(False,False)
    dlg.config(bg=CARD);dlg.withdraw()
    if not h.s.enabled:dlg.attributes('-alpha',0)
    p=h.frame(dlg,pad=20);p.pack(fill='both',expand=True)
    h.label(p,'Escolher cor',21,TEXT,True,bottom=11)
    row=h.row(p,bottom=10)
    right=h.frame(row)
    right.pack(side='right',padx=(q(11),0))
    code=h.entry(right,'Hexadecimal',parse(field.get()),width=15)
    swatch=tk.Canvas(row,width=q(228),height=q(63),bg=CARD,highlightthickness=0,bd=0)
    swatch.pack(fill='x',expand=True)
    warning=h.hint(p,'',365,bottom=8)
    channels=[]
    block=[False]
    def paint(text):
        swatch.delete('all')
        w=max(q(228),swatch.winfo_width())
        ui.rounded(swatch,0,0,w,q(60),q(10),text)
        lum=sum(x*y for x,y in zip(ui.rgb(text),(.30,.59,.11)))
        swatch.create_text(w/2,q(30),text=text,fill=BG if lum>151 else '#ffffff',font=h.font(17,True))
    def bars():
        if block[0]:return
        code.set('#'+bytes(f.get() for f in channels).hex().upper())
    for name,value in zip(('Vermelho','Verde','Azul'),ui.rgb(field.get())):
        channels.append(h.slider(p,name,value,0,255,'',bars))
    def update(*_):
        try:color=parse(code.get())
        except ValueError as ex:
            set_text(warning,str(ex),WARM);return
        block[0]=True
        try:
            for n,v in zip(channels,ui.rgb(color)):n.set(v)
        finally:block[0]=False
        paint(color);set_text(warning,'Edite o código ou mova os controles RGB.',SOFT)
    code.trace_add('write',update)
    h.title(p,'Recentes e sugestões')
    presets=['#FFFFFF','#000000','#FF334A','#FF9454','#FFE378','#28E6A8','#1BB9FC','#6455F7','#B178FF','#FF62B8']
    choices=list(dict.fromkeys([*getattr(h,'recent_colors',()),*presets]))[:10]
    for part,color in zip(h.split(p,(1,)*len(choices),gap=5),choices):
        btn=h.btn(part,'',lambda color=color:code.set(color),compact=True)
        btn.configure(bg=color,activebackground=ui.lerp(color,'#ffffff',.24))
    def finish(*_):
        try:color=parse(code.get())
        except ValueError as ex:return set_text(warning,str(ex),WARM)
        h.recent_colors=tuple(dict.fromkeys([color,*getattr(h,'recent_colors',())]))[:6]
        field.set(color.lower())
        dlg.destroy()
    def advanced():
        try:source=parse(code.get())
        except ValueError:source=field.get()
        c=colorchooser.askcolor(source,parent=dlg,title='Mais cores')[1]
        if c:code.set(c.upper())
    h.btn(p,'Mais cores do Windows…',advanced,compact=True)
    h.line(p)
    h.buttons(p,('Cancelar',dlg.destroy),('Usar esta cor',finish,True))
    dlg.bind('<Escape>',lambda e:dlg.destroy());dlg.bind('<Return>',finish)
    dlg.update_idletasks()
    w=dlg.winfo_reqwidth();t=dlg.winfo_reqheight()
    x=h.top.winfo_rootx()+(h.top.winfo_width()-w)//2;y=h.top.winfo_rooty()+(h.top.winfo_height()-t)//2
    dlg.geometry(f'{w}x{t}{x:+d}{y:+d}');dlg.deiconify()
    swatch.bind('<Configure>',update)
    update();dlg.grab_set();code.widget.focus_set();code.widget.selection_range(0,'end')
    dlg.fields=code,channels,finish
