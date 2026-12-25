"""Movimento das nove reações do mascote. Coordenadas no visor de 400 px."""
from __future__ import annotations
from dataclasses import dataclass
from math import cos,sin,pi,tau
from .dials import mix,point,WHITE,GOLD,ICE
from .vivaz import INK,pill,ellipse,stars

# As posições seguem as margens transparentes de cada linha da arte original.
# As folhas não são reamostradas em cada quadro.
ATLAS={
    'passo':((338,679),(378,769,1147),(363,777,1138),(362,778,1135)),
    'batida':((331,668),(391,766,1142),(374,775,1147),(365,777,1123)),
    'ritmo':((336,673),(385,761,1145),(365,764,1124),(358,754,1108)),
    'trofeu':((335,674),(398,752,1138),(385,754,1124),(372,776,1132)),
    'cometa':((332,665),(370,762,1143),(377,756,1141),(365,758,1138)),
    'curioso':((341,677),(404,766,1147),(386,793,1173),(385,773,1132)),
    'jogo':((340,680),(386,767,1150),(375,768,1141),(379,769,1140)),
    'saudacao':((338,675),(383,772,1140),(386,774,1129),(373,778,1124)),
    'calor':((338,673),(393,771,1154),(386,769,1128),(386,790,1147)),
    'despedida':((341,672),(398,778,1161),(383,796,1134),(366,782,1133))}
POSES=('neutra','sono','alegria',*ATLAS)
NEUTRAL,NAP,JOY,STEP,POINT,DOWN,CUP,FLY,LENS,PAD,WAVE,FAN,BOW=range(len(POSES))
# Medidas fixas. Os desenhos mudam de pose sem distorcer o corpo ou esticar as roupas.
SIZES=(232,216,195,223,236,205,220,175,229,224,225,222,210)
DEMO=('music','prize','calm','sky','play','warm','hello','sleep','bye')
STEPS=(STEP,DOWN,POINT,STEP,POINT,DOWN,STEP,POINT,DOWN,POINT,STEP,DOWN,STEP,DOWN,POINT,POINT)
@dataclass(frozen=True,slots=True)
class Move:
    pose:int
    x:int
    y:int
    lift:int=0
    side:int=1

def smooth(a):
    u=max(0.,min(1.,a))
    return u*u*(3-2*u)

def jump(t,when,length):
    p=(t-when)/length
    return max(0.,4*p*(1-p))

def flight(t):
    a=t*tau/4.4
    return round(199+55*sin(a)+7*sin(2*a)),round(183-36*sin(a)-22*cos(a)+6*cos(3*a))

def move(mood,t,kick=0.):
    """A base dos pés define a altura em relação ao palco."""
    if mood=='music':
        # Cada compasso tem um passo forte, uma preparação e contratempo.
        beat=t*2.08
        i=int(beat);phase=beat-i
        pose=STEPS[i%len(STEPS)]
        x=200+19*sin((beat-.3)*pi/2)+4*sin(t*4.1)
        lift=(9 if pose==STEP else 4 if pose==POINT else 1)*sin(phase*pi)+6*kick
        if pose==DOWN:lift-=3
        return Move(pose,round(x),round(299-lift),round(lift),(-1 if i%8>=4 else 1))
    if mood=='prize':
        p=t%5.8
        j=max(jump(p,.68,.84),.67*jump(p,1.52,.62),.88*jump(p,3.8,.89))
        pose=JOY if j>.04 else CUP
        x=200+14*(smooth((p-.68)/.84)-smooth((p-1.52)/.62))-6*jump(p,3.8,.89)
        lift=round(48*j)
        return Move(pose,round(x),round(295-lift+3*cos(t*4)),lift)
    if mood=='sky':
        x,y=flight(t)
        # A cada segunda volta a estrela é alcançada e o voo recomeça.
        p=t%8.8
        if 6.54<=p<7.5:return Move(JOY,x,y-round(12*jump(p,6.54,.96)))
        return Move(FLY,x,y,0)
    if mood=='calm':
        p=t%9.6
        pose=NEUTRAL if 3.65<p<4.64 or 8.6<p<9.3 else LENS
        # A lupa acompanha uma borboleta entre dois canteiros.
        x=200+21*cos(t*tau/9.6)+4*cos(2*t)
        side=1 if p<4.1 or p>9.05 else -1
        return Move(pose,round(x),round(298+4*sin(2.2*t)-7*jump(p,3.78,.74)),0,side)
    if mood=='play':
        p=t%5.6
        score=4.18<=p<5.03
        lift=round(25*jump(p,4.2,.56))
        x=200+9*sin(2.5*t)+4*sin(5*t)
        return Move(JOY if score else PAD,round(x),round(283+3*cos(7*t))-lift,lift)
    if mood=='hello':
        p=t%4.7
        lift=round(21*jump(p,.1,.76)+14*jump(p,2.52,.55))
        return Move(WAVE if p<3.38 or p>4.24 else NEUTRAL,round(197+10*sin(t*4)),round(298-lift+2*sin(8*t)),lift)
    if mood=='bye':
        p=t%4.7
        bow=smooth((p-.69)/.55)-smooth((p-3.32)/.54)
        return Move(BOW if bow>.25 else WAVE,round(200+4*sin(t*2)),round(291+11*bow+2*sin(t*4)))
    if mood=='warm':
        p=t%7.5
        return Move(FAN if p<6.56 else NEUTRAL,round(200+6*cos(4.5*t)),round(295+5*sin(2.6*t)+3*sin(8*t)))
    return Move(NAP,round(200+7*sin(.73*t)),round(286+6*cos(1.43*t)))

def heart(f,x,y,r,color):
    f.circle(x-r*.44,y-r*.18,r*.55,color)
    f.circle(x+r*.44,y-r*.18,r*.55,color)
    f.d.polygon([(x-r*.94,y),(x+r*.94,y),(x,y+r)],color)
    f.circle(x-r*.53,y-r*.42,r*.14,WHITE)

def note(f,x,y,k,ink):
    f.d.line((x,y,x,y-19*k,x+11*k,y-22*k,x+11*k,y-6*k),ink,max(2,round(3*k)))
    for dx,dy in ((-3,0),(8,-6)):ellipse(f.d,x+dx*k,y+dy*k,5*k,3*k,ink)

def flare(f,x,y,u,shade):
    if not 0<u<1:return
    r=9+42*(1-(1-u)**2)
    if u<.36:f.circle(x,y,round(r*.75),mix(INK,shade,1-u),2)
    for i in range(11):
        a=360*i/11+7
        xx,yy=point(a,r*(.82 if i%2 else 1.),x,y+21*u*u)
        dx,dy=point(a,5*(1-u))
        f.d.line((xx,yy,xx+dx-200,yy+dy-200),mix(shade,INK,u**2),3 if i%2 else 2)

def idle_firefly(f,t):
    # A trajetória cruza de lado quando o personagem ergue o olhar.
    a=t*tau/9.6
    x=200-132*cos(a+.37)+13*sin(t*3)
    y=164-73*sin(a+.37)**2+31*sin(1.55*t)+8*cos(4*t)
    return x,y

def flight_trail(f,t,colors):
    a,m,c=colors
    for j in range(26):
        xx=17+((j*37-t*(50+j%5*28))%370)
        yy=(j*63+25-xx*.44)%224+76
        if (xx-200)**2+(yy-200)**2>173**2:continue
        f.d.line((xx,yy,xx+4+(j%4)*4,yy-2-j%4*2),mix(INK,c,.16+j%5*.076),2)
    for lane,shade in enumerate((a,m,c)):
        px,py=flight(t)
        for i in range(1,21):
            x,y=flight(t-i*.033)
            x-=i*5.3;y+=i*2.6+lane*6+5*sin(t*5-i*.45)
            f.d.line((px,py,x,y),mix(INK,shade,(1-i/21)**1.35),max(2,10-i//2))
            if i%5==1:f.star(x-8,y+5,4,shade,t*71+i*11)
            px,py=x,y

def scenery(f,t,mood,s,colors,kick):
    """Animação de fundo por estado, desenhada na resolução real do LCD."""
    a,m,c=colors
    f.surface(mix(INK,a,.41),INK)
    f.glow(105+25*sin(t*.4),180,155,mix(INK,m,.32))
    f.glow(299,235+30*cos(t*.7),125,mix(INK,c,.24))
    f.arc(191,0,360,mix(INK,m,.38),2)
    d=f.d
    if mood=='music':
        audio=getattr(f.v,'music',None)
        for side in (-1,1):
            # A energia de cada faixa modula os refletores e a altura das colunas.
            x=200+side*104
            u=200+side*52+51*sin(3*t+side)
            d.polygon([(x,71),(u-42,298),(u+42,298)],mix(INK,m if side>0 else c,.13+.14*kick))
            for i in range(7):
                level=audio[1][(i*4+(1 if side==1 else 0))%32] if audio and len(audio[1])>=32 else 0
                total=round(4+3*sin(i*.88+t*5+side)+level*11)
                for j in range(max(1,total)):
                    xx=200+side*(97+10*i)
                    yy=263-j*9
                    if (xx-200)**2+(yy-200)**2<175**2:pill(f,xx,yy,7,5,mix(m,c,j/16))
        ellipse(d,200,294,109,14,mix(INK,a,.79),mix(m,c,kick),2)
        ellipse(d,200,294,81,9,None,m,1)
    elif mood=='prize':
        for j in range(16):
            p=t*8+j*22.5
            d.polygon([point(p,30),point(p-5,121),point(p+5,121)],mix(INK,m,.19))
        for x,y,off,tone in ((81,139,0,GOLD),(304,104,1,c),(324,213,1.85,'#ff778d')):
            flare(f,x,y,((t+off)%2.7)/1.07,tone)
        pill(f,200,301,155,15,'#a7582a',GOLD)
        pill(f,200,296,151,7,'#ffe79f')
    elif mood=='sky':
        flight_trail(f,t,colors)
        for x,y,rad in ((71,142,24),(312,262,34)):
            y+=5*cos(t*.93+x)
            f.circle(x,y,rad,mix(a,m,.35))
            f.circle(x-6,y+5,rad-5,mix(INK,a,.61))
            ellipse(d,x,y,rad*1.41,rad*.28,None,mix(m,c,.36),2)
    elif mood=='play':
        # Uma moeda atravessa o cenário por salto. A coleta dispara o ganho de pontos.
        for j in range(10):
            x=55+j*31
            h=18+12*(j%3)
            d.rectangle((x,300-h,x+23,300),mix(INK,a,.45))
            for i in range(2):d.rectangle((x+4+8*i,306-h,x+7+8*i,309-h),m)
        for j in range(3):
            x=166+34*j
            heart(f,x,83+3*sin(t*6-j),10,'#ff6179' if j<2 or t%5.6>4.18 else '#654364')
        for side in (-1,1):
            x=200+side*136
            d.line((x-19,240,x+19,240),'#6658c7',14)
            d.line((x-21,233,x+21,233),ICE,4)
        pill(f,200,292,183,12,'#242549',m)
    elif mood=='warm':
        u=t*.5
        f.circle(100,111,25,'#ffbe5e')
        for i in range(12):
            ang=u*30+i*30
            d.line((*point(ang,31,100,111),*point(ang,39,100,111)),GOLD,3)
        for i in range(7):
            x=44+(i%4)*11+(245 if i>=4 else 0)
            q=(t*.45+i*.376)%1
            y=281-153*q
            d.line([(x+5*sin(t*6+j*.72+i),y-6*j) for j in range(8)],mix(INK,c,sin(q*pi)*.7),3,joint='curve')
    elif mood=='calm':
        for i in range(18):
            x=47+18*i
            y=287-20*abs(sin(i*.7+2))
            length=9+(i*19)%28
            bend=round(5*sin(i+t*2))
            d.line((x,y,x+bend,y-length),mix(a,m,.73),3)
            if i%3==0:f.star(x+bend,y-length,6,c,t*10+i,5,.54)
        ellipse(d,200,299,98,9,mix(INK,m,.38))
        for i in range(10):
            p=(i*.636+t*.22)%1
            x=200+(109+30*sin(i*.92+t))*(1 if i%2 else -1)
            y=274-p*184
            f.circle(x,y,2,mix(INK,GOLD,sin(p*pi)))
    elif mood=='hello':
        for j in range(3):
            p=(j/3+t*.45)%1
            for ang in (47,227):f.arc(round(105+77*p),ang,ang+86,mix(INK,m,.7*(1-p)),2)
        for j in range(18):
            x,y=point(20*t+j*20,154+9*sin(j+t))
            if 63<y<301:f.star(x,y,3+2*sin(t*6+j),c,t*19+j*20)
    else:
        stars(f,29,colors,t*.3)
        x=105+7*cos(.5*t);y=103+5*sin(.8*t)
        f.circle(x,y,24,GOLD);f.circle(x+9,y-6,21,'#242344')
        if mood=='sleep':
            for j in range(5):
                x=125+37*j+7*sin(.73*t)
                y=284+6*cos(1.43*t)+3*cos(t*1.8+j)
                ellipse(d,x,y,30,17,mix(m,c,.36))
            ellipse(d,200+8*sin(.73*t),295+5*cos(1.43*t),94,11,m)
        else:
            for j in range(3):
                x=200+125*cos(j*tau/3+t*.45);y=262+32*sin(j*tau/3+t*.45)
                pill(f,x,y,21,32,'#ff9461',GOLD)
                d.line((x-7,y+16,x+7,y+16),'#a34a55',4)
    if mood not in ('sky','sleep'):
        ellipse(d,200,296,max(34,70-s.lift*.5),5,mix(INK,a,.38))

def motifs(f,t,mood,s,colors,kick):
    """Objetos com ritmo próprio, desenhados à frente do personagem."""
    a,m,c=colors
    d=f.d
    if mood=='music':
        for j in range(4):
            q=(t*(.53 if j%2 else .65)+j*.237)%1
            x=200+(117+25*sin(5*q+j))*(1 if j%2 else -1)
            y=281-168*q
            note(f,x,y,.68+.48*max(kick,sin(pi*q)),mix(m,WHITE,.76*sin(pi*q)))
        for j in (-1,1):
            x=s.x+99*j
            if s.pose==DOWN:
                f.d.line((x-8,238,x,247,x+8,238),c,3)
            elif s.pose==POINT:
                f.star(x,119,8+5*kick,GOLD,t*48)
    elif mood=='prize':
        for i in range(41):
            u=(t*(.36+.043*(i%4))+i*.3819)%1
            y=56+251*u**1.45
            x=200+(-1 if i%2 else 1)*(54+((i*73)%82)+25*sin(i*.27+u*5))
            color=(GOLD,'#ff778b','#70f4df','#faf6ff')[i%4]
            if (x-200)**2+(y-200)**2>173**2:continue
            if i%5==1:f.star(x,y,5,color,t*155+i,5,.54)
            else:
                theta=i+5*t
                d.line((x,y,x+8*sin(theta),y+9*cos(theta)),color,2+i%3)
        if s.pose==JOY:
            for j in (-1,1):
                f.star(s.x+j*87,166+18*cos(t*5+j),12,GOLD,t*62,5,.54)
    elif mood=='sky':
        # Três meteoros em profundidades distintas.
        for i in range(3):
            u=(t*(.37+.08*i)+i*.35)%1
            x=20+350*u;y=184+54*i-129*u
            if (x-s.x)**2+(y-s.y)**2<86**2:continue
            for k in range(4):
                d.line((x-9*k,y+4*k,x-9*k-10,y+4*k+4),mix(INK,c,1-k*.22),4-k)
            f.star(x,y,9-i,GOLD,t*71)
        if s.pose==FLY:
            for i in range(4):
                px,py=point(t*98+i*90,14+4*sin(5*t),s.x+73,s.y-55)
                f.star(px,py,4+1.6*cos(i+t*6),WHITE,t*60)
        else:
            flare(f,200,158,((t%8.8)-6.54)*.98,GOLD)
    elif mood=='calm':
        x,y=idle_firefly(f,t)
        # As asas batem em torno do corpo da borboleta.
        color=mix('#ffbe51','#fff7a4',.55+.45*sin(t*4))
        for sign in (-1,1):
            wing=4+9*abs(sin(t*11.4))
            ellipse(d,x+sign*wing*.76,y-3,wing*.67,8,color)
            ellipse(d,x+sign*wing*.58,y+6,wing*.53,5,'#ff845f')
            d.line((x,y-5,x+4*sign,y-11),WHITE,1)
        pill(f,x,y,4,14,'#5a344e')
        if s.pose==NEUTRAL:
            f.text(s.x+98,s.y-181+6*sin(6*t),'?',30,GOLD,'ui',30)
    elif mood=='play':
        p=t%5.6
        if p<4.2:
            x=64 if int(p/1.05)%2==0 else 336
            yy=217-42*sin(pi*(p%1.05)/1.05)
            w=4+9*abs(cos(t*5.2))
            ellipse(d,x,yy,w,14,'#ffa631',GOLD,3)
            d.line((x,yy-6,x,yy+6),WHITE,2)
            for sign in (-1,1):
                if sin(t*10+sign)>0:
                    u=200+sign*113
                    d.line((u,215,u+sign*9,205),WHITE,3)
                    d.line((u+sign*3,223,u+sign*14,223),GOLD,3)
        elif p<5.13:
            f.text(303,143-31*(p-4.2),'+1',27,GOLD,'ui',56)
            flare(f,74,164,p-4.2,ICE)
    elif mood=='hello':
        for j in range(4):
            q=(t*.58+j*.24)%1
            x=200+(106+19*sin(j+q*7))*(-1 if j%2 else 1)
            y=264-172*q
            heart(f,x,y,4+7*sin(q*pi),mix('#f26c92','#ffeac6',q))
        if s.pose==WAVE:
            for i in range(3):
                x=s.x+91+6*i
                y=103+9*i+3*sin(t*8)
                d.line((x,y,x+7+4*i,y-6+i*4),GOLD,3)
    elif mood=='warm':
        for j in range(4):
            u=(t*.95+j*.26)%1
            x=200+(101+10*sin(j+t*3))*(-1 if j%2 else 1)
            y=104+151*u*u
            r=2+5*sin(pi*u)
            d.polygon([(x,y-2*r),(x-r,y),(x+r,y)],ICE)
            f.circle(x,y,r,ICE);f.circle(x-1,y-2,1.3,WHITE)
        for j in range(3):
            y=213+10*j
            x=61+14*sin(t*8+j)
            d.line((x,y,x+32,y-8),mix(ICE,WHITE,j*.29),2)
    elif mood=='bye':
        for i in range(3):
            q=(t*.31+i/3)%1
            x=200+(-1 if i==1 else 1)*(99+18*sin(i+q*4))
            y=278-172*q
            d.polygon([(x-12,y-5),(x+12,y-5),(x+12,y+9),(x-12,y+9)],'#fff0d4')
            d.line((x-12,y-5,x,y+3,x+12,y-5),'#d99698',2)
            heart(f,x,y+2,4,'#e95278')
    elif mood=='sleep':
        for i in range(3):
            q=(t*.29+i/3)%1
            f.text(s.x+72+32*q,s.y-115-94*q,'z',int(13+18*q),mix(c,INK,q*.79),'ui',50)
        q=(t*.20)%1
        x=95+12*cos(5*q);y=255-42*q
        f.circle(x,y,3+12*sin(pi*q),mix(m,c,.53),2)
        f.circle(x-4,y-4,2,WHITE)
