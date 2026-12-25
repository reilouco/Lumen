"""Agrupamento espacial de quadros Fan1..Fan40 do Artemis, sem I/O nem temporizadores."""
from __future__ import annotations

from .geometry import TRACKS, SECTION_COUNTS
from .color import verify, average, index_map
from struct import iter_unpack

COUNTS = SECTION_COUNTS
OPTIONS = ('4 fileiras', '8 grupos', '16 grupos', '40 LEDs')
NAMES = ('Interna esquerda', 'Externa esquerda', 'Interna direita', 'Externa direita')

def _partition(total):
    return tuple(track[p:p+step] for track in TRACKS
                 for step in (1 if total == 40 else len(track) // (total // 4),)
                 for p in range(0, len(track), step))

_GROUPS = {total:_partition(total) for total in COUNTS}

def groups(total):
    if type(total) is not int or total not in _GROUPS:
        raise ValueError('Escolha 4, 8, 16 ou 40 grupos.')
    return _GROUPS[total]

def project(pixels, total=16, *, light=False):
    """Entrada já orientada. O preto é um valor local, nunca pede cor a outro grupo."""
    clusters = groups(total)
    px = verify(pixels)
    if total == 40:
        return px
    out = []
    for cluster in clusters:
        group = tuple(px[n] for n in cluster)
        shade = group[0] if group.count(group[0]) == len(group) else average(group, light)
        out.extend((shade,) * len(group))
    return tuple(out)

def from_artemis(data, total=16):
    """Entrega 120 bytes RGB ao próximo estágio. Nenhum acesso direto ao hardware."""
    if type(data) != bytes or len(data) != 120:
        raise ValueError('Esperado um quadro RGB de 40 pontos.')
    clusters = groups(total)
    if total == 40:
        return data
    # Evita materializar as 40 tuplas no caminho de vídeo.
    out = bytearray(120)
    for cluster in clusters:
        a, b = 3 * cluster[0], 3 * (cluster[-1] + 1)
        n = len(cluster)
        rgb = bytes(round(sum(data[a+k:b:3]) / n) for k in range(3))
        out[a:b] = rgb * n
    return bytes(out)

def direct(data, tune):
    """Usado na saída com endereçamento. A média respeita as inversões do mapa."""
    if type(data) != bytes or len(data) != 120:
        raise ValueError('Esperado um quadro RGB de 40 pontos.')
    px = tune.map(tuple(iter_unpack('BBB', data)))
    if tune.direct_groups == 40:
        return px
    return project(px, tune.direct_groups, light=tune.light)

def label(i, count):
    cluster = next(g for g in groups(count) if i in g)
    row = next(name for t,name in zip(TRACKS,NAMES) if i in t)
    return row + '  ·  Fan' + str(cluster[0]+1) + ('–'+str(cluster[-1]+1) if len(cluster)>1 else '')

def order(tune):
    return index_map(tune.swap,tune.flip,tune.opposite,tune.outer_xor)

_IDENTITY=tuple(range(40))

def cabinet(px,mapping):
    """Só para exibir. O índice do rádio aponta para a posição no vidro.
    Uma troca de lados com uma única inversão não é a própria inversa.
    """
    if px is None or mapping==_IDENTITY:return px
    spatial=[None]*40
    for wire,position in enumerate(mapping):
        spatial[position]=px[wire]
    return tuple(spatial)

def counts(px):
    """Contagens da última cena mapeada. Não guarda cores nem dados da tela."""
    lit=tuple(sum(any(px[i]) for i in row) for row in TRACKS)
    pairs=tuple(sum(px[i]!=px[j] for i,j in zip(TRACKS[k],TRACKS[k+2])) for k in (0,1))
    return lit,pairs

def compare(px):
    """A coincidência numa cena uniforme não constitui prova de espelhamento."""
    _,(inner,outer)=counts(px)
    return f'Pares com cores distintas   ·   internos {inner}/12   ·   externos {outer}/8'

