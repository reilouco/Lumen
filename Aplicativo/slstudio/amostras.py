"""Dados fictícios para a galeria local e o simulador do editor."""
from dataclasses import replace
from math import sin,cos,pi
from functools import lru_cache
from PIL import Image,ImageDraw
from . import spotify,rituais,aurora,organismo,vida,gatilhos,geometry,media
from .idioma import tr

@lru_cache(1)
def cover():
    im=Image.new('RGB',(400,400),'#173977')
    d=ImageDraw.Draw(im)
    d.ellipse((35,20,379,365),'#fa7f56')
    for i in range(10):
        y=105+i*17
        d.line((0,y,400,y),'#173977',i//2+1)
    for i in range(12):
        pts=[(x,round(171+i*21+31*sin(x*.016+i*.3)+26*cos(x*.007-i*.1))) for x in range(-5,408,4)]
        d.polygon(pts+[(408,408),(-5,408)],'#142957')
        d.line(pts,('#65e3cf','#79b6ff','#ffd0a1')[i//5],5)
    return im

def song(t):
    return spotify.Track(2,tr('Maré de verão'),tr('Horizonte'),tr('Fones de ouvido'),56,62+t%120,204.,0.,0.,0.,
                         ('#25439c','#ee7644','#6ae4dd'),cover())
def pixels(t):
    return tuple(tuple(round(122+119*sin(x*.02+y*.01+t*2+k)) for k in (0,2.1,4.2)) for x,y in geometry.POINTS)
def values(cfg,t=0,mood='calm',rule=None,**opts):
    buddy=organismo.Buddy(name=cfg['nickname'],level=4,tint=cfg['tint'],persona=cfg['persona'],
                          mood=mood,fraction=.63,outfit=max(0,rituais.COSTUMES.index(cfg['costume'])-1),
                          medal='No ritmo')
    action=gatilhos.Action(rule,0.,30.,True) if rule else None
    buddy=vida.shown_buddy(replace(buddy,**opts),action)
    v=vida.Snapshot(cfg,buddy,song(t),action,True)
    audio=(.4+.3*sin(t*4),tuple(.4+.37*cos(t*4+i*.52) for i in range(32)),{})
    return media.Values(life=v,music=audio,temp=61,load=32,memory=44,rpm=1050,gpu_load=79,
                        gpu_temp=68,fps=60,game_fps=128,pwm=53,ms=7.8,p99=9.6)
