"""Segunda cópia das mídias privadas já convertidas pelo Lumen. Sem abrir originais."""
from __future__ import annotations
from pathlib import Path
import re,os
from . import arquivo as ar
from . import assets

_VIDEO=32_000_000
_POSTER=2_000_000
_PATTERN=re.compile('[a-f0-9]{64}(?:\\.mp4|-[a-f0-9]{64}\\.png)')
def files(store):
    base=ar.regular(store.home/'Midias')
    if not base.is_dir():return []
    return [p for p in base.iterdir() if _PATTERN.fullmatch(p.name) and not p.is_symlink() and p.is_file()]
def find(store,digest,poster=False):
    base=ar.regular(store.home/'Midias')
    if not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('Identificador de mídia inválido.')
    if not poster:return base/(digest+'.mp4')
    return next((p for p in base.glob(digest+'-*.png') if _PATTERN.fullmatch(p.name) and not p.is_symlink()),None)
def _check(p,fp,limit):
    if p is None:return False
    try:return assets.checksum(ar.regular(p),limit)==fp
    except (OSError,ValueError,RuntimeError):return False
def _save(store,target,raw,pinned):
    # Liberar apenas cópias sem referência. Nunca apagar os arquivos da biblioteca.
    ar.regular(target)
    current=[f for f in files(store) if f!=target]
    used=sum(p.stat().st_size for p in current)+len(raw)
    count=len(current)+1
    if used>ar.MEDIA_LIMIT or count>ar.MEDIA_COUNT:
        stale=sorted((p for p in current if p.name[:64] not in pinned),key=lambda p:p.stat().st_mtime_ns)
        for f in stale:
            if used<=ar.MEDIA_LIMIT and count<=ar.MEDIA_COUNT:break
            n=f.stat().st_size
            ar.regular(f).unlink()
            used-=n;count-=1
    if used>ar.MEDIA_LIMIT or count>ar.MEDIA_COUNT:raise ValueError('Espaço das cópias de mídia esgotado.')
    ar.durable(target,raw)

def recover(card,store,*,replace=False):
    """Recuperar arquivo ausente ou substituí-lo somente por uma cópia com a soma esperada."""
    if not card.user:return False
    target=ar.regular(card.path(store.root))
    with ar._LOCK:
        src=find(store,card.digest)
        if not src or not src.is_file():return False
        raw=ar.read(src,_VIDEO)
        if ar.sha(raw)!=card.digest:return False
        if target.exists():
            if not replace:return False
            old=ar.read(target,_VIDEO)
            if ar.sha(old)==card.digest:return True
            store.isolate(target,old)
            if ar.read(target,_VIDEO)!=old:return False
        ar.durable(target,raw)
        store.note('midia','Uma mídia da biblioteca foi recuperada.')
        restore_poster(card,store,replace)
        return True
def restore_poster(card,store,replace=False):
    try:
        src=find(store,card.digest,True)
        if not src:return
        dest=ar.regular(card.path(store.root).with_suffix('.png'))
        if dest.exists() and not replace:return
        raw=ar.read(src,_POSTER)
        if ar.sha(raw)!=src.stem.split('-')[1]:return
        if dest.exists():
            old=ar.read(dest,_POSTER)
            if old==raw:return
            store.isolate(dest,old)
        ar.durable(dest,raw)
    except (OSError,ValueError):store.note('miniatura','A miniatura de uma mídia está indisponível.')
def ensure(cards,store,*,deep=False,only=None,stop=None):
    """Não recalcular vídeos a cada edição de perfil. A reprodução sempre confere o conteúdo."""
    items=[c for c in cards.values() if c.user]
    pinned={c.digest for c in items}
    failed=0
    for card in items:
        if stop and stop.is_set():return failed
        if only is not None and card.id not in only:continue
        try:
            src=ar.regular(card.path(store.root))
            target=find(store,card.digest)
            if not src.is_file() or src.stat().st_size==0 or deep and not _check(src,card.digest,_VIDEO):
                if not recover(card,store,replace=True):raise ValueError('Mídia indisponível.')
                continue
            with ar._LOCK:
                if (not target.is_file() or target.stat().st_size!=src.stat().st_size or
                        deep and not _check(target,card.digest,_VIDEO)):
                    raw=ar.read(src,_VIDEO)
                    if ar.sha(raw)!=card.digest:
                        if not recover(card,store,replace=True):raise ValueError('Mídia inválida.')
                    else:_save(store,target,raw,pinned)
                png=ar.regular(src.with_suffix('.png'))
                thumb=find(store,card.digest,True)
                if png.is_file() and (thumb is None or deep and not _check(thumb,thumb.stem.split('-')[1],_POSTER)):
                    raw=ar.read(png,_POSTER)
                    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
                        _save(store,target.parent/(card.digest+'-'+ar.sha(raw)+'.png'),raw,pinned)
                elif thumb and (not png.exists() or deep):restore_poster(card,store,True)
        except (OSError,ValueError,RuntimeError):failed+=1
    if failed:
        store.note('reserva-midia',f'{failed} mídia(s) sem cópia conferida. Limite de 256 MiB. Confira a biblioteca e o espaço em disco.')
    elif only is None:store.clear_note('reserva-midia')
    return failed

def prune(cards,store):
    # Uma falha no catálogo nunca deve, por si só, apagar a última cópia do vídeo.
    # O descarte só ocorre ao deixar o histórico, sem referências no desfazer.
    if not store.retired:return
    try:
        with ar._LOCK:
            pinned={c.digest for c in cards.values() if c.user}
            def protect(raw):
                doc=ar.parse(raw)
                pinned.update(r['digest'] for r in doc['cards'])
            for v in store.versions(ar.COL):protect(v.data(ar.LIMITS[ar.COL]))
            for k in (ar.COL,ar.UNDO):
                p=store.file(k)
                if p.is_file():protect(ar.read(p,ar.LIMITS[k]))
            expired=store.retired-pinned
            if expired:
                for p in files(store):
                    if p.name[:64] in expired:ar.regular(p).unlink(missing_ok=True)
            store.retired.clear()
    except Exception:
        store.retired.clear()
        store.note('limpeza','Uma cópia de mídia foi mantida porque a conferência não foi concluída.')
