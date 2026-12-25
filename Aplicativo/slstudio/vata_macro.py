"""Macros do Lumen. Somente atalhos cadastrados e sequências revisadas localmente.

A área de gravação é um widget com foco (pages_teclas_macros). Nenhuma captura
global. Os arquivos portáteis podem transportar a edição, nunca a permissão.
"""
from __future__ import annotations
from pathlib import Path
from collections import deque
import ctypes as C
from ctypes import wintypes as W
import json,os,threading,time
from . import arquivo as ar,win_events as win
from .vata_cenas import valid,label
from .vata_mapa import BY_ID

VK={k:ord(k) for k in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'}
VK.update({'F'+str(i):0x6f+i for i in range(1,25)})
VK.update({'N'+str(i):0x60+i for i in range(10)})
VK.update({'Esc':27,'Tab':9,'Enter':13,'NEnter':13,'Backspace':8,'Space':32,'Caps':20,
    'LCtrl':162,'RCtrl':163,'LAlt':164,'RAlt':165,'LShift':160,'RShift':161,
    'LWin':91,'RWin':92,'App':93,'Left':37,'Up':38,'Right':39,'Down':40,
    'Home':36,'End':35,'PgUp':33,'PgDn':34,'Ins':45,'Del':46,'PrtSc':44,
    'Scroll':145,'Pause':19,'Num':144,'N/':111,'N*':106,'N-':109,'N+':107,'N.':110,
    '~':192,'-':189,'=':187,'[':219,']':221,'\\':220,';':186,"'":222,',':188,'.':190,'/':191,
    'Mudo':173,'Volume −':174,'Volume +':175,'Próxima':176,'Anterior':177,'Parar':178,
    'Reproduzir ou pausar':179,'Página inicial':172,'Favoritos':171,'E-mail':180,'Calculadora':183})
EXTENDED={'Ins','Del','End','Home','PgUp','PgDn','N/','Num','Up','Down','Left','Right',
          'NEnter','RCtrl','RAlt','LWin','RWin','App','PrtSc'}|{k for k in VK if 166<=VK[k]<=183}
MOUSE={'Esquerdo':(2,4,0),'Direito':(8,16,0),'Meio':(32,64,0),'Voltar':(128,256,1),'Avançar':(128,256,2)}
MODES={'count':'Número de vezes','hold':'Enquanto pressionado','toggle':'Até repetir o atalho','any':'Até outra tecla'}
KINDS={'down':'Pressionar tecla','up':'Soltar tecla','md':'Pressionar botão','mu':'Soltar botão',
       'pause':'Aguardar (ms)','wheel':'Rolar (passos)','move':'Mover mouse (X, Y)'}
# F13 a F24 podem ser enviados por uma tecla remapeada. F12 é reservado pelo Windows.
HOT={f'F{i}':(0,VK[f'F{i}']) for i in range(13,25)}
for prefix,flags in [('Ctrl+Shift+',6),('Ctrl+Alt+',3),('Alt+Shift+',5)]:
    for k in [*(f'F{i}' for i in range(1,12)),*'0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ']:
        if flags==3 and k in win.KEYS:continue
        HOT[prefix+k]=(flags,VK[k])
def new():return dict(group='Minhas macros',mode='count',count=1,interval=100,steps=[])
def check_step(row):
    valid(type(row) is list and 2<=len(row)<=3 and type(row[0]) is str and row[0] in KINDS,'Ação inválida.')
    op,arg=row[:2]
    valid(len(row)==(3 if op=='move' else 2))
    if op in ('down','up'):valid(type(arg) is str and arg in VK,'Escolha uma tecla.')
    elif op in ('md','mu'):valid(type(arg) is str and arg in MOUSE,'Escolha um botão.')
    elif op=='move':valid(all(type(i) is int and -4096<=i<=4096 for i in row[1:]),'Use deslocamentos entre −4096 e 4096.')
    elif op=='pause':valid(type(arg) is int and 1<=arg<=60000,'O intervalo deve ter de 1 a 60.000 ms.')
    else:valid(type(arg) is int and 1<=abs(arg)<=100,'Indique de 1 a 100 passos, positivos ou negativos.')
def check(obj,hot=''):
    valid(type(obj) is dict and obj.keys()==new().keys())
    label(obj['group'])
    valid(type(obj['mode']) is str and obj['mode'] in MODES)
    valid(type(obj['count']) is int and 1<=obj['count']<=100,'Use de 1 a 100 repetições.')
    valid(type(obj['interval']) is int and 20<=obj['interval']<=10000,'Use de 20 a 10.000 ms entre ciclos.')
    steps=obj['steps'];valid(type(steps) is list and 1<=len(steps)<=512,'Use de 1 a 512 ações.')
    held=set();timing=0;real=False
    for row in steps:
        check_step(row);op,arg=row[:2]
        if op=='pause':timing+=arg;continue
        real=True
        if op in ('wheel','move'):continue
        if op in ('down','up') and hot:valid(VK[arg]!=HOT[hot][1],'A macro não pode enviar a própria tecla de disparo.')
        if op in ('down','md'):
            valid(arg not in held,'A ação repete um pressionamento sem soltar '+arg+'.')
            held.add(arg)
        else:
            valid(arg in held,'Falta pressionar '+arg+' antes de soltar.')
            held.remove(arg)
    valid(real,'Inclua uma tecla ou ação de mouse.')
    valid(not held,'Solte todas as teclas e botões antes de salvar.')
    valid(timing<=120000,'Cada ciclo pode durar até dois minutos.')
    if obj['mode']=='count':valid((timing+obj['interval'])*obj['count']<=600000,'Limite a execução total a dez minutos.')
    return obj
def validate(cfg):
    macros,actions,layers=(cfg[k] for k in ('macros','actions','layers'))
    valid(type(macros) is dict and len(macros)<=100 and type(actions) is dict and type(layers) is dict)
    total=0
    for name,obj in macros.items():
        label(name);check(obj);total+=len(obj['steps'])
    valid(total<=12000,'O espaço de edição comporta até 12.000 ações.')
    for scope,rows in actions.items():
        valid((scope=='' or scope in cfg['scenes']) and type(rows) is dict and len(rows)<=60)
        for key,name in rows.items():
            valid(key in HOT and type(name) is str and name in macros,'Atalho sem macro.')
            check(macros[name],key)
    # Conjuntos guardados para uso explícito na página Funções. A troca de cena
    # nunca grava a matriz do teclado por conta própria.
    if layers:
        from . import vata_memoria as mem
        for scope,pages in layers.items():
            valid(scope in cfg['scenes'] and type(pages) is dict)
            for layer,entries in pages.items():
                valid(layer in mem.LAYERS and type(entries) is dict)
                for k,v in entries.items():
                    valid(k in BY_ID and k not in (mem.RESERVED if layer=='fn' else mem.FIXED) and type(v) is int
                          and 0<=v<=0xffffffff and mem.allowed(v,layer,k))
def digest(cfg):
    fields={k:cfg[k] for k in ('macros','actions','apps','bindings','full','music','normal')}
    return ar.sha(json.dumps(fields,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8'))

class KeyInput(C.Structure):
    _fields_=[('vk',W.WORD),('scan',W.WORD),('flags',W.DWORD),('time',W.DWORD),('extra',C.c_size_t)]
class MouseInput(C.Structure):
    _fields_=[('x',W.LONG),('y',W.LONG),('data',W.DWORD),('flags',W.DWORD),('time',W.DWORD),('extra',C.c_size_t)]
class Union(C.Union):
    _fields_=[('key',KeyInput),('mouse',MouseInput)]
class Input(C.Structure):
    _anonymous_=('event',)
    _fields_=[('type',W.DWORD),('event',Union)]
send_input=win.fn(win.USER,'SendInput',W.UINT,W.UINT,C.POINTER(Input),C.c_int)
keyboard_state=win.fn(win.USER,'GetAsyncKeyState',C.c_short,C.c_int)
map_key=win.fn(win.USER,'MapVirtualKeyW',W.UINT,W.UINT,W.UINT)
def down(vk):return bool(keyboard_state(vk)&0x8000)
def packet(row):
    op,arg=row[:2];item=Input()
    if op in ('down','up'):
        item.type=1
        flags=int(arg in EXTENDED)|(2 if op=='up' else 0)
        code=VK[arg];item.key=KeyInput(code,map_key(code,0),flags,0,0)
    elif op=='move':item.mouse=MouseInput(arg,row[2],0,1,0,0)
    elif op=='wheel':item.mouse=MouseInput(0,0,(arg*120)&0xffffffff,0x800,0,0)
    elif op in ('md','mu'):
        press,lift,value=MOUSE[arg];item.mouse=MouseInput(0,0,value,lift if op=='mu' else press,0,0)
    else:raise ValueError('Evento desconhecido.')
    return item
def emit(row):
    item=packet(row)
    if send_input(1,C.byref(item),C.sizeof(item))!=1:raise OSError('O Windows recusou uma ação. Confira o aplicativo de destino.')
def playback(item,stop,target,trigger,output=emit,focused=win.game_fps.foreground,pressed=down,clock=time.monotonic):
    hot,vk=HOT[trigger];mode=item['mode'];started=clock()
    def safe():
        return (not stop.is_set() and target and focused()==target and clock()-started<600
                and (mode!='hold' or pressed(vk)))
    def wait(ms):
        end=clock()+ms*.001
        while safe():
            delta=end-clock()
            if delta<=0:return True
            if stop.wait(min(.02,delta)):return False
        return False
    # Evitar misturar Ctrl/Alt/Shift do atalho com as ações gravadas.
    while safe() and any((hot&flag) and pressed(code) for flag,code in ((1,18),(2,17),(4,16))):
        if clock()-started>1.5:return 'Solte os modificadores do atalho.'
        stop.wait(.01)
    held={};n=0
    try:
        while safe():
            for row in item['steps']:
                if not safe():return 'Execução interrompida.'
                op,arg=row[:2]
                if op=='pause':
                    if not wait(arg):return 'Execução interrompida.'
                    continue
                output(row)
                if op in ('down','md'):held[arg]=['up' if op=='down' else 'mu',arg]
                elif op in ('up','mu'):held.pop(arg,None)
            n+=1
            if mode=='count' and n>=item['count']:return 'Macro concluída.'
            if not wait(item['interval']):break
        return 'Execução interrompida.'
    finally:
        for lift in reversed(held.values()):
            try:output(lift)
            except Exception:pass

class Engine:
    """A fila Win32 recebe só os atalhos explícitos da cena atual."""
    def __init__(self,root):
        self.path=Path(root)/'Teclado'/'Atalhos-locais.json'
        try:self.permission=ar.parse(ar.read(self.path,256)).get('aceito','')
        except Exception:self.permission=''
        self.signature='';self.cfg=None;self.handle=None;self.keys={};self.names={};self.conflicts=[]
        self.thread=None;self.cancel=threading.Event();self.paused=False;self.status=''
        self.messages=deque(maxlen=4);self.bound=None;self.serial=0
    @property
    def armed(self):return self.signature!='' and self.signature==self.permission
    @property
    def running(self):return bool(self.thread and self.thread.is_alive())
    def approve(self,cfg):
        validate(cfg)
        valid(any(cfg['actions'].values()),'Atribua um atalho antes de ativar as macros.')
        self._save(digest(cfg))
    def _save(self,code):
        self.release();ar.durable(self.path,ar.pack({'aceito':code}));self.permission=code
    def disable(self):self._save('')
    def configure(self,cfg):
        if cfg is self.cfg:return
        self.cfg=cfg
        signature=digest(cfg) if cfg and any(cfg['actions'].values()) else ''
        if signature!=self.signature:self.release();self.signature=signature
    def stop(self):
        self.cancel.set()
    def release(self):
        self.stop();self.bound=None;self.messages.clear()
        if self.handle:
            self.handle.activity_stop()
            self.handle.macro_callback=None
            if self.handle.hwnd:
                for ident in self.keys:win.release(self.handle.hwnd,ident)
        self.handle=None;self.keys.clear();self.names.clear();self.conflicts=[]
    def _receive(self,w,l):
        if w not in self.keys:return False
        trigger=self.keys[w]
        if (l>>16)&65535!=HOT[trigger][1] or l&15!=HOT[trigger][0]:return False
        if self.running:self.stop();return True
        self.messages.append((trigger,time.monotonic(),win.game_fps.foreground()))
        return True
    def tick(self,controller,name,active):
        ev=controller.s.events
        if not (active and self.armed and ev and ev.hwnd and not self.paused):
            if self.handle:self.release()
            return False
        bound=(self.signature,name,ev.hwnd)
        if self.bound!=bound:
            self.release();self.bound=bound;self.handle=ev
            ev.macro_callback=self._receive
            scopes=self.cfg['actions']
            self.names={**scopes.get('',{}),**scopes.get(name,{})}
            self.serial=(self.serial+1)%24
            for i,key in enumerate(self.names,0x610+self.serial*64):
                flags,vk=HOT[key]
                if win.hotkey(ev.hwnd,i,0x4000|flags,vk):self.keys[i]=key
                else:self.conflicts.append(key)
        if ev.stop_pulse is not None and not self.running:ev.activity_stop()
        if self.messages:
            trigger,when,hwnd=self.messages.pop();self.messages.clear()
            limit=2. if self.cfg['macros'][self.names[trigger]]['mode']=='any' else .55
            if not hwnd or hwnd!=win.game_fps.foreground() or time.monotonic()-when>limit or self.running:return False
            if win.current()[0] in (0,os.getpid()):return False
            macro_name=self.names[trigger];item=self.cfg['macros'][macro_name]
            stop=self.cancel=threading.Event()
            if item['mode']=='any':
                flags,key=HOT[trigger]
                if down(key) or any(flags&flag and down(vk) for flag,vk in ((1,18),(2,17),(4,16))):
                    self.messages.append((trigger,when,hwnd));return False
                if not ev.activity_stop(stop):
                    self.status='O Windows recusou o modo até outra tecla.';return False
            self.status=macro_name+' · em execução'
            def run():
                try:self.status=playback(item,stop,hwnd,trigger)
                except Exception:self.status='O Windows interrompeu a macro.'
            self.thread=threading.Thread(target=run,daemon=True,name='Lumen · Macro')
            self.thread.start();return True
        return False
    def close(self):
        self.release()
        if self.thread:self.thread.join(.35)
