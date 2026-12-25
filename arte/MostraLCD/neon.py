from arte import *
from natureza import mountain,reflect
def outrun(t):
    s=tau*t
    canvas(bg('100931 622074 d4358f 230c4f 08031c',vertical=True));sky(t,96)
    x=200+28*sin(s);y=163
    halo(x,y,209,'ff5e39',.51)
    for h in range(-95,91):
        if h>0 and h%15<3+h//24:continue
        u=sqrt(95**2-h**2)
        line((x-u,y+h),(x+u,y+h),mix('ffed5e','fa257a',(95+h)/180),1.25)
    for i in range(3):mountain(217+9*i,33,'43145b' if i==0 else '180b39',sin(s)*(i+1)-i,i*64+3)
    box(0,231,400,400,'100721')
    dest=200+26*sin(s)
    for i in range(-13,14):line((dest,230),(200+i*68,401),'7624a4',1.45)
    for i in range(22):
        z=((t*16+i)%22)/22
        yy=231+175*z**3
        line((0,yy),(400,yy),mix('4d1f87','ff42c5',z),1.35)
    poly([(dest-16,230),(dest+16,230),(386,401),(14,401)],'14092f')
    for sign in (-1,1):
        for k in (0,1):line((dest+sign*(15+6*k),231),(200+sign*(185+19*k),400),'ff54b7' if k else '59f3ff',2.4)
    for i in range(11):
        z=((t*18+i)%11)/11
        d=z*z
        u=(z+.037)**2
        poly([(dest+(200-dest)*d-6*d,230+173*d),(dest+(200-dest)*d+6*d,230+173*d),
              (dest+(200-dest)*u+6*u,230+173*u),(dest+(200-dest)*u-6*u,230+173*u)],'ffd4f7')
    for sign in (-1,1):
        for i in range(5):
            z=((t*4+i)%5)/5
            px=dest+sign*(39+260*z*z);py=230+104*z*z
            h=20+159*z*z
            line((px,py),(px,py-h),'0a031f',h/19)
            for k in range(8):
                a=k*tau/8
                q=bez((px,py-h),(px+.29*h*cos(a),py-h-h*(.41+.36*sin(a))),
                      (px+.53*h*cos(a),py-h-h*(.23+.40*sin(a))),(px+.56*h*cos(a),py-h+h*(.07-.25*sin(a))),11)
                stroke(q,'160529',h*.04)
                for j in range(2,len(q)):
                    line(q[j],(q[j][0]+cos(a)*h*.07,q[j][1]+h*.11),'160529',h*.013)
    return finish(.77,138)
def towers(t,j,base,clr):
    for i,(u,v,o,k,q,h) in enumerate(seeds(104+j,20)):
        x=(i*30-t*600*j)%600-60
        w=round(13+29*q)
        a=base-(95+88*cos(i*j)**2)*v-43
        box(x,a,x+w,base+8,clr)
        if i%2:line((x+7,a),(x+7,a-19),clr,2);disc(x+7,a-19,1.2,'ff464f')
        for n in range(0,int(base-a-6),7):
            if cos(i*n+q)>.26:line((x+2,a+4+n),(x+w-5,a+4+n),mix('333982','f866bd' if u>.6 else '3ae0f8',.38+h*.59),1.3)
        if h>.55:box(x+w-4,a+2,x+w,a+27,'f958a4')
def train(t):
    v=t*tau
    canvas(bg('100a30 28397b f27a8f 48224d 0b1236',vertical=True))
    disc(269,104,48,'ffadab');halo(269,104,124,'ff6678',.33)
    towers(t,0,243,'332455');towers(t,1,266,'161336')
    reflect(finish(),248,t,'b12372 162663 180f35',.55)
    for j in range(3):
        y=248+j*6
        line((0,y),(400,y),'08132d',3)
    for j in range(3):
        x=(j*165-t*990)%495-32
        box(x-11,257,x+9,429,'0e1028');line((x-11,257),(x-11,385),'ce517d',2)
    for i in range(5):
        x=(i*169+t*1690)%845-196
        box(x,197,x+164,244,'171331')
        box(x,195,x+164,199,'fff096')
        box(x,232,x+164,238,'ef4781')
        for j in range(7):
            a=x+8+j*22
            box(a,204,a+16,222,'ffcb7a' if j%3 else 'ffa457');box(a,206,a+15,211,'fffcbb')
            if j%2==0:
                disc(a+6,215,3,'7d3e60');box(a+3,218,a+9,222,'7d3e60')
    for i in range(5):
        x=(i*134-t*1340)%670-64
        line((x,402),(x,238),'091122',6);line((x,291),(x+140,246),'091122',5)
        line((x,260),(x,147),'0a0b22',3)
        line((x,146),(x+19,146),'cffbfd',3);halo(x+10,146,40,'5897ff')
    for i,(u,z,k,h,w,b) in enumerate(seeds(66,206)):
        x=(u*490-t*490)%490-40;y=(z*440+t*440*(4+int(k*4)))%440-22
        line((x,y),(x-3,y+8+11*w),mix('384885','93c7ff',.62*b),.53+h*.44)
    return finish(.51,144)
def gate(t):
    s=tau*t
    x=200+57*cos(s);y=200+46*sin(s*2)
    canvas(bg('981e9c 250e62 0b0625 020516',x,y,198))
    def ring(n):
        pos=n/23;acc=pos**2.5
        a=.49*cos(1.7*pos+s*2)+1.4*pos+.9*sin(s)
        return regular(6,7+319*acc,a,x+(200-x)*pos,y+(200-y)*pos)
    for i in range(24):
        z=(i+t*8)%24
        a,b=ring(z),ring(z+1)
        if z>22:continue
        u=z/23
        c=mix('48e7ff','ff2589',.5+.5*cos(i*pi/2))
        alpha=ease(0,4,z)*ease(23,20,z)
        stroke(a,fade(c,alpha),.8+2.6*u,True)
        for j in range(6):
            line(a[j],b[j],fade('50398d',alpha),1.7)
            if i%2==0:dot(a[j],2.2*u,fade('fffcdc',alpha))
    # A repetição espacial é de quatro anéis.
    halo(x,y,73,'dc21ff',.78)
    star(x,y,26,'ffe2fc',s,6,.24)
    return finish(1.45,69)
@memo(1)
def runes():
    data=[]
    for i in range(35):
        q=Image.new('RGB',(16,20));d=ImageDraw.Draw(q)
        f=ImageFont.truetype('C:/Windows/Fonts/msgothic.ttc',15)
        d.text((8,10),chr(0x30a2+i*2),font=f,anchor='mm',fill='white')
        data.append(np.array(q)[:,:,0])
    return np.array(data)
def matrix(t):
    z=np.zeros((400,400,3),'uint8');v=t*tau
    glyphs=runes()
    for i in range(25):
        offset=(i*137)%400
        k=1+(i%4)
        head=(offset+t*400*k)%400
        for j in range(20):
            a=i*13+j
            n=(a+j*13+round(1.5*sin(2*v+j*11+i*7)))%len(glyphs)
            phase=(head-j*20)%400
            m=max(.04,1-phase/(260+32*cos(i)))**1.35
            color=([167,255,215] if phase<20 else [17,241,128] if i%4 else [35,191,223])
            z[j*20:j*20+20,i*16:i*16+16]=glyphs[n][:,:,None]*(np.float32(color)*m/255)
    return glow(cv.addWeighted(z,1.26,cv.GaussianBlur(z,(0,0),1.7),.8,0),1.4,36)
def racer(t):
    v=t*tau
    canvas(bg('080825 392261 bd427c 201337 0b1026',vertical=True))
    halo(185,133,130,'ff3b4e',.81)
    towers(t,0,203,'221543')
    p=(200+87*cos(v),176+8*sin(v*3))
    poly([p,(589,400),(-193,400)],'120b22')
    def at(j,q):return (p[0]+(200+280*j-p[0])*q,p[1]+(400-p[1])*q)
    for sign in (-1,1):
        for j in (1,1.25,1.32):
            line(p,at(j*sign,1),'2fcde9' if j==1 else 'cd3476',2.1)
        for k in range(11):
            a=(k+t*28)%11/11
            q=a*a
            u,w=at(sign*1.14,q)
            H=270*q
            line((u,w),(u,w-H),'372871',max(1,q*9))
            line((u,w-H),(u-58*q*sign,w-H),'ffdeba',q*9)
            if q>.08:halo(u,w-H,51*q,'fd4482',.58)
            j=.38*sign
            line(at(j,q),at(j,(a+.026)**2),'d492b7',5*q)
    x=200+35*sin(v);y=263+2*cos(v*21)
    a=.07*cos(v)
    def panel(pts,c):poly(trans(pts,x,y,a),c)
    panel([(-83,-24),(-48,-62),(48,-62),(83,-24)],'a14bed')
    panel([(-71,-27),(-44,-58),(43,-58),(71,-27)],'0e1731')
    for j in range(5):line(*trans([(-44-j*5,-56+j*6),(44+j*5,-56+j*6)],x,y,a),'473971',2)
    for sign in (-1,1):
        box(x+sign*74-13,y-14,x+sign*74+13,y+30,'080918')
    panel([(-91,-24),(-73,-30),(72,-30),(91,-24),(84,18),(-84,18)],'433072')
    panel([(-87,-17),(87,-17),(82,5),(-82,5)],'0c0a23')
    line(*trans([(-90,-24),(90,-24)],x,y,a),'ff52c6',3)
    line(*trans([(-84,-10),(84,-10)],x,y,a),'ff1558',3)
    for sign in (-1,1):
        u=x+sign*56
        for j in (-1,1):
            p=trans([(56*sign+j*11,-8)],x,y,a)[0]
            dot(p,7,'ff2939');dot(p,4,'ffcb84',2)
        halo(u,y-7,37,'ff0849',.96)
        line((u,y+20),(u+sign*15,y+77),'f32161',2)
        for k in (-1,1):
            disc(u+5*k,y+16,6,'0d0e25')
            disc(u+5*k,y+16,3,'54cfff')
    halo(x,y+30,91,'4224d5',.7)
    return finish(.85,88)
def festival(t):
    v=tau*t
    canvas(bg('17142d 462158 b9445b f39255 191126',vertical=True));sky(t,125)
    disc(190,166,78,'ffc368')
    mountain(266,90,'752144',2);mountain(302,94,'311231',3)
    ink='211028'
    def pagoda(x,y,k):
        line((x,y-222*k),(x,y),ink,2*k)
        for n in range(4):
            h=y-47*k*n;r=(58-9*n)*k
            box(x-r*.56,h-36*k,x+r*.56,h,ink)
            for j in range(-2,3):box(x+j*r*.19-3*k,h-24*k,x+j*r*.19+2*k,h-8*k,'ff9354')
            for sign in (-1,1):
                poly([(x,h-66*k),(x+sign*r*.25,h-49*k),(x+sign*r*.9,h-39*k),(x+sign*r,h-45*k),(x+sign*r*.91,h-30*k),(x,h-28*k)],ink)
        for j in range(4):disc(x,y-(206+j*6)*k,3*k,ink)
    pagoda(97,309,.53);pagoda(247,323,.98);pagoda(369,313,.44)
    reflect(finish(),308,t,'fa683d 331339',.55)
    for i,(u,r,l,b,h,k) in enumerate(seeds(387,70)):
        q=(u+t*(1+(i%4==0)))%1
        x=400*r+17*sin(tau*q+u*5);y=440-470*q;size=1.6+10*k**3
        ellipse(x,y,size*.76,size,'ff8439')
        ellipse(x,y+size*.22,size*.64,size*.8,'ffbe52')
        ellipse(x,y+size*.47,size*.46,size*.43,'ffe8a6')
        line((x-size*.5,y+size),(x+size*.5,y+size),'642042',.9)
        halo(x,y,3.8*size,'ff621e',.48)
    return finish(.45,155)
ITEMS={'outrun':(outrun,8,.28),'expresso':(train,10,.61),'portal':(gate,8,.67),'chuva':(matrix,8,.14),'asfalto':(racer,8,.41),'lanternas':(festival,12,.57)}
if __name__=='__main__':run(ITEMS,'neon')
