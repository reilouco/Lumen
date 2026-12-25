"""Cadência 128 · trinta e duas batidas em quinze segundos, sem áudio no arquivo."""
from palco import *
DUR=15
INK='11082c'
HOT='ff328b'
AQUA='22f9ff'
SUN='ffbc25'
VIOLET='9e54fd'
C=['20f8ff','ae51ff','ff3c86','ffb624']
# Compasso em colcheias e pistas. Uma lista guarda também acordes.
PATTERN=[
 '1','2','3','','4','3','2','',
 '1','2','1','3','4','','14','',
 '2','3','2','3','14','','1','4',
 '3','','2','3','14','2','3','',
 '14','','23','','12','3','34','2',
 '1','2','3','4','14','','23','',
 '1','3','2','4','2','4','1','3',
 '14','','23','','14','23','14','']
EVENTS=[(i/2,int(c)-1) for i,x in enumerate(PATTERN)for c in x]
def timeline(b):
    def elapsed(i):return (b-i)%32
    taps=[min(elapsed(i)for i,j in EVENTS if j==n) for n in range(4)]
    coming=[(32-elapsed(i),j)for i,j in EVENTS if elapsed(i)>32-2.85]
    return taps,sorted(coming,reverse=True)
def deck(b,u,beat):
    canvas(bg('562080 271142 0b0527',y=134,r=234))
    roll=.035*sin(u*4)
    for i in range(36):
        a=tau*i/36+u
        if sin(a)<.89:
            taper(polar(a,350),polar(a,17),16+10*beat,'3b135d' if i%2 else '2b0d48')
    for s in (-1,1):
        for j in range(5):
            p=(200+s*238,99+26*j+53*sin(3*u+j*2))
            q=(200-s*22,24+120*sin(2*u+j*4))
            line(p,q,('203aa8' if s<0 else '721575'),2)
    # Discos concêntricos que giram atrás do DJ.
    p=(200,139)
    dot(p,118,'0e0929')
    dot(p,114,'2d1260',3)
    for j in range(9):dot(p,71+j*5,'200e41',1)
    for r,n,shade in [(126,-3,HOT),(120,3,AQUA),(99,2,SUN)]:
        for i in range(4):
            a=u*n+tau*i/4
            crescent(p,r,a,a+1.35,3.8,shade)
    for j in range(75):
        a=tau*j/75
        gain=(.5+.5*sin(u*32+4*a))*(.5+.5*cos(62*j-12*u))
        c=mix(AQUA,HOT,.45+.50*cos(a))
        if sin(a)<.15:
            n=16+23*gain+beat*6
            line(rel(p,a,132),rel(p,a,132+n),c,3)
            dot(rel(p,a,139+n),1.5,white)
    for s in (-1,1):
        c=AQUA if s<0 else HOT
        for n in range(7):
            x=200+s*(128+n*14)
            drive=beat+abs(cos(u*7+n*2.35+s*2))*1.51
            for j in range(3+int(drive*5)):
                y=218-9*j
                box(x-5,y-5,x+5,y,mix(fade(c,.48),SUN,clamp((j-4)*.12)))
        flare((200+183*s,172),101,c,.22+.24*beat)
def mascot(b,u,beat,taps):
    # Cabeça suspensa, antenas flexíveis e olhinhos de LED. Cada lado responde aos toques da própria pista.
    p=200+12*sin(u*4),112+8*beat+3*sin(6*u)
    roll=.126*sin(u*8)+.059*sin(u*16)
    def pt(x,y):return offset(p,*rotated(x,y,roll))
    def tile(coords,color,contour=INK,w=2):
        shape(trans(coords,*p,roll),color,contour,w)
    def ring(x,y,r,c,w=-1):dot(pt(x,y),r,c,w)
    def oval(x,y,w,h,c):ellipse(*pt(x,y),w,h,c,a=roll)
    for s in (-1,1):
        tone=AQUA if s<0 else HOT
        flip=3*sin(32*u+s)
        tile([(s*x,y)for x,y in [(15,-46),(59,-86+flip),(71,-33),(54,-7)]],'bc99fb',INK,4)
        tile([(s*x,y)for x,y in [(29,-43),(55,-70+flip),(62,-32)]],tone)
        line(pt(s*36,-48),pt(s*55,-65+flip),white,2)
    # Arco e almofadas do fone.
    ellipse(*pt(0,0),75,65,INK,14,roll,184,356)
    ellipse(*pt(0,0),75,65,'fff4f5',6,roll,184,356)
    oval(0,0,76,58,INK)
    oval(0,-2,72,53,'bba3ed')
    oval(0,-8,68,46,'fff5ee')
    oval(0,1,65,44,'281147')
    oval(0,4,62,38,'080724')
    crescent(pt(0,0),64,3.5,5.75,4,'593990',.68,roll)
    for side in (-1,1):
        color=AQUA if side<0 else HOT
        k=1-ease(0,.41,min(taps[:2] if side<0 else taps[2:]))
        oval(72*side,2,17,31,INK)
        oval(74*side,2,12,26,color)
        oval(76*side,2,6,24,fade(color,.35))
        line(pt(79*side,-14),pt(79*side,13),white,2.4)
        flare(pt(76*side,1),44,color,k*.74)
        # Expressões mudam na virada de cada compasso.
        mode=int(b/4)%4
        x=side*28
        if mode==0 or mode==3 and side<0:
            end=10+6*k
            line(pt(x,-7-k*4),pt(x,end),color,9)
            line(pt(x,-8),pt(x,-4),white,4)
        elif mode==1:
            stroke([pt(x-10,6),pt(x,-6-k*3),pt(x+10,6)],color,6)
        elif mode==2:
            star(*pt(x,0),15+3*k,color,u*2,5,.53)
            star(*pt(x,0),9,white,u*2,5,.5)
        else:
            stroke([pt(x+9,-6),pt(x-8,1),pt(x+10,7)],color,6)
        for i in range(3):
            line(pt(x-6+i*5,19),pt(x-3+i*5,16),'ee448e',1.8)
        flare(pt(x,0),42,color,.27+.36*k)
    tile([(-3,6),(0,9),(3,6)],'ffa4d2',INK,.2)
    stroke([pt(-10,11),pt(-5,15),pt(0,11),pt(5,15),pt(10,11)],'ffdef6',2.47)
    if beat>.18:
        oval(0,17,4.7,5.3*beat,'ff558f')
    # Garras pressionam os dois pratos laterais.
    for s in (-1,1):
        offset0=min(taps[:2] if s<0 else taps[2:])
        pos=1-ease(0,.48,offset0)
        x=200+s*94
        y=200+12*pos
        tone=AQUA if s<0 else HOT
        line(pt(s*44,46),(x,y-8),INK,26)
        line(pt(s*44,46),(x,y-8),'704ebc',17)
        ellipse(x,224,53,18,INK)
        ellipse(x,220,50,15,'33194e')
        for r in (26,36,49):
            ellipse(x,220,r,.31*r,tone,1.3,0,b*130*s,b*130*s+221)
        ellipse(x,220,17,6,tone)
        ellipse(x,y,24,17,INK,-1,-s*.28)
        ellipse(x,y-2,21,15,'fff3ff',-1,-s*.28)
        for i in range(3):
            dot((x+(i-1)*11,y+8),5,'c097e4')
        flare((x,y+12),53,tone,pos*.81)
def keypos(lane,k):
    x=(-1.5+lane)*(16+58*k)
    y=190+(117+28*cos((lane-1.5)*1.23))*k
    return (200+x,y)
def keys(b,u,beat,taps,coming):
    # Os corredores se abrem em leque para preencher o visor.
    def pad(p,c,w,h):
        x,y=p
        return [(x-w,y+h*.54),(x-w*.72,y-h),(x+w*.72,y-h),(x+w,y+h*.54),(x+.7*w,y+h),(x-.7*w,y+h)]
    for i in range(4):
        c=C[i]
        p,q=keypos(i,0),keypos(i,1)
        end=lerps(p,q,1.85)
        band([p,end],[13,123],mix('120d2a',c,.09))
        for s in (-1,1):
            line(offset(p,s*7,0),offset(end,s*61,0),fade(c,.67),1.65)
        for j in range(6):
            v=((b+j)/6)%1
            r=v**2
            x,y=lerps(p,end,r)
            line((x-6-52*r,y),(x+6+52*r,y),mix(INK,c,.28),1)
        strength=ease(.53,0,taps[i])
        shape(pad(offset(q,0,5),c,32,14),INK,INK,4)
        shape(pad(q,c,31,14),mix(fade(c,.27),c,strength),c,2)
        stroke([offset(q,-9,3),offset(q,0,-4),offset(q,9,3)],white,3)
        flare(q,76,c,strength*.76,49)
        if strength>0:
            r=41+32*(1-strength)
            ellipse(*q,r,r*.44,c,3*strength)
            for j in range(9):
                a=tau*j/9+u
                s=(1-strength)*58
                p0=(q[0]+s*cos(a),q[1]-s*abs(sin(a)))
                star(*p0,2+4*strength,white,u*12)
    for dt,i in coming:
        k=(1-dt/2.85)**1.68
        p=keypos(i,k)
        w=7+16*k
        col0=C[i]
        band([keypos(i,max(.01,k-.22)),p],[1,w*1.1],fade(col0,.59))
        shape(pad(p,col0,w,w*.45),col0,INK,2)
        line(offset(p,-w*.58,-w*.22),offset(p,w*.58,-w*.22),white,2)
        flare(p,w*2.3,col0,.36,w)
def rhythm(t):
    b=t*32/DUR%32
    u=b*tau/32
    taps,coming=timeline(b)
    beat=.53+.47*cos(tau*b)
    deck(b,u,beat)
    mascot(b,u,beat,taps)
    keys(b,u,beat,taps,coming)
    return finish(.27,155)
if __name__=='__main__':
    run_scene(rhythm,'arena_ritmo',DUR,4.3,[0,.82,1.93,2.49,3.25,4.28,5.77,8.48,10.19,12,13.43,14.4])
