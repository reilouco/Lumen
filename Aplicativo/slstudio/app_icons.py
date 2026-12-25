"""Miniaturas locais dos executáveis. Não inicia jogos nem modifica as regras."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from collections import defaultdict
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import threading
import winreg

from PIL import Image, ImageChops, ImageDraw, ImageFont
from . import arquivo, win_events as win

SIZE=32
PIXELS=4*SIZE*SIZE
CACHE='icones-aplicativos.cache'
MAGIC=b'Lumen.AppIcons.1\n'
# Até 300 regras do LCD/gabinete mais 300 do teclado. Um único arquivo.
MAX_ICONS=600
LIMIT=len(MAGIC)+32+MAX_ICONS*(32+PIXELS)
_lock=threading.Lock()

_user=C.WinDLL('user32.dll',winmode=0x800)
_shell=C.WinDLL('shell32.dll',winmode=0x800)
_gdi=C.WinDLL('gdi32.dll',winmode=0x800)
_handle=W.HANDLE
_int=C.c_int
_ptr=C.c_void_p
_fn=win.fn
_drive=_fn(win.KER,'GetDriveTypeW',W.UINT,W.LPCWSTR)
_extract=_fn(_shell,'ExtractIconExW',W.UINT,W.LPCWSTR,_int,C.POINTER(_handle),C.POINTER(_handle),W.UINT)
_destroy=_fn(_user,'DestroyIcon',W.BOOL,_handle)
_copy=_fn(_user,'CopyIcon',_handle,_handle)
_class_icon=_fn(_user,'GetClassLongPtrW' if C.sizeof(_ptr)==8 else 'GetClassLongW',_ptr,W.HWND,_int)
_get_icon=_fn(_user,'SendMessageTimeoutW',C.c_ssize_t,W.HWND,W.UINT,W.WPARAM,W.LPARAM,
              W.UINT,W.UINT,C.POINTER(C.c_size_t))
_create=_fn(_gdi,'CreateCompatibleDC',_handle,_handle)
_section=_fn(_gdi,'CreateDIBSection',_handle,_handle,_ptr,W.UINT,C.POINTER(_ptr),_handle,W.DWORD)
_select=_fn(_gdi,'SelectObject',_handle,_handle,_handle)
_draw=_fn(_user,'DrawIconEx',W.BOOL,_handle,_int,_int,_handle,_int,_int,W.UINT,_handle,W.UINT)
_flush=_fn(_gdi,'GdiFlush',W.BOOL)
_free_bitmap=_fn(_gdi,'DeleteObject',W.BOOL,_handle)
_free_dc=_fn(_gdi,'DeleteDC',W.BOOL,_handle)

def _rgba(icon):
    """Desenha sobre dois fundos para preservar transparência e máscaras antigas."""
    dc=_create(None)
    if not dc:return None
    bits=_ptr()
    bmp=previous=None
    try:
        # BITMAPINFOHEADER de 32 bits com linhas de cima para baixo.
        header=(W.DWORD*11)(40,SIZE,(-SIZE)&0xffffffff,0x00200001)
        bmp=_section(dc,header,0,C.byref(bits),None,0)
        if not bmp or not bits.value:return None
        previous=_select(dc,bmp)
        if not previous or previous==_ptr(-1).value:return None
        planes=[]
        for background in (0,255):
            C.memset(bits,background,PIXELS)
            if not _draw(dc,0,0,icon,SIZE,SIZE,0,None,3) or not _flush():return None
            planes.append(Image.frombytes('RGB',(SIZE,SIZE),C.string_at(bits,PIXELS),'raw','BGRX'))
        dark,light=planes
        alpha=ImageChops.invert(ImageChops.subtract(light.getchannel('G'),dark.getchannel('G')))
        if not alpha.getbbox():return None
        return Image.merge('RGBa',dark.split()+(alpha,)).convert('RGBA').tobytes()
    finally:
        if previous and previous!=_ptr(-1).value:_select(dc,previous)
        if bmp:_free_bitmap(bmp)
        _free_dc(dc)

def local_path(file,key):
    """Não procurar em rede, no PATH, nem aceitar um arquivo de outro programa."""
    path=Path(file)
    if (not path.is_absolute() or len(path.drive)!=2 or path.name.casefold()!=key
            or not key.endswith('.exe') or '..' in path.parts or ':' in key):return None
    if _drive(path.anchor) not in (2,3,6):return None
    return path

def file_icon(file,key):
    path=local_path(file,key)
    if not path or not path.is_file():return None
    large=_handle()
    small=_handle()
    try:
        count=_extract(str(path),0,C.byref(large),C.byref(small),1)
        if count in (0,0xffffffff):return None
        for icon in (large.value,small.value):
            if icon:
                rgba=_rgba(icon)
                if rgba:return rgba
    finally:
        if large:_destroy(large)
        if small and small.value!=large.value:_destroy(small)
    return None

def window_icon(windows):
    """Para aplicações sem ícone no arquivo, consultar a janela do mesmo processo."""
    for pid,hwnd in windows[:2]:
        owner=W.DWORD()
        if not win.game_fps.owner(hwnd,C.byref(owner)) or owner.value!=pid:continue
        # WM_GETICON, ICON_BIG. Uma janela travada não deve atrasar as demais.
        result=C.c_size_t()
        ok=_get_icon(hwnd,0x7f,1,96,0x22,40,C.byref(result))
        shared=(result.value if ok else 0) or _class_icon(hwnd,-14) or _class_icon(hwnd,-34)
        if not shared or not win.game_fps.owner(hwnd,C.byref(owner)) or owner.value!=pid:continue
        private=_copy(shared)
        if not private:continue
        try:
            data=_rgba(private)
            if data:return data
        finally:_destroy(private)
    return None

def _process_path(pid):
    process=win.opening(0x1000,False,pid)
    if not process:return None
    try:
        size=W.DWORD(32768)
        path=C.create_unicode_buffer(size.value)
        if win.query(process,0,path,C.byref(size)):return path.value
    finally:
        win.close(process)
    return None

def _installed(key):
    # Regras das versões anteriores guardam apenas o nome do arquivo.
    if not key.endswith('.exe') or any(ch in key for ch in '\\/:'):return
    entry=r'Software\Microsoft\Windows\CurrentVersion\App Paths'+'\\'+key
    for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root,entry) as reg:
                text,kind=winreg.QueryValueEx(reg,None)
                if kind in (winreg.REG_SZ,winreg.REG_EXPAND_SZ):
                    yield os.path.expandvars(text.strip().strip('"'))
        except OSError:pass
    if key in ('league of legends.exe','leagueclient.exe','leagueclientux.exe'):
        # A Riot publica a pasta de cada instalação local. A partida fica em Game.
        try:
            data=json.loads(arquivo.read(Path(os.environ['ProgramData'])/'Riot Games/RiotClientInstalls.json',512*1024))
            for base in data.get('associated_client',{}):
                if isinstance(base,str) and Path(base).name.casefold()=='league of legends':
                    yield Path(base)/('Game' if key=='league of legends.exe' else '')/key
        except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    windows=Path(os.environ['SystemRoot'])
    yield windows/'System32'/key
    yield windows/key

def resolve(key,pids=(),path=None,*,installed=False):
    """Tenta cada origem local distinta no máximo uma vez."""
    def candidates():
        if path:yield path
        for pid in pids:yield _process_path(pid)
        if installed:yield from _installed(key)
    seen=set()
    for file in candidates():
        if not file or file in seen:continue
        seen.add(file)
        try:
            data=file_icon(file,key)
            if data:return data
        except (ValueError,OSError,OverflowError):pass
    return None

def _tag(key):
    return hashlib.sha256(key.encode('utf-8')).digest()

def read_cache(root,names):
    """Só contém chaves opacas e pixels RGBA fixos, sem caminhos ou títulos."""
    try:blob=arquivo.read(root/CACHE,LIMIT)
    except (OSError,ValueError):return {}
    payload=blob[len(MAGIC)+32:]
    if (not blob.startswith(MAGIC) or len(payload)%(32+PIXELS) or
            blob[len(MAGIC):len(MAGIC)+32]!=hashlib.sha256(payload).digest()):return {}
    known={_tag(k):k for k in names}
    rows={}
    for i in range(0,len(payload),32+PIXELS):
        key=known.get(payload[i:i+32])
        if key:rows[key]=payload[i+32:i+32+PIXELS]
    return rows

def write_cache(root,items,stop):
    if len(items)>MAX_ICONS or any(len(v)!=PIXELS for v in items.values()):return
    parts=b''.join(_tag(k)+items[k] for k in sorted(items))
    blob=MAGIC+hashlib.sha256(parts).digest()+parts
    try:
        with _lock:
            if stop.is_set():return
            path=root/CACHE
            if not path.exists() and not parts:return
            if path.exists():
                try:prior=arquivo.read(path,LIMIT)
                except ValueError:prior=b''
                if prior==blob:return
            arquivo.durable(path,blob)
    except (OSError,ValueError):pass

def load(out,stop,targets,root=None,preferred=None,windows=None):
    """Executado fora do Tk. Só as regras efetivamente salvas entram no cache."""
    saved=root is not None
    try:
        icons=read_cache(root,targets) if saved else {}
        for name,data in icons.items():out.put((name,data))
        if stop.is_set():return
        active=defaultdict(list)
        if saved and any(name not in icons for name in targets):
            from .running_apps import _processes
            try:
                for pid,name in _processes().items():
                    if name.casefold() in targets:active[name.casefold()].append(pid)
            except OSError:pass
        for name,pids in targets.items():
            if stop.is_set():return
            selected=preferred and preferred[0]==name
            if name in icons and not selected:continue
            try:
                _,source,rgba=preferred if selected else (name,None,None)
                if not rgba:rgba=resolve(name,pids or active.get(name,()),source,installed=saved)
                if not rgba and windows and not stop.is_set():rgba=window_icon(windows.get(name,()))
                if rgba and rgba!=icons.get(name):
                    icons[name]=rgba
                    out.put((name,rgba))
            except Exception:
                # Acesso negado, saída durante a leitura ou recurso inválido.
                continue
        if saved:write_cache(root,icons,stop)
    finally:
        out.put(None)

@lru_cache(maxsize=1)
def _font():
    try:return ImageFont.truetype(str(Path(os.environ['SystemRoot'])/'Fonts/segoeuib.ttf'),20)
    except OSError:return ImageFont.load_default(size=20)

@lru_cache(maxsize=180)
def fallback(key):
    """Uma inicial colorida identifica aplicativos sem recurso de ícone acessível."""
    colors=('#5c53af','#337f82','#4566ac','#955387','#8e5a36','#367259')
    image=Image.new('RGBA',(SIZE,SIZE))
    d=ImageDraw.Draw(image)
    d.rounded_rectangle((1,1,SIZE-2,SIZE-2),7,fill=colors[_tag(key)[0]%len(colors)])
    label=next((v.upper()[0] for v in key[:-4] if v.isalnum()),'?')
    font=_font()
    left,top,right,bottom=d.textbbox((0,0),label,font=font)
    d.text(((SIZE-right-left)//2,(SIZE-bottom-top)//2),label,font=font,fill='white')
    return image.tobytes()

def image(raw,size):
    return Image.frombytes('RGBA',(SIZE,SIZE),raw).resize((size,size),Image.Resampling.LANCZOS)
