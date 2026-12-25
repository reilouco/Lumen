"""Bandeja, reabertura e opção de logon no Windows. Sem elevação."""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
from queue import SimpleQueue
import subprocess,sys,threading,winreg
from PIL import Image
from slguard.windows import KERNEL,P,D,fn,close_file
from slguard.protocol import require
from .idioma import tr,verbatim

REG=r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME='Lumen'
TITLE='Lumen  •  Artemis e LCD'
OPEN=r'Local\SLStudio.Raise.JMR.v1'
MAIN=Path(__file__).resolve().parents[1]/'Lumen.pyw'
PYTHON=Path(sys.executable).with_name('pythonw.exe').resolve()
EVENT_MODIFY_STATE=2

def command():
    require(PYTHON.is_file() and MAIN.is_file(),'Instalação incompleta.')
    text=subprocess.list2cmdline([str(PYTHON),'-X','utf8','-E','-P','-B',str(MAIN),'--logon'])
    require(len(text)<260,'Mova o programa para um caminho menor para habilitar o logon.')
    return text

def installed():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,REG) as key:return winreg.QueryValueEx(key,NAME)[0]
    except FileNotFoundError:return None

def startup(enable=None):
    text=command()
    old=installed()
    if enable is None:return old==text
    require(type(enable) is bool and old in (None,text),'Já existe outra entrada Lumen. Ela foi preservada.')
    if enable!=(old==text):
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,REG,0,winreg.KEY_SET_VALUE) as key:
            if enable:winreg.SetValueEx(key,NAME,0,winreg.REG_SZ,text)
            else:winreg.DeleteValue(key,NAME)
    require(installed()==(text if enable else None),'O Windows não confirmou a alteração de logon.')
    return enable

def raise_open():
    ev=fn(KERNEL,'OpenEventW',P,D,W.BOOL,W.LPCWSTR)(EVENT_MODIFY_STATE,False,OPEN)
    if not ev:return False
    try:return bool(fn(KERNEL,'SetEvent',W.BOOL,P)(ev))
    finally:close_file(ev)

class Tray:
    """O thread do shell apenas publica intenções. Tk é chamado pelo thread principal."""
    def __init__(self,enabled):
        self.events=SimpleQueue()
        self.shortcuts=()
        self.summary='Voltar ao automático'
        self.enabled=enabled
        self.ready=False
        self.failed=''
        self.handle=None
        self.icon=None
        self.closing=False
        if enabled:
            self.handle=fn(KERNEL,'CreateEventW',P,P,W.BOOL,W.BOOL,W.LPCWSTR)(None,False,False,OPEN)
            self.wait=fn(KERNEL,'WaitForSingleObject',D,P,D)
            self.thread=threading.Thread(target=self._serve,daemon=True,name='SL · bandeja')
            self.thread.start()
    def _serve(self):
        try:
            from pystray import Icon,Menu,MenuItem
            def entry(text,code,default=False):
                def action(icon,item):self.events.put(code)
                return MenuItem(tr(text),action,default=default)
            iconfile=Path(__file__).with_name('Lumen.ico')
            with Image.open(iconfile) as image:img=image.convert('RGBA')
            def choices():
                yield entry('Abrir Lumen','open',True)
                yield entry('Galeria do LCD','library')
                yield entry('Editor de LEDs','leds')
                yield entry('Perfis do Artemis','perfis')
                yield entry('Música e Spotify','musica')
                yield entry('Mascote','luna')
                yield entry('Eventos e regras','eventos')
                yield entry('Configurações','ajustes')
                yield Menu.SEPARATOR
                for i,title in enumerate(self.shortcuts):
                    if title:yield entry(verbatim(str(i+1)+'   '+title[:49].replace('&','&&')),'quick'+str(i))
                yield entry(self.summary,'automatic')
                yield MenuItem(tr('Sequência'),Menu(entry('Anterior','back'),entry('Próxima','forward')))
                yield MenuItem(tr('Brilho da sessão'),Menu(entry('LCD   +','lcd+'),entry('LCD   −','lcd-'),
                                      entry('LEDs   +','led+'),entry('LEDs   −','led-'),entry('Restaurar perfil','normal')))
                yield Menu.SEPARATOR
                yield entry('Iniciar ou pausar iluminação','lights')
                yield entry('Iniciar ou pausar LCD','screen')
                yield MenuItem(tr('Avançado'),Menu(entry('Recuperação e backups','recuperacao'),
                                      entry('Núcleo SL…','nucleo'),entry('Proteção e troca de cabo','protection'),
                                      entry('Parar saídas do Lumen','stop')))
                yield Menu.SEPARATOR
                yield entry('Sair do Lumen','quit')
            self.icon=Icon('Lumen',img,tr(TITLE),Menu(choices))
            def setup(icon):
                try:
                    if self.closing:return icon.stop()
                    icon.visible=True
                    self.ready=bool(icon.visible)
                except Exception:
                    self.failed='O Windows não exibiu o ícone.'
                    icon.stop()
            self.icon.run(setup=setup)
        except Exception:
            self.failed='Bandeja indisponível. O Lumen continuará na barra de tarefas.'
        finally:
            self.ready=False
            if not self.closing:self.events.put('open')
    def update_choices(self,items,summary):
        if self.shortcuts==items and self.summary==summary:return
        self.shortcuts=items;self.summary=summary
        if self.icon and self.ready and not self.closing:
            try:self.icon.update_menu()
            except Exception:pass
    def refresh_language(self):
        if self.icon and self.ready and not self.closing:
            try:
                self.icon.title=tr(TITLE)
                self.icon.update_menu()
            except Exception:pass
    def display_notice(self,notice):
        if not notice or not self.icon or not self.ready or self.closing:return
        # A dica do ícone continua disponível mesmo com o Windows em
        # Não Perturbe. Uma falha do shell não interrompe o painel.
        alert=notice.alert
        try:self.icon.title=(NAME+'  •  '+tr(alert.badge))[:62] if alert else tr(TITLE)
        except Exception:pass
        try:
            if not alert:self.icon.remove_notification()
            elif notice.announce:self.icon.notify(tr(alert.advice)[:249],(NAME+'  •  '+tr(alert.badge))[:62])
        except Exception:pass
    def poll(self):
        if self.handle and self.wait(self.handle,0)==0:yield 'open'
        while not self.events.empty():yield self.events.get_nowait()
    def close(self):
        self.closing=True
        if self.handle:close_file(self.handle);self.handle=None
        if self.icon and self.ready:
            try:self.icon.visible=False;self.icon.stop()
            except Exception:pass

