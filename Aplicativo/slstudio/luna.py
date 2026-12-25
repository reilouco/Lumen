"""Luna. A pose é uma célula da folha de sprites. Partículas, acessórios e luz têm movimento próprio."""
from __future__ import annotations
from functools import lru_cache
from math import sin,cos,pi,tau
from pathlib import Path
from PIL import Image
from .dials import mix,point,WHITE,GOLD
from .organismo import MOODS
from . import idioma
from . import coreografia as cg
from .vivaz import ambient,comet,ellipse,pill,wing,INK

NAMES=('Guerreira','Arqueira','Mago','Clériga','Ladina','Invocadora',
       'Paladino','Ninja','Tempestade','Dragão','Inventor','Lobo','Clássica')
ACCENTS=('#75b7ff','#55e8b3','#ae89ff','#ff9fb2','#e085f7','#ffab5d',
         '#79baff','#fa776f','#3dd9db','#ff744e','#e7b864','#ac99ff','#61e1d5')
@lru_cache(maxsize=2)
def _load(sheet):
    path=Path(__file__).with_name(f'{sheet}.png')
    with Image.open(path) as im:
        if im.size!=(1536,1024):raise ValueError('Folha de personagens inválida.')
        return im.convert('RGBA')
@lru_cache(maxsize=56)
def sprite(skin,pose=0,size=252,side=1):
    """Recorte em memória de uma célula completa. A fonte continua intacta."""
    i=NAMES.index(skin)
    if i>=12:raise ValueError('Use o desenho vetorial da skin original.')
    if side<0:return sprite(skin,pose,size).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if pose>=3:
        key=cg.POSES[pose]
        cuts=cg.ATLAS[key]
        row,col=divmod(i,4)
        xs=(0,*cuts[1+row],1536)
        ys=(0,*cuts[0],1024)
        tile=_load('gesto-'+key).crop((xs[col],ys[row],xs[col+1],ys[row+1]))
    else:
        sheet=3*(i//6)+pose
        cell=i%6
        split=500 if sheet in (0,5) else 512
        x=512*(cell%3)
        tile=_load('chibi-'+str(sheet)).crop((x,0 if cell<3 else split,x+512,split if cell<3 else 1024))
    if pose==cg.FLY:
        # A margem tem um véu claro semitransparente. A máscara de cobertura
        # só entra na composição do LCD e é reutilizada nas próximas passagens.
        tile.putalpha(tile.getchannel('A').point([max(0,min(255,(n-136)*3)) for n in range(256)]))
    box=tile.getchannel('A').point([0 if n<96 else 255 for n in range(256)]).getbbox()
    if box:tile=tile.crop(box)
    scale=size/max(tile.size)
    return tile.resize((max(1,round(tile.width*scale)),max(1,round(tile.height*scale))),Image.Resampling.LANCZOS)
def pose_at(mood,t,kick=0.):
    return cg.move(mood,t,kick).pose
def _halo(f,x,y,b,t,colors):
    a,m,c=colors;d=f.d
    if b.outfit==3:
        for i in (-1,1):wing(f,x-44*i,y+30,i,t,colors)
    if b.outfit==4:
        ellipse(d,x,y+34,146,46,None,m,2)
def _accent(f,x,y,t,b,a,c):
    if b.outfit==4:
        theta=t*2.35
        f.circle(x+146*cos(theta),y+34+46*sin(theta),6,WHITE)
        f.star(x-146*cos(theta),y+34-46*sin(theta),10,c,theta*50)
    if b.outfit in (1,2):
        sx=x-111;sy=y-40+6*sin(3*t)
        f.circle(sx,sy,19,INK);f.circle(sx,sy,17,a)
        f.circle(sx,sy,15,'#151931')
        if b.outfit==2:
            f.d.polygon([(sx-10,sy-5),(sx-4,sy-1),(sx,sy-10),(sx+4,sy-1),(sx+10,sy-5),
                         (sx+7,sy+6),(sx-7,sy+6)],GOLD)
            f.d.line((sx-6,sy+8,sx+6,sy+8),GOLD,2)
        else:
            f.d.arc((sx-8,sy-9,sx+8,sy+3),0,180,'#ff746f',6)
            f.d.line((sx+3,sy+1,sx+2,sy+8,sx+7,sy+10),'#ffb56e',4)

def draw(f,v):
    b=v.buddy
    skin=v.config.get('skin','Lobo')
    # Começar cada reação no primeiro gesto sem mexer no relógio das outras cenas.
    identity=(skin,b.mood,v.action.key if v.action else None)
    if getattr(f,'buddy_id',identity)!=identity or f.t<getattr(f,'buddy_since',0):
        f.buddy_since=f.t
    f.buddy_id=identity
    since=getattr(f,'buddy_since',0.)
    if skin=='Clássica':
        from .vivaz import classic
        return classic(f,v)
    i=NAMES.index(skin)
    t=(f.t-since)*{'Sereno':.7,'Brincalhão':1.26,'Noturno':.82}.get(b.persona,1.)
    mood=b.mood
    fx=getattr(f.v,'music',None)
    kick=fx[0] if fx and mood=='music' else 0.
    a,mid,c=b.colors
    mid=mix(mid,ACCENTS[i],.62);a=mix(a,ACCENTS[i],.36);c=mix(c,WHITE,.38)
    if mood=='music' and v.song.playing:a,mid,c=v.song.palette
    if mood=='sleep':a,mid,c=('#242c67','#757aca','#e2d9ff')
    if mood=='warm':a,mid,c=('#910c2e','#e85841','#ffe8a7')
    if mood=='prize':a,mid,c=('#693089','#fd8b52','#ffe8a7')
    if mood=='sky':a,mid,c=('#2a1d6e','#664ceb','#74f5ff')
    if mood=='bye':a,mid,c=('#56254d','#db7885','#ffdfa0')
    if mood=='play':a,mid,c=('#362179','#52c6ff','#78ffd3')
    motion=cg.move(mood,t,kick)
    colors=(a,mid,c)
    cg.scenery(f,t,mood,motion,colors,kick)
    if f.px:
        for side,k in ((-1,6),(1,26)):f.glow(200+side*149,190,69,mix(INK,f.px[k],.17))
    pose=motion.pose
    side=motion.side
    if mood=='music' and i in (5,11):side=1
    picture=sprite(skin,pose,cg.SIZES[pose],side)
    x=motion.x
    y=motion.y if mood=='sky' else motion.y-picture.height//2
    _halo(f,x,y,b,t,colors)
    f.im.paste(picture,(x-picture.width//2,y-picture.height//2),picture)
    cg.motifs(f,t,mood,motion,colors,kick)
    _accent(f,x,y,t,b,mid,c)
    title={'hello':'Olá!','bye':'Até logo','prize':'Nível '+str(b.level),'sky':'Faça um pedido'}.get(mood,idioma.verbatim(b.name))
    if v.action and v.action.rule['message']:title=idioma.verbatim(v.action.rule['message'])
    f.text(200,40,title,26,WHITE,'ui',193)
    if v.config['level']:
        status=idioma.verbatim(idioma.local('NV. ','LV. ','NIV. ')+str(b.level)+'   ·   '+idioma.tr(MOODS[mood]).upper())
        f.text(200,332,status,18,mix(c,WHITE,.6),'ui',228)
        pill(f,200,355,124,6,mix(INK,mid,.39))
        w=max(6,round(124*b.fraction))
        pill(f,138+w/2,355,w,6,c)
    else:f.text(200,337,MOODS[mood],21,mix(c,WHITE,.7),'ui',216)
