"""Glitch. Um relógio para a máscara do LCD e as sete fileiras do gabinete.

O tempo é absoluto. Uma pausa, um quadro perdido ou uma retomada nunca
deixam uma fila para reproduzir. A arte só é carregada ao usar esta cena.
"""
from __future__ import annotations
from functools import lru_cache
from math import sin,cos,tau
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from .festa_luz import SECTIONS, LENGTH

HZ=40
STEPS=12*HZ
INK=(4,6,19)
ICE=(15,229,255)
PINK=(255,25,114)
UV=(110,55,255)
HOT=(206,250,255)
# Início, duração, primeira linha, última linha e sentido da ruptura.
CUTS=((36,19,108,224,1),(57,7,310,319,-1),(116,13,206,132,-1),
      (162,6,82,140,1),(174,22,121,254,-1),(242,16,317,305,1),
      (287,19,243,92,1),(311,7,172,226,-1),(382,18,187,190,-1),
      (429,17,84,252,1))

def step(t):
    return int(t*HZ+1e-7)%STEPS

@lru_cache(maxsize=STEPS)
def signal(i):
    wave=tau*i/STEPS
    # Varredura de cima a baixo. O retorno se dá fora da borda visível.
    line=(i%120)*3.9-32
    # Amostras retidas por dois quadros, iguais no LCD e na luz.
    power=0.;offset=0;row=0
    for start,length,a,b,sign in CUTS:
        if start<=i<start+length:
            age=i-start
            p=(age+.5)/length
            hit=(age//3+start)%6
            power=(.23+.77*sin(p*tau/2)**.6)*(1.,.72,.51,.92,.78,.48)[hit]
            offset=sign*round((29,-21,14,-28,23,-14)[hit]*power)
            row=round(a+(b-a)*p)+(0,4,-6,9,-4,2)[hit]
            break
    blink=min(abs(i-j) for j in (104,264,390,454))
    pose=2 if blink<2 else 1 if blink<4 else 0
    return wave,line,power,offset,row,pose

@lru_cache(maxsize=1)
def _art():
    with Image.open(Path(__file__).with_name('glitch.png'),formats=['PNG']) as src:
        if src.size!=(1200,400):raise ValueError('Arte do Glitch inválida.')
        return tuple(src.crop((x,0,x+400,400)).convert('RGB') for x in (0,400,800))

@lru_cache(maxsize=12)
def _fringe(pose,power):
    src=_art()[pose]
    if not power:return src
    r,g,b=src.split()
    return Image.merge('RGB',(ImageChops.offset(r,power,0),g,ImageChops.offset(b,-power,0)))

def _band(dst,src,cy,h,dx):
    a=cy-h//2;b=a+h
    dst.paste(src.crop((0,a,400,b)),(dx,a))
    if dx>0:dst.paste(INK,(0,a,dx,b))
    elif dx<0:dst.paste(INK,(400+dx,a,400,b))

def render(t):
    i=step(t)
    wave,line,power,shift,row,pose=signal(i)
    im=_art()[pose].copy()
    draw=ImageDraw.Draw(im,'RGBA')
    # Aros, cursores e luz de leitura estão sempre em movimento.
    for side,ink in ((0,ICE),(180,PINK)):
        a=side+i*1.5
        draw.arc((11,11,388,388),a,a+36,(*ink,116),2)
        draw.arc((9,9,390,390),a+27,a+36,ink,3)
        draw.arc((7,7,392,392),a+39,a+41,HOT,2)
        a=side+80-i*2.25
        draw.arc((18,18,381,381),a,a+11,ink,2)
        x=int(200+183*cos((a+15)*tau/360));y=int(200+183*sin((a+15)*tau/360))
        draw.rectangle((x-1,y-1,x+1,y+1),HOT)
    y=round(line)
    if -15<y<415:
        _band(im,_fringe(pose,3),y,6,1 if i%240<120 else -1)
        for k in (0,1):
            x0,x1=42+158*k,199+158*k
            ink=(ICE,PINK)[k]
            draw.rectangle((x0,y-7,x1,y+3),(*ink,13))
            draw.rectangle((x0,y-2,x1,y+1),(*ink,30))
            draw.line((x0,y,x1,y),(*ink,58))
            draw.line((x0+7,y,x0+14,y),ink)
            draw.line((x1-13,y,x1-5,y),ink)
    if power:
        # Deslocamento por fatias. O brilho do visor inteiro nunca é pulsado.
        wide=_fringe(pose,6 if power>.72 else 3)
        thin=_fringe(pose,9)
        _band(im,wide,row,round(10+power*14),shift)
        _band(im,thin,row-17,4,-shift)
        _band(im,wide,row+19,7,-shift//2)
        _band(im,thin,row+26,2,shift*2)
        if power>.66:_band(im,wide,313,4,-shift//3)
        seed=37*(i//2)+121
        for j in range(10):
            x=58+(seed*13+j*97)%257
            cy=row-27+(seed*17+j*43)%59
            bar=(ICE,PINK,HOT,INK)[(seed+j)%4]
            draw.rectangle((x,cy,x+5+((seed+41*j)%39),cy+(j%3)),(*bar,190))
    for j in range(7):
        x=31+(i*3+j*137)%314
        y=107+((i//3+27*j)*37)%170
        if abs(x-200)>95:
            draw.rectangle((x,y,x+4+j*2,y+(j%2)),(*(PINK if x>200 else ICE),156))
    return im

@lru_cache(maxsize=1)
def _grid():
    result=[]
    for lane,n in enumerate(SECTIONS):
        for j in range(n):
            pos=j/(n-1)
            x=(.145,.035,.555,.666,.81,.94)[lane] if lane!=6 else pos
            y=59+pos*210 if lane!=6 else 316
            result.append((lane,j,pos,x,y))
    return tuple(result)

# Nos difusores, um único pixel se mistura aos vizinhos. Os cortes abaixo
# interrompem pedaços inteiros da linha por 75–250 ms, sem piscar tudo junto.
_CYAN=(0,207,255)
_ROSE=(255,0,81)
_BLUE=(29,6,229)
_PURPLE=(132,0,247)
_WHITE=(185,234,255)
_RED=(255,9,25)
_GAP=(0,0,0)
# Cada faixa tem seu próprio sinal. A fita usa dois blocos, com a mesma ordem
# de endereços do Artemis. As fases evitam uma interrupção geral do gabinete.
_PHASE=(0,7,11,3,14,5,9)
_SEEDS=(23,49,7,51,13,35,57)
# Sequências de 25 ms. A -> B -> A simula uma imagem presa e repetida,
# com novas posições só após a emenda. A última coluna é a pausa entre cortes.
_HOLD=(0,)*3+(1,)*4+(0,)*3+(2,)*14

def _blocks(i,lane,n,fault,age,shift,row):
    """Blocos da faixa vistos pelo vidro, antes da orientação do plugin."""
    # Sinal de fundo em degraus, sem deslocamento contínuo ou gradientes.
    cycle,phase=divmod(i+_PHASE[lane],len(_HOLD))
    cycle%=STEPS//len(_HOLD)
    seed=_SEEDS[lane]
    state=(cycle*37+cycle*cycle*13+seed*17+cycle*seed*2)%193
    delay=_HOLD[phase]
    # Após o corte, algumas fileiras seguram a imagem recuperada. Outras
    # saltam direto ao trecho seguinte. Assim há pausas irregulares.
    if state%4==0:delay=0
    elif state%4==1 and phase>=10:delay=1
    reverse=(state//13)%5==0
    cool=(lane in (0,1,5,6)) != reverse
    main,ghost=(_CYAN,_ROSE) if cool else (_ROSE,_CYAN)
    deep=_BLUE if cool else _PURPLE
    base=[main]*n
    if lane==6:base[10:]=[ghost]*10
    def cut(start,w,clr):
        for k in range(w):base[(start+k)%n]=clr
    # Cor de sustentação, lacuna e borda de outro canal na mesma região.
    pos=(state+delay*(2+lane%3))%n
    width=max(2,n//4)
    cut((state//5)%n,2+lane%2,deep)
    cut(pos,width,_GAP)
    cut(pos+width,2+(lane==6),ghost if lane!=6 or pos<n//2 else main)
    if phase<10 and state%4:
        edge=(pos+width+2)%n
        cut(edge,1,_WHITE if state%3 else _RED)
    if lane==6:
        cut(pos+10,3,_GAP)
        cut(pos+13,2,_BLUE if pos%2 else _RED)
    if fault:
        # A ruptura usa os mesmos instantes e linhas da imagem do LCD. O
        # relógio é quantizado para segurar os cortes por vários quadros.
        # Os pentes deslocam as bordas e o outro lado da SL perde outro bloco.
        hop=(age//3)%6
        band=(0,1,0,-1,2,-1)[hop]
        center=round((row-59)*(n-1)/210) if row<280 else (n-1)//2
        if lane==6:center=round((shift+30)*19/60)
        center=(center+band*(1+lane%3)+(lane%2)*2)%n
        size=3 if n<=8 else (4 if n==12 else 6)
        start=center-size//2
        # Separação de canais, interrupção de blocos, cópia deslocada.
        mode=(lane+fault+hop)%4
        if mode==0:
            cut(start-1,2,ghost)
            cut(start+1,size,_GAP)
            cut(start+size+1,1,_WHITE)
        elif mode==1:
            cut(start-1,size+2,_GAP)
            cut(start,2,_RED if cool else _CYAN)
            cut(start+2,1,_BLUE)
        elif mode==2:
            cut(start-2,2,_GAP)
            cut(start,size,ghost)
            cut(start+size,1,_WHITE)
        else:
            cut(start-1,size+1,deep)
            cut(start,1,_CYAN)
            cut(start+1,1,_WHITE)
            cut(start+2,2,_ROSE)
            cut(start+4,2,_GAP)
    return base

@lru_cache(maxsize=STEPS)
def _pixels(i):
    # Reutilizar o ciclo após a primeira volta. Nada fica rodando fora da cena.
    fault=age=shift=row=0
    for event,(start,length,_,_,_) in enumerate(CUTS,1):
        if start<=i<start+length:
            fault=event;age=i-start
            _,_,_,shift,row,_=signal(start+age//3*3)
            break
    out=bytearray(3*LENGTH)
    k=0
    for lane,n in enumerate(SECTIONS):
        blocks=_blocks(i,lane,n,fault,age,shift,row)
        for j,color in enumerate(blocks):
            if color!=_GAP:
                # Ruído digital de baixa amplitude entre saltos. O nível de
                # branco fica restrito às bordas e não acende o gabinete inteiro.
                noise=(i*313+k*439+lane*731+i*k*11+23)**2
                level=196+(noise>>4)%60
                if color==_WHITE:level=220+(noise>>7)%30
                # Até 15 níveis de ruído em um só canal. Como os difusores
                # mesclam vizinhos, a borda da falha continua nítida.
                channel=(noise>>9)%3
                for c in range(3):
                    value=(color[c]*level+127)//255
                    if c==channel:value=min(255,value+(noise>>14)%16)
                    out[k*3+c]=value
            k+=1
    return bytes(out)

@lru_cache(maxsize=128)
def _order(orientation):
    out=[]
    for lane,n in enumerate(SECTIONS):
        start=len(out)
        out.extend(start+k for k in (reversed(range(n)) if orientation&(1<<lane) else range(n)))
    return tuple(out)

@lru_cache(maxsize=8)
def _scale(amount):
    return bytes(round(n*amount/100) for n in range(256))

@lru_cache(maxsize=STEPS)
def _mapped(i,orientation):
    colors=_pixels(i)
    if orientation:colors=b''.join(colors[j*3:j*3+3] for j in _order(orientation))
    return colors

def frame(t,amount=100,orientation=0):
    data=_mapped(step(t),orientation&127)
    if amount!=100:data=data.translate(_scale(max(0,min(100,amount))))
    out=bytearray(b'\0\0\0\xff'*LENGTH)
    for j in range(3):out[j::4]=data[j::3]
    return bytes(out)

@lru_cache(maxsize=1)
def layout():
    # Coordenadas vistas pelo vidro, antes da correção de orientação.
    points=[]
    for lane,j,u,_,_ in _grid():
        if lane==6:
            points.append((42+round(634*u),644,27,19))
        elif lane>=4:
            points.append((625+53*(lane-4),75+round(472*u),32,37))
        elif lane in (1,3):
            points.append((32 if lane==1 else 564,80+round(462*u),11,62))
        else:
            d=(0,43,86,129)[max(0,3-min(j,11-j))]
            points.append((64+d if lane==0 else 532-d,75+round(472*u),22,37))
    return tuple(points)

@lru_cache(maxsize=1)
def _mask():
    mask=Image.new('L',(400,400))
    ImageDraw.Draw(mask).ellipse((0,0,399,399),fill=255)
    return mask

def preview(t,amount=100):
    """Mapa animado da Galeria, sem criar um segundo transmissor."""
    data=frame(t,amount)
    im=Image.new('RGB',(720,720),'#101422')
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((7,13,589,602),48,'#080c19','#293049',4)
    d.ellipse((91,104,505,518),'#030714','#555981',3)
    for k,(x,y,w,h) in enumerate(layout()):
        color=tuple(data[k*4:k*4+3])
        d.rounded_rectangle((x-w//2,y-h//2,x+w//2,y+h//2),4,color)
    im.paste(render(t),(98,111),_mask())
    return im
