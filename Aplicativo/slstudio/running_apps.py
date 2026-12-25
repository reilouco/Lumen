"""Seleção local de programas para uma regra. Uma leitura ao abrir ou atualizar."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass,field
import os
from queue import Empty, SimpleQueue
import threading
import time

from slguard.windows import _Process
from . import app_icons, game_fps as windows, idioma, sinais, vata_cenas
from .shelf import plain
from .widgets import tk, ttk, BG, CARD, ENTRY, EDGE, TEXT, SOFT, GREEN, WARM, ImageTk
from .win_events import fn

WindowCallback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
enumerate_windows=fn(sinais.U,'EnumWindows',W.BOOL,WindowCallback,W.LPARAM)
window_text=fn(sinais.U,'GetWindowTextW',C.c_int,W.HWND,W.LPWSTR,C.c_int)
window_style=fn(sinais.U,'GetWindowLongW',W.LONG,W.HWND,C.c_int)
session_of=fn(sinais.K,'ProcessIdToSessionId',W.BOOL,W.DWORD,C.POINTER(W.DWORD))
SHELL={'WorkerW','Progman','Shell_TrayWnd','Shell_SecondaryTrayWnd'}

@dataclass(frozen=True)
class Program:
    name:str
    titles:tuple[str,...]
    pids:tuple[int,...]=field(default=(),repr=False,compare=False)
    windows:tuple[tuple[int,int],...]=field(default=(),repr=False,compare=False)

    @property
    def key(self):
        return self.name.casefold()

def _processes():
    """Não abre os processos. Descarta a própria instância e outras sessões."""
    current=W.DWORD()
    me=os.getpid()
    if not session_of(me,C.byref(current)):
        raise C.WinError(C.get_last_error())
    handle=sinais.snapshot(2,0)
    if not handle or handle==W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    names={}
    try:
        p=_Process()
        p.size=C.sizeof(p)
        session=W.DWORD()
        ok=sinais.first(handle,C.byref(p))
        while ok:
            if p.pid and p.pid!=me and p.exe.lower().endswith('.exe'):
                if session_of(p.pid,C.byref(session)) and session.value==current.value:
                    names[p.pid]=p.exe
            ok=sinais.more(handle,C.byref(p))
        error=C.get_last_error()
        if error!=18:  # ERROR_NO_MORE_FILES
            raise C.WinError(error)
    finally:
        sinais.close(handle)
    return names

def _windows(processes,icons=None):
    """As janelas minimizadas também contam. Títulos servem só para a escolha."""
    handles=[]
    @WindowCallback
    def append(hwnd,_):
        handles.append(hwnd)
        return True
    if not enumerate_windows(append,0):
        raise C.WinError(C.get_last_error())
    skip={windows.desktop(),windows.shell()}
    pid=W.DWORD()
    kind=C.create_unicode_buffer(128)
    title=C.create_unicode_buffer(384)
    for hwnd in handles:
        if hwnd in skip or not windows.visible(hwnd):continue
        if not windows.owner(hwnd,C.byref(pid)) or pid.value not in processes:continue
        if not windows.classname(hwnd,kind,len(kind)) or kind.value in SHELL:continue
        length=window_text(hwnd,title,len(title))
        if not length:
            # Alguns jogos desenham a própria barra e não têm título do Windows.
            area=W.RECT()
            if (window_style(hwnd,-20)&0x80 or not windows.client(hwnd,C.byref(area))
                    or area.right<120 or area.bottom<80):continue
        # Uma janela pode fechar enquanto se enumera o restante do desktop.
        check=W.DWORD()
        if not windows.owner(hwnd,C.byref(check)) or check.value!=pid.value:continue
        if icons is not None:icons.setdefault(processes[pid.value],[]).append((pid.value,hwnd))
        text=title.value if length else ''
        yield pid.value,' '.join(text.encode('utf-8','replace').decode('utf-8').split())

def inventory():
    names=_processes()
    groups={}
    executables={}
    for pid,name in names.items():
        try:
            key=vata_cenas.exe(name)
            if vata_cenas.exe(key)!=key:continue
        except ValueError:
            continue
        executables[pid]=key
        groups.setdefault(key,(name,[],[]))[2].append(pid)
    icons={}
    for pid,title in _windows(executables,icons):
        titles=groups[executables[pid]][1]
        if title:
            if titles==['']:titles.clear()
            if title not in titles:titles.append(title)
        elif not titles:titles.append('')
    programs=[Program(name,tuple(titles),tuple(pids),tuple(icons.get(key,())))
              for key,(name,titles,pids) in groups.items()]
    return tuple(sorted(programs,key=lambda x:(not x.titles,plain(x.name))))

def results(programs,query,background):
    """Uma entrada por executável. Mostra o título correspondente, mesmo com várias janelas."""
    words=plain(query).split()
    for app in programs:
        if not (app.titles or background):continue
        name=plain(app.name)
        missing=[word for word in words if word not in name]
        for title in app.titles or ('',):
            caption=plain(title) if missing else ''
            if all(word in caption for word in missing):
                yield app,title
                break

def _load(outbox):
    # O trabalhador não toca no Tk. Descartar a resposta ao fechar a janela.
    try:outbox.put(inventory())
    except Exception:outbox.put(None)

def _style(parent,hub):
    q=hub.q
    style=ttk.Style(parent)
    theme='Programs.Treeview'
    style.configure(theme,background=BG,fieldbackground=BG,foreground=TEXT,font=hub.font(14),
                    rowheight=q(32),borderwidth=0,bordercolor=EDGE,relief='flat',indent=0)
    style.map(theme,background=[('selected','#285353')],foreground=[('selected','#bcfff0')])
    style.configure(theme+'.Heading',background=ENTRY,foreground=SOFT,font=hub.font(13,True),
                    relief='flat',padding=(q(6),q(5)),borderwidth=0)
    style.map(theme+'.Heading',background=[('active',ENTRY)])
    # Uma lista plana não precisa reservar espaço para a seta de expansão.
    style.layout(theme+'.Item',[('Treeitem.padding',{'sticky':'nswe','children':[
        ('Treeitem.image',{'side':'left','sticky':''}),
        ('Treeitem.focus',{'side':'left','sticky':'nswe','children':[
            ('Treeitem.text',{'side':'left','sticky':'w'})]})]})])
    style.configure(theme+'.Item',padding=(q(6),0,0,0))
    return theme

class IconRows:
    """O trabalhador só entrega pixels. O Tk constrói e retém as imagens da lista."""
    def __init__(self,table,q):
        self.table=table
        self.size=max(14,q(21))
        self.rows={}
        self.photos={}
        self.pixels={}
        self.timer=self.stop=None

    def photo(self,name):
        if name not in self.photos:
            data=self.pixels.get(name) or app_icons.fallback(name)
            self.photos[name]=ImageTk.PhotoImage(app_icons.image(data,self.size),master=self.table)
        return self.photos[name]

    def cancel(self):
        if self.stop is not None:self.stop.set()
        if self.timer is not None:self.table.after_cancel(self.timer)
        self.timer=self.stop=None

    def close(self):
        self.cancel()
        self.photos.clear()
        self.rows.clear()
        self.pixels.clear()

    def request(self,targets,root=None,preferred=None,windows=None):
        self.cancel()
        if not targets and root is None:return
        self.stop=threading.Event()
        self.out=SimpleQueue()
        self.limit=time.monotonic()+10
        try:
            threading.Thread(target=app_icons.load,args=(self.out,self.stop,targets,root,preferred,windows),
                             daemon=True,name='Lumen · ícones').start()
        except RuntimeError:
            self.cancel()
            return
        self.timer=self.table.after(16,self.receive)

    def receive(self):
        self.timer=None
        for _ in range(20):
            try:result=self.out.get_nowait()
            except Empty:break
            if result is None:
                self.stop=None
                return
            name,raw=result
            self.pixels[name]=raw
            self.photos.pop(name,None)
            row=self.rows.get(name)
            if row is not None:self.table.item(row,image=self.photo(name))
        if time.monotonic()>=self.limit:self.cancel()
        else:self.timer=self.table.after(32,self.receive)

class SavedPrograms(ttk.Treeview):
    def __init__(self,hub,parent,names,on_select,preferred=None):
        row=hub.row(parent,bottom=6)
        super().__init__(row,show='tree',selectmode='browse',height=6,style=_style(row,hub))
        self.column('#0',width=1,minwidth=1,stretch=True)
        scroll=ttk.Scrollbar(row,orient='vertical',command=self.yview)
        scroll.pack(side='right',fill='y')
        self.configure(yscrollcommand=scroll.set)
        self.pack(fill='x',expand=True)
        self.icons=icons=IconRows(self,hub.q)
        for name in names:
            icons.rows[name]=self.insert('','end',text='  '+name,image=icons.photo(name))
        def choose(_):
            rows=self.selection()
            if rows:on_select(self.item(rows[0],'text').lstrip())
        self.bind('<<TreeviewSelect>>',choose)
        icons.request(dict.fromkeys(names,()),hub.c.root,preferred)
        hub.disposers.append(icons.close)

    def show_key(self,name):
        row=self.icons.rows.get(name)
        if row is None:
            self.selection_remove(*self.selection())
            self.focus('')
        elif self.selection()!=(row,):
            self.selection_set(row)
            self.focus(row)
            self.see(row)

    def size(self):return len(self.icons.rows)

class ProgramPicker(tk.Toplevel):
    def __init__(self,hub,field,picked=None):
        super().__init__(hub.top)
        self.withdraw()
        self.field=field
        self.picked=picked
        self.included_background=False
        self.programs=()
        self.displayed={}
        self.pending=None
        self.timer=None
        self.preferred=field.get().strip().casefold()
        self.title('Programas em execução')
        self.configure(bg=CARD)
        self.transient(hub.top)
        if not hub.s.enabled:self.attributes('-alpha',0)
        q=hub.q
        w,h=q(690),q(493)
        self.minsize(q(480),q(362))
        x=hub.top.winfo_rootx()+(hub.top.winfo_width()-w)//2
        y=hub.top.winfo_rooty()+max(q(12),(hub.top.winfo_height()-h)//2)
        # O prefixo + também permite coordenadas negativas de outro monitor.
        self.geometry(f'{w}x{h}+{x}+{y}')
        page=hub.frame(self,pad=17)
        page.pack(expand=True,fill='both')
        row=hub.row(page,bottom=3)
        self.refresh_button=hub.btn(row,'Atualizar',self.refresh,side='right',compact=True,pady=0)
        hub.label(row,'Escolher programa',19,TEXT,True)
        self.query=hub.entry(page,'Buscar por janela ou executável')
        self.background=hub.check(page,'Incluir processos em segundo plano',False,self.populate)
        footer=hub.row(page,top=6)
        footer.pack_configure(side='bottom')
        self.use=hub.btn(footer,'Selecionar',self.accept,True,side='right',pady=0)
        hub.btn(footer,'Cancelar',self.destroy,side='right',pady=0)
        self.status=hub.label(footer,'',13,SOFT,wrap=390,top=6,bottom=0)
        hint=hub.hint(page,'Se o jogo tiver um inicializador, escolha a janela da partida.',640,top=7,bottom=2)
        hint.pack_configure(side='bottom')
        frame=hub.frame(page)
        frame.pack(fill='both',expand=True,pady=(q(4),0))
        self.table=t=ttk.Treeview(frame,show='tree headings',selectmode='browse',
                                  columns=('exe','caption'),style=_style(frame,hub))
        self.icons=IconRows(t,q)
        t.column('#0',width=q(32),minwidth=q(32),stretch=False)
        for tag,title,width in (('exe','Executável',245),('caption','Janela',353)):
            t.heading(tag,text=idioma.tr(title),anchor='w')
            t.column(tag,width=q(width),minwidth=q(100),anchor='w')
        t.tag_configure('background',foreground=SOFT)
        scroll=ttk.Scrollbar(frame,orient='vertical',command=t.yview)
        scroll.pack(side='right',fill='y')
        t.configure(yscrollcommand=scroll.set)
        t.pack(fill='both',expand=True)
        self.tracer=self.query.trace_add('write',lambda *_:self.populate())
        t.bind('<<TreeviewSelect>>',self.selection)
        t.bind('<Double-Button-1>',self.double)
        self.query.widget.bind('<Down>',self.down)
        for widget in (self.query.widget,t):
            widget.bind('<Return>',self.accept)
            widget.bind('<KP_Enter>',self.accept)
        self.bind('<Escape>',lambda _:self.destroy())
        self.bind('<F5>',self.refresh)
        self.bind('<Control-f>',lambda _:self.query.widget.focus_set())
        self.deiconify()
        self.grab_set()
        self.query.widget.focus_set()
        self.refresh()

    def refresh(self,event=None):
        if self.pending is not None:return
        self.refresh_button.configure(state='disabled')
        self.use.configure(state='disabled')
        self.status.configure(text='Lendo programas…',fg=SOFT)
        self.pending=SimpleQueue()
        self.limit=time.monotonic()+5.
        try:
            threading.Thread(target=_load,args=(self.pending,),daemon=True,name='Lumen · aplicativos').start()
        except RuntimeError:
            self.pending.put(None)
        self.timer=self.after(30,self.receive)

    def receive(self):
        self.timer=None
        try:items=self.pending.get_nowait()
        except Empty:
            if time.monotonic()<self.limit:
                self.timer=self.after(40,self.receive)
                return
            items=None
        self.pending=None
        self.refresh_button.configure(state='normal')
        self.programs=items
        self.icons.close()
        self.included_background=False
        self.populate()
        if items and not self.included_background:self.request_icons()

    def request_icons(self):
        items=[app for app in self.programs if (app.titles or self.included_background)
               and app.key not in self.icons.pixels]
        self.icons.request({app.key:app.pids for app in items},
                           windows={app.key:app.windows for app in items if app.windows})

    def populate(self):
        if self.pending is not None:return
        t=self.table
        t.delete(*t.get_children())
        self.displayed.clear()
        self.icons.rows.clear()
        if self.programs is not None:
            if self.background.get() and not self.included_background:
                self.included_background=True
                self.request_icons()
            for app,title in results(self.programs,self.query.get(),self.background.get()):
                tags=() if app.titles else ('background',)
                caption=title or idioma.tr('Sem título' if app.titles else 'Segundo plano')
                row=t.insert('','end',values=(app.name,caption),tags=tags,image=self.icons.photo(app.key))
                self.displayed[row]=app.key
                self.icons.rows[app.key]=row
                if app.key==self.preferred:
                    t.selection_set(row);t.focus(row);t.see(row)
            if self.query.get().strip() and not t.selection() and len(self.displayed)==1:
                row=next(iter(self.displayed))
                t.selection_set(row);t.focus(row)
        self.selection()

    def selection(self,event=None):
        selected=self.table.selection()
        name=self.displayed.get(selected[0]) if selected else None
        enabled=bool(name and self.pending is None)
        self.use.configure(state='normal' if enabled else 'disabled')
        if self.pending is not None:return
        if name:
            self.preferred=name
            self.status.configure(text=idioma.verbatim(name),fg=GREEN)
        elif self.programs is None:
            self.status.configure(text='Falha na leitura. Clique em Atualizar.',fg=WARM)
        elif not self.displayed:
            self.status.configure(text='Nenhum resultado. Tente incluir processos em segundo plano.' if not self.background.get()
                                  else 'Nenhum programa encontrado.',fg=SOFT)
        else:
            self.status.configure(text=idioma.join('Programas', '  ·  ',str(len(self.displayed))),fg=SOFT)

    def down(self,event):
        if self.displayed and self.pending is None:
            t=self.table
            row=(t.selection() or t.get_children())[0]
            t.selection_set(row);t.focus(row);t.see(row);t.focus_set()
        return 'break'

    def double(self,event):
        row=self.table.identify_row(event.y)
        if row and self.table.identify_region(event.x,event.y) in ('tree','cell'):
            self.table.selection_set(row)
            return self.accept()

    def accept(self,event=None):
        selected=self.table.selection()
        if self.pending is None and selected and selected[0] in self.displayed:
            name=self.displayed[selected[0]]
            if self.picked:self.picked(name,None,self.icons.pixels.get(name))
            else:self.field.set(name)
            self.destroy()
        return 'break'

    def destroy(self):
        if self.timer is not None:self.after_cancel(self.timer)
        if self.tracer:self.query.trace_remove('write',self.tracer)
        self.icons.close()
        self.tracer=self.field=self.picked=None
        self.programs=()
        self.pending=self.timer=None
        self.displayed.clear()
        super().destroy()
