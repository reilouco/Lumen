"""SL vista pelo vidro. O eixo Y aumenta para baixo. Nunca reordena o protocolo."""
from __future__ import annotations

# O mapa do gabinete tem duas colunas DRAM de 12 células, passo 20 e tamanho 19.
# A projeção horizontal cabe à esquerda delas, dentro dos limites da fita.
WIDTH, HEIGHT = 172, 239
SECTION_COUNTS = (4, 8, 16, 40)
ORDER = tuple((side, inner, p, count)
              for side in (-1, 1)
              for inner, count in ((True, 12), (False, 8))
              for p in range(count))

def rect(side, inner, p, count):
    # Os chanfros só aparecem na luz interna. As faixas externas são mais finas.
    end = min(p, count - 1 - p)
    offset = 17 + max(0, 2 - end) * 14 if inner else 4
    x = offset if side < 0 else WIDTH - offset
    w = 12 if inner else 8
    return (x - w / 2, (HEIGHT - 19) * p / (count - 1), w, 19)

RECTS = tuple(rect(*cell) for cell in ORDER)
CENTERS = tuple((x + w / 2, y + h / 2) for x, y, w, h in RECTS)
# Área de referência 120×120 para os testes de gradiente e o editor de cores.
POINTS = tuple((x * 120 / WIDTH, y * 120 / HEIGHT) for x, y in CENTERS)

# A moldura da prévia é quadrada. O centro é reservado para o LCD.
def display_point(x, y):
    return (10 + x * 380 / WIDTH, 11 + y * 378 / HEIGHT)

DOTS = tuple(display_point(x, y) for x, y in CENTERS)
TRACKS = (tuple(range(12)), tuple(range(12, 20)), tuple(range(20, 32)), tuple(range(32, 40)))

def palette():
    # O mesmo gradiente espacial usado no guia e na prévia, sem saltos entre faixas.
    return tuple((round(23+191*x/120),round(62+151*y/120),round(235-147*x/120-81*y/120))
                 for x,y in POINTS)

