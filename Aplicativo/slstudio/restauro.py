"""Leitura do histórico e reparo de dados, sem inicializar interfaces ou serviços."""
from __future__ import annotations
from datetime import datetime
import os,subprocess,sys
from pathlib import Path
from . import arquivo as ar,library,organismo,state,reserva_midia as mid

SELECT=(ar.COL,ar.PREF,ar.LIFE)
GROUPS=(*SELECT,ar.LISTS,ar.DAYS,ar.WINDOW)
KIT='Restaurar Lumen.pyw'
ROOT=Path(__file__).resolve().parents[1]
def decoder(c,key):
    if key==ar.COL:return c._candidate
    if key==ar.PREF:return state.Preferences.decode
    if key==ar.LIFE:return organismo.progress
    return ar.aux_decoder(key)

def check_data(root=ar.LIB):
    """Recuperação assistida. O processo chamador detém a trava do Lumen."""
    c=library.Catalog(root)
    a=c.archive
    state.Preferences.load(a.prefs)
    organismo.Growth(c.root)
    for k in (ar.LISTS,ar.DAYS,ar.WINDOW):ar.auxiliary(root,k)
    if not c.readonly:mid.ensure(c.cards,a,deep=True)
    failed=[]
    for k in GROUPS:
        try:
            p=a.file(k)
            if p.exists():decoder(c,k)(ar.parse(ar.read(p,ar.LIMITS[k])))
        except Exception:failed.append(ar.NAMES[k])
    return dict(notes=list(a.notes),failed=failed)

def checkpoint(c,stop=None):
    """Arquivar os documentos efetivamente persistidos. Não sobrescrever os ativos."""
    a=c.archive
    saved=0
    failed=[]
    for k in GROUPS:
        if stop and stop.is_set():return
        try:
            with ar._LOCK:
                try:raw=ar.read(a.file(k),ar.LIMITS[k])
                except FileNotFoundError:
                    if k==ar.COL:raise
                    continue
                decoder(c,k)(ar.parse(raw))
                a.snapshot(k,raw)
                a.clear_note('copia-'+k)
                saved+=1
        except Exception:failed.append(ar.NAMES[k])
    if not (stop and stop.is_set()) and mid.ensure(c.cards,a,deep=True,stop=stop):
        failed.append('Mídias')
    if failed:raise ValueError('Não foi possível conferir '+', '.join(failed)+'. As cópias válidas estão guardadas.')
    return saved

def select(c,key,v):
    if key not in SELECT or v.path.parent!=c.archive.history/key[:-5]:
        raise ValueError('Escolha uma versão do histórico.')
    try:
        raw=v.data(ar.LIMITS[key])
        return decoder(c,key)(ar.parse(raw))
    except Exception as exc:
        raise ValueError('Esta cópia foi alterada ou não está mais disponível. Atualize a lista e escolha outra.') from exc

def versions(c,key):
    result=[]
    damaged=0
    for v in c.archive.versions(key):
        try:select(c,key,v)
        except ValueError:damaged+=1
        else:result.append((v,v.title))
    return result,damaged

def describe(key,data):
    if key==ar.COL:
        name=data.cards[data.base.card].name
        files=sum(x.user for x in data.cards.values())
        return f'LCD padrão · {name}\nVínculos no Artemis · {len(data.links)}     Mídias pessoais · {files}'
    if key==ar.PREF:
        light=(str(data.lcd_light)+'%') if data.lcd_light else 'manter'
        return f'Intensidade da luz · {data.tune.level}%\nBrilho do LCD · {light}'
    return f'{data["active"]//3600} h {(data["active"]//60)%60} min de companhia\n{data["music"]//60} min de música e {data["game"]//60} min de jogo.'

def restore_collection(c,v,stop=None):
    from . import vault
    # Manter a mídia importada depois dessa versão e preservar permissões da sessão.
    old=select(c,ar.COL,v)
    trial=vault.changes(c,old,range(len(vault.GROUPS)))
    for card in trial.cards.values():
        if stop and stop.is_set():raise ValueError('Recuperação cancelada.')
        if not card.user:continue
        p=card.path(c.root)
        if p.is_file():card.checked(c.root)
        elif not mid.recover(card,c.archive):
            q=c.root/'.ultima-remocao'/p.name
            if not mid._check(q,card.digest,mid._VIDEO):
                raise ValueError('Falta a mídia “'+card.name+'”. Escolha outra versão ou importe o pacote original.')
    return trial

def restore_life(c,v,growth):
    value=select(c,ar.LIFE,v)
    if growth.target and growth.target!=c.archive.file(ar.LIFE):
        raise ValueError('A biblioteca foi alterada. Abra o histórico novamente.')
    growth.flush()
    if growth.dirty:raise ValueError('Não consegui salvar o progresso atual. A troca foi cancelada.')
    c.archive.write(ar.LIFE,value,organismo.progress)
    return organismo.Growth(c.root)

def program(store):
    for f in (ROOT/KIT,):
        try:
            if ar.regular(f).is_file() and f.stat().st_size>1000:return f
        except OSError:continue
    raise ValueError('O restaurador está ausente. Verifique a pasta de instalação.')

def arguments(store,*options):
    return [sys.executable,'-I','-B','-X','utf8',str(program(store)),*options]
def launch(store):
    if not store.live:raise ValueError('A recuperação do programa só é iniciada na instalação do Lumen.')
    subprocess.Popen(arguments(store),cwd=str(ar.BASE),creationflags=subprocess.CREATE_NO_WINDOW)
def audit(store):
    proc=subprocess.run(arguments(store,'--verificar'),capture_output=True,timeout=100,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        doc=ar.parse(proc.stdout)
        if proc.returncode not in (0,1):raise ValueError()
        n=doc['total'];faults=doc['falhas'];copies=doc['reservas']
        if not faults and copies:return f'{n} arquivos conferidos. A cópia do programa está íntegra.'
        if not faults:return f'{n} arquivos íntegros. Use o restaurador para recriar a cópia do programa.'
        return f'{faults} de {n} arquivos precisam de reparo. Abra o restaurador.'
    except Exception:raise ValueError('Não consegui conferir o programa. Abra Restaurar Lumen no menu Iniciar.')
