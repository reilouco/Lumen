"""SL V3, RGB volátil. Não envia comandos de velocidade, pareamento ou gravação.

Protocolo de referência: WirelessCanvas RGB (MIT), Protocol.cs, revisão
0c350a71f4c104c1121cc6019707786ec2e8e536. Mapeamento de subquadros descrito
em FanControl.LianLi, docs/wireless.md. O transporte só recebe objetos montados aqui.
"""
from __future__ import annotations
from dataclasses import dataclass
import base64, json, os
from pathlib import Path
from slguard.protocol import Binding,require
from slguard.local import STATE,atomic
BACKUP=STATE/'luz-estatica.json'
from functools import lru_cache
from .color import verify,Tune,index_map,calibration
from .rgbcodec import RGB,WIDTH,MAX_RGB,Scene,effect_id,literals,encode
INTERVAL=800000 # mesmo intervalo nominal da cena de um quadro do WirelessCanvas
def literal(raw):
    require(type(raw) is bytes and len(raw)==WIDTH,'Um quadro RGB precisa de 120 bytes.')
    return literals(raw)
_PEAK=bytes((c*MAX_RGB+127)//255 for c in range(256))
def physical(px):
    return tuple(tuple(_PEAK[c] for c in p) for p in verify(px))

@lru_cache(maxsize=8)
def _tables(tune,peak=True):
    # Nos grupos, a média ocorre antes do limite de brilho. Usar a mesma ordem
    # e as mesmas duas etapas de arredondamento de Tune.map e physical.
    lut=tuple(bytes(calibration(tune.level,gain,tune.gamma)) for gain in (tune.red,tune.green,tune.blue))
    if peak:lut=tuple(channel.translate(_PEAK) for channel in lut)
    order=index_map(tune.swap,tune.flip,tune.opposite,tune.outer_xor)
    offsets=tuple(3*i+c for i in order for c in range(3)) if order!=tuple(range(40)) else ()
    return lut,offsets

def _calibrated(data,tune,peak):
    if type(data)!=bytes or len(data)!=WIDTH or not isinstance(tune,Tune):
        raise ValueError('Esperados 40 pontos RGB e calibração válida.')
    (r,g,b),offsets=_tables(tune,peak)
    if r==g==b:
        result=data.translate(r)
    else:
        tmp=bytearray(WIDTH)
        tmp[0::3]=data[0::3].translate(r)
        tmp[1::3]=data[1::3].translate(g)
        tmp[2::3]=data[2::3].translate(b)
        result=bytes(tmp)
    return bytes(result[i] for i in offsets) if offsets else result

def physical_bytes(data,tune):
    """Um único quadro RGB do plugin, com 40 posições independentes e pico limitado."""
    return _calibrated(data,tune,True)

def grouped_bytes(data,tune):
    """Agrupamento RGB direto. O cálculo em luz linear usa o caminho de referência."""
    from .fileiras import from_artemis
    require(not tune.light,'Grupos em luz linear requerem a projeção por canal.')
    return from_artemis(_calibrated(data,tune,False),tune.direct_groups).translate(_PEAK)


@dataclass(frozen=True)
class Effect:
    key:bytes
    blob:bytes
    interval:int
    count:int=1
    sub:int=0
    subinterval:int=0

    def scene(self):
        return Scene(self.key,self.blob,self.interval,self.count,self.sub,self.subinterval)

    def validate(self,*,replay=False):
        raw=self.scene().pixels()
        if replay:
            # Somente o efeito estático já presente quando a sessão começou.
            require(self.count<=120 and max(raw)<=MAX_RGB and
                    raw==raw[:WIDTH]*self.count and len(self.blob)<=220 and
                    self.sub in (0,self.count),'Para restaurar com segurança, use uma cor estática de até 25% antes de entrar.')
        else:
            require(self.count==1 and max(raw)<=MAX_RGB and self.sub==0 and self.subinterval==0 and
                    self.blob==literal(raw) and self.interval==INTERVAL and
                    self.key==effect_id(self.blob,self.interval),'Somente RGB estático individual é permitido.')
        return raw[:WIDTH]
    @classmethod
    def live(cls,px):
        raw=bytes(v for color in physical(px) for v in color)
        blob=literal(raw)
        return cls(effect_id(blob,INTERVAL),blob,INTERVAL)
    @classmethod
    def saved(cls,doc):
        require(doc['led_num']==40 and type(doc['interval']) in (int,float) and
                1<=doc['interval']<=65535,'A cópia de luz da SL é incompatível.')
        v=cls(base64.b64decode(doc['effect_index'],validate=True),base64.b64decode(doc['data'],validate=True),
              int(doc['interval']*100),doc['total_frame'],doc.get('total_sub_frame',0),doc.get('sub_interval',0))
        v.validate(replay=True)
        return v
    def save_local(self,path=BACKUP):
        """Só grava a cena de luz. Não inclui caminho do usuário, identidade ou dados do LCD."""
        self.validate(replay=True)
        doc=dict(version=1,keys=self.key.hex(),blob=base64.b64encode(self.blob).decode('ascii'),
                 interval=self.interval,count=self.count,sub=self.sub,subinterval=self.subinterval)
        if path.exists() and self.from_local(path)==self:return
        atomic(path,doc)
        require(self.from_local(path)==self,'A cópia independente da cena não confere.')
    @classmethod
    def from_local(cls,path=BACKUP):
        require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<2048,
                'Cópia de iluminação local ausente ou diferente.')
        doc=json.loads(path.read_bytes())
        require(doc['version']==1,'Versão de iluminação local desconhecida.')
        item=cls(bytes.fromhex(doc['keys']),base64.b64decode(doc['blob'],validate=True),
                 doc['interval'],doc['count'],doc['sub'],doc['subinterval'])
        item.validate(replay=True)
        return item
    @classmethod
    def from_disk(cls,binding):
        folder=Path(os.environ.get('PROGRAMDATA',r'C:\ProgramData'))/'Lian-Li'/'L-Connect 3'/'slv3'/'config'
        path=folder/(binding.fan.hex()+'.effect')
        # Em instalação sem o aplicativo, o receptor ainda precisa reconhecer
        # exatamente o código da cena salva. Tracking.accept faz a conferência.
        if not path.exists():return cls.from_local()
        require(path.is_file() and not path.is_symlink() and path.resolve().parent==folder.resolve()
                and 0<path.stat().st_size<80000,'Efeito anterior da SL não encontrado. Confira a cor estática e o vínculo.')
        return cls.saved(json.loads(path.read_bytes()))

def packets(binding, effect, *, original=None):
    """Retorna dois blocos, cabeçalho e dados. Nunca aceita endereçamento em grupo."""
    require(type(binding) is Binding and type(effect) is Effect,'Dispositivo ou conteúdo inesperado.')
    effect.validate(replay=original is not None and original==effect)
    blocks=encode(binding,effect.scene())
    require(len(blocks)==2,'Pacote de luz excede a janela de transmissão.')
    return blocks

def validate_block(binding,block,effect,index,original=None):
    require(type(block) is tuple and len(block)==4 and index in (0,1)
            and all(type(f) is bytes and len(f)==64 and f[:4]==bytes((16,i,binding.channel,binding.slot))
                    for i,f in enumerate(block)),'Fragmentos de cor inconsistentes.')
    raw=b''.join(f[4:] for f in block)
    require(raw[:20]==RGB+binding.fan+binding.master+effect.key+bytes((index,2)) and
            block==packets(binding,effect,original=original)[index],'Somente o bloco RGB endereçado à SL é permitido.')
    return block
