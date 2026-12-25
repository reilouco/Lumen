"""Primeira partida da SL. O assistente abre apenas após o clique em Conexões."""
from __future__ import annotations
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog,messagebox as mb,simpledialog
from slstudio import first_setup as flow,native_link as link,upgrade_cpu

TITLE='Configurar a SL'
CARD=[('Identificação da SL','*.slid')]

def export_card(parent):
    source=None
    try:
        if not upgrade_cpu.version():
            source=filedialog.askopenfilename(parent=parent,title='Escolha o vínculo atual do Núcleo',
                                              filetypes=[('SL aprovada neste Windows','vinculo.json')])
            if not source:return
        file=filedialog.asksaveasfilename(parent=parent,title='Guardar identificação privada da SL em um novo arquivo',
                                          defaultextension='.slid',initialfile='Minha SL.slid',filetypes=CARD)
        if not file:return
        flow.export(Path(file),source)
    except (ValueError,RuntimeError) as err:mb.showwarning(TITLE,str(err)[:285],parent=parent)
    except Exception:mb.showwarning(TITLE,'Não foi possível guardar a identificação. Confira o local e o USB do LCD.',parent=parent)
    else:mb.showinfo(TITLE,'Cartão pessoal salvo. Guarde em outra unidade. Ele permite reconhecer o par e não substitui a validação do giro.',parent=parent)

class Assistant:
    def __init__(self,parent,q,label,action,colors,check):
        bg,panel,fg,mint,muted=colors
        self.check=check
        box=self.box=tk.Toplevel(parent,bg=bg)
        box.transient(parent);box.title(TITLE);box.resizable(False,False)
        box.protocol('WM_DELETE_WINDOW',self.close)
        body=tk.Frame(box,bg=bg,padx=q(22),pady=q(18));body.pack(fill='both',expand=True)
        label(body,'SL WIRELESS LCD 120    /    PRIMEIRA ATIVAÇÃO',12,mint,True,570)
        label(body,'Reconhecer a fan pelo dongle',22,fg,True,570)
        label(body,'Use o receptor original de dois fios e o USB do LCD. Feche o Lumen pela bandeja. '
                   'O Artemis e o OpenRGB podem continuar abertos.',14,muted,width=570)
        view=tk.Frame(body,bg=panel,padx=q(15),pady=q(12))
        view.pack(fill='x',pady=q(12))
        label(view,'1   Identificar',16,fg,True,545)
        label(view,'Após formatar, use Identificar. Se houver mais de uma SL por perto, use seu cartão .slid para localizar a sua. '
                   'Esta consulta não muda luzes nem rotação.',14,muted,width=545)
        row=tk.Frame(view,bg=panel);row.pack(fill='x',pady=(q(9),q(4)))
        self.scan_btn=action(row,'Identificar',lambda:self.scan(False),True)
        self.card_btn=action(row,'Usar cartão',self.select)
        self.bind_btn=action(row,'Recuperar par',lambda:self.scan(True))
        self.status=tk.StringVar(box,value='Aguardando identificação.')
        tk.Label(view,textvariable=self.status,fg=mint,bg=panel,justify='left',anchor='w',
                 width=1,height=3,font=('Segoe UI',-q(14),'bold'),wraplength=q(540)).pack(fill='x')
        label(body,'2   Conferir e ativar',16,fg,True,570)
        label(body,'O Windows pedirá confirmação. O Núcleo verifica o sensor por 36 s e testa a fan por até 29 s, '
                   'com retorno a 100% e interrupção a 65 °C ou antes. O serviço automático só é criado após a prova.',14,muted,width=570)
        self.ack=tk.BooleanVar(box,False)
        self.confirm=tk.Checkbutton(body,variable=self.ack,command=self.refresh,
            text='Estou junto do PC em repouso. A fan está girando e a ligação confere.',
            wraplength=q(538),justify='left',font=('Segoe UI',-q(14)),fg=fg,activeforeground=fg,
            anchor='w',bg=bg,activebackground=bg,selectcolor=panel,highlightthickness=0,bd=0)
        self.confirm.pack(fill='x',pady=q(12))
        buttons=tk.Frame(body,bg=bg);buttons.pack(fill='x')
        self.go=action(buttons,'Testar e ativar',self.activate,True)
        self.back=action(buttons,'Voltar',self.close)
        self.found=None;self.request=None;self.code='';self.done=False;self.free=False
        self.refresh()
        box.grab_set()
    def close(self):
        if self.request is None:self.box.destroy()
    def refresh(self):
        busy=self.request is not None
        enabled=not busy and not self.done
        def state(button,ok):button.config(state='normal' if ok else 'disabled')
        state(self.back,not busy)
        state(self.scan_btn,enabled)
        state(self.bind_btn,enabled and self.free)
        state(self.card_btn,enabled)
        self.card_btn.config(text='Conferir cartão' if self.found else 'Usar cartão')
        state(self.confirm,enabled and self.found is not None)
        state(self.go,enabled and self.found is not None and self.ack.get())
        self.go.config(text='Parear, testar e ativar' if self.found and self.found.unbound else 'Testar e ativar')
    def task(self,operation,activating):
        if self.request is not None or self.done:return
        self.request=inbox=queue.SimpleQueue()
        self.status.set('Aguardando a autorização do Windows…' if activating else 'Conferindo o receptor e o transmissor…')
        self.refresh()
        def work():
            try:inbox.put(('ok',operation(lambda line:inbox.put(('info',line)))))
            except flow.Unpaired as err:inbox.put(('livre',str(err)))
            except (ValueError,RuntimeError) as err:inbox.put(('erro',str(err)[:370]))
            except Exception as err:
                inbox.put(('erro','Autorização cancelada. A ativação não foi concluída.' if getattr(err,'winerror',0)==1223
                           else 'Falha ao conferir a SL. Verifique as conexões e o serviço. '+flow.ATTENTION))
        def poll():
            while True:
                try:key,item=inbox.get_nowait()
                except queue.Empty:self.box.after(160,poll);return
                if key=='info':self.status.set(item);continue
                self.request=None
                if key=='ok' and activating:
                    self.done=True
                    self.status.set(item)
                    self.refresh()
                    mb.showinfo(TITLE,item,parent=self.box)
                elif key=='ok':
                    self.found=item
                    need=item.unbound
                    ident='SL livre  ·  '+item.identity.fan.hex().upper() if need else 'Vínculo confirmado'
                    self.status.set(f'{ident}  ·  {item.rpm} RPM\n{item.mode}'+
                                    ('\nConfirme a propriedade antes de parear.' if need else ''))
                else:
                    self.found=None
                    self.free=key=='livre'
                    self.status.set(item if len(item)<182 else 'A operação foi interrompida. Confira o aviso.')
                    if key=='erro':mb.showwarning(TITLE,item,parent=self.box)
                self.refresh()
                return
        threading.Thread(target=work,daemon=False,name='Lumen · primeira ativação').start()
        self.box.after(160,poll)
    def scan(self,unbound,card=None):
        if self.request is not None or self.done or unbound and not self.free:return
        missing=self.check()
        if missing['.NET 10 x64']!='instalado' or missing['PawnIO'] not in ('ativo','parado'):
            self.status.set('Volte e abra Requisitos para instalar o .NET 10 x64 e o PawnIO que faltarem.')
            return
        self.found=None;self.ack.set(False);self.code='';self.free=False
        self.task(lambda notify:flow.scan(unbound=unbound,card=card),False)
    def select(self):
        found=self.found
        if self.request is not None or self.done:return
        file=filedialog.askopenfilename(parent=self.box,title='Identificação opcional da SL',filetypes=CARD)
        if not file:return
        if found is None:
            self.scan(False,card=file)
            return
        self.code='';self.ack.set(False);self.refresh()
        try:self.code=flow.compare(file,found)
        except Exception:
            self.found=None;self.refresh()
            self.status.set('Cartão inválido ou de outro conjunto. A ativação foi bloqueada.')
        else:self.status.set('Cartão conferido  ·  '+found.mode+'\n'+('A SL está livre para parear.' if found.unbound else 'Par confirmado.'))
    def activate(self):
        found=self.found
        if not found or not self.ack.get() or self.request is not None or self.done:return
        code=''
        text=found.mode+'.\n\n'
        if found.unbound:
            code=self.code or simpledialog.askstring('Receptor sem vínculo',
                 'Confirme os 12 caracteres do identificador da sua SL. Se não puder confirmar que ela é sua, '
                 'cancele. Também é possível conferir um cartão .slid.',parent=self.box)
            if not code:return
            if code.strip().lower()!=found.identity.fan.hex():
                mb.showwarning(TITLE,'O identificador não confere. Nenhuma gravação foi feita.',parent=self.box);return
            text+='Parear a SL identificada e guardar a configuração do grupo neste dongle? A gravação pode permanecer mesmo se o teste não passar. Confirme apenas se este for o seu único receptor e o dongle estiver reservado para esta fan.\n\n'
        text+=('Iniciar o ensaio e ativar o serviço automático se o giro for confirmado? Haverá aceleração e pode haver uma breve pausa no controle. '
               'Sem outro controlador, uma falha pode deixar a fan sem regulação. Se ela parar, desligue o PC.')
        if not mb.askyesno(TITLE,text,parent=self.box,default='no'):return
        self.task(lambda notify:flow.run(found,notify,confirm_id=code),True)

def open_setup(parent,q,label,action,colors,requirements,existing,legacy):
    try:
        if link.service() is not None:return existing()
        state=flow.topology()
    except Exception:
        mb.showwarning(TITLE,'Não foi possível confirmar os controladores ativos.',parent=parent);return
    if state==('ativo','ativo'):return legacy()
    if state!=('ausente','ausente'):
        mb.showwarning(TITLE,'Há serviços do fabricante instalados sem controle confirmado. Verifique primeiro a refrigeração e qual programa está usando a SL. Nenhum serviço foi alterado.',parent=parent)
        return
    return Assistant(parent,q,label,action,colors,requirements)
