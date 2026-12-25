"""Importação da imagem para a partida. Corte em pixels da fonte orientada."""
from __future__ import annotations
from dataclasses import dataclass,replace
from pathlib import Path
import hashlib,io,math,os,struct,subprocess,sys
from PIL import Image,ImageOps,UnidentifiedImageError
from . import arquivo as ar,idioma,partida_lcd as boot
from .framing import ROTATE

T=idioma.local
ROOT=Path(__file__).resolve().parent
LIMIT=128*1024*1024
PIXELS=89_000_000
OUTPUT=400
RASTER=('JPEG','PNG','WEBP','GIF','BMP','DIB','TIFF','AVIF','JPEG2000','ICO','ICNS','PSD','TGA','DDS','PPM','PCX',
        'QOI','XBM','XPM','SGI','SUN','BLP','DCX','PCD','GBR','IM','MSP','FTEX','PIXAR','CUR','FITS')
NAMES=('jpg jpeg jpe jfif mpo png apng webp gif bmp dib tif tiff avif avifs heic heif hif heifs jxl '
       'j2k j2c jp2 jpc jpf jpx jps jph ico cur icns psd tga targa dds pbm pgm ppm pnm pcx qoi sgi rgb '
       'xbm xpm ras blp dcx pcd gbr im msp ftx pxr fits fit svg svgz hdr pic pfm exr cr2 cr3 dng nef arw '
       'raw orf rw2 raf nrw pef srw').split()
FILTER=' '.join('*.'+e for e in NAMES)
WIC={
    "LumenImagem.deps.json": "c383fce41beb6b284b711220ef867012cec606fdd5524fcced00199d4d03902b",
    "LumenImagem.dll": "8947d7ae614d8f0ad376b18681a4b1582ae2680df78190e8cc25e4ec97ca485b",
    "LumenImagem.exe": "507dac6f239200095a3c5e7a182d3ef235821637d56fc2d63ad5047613af130f",
    "LumenImagem.runtimeconfig.json": "96bc2946dff8790400d652ec7f8de7bb043e954980d59470c112788b68a1fbd3"
}
def _helper(name):
    for filename,sha in WIC.items():
        p=ar.regular(ROOT/'bin'/filename)
        if ar.sha(ar.read(p,2_000_000))!=sha:raise ValueError()
    return str(ROOT/'bin'/name)

def _native(blob):
    # Usar WIC somente quando os leitores embutidos não reconhecem o conteúdo.
    data=struct.pack('<i',len(blob))+blob
    proc=subprocess.run([_helper('LumenImagem.exe'),'--imagem'],input=data,capture_output=True,timeout=18,
                        creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    stream=proc.stdout
    if len(stream)<12:raise ValueError()
    w,h,angle=struct.unpack_from('<iii',stream)
    if min(w,h)<1 or w*h>PIXELS or len(stream)!=12+w*h*4:raise ValueError()
    img=Image.frombytes('RGB',(w,h),memoryview(stream)[12:],'raw','BGRX')
    if angle>1:
        img.getexif()[274]=angle
        ImageOps.exif_transpose(img,in_place=True)
    return img

def _external(blob,filename):
    app=Path(sys.executable).with_name('python.exe')
    proc=subprocess.run([str(app),'-I','-B',str(ar.regular(ROOT/filename))],input=blob,capture_output=True,
                        timeout=25,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    return proc.stdout

def _hdr(blob):
    # Um único quadro binário. O decodificador não recebe caminhos ou protocolos externos.
    from . import media
    if blob.startswith(b'\x76\x2f\x31\x01'):
        proc=subprocess.run([media.ffmpeg(),'-hide_banner','-nostdin','-loglevel','error','-threads','2',
               '-protocol_whitelist','pipe','-f','exr_pipe','-i','pipe:0','-frames:v','1','-vf','format=rgb24',
               '-threads','1','-f','image2pipe','-vcodec','png','pipe:1'],input=blob,capture_output=True,
               timeout=14,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        return _open(proc.stdout)
    import cv2,numpy as np
    rgb=cv2.imdecode(np.frombuffer(blob,dtype=np.uint8),1)
    if rgb is None or rgb.shape[0]*rgb.shape[1]>PIXELS:raise ValueError()
    return Image.fromarray(cv2.cvtColor(rgb,cv2.COLOR_BGR2RGB))

def _open(blob):
    with Image.open(io.BytesIO(blob),formats=RASTER) as src:
        if src.width*src.height>PIXELS or max(src.size)>65535:
            # Arquivos JPEG muito grandes podem ser reduzidos no próprio decodificador.
            src.draft('RGB',tuple(max(1,v//2) for v in src.size))
        if src.width*src.height>PIXELS or max(src.size)>65535:raise OverflowError()
        if getattr(src,'default_image',False) and getattr(src,'n_frames',1)>1:src.seek(1)
        ImageOps.exif_transpose(src,in_place=True)
        if src.mode.startswith('I;16'):
            src=src.convert('I').point(lambda px:px*(1/257)).convert('L')
        if src.mode=='RGB':
            out=src.copy()
        elif src.mode in ('RGBA','LA','PA') or 'transparency' in src.info:
            rgba=src if src.mode=='RGBA' else src.convert('RGBA')
            out=Image.new('RGB',rgba.size)
            out.paste(rgba,mask=rgba.getchannel('A'))
        else:out=src.convert('RGB')
        profile=src.info.get('icc_profile')
        if profile and len(profile)<3_000_000:
            try:
                from PIL import ImageCms
                space=ImageCms.ImageCmsProfile(io.BytesIO(profile))
                out=ImageCms.profileToProfile(src if src.mode=='CMYK' else out,space,
                            ImageCms.createProfile('sRGB'),outputMode='RGB')
            except (OSError,ValueError,TypeError,ImageCms.PyCMSError):pass
        out.info.clear()
        return out

def read_image(path):
    bad=T('Não foi possível abrir a imagem. Verifique o arquivo ou o codec do Windows.',
          'Could not open this image. Check the file or the Windows codec.',
          'Impossible d’ouvrir cette image. Vérifiez le fichier ou le codec Windows.')
    large=T('Escolha uma imagem de até 128 MB e 89 megapixels.',
            'Choose an image up to 128 MB and 89 megapixels.',
            'Choisissez une image de 128 Mo et 89 mégapixels maximum.')
    try:
        p=Path(path).absolute()
        if not p.is_file():raise ValueError()
        if p.stat().st_size>LIMIT:raise OverflowError()
        with p.open('rb') as f:raw=f.read(LIMIT+1)
        if len(raw)>LIMIT:raise OverflowError()
        head=raw[:4096].lstrip(b'\xef\xbb\xbf \t\r\n')
        if head.startswith(b'\x1f\x8b') or head.startswith(b'<') and b'<svg' in head.lower():
            raw=_external(raw,'vetor_boot.py')
        elif head.startswith((b'#?RADIANCE',b'#?RGBE',b'PF\n',b'Pf\n',b'PF\r',b'Pf\r',b'v/1\x01')):
            return _hdr(raw)
        elif raw.startswith((b'\xff\x0a',b'\0\0\0\x0cJXL \r\n\x87\n')):
            from . import jxl_boot
            raw=jxl_boot.convert(raw)
        elif p.suffix.lower() in ('.dng','.nef','.nrw','.arw','.cr2','.cr3','.rw2','.raf','.raw','.pef','.orf','.srw'):
            try:return _native(raw)
            except (ValueError,OSError,subprocess.SubprocessError):pass
        try:return _open(raw)
        except UnidentifiedImageError:return _native(raw)
    except (OverflowError,Image.DecompressionBombError) as exc:raise ValueError(large) from exc
    except (OSError,TypeError,ValueError,RuntimeError,SyntaxError,KeyError,IndexError,struct.error,subprocess.SubprocessError) as exc:
        raise ValueError(bad) from exc

@dataclass(frozen=True,slots=True)
class Square:
    w:int
    h:int
    x:int
    y:int
    side:int
    turn:int=0
    def __post_init__(self):
        if (min(self.x,self.y)<0 or not 1<=self.side<=min(self.w-self.x,self.h-self.y)
                or self.turn not in range(4)):raise ValueError('Recorte fora da imagem.')
    @classmethod
    def full(cls,w,h,turn=0):
        s=min(w,h)
        return cls(w,h,(w-s)//2,(h-s)//2,s,turn)
    def rotate(self):
        return Square(self.h,self.w,self.h-self.y-self.side,self.x,self.side,(self.turn+1)%4)
    def move(self,x,y):
        return replace(self,x=min(self.w-self.side,max(0,round(x))),y=min(self.h-self.side,max(0,round(y))))
    def resize(self,side,at=None):
        s=min(min(self.w,self.h),max(1,round(side)))
        fx,fy=(.5,.5) if at is None else tuple(min(1.,max(0.,v)) for v in at)
        x=round(self.x+(self.side-s)*fx)
        y=round(self.y+(self.side-s)*fy)
        return replace(self,x=min(self.w-s,max(0,x)),y=min(self.h-s,max(0,y)),side=s)
    def corner(self,key,dx,dy):
        # O vértice oposto fica preso. Projetar o arraste na diagonal correspondente.
        l='w' in key
        t='n' in key
        ax=self.x+(self.side if l else 0)
        ay=self.y+(self.side if t else 0)
        limit=min(ax if l else self.w-ax,ay if t else self.h-ay)
        ux,uy=(-dx if l else dx),(-dy if t else dy)
        delta=max((ux,uy),key=abs)
        s=max(1,min(limit,round(self.side+delta)))
        return replace(self,x=ax-s if l else ax,y=ay-s if t else ay,side=s)
    def bounds(self):
        base=self
        while base.turn:base=base.rotate()
        return (base.x,base.y,base.x+base.side,base.y+base.side)
    def extract(self,img):
        if img.size!=((self.h,self.w) if self.turn%2 else (self.w,self.h)):raise ValueError('Imagem alterada.')
        # Cortar primeiro impede que a interpolação misture pixels externos à seleção.
        result=img.crop(self.bounds())
        if self.side!=OUTPUT:
            result=result.resize((OUTPUT,OUTPUT),Image.Resampling.LANCZOS,reducing_gap=3.)
        if self.turn:result=result.transpose(ROTATE[self.turn])
        result.info.clear()
        return result

@dataclass(slots=True)
class Source:
    original:Image.Image
    small:Image.Image
    path:Path|None
    @classmethod
    def create(cls,image,path=None):
        if image.mode!='RGB':raise ValueError('RGB')
        w,h=image.size
        proxy=image
        if max(w,h)>1800:
            proxy=image.resize((max(1,round(1800*w/max(w,h))),max(1,round(1800*h/max(w,h)))),
                               Image.Resampling.LANCZOS,reducing_gap=2.)
        return cls(image,proxy,Path(path).absolute() if path else None)
    def preview(self,cut,n):
        if cut.side<=1100:
            im=self.original.crop(cut.bounds()).resize((n,n),Image.Resampling.BILINEAR)
        else:
            x,y,r,b=cut.bounds()
            sx=self.small.width/self.original.width
            sy=self.small.height/self.original.height
            box=(x*sx,y*sy,min(self.small.width,r*sx),min(self.small.height,b*sy))
            im=self.small.resize((n,n),Image.Resampling.BILINEAR,box=box)
        return im.transpose(ROTATE[cut.turn]) if cut.turn else im

def open_source(path):
    return Source.create(read_image(path),path)

def reopen(path,cut):
    source=open_source(path)
    if source.original.size!=((cut.h,cut.w) if cut.turn%2 else (cut.w,cut.h)):
        cut=None
    return source,cut

def last_path():
    return boot.folder()/'recorte-400.png'

def _png(image):
    if image.size!=(OUTPUT,OUTPUT) or image.mode!='RGB':raise ValueError('400 × 400')
    data=io.BytesIO()
    clean=Image.frombytes('RGB',image.size,image.tobytes())
    clean.save(data,format='PNG',compress_level=3)
    return data.getvalue()

def last():
    try:
        data=ar.read(last_path(),600_000)
        with Image.open(io.BytesIO(data),formats=('PNG',)) as f:
            if f.mode=='RGB' and f.size==(OUTPUT,OUTPUT):return f.copy()
    except (ValueError,OSError,Image.DecompressionBombError):pass
    return None

def protect(path,original=None):
    target=Path(path).absolute()
    if target.suffix.lower() not in ('.jpeg','.jpg','.png'):
        raise ValueError(T('Escolha JPG ou PNG.','Choose JPG or PNG.','Choisissez JPG ou PNG.'))
    if (original is not None and (target.resolve()==Path(original).resolve() or
            target.exists() and Path(original).exists() and target.samefile(original))) or target.resolve().is_relative_to(boot.folder().resolve()):
        raise ValueError(T('Escolha outro nome para preservar o original.','Choose another name to keep the original.',
                           'Choisissez un autre nom pour préserver l’original.'))
    return ar.regular(target)

def save_image(image,path=None,original=None):
    target=last_path() if path is None else protect(path,original)
    if target.suffix.lower()=='.png':blob=_png(image)
    else:blob=boot.prepare(image).jpeg
    if original and target.exists() and Path(original).exists() and target.samefile(original):
        raise ValueError(T('Importe uma cópia deste arquivo.','Import a copy of this file.',
                           'Importez une copie de ce fichier.'))
    ar.durable(target,blob)
    if ar.read(target,600_000)!=blob:raise OSError()
    return target
