"""IDs persistidos nos vínculos de perfil. Não dependem de um serviço conectado."""
from . import ambient

# Preferência local. Este código nunca entra no pedido enviado ao L-Connect.
LIT_ONLY=103
STATIC=(3,LIT_ONLY,ambient.CINEMA)
EFFECTS={
    3:'Duas zonas · cores diretas',
    5:'Rastro · movimento local',
    6:'Meteoro · movimento local',
    25:'Cintilar · movimento local',
    LIT_ONLY:'Duas zonas · só pontos acesos',
    ambient.TRAIL:'Ambilight · dois rastros',
    ambient.CINEMA:'Ambilight · cinema',
}
NAMES=tuple(EFFECTS.values())
CODES=tuple(EFFECTS)

