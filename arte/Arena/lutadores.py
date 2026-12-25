"""Poses e pontos de apoio das células originais. Coordenadas em pixels no atlas."""
from palco import *
# Centro do cinto, cabeça, ponto de contato, escala da célula.
A=[
(150,117,155,37,206,70,300),
(432,208,510,139,544,286,300),
(765,158,869,119,725,139,300),
(1078,174,1119,92,1237,122,300),
(143,449,158,366,228,440,301),
(410,476,395,389,610,452,310),
(757,438,716,366,916,344,335),
(1096,456,1066,381,1157,327,320),
(150,770,165,685,223,702,300),
(463,728,388,663,466,715,305),
(748,736,656,695,709,711,328),
(1113,789,1168,739,1145,913,300),
(168,1067,145,979,232,1068,315),
(442,1114,493,1017,395,1090,309),
(739,1101,762,1013,909,1047,317),
(1094,1064,1096,982,1157,1040,310)]
B=[
(163,125,179,46,252,89,296),
(427,179,536,137,560,288,300),
(751,176,877,138,730,153,307),
(1071,172,1116,90,1235,125,300),
(145,441,156,366,242,429,306),
(420,464,414,392,611,454,309),
(748,447,748,378,899,358,322),
(1093,468,1089,401,1163,341,308),
(145,776,161,691,212,714,299),
(485,740,410,667,462,713,300),
(753,744,676,707,721,722,322),
(1085,817,1142,737,1143,905,300),
(164,1075,161,987,249,1082,311),
(460,1124,495,1022,394,1106,307),
(751,1110,762,1017,897,1044,315),
(1099,1070,1095,986,1170,1048,317)]
A.extend([(154,147,160,63,224,98,315),(448,150,492,78,398,58,306),
 (748,155,776,63,888,100,317),(1095,156,1140,92,1240,110,334),
 (134,433,143,536,205,381,300),(445,432,412,363,567,327,326),
 (792,480,781,397,774,324,315),(1068,495,1110,424,1135,574,308)])
B.extend([(151,788,166,667,222,717,323),(449,781,500,697,383,686,320),
 (738,789,781,678,891,723,322),(1096,793,1142,714,1249,744,339),
 (120,1076,137,1163,224,1026,305),(440,1067,417,991,562,967,333),
 (788,1108,785,1011,772,951,310),(1064,1128,1122,1065,1139,1221,309)])
@memo(7)
def atlas(name):
    tex=asset(name)
    n,_,boxes,_=cv.connectedComponentsWithStats((tex[:,:,3]>160).astype(np.uint8))
    shapes=sorted([tuple(map(int,s[:4])) for s in boxes[1:] if s[4]>tex.shape[0]*tex.shape[1]*.0017],key=lambda q:q[1]+q[3]*.5)
    assert len(shapes)==16,(name,shapes)
    return sum([sorted(shapes[4*i:4*i+4]) for i in range(4)],[])
def unit(who,pose):
    return (A if not who else B)[pose]
def frame(who,pose):
    name=('nira','varko')[who] if pose<16 else 'combos'
    idx=pose if pose<16 else pose-16+who*8
    x,y,w,h=atlas(name)[idx]
    return asset(name)[max(0,y-3):y+h+3,max(0,x-3):x+w+3],x-3,y-3
class Rival:
    def __init__(self,who,pose,x,y,h,deg=0,facing=None):
        self.who=who;self.pose=pose
        self.xy=x,y
        self.h=h
        self.facing=facing or (1 if not who else -1)
        self.a=math.radians(deg*self.facing)
        self.color=('0de1ff','ff3c26')[who]
        self.dark=('073a99','971329')[who]
        self.light=('91fffe','ffc04d')[who]
        self.px,self.py,hx,hy,cx,cy,ref=unit(who,pose)
        self.scale=h/ref
        self.head=self.screen(hx,hy)
        self.hit=self.screen(cx,cy)
    def screen(self,x,y):
        return offset(self.xy,*rotated((x-self.px)*self.scale*self.facing,(y-self.py)*self.scale,self.a))
    def body(self,alpha=1.,light=None):
        src,left,top=frame(self.who,self.pose)
        rendercel(src,self.xy,self.scale,self.a,self.facing,(self.px-left,self.py-top),alpha,light)
