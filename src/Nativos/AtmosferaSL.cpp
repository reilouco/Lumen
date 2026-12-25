// Quatro paisagens a partir dos pontos RGB da SL. Apenas memória do chamador.
// O campo de coordenadas e o ruído periódico são construídos uma vez por processo.
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <array>
namespace {
constexpr int N=256, count=N*N;
constexpr float tau=6.28318530718f;
struct Color {
    float r,g,b;
    Color operator+(Color a) const{return {r+a.r,g+a.g,b+a.b};}
    Color operator*(float s) const{return {r*s,g*s,b*s};}
};
float sat(float v){return std::clamp(v,0.f,1.f);}
float mix(float a,float b,float w){return a+(b-a)*w;}
Color lerp(Color a,Color b,float w){return a*(1-w)+b*w;}
float fade(float a){a=sat(a);return a*a*(3-2*a);}
float sq(float x){return x*x;}
float peak(float delta,float sharp){return 1.f/(1.f+sq(delta*sharp));}
struct Field { float x,y,r,turb,depth,u,v,rel,star; };
struct World {
    std::array<float,4096> wave;
    std::array<float,65536> grid;
    std::array<Field,count> points;
    std::array<float,N> mountains,front;
    float s(float v)const{return wave[int(v*(4096.f/tau))&4095];}
    float noise(float x,float y)const{
        x+=512.f;y+=512.f;
        int a=int(x),b=int(y);
        float dx=fade(x-a),dy=fade(y-b);
        auto at=[this](int i,int j){return grid[(i&255)+((j&255)<<8)];};
        return mix(mix(at(a,b),at(a+1,b),dx),mix(at(a,b+1),at(a+1,b+1),dx),dy);
    }
    World(){
        uint32_t seed=9987115;
        auto random=[&](){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return (seed&65535)*(1.f/65536);};
        for(auto& n:grid)n=random();
        for(int i=0;i<4096;i++)wave[i]=std::sin(tau*i/4096.f);
        for(int i=0;i<N;i++){
            float x=(i+.5f)*(2.f/N)-1.f;
            mountains[i]=.018f-.22f*std::abs(x)-.096f*std::abs(s(x*6.2f+.25f))+.065f*s(19*x)+
                         .045f*noise(x*28,4.f)+.032f*noise(x*77,84.f);
            front[i]=.185f-.23f*sq(x)+.059f*s(x*8.2f+.8f)-.047f*noise(x*16,18.f)-
                    .052f*noise(x*59,2.f)-.036f*noise(x*136,4.f);
        }
        for(int i=0;i<count;i++){
            auto& p=points[i];
            p.x=((i%N)+.5f)*(2.f/N)-1;p.y=((i/N)+.5f)*(2.f/N)-1;
            const float x=p.x,y=p.y;
            p.r=std::sqrt(x*x+y*y);
            p.turb=noise(x*12,y*12)*.48f+noise(x*25,y*25)*.29f+noise(x*73,y*73)*.23f;
            // A esfera e os anéis em perspectiva compartilham o mesmo eixo inclinado.
            float a=.92388f*x-.38268f*y,b=.38268f*x+.92388f*y;
            p.depth=std::sqrt(std::max(0.f,.57f*.57f-sq(x)-sq(y)));
            p.u=std::atan2(a,p.depth)*5.f;
            p.v=b*48.f;
            p.rel=std::sqrt(a*a+sq(b*4.5f));
            p.star=random()>.9956f?random():0.f;
        }
    }
};
struct Input {
    std::array<Color,N> left,right;
    Color a,b,c;
    Input(uint8_t const *px){
        auto at=[&](int i){
            float r=px[3*i],g=px[3*i+1],b=px[3*i+2];
            float bright=std::max({r,g,b});
            float boost=1.0f+1.4f*sat((128-bright)/128);
            return Color{r*boost,g*boost,b*boost};
        };
        auto interp=[&](int i,int n,float t){
            float pos=sat(t)*(n-1);int idx=std::min(n-2,int(pos));
            return lerp(at(i+idx),at(i+idx+1),pos-idx);
        };
        for(int j=0;j<N;j++){
            float y=j/float(N-1);
            left[j]=lerp(interp(0,12,y),interp(12,8,y),.44f);
            right[j]=lerp(interp(20,12,y),interp(32,8,y),.44f);
        }
        a=left[75];b=right[92];c=lerp(left[226],right[225],.5f);
    }
};
Color shade(World const& z,int mode,int i,Input const& g,float t){
    const auto& p=z.points[i];
    float x=p.x,y=p.y,r=p.r;
    int j=i/N,k=i%N;
    if(r>1.018f)return {};
    float side=fade(.5f+x*.70f);
    Color energy=lerp(g.left[j],g.right[j],side);
    if(mode==0)return energy;
    float a=p.star>0?p.star*(.72f+.28f*z.s(t*2+x*32+y*41)):0;
    Color white{238,247,255}, night{3,5,16};
    Color base=night+energy*(.065f+.12f*sat(1-r))+white*a;
    if(mode==1){
        // A luz refletida leva em conta a altura das duas margens.
        float v=y<.185f?y:.37f-y;
        bool lake=y>=.185f;
        float rip=lake?z.noise(x*7.f+t*.46f,y*130.f-t*2.f):0;
        if(lake)v+=(rip-.5f)*.16f;
        int row=std::clamp(int(128+v*124),0,255);
        Color sky=lerp(g.left[row],g.right[row],side);
        float edge=-.245f+.15f*z.s(x*3.4f-t*.47f)+.10f*z.s(6*x+t*.71f);
        float shimmer=z.noise(34*x+4*z.s(t*.58f+v*3),t*.24f);
        float curtain=v-edge+.078f*z.s(10*x+t)+.086f*shimmer;
        float light=peak(curtain,curtain>0?24.f:4.7f)*(.52f+.48f*shimmer);
        float second=peak(v+.43f-.155f*z.s(x*4+t*.61f),10.f)*(.25f+.45f*shimmer);
        Color c=night+sky*(.18f+.13f*sat(1+v)+light)+lerp(g.a,g.b,1-side)*second+
                Color{36,69,105}*sat((v+.7f)*1.22f)+white*((lake?.04f:a)+sq(light)*.22f);
        if(v>z.mountains[k]){
            float snow=fade((z.mountains[k]+.055f+.09f*(p.turb-.5f)-v)*19.f);
            c=Color{14,22,44}+sky*(.12f+.21f*p.turb+snow*.23f)+Color{47,79,107}*snow;
        }
        if(v>z.front[k])c=Color{4,9,23}+sky*(p.turb*.07f);
        if(lake){
            float glitter=peak(x+.12f*z.s(t),4.f)*sq(rip)*.78f;
            c=lerp(Color{3,9,23},c,.10f+(.66f-.29f*y)*rip)+sky*glitter+
                    Color{76,117,166}*(peak(y-.188f,180.f)*.64f);
        }
        return c;
    }
    if(mode==2){
        float ring=fade((p.rel-.656f)*35)*fade((.955f-p.rel)*25);
        float dust=ring*(.39f+.18f*z.s(210*p.rel)+.32f*z.s(47*p.rel)+.1f*p.turb)
                   +.34f*peak(p.rel-.996f,323)+.32f*peak(p.rel-.617f,128);
        Color halo=energy+Color{57,71,82};
        Color c=base+halo*(peak(r-.57f,18)*.47f);
        if(p.depth>0){
            float clouds=.69f*z.noise(p.u-t*.42f,p.v*.36f)+.31f*z.noise(2.4f*p.u-t*.86f,p.v*.69f);
            float stripes=z.s(p.v+clouds*4.8f)*.13f;
            float light=sat(.29f+1.34f*(p.depth*.57f-x*.48f-y*.89f));
            float polar=fade((.068f-p.depth)*17);
            Color surface=energy*(.62f+clouds*.51f+stripes)+white*(.44f*fade((clouds-.60f)*5));
            c=night+surface*(.085f+.98f*light)+halo*(.48f*polar+.25f*peak(r-.57f,95));
        }
        if(p.depth==0||.38268f*x+.92388f*y>0)c=c+lerp(halo,white,.43f)*dust;
        return c;
    }
    float a1=z.noise(x*3.6f+t*.24f,y*3.5f+t*1.56f);
    float a2=z.noise(x*10+a1*5-t*.75f,y*5.2f+t*3.27f);
    float a3=z.noise(x*24.f+a2*6,y*11.f+t*5.f);
    float flame=fade(.08f+y*.61f+.49f*(1-x*x)+1.15f*(a1-.5f)+.65f*(a2-.5f)+.3f*(a3-.5f));
    float tongue=peak(flame-.5f,6.f);
    return (night+energy*(.04f+flame*.65f+tongue*.20f)+g.c*(sq(flame)*.18f)+
           white*(sq(sq(flame))*(.12f+.21f*a3))+white*(a*(1-flame)*.28f));
}
}
#include "Horizonte.h"
extern "C" __declspec(dllexport) int __cdecl draw_sl(int mode,const uint8_t* src,int length,float time,uint8_t* out,int size,int tint){
    if(mode<0||mode>4||!src||!out||length!=120||size!=(mode==3?400*400:count)*3||!std::isfinite(time)||time<0||time>1000000||tint<0||tint>100)return 0;
    static const World field;
    Input input(src);
    const float t=std::fmod(time,1800.f);
    if(mode==3){
        try{horizonte::render(field,input,t,tint*.01f,out);return 1;}
        catch(...){return 0;}
    }
    auto channel=[](float v)->uint8_t{return uint8_t(std::clamp(v+.5f,0.f,255.f));};
    for(int i=0;i<count;i++){
        auto c=shade(field,mode,i,input,t);
        out[i*3]=channel(c.r);out[i*3+1]=channel(c.g);out[i*3+2]=channel(c.b);
    }
    return 1;
}
