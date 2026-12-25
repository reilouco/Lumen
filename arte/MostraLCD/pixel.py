"""Sprites e cenários desenhados diretamente sobre uma grade 100 por 100."""
from arte import *
from PIL import Image,ImageDraw
def start(colors):
    global img,d
    img=Image.fromarray(remap(np.arange(100,dtype='float32')[:,None].repeat(100,axis=1)/99,*colors.split()))
    d=ImageDraw.Draw(img)
def end(k=.14):return glow(cv.resize(np.array(img),(400,400),interpolation=cv.INTER_NEAREST),k,195)
def br(x,y,w,h,c):d.rectangle((round(x),round(y),round(x)+w-1,round(y)+h-1),col(c))
def cir(x,y,r,c,h=None):
    if h is None:h=r
    d.ellipse((round(x)-r,round(y)-h,round(x)+r,round(y)+h),col(c))
def ln(p,c,w=1):d.line([(round(x),round(y)) for x,y in p],col(c),width=w)
def fill(p,c):d.polygon([(round(x),round(y)) for x,y in p],col(c))
def pixelmap(rows,x,y,palette,s=1):
    for j,row in enumerate(rows.strip().split()):
        for i,k in enumerate(row):
            if k!='.':br(x+i*s,y+j*s,s,s,palette[k])
def cloud(x,y,c='fff4d8',shadow='e6d5f3',w=1):
    for j in (2,1,0):
        for i,(dx,dy,r) in enumerate([(-9,0,3),(-3,-2,6),(4,-4,7),(9,0,4),(16,0,2)]):
            cir(x+dx*w,y+dy*w+j,r*w,shadow if j else c)
    br(x-15*w,y+2,37*w,2,shadow)
def stars(t,k,n=90,seed=431):
    for i,(u,v,x,y,z,h) in enumerate(seeds(seed,n)):
        a,b=(u*108-t*108*k)%108-4,v*73
        c=mix('a593c8','fffed9',.5+.5*cos(tau*t*(i%4+1)+v*12))
        br(a,b,1,1,c)
        if z>.9 and sin(tau*t*4+h*tau)>.12:
            br(a-1,b,3,1,c);br(a,b-1,1,3,c)
def walker(t):
    s=tau*t
    start('382660 ac5277 ffa16c fbd080 78508b')
    cir(68,32,14,'ffea9d')
    for j in range(3):cloud((j*42-t*138)%138-19,28+j*8,'ffbe78','fa9077')
    for j in range(2):
        ps=[(i,round(46+j*9+6*cos(i*.123+2*j+s*(1+j))+3*sin(i*.246+s*(2+2*j)))) for i in range(-1,103,2)]
        fill(ps+[(103,105),(-1,105)],['be5470','794271'][j])
    for i in range(4):
        x=(i*35-t*140+40)%140-20
        y=int(30+8*cos(i*4))
        clr='512f60'
        br(x,y,10,40,clr);fill([(x-2,y),(x+5,y-9),(x+11,y)],clr)
        ln([(x+5,y-17),(x+5,y)],clr);br(x-1,y-16,6,3,'b3394e')
        br(x+4,y+4,2,4,'ffbd63')
        if i%2==0:
            br(x+11,y+7,7,30,clr);br(x-13,y+13,26,30,clr)
    for i in range(10):
        x=(i*12-t*240)%120-10
        h=6+round(10*cos(i*11)**2)
        cir(x,68,h,'342447')
    br(0,73,100,27,'231c3d')
    for i in range(25):
        x=(i*5-t*500)%125-12
        h=round(2*cos(i*7))+3
        br(x,73,6,h,'d37352');br(x,72,5,2,'ffd17e')
        br(x,72-i%3,2,i%3+1,'ffcd73');br(x,77+h,3,2,'5e3550')
        br(x+2,86-i%4,1,2,'49284b')
    x=49;y=54-round(1.7*abs(sin(s*8)))
    cir(x,73,17,'161733',2)
    for j in (-1,1):
        a=j*sin(s*8)
        b=max(0,j*cos(s*8))
        x1=x+int(a*5+4*b);x2=x+int(a*9-1)
        z=70-round(b*6)
        ln([(x,y+2),(x1,62-b*3),(x2,z)],'121229',5)
        br(x2-3,z-3,6,5,'171430');br(x2-1,z,6,2,'d58447')
    for j in range(25):
        u=x-8-j;v=y-7-j*.25+2*cos(j*.32+s*7)
        br(u,v,2,5,'9f2341');br(u,v,2,2,'ff423a')
    pixelmap("""
    .......kkkkkkkk....
    ......kkyyyyyyykk..
    .....kyyyyooyyyyyk.
    ....kkyyooooooyyyk.
    ....kyoookkkkkkkkkk
    ....koookbbbbbwwbk.
    ....koookbbbbbbwbk.
    ....kooookbbbbbbbk.
    ...kkkooooookkkkkk.
    .kkkkrrrrrrrrrrrk..
    .kaakrreeeeeeekk...
    .kaakggooooooyyk...
    .kddkggooggggyyk...
    .kddkggooggkgook...
    .kkkkgoookbkoook...
    ....kgggkbbkoook...
    ...kkkkkkkkkkkkk...
    """,x-18,y-25,{'k':'17122f','y':'fff597','o':'f9a02e','b':'302448','w':'91ffff','r':'ff3724','e':'ab2040','g':'ba5236','a':'83aeaf','d':'3f637b'},2)
    arm=x+2-round(6*sin(s*8))
    ln([(x-4,y),(arm-1,y+5)],'17122f',7);ln([(x-4,y),(arm-1,y+5)],'f89229',4)
    br(arm-2,y+5,5,4,'743743')
    for j in range(22):br((j*13-t*200)%100,(j*23+6*sin(3*s+j))%99,1,1,'ffed98')
    return end()
def bot(t):
    s=tau*t
    start('040e27 1d3870 065682 060e28')
    for i in range(10):
        x=i*12
        br(x,0,10,99,'091932')
        for n in range(8):
            br(x+1,n*11+4,8,2,'163366')
            br(x+2,n*11+3,4,1,'65e9ca' if sin(n*7+i+s*3)>.36 else '3071bf')
    for j in range(4):
        step=(t*4+j*.25)%1
        cir(50,82,round(17*step+4),'61f4ff',round(3*step+1))
        cir(50,82,round(17*step+3),'104a94',round(3*step+1))
    x=50+int(5*sin(s));y=47+round(4*sin(s*2))
    outline='09122c'
    for k in (-1,1):
        ln([(x+11*k,y+9),(x+24*k,y+16),(x+28*k,y+10+k*round(11*sin(s*3)))],outline,7)
        ln([(x+11*k,y+9),(x+24*k,y+16),(x+28*k,y+10+k*round(11*sin(s*3)))],'628ca6',4)
        cir(x+28*k,y+10+k*round(11*sin(s*3)),5,outline);cir(x+28*k,y+9+k*round(11*sin(s*3)),4,'ffc360')
    for k in range(4):br(x-5+k*3,y+22,2,4+round(3*cos(s*17+k)),'6afdf4')
    br(x-13,y+3,27,21,outline);br(x-10,y+6,21,15,'e8efef');br(x-7,y+9,15,10,'4e7395')
    pixelmap('rr.rr rrrrr .rrr. ..r..',x-4,y+10,{'r':'fc5179' if sin(s*6)>0 else 'fccd9a'},2)
    br(x-1,y-30,3,15,'4e7395');cir(x,y-31,3,'ff6570')
    br(x-21,y-20,43,27,outline);br(x-25,y-15,51,17,outline)
    br(x-19,y-18,39,22,'91c7d9');br(x-18,y-18,37,18,'f2fdf6')
    br(x-15,y-14,31,16,outline)
    for k in (-1,1):
        br(x+7*k-1,y-11 if sin(s*3)<.94 else y-7,4,8 if sin(s*3)<.94 else 2,'6ef9ff')
        br(x+k*22-1,y-11,3,9,'fcad48')
    return end(.35)
def arcade(t):
    s=tau*t
    start('060624 261743 0b0b2f')
    for u,v,h,q,f,g in seeds(79,142):
        y=int((110*v+110*t*(1+int(q*4)))%110)
        br(u*100,y-5,1,1+round(q*3),mix('43497b','fefffc',h))
    x=50+round(19*sin(s*2));y=67+round(4*sin(s*4))
    for j in range(3):
        q=(t*6+j/3)%1
        xx=50+round(19*sin(s*2-q*tau/3));yy=y-61*q
        for sign in (-1,1):br(xx+sign*7,yy,1,7,'6dfbf9')
        if q>.79:
            for a,b in regular(7,25*(q-.79)*3,0,xx,yy+9):br(a,b,2,2,'ffc465')
    for j in range(3):
        u=(t*2+j/3)%1
        cx=50+round(32*sin(2*s+j*2))
        cy=9+int(u*37)
        pixelmap('..r...r.. .rrrrrrr. rrwwrwwrr rrrrrrrrr r.r...r.r',cx-8,cy,{'r':'ff6089' if j%2 else 'b377ff','w':'ffeac0'},2)
    for sign in (-1,1):
        br(x-2+5*sign,y+8,4,8+round(3*sin(24*s)),'ff5148');br(x-1+5*sign,y+8,2,6,'ffee91')
    pixelmap('.....w..... ....www.... ....wcw.... ....wcw.... .w.wwcww.w. .wrwcbcrrw. wwwwwwwwwww w.brbrbrb.w ..bb...bb..',x-10,y-9,{'w':'e5faff','r':'ee4f63','b':'4973e5','c':'55dfff'},2)
    return end(.43)
def balloon(t):
    s=tau*t
    start('3178b7 92dce3 d7eee2 fbe6c5')
    cir(35,24,13,'fff3be')
    for j in range(10):
        x=(j*31-t*178)%178-37
        cloud(x,31+j*6,'faf5db','98c7e4')
    x=50+int(5*cos(s));y=41+round(4*cos(2*s))
    navy='523256'
    for k in (-1,1):ln([(x+k*10,y+12),(x+k*8,y+22)],navy,1)
    br(x-13,y+21,28,8,navy);br(x-11,y+21,23,5,'de8043')
    for j in range(5):br(x-9+5*j,y+22,3,2,'ffefba')
    fill([(x-21,y-3),(x-34,y-15),(x-35,y+14),(x-24,y+4)],navy)
    br(x-33,y-8,5,17,'e14442')
    cir(x,y,29,navy,17);cir(x,y-1,28,'cd4455',15)
    for k in (-1,1):
        cir(x,y+k*5,25,'fa7c48' if k==-1 else 'a53a53',10)
    cir(x,y,28,'ffcf83',6);cir(x,y,28,'fa8053',3)
    for i in range(5):
        cx=x+(i-2)*9
        ln([(cx,y-10),(cx-2,y-2),(cx,y+11)],'ffebbc')
    br(x-11,y-13,15,2,'fff2c9')
    br(x-15,y-11,7,2,'ffdf91')
    br(x-19,y+23,4,2,navy)
    cir(x-19,y+24,1,navy,round(5*abs(cos(s*19)))+1)
    for j in range(4):cloud((j*50-400*t)%200-49,82+j*3,'fffae7','c3c6d9',2)
    return end()
def ghost(t):
    s=tau*t
    start('160d31 503876 cb7998 351d46')
    stars(t,0)
    cir(64,27,13,'ffd481');cir(69,24,12,'57315b')
    ink='21162f'
    for x,y in [(15,38),(86,38),(82,54),(1,60)]:
        br(x,y,15,53,ink)
        fill([(x-4,y),(x+6,y-23),(x+17,y)],ink)
        for i in range(2):br(x+4+i*5,y+5,2,6,'ffaf56')
    for i in range(7):
        x=(i*23+t*138)%138-12
        y=round(30+18*sin(i+s))
        v=round(3*sin(9*s+i))
        fill([(x-6,y-v),(x-1,y-1),(x,y-2),(x+2,y-1),(x+6,y-v),(x+4,y+2),(x+2,y+1),(x,y+4),(x-3,y+1),(x-4,y+3)],ink)
    cir(50,105,66,ink,34)
    for x,y in [(23,64),(66,66),(32,76),(78,61)]:
        br(x,y,4,14,'322248');br(x-3,y+3,10,3,'322248')
    x=47+round(10*sin(s));y=47+round(5*cos(s*3))
    cir(x,y,14,'87dce9');br(x-14,y,29,15,'87dce9')
    cir(x,y-2,13,'f2f8f2');br(x-13,y-1,27,14,'f2f8f2')
    for j in range(4):cir(x-11+7*j,y+13+round(2*cos(j*2+5*s)),3,'f2f8f2')
    for k in (-1,1):
        br(x+k*6-1,y-3,3,6 if sin(s*3)<.94 else 1,ink);br(x+k*9-2,y+3,4,2,'f995b3')
    br(x-1,y+2,3,2,ink)
    for j in range(11):
        y0=95-j%3*3
        cx=15+j*7+round(2*sin(j+3*s))
        cy=70+j%3*5-round(4*abs(sin(s*2+j)))
        br(cx,y0-18,1,17,'473867');br(cx-2,cy,5,2,'ff8c43');br(cx-1,cy-2,3,4,'ffda66')
    return end(.19)
def cat(t):
    s=tau*t
    start('100c3c 563885 f59a92 f98f5a')
    stars(t,1,80);cir(55,36,23,'ffe6b4')
    for j in range(2):
        for i in range(14):
            x=(i*9-t*126*(j+1))%126-13
            y=int(58+j*8+9*sin(i*8+j*4))
            br(x,y,11,45,'493164' if not j else '211e4c')
            for k in range(6):
                if (i*k*7+j)%5>1:br(x+2+(k%2)*4,y+3+k//2*5,2,2,'ff98a4')
    ink='11142f';x=48;y=51+round(sin(s*3))
    br(0,74,100,26,'15162e');br(0,74,100,2,'866177')
    ps=bez((x+10,69),(90,72),(68+20*sin(s*2),38),(82+4*sin(s*2),44),36)
    ln(ps,ink,5);ln(ps[-5:],'f3cd95',4)
    cir(x+4,63,13,ink,11)
    cir(x-1,60,8,ink,13)
    for k in (-1,1):
        br(x+6*k-3,70,7,4,ink);br(x+6*k-4,72,7,2,'f1bc8a')
        fill([(x+k*14,y-3),(x+k*13,y-19),(x+k*4,y-8)],ink)
        fill([(x+k*12,y-8),(x+k*12,y-15),(x+k*8,y-10)],'ee749a')
    cir(x,y,14,ink,11)
    for k in (-1,1):
        cir(x+6*k-1,y,3,'ffcf52',0 if sin(2*s)>.95 else 3)
        br(x+6*k-2+int(2*sin(s)),y-3,2,6,ink)
        for j in range(2):ln([(x+8*k,y+3),(x+18*k,y+1+j*6)],'654d77')
    br(x-1,y+3,2,1,'ff87a2')
    br(x-8,60,17,2,'d54c6b');cir(x,63,2,'ffc069')
    return end(.21)
ITEMS={'viajante':(walker,8,.35),'robo':(bot,6,.16),'arcade':(arcade,6,.4),'zepelim':(balloon,12,.57),'fantasma':(ghost,8,.2),'gato':(cat,10,.54)}
if __name__=='__main__':run(ITEMS,'pixel')
