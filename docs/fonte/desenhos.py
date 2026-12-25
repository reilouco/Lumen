"""Ilustrações vetoriais próprias para o manual. Nenhum dado obtido da tela ou do hardware."""
from math import cos, sin, pi
from html import escape

def svg(w,h,desc,body):
    return f'<svg role="img" aria-label="{escape(desc)}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg"><title>{escape(desc)}</title>{body}</svg>'

def txt(x,y,text,color='#142644',size=14,bold=600,anchor='start'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{bold}" fill="{color}">{escape(text)}</text>'

def line(a,b,c,d,color,width=2):
    return f'<path d="M{a} {b}L{c} {d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'

def dial(key):
    # Os dois lados são independentes, com 12 segmentos internos e 8 externos por lado.
    b = f'''<defs>
    <radialGradient id="halo{key}"><stop offset="0" stop-color="#293965"/><stop offset="1" stop-color="#10182f"/></radialGradient>
    <linearGradient id="tira{key}"><stop stop-color="#2ce6be"/><stop offset=".54" stop-color="#52bfff"/><stop offset="1" stop-color="#d892ff"/></linearGradient>
    <path id="pa{key}" d="M-23 -45 Q-75 -83 -33 -130 Q34 -153 80 -103 Q42 -98 35 -47Z"/></defs>'''
    b+='<g transform="translate(255 210)">'
    b+=f'<rect x="-168" y="-168" width="336" height="336" rx="33" fill="#141f38" stroke="#304466" stroke-width="2"/><circle r="141" fill="#081120"/>'
    for i in range(9):b+=f'<use href="#pa{key}" transform="rotate({i*40})" fill="url(#halo{key})" stroke="#213150" stroke-width="1"/>'
    colors=['#7bfff1','#5becde','#30d6cf','#24bfd3','#2abae9','#3db6fb','#48a2ff','#6695fd','#7587ff','#9580fe','#b679f8','#cf83f9']
    c2=['#ffc491','#ffab9c','#ff9aa1','#ff85a4','#fb7cb9','#ec73cd','#df77dd','#d578f3','#b47ef8','#a289ff','#9589ff','#878cff']
    for side,pal in [(-1,colors),(1,c2)]:
        pts=[(side*min(133,86+26*min(t,12-t)),(t-6)*23.5) for t in range(13)]
        for i,col in enumerate(pal):
            x,y=pts[i];u,v=pts[i+1]
            b+=line(x+(u-x)*.12,y+2.7,u-(u-x)*.12,v-2.7,col,7)
        for i in range(8):b+=line(155*side,i*36-139,155*side,i*36-112,pal[int(i*11/7)],4)
        for pos in (-1,1):
            b+=f'<circle cx="{138*side}" cy="{151*pos}" r="5" fill="#070e1c" stroke="#42526c"/>'
    b+='<circle r="70" fill="#080e1b" stroke="#304567" stroke-width="2"/>'
    for i in range(56):
        t=(i/56*292+124)*pi/180
        b+=line(round(55*cos(t),2),round(55*sin(t),2),round(61*cos(t),2),round(61*sin(t),2),(colors[min(11,i//3)] if i<36 else '#263856'),2.6)
    b+=txt(0,-18,'CPU','#87e8da',11,700,'middle')+txt(3,14,'54°','#f7faff',34,700,'middle')+txt(0,37,'GPU  47°','#b6c8e3',11,600,'middle')+'</g>'
    for i in range(2):
        x=478+i*47
        b+=f'<rect x="{x}" y="42" width="33" height="336" rx="9" stroke="#35476d" stroke-width="2" fill="#0b1329"/>'
        for j,c in enumerate([c2,colors[::-1]][i]):
            b+=f'<rect x="{x+9}" y="{52+j*26.5}" width="15" height="23.5" rx="4" fill="{c}"/>'
    for i in range(20):
        if i<16:b+=line(41+i*33,417,66+i*33,417,f'url(#tira{key})' if False else colors[int(i*11/15)],6)
        else:
            y=412-(i-16)*26
            b+=line(575+(i-16)*13,y,584+(i-16)*13,y-19,c2[11-(i-16)*2],6)
    return b

def cover():
    return svg(680,460,'SL com LCD circular e quatro fileiras verticais de LEDs, duas memórias e a fita da base. Valores ilustrativos.',dial('hero'))

def physical():
    b='<rect width="680" height="371" rx="15" fill="#0c1528"/>'
    b+='<g transform="translate(40 14) scale(.73)">'+dial('physical')+'</g>'
    b+=txt(181,31,'SL 120','#9cd1fc',13,650,'middle')+txt(418,31,'CORSAIR','#9cd1fc',13,650,'middle')
    for y,t,s in [(84,'40  ·  Fan','2 × (12 + 8)'),(164,'24  ·  Memórias','2 × 12 pontos'),(244,'20  ·  Fita','Trajeto contínuo')]:
        b+=txt(523,y,t,'#eef5ff',16)+txt(523,y+22,s,'#aac1e0',14,400)
    b+=line(501,48,501,306,'#2d4265',1)
    b+=txt(72,350,'FUNDO', '#9cd1fc',11)+txt(452,350,'FRENTE', '#9cd1fc',11,600,'end')
    b+=line(133,346,393,346,'#486689',1)
    return svg(680,371,'Mapa de exemplo. A direita da SL é o lado da memória, olhando pelo vidro. 84 pontos no gabinete.',b)

def topology():
    b='<rect width="680" height="326" rx="14" fill="#0d1930"/>'
    for y,first,last,result,color in [
        (72,'CPU_FAN','Núcleo  ·  rádio','Giro da fan','#79eccf'),
        (134,'Artemis','Lumen  ·  Núcleo','40 LEDs da SL','#87caff'),
        (196,'Cenas do Lumen','TelaSL  ·  USB','LCD circular','#d5a5ff'),
        (258,'Artemis','OpenRGB','Fita e RAM','#ffc38e')]:
        b+=txt(23,y+5,first,'#f1f6ff',16)
        b+=txt(235,y+5,last,color,16)
        b+=txt(475,y+5,result,'#f1f6ff',16)
        for x in (167,407):
            b+=line(x,y,x+44,y,color,1.8)+line(x+37,y-5,x+44,y,color,1.8)+line(x+37,y+5,x+44,y,color,1.8)
        b+=line(23,y+30,657,y+30,'#263957',1)
    for x,label in [(23,'ORIGEM'),(235,'CAMINHO PRINCIPAL'),(475,'DESTINO')]:
        b+=txt(x,31,label,'#9daccc',12,600)
    return svg(680,326,'Quatro caminhos de controle para a montagem com CPU_FAN conectado ao dongle. O LCD tem um USB separado.',b)

def curve():
    pts=[(45,40),(55,45),(60,50),(65,60),(70,70),(75,85),(80,100)]
    X=lambda t: 60+(t-45)*16.35
    Y=lambda v: 226-(v-40)*2.85
    b='<rect width="680" height="293" rx="14" fill="#eff5f8"/>'
    for mark in range(40,101,20):
        b+=line(56,Y(mark),644,Y(mark),'#cddce4',1)+txt(45,Y(mark)+4,str(mark),'#43586d',13,500,'end')
    b+=txt(27,24,'PEDIDO MÍNIMO  (%)','#466077',11)
    b+=f'<polygon points="60,226 '+ ' '.join(f'{X(t)},{Y(v)}' for t,v in pts)+' 632.25,226" fill="#d2eee9"/>'
    for (x,y),(u,v) in zip(pts,pts[1:]):b+=line(X(x),Y(y),X(u),Y(v),'#05756e',3.3)
    for t,v in pts:
        x=X(t);y=Y(v)
        c='#ae482d' if t>=80 else '#006f66'
        b+=f'<circle cx="{x}" cy="{y}" r="5.6" stroke="white" stroke-width="2" fill="{c}"/>'
        b+=txt(x,y-12,str(v)+'%',c,14,700,'middle')+txt(x,250,str(t)+'°','#263e58',14,600,'middle')
    b+=txt(627,277,'TEMPERATURA DA CPU  (°C)','#466077',11,600,'end')
    return svg(680,293,'Curva de referência. A 45 graus o piso é 40 por cento. Aos 70 graus é 70 por cento e aos 80 chega a 100 por cento.',b)

def routing():
    b='<rect width="680" height="235" rx="13" fill="#101c33"/>'
    for x,s in [(134,'TRABALHO'),(305,'JOGO EM FOCO'),(525,'AO SAIR')]:b+=txt(x,33,s,'#b4c6df',11,650)
    for i,(tag,values) in enumerate([('LCD',('Relógio','CPU / GPU','Relógio')),('Gabinete',('Aurora','Ambilight','Aurora')),('Teclado',('Branco suave','Jogo','Branco suave'))]):
        y=53+i*56
        b+=txt(21,y+25,tag,'#fff',14,600)
        for j,(x,w) in enumerate([(118,151),(277,204),(489,169)]):
            b+=f'<rect x="{x}" y="{y}" width="{w}" height="41" rx="6" fill="{("#264960" if j!=1 else "#25534f")}"/>'
            b+=txt(x+w/2,y+26,values[j],('#deefff' if j!=1 else '#89f5d6'),14,600,'middle')
    return svg(680,235,'Exemplo de regra em primeiro plano. Ao sair do jogo, as três saídas voltam à programação.',b)

def display():
    b='<rect width="680" height="243" rx="13" fill="#0c1527"/>'
    for n,(tag,val,col,subtitle) in enumerate([('CPU','54°','#73ebce','Temperatura'),('GPU','78%','#9cbfff','Utilização'),('JOGO','119','#d7b1ff','FPS')]):
        x=123+n*217
        b+=f'<circle cx="{x}" cy="106" r="79" fill="#070d1d" stroke="#2b3c5a" stroke-width="1"/>'
        for i in range(45):
            t=(i/44*263+138)*pi/180
            b+=line(x+62*cos(t),106+62*sin(t),x+69*cos(t),106+69*sin(t),col if i<(28,35,39)[n] else '#293958',3)
        b+=txt(x,84,tag,col,12,700,'middle')+txt(x,128,val,'#f8faff',36,700,'middle')+txt(x,215,subtitle,'#baccdf',15,600,'middle')
    return svg(680,243,'Três indicadores ilustrativos no visor circular. Temperatura em graus, uso em porcentagem ou quadros por segundo.',b)
