"""Coordenadas da área visível, relativas ao arquivo já orientado pelo EXIF."""
from dataclasses import dataclass,replace
import math
from PIL import Image,ImageOps

MAX_TIME=90
ROTATE=(None,Image.Transpose.ROTATE_270,Image.Transpose.ROTATE_180,Image.Transpose.ROTATE_90)
SPIN=('',',transpose=clock',',hflip,vflip',',transpose=cclock')

def clamp(n):return min(1.,max(0.,n))

@dataclass(frozen=True)
class Crop:
    fit:int=0
    angle:int=0
    zoom:float=1.
    x:float=.5
    y:float=.5
    start:float=0.
    length:float=MAX_TIME

    def __post_init__(self):
        if (type(self.fit)!=int or self.fit not in (0,1) or type(self.angle)!=int or self.angle not in range(4)
                or not all(type(v) in (float,int) and math.isfinite(v) for v in (self.zoom,self.x,self.y,self.start,self.length))
                or not (1<=self.zoom<=8 and 0<=self.x<=1 and 0<=self.y<=1)):
            raise ValueError('Confira a rotação e o enquadramento.')
        if not (0<=self.start<=86400 and .1<=self.length<=MAX_TIME):
            raise ValueError('Início entre 0 e 86.400 s. Duração de 0,1 a 90 s.')

    def stamp(self):
        # O mesmo recorte na mesma mídia continua sendo reconhecido como repetido.
        x,y,z=(.5,.5,1.) if self.fit else (self.x,self.y,self.zoom)
        if (x,y,z,self.start,self.length)==(.5,.5,1.,0.,MAX_TIME):return b''
        return ('SL2/'+('/'.join(f'{v:.6f}' for v in (x,y,z,self.start,self.length)))).encode('ascii')

    def box(self,size):
        w,h=size
        s=min(w,h)/self.zoom
        x=(w-s)*self.x
        y=(h-s)*self.y
        return x,y,min(w,x+s),min(h,y+s)

    def picture(self,im,size=400):
        if self.fit:
            out=ImageOps.pad(im,(size,size),method=Image.Resampling.LANCZOS,color='black')
        else:
            out=im.resize((size,size),Image.Resampling.LANCZOS,box=self.box(im.size))
        return out.transpose(ROTATE[self.angle]) if self.angle else out

    def move(self,size,dx,dy):
        # dx e dy são frações da janela. A rotação visual vem depois do corte.
        if self.fit:return self
        w,h=size
        for _ in range(self.angle):dx,dy=dy,-dx
        s=min(w,h)/self.zoom
        return replace(self,x=clamp(self.x-dx*s/(w-s)) if w>s else .5,
                            y=clamp(self.y-dy*s/(h-s)) if h>s else .5)

    def magnify(self,size,z):
        x,y,x1,y1=self.box(size)
        w,h=size
        z=min(8.,max(1.,z))
        s=min(w,h)/z
        return replace(self,zoom=z,x=clamp((x+x1-s)/(2*(w-s))) if w>s else .5,
                       y=clamp((y+y1-s)/(2*(h-s))) if h>s else .5)

    def video_filter(self):
        if self.fit:
            area='scale=400:400:force_original_aspect_ratio=decrease:reset_sar=1:flags=lanczos,pad=400:400:(ow-iw)/2:(oh-ih)/2:black'
        else:
            # Recortar antes de reduzir evita ampliação intermediária em vídeos altos.
            z=f'{self.zoom:.6f}'
            area=(f"crop=w='max(1,round(min(iw,ih/max(sar,0.001))/{z}))':"
                  f"h='max(1,round(min(ih,iw*if(sar,sar,1))/{z}))':"
                  f"x='(iw-ow)*{self.x:.6f}':y='(ih-oh)*{self.y:.6f}':exact=1,"
                  "scale=400:400:flags=lanczos")
        return area+',setsar=1'+SPIN[self.angle]

def source_rgb(im):
    converted=ImageOps.exif_transpose(im)
    if converted.mode!='RGB':
        alpha=converted.convert('RGBA')
        converted=Image.new('RGB',alpha.size,(0,0,0))
        converted.paste(alpha,mask=alpha.getchannel('A'))
    return converted
