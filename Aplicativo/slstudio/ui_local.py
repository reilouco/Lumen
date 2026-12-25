"""Adaptadores de apresentação do Lumen para Tk. Não modificam o Tk global."""
from __future__ import annotations
import tkinter as _tk
from tkinter import ttk as _ttk,filedialog as _files,messagebox as _alerts,colorchooser as _colors
from .idioma import tr,verbatim

def __getattr__(name):return getattr(_tk,name)

class _Caption:
    def title(self,string=None):
        if string is not None:self._original_caption=string
        return super().title(tr(string))
    def relabel(self):
        if hasattr(self,'_original_caption'):self.title(self._original_caption)
class Tk(_Caption,_tk.Tk):pass
class Toplevel(_Caption,_tk.Toplevel):pass

class _Text:
    def __init__(self,*args,**kw):
        if 'text' in kw:
            self._source=kw['text']
            kw['text']=tr(self._source)
        super().__init__(*args,**kw)
    def configure(self,cnf=None,**kw):
        if 'text' in kw:
            self._source=kw['text']
            kw['text']=tr(self._source)
        return super().configure(cnf,**kw)
    config=configure
    def relabel(self):
        if hasattr(self,'_source'):self.configure(text=self._source)
class Label(_Text,_tk.Label):pass
class Button(_Text,_tk.Button):pass
class Checkbutton(_Text,_tk.Checkbutton):pass
class Canvas(_tk.Canvas):
    def __init__(self,*args,keep_captions=False,**kw):
        self._texts={} if keep_captions else None
        super().__init__(*args,**kw)
    def create_text(self,*a,**kw):
        source=kw.get('text')
        if source is not None:kw['text']=tr(source)
        item=super().create_text(*a,**kw)
        if self._texts is not None:self._texts[item]=source
        return item
    def delete(self,*items):
        if self._texts:
            for tag in items:
                for item in self.find_withtag(tag):self._texts.pop(item,None)
        return super().delete(*items)
    def itemconfigure(self,tagOrId,cnf=None,**kw):
        if 'text' in kw:
            if self._texts:
                for item in self.find_withtag(tagOrId):
                    if item in self._texts:self._texts[item]=kw['text']
            kw['text']=tr(kw['text'])
        return super().itemconfigure(tagOrId,cnf,**kw)
    itemconfig=itemconfigure
    def relabel(self):
        if self._texts:
            for item,source in self._texts.items():
                super().itemconfigure(item,text=tr(source))
        if hasattr(self,'redraw'):self.redraw()
class Listbox(_tk.Listbox):
    def insert(self,index,*values):return super().insert(index,*(tr(v) for v in values))
class Text(_tk.Text):
    def insert(self,index,chars,*args):return super().insert(index,tr(chars),*args)

class Combobox(_ttk.Combobox):
    """Tradução por índice. O valor lógico continua vindo da lista original."""
    def _values(self,rows):
        self._options_raw=tuple(rows)
        labels=[];seen=set()
        for i,k in enumerate(self._options_raw):
            s=tr(k)
            if s in seen:s=f'{s}  ·  {i+1}'
            seen.add(s);labels.append(s)
        return labels
    def __init__(self,*args,**kw):
        if 'values' in kw:kw['values']=self._values(kw['values'])
        super().__init__(*args,**kw)
    def configure(self,cnf=None,**kw):
        if 'values' in kw:kw['values']=self._values(kw['values'])
        return super().configure(cnf,**kw)
    config=configure
    def original(self):
        i=self.current()
        rows=getattr(self,'_options_raw',())
        return str(rows[i]) if 0<=i<len(rows) else self.get()
    def choose(self,text):
        for i,k in enumerate(getattr(self,'_options_raw',())):
            if k==text:
                self.current(i)
                return
        self.set(tr(text))
    def relabel(self):
        if not hasattr(self,'_options_raw'):return
        idx=self.current()
        self.configure(values=self._options_raw)
        if idx>=0:self.current(idx)

class _Ttk:
    Combobox=Combobox
    def __getattr__(self,key):return getattr(_ttk,key)
ttk=_Ttk()

class _Dialogs:
    def __init__(self,source):self.source=source
    def __getattr__(self,key):
        def show(*args,**options):
            if self.source is _alerts:args=tuple(tr(t) if isinstance(t,str) else tr(str(t)) for t in args)
            for k in ('title','message','detail'):
                if k in options:options[k]=tr(options[k])
            if 'filetypes' in options:options['filetypes']=[(tr(t),*rest) for t,*rest in options['filetypes']]
            return getattr(self.source,key)(*args,**options)
        return show
filedialog=_Dialogs(_files)
messagebox=_Dialogs(_alerts)
colorchooser=_Dialogs(_colors)

def refresh(root):
    """Atualiza controles persistentes e preserva as seleções locais."""
    pending=[root]
    while pending:
        widget=pending.pop()
        try:
            if hasattr(widget,'relabel'):widget.relabel()
            pending.extend(widget.winfo_children())
        except _tk.TclError:continue
