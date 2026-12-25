// Geometria 3D, projeção, recorte próximo, texturas com perspectiva e profundidade.
using System.Runtime.CompilerServices;
sealed partial class Filme {
    readonly int[] im=new int[N*N];
    readonly float[] depth=new float[N*N];
    const float Near=.065f;
    float focal=242,hz=184,sn,cs,angle,t,flare,plasma;
    V pos;
    bool arma;
    readonly record struct Point3(V p,P uv) {
        public Point3 Lerp(Point3 b,float f)=>new(V.Lerp(p,b.p,f),P.Lerp(uv,b.uv,f));
    }
    readonly record struct Vtx(float x,float y,float z,float u,float v);
    readonly record struct Glow(P p,float r,int c,float strength,float z);
    readonly List<Glow> lights=new();
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    V ToCamera(V p) {
        if(arma)return GunPosition(p);
        V d=p-pos;
        return new V(d.X*cs-d.Z*sn,d.Y,d.Z*cs+d.X*sn);
    }
    P Screen(V a)=>new(N/2+focal*a.X/a.Z,hz-focal*a.Y/a.Z);
    Vtx Project(Point3 p) {
        float inv=1/p.p.Z;
        return new(N/2+focal*p.p.X*inv,hz-focal*p.p.Y*inv,inv,p.uv.X*inv,p.uv.Y*inv);
    }
    void Start() {
        lights.Clear();
        Array.Clear(depth);
        cs=Cos(angle);sn=Sin(angle);
        int[] u=new int[N];
        for(int x=0;x<N;x++){
            float a=angle+Atan((x-N/2)/focal);
            u[x]=((int)(sky.w*(.287f+a/3.15f+10)))%sky.w;
        }
        for(int y=0;y<N;y++){
            int v=Math.Clamp((int)(sky.h*(.788f+(y-hz)/315)),0,sky.h-1);
            for(int x=0;x<N;x++)im[y*N+x]=sky.tex[v*sky.w+u[x]]&0xffffff;
        }
    }
    void Quad(V a,V b,V c,V d,Mat m,float light=1,float nu=1,float nv=1,float ofsu=0,float ofsv=0){
        V va=ToCamera(a),vb=ToCamera(b),vc=ToCamera(c),vd=ToCamera(d);
        if(va.Z<Near && vb.Z<Near && vc.Z<Near && vd.Z<Near)return;
        if(!arma && va.Z>51&&vb.Z>51&&vc.Z>51&&vd.Z>51)return;
        float side=N*.51f/focal;
        if(va.X>va.Z*side&&vb.X>vb.Z*side&&vc.X>vc.Z*side&&vd.X>vd.Z*side)return;
        if(-va.X>va.Z*side&&-vb.X>vb.Z*side&&-vc.X>vc.Z*side&&-vd.X>vd.Z*side)return;
        int mode=(int)m;
        float scale=Max(Max((b-a).Length()/Math.Max(.05f,nu),(c-b).Length()/Math.Max(.05f,nv)),.05f);
        if(m==Mat.Lava||m==Mat.Veneno) {ofsu+=t/9f;ofsv-=t/18f;}
        if(m==Mat.Portico){ofsv=t*1.45f;ofsu=t*.93f;}
        Span<Point3> vert=stackalloc Point3[4];
        vert[0]=new(va,new(ofsu,ofsv));vert[1]=new(vb,new(ofsu+nu,ofsv));vert[2]=new(vc,new(ofsu+nu,ofsv+nv));vert[3]=new(vd,new(ofsu,ofsv+nv));
        Span<Vtx> proj=stackalloc Vtx[6];
        int n=0;var p=vert[3];
        for(int i=0;i<4;i++){
            Point3 q=vert[i];
            if((p.p.Z>=Near)!=(q.p.Z>=Near))proj[n++]=Project(p.Lerp(q,(Near-p.p.Z)/(q.p.Z-p.p.Z)));
            if(q.p.Z>=Near)proj[n++]=Project(q);
            p=q;
        }
        for(int i=2;i<n;i++)Tri(proj[0],proj[i-1],proj[i],mode,light,scale);
    }
    void Tri(Vtx a,Vtx b,Vtx c,int m,float power,float scale){
        float bx=b.x-a.x,by=b.y-a.y,cx=c.x-a.x,cy=c.y-a.y;
        float det=bx*cy-cx*by;
        if(Abs(det)<.001f)return;
        int x0=Math.Max(0,(int)Min(a.x,Min(b.x,c.x))),x1=Math.Min(N-1,(int)Max(a.x,Max(b.x,c.x)));
        int y0=Math.Max(0,(int)Min(a.y,Min(b.y,c.y))),y1=Math.Min(N-1,(int)Max(a.y,Max(b.y,c.y)));
        if(x0>x1 || y0>y1)return;
        float bdx=cy/det, bdy=-cx/det,cdx=-by/det,cdy=bx/det;
        float bz=b.z-a.z,cz=c.z-a.z,bu=b.u-a.u,cu=c.u-a.u,bv=b.v-a.v,cv=c.v-a.v;
        int[] near=wall[m],middle=mid[m],away=far[m];
        bool glow=m>=20&&m<=26||m==(int)Mat.Portico;
        float limit=focal*scale/109;
        for(int y=y0;y<=y1;y++){
            float fy=y+.5f-a.y;
            float w1=(x0+.5f-a.x)*bdx+fy*bdy,w2=(x0+.5f-a.x)*cdx+fy*cdy;
            for(int x=x0;x<=x1;x++,w1+=bdx,w2+=cdx){
                if(w1<-.000045f||w2<-.000045f||w1+w2>1.000045f)continue;
                int index=y*N+x;
                float z=a.z+bz*w1+cz*w2;
                if(z<=depth[index])continue;
                float d=1/z,px=(a.u+bu*w1+cu*w2)*d,py=(a.v+bv*w1+cv*w2)*d;
                int tx=(int)((px+32)*128)&127,ty=(int)((py+32)*128)&127;
                int col=d<limit?near[(ty<<7)+tx]:d<limit*2.7f?middle[((ty>>1)<<6)+(tx>>1)]:away[((ty>>2)<<5)+(tx>>2)];
                if(arma){
                    float l=power*(.95f+.25f*flare+.12f*plasma);
                    im[index]=glow?col&0xffffff:Luz(col,l);
                }
                else{
                    float nearLight=1/(1+.012f*d*d);
                    float f=glow?power:power*(.35f+.72f*nearLight+.15f/(1+.07f*d));
                    int r=col>>16&255,g=col>>8&255,bbl=col&255;
                    if((m==7&&r>=160&&g>42&&bbl<65)||(m==13&&g>120)||(m==14&&g>130&&bbl>122))f=Max(f,1.1f);
                    float k=flare*nearLight,p=plasma*nearLight;
                    int rr=(int)(r*(f+1.12f*k+.12f*p)+30*k+6*p);
                    int gg=(int)(g*(f+.71f*k+.81f*p)+19*k+20*p);
                    int bb=(int)(bbl*(f+.35f*k+1.43f*p)+5*k+30*p);
                    if(!glow&&d>8){float haze=Lim((d-8)/42);rr+=(int)(22*haze);gg+=(int)(6*haze);bb+=(int)(11*haze);}
                    im[index]=Cor(rr,gg,bb);
                }
                depth[index]=z;
            }
        }
    }
    // Top-first UV winding. Colour is per face, deliberately discontinuous at corners.
    void Wall(float x0,float z0,float x1,float z1,float y0,float y1,Mat m,float light=1,float ru=1,float rv=1) {
        if(y1<=y0)return;
        Quad(new(x0,y1,z0),new(x1,y1,z1),new(x1,y0,z1),new(x0,y0,z0),m,light,ru,rv);
    }
    void Slab(float x0,float z0,float x1,float z1,float y,Mat m,float light=1,float ru=1,float rv=1){
        Quad(new(x0,y,z1),new(x1,y,z1),new(x1,y,z0),new(x0,y,z0),m,light,ru,rv);
    }
    void Box(float x0,float z0,float x1,float z1,float y0,float y1,Mat m,float l=1,float ru=1,float rv=1,Mat? cap=null){
        if(y0>=y1)return;
        if(!arma&&(pos.X<x0-38 || pos.X>x1+38 || pos.Z<z0-53 || pos.Z>z1+15))return;
        if(arma||pos.Z<=z0)Wall(x0,z0,x1,z0,y0,y1,m,l,ru,rv);
        if(arma||pos.Z>=z1)Wall(x1,z1,x0,z1,y0,y1,m,l*.82f,ru,rv);
        if(arma||pos.X<=x0)Wall(x0,z1,x0,z0,y0,y1,m,l*.81f,ru,rv);
        if(arma||pos.X>=x1)Wall(x1,z0,x1,z1,y0,y1,m,l*.72f,ru,rv);
        if(arma||pos.Y>y1)Slab(x0,z0,x1,z1,y1,cap??m,l*1.19f,ru,ru);
        if(arma||pos.Y<y0)Slab(x0,z0,x1,z1,y0,cap??m,l*.57f,ru,ru);
    }
    void Block(float x,float y,float z,float w,float h,float d,Mat m,float l=1,Mat? cap=null){
        Box(x-w/2,z-d/2,x+w/2,z+d/2,y,y+h,m,l,1,1,cap);
    }
    void Block(float x,float y,float z,float w,float h,float d,Mat m,float l,int ru,int rv=1){
        Box(x-w/2,z-d/2,x+w/2,z+d/2,y,y+h,m,l,ru,rv);
    }
    void Lamp(V p,float size,int color,float k=1){
        V q=ToCamera(p);
        if(q.Z<.14f)return;
        lights.Add(new(Screen(q),Min(590,focal*size/q.Z),color,k,q.Z));
    }
    void Bloom(P p,float r,int color,float f,float distance=0) {
        if(r<.5f||f<.001f)return;
        float inv=1/(r*r);
        int left=Math.Max(0,(int)(p.X-r)),right=Math.Min(N-1,(int)(p.X+r));
        int low=Math.Max(0,(int)(p.Y-r)),high=Math.Min(N-1,(int)(p.Y+r));
        float cutoff=distance<=.22f?999:1/(distance-.22f-.13f*distance);
        for(int y=low;y<=high;y++){
            float oy=(y-p.Y)*(y-p.Y)*inv;
            for(int x=left;x<=right;x++){
                int k=y*N+x;
                if(depth[k]>cutoff)continue;
                float a=1-oy-(x-p.X)*(x-p.X)*inv;
                if(a>0)im[k]=Mais(im[k],color,f*a*a*a);
            }
        }
    }
    void LightPass(){
        foreach(var g in lights)Bloom(g.p,g.r,g.c,g.strength,g.z);
        lights.Clear();
    }
    void Oval(P p,float rx,float ry,int c,float alpha=1,float z=0,bool hit=false){
        if(rx<=0||ry<=0)return;
        float inv=z<=0?1e6f:1/z;
        int x1=Math.Max(0,(int)(p.X-rx)),x2=Math.Min(N-1,(int)(p.X+rx));
        int y1=Math.Max(0,(int)(p.Y-ry)),y2=Math.Min(N-1,(int)(p.Y+ry));
        for(int y=y1;y<=y2;y++){
            float oy=(y-p.Y)*(y-p.Y)/(ry*ry);
            for(int x=x1;x<=x2;x++){
                int at=y*N+x;
                if(depth[at]>inv || (x-p.X)*(x-p.X)/(rx*rx)+oy>1)continue;
                im[at]=alpha>=1?c:Mix(im[at],c,alpha);
                if(hit)depth[at]=inv;
            }
        }
    }
    void Dash(P a,P b,float width,int c,float alpha=1,float z=0){
        float n=Math.Max(1,MathF.Ceiling((a-b).Length()/Max(1,width)));
        for(int i=0;i<=n;i++)Oval(P.Lerp(a,b,i/n),width,width,c,alpha,z);
    }
    int Sprite(Mapa tex,V p,float h,float w,float l,bool flip=false,float fire=0,float ice=0){
        V camera=ToCamera(p);
        if(camera.Z<.25f)return 0;
        var center=Screen(camera);
        float zoom=focal/camera.Z;
        float left=center.X-w*.5f*zoom,top=center.Y-h*zoom;
        int x1=Math.Max(0,(int)left),x2=Math.Min(N-1,(int)(left+w*zoom));
        int y1=Math.Max(0,(int)top),y2=Math.Min(N-1,(int)center.Y);
        float sx=tex.w/(w*zoom),sy=tex.h/(h*zoom),inv=1/camera.Z;
        int count=0;
        for(int y=y1;y<=y2;y++){
            int j=Math.Clamp((int)((y-top)*sy),0,tex.h-1)*tex.w;
            for(int x=x1;x<=x2;x++){
                int i=y*N+x;
                if(inv<depth[i])continue;
                int u=Math.Clamp((int)((x-left)*sx),0,tex.w-1);
                int color=tex.tex[j+(flip?tex.w-1-u:u)];
                if((color>>>24)<108)continue;
                color=Luz(color,l);
                if(fire>0)color=Mais(color,0xff9834,fire);
                if(ice>0)color=Mais(color,0x52ceff,ice);
                im[i]=color;
                depth[i]=inv;
                count++;
            }
        }
        return count;
    }
}
