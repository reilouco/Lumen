"""Ferramentas da distribuição Windows. Nenhum acesso a periféricos na abertura."""
from pathlib import Path
import ctypes, hashlib, json, os, shutil, sys, tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import ambiente
ambiente.prepare(ROOT)

SL='Artemis.Plugins.Devices.SL40'
KB='Artemis.Plugins.Devices.LumenK580'
PLUGINS=ROOT/'Plugins Artemis'
TARGET=Path(os.environ['PROGRAMDATA'])/'Artemis'/'Plugins'

def require(cond,text):
    if not cond:raise ValueError(text)

def filehash(f):
    with f.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()

REQUIREMENTS={
    'PawnIO':('PawnIO_setup.exe','1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032'),
    '.NET 10 x64':('windowsdesktop-runtime-10.0.16-win-x64.exe','cb64d47d25e65b95d9a33acacabc8742bf432db2cc687e0642765566fc3a3fd3')}

def installer(name):
    part,expected=REQUIREMENTS[name]
    path=ROOT/'Complementos'/part
    require(path.is_file() and path.resolve()==path and not path.is_symlink() and filehash(path)==expected,
            'O instalador não confere. Use Reparar no MSI do Lumen.')
    return path

def cpu_requirements():
    # O .NET privado abre o Lumen. Um serviço iniciado pelo Windows precisa da
    # instalação de sistema. Não iniciar serviços para determinar o estado.
    import winreg
    from slguard.windows import service_state
    try:driver=service_state('PawnIO')
    except (OSError,ValueError,RuntimeError):driver='não confirmado'
    system=Path(os.environ['ProgramFiles'])/'dotnet'
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\dotnet\Setup\InstalledVersions\x64',
                            0,winreg.KEY_READ|winreg.KEY_WOW64_32KEY) as key:
            path=Path(winreg.QueryValueEx(key,'InstallLocation')[0])
            if path.is_absolute():system=path
    except (OSError,ValueError,TypeError):pass
    try:
        versions=[p.name for p in (system/'shared/Microsoft.NETCore.App').glob('10.0.*')
                  if p.name[5:].isdecimal() and (p/'coreclr.dll').is_file() and (p/'hostpolicy.dll').is_file()]
        installed=bool(versions) and (system/'dotnet.exe').is_file() and any((system/'host/fxr').glob('*/hostfxr.dll'))
    except OSError:installed=False
    return {'PawnIO':driver,'.NET 10 x64':'instalado' if installed else 'não localizado'}

def verified(name):
    require(name in (SL,KB),'Plugin desconhecido.')
    folder=PLUGINS/name
    catalog=json.loads((ROOT/'plugins.json').read_text('utf-8'))
    allowed={name+'.dll',name+'.deps.json','plugin.json','K580.xml' if name==KB else 'SL40.xml'}
    require(folder.resolve()==folder and {f.name for f in folder.iterdir()}==allowed,
            'Arquivos de integração incompletos. Use Reparar no instalador.')
    for f in folder.iterdir():
        require(f.resolve()==f and f.is_file() and filehash(f)==catalog[f.relative_to(ROOT).as_posix()],
                'A integração mudou. Use Reparar no instalador.')
    return folder

def add_plugin(name,where=TARGET):
    # Manter as versões de terceiros, os perfis e o banco de dados do Artemis intactos.
    source=verified(name)
    require(where.is_absolute() and where.resolve()==where and where.is_dir(),
            'Abra o Artemis 2 uma vez e feche-o pela bandeja. Para outra pasta, use “Ver arquivos”.')
    dest=where/name
    require(not dest.is_symlink() and dest.resolve()==dest,'A pasta de destino é um atalho. Use “Ver arquivos”.')
    if dest.exists():
        require(dest.is_dir() and all((dest/f.name).is_file() and (dest/f.name).resolve()==dest/f.name
                and filehash(dest/f.name)==filehash(f) for f in source.iterdir()),
                'Há outra versão no Artemis. Ela foi preservada. Confira os arquivos antes de atualizar.')
        return 'Este plugin já está instalado. Ative o dispositivo no Artemis.'
    from slstudio.artemis import pids
    require(not pids(),'Salve as alterações e saia do Artemis pela bandeja antes de copiar o plugin.')
    tmp=Path(tempfile.mkdtemp(prefix='.lumen-',dir=where))
    try:
        for f in source.iterdir():
            out=tmp/f.name
            shutil.copyfile(f,out)
            require(filehash(out)==filehash(f),'Falha ao conferir a cópia do plugin.')
        require(not pids(),'O Artemis abriu durante a cópia. Saia pela bandeja e tente novamente.')
        tmp.rename(dest)
    finally:
        if tmp.exists():
            for f in source.iterdir():
                p=tmp/f.name
                if p.is_file() and p.resolve()==p:p.unlink()
            tmp.rmdir()
    return 'Plugin copiado. Abra o Artemis e habilite o dispositivo nas configurações de plugins.'

def read_pair():
    from slguard.local import live_lc
    from slguard.protocol import Binding
    fan=live_lc()
    # Consulta de inventário. Nenhum pedido de gravação, controle ou pareamento.
    def current():
        rows=fan.request({'action':'Device','devicePath':fan.key,'type':'FanGroupStatus'},{})
        require(type(rows)==list and len(rows)==1,'A identificação exige uma única SL LCD 120 já pareada.')
        return Binding.from_lc(rows[0])
    now=current()
    require(now==current(),'A identificação mudou. Aguarde o vínculo ficar estável.')
    return now

def register_pair():
    from slstudio.locking import singleton
    from slguard.local import BINDING
    from slguard.protocol import Binding
    from slstudio.native_link import service
    with singleton('SL_Studio_SL40_JMR_v1','Saia do Lumen pela bandeja antes de registrar a SL.'):
        require(service() is None,'Já há um Núcleo cadastrado neste computador. O vínculo anterior foi preservado.')
        require(BINDING.resolve()==BINDING and not BINDING.is_symlink(),'Pasta da identidade redirecionada.')
        b=read_pair()
        b.remember(BINDING) # recusa substituir uma identidade divergente
        require(Binding.load(BINDING)==b,'O cadastro não pôde ser confirmado.')
    return 'Identificação local conferida. O controle atual da fan permanece como estava.'

def verify():
    from slstudio import library,app_icons,running_apps,presets
    import cv2, numpy, PIL, tkinter
    for name in (SL,KB):verified(name)
    assert len(library.BUILTIN)==141 and len(presets.collection())==32
    from slstudio import native_link,ryzen_pipe,cpu_check,upgrade_cpu
    from slguard import broker
    import inicio_sl
    assert native_link.cpu_binary()==ROOT/'NucleoSL-R15/NucleoSL.exe'
    assert filehash(native_link.FIRST15_FILE)==native_link.FIRST15_DIGEST
    assert filehash(native_link.PREV15_FILE)==native_link.PREV15_DIGEST
    assert filehash(native_link.PREV14_FILE)==native_link.PREV14_DIGEST
    assert ryzen_pipe.verified() and filehash(broker.APP).upper()==broker.DIGEST
    assert filehash(native_link.CONTINUITY_FILE)==native_link.CONTINUITY_DIGEST
    assert (ROOT/'dotnet/dotnet.exe').is_file()
    assert filehash(native_link.FIRST14_FILE)==native_link.FIRST14_DIGEST
    for name in REQUIREMENTS:installer(name)
    assert Path(cv2.__file__).is_relative_to(ROOT)
    return 0

def main():
    import tkinter as tk
    from tkinter import messagebox as mb
    try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:pass
    bg='#0d101b';fg='#f1f3fc';muted='#c3cbe2';mint='#73ead6';panel='#191e30'
    root=tk.Tk();root.title('Lumen  ·  Conexões');root.configure(background=bg)
    root.iconbitmap(str(ROOT/'slstudio/Lumen.ico'))
    scale=max(.82,min(root.winfo_fpixels('1i')/96,root.winfo_screenheight()/762,root.winfo_screenwidth()/830,2))
    q=lambda n:round(n*scale)
    def label(p,text,size=14,color=fg,bold=False,width=664):
        l=tk.Label(p,text=text,font=('Segoe UI',-q(size),'bold' if bold else 'normal'),anchor='w',justify='left',
                   background=p['bg'],foreground=color,wraplength=q(width),bd=0,padx=0,pady=0)
        l.pack(anchor='w',pady=q(2))
    def action(p,title,callback,highlight=False):
        button=tk.Button(p,text=title,bg='#6f51d3' if highlight else '#2c3551',fg='white',
             activebackground='#4c5378',activeforeground='white',font=('Segoe UI',-q(14),'bold'),
             relief='flat',bd=0,padx=q(14),pady=q(7),cursor='hand2',command=callback)
        button.pack(side='left',padx=(0,q(9)))
        return button
    def card(title,line):
        block=tk.Frame(body,bg=panel,padx=q(17),pady=q(12))
        block.pack(fill='x',pady=(q(11),0))
        label(block,title,17,fg,True)
        label(block,line,14,muted)
        buttons=tk.Frame(block,bg=panel);buttons.pack(fill='x',pady=(q(9),0))
        return buttons
    def ask(name,title,what,run):
        if not mb.askokcancel(title,what,parent=root):return
        root.config(cursor='watch');root.update_idletasks()
        try:result=run()
        except PermissionError:
            result='O Windows recusou a gravação. Nenhuma permissão foi alterada.'
            if name in (SL,KB):result+=' Use “Ver arquivos” e copie a pasta para Plugins do Artemis com a sua autorização.'
            mb.showwarning(title,result,parent=root)
        except (RuntimeError,ValueError) as e:mb.showwarning(title,str(e)[:320],parent=root)
        except Exception:mb.showwarning(title,'Não foi possível concluir. Confira as instruções em Primeiros passos e tente novamente.',parent=root)
        else:mb.showinfo(title,result,parent=root)
        finally:root.config(cursor='')
    def plugin(name):
        title='Plugin da SL' if name==SL else 'Plugin do teclado'
        ask(name,title,'Copiar o plugin para a pasta Plugins do Artemis? Feche o Artemis pela bandeja antes de continuar. Os perfis não serão alterados.',lambda:add_plugin(name))
    def pair():
        ask(None,'Identificar a SL LCD 120','O Lumen vai consultar o L-Connect local e guardar a identidade de uma única fan já pareada. O giro, o serviço, a iluminação e o LCD ficam como estão. Continuar?',register_pair)
    def setup():
        from inicio_sl import open_setup
        return open_setup(root,q,label,action,(bg,panel,fg,mint,muted),cpu_requirements,installed_core,pair)
    def prerequisites():
        box=tk.Toplevel(root,bg=bg)
        box.title('Temperatura da CPU  ·  Requisitos')
        box.transient(root)
        box.resizable(False,False)
        pane=tk.Frame(box,bg=bg,padx=q(19),pady=q(14));pane.pack(fill='both',expand=True)
        label(pane,'Após instalar o Windows',21,fg,True)
        label(pane,'O Núcleo usa o .NET do Windows e o driver PawnIO. Os instaladores originais estão neste pacote. Abra apenas o que faltar.',14,muted,width=494)
        states={name:tk.StringVar(box) for name in REQUIREMENTS}
        def update():
            for name,value in cpu_requirements().items():states[name].set(value)
        def run(name):
            update()
            note=('Mantenha a edição padrão assinada. Não use a edição sem restrições.' if name=='PawnIO'
                  else 'Escolha o runtime de desktop para Windows x64.')
            if not mb.askokcancel(name,f'{name} no Windows · {states[name].get()}\n\nAbrir o instalador oficial? {note} O Windows pode pedir confirmação. Se já funciona, mantenha sua instalação.',parent=box,default='cancel'):return
            try:os.startfile(str(installer(name)))
            except (OSError,ValueError):
                mb.showwarning(name,'Não foi possível abrir o instalador verificado. Confira a permissão ou use Reparar no MSI do Lumen.',parent=box)
        for name in REQUIREMENTS:
            strip=tk.Frame(pane,bg=panel,padx=q(11),pady=q(8));strip.pack(fill='x',pady=(q(9),0))
            action(strip,'Abrir instalador',lambda name=name:run(name))
            tk.Label(strip,text=name,bg=panel,fg=fg,font=('Segoe UI',-q(14),'bold')).pack(side='left')
            tk.Label(strip,textvariable=states[name],bg=panel,fg=mint,font=('Segoe UI',-q(14))).pack(side='right')
        label(pane,'Depois de instalar, atualize o estado e use Conferir CPU. O controle atual da fan continua ativo durante a leitura.',14,muted,width=494)
        buttons=tk.Frame(pane,bg=bg);buttons.pack(fill='x',pady=(q(12),0))
        action(buttons,'Atualizar estado',update,True)
        action(buttons,'Ver arquivos',lambda:os.startfile(str(ROOT/'Complementos')))
        action(buttons,'Fechar',box.destroy)
        update()
    def check_cpu():
        from slstudio import cpu_check
        import queue,threading
        title='Leitor de temperatura da CPU'
        if not mb.askokcancel(title,'O Windows pedirá autorização para ler a CPU e medir o consumo do leitor por 36 segundos. A fan, o rádio e os serviços continuam como estão.',default='cancel',parent=root):return
        result=queue.SimpleQueue()
        def worker():
            try:
                row=cpu_check.report()
                result.put((row['state']=='ok',cpu_check.describe(row)))
            except OSError as exc:
                result.put((False,'Autorização cancelada.' if getattr(exc,'winerror',0)==1223 else
                            'O leitor não respondeu. Confira o .NET 10 x64 e o PawnIO no Windows. O controle atual foi mantido.'))
            except Exception:
                result.put((False,'O Lumen não pôde verificar o leitor ou os dados recebidos. Use Reparar no MSI e confira o PawnIO. O controle atual foi mantido.'))
        def finish():
            try:ok,text=result.get_nowait()
            except queue.Empty:
                root.after(350,finish)
                return
            test.configure(text='Conferir CPU',state='normal')
            existing.configure(state='normal')
            (mb.showinfo if ok else mb.showwarning)(title,text,parent=root)
        test.configure(state='disabled',text='Conferindo CPU…')
        existing.configure(state='disabled')
        threading.Thread(target=worker,daemon=True,name='Lumen · diagnóstico da CPU').start()
        root.after(350,finish)
    def installed_core():
        from tkinter import filedialog
        import queue,threading
        from slstudio import upgrade_cpu as migrate,native_link
        title='Núcleo já instalado'
        try:
            if not native_link.service():
                mb.showinfo(title,'Nenhum serviço do Núcleo em execução. Para uma instalação nova, use Configurar a SL. Se ele já estiver instalado e parado, confira o giro antes de usar Retomar no Lumen.',parent=root)
                return
        except OSError:
            mb.showwarning(title,'O Windows não informou o estado do serviço. Mantenha o controle atual.',parent=root)
            return
        box=tk.Toplevel(root,bg=bg)
        box.transient(root);box.title(title);box.resizable(False,False)
        box.grab_set()
        card_inner=tk.Frame(box,bg=bg,padx=q(22),pady=q(20))
        card_inner.pack(fill='both',expand=True)
        label(card_inner,title,21,fg,True)
        label(card_inner,'Saia do Lumen pela bandeja e mantenha o serviço ativo. Se usava uma cópia portátil neste PC, escolha o arquivo vinculo.json em work → estado-slguard. O Windows precisa reconhecer a mesma aprovação.',14,muted,width=535)
        status=tk.StringVar()
        tk.Label(card_inner,textvariable=status,font=('Segoe UI',-q(14),'bold'),fg=mint,bg=bg,wraplength=q(530),
                 justify='left',anchor='w').pack(fill='x',pady=q(14))
        buttons=tk.Frame(card_inner,bg=bg);buttons.pack(fill='x')
        def refresh():
            try:version=migrate.version()
            except Exception:version=''
            status.set('Vínculo aprovado neste PC  ·  '+version if version else 'Escolha o vínculo da instalação anterior.')
            attach.config(state='disabled' if version else 'normal')
            run.config(state='normal' if version=='R13 · CPU_FAN' else 'disabled')
        def adopt():
            path=filedialog.askopenfilename(parent=box,title='Escolha o vínculo anterior deste computador',filetypes=[('Vínculo local da SL','vinculo.json')])
            if not path:return
            try:migrate.adopt(path)
            except (RuntimeError,ValueError) as error:mb.showwarning(title,str(error)[:290],parent=box)
            except Exception:mb.showwarning(title,'Não foi possível registrar o vínculo. Confira o arquivo local da SL.',parent=box)
            refresh()
        def begin():
            text=('Atualizar o serviço da fan da CPU da R13 para a R15? Fique junto ao computador em repouso. A R13 continua ativa enquanto a nova leitura é verificada por 36 s. Depois haverá uma breve troca de controle e um ensaio de até 29 s, com corte a 65 °C ou antes e retorno a 100%.\n\nSe a troca falhar, o assistente tentará restaurar a R13. O Windows pedirá sua confirmação. Não feche a janela durante a operação.')
            if not mb.askyesno(title,text,parent=box,default='no'):return
            events=queue.SimpleQueue()
            def work():
                try:
                    result=migrate.upgrade(lambda text:events.put(('info',text)))
                    events.put(('ok',result))
                except (ValueError,RuntimeError) as exc:events.put(('erro',str(exc)[:330]))
                except Exception as exc:
                    events.put(('erro','Autorização cancelada.' if getattr(exc,'winerror',0)==1223 else
                                'A atualização não foi confirmada. Confira o estado da fan e do serviço antes de continuar.'))
            def poll():
                while True:
                    try:kind,text=events.get_nowait()
                    except queue.Empty:box.after(220,poll);return
                    if kind=='info':status.set(text);continue
                    close.config(state='normal');box.protocol('WM_DELETE_WINDOW',box.destroy)
                    refresh()
                    (mb.showinfo if kind=='ok' else mb.showwarning)(title,text,parent=box)
                    return
            close.config(state='disabled');run.config(state='disabled')
            box.protocol('WM_DELETE_WINDOW',lambda:None)
            status.set('Aguardando a autorização do Windows')
            threading.Thread(target=work,daemon=False,name='Lumen · transferência supervisionada').start()
            box.after(220,poll)
        attach=action(buttons,'Localizar vínculo',adopt)
        run=action(buttons,'Atualizar para a R15',begin,True)
        close=action(buttons,'Voltar',box.destroy)
        refresh()
    body=tk.Frame(root,bg=bg,padx=q(23),pady=q(18));body.pack(fill='both',expand=True)
    label(body,'LUMEN    /    CONFIGURAÇÃO OPCIONAL',12,mint,True)
    label(body,'Conexões deste PC',25,fg,True)
    label(body,'A Galeria e os editores já estão disponíveis. Escolha apenas as conexões que deseja usar.',14,muted)
    row=card('Artemis 2','Os plugins adicionam a SL de 40 LEDs e o teclado K580PRO ao mapa. Feche o Artemis pela bandeja antes de copiar. Se já existe outra versão, ela é preservada.')
    action(row,'Plugin da SL',lambda:plugin(SL),True);action(row,'Plugin do teclado',lambda:plugin(KB))
    action(row,'Ver arquivos',lambda:os.startfile(str(PLUGINS)))
    row=card('SL Wireless LCD 120','Após formatar, identifique a SL pelo dongle sem o L-Connect. O cartão opcional ajuda a localizar sua fan quando há mais de uma por perto.')
    action(row,'Configurar a SL',setup,True)
    existing=action(row,'Núcleo já instalado',installed_core)
    from inicio_sl import export_card
    action(row,'Guardar cartão',lambda:export_card(root))
    action(row,'Compatibilidade',lambda:os.startfile(str(ROOT/'NucleoSL/Guia.html')))
    row=card('Temperatura da CPU  ·  AMD e Intel','Após formatar, confira os requisitos do Windows. O diagnóstico mede o sensor e o consumo durante 36 segundos sem mudar a rotação.')
    test=action(row,'Conferir CPU',check_cpu,True)
    action(row,'Requisitos · PawnIO e .NET',prerequisites)
    row=tk.Frame(body,bg=bg);row.pack(fill='x',pady=(q(16),0))
    action(row,'Primeiros passos',lambda:os.startfile(str(ROOT/'Primeiros passos.html')),True)
    action(row,'Abrir Lumen',lambda:os.startfile(str(ROOT.parent/'Lumen.exe')))
    action(row,'Fechar',root.destroy)
    root.resizable(False,False)
    root.mainloop()
    return 0

if __name__=='__main__':
    if sys.argv[1:]==['--verificar']:raise SystemExit(verify())
    if sys.argv[1:]:raise SystemExit(2)
    raise SystemExit(main())
