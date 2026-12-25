"""K580PRO fictício para os testes de memória. Nenhum dado foi lido do dispositivo."""
from slstudio import vata_memoria as m, vata_mapa as km
from slstudio.vata_usb import Snapshot, validate_page

# Duas cores arbitrárias nos 104 endereços.
GRID = b''.join(bytes((40,92,190) if i%4 else (130,79,161)) for i in range(104))


def sample(wireless=False):
    settings = bytearray(128)
    settings[9:12] = bytes((1,21,32))
    settings[24] = 6 if wireless else 0
    settings[56:58] = bytes((255,255))
    settings[94] = 4
    settings[-2:] = bytes((90,165))
    layers = []
    for layer in ('base','fn','fn2','tap'):
        data = bytearray(504 if wireless else 512)
        for key in km.BY_ID.values():
            i = key.slot * 4
            data[i:i+4] = m.original(layer,key.id).to_bytes(4, 'big')
        layers.append(bytes(data))
    return Snapshot(validate_page(bytes(settings)),km.expand(GRID,True),*layers)
