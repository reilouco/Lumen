"""Lumen · inicialização local por preferência, sem elevar privilégios."""
import sys
import ctypes
import os,subprocess
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
_support=ROOT/'_lumen_lib'
if (_support/'pronto').is_file() and _support.resolve()==_support:sys.path.insert(0,str(_support))
sys.path.insert(0,str(ROOT))
import ambiente
ambiente.prepare(ROOT)
try:ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:pass

def main():
    if sys.argv[1:] in (['--diagnostico'],['--simular']):
        from slstudio.check import main as info
        return info(sys.argv[1]=='--simular')
    if sys.argv[1:] not in ([],['--bandeja'],['--logon'],['--abrir'],['--galeria'],['--novidades'],['--termico'],['--transferir'],['--idioma'],['--festas']):return 2
    from slstudio import idioma
    idioma.startup()
    from slstudio.app import run
    run(background='--bandeja' in sys.argv,login='--logon' in sys.argv,manual=not sys.argv[1:],
        gallery='--galeria' in sys.argv,novelties='--novidades' in sys.argv,thermal='--termico' in sys.argv,
        transfer='--transferir' in sys.argv,languages='--idioma' in sys.argv,festivals='--festas' in sys.argv)
    return 0

def startup_failure(exc):
    # Mensagens também disponíveis quando o próprio catálogo precisa de reparo.
    try:
        lang={22:0,12:2}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage()&1023,1)
    except Exception:lang=1
    try:
        import json
        settings=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'Biblioteca'/'colecao.json'
        if settings.stat().st_size<=32*1024*1024:
            pref=json.loads(settings.read_bytes())['studio']['general'].get('language')
            lang={'pt':0,'en':1,'fr':2}.get(pref,lang)
    except Exception:pass
    def msg(pt,en,fr):return (pt,en,fr)[lang]
    def show(s,kind=48):return ctypes.windll.user32.MessageBoxW(None,s,'Lumen',kind)
    if isinstance(exc,RuntimeError) and ('aberto' in str(exc) or 'Feche o SL' in str(exc)):
        text=msg(str(exc),'Lumen or SL LCD Sync is already running. Check the system tray.',
                 'Lumen ou SL LCD Sync est déjà actif. Vérifiez la zone de notification.')
        try:
            from slstudio import idioma
            translated=idioma.tr(str(exc))
            if translated!=str(exc):text=translated
        except Exception:pass
        show(text)
        return
    err=msg('Não foi possível iniciar o Lumen. Confira a pasta da instalação e o Python 3.14.',
            'Lumen couldn’t start. Check the installation folder and Python 3.14.',
            'Impossible de démarrer Lumen. Vérifiez le dossier d’installation et Python 3.14.')
    if isinstance(exc,RuntimeError):
        try:
            from slstudio import idioma
            translated=idioma.tr(str(exc))
            if not lang or translated!=str(exc):err=translated
        except Exception:pass
    if isinstance(exc,ModuleNotFoundError):
        err=msg('Biblioteca de Python ausente. Confira ','Python library missing. Check ',
                'Bibliothèque Python manquante. Vérifiez ')+str(exc.name)+'.'
    question=msg('Abrir o restaurador para conferir o programa e os dados?',
                 'Open the recovery tool to check the app and data?',
                 'Ouvrir l’outil de récupération pour vérifier le programme et les données ?')
    if show(err+'\n\n'+question,0x134)!=6:return
    tool='Restaurar Lumen.pyw'
    for p in (ROOT/tool,):
        try:
            if p.is_file() and p.resolve()==p and p.stat().st_size>1000:
                subprocess.Popen([sys.executable,'-I','-B','-X','utf8',str(p)],cwd=str(p.parent),creationflags=subprocess.CREATE_NO_WINDOW)
                return
        except OSError:pass
    show(msg('Não encontrei o restaurador local. Confira a pasta da instalação.',
             'Local recovery tool not found. Check the installation folder.',
             'Outil de récupération local introuvable. Vérifiez le dossier d’installation.'))

if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as e:
        if sys.stderr is not None:raise
        startup_failure(e)
