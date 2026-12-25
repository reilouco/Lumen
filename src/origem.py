"""Cópia de desenvolvimento isolada. Este utilitário não envia nada aos dispositivos."""
from pathlib import Path
import shutil,json,hashlib,sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
OUT=PROJECT/'Aplicativo'
NEW=OUT
BAK=HERE/'antes'
DOCS=['Galeria LCD.html','Guia SL Studio.html','Personalizar SL Studio.html','Arena SL.html']
def check(ok,reason):
    if not ok:raise RuntimeError(str(reason))
def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def copy(src,dst):
    check(src.resolve()==src and src.is_file() and not dst.is_symlink(),src)
    dst.parent.mkdir(parents=True,exist_ok=True)
    check(dst.parent.resolve()==dst.parent,dst)
    if not dst.exists():shutil.copy2(src,dst)
    check(digest(src)==digest(dst),dst)
