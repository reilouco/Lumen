"""Luna, reprodução do Spotify e ilustrações de eventos. Produção local a 400 × 400."""
from __future__ import annotations
from functools import lru_cache
import math,time
from math import sin,cos,tau,pi
from PIL import Image,ImageDraw,ImageOps
from .dials import mix,point,WHITE,GOLD,ICE,disk_mask
from .organismo import MOODS
from . import idioma
from . import aurora

INK='#070d1d'
def pill(f,x,y,w,h,color,edge=None):
    f.d.rounded_rectangle((x-w/2,y-h/2,x+w/2,y+h/2),radius=h/2,fill=color,outline=edge,width=1)
def ellipse(d,x,y,rx,ry,c,edge=None,width=1):
    d.ellipse((round(x-rx),round(y-ry),round(x+rx),round(y+ry)),fill=c,outline=edge,width=width)
def stars(f,count,palette,t):
    for i in range(count):
        radius=60+((i*33.53+13*t)%144)
        x,y=point(i*137.5+t*3,radius)
        pulse=.5+.5*sin(i*3+t*2)
        c=mix(INK,palette[i%3],.22+.58*pulse)
        if i%7:f.circle(x,y,.8+pulse,c)
        else:f.star(x,y,3+pulse*3,c,i+t*12)
def comet(f,theta,rr,shade):
    for i in range(18,-1,-1):
        a=theta-1.6*i
        f.dot(a,rr,1+2.6*(1-i/18),mix(INK,shade,(1-i/18)**1.5))
    x,y=point(theta,rr)
    f.star(x,y,8,WHITE,18)
def ambient(f,tones,t):
    a,b,c=tones
    f.surface(mix(INK,a,.41),INK)
    f.glow(105+25*sin(t*.4),180,155,mix(INK,b,.32))
    f.glow(299,235+30*cos(t*.7),125,mix(INK,c,.24))
    stars(f,47,tones,t)
    f.arc(191,0,360,mix(INK,b,.20),2)
    comet(f,22*t,190,c)
    comet(f,22*t+180,190,b)

@lru_cache(12)
def shell(tones):
    """Corpo translúcido com volume. Recalculado só na troca de paleta."""
    a,b,c=tones
    size=396
    mask=Image.new('L',(size,size),0)
    pts=[]
    for i in range(168):
        q=tau*i/168
        x=198+169*cos(q)*(1+.088*sin(q))
        y=198+151*sin(q)-13*math.cos(2*q)+6*math.cos(4*q)
        pts.append((x,y))
    p=ImageDraw.Draw(mask)
    p.polygon(pts,255)
    raw=Image.radial_gradient('L').resize((size+54,size+86)).crop((54,86,size+54,size+86))
    im=ImageOps.colorize(raw,mix(c,'#ffffff',.72),a,b,blackpoint=0,whitepoint=172,midpoint=101)
    dr=ImageDraw.Draw(im)
    dr.line(pts+[pts[0]],mix(b,WHITE,.76),5,joint='curve')
    # Reflexos e pequenas marcas nas laterais.
    dr.arc((47,67,355,318),201,240,mix(WHITE,c,.26),9)
    ellipse(dr,146,69,9,5,WHITE)
    for side in (-1,1):
        for j in range(3):
            ellipse(dr,198+side*(134-j*7),216+j*19,5-j,5-j,mix(b,c,.55))
    im.putalpha(mask)
    return im.resize((198,198),Image.Resampling.LANCZOS)
def wing(f,x,y,side,t,tone):
    glimmer=sin(t*3.1)
    tip=x+side*(104+6*glimmer)
    d=f.d
    d.polygon([(x+42*side,y-37),(tip,y-76+glimmer*14),(tip-9*side,y-33),(x+side*72,y-10)],fill=tone[0])
    d.line([(x+52*side,y-42),(tip,y-76+glimmer*14),(tip-9*side,y-33)],fill=tone[2],width=3)
    for j in range(3):
        qx=x+side*(65+13*j)
        qy=y-39-j*7+glimmer*9
        ellipse(d,qx,qy,4,7,mix(tone[1],WHITE,j*.31))
def limb(f,x,y,rad,base,highlight):
    f.circle(x,y,rad+1,base)
    f.circle(x-1,y-2,rad-1,highlight)
    f.circle(x-3,y-4,rad*.28,WHITE)
def lumi(f,v):
    from .luna import draw
    try:draw(f,v)
    except (OSError,ValueError):classic(f,v)
def classic(f,v):
    b=v.buddy
    persona=b.persona
    t=(f.t-getattr(f,'buddy_since',0.))*{'Sereno':.68,'Brincalhão':1.32,'Noturno':.82}.get(persona,1.)
    mood=b.mood
    nap=mood in ('sleep','bye')
    hi=mood in ('hello','prize')
    music=mood=='music'
    fx=getattr(f.v,'music',None)
    kick=fx[0] if fx and music else 0
    base=b.colors
    if music and v.song.playing:base=v.song.palette
    if mood=='warm':base=aurora.PALETTES['Solar']
    if nap:base=aurora.PALETTES['Noite']
    if mood=='prize':base=aurora.PALETTES['Ouro']
    a,mid,c=base
    from . import coreografia as cg
    move=cg.move(mood,t,kick)
    cg.scenery(f,t,mood,move,base,kick)
    d=f.d
    # Luz ambiente da fan, lida nos lados reais.
    if f.px:
        for i,k in ((-1,6),(1,26)):
            f.glow(200+145*i,190,67,mix(INK,f.px[k],.25))
    speed=.94 if nap else 3.8 if music else 2.2
    x=move.x
    y=move.y if mood=='sky' else move.y-103
    if mood=='bye' and move.pose==cg.BOW:y+=9
    if mood=='music' and move.pose==cg.DOWN:y+=8
    # Sombra, pés, cauda e barbatanas com movimentos independentes.
    for sign in (-1,1):
        if b.outfit==3:wing(f,x-13*sign,y+33,sign,t,base)
        limb(f,x+36*sign,y+66+4*sin(2*t+sign),13,a,mid)
        for j in range(3):
            xx=x+sign*(89+9*sin(t*2.3+j*.65)-j*1.5)
            yy=y-26+j*19+3*cos(t*2+j)
            ellipse(d,xx,yy,12-j,10-j,a,c)
            ellipse(d,xx,yy-2,8-j,6-j,mid)
    # Antenas luminosas.
    for sign in (-1,1):
        dx=sign*(47+6*sin(2.4*t))
        tip=(x+dx,y-88+4*cos(2*t+sign))
        d.line([(x+sign*25,y-48),(x+dx*.7,y-76),tip],mid,4,joint='curve')
        f.glow(*tip,19,mid)
        f.circle(*tip,5,c);f.circle(tip[0]-1,tip[1]-1,2,WHITE)
    if b.outfit==4:
        ellipse(d,x,y,127,41,None,c,2)
    body=shell(base);f.im.paste(body,(x-99,y-99),body)
    if b.outfit==1 and not nap:
        d.polygon([(x+13,y+54),(x+84,y+49+4*sin(5*t)),(x+73,y+63),(x+81,y+74),(x+12,y+67)],GOLD)
        d.arc((x-62,y-2,x+62,y+70),18,162,'#f89857',12)
    if b.outfit==2 or mood=='prize':
        d.polygon([(x-24,y-55),(x-30,y-81),(x-11,y-70),(x,y-92),(x+12,y-70),(x+30,y-81),(x+24,y-55)],'#ffc056')
        d.line((x-22,y-56,x+22,y-56),'#ffdf87',5);f.star(x,y-69,10,WHITE)
    # O visor e as pálpebras acompanham a inclinação da cabeça.
    ellipse(d,x,y+5,65,41,mix(a,INK,.79),mix(c,WHITE,.43),2)
    ellipse(d,x,y+3,62,38,'#0b1429')
    if music:
        d.arc((x-87,y-73,x+87,y+85),180,360,'#32334f',10)
        d.arc((x-87,y-73,x+87,y+85),180,360,c,3)
    blink=(t%4.77)
    for sign in (-1,1):
        ex=x+sign*29+int(3*sin(t*1.5))
        ey=y+2+int(2*cos(t*2))
        if nap or .12<=blink<=.23:d.arc((ex-10,ey-6,ex+10,ey+7),6,174,c,4)
        elif hi:
            d.arc((ex-10,ey-7,ex+10,ey+10),188,352,c,4)
        elif mood=='play':
            d.line((ex-sign*10,ey-3,ex+sign*10,ey-8),c,5);ellipse(d,ex,ey+4,5,7,WHITE)
        else:
            pill(f,ex,ey,14,24,c)
            ellipse(d,ex-2,ey-6,4,5,WHITE)
        ellipse(d,x+sign*43,y+16,7,3,'#ec86a1')
        if music:
            pill(f,x+sign*82,y+6,21,50,'#182443',c)
            pill(f,x+sign*85,y+4,7,28+10*kick,c)
        if mood=='warm':
            f.circle(x+sign*46,y-17,3,ICE)
            d.polygon([(x+sign*46,y-25),(x+sign*46-3,y-17),(x+sign*46+3,y-17)],ICE)
        hand=35+6*sin(t*2.+sign)
        if mood=='music':hand=-31 if move.pose==cg.POINT and sign==move.side else 27+20*cos(t*6.53+sign*1.6)
        elif mood=='hello' and sign==1:hand=-19+16*sin(8*t)
        elif mood=='prize':hand=-45+9*cos(t*5)
        elif mood=='sky':hand=-37 if sign==1 else 47
        elif mood=='calm' and sign==-move.side:hand=-3+7*sin(t*4)
        elif mood=='bye' and move.pose==cg.WAVE and sign==1:hand=-24+8*sin(t*7)
        limb(f,x+79*sign,y+hand,11,a,c)
    if music or mood=='warm':ellipse(d,x,y+18,5,4+4*kick,c)
    else:d.arc((x-8,y+7,x+8,y+19),4,176,c,3)
    if mood=='play':
        pill(f,x,y+59,87,27,'#111a31',c)
        d.line((x-28,y+59,x-14,y+59),WHITE,4);d.line((x-21,y+52,x-21,y+66),WHITE,4)
        f.circle(x+24,y+55,4,GOLD);f.circle(x+14,y+62,4,mid)
    if mood=='calm' and move.pose==cg.LENS:
        u=x-32*move.side
        f.d.line((u-17*move.side,y+19,u-42*move.side,y+42),GOLD,6)
        f.circle(u,y,26,GOLD,4);f.arc(20,295,352,WHITE,2,u,y)
    cg.motifs(f,t,mood,move,base,kick)
    title={'hello':'Olá!','bye':'Até logo','prize':'Nível '+str(b.level),'sky':'Faça um pedido'}.get(mood,idioma.verbatim(b.name))
    if v.action and v.action.rule['message']:title=idioma.verbatim(v.action.rule['message'])
    f.text(200,59,title,28,WHITE,'ui',222)
    if v.config['level']:
        status='NÍVEL '+str(b.level)+'   ·   '+MOODS[mood].upper()
        f.text(200,320,status,19,mix(c,WHITE,.6),'ui',256)
        pill(f,200,348,130,6,mix(INK,mid,.28))
        wid=max(6,round(130*b.fraction))
        pill(f,135+wid/2,348,wid,6,c)
    else:f.text(200,322,MOODS[mood],23,mix(c,WHITE,.66),'ui',220)


def timecode(v):
    secs=max(0,int(v));h,sec=divmod(secs,3600);m,s=divmod(sec,60)
    return (f'{h}:{m:02d}' if h else str(m))+f':{s:02d}'
@lru_cache(12)
def disk(size,rounding):
    mask=Image.new('L',(size*2,size*2),0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,size*2-1,size*2-1),radius=rounding*2,fill=255)
    return mask.resize((size,size),Image.Resampling.LANCZOS)
def cover(f,art,x,y,dim,radius):
    key=(id(art),dim)
    cached=getattr(f,'vinyl_cover',None)
    if cached is None or cached[0]!=key or cached[1] is not art:
        f.vinyl_cover=cached=(key,art,art.resize((dim,dim),Image.Resampling.LANCZOS))
    f.im.paste(cached[2],(round(x-dim/2),round(y-dim/2)),disk(dim,radius))
def shorten(text,n):
    text=idioma.tr(text)
    if len(text)<=n:return text
    return idioma.verbatim(text[:n-1].rstrip()+'…')
def note(f,x,y,c):
    f.d.line([(x-13,y+15),(x-13,y-17),(x+18,y-23),(x+18,y+10)],fill=c,width=6,joint='curve')
    f.d.line((x-13,y-12,x+18,y-18),c,5)
    ellipse(f.d,x-20,y+17,10,7,c)
    ellipse(f.d,x+11,y+12,10,7,c)
def player(f,v):
    s=v.song
    cfg=v.config
    audio=getattr(f.v,'music',None)
    kick,bands=audio[:2] if audio and s.playing and cfg['audio'] else (0,(0.,)*32)
    palette=s.palette if cfg['cover'] else aurora.PALETTES['Jade']
    if audio and audio[2].get('tones') and s.playing:palette=audio[2]['tones']
    a,b,c=palette
    bg=mix(INK,a,.19)
    t=f.t
    f.surface(mix(INK,a,.5),'#050914')
    f.glow(244,152,152,mix(INK,b,.36))
    art=s.cover if cfg['cover'] else None
    d=f.d
    now=time.monotonic()
    t0=s.position(now) if s.state in (1,2) else None
    mode=cfg['style']
    x=200;y=154
    label='TOCANDO' if s.playing else 'PAUSA' if s.state==1 else 'SPOTIFY'
    if not cfg['spotify'] or not cfg['enabled']:label='SPOTIFY'
    f.text(200,43,label,17,mix(c,WHITE,.6),'ui',175)
    for i in range(-2,3):
        q=math.floor(3+8*abs(sin(t*3+i*1.6))*(.5+kick)) if s.playing else 3
        for sign in (-1,1):
            xx=200+sign*(68+i*4)
            d.line((xx,43-q,xx,43+q),c,2)
    if mode=='Capa':
        f.glow(200,y,114,mix(a,c,.51))
        d.rounded_rectangle((117,y-83,283,y+83),radius=19,fill=INK,outline=mix(b,WHITE,.42),width=2)
        if art:cover(f,art,200,y,158,17)
        else:note(f,200,y,c)
        if s.playing:
            for i in range(10):
                for sign in (-1,1):
                    w=round(4+33*bands[3*i])
                    x1=200+sign*94;y1=y-54+12*i
                    d.line((x1,y1,x1+sign*w,y1),mix(b,c,i*.1),6)
    elif mode=='Espectro':
        for i in range(64):
            q=i*360/64
            level=bands[i if i<32 else 63-i]
            length=5+int(min(42,level*42))
            d.line((point(q,66,x,y),point(q,66+length,x,y)),mix(b,c,.5+.5*cos(q*pi/180)),4)
        f.circle(x,y,60,bg)
        if art:cover(f,art,x,y,116,58)
        else:note(f,200,y,c)
    else:
        f.circle(x,y,92,'#03050d')
        for radius in range(89,49,-4):
            f.circle(x,y,radius,mix('#070912',a,.15+((radius//4)%2)*.12),1)
        for i in (0,180):
            q=i+(-35+((t*42)%360) if s.playing else -35)
            for radius in range(89,46,-4):f.arc(radius,q,q+34,mix('#252332',c,.46),2,x,y)
        f.circle(x,y,51,b)
        if art:cover(f,art,x,y,98,49)
        else:note(f,x,y,c)
        f.arc(93,0,360,mix(b,c,.4),2,x,y)
        # Braço e agulha acompanham o progresso sem girar a tipografia da capa.
        arm=0 if t0 is None else t0/s.duration
        pivot=(x+106,y-63)
        needle=(x+round(68-22*arm),y+46)
        d.line((pivot,(pivot[0]-7,pivot[1]+48),needle),'#121926',10,joint='curve')
        d.line((pivot,(pivot[0]-7,pivot[1]+48),needle),mix(c,WHITE,.65),5,joint='curve')
        f.circle(*pivot,9,c);f.circle(*pivot,4,INK)
        f.circle(*needle,6,WHITE)
        if s.playing:
            for i in range(16):
                angle=225+i*6
                d.line([point(angle,101,x,y),point(angle,105+bands[i*2]*22,x,y)],mix(c,b,i/16),3)
    title=idioma.verbatim(s.title) or ('Abra o Spotify' if cfg['spotify'] and cfg['enabled'] else 'Spotify desativado')
    artist=idioma.verbatim(s.artist) or ('Spotify para Windows' if s.state in (0,3) and cfg['spotify'] else 'Lumen')
    f.text(200,272,shorten(title,28),29,WHITE,'ui',310)
    if cfg['artist']:f.text(200,305,shorten(artist,29),21,mix(c,WHITE,.73),'thin',268)
    time_visible=cfg['progress'] and t0 is not None
    if time_visible:
        f.text(200,340,timecode(t0)+'  /  '+timecode(s.duration),19,mix(c,WHITE,.61),'mono',205)
        f.arc(193,0,360,mix(INK,c,.24),7)
        f.arc(193,0,360*t0/s.duration,c,7)
        f.dot(t0/s.duration*360,189,6,WHITE)
    else:
        f.text(200,340,'Spotify' if s.state in (1,2) else 'Aguardando música' if cfg['spotify'] else 'Ative em Eventos',
               18,mix(c,WHITE,.6),'ui',199)
        f.arc(192,0,360,mix(INK,c,.27),3)
        if s.playing:f.animarc(192,21*t,c,32,4)
def labels(v,now):
    from .festas import new_year
    k=v.kind
    name=idioma.verbatim(v.buddy.name)
    r=v.action.rule if v.action else {}
    tag=idioma.verbatim(r.get('name','Lumen'))
    mm=now.strftime('%H:%M')
    primary,detail={
      'start':('Bem-vindo',mm),'bye':('Até logo',name),'resume':('Que bom te ver',mm),'return':('Você voltou',mm),
      'game':('Hora de jogar',mm),'endgame':('Fim da sessão',mm),
      'birthday':('Parabéns!',now.strftime('%d / %m')),'date':(tag,now.strftime('%d / %m')),
      'christmas':('Feliz Natal','25 de dezembro'),'year':('Feliz Ano Novo',str(new_year(now))),
      'medal':(v.buddy.medal or 'Primeiros passos',idioma.verbatim(idioma.tr('Conquista de')+' '+name)),
      'level':('Nível '+str(v.buddy.level),idioma.verbatim(idioma.tr('Evolução de')+' '+name)),'rare':('Estrela cadente','Faça um pedido'),
      'volume':(str(v.song.volume)+'%' if v.song.volume>=0 else 'Volume','Volume da saída'),
      'device':('Nova saída',v.song.device or 'Spotify'),
      'play':('Tocando agora',v.song.title),'pause':('Em pausa',v.song.title),'song':(v.song.title,v.song.artist),
      '':('Celebrações',mm)}.get(k,(tag,mm))
    if k=='song':primary=idioma.verbatim(primary)
    if k in ('play','pause','song','device'):detail=idioma.verbatim(detail)
    return idioma.verbatim(r.get('message')) or primary,detail
def sign(f,v):
    t=f.t
    palette=v.palette
    a,b,c=palette
    ambient(f,palette,t)
    k=v.kind
    d=f.d
    x=200;y=149
    if k=='christmas':
        d.rounded_rectangle((190,176,210,210),radius=3,fill='#efb475')
        for i in range(3):
            wid=75-i*15;row=190-i*40
            d.polygon([(200,row-86),(200+wid,row),(200-wid,row)],mix('#0c593f','#58efb0',.18+i*.26))
            for j in range(4):f.circle(200+(j-1.5)*wid*.40,row-14+3*sin(j),4,WHITE if sin(t*2+j+i)>0 else GOLD)
        f.star(200,58,22,GOLD,14*sin(t),5,.51)
    elif k=='birthday':
        d.rounded_rectangle((124,135,276,202),radius=14,fill=b)
        d.rounded_rectangle((124,133,276,157),radius=11,fill='#fff0dc')
        for i in range(6):ellipse(d,139+24*i,157,8,7+(i%3)*3,'#fff0dc')
        for i in range(3):
            u=163+i*37
            pill(f,u,110,10,47,mix(c,WHITE,.5))
            ellipse(d,u+2*sin(4*t+i),77,6,10+sin(5*t+i)*2,GOLD)
    elif k in ('device','volume','play','pause','song'):
        f.circle(x,y,66,mix(INK,a,.52));f.circle(x,y,66,c,2)
        if k=='volume':
            d.polygon([(155,136),(169,136),(190,118),(190,178),(169,161),(155,161)],WHITE)
            for i in range(3):
                if v.song.volume>i*33:d.arc((168-11*i,125-11*i,212+11*i,170+11*i),310,410,c,5)
        else:note(f,x,y,c)
    elif k in ('rare','level','medal','year',''):
        for i in range(3):
            pos=t*.54+i/3
            f.arc(48+i*12,(pos*360)%360,(pos*360)%360+158,mix(b,c,i*.4),3,x,y)
        f.star(200,y,41+4*sin(2*t),GOLD,t*12,5,.56)
        f.star(200,y,19,'#fff4d1',t*12,5,.56)
        if k in ('year','level','medal'):
            for i in range(30):
                u=80+i*47%241;vv=(100*t+i*71)%329
                if vv<209:d.line((u,vv,u+6*sin(i+t),vv+6),palette[i%3],3)
    else:
        f.circle(x,y,63,mix(INK,a,.64))
        f.arc(66,0,360,c,3,x,y)
        f.ticks(53,12,c,3,5,11,x=x,y=y)
        for q,l in ((f.now.hour*30+f.now.minute/2,24),(f.now.minute*6,39),(f.seconds*6,48)):
            d.line([(x,y),point(q,l,x,y)],WHITE if l<48 else b,4 if l<48 else 2)
        f.circle(x,y,4,WHITE)
    headline,caption=labels(v,f.now)
    f.text(200,257,shorten(headline,30),43,WHITE,'ui',316)
    f.text(200,306,shorten(caption,30),25,mix(c,WHITE,.61),'thin',258)
    for i in range(3):f.star(173+27*i,345,4+2*sin(t*2.7+i),c,18*t)

def draw(f,v):
    if f.key=='lumi':lumi(f,v)
    elif f.key=='spotify':player(f,v)
    elif f.key=='recado':sign(f,v)
    else:raise ValueError('Modelo de LCD desconhecido.')

