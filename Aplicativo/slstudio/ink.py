"""Caminho opcional do desenho. Sem estado entre quadros nem permissão elevada."""
import ctypes as C
from pathlib import Path
from functools import lru_cache
import threading
from PIL import Image
from . import assets

FILE=Path(__file__).with_name('TintaSL.dll')
DIGEST='6c126275fcdd8c315d2181a20a85c39893331421d69f94491752b0106127d3d7'
N=400*400*4
LOCAL=threading.local()
Bands=C.c_float*32
@lru_cache(maxsize=1)
def entry():
    try:
        if C.sizeof(C.c_void_p)!=8 or FILE.resolve()!=FILE or FILE.is_symlink() or assets.checksum(FILE,1_000_000)!=DIGEST:return
        fn=C.CDLL(str(FILE),winmode=0x800).sl_frame
        fn.argtypes=(C.c_void_p,C.c_size_t,C.c_char_p,C.c_size_t,C.c_int,C.c_double,C.c_double,
                     C.POINTER(C.c_float),C.c_size_t,C.c_uint,C.c_uint)
        fn.restype=C.c_int
        return fn
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError):return None
@lru_cache(maxsize=3)
def background(factory):
    return factory().resize((400,400),Image.Resampling.BOX).tobytes('raw','RGBX')
def packed(p):return p[0]|(p[1]<<8)|(p[2]<<16)
@lru_cache(maxsize=1)
def palette_entry():
    base=entry()
    if base is None:return
    try:
        fn=C.CDLL(str(FILE),winmode=0x800).sl_frame3
        fn.argtypes=(*base.argtypes,C.c_uint)
        fn.restype=C.c_int
        return fn
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError):return None
def draw(kind,texture,t,pulse,levels,a,b,middle=None):
    fn=entry() if middle is None else palette_entry()
    if not fn or len(levels)!=32:return
    base=background(texture)
    if not hasattr(LOCAL,'output'):LOCAL.output=C.create_string_buffer(N)
    block=LOCAL.output
    colors=(packed(a),packed(b)) if middle is None else (packed(a),packed(b),packed(middle))
    if fn(block,C.sizeof(block),base,len(base),kind,t,pulse,Bands(*levels),32,*colors)==1:
        # A imagem fica com sua própria cópia. O próximo quadro pode reutilizar o buffer.
        return Image.frombytes('RGB',(400,400),block,'raw','RGBX')
