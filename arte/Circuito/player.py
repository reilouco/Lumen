"""Reprodutor da cena local. WGL em janela própria. Não lê a área de trabalho."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import time,sys,struct

ROOT=Path(__file__).resolve().parent
U=C.WinDLL('user32',use_last_error=True)
G=C.WinDLL('gdi32',use_last_error=True)
GL=C.WinDLL('opengl32',use_last_error=True)
P,I,F,B,S=C.c_void_p,C.c_int,C.c_float,C.c_ubyte,C.c_char_p
def proc(lib,name,result,*args):
    f=getattr(lib,name)
    f.argtypes=args;f.restype=result
    return f
getfn=proc(GL,'wglGetProcAddress',P,S)
def gl(name,result,*args):
    ptr=getfn(name.encode())
    if not ptr or ptr<5:raise OSError('OpenGL indisponível: '+name)
    return C.WINFUNCTYPE(result,*args)(ptr)
def ok(value):
    if not value:raise C.WinError(C.get_last_error())
    return value
try:proc(U,'SetProcessDpiAwarenessContext',I,P)(P(-4))
except Exception:U.SetProcessDPIAware()
def wh():
    return U.GetSystemMetrics(0),U.GetSystemMetrics(1)

class Stage:
    def __init__(self,width,height):
        self.w,self.h=width,height
        self.win=ok(proc(U,'CreateWindowExW',P,I,W.LPCWSTR,W.LPCWSTR,W.DWORD,I,I,I,I,P,P,P,P)(
            0,'STATIC','Circuito · SL Studio',0x80000000,0,0,width,height,None,None,None,None))
        self.dc=ok(proc(U,'GetDC',P,P)(self.win))
        fmt=C.create_string_buffer(40)
        struct.pack_into('<HHIBB',fmt,0,40,1,0x25,0,32)
        px=ok(proc(G,'ChoosePixelFormat',I,P,P)(self.dc,fmt))
        ok(proc(G,'SetPixelFormat',I,P,I,P)(self.dc,px,fmt))
        self.ctx=ok(proc(GL,'wglCreateContext',P,P)(self.dc))
        ok(proc(GL,'wglMakeCurrent',I,P,P)(self.dc,self.ctx))
        print(proc(GL,'glGetString',S,I)(0x1F02).decode()[:42], flush=True)
        self.program=gl('glCreateProgram',I)()
        shader=(ROOT/'city.frag').read_text('utf-8')
        for kind,src in [(0x8B31,'void main(){gl_Position=gl_Vertex;}'),(0x8B30,shader)]:
            obj=gl('glCreateShader',I,I)(kind)
            code=S(('#version 330 compatibility\n'+src).encode())
            gl('glShaderSource',None,I,I,P,P)(obj,1,C.byref(code),None)
            gl('glCompileShader',None,I)(obj)
            self.check(obj,'Shader',0x8B81)
            gl('glAttachShader',None,I,I)(self.program,obj)
            gl('glDeleteShader',None,I)(obj)
        gl('glLinkProgram',None,I)(self.program)
        self.check(self.program,'Program',0x8B82)
        gl('glUseProgram',None,I)(self.program)
        loc=gl('glGetUniformLocation',I,I,S)
        self.t=loc(self.program,b'clockTime')
        gl('glUniform2f',None,I,F,F)(loc(self.program,b'sizePx'),width,height)
        self.uniform=gl('glUniform1f',None,I,F)
        self.swap=proc(G,'SwapBuffers',I,P)
        self.quad=proc(GL,'glRectf',None,F,F,F,F)
        GL.glViewport(0,0,width,height)
        if getfn(b'wglSwapIntervalEXT'):gl('wglSwapIntervalEXT',I,I)(1)
        self.render(0.)
        GL.glFinish()
    @staticmethod
    def check(obj,kind,field):
        val=I()
        gl('glGet'+kind+'iv',None,I,I,P)(obj,field,C.byref(val))
        if not val.value:
            buf=C.create_string_buffer(4096)
            gl('glGet'+kind+'InfoLog',None,I,I,P,P)(obj,4096,None,buf)
            raise RuntimeError(buf.value.decode(errors='replace'))
    def render(self,t):
        self.uniform(self.t,t);self.quad(-1.,-1.,1.,1.)
    def sample(self,t):
        # Só o buffer traseiro gerado pelo próprio shader com a janela invisível.
        from PIL import Image
        self.render(t)
        buf=C.create_string_buffer(self.w*self.h*4)
        proc(GL,'glReadPixels',None,I,I,I,I,I,I,P)(0,0,self.w,self.h,0x1908,0x1401,buf)
        return Image.frombytes('RGBA',(self.w,self.h),buf.raw,'raw','RGBA',0,-1).convert('RGB')
    def play(self,seconds,hook):
        assert 0<seconds<=18
        msg=W.MSG()
        peek=proc(U,'PeekMessageW',I,P,P,I,I,I)
        dispatch=proc(U,'DispatchMessageW',P,P)
        key=proc(U,'GetAsyncKeyState',C.c_short,I)
        front=proc(U,'GetForegroundWindow',P)
        show=proc(U,'ShowWindow',I,P,I)
        position=proc(U,'SetWindowPos',I,P,P,I,I,I,I,I)
        start=time.perf_counter()
        position(self.win,P(-1),0,0,self.w,self.h,0x40)
        proc(U,'SetForegroundWindow',I,P)(self.win)
        self.swap(self.dc)
        n=0
        had_focus=False
        why='janela fechada'
        try:
            hook(start)
            while True:
                dt=time.perf_counter()-start
                if dt>=seconds-.06:
                    why='tempo completo'
                    break
                if key(27)&0x8000:
                    why='Esc'
                    break
                focused=front()==self.win
                if not focused and (had_focus and dt>.6 or dt>3.5):
                    why='perdeu o foco' if had_focus else 'sem foco inicial'
                    break
                had_focus|=focused
                while peek(C.byref(msg),None,0,0,1):
                    if msg.message in (16,18) or msg.message==256 and msg.wParam==27:return
                    dispatch(C.byref(msg))
                self.render(dt)
                self.swap(self.dc);n+=1
                remain=dt+1/60-(time.perf_counter()-start)
                if remain>.0015:time.sleep(remain-.0004)
        finally:
            show(self.win,0)
            print('Cena encerrada',round(time.perf_counter()-start,2),'s',n,'quadros',why,flush=True)
    def close(self):
        GL.wglMakeCurrent(None,None)
        proc(GL,'wglDeleteContext',I,P)(self.ctx)
        proc(U,'ReleaseDC',I,P,P)(self.win,self.dc)
        proc(U,'DestroyWindow',I,P)(self.win)

if __name__=='__main__':
    st=Stage(640,360)
    try:
        from PIL import Image
        sheet=Image.new('RGB',(1280,720))
        for i,t in enumerate((1.6,6.4,10.6,15.7)):
            sheet.paste(st.sample(t),(640*(i%2),360*(i//2)))
        sheet.save(ROOT/'amostras.jpg',quality=94)
    finally:st.close()

