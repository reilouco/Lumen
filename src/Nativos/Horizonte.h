// Plano inclinado. Geodésicas nulas de Schwarzschild em unidades GM/c², câmera distante.
// A geometria é imutável. Só a textura orbital, a luz e o halo variam por quadro.
#include <vector>
#include <memory>
namespace horizonte {
constexpr int W=400,H=400,stepCount=785,impacts=2400;
constexpr float edge=11.60f, critical=5.1961524f;
constexpr float da=tau/512.f;
struct Solution {
    float u[stepCount]; // u = M/r
    float exitAngle;
    void integrate(float b){
        float x=0,dx=1/b;
        exitAngle=0;
        auto acc=[](float u){return 3.f*u*u-u;};
        for(int i=0;i<stepCount;i++){
            u[i]=x;
            if(x<0||x>.5f){
                if(x<0)exitAngle=da*(i-x/dx/da);
                std::fill(u+i,u+stepCount,x<0?0.f:.5f);
                return;
            }
            // RK4 para u'' + u = 3u².
            float a=acc(x), bx=dx+.5f*da*a, bv=acc(x+.5f*da*dx);
            float cx=dx+.5f*da*bv, cv=acc(x+.5f*da*bx);
            float dx4=dx+da*cv,dv=acc(x+da*cx);
            x+=da*(dx+2*bx+2*cx+dx4)/6.f;
            dx+=da*(a+2*bv+2*cv+dv)/6.f;
        }
    }
    float invRadius(float phi) const {
        float s=phi/da;int k=int(s);
        if(k<0||k>=stepCount-1)return 0;
        return mix(u[k],u[k+1],s-k);
    }
};
struct Orbit {
    int index;
    float phase,frequency,re,emission,shade;
};
struct Back {
    float gas;
    float star;
    float photon;
};
struct Rays {
    std::array<Back,W*H> bg{};
    std::vector<Orbit> paths;
    static constexpr int cols=256,rows=352;
    float swirls[rows*cols];
    float alphas[W];
    Rays(World const& z) {
        for(int x=0;x<W;x++)alphas[x]=fade(x/float(W-1));
        for(int j=0;j<rows;j++)for(int x=0;x<cols;x++){
            float y=j/200.f-.08f,xx=z.s(x*tau/cols),yy=z.s(x*tau/cols+tau*.25f);
            float whorl=z.noise(xx*3.f+y*20,yy*3.f-y*10);
            float shear=y+.023f*(whorl-.5f);
            float dust=z.noise(yy*6.f+shear*36.f,xx*6.f-shear*41.f);
            float attenuation=1.f-.62f*sat((std::exp(y)*6.25f-7.f)*.11f);
            float texture=.62f+.46f*(whorl-.5f)+.28f*(dust-.5f)+attenuation*(
                        .145f*z.s(shear*64+1.3f*xx+.5f*whorl)+.072f*z.s(shear*129+2.7f*yy));
            swirls[j*cols+x]=std::max(.04f,texture);
        }
        std::vector<Solution> grid(impacts+1);
        for(int j=0;j<=impacts;j++)grid[j].integrate((j+.5f)*(edge*1.03f/impacts));
        constexpr float theta=.065f,incl=.076f;
        const float st=std::sin(theta),ct=std::cos(theta),si=std::sin(incl),ci=std::cos(incl);
        paths.reserve(80000);
        for(int i=0;i<W*H;i++){
            float ax=((i%W)+.5f)*2.f/W-1,ay=((i/W)+.5f)*2.f/H-1;
            float x=ct*ax-st*ay,y=ct*ay+st*ax;
            float radius=std::sqrt(x*x+y*y),b=radius*edge;
            if(radius>1.024f)continue;
            float fx=x/radius,fy=y/radius;
            float index=std::max(0.f,b*(impacts/(edge*1.03f))-.5f);
            int k=int(index);float frac=index-k;
            const auto& a=grid[k]; const auto& c=grid[k+1];
            float phi=std::atan2(si,fy*ci);
            float angle=std::atan2(std::cos(phi),fx*std::sin(phi));
            float occlusion=1.f;
            // Disco de matéria entre o limite de órbita estável e as regiões externas.
            // A segunda interseção mostra a face inferior, a terceira forma um anel fino.
            for(int j=0;j<3;j++,phi+=tau*.5f,angle+=tau*.5f){
                float u=mix(a.invRadius(phi),c.invRadius(phi),frac);
                if(u<=1/31.f||u>=1/5.98f)continue;
                float r=1/u;
                float speed=std::sqrt(1/(r-2.f));
                float motion=-fx*ci*speed;
                float shift=std::sqrt(1.f-3.f*u)/(1.f-motion*.83f);
                float inner=fade((r-5.98f)*1.85f),outer=fade((30-r)*.089f);
                float arc=fade((-std::cos(phi)+.1f)*1.7f);
                // A face distante é mais tênue. As camadas superiores de gás atenuam
                // a luz do plano inferior, principalmente nos raios de ordem mais alta.
                float shape=1.f-arc+arc*(.018f+.982f*std::exp(-std::max(0.f,r-7.4f)*(j==0?.43f:.82f)));
                float hot=inner*outer*std::pow(7.5f*u,1.94f)*shape;
                float boost=std::clamp(.24f+1.00f*shift*shift,.40f,2.4f);
                float re=std::log(r*.16f);
                if(hot>0.0001f)paths.push_back(Orbit{i,angle*cols/tau,1.48f*std::pow(6.6f*u,1.5f)*cols/tau,(re+.08f)*200.f,
                    hot*boost*(j==0?1.58f:j==1?.36f:.71f)*occlusion,
                    sat((r-6.f)*.040f+.29f*(1.f-shift))});
                occlusion*=1.f-.92f*inner*outer;
                if(occlusion<.05f)break;
            }
            Back &back=bg[i];
            if(b>critical){
                float rel=mix(a.exitAngle,c.exitAngle,frac);
                // Em vez de duplicar a foto do céu, projetar o fundo na direção de saída do raio.
                float xd=std::sin(rel)*fx,yd=std::sin(rel)*fy,zd=std::cos(rel);
                float px=xd*1.4f+zd*.35f,py=yd+xd*.37f;
                float milky=peak(py-.10f,4.6f);
                float cloud=z.noise(px*3.1f,py*7.2f)*.49f+z.noise(px*12.3f,py*13.9f)*.29f+
                            z.noise(px*58.f,py*98.f)*.22f;
                back.gas=(.018f+.16f*milky)*cloud*cloud*(1.08f-radius*.24f)*occlusion;
                float starfield=z.noise(px*209+21,py*256+37);
                back.star=sq(sat((starfield-.913f)*12))*occlusion;
            }
            float delta=b-critical;
            back.photon=(.52f*peak(delta,28.f)+.13f*peak(delta-.043f,10.2f)+.065f*peak(delta-.2f,2.2f))
                       *(.875f-.125f*fx)*occlusion;
        }
    }
    float sample(Orbit const& o,float elapsed,float offset) const {
        float x=o.phase+offset-o.frequency*elapsed;
        int col=int(x),row=std::min(rows-2,int(o.re));
        float dx=x-col,dy=o.re-row;
        int i=row*cols+(col&(cols-1)),j=row*cols+((col+1)&(cols-1));
        return mix(mix(swirls[i],swirls[j],dx),mix(swirls[i+cols],swirls[j+cols],dx),dy);
    }
};
struct Glow {
    static constexpr int bW=W/4,bH=H/4;
    float buffer[bW*bH]{},tmp[bW*bH];
    void blur(int r) {
        auto pass=[&](float *a,float *b,int stride,int n,int lines,int step){
            for(int line=0;line<lines;line++){
                int off=step*line;
                float v=0;
                for(int i=0;i<=r;i++)v+=a[off+i*stride];
                for(int i=0;i<n;i++){
                    b[off+i*stride]=v*(1.f/(2*r+1));
                    if(i>=r)v-=a[off+(i-r)*stride];
                    if(i+r+1<n)v+=a[off+(i+r+1)*stride];
                }
            }
        };
        pass(buffer,tmp,1,bW,bH,bW);
        pass(tmp,buffer,bW,bH,bW,1);
    }
    float sample(int x,int y)const{
        int u=x>>2,v=y>>2,i=v*bW+u,j=std::min(v+1,bH-1)*bW+u;
        int n=(u<bW-1)?1:0;float fx=(x&3)*.25f,fy=(y&3)*.25f;
        return mix(mix(buffer[i],buffer[i+n],fx),mix(buffer[j],buffer[j+n],fx),fy);
    }
};
struct Work {
    float lum[W*H];
    float red[W*H];
    float haze[W*H];
};
void render(World const& z,Input const& g,float t,float influence,uint8_t* out){
    static const Rays rays(z);
    thread_local auto scratch=std::make_unique<Work>();
    auto& work=*scratch;
    std::fill(work.lum,work.lum+W*H,0.f);
    std::fill(work.red,work.red+W*H,0.f);
    Glow bloom;
    // Duas gerações de turbulência se sobrepõem. A rotação diferencial
    // segue no mesmo sentido sem esticar um redemoinho indefinidamente.
    float phase=std::fmod(t,12.f),blend=.5f-.5f*z.s(phase*(tau/12.f)+tau*.25f);
    float e1=phase<6?phase:phase-12.f,e2=phase-6.f;
    for(const Orbit& o:rays.paths){
        float texture=mix(rays.sample(o,e1,1024.f),rays.sample(o,e2,1145.f),blend);
        int i=o.index;
        float v=o.emission*std::max(.04f,texture);
        work.lum[i]+=v;
        work.red[i]+=v*o.shade;
    }
    for(int y=0;y<H;y++)for(int x=0;x<W;x++){
        int i=y*W+x;
        bloom.buffer[(y>>2)*Glow::bW+(x>>2)]+=(work.lum[i]+rays.bg[i].photon)*.0625f;
    }
    bloom.blur(1);bloom.blur(1);
    for(int y=0;y<H;y++)for(int x=0;x<W;x++)work.haze[y*W+x]=bloom.sample(x,y);
    bloom.blur(5);bloom.blur(4);
    for(int y=0;y<H;y++){
        Color l=g.left[y*N/H]*(1.f/255.f),r=g.right[y*N/H]*(1.f/255.f);
        for(int x=0;x<W;x++){
            int i=y*W+x;
            const auto& bg=rays.bg[i];
            float halo=.23f*work.haze[i]+.31f*bloom.sample(x,y);
            float luma=work.lum[i];
            float dust=work.red[i]/(.004f+luma);
            float energy=luma+halo+bg.photon;
            Color px=lerp(l,r,rays.alphas[x]);
            float cover=std::max({px.r,px.g,px.b});
            float a=energy*(.84f+.32f*cover);
            float light=sat(.30f+a*.40f);
            Color tint={1.f,.40f+.34f*light-.22f*dust,.095f+.37f*light-.095f*dust};
            Color live=px*(.85f/(.19f+cover))+Color{.22f,.19f,.17f};
            Color tone=lerp(tint,live,influence*(.53f+.47f*dust));
            Color final=tone*(a*2.35f)+Color{1,.96f,.86f}*(bg.star*.72f+bg.gas*1.5f)+
                        Color{.38f,.54f,.84f}*bg.gas;
            auto curve=[](float v)->uint8_t{
                float b=1.f+std::max(0.f,v)*.645f;
                return uint8_t(255.f*(1.f-1.f/(b*b))+.5f);
            };
            out[i*3]=curve(final.r);out[i*3+1]=curve(final.g);out[i*3+2]=curve(final.b);
        }
    }
}
}
