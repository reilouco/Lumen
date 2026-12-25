"""Caminhos dos testes do cliente, sem usar o perfil ativo."""
from pathlib import Path
import hashlib, os, sys
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
APP = NEW = PROJECT/'Aplicativo'
OUT = NEW
BAK = HERE/'referencia'
sys.path.insert(0,str(NEW))
def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def check(ok,reason):
    if not ok: raise RuntimeError(reason)
