"""Validação local de mídia do Lumen, compartilhada por ambas as saídas."""
import hashlib
from slguard.protocol import require

DEMO_SHA='f8791812b0f64347a77cf66463aacd1764ae061591f8285ae7c8d2413072b1e4'

def checksum(path,limit=32_000_000):
    require(path.is_file() and 0<path.stat().st_size<=limit,'Tamanho de arquivo inválido.')
    digest=hashlib.sha256()
    size=0
    with path.open('rb') as f:
        while chunk:=f.read(262144):
            size+=len(chunk)
            require(size<=limit,'Tamanho de arquivo inválido.')
            digest.update(chunk)
    require(size>0,'O arquivo está vazio.')
    return digest.hexdigest()

