// SL Studio. Compositor de tamanho fixo, sem janelas, captura, threads ou E/S.
// As coordenadas das cenas usam a mesma escala 800×800 da versão de referência.
// A cobertura é calculada no píxel final para evitar a redução de uma imagem a cada quadro.
#include <cstdint>
#include <cstring>
#include <cmath>
#include <array>
#include <algorithm>
using std::cos;using std::sin;using std::sqrt;
using std::min;using std::max;
using u=uint32_t;
using d=double;
constexpr int L=400;
constexpr size_t bytes=size_t(L)*L*4;
constexpr d pi=3.141592653589793, tau=2*pi;
constexpr u rgb(unsigned r,unsigned g,unsigned b){return r|(g<<8)|(b<<16);}
constexpr u white=rgb(254,253,255),black=rgb(4,6,16);
struct Point {d x=400,y=400;};
constexpr Point O{};
Point polar(d r,d a){return {400+r*cos(a),400+r*sin(a)};}
d sq(d x){return x*x;}
u lerp(u x,u y,u k) {
    constexpr u mask=0xff00ffu;
    return (((((x&mask)*(256-k)+(y&mask)*k)>>8)&mask)|
                ((((x&0xff00u)*(256-k)+(y&0xff00u)*k)>>8)&0xff00u));
}
u mix(u x,u y,d k){return lerp(x,y,u(std::clamp(k*256+.5,0.,256.)));}
u mul(u x,d k){return mix(0,x,k);}
int lo(d v){return std::clamp(int(std::floor(v)),0,L);}
int hi(d v){return std::clamp(int(std::ceil(v))+1,0,L);}
const auto intensity=[](){
    std::array<unsigned short,2049> out{};
    for(int i=0;i<2048;i++)out[i]=static_cast<unsigned short>(.5+256*std::pow(1.-sqrt(i/2048.),2.4));
    return out;
}();
struct Canvas {
    u* dst;
    const d t,p;
    const float* v;
    const u a,b,middle;
    u tone(d k) const {
        if(middle==0xffffffffu)return mix(a,b,k);
        return k<.5?mix(a,middle,k*2.):mix(middle,b,2.*k-1.);
    }
    u* row(int y){return dst+L*y;}
    static void dot(u& x,u c,d w) {
        if(w>=1.)x=c;
        else if(w>0.)x=lerp(x,c,u(w*256+.5));
    }
    void glow(Point c,d r,u ink){
        d cx=c.x*.5-.5,cy=c.y*.5-.5;
        r*=.5;
        const int x0=lo(cx-r),x1=hi(cx+r),y1=hi(cy+r);
        const d k=2048./sq(r);
        for(int y=lo(cy-r);y<y1;y++){
            u* line=row(y);
            const d base=sq(y-cy)*k;
            for(int x=x0;x<x1;x++){
                int w=int(base+sq(x-cx)*k);
                if(w<2048 && intensity[w])line[x]=lerp(line[x],ink,intensity[w]);
            }
        }
    }
    void circle(Point c,d r,u color,d width=0){
        r*=.5;
        const d x0=c.x*.5-.5,y0=c.y*.5-.5,R=r+.5;
        d inner=width?max(0.,r-width*.5-.5):0.;
        int last=hi(y0+R);
        for(int y=lo(y0-R);y<last;y++){
            d y2=sq(y-y0),w=sqrt(max(0.,sq(R)-y2));
            d blank=sqrt(max(0.,sq(inner)-y2));
            int from=lo(x0-w),to=hi(x0+w);
            u* q=row(y);
            for(int x=from;x<to;x++){
                if(blank>1 && x>x0-blank && x<x0+blank){
                    x=min(to-1,int(x0+blank));
                    continue;
                }
                d dist=sqrt(y2+sq(x-x0));
                dot(q[x],color,inner?min(R-dist,dist-inner):R-dist);
            }
        }
    }
    void line(Point x,Point y,d width,u color,d alpha=1.){
        d ax=.5*x.x-.5,ay=.5*x.y-.5,bx=.5*y.x-.5,by=.5*y.y-.5;
        d dx=bx-ax,dy=by-ay,m=sq(dx)+sq(dy);
        d r=width*.25+.5,div=m>1.e-9?1./m:0.;
        int y1=hi(max(ay,by)+r);
        d inv=std::abs(dy)>1.e-5?dx/dy:0.;
        for(int j=lo(min(ay,by)-r);j<y1;j++){
            d left=min(ax,bx),right=max(ax,bx);
            if(std::abs(dy)>2*r && std::abs(dx)>r){
                d ix=(j-ay)*inv+ax,extra=r*std::abs(inv);
                left=max(left,ix-extra);right=min(right,ix+extra);
            }
            int to=hi(right+r);
            u* q=row(j);
            for(int i=lo(left-r);i<to;i++){
                d h=std::clamp(((i-ax)*dx+(j-ay)*dy)*div,0.,1.);
                d cover=r-sqrt(sq(i-ax-dx*h)+sq(j-ay-dy*h));
                dot(q[i],color,alpha*min(1.,cover));
            }
        }
    }
    void arc(d r,d start,d end,u color,d width) {
        d x0=start*tau/360.,s=(end-start)*tau/360.;
        int count=1+int(std::abs(s)*r/8);
        Point prev=polar(r,x0);
        for(int i=1;i<=count;i++){
            Point next=polar(r,x0+s*i/count);
            line(prev,next,width,color);prev=next;
        }
    }
    d level(d frac) const {
        d n=std::clamp(frac*30.,0.,30.);
        int i=int(n);
        return v[i]+(n-i)*(v[i+1]-v[i]);
    }
    void spectrum(){
        glow(O,355,mul(tone(.55),.41+.34*p));
        for(int i=0;i<80;i++){
            d q=tau*i/80-pi*.5,h=v[int(std::abs(i-40)*.7995)];
            u c=tone(.5+.48*sin(q+.25*sin(t*1.6)));
            d start=171+17*p,end=start+24+126*h+16*p;
            line(polar(start,q),polar(end,q),9,mul(c,.48+.5*h));
            circle(polar(end,q),5,mix(c,white,.28));
            line(polar(337,q),polar(345+10*h,q),3,mul(c,.43));
        }
        circle(O,151+p*16,rgb(9,14,28));
        circle(O,151+p*16,mul(a,.68),3);
        glow({400,415},150,mul(a,.29+.3*p));
        for(int i=0;i<13;i++){
            d r=(15+88*v[(i*3+5)%32]+12*p)*(1-std::abs(i-6)/7.);
            d x=400.+16*(i-6),w=max(0.,r-5);
            line({x,400-w},{x,400+w},10,mix(tone(i/12.),white,.26));
        }
    }
    void pulse(){
        glow(O,461,mix(mul(b,.65),a,.28+.46*p));
        for(int i=0;i<6;i++) {
            d base=(i+.18)/6,cycle=base+t*.29;
            cycle-=std::floor(cycle);
            d k=std::pow(1-cycle,.85);
            circle(O,118+222*cycle+22*p,mul(tone(base*.94),.09+.74*k+p*.14),2+k*6);
        }
        for(int i=0;i<72;i++){
            d q=tau*i/72;
            circle(polar(338-21*v[i%32],q),2+4*v[i%32],tone((1+cos(q))*.5));
        }
        d r=108+68*p+27*v[1];
        circle(O,r,mul(b,.31));circle(O,r,mix(a,white,.53),4);
        glow({400-r*.26,400-r*.3},r*1.33,mix(a,white,.48));
        arc(r-17,199,262,mix(a,white,.64),5);
        arc(r-12,28,86,mul(b,.98),4);
        for(int i=0;i<22;i++)circle(polar(r+17,i*tau/22+t*.41),2+3*v[i],mix(a,white,.4));
    }
    void vinyl(){
        for(int i=0;i<96;i++){
            d q=tau*i/96,r=365+10*p;
            line(polar(r,q),polar(r+3+16*v[i%32],q),6,tone(.5+.5*cos(q)));
        }
        circle(O,128,mul(a,.85+.15*p));circle(O,128,rgb(4,9,14),5);
        d spin=t*90,ca=cos(t*pi*.5),sa=sin(t*pi*.5);
        for(int y=139;y<=260;y++){
            for(int x=139;x<=260;x++){
                d X=x-199.5,Y=y-199.5,r=sq(X)+sq(Y);
                if(r>sq(60.5))continue;
                d px=X*ca+Y*sa,py=Y*ca-X*sa;
                if(py>=0 && px> -4.33148*py)row(y)[x]=b;
                if(r<=sq(57.) && py>.26795*px && py<.78129*px)row(y)[x]=mix(a,white,.41);
            }
        }
        circle(O,88,rgb(14,18,30),2);
        arc(79,spin+100,spin+245,rgb(21,23,41),7);
        circle(O,38+10*p,black);circle(O,38+10*p,white,3);circle(O,8,white);
        d x=526+8*p+6*sin(t*.4),y=541;
        auto arm=[&](d s,d w,u c){
            line({613+s,161+s},{648+s,220+s},w,c);
            line({648+s,220+s},{599+s,470+s},w,c);
            line({599+s,470+s},{x+s,y+s},w,c);
        };
        arm(7,26,black);arm(0,20,rgb(95,117,131));arm(0,10,rgb(220,225,230));
        Point base={618,187};
        circle(base,45,rgb(43,52,71));circle(base,45,rgb(192,203,210),6);
        circle(base,25,rgb(7,11,25));circle(base,25,a,3);
        line({x+27,y-27},{x-22,y+22},53,rgb(14,18,31));
        line({x+19,y-22},{x-19,y+18},39,mix(a,white,.18));
    }
    void waves(){
        glow({400,390},444,mul(tone(.5),.30+.13*p));
        for(int i=1;i<12;i++){
            d w=sqrt(sq(322)-sq(i*51-306)),y=94.+i*51;
            line({400-w,y},{400+w,y},1,rgb(38,49,72));
        }
        static const auto bound=[](){
            std::array<d,99> shape{};
            for(int i=0;i<99;i++)shape[i]=std::pow(max(0.,sin(pi*i/98)),1.37);
            return shape;
        }();
        for(int k=0;k<12;k++){
            d phi=k/11.;
            u ink=tone(phi),color=mul(ink,k%4==0?1.:.7);
            Point prev,glint;
            int star=int(49.5+39*sin(t*1.7+k*1.6));
            for(int i=0;i<99;i++){
                d frac=i/98.,rad=1.5*tau*frac+phi*2.7+t*2.8;
                d amp=71+146*level(frac)+85*p;
                Point pt={60+680*frac,400+bound[i]*((.88*sin(rad)+.3*sin(1.7*rad+.3*k-t*.65))*amp+(phi-.5)*143)};
                if(i==star)glint=pt;
                if(i)line(prev,pt,k%4==0?5:2,color);
                prev=pt;
            }
            if(k%3==0)circle(glint,5+p*3,mix(ink,white,.6));
        }
        for(int i=0;i<32;i++){
            d x=400+(i-15.5)*12,h=6+v[i]*36;
            line({x,161},{x,161-h},5,tone(i/31.));
            line({x,639},{x,639+h},5,tone(i/31.));
        }
    }
    void aurora(){
        glow({400,369},390,mul(tone(.46),.28+.18*p));
        for(int j=0;j<2;j++){
            Point prev;
            for(int i=0;i<L;i++){
                d f=i/399.,q=f*tau,h=level(f);
                d y=319+111*j+68*sin(q*1.2-t*.51+1.6*j)+39*sin(2.5*q+t*.91)-24*p;
                d amp=81+(94+113*h+59*p)*(.5+.5*sq(sin(q*.8+t*.56+j)));
                u c=tone(.5+.49*sin(q*.8+t*.5+j*2));
                d alpha=(.59+.4*h)*(.58+.19*p),factor=2./amp;
                int end=hi(y*.5);
                for(int k=lo((y-amp)*.5);k<end;k++){
                    d v0=1-(y*.5-k)*factor;
                    if(v0>0)dot(row(k)[i],c,alpha*v0*v0*v0);
                }
                Point next={2.*i+1,y};
                if(i)line(prev,next,3,tone(.43*j),.68);
                prev=next;
            }
        }
        glow({514,238},93+24*p,mul(white,.93));
        circle({514,238},25+8*p,rgb(234,247,255));
        const u inks[]={rgb(24,37,60),rgb(11,19,37),rgb(6,9,21)};
        for(int n=0;n<3;n++){
            Point prev;
            for(int i=0;i<L;i++){
                d r=(i*2+1)/7.;
                d y=520+68*n+45*sin(r*.112+n+1)+32*cos(r*.21+2*n)+8*sin(r*.95);
                Point next={2.*i+1,y};
                for(int k=lo(y*.5);k<L;k++)row(k)[i]=inks[n];
                if(n<2&&i)line(prev,next,2,a,(78.-20*n)/255.);
                prev=next;
            }
        }
    }
    void orbit(){
        glow(O,375,mul(b,.42+.28*p));
        Point dots[4];
        for(int i=0;i<4;i++){
            d angle=i*pi/4+t*.072,r=255+53*v[2+i*6]+26*p;
            d ca=cos(angle),sa=sin(angle);
            u c=tone(i/3.);
            auto at=[&](d q)->Point{
                d x=r*cos(q),y=(88+18*i)*sin(q);
                return {400+x*ca-y*sa,400+x*sa+y*ca};
            };
            Point prev=at(0);
            for(int j=1;j<=112;j++){
                Point pt=at(tau*j/112);
                line(prev,pt,3,mul(c,.46));prev=pt;
            }
            d dir=(i%2)?-1.:1.,phase=t*(.84+.24*i)*dir+i*2.8;
            for(int j=13;j>=1;j--)circle(at(phase-j*.068*dir),(15-j)*.63,mul(c,1.-(j-1)*.05));
            dots[i]=at(phase);
        }
        circle(O,82+20*p,mul(a,.25));circle(O,82+20*p,a,3);
        glow({376,380},99+18*p,mix(a,white,.7));
        for(int i=0;i<4;i++){
            u c=tone(i/3.);
            d r=12+19*v[4*i]+9*p;
            Point pt=dots[i];
            glow(pt,r*2,c);circle(pt,r,mix(c,white,.17));
            circle(pt,r,mix(c,white,.73),2);
            circle({pt.x-r*.25,pt.y-r*.32},r*.25,white);
        }
    }
};
extern "C" __declspec(dllexport) int sl_frame3(
    u* dst,size_t n,const u* base,size_t count,int kind,d seconds,d pulseValue,
    const float* values,size_t dims,u first,u second,u middle) noexcept {
    if(!dst || !base || !values || n!=bytes || count!=bytes || dims!=32 || kind<0 || kind>=6 ||
       !std::isfinite(seconds) || std::abs(seconds)>1e10 || !std::isfinite(pulseValue) ||
       pulseValue<0 || pulseValue>1)return 0;
    for(int i=0;i<32;i++){
        if(!std::isfinite(values[i]) || values[i]<0.f || values[i]>1.f)return 0;
    }
    std::memcpy(dst,base,bytes);
    Canvas render={dst,seconds,pulseValue,values,first,second,middle};
    switch(kind){
        case 0:render.spectrum();break;
        case 1:render.pulse();break;
        case 2:render.vinyl();break;
        case 3:render.waves();break;
        case 4:render.aurora();break;
        case 5:render.orbit();break;
        default:return 0;
    }
    return 1;
}

extern "C" __declspec(dllexport) int sl_frame(
    u* dst,size_t n,const u* base,size_t count,int kind,d seconds,d pulseValue,
    const float* values,size_t dims,u first,u second) noexcept {
    return sl_frame3(dst,n,base,count,kind,seconds,pulseValue,values,dims,first,second,0xffffffffu);
}
