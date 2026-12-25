"""Miniatura de TinyUZ para lotes RGB da SL. Só admite cópia à distância de um pixel."""
from __future__ import annotations

from functools import lru_cache
import re

from . import rgbcodec as codec
from slguard.protocol import require

_RUN = re.compile(rb'(...)\1+', re.DOTALL)


@lru_cache(maxsize=64)
def _length(size):
    # Um bit de cópia, seguido dos grupos da extensão em base 2.
    value = size - 2
    word = value & 1
    count = 2
    while value >= 2:
        value = (value >> 1) - 1
        word = (word << 2) | 2 | (value & 1)
        count += 2
    return word << 1, count + 1


def stream_blob(raw):
    """Mantém a posição e o RGB de cada ponto, sem aproximação de cor.

    A forma literal é preferida quando a compactação não remove pelo menos
    um bloco de rádio. Não cria dicionários de cores de execuções anteriores.
    """
    require(type(raw) is bytes and len(raw) in (480,720,960,1200), 'Tamanho de lote inválido.')
    budget = ((6 + len(raw) * 9 // 8 - 1) // codec.BLOCK) * codec.BLOCK
    runs = [(m.start()+3, m.end()) for m in _RUN.finditer(raw)]
    literals = len(raw) - sum(b-a for a,b in runs)
    if not runs or 6 + literals * 9 // 8 > budget:
        return codec.literals(raw)

    out = bytearray(b'\3\0\0\0')
    offset = 0
    index = 0
    def bits(word,count):
        nonlocal index,offset
        while count:
            if not offset:
                index = len(out)
                out.append(0)
            take = min(count,8-offset)
            out[index] |= (word & ((1<<take)-1)) << offset
            word >>= take
            offset = (offset+take) & 7
            count -= take

    def plain(a,b):
        while a < b:
            size = min(b-a,8-offset)
            bits((1<<size)-1,size)
            out.extend(raw[a:a+size])
            a += size

    # Uma cópia sempre vem depois de pelo menos três literais. A primeira
    # especifica distância 3 e as demais reutilizam a mesma distância.
    start=0
    for a,b in runs:
        plain(start,a)
        bits(*_length(b-a))
        bits(int(start!=0),1)
        if not start:
            out.append(3)
        start=b
    plain(start,len(raw))
    bits(12,5 + int(start<len(raw)))
    out.append(0)
    return bytes(out) if len(out)<=budget else codec.literals(raw)


def report_count(length):
    return codec.PARTS * (codec.REPEATS + (length + codec.BLOCK - 1) // codec.BLOCK)
