"""Retrato opcional. Só a miniatura normalizada do aniversário entra na biblioteca."""
from __future__ import annotations
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import base64,binascii
from PIL import Image,ImageOps,ImageDraw,ImageChops

MAX_DATA=110000
SAFE=('PNG','JPEG','WEBP','BMP')
def load(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>32*1024**2:raise ValueError('Escolha uma foto de até 32 MB.')
    try:
        with Image.open(p,formats=SAFE) as im:
            if min(im.size)<12 or im.width*im.height>36_000_000:raise ValueError('Use uma foto com até 36 megapixels.')
            if im.format=='JPEG':im.draft('RGB',(800,800))
            sample=ImageOps.exif_transpose(im).convert('RGBA')
        if not sample.getbbox():raise ValueError('A imagem está vazia.')
        sample=sample.crop(sample.getbbox())
        sample.thumbnail((420,420),Image.Resampling.LANCZOS)
        sample.info.clear()
        for q in (90,76,58,44):
            stream=BytesIO()
            sample.save(stream,'WEBP',quality=q,method=3)
            result=base64.b64encode(stream.getvalue()).decode('ascii')
            if len(result)<=MAX_DATA:
                decode(result)
                return result
        raise ValueError('A foto é muito complexa. Escolha um recorte menor.')
    except (OSError,Image.DecompressionBombError,EOFError,SyntaxError) as exc:
        raise ValueError('Abra uma foto PNG, JPG, WebP ou BMP válida.') from exc

@lru_cache(maxsize=20)
def decode(text):
    try:
        if len(text)>MAX_DATA:raise ValueError()
        raw=base64.b64decode(text,validate=True)
        if raw[:4]!=b'RIFF' or raw[8:12]!=b'WEBP' or int.from_bytes(raw[4:8],'little')+8!=len(raw):raise ValueError()
        with Image.open(BytesIO(raw),formats=('WEBP',)) as img:
            if max(img.size)>420 or getattr(img,'n_frames',1)!=1:raise ValueError()
            dst=img.convert('RGBA')
            if not dst.getbbox():raise ValueError()
            return dst
    except (ValueError,binascii.Error,EOFError,SyntaxError,Image.DecompressionBombError,OSError) as exc:
        raise ValueError('Não foi possível ler o retrato de aniversário.') from exc

@lru_cache(maxsize=8)
def circle(n):
    v=Image.new('L',(3*n,3*n))
    ImageDraw.Draw(v).ellipse((0,0,n*3-1,n*3-1),fill=255)
    return v.resize((n,n),Image.Resampling.LANCZOS)

@lru_cache(maxsize=12)
def build(text,round_,n,zoom,x,y):
    base=decode(text)
    cutout=not round_ and base.getchannel('A').getextrema()[0]<220
    scale=n*zoom*.01/(max(base.size) if cutout else min(base.size))
    # Recortar só a região de interesse antes da amostragem, inclusive em panoramas.
    side=n/scale
    x0=(base.width-side)*x*.01
    y0=(base.height-side)*y*.01
    dest=base.transform((n,n),Image.Transform.EXTENT,(x0,y0,x0+side,y0+side),Image.Resampling.BICUBIC)
    if not cutout:dest.putalpha(ImageChops.multiply(circle(n),dest.getchannel('A')))
    return dest,cutout

@lru_cache(maxsize=10)
def classic_pose(jumping):
    from .vivaz import shell
    im=shell(('#733072','#ffb03d','#ffe492')).copy()
    draw=ImageDraw.Draw(im)
    draw.ellipse((35,64,163,140),'#161837','#ffd77b',width=3)
    draw.polygon(((70,45),(66,19),(87,28),(99,6),(111,28),(132,19),(126,45)),'#ffc038')
    for s in (-1,1):
        cx=99+s*31
        if jumping:draw.arc((cx-11,90,cx+11,115),180,360,'#ffecb6',5)
        else:draw.ellipse((cx-6,87,cx+6,111),'#fff4c6')
        draw.ellipse((cx-8,115,cx+8,120),'#ff808c')
    draw.arc((86,104,112,123),5,175,'#ffd77b',4)
    return im

@lru_cache(maxsize=12)
def buddy(look,joy,n):
    from . import luna,coreografia as cg
    if look=='Clássica':return classic_pose(joy).resize((n,n),Image.Resampling.LANCZOS)
    return luna.sprite(look,cg.JOY if joy else cg.CUP,n)

def celebration(d,skin,t,n):
    if not d.get('pet'):return (*frame(d,n),0)
    # O salto acompanha o instante em que as velas soltam confetes.
    from . import coreografia as cg
    phase=t%6.4
    leap=max(cg.jump(phase,2.52,.83),cg.jump(phase,3.35,.59)*.66,cg.jump(phase,5.24,.70)*.81)
    return buddy(skin or 'Lobo',leap>.035,n-7),True,round(leap*11)

def frame(d,n):
    if not d['photo']:return None,False
    return build(d['photo'],d['round'],n,d['zoom'],d['x'],d['y'])
