// Biblioteca de texturas do filme. Lê as pranchas originais sem modificá-las.
global using System.Numerics;
global using System.Drawing;
global using System.Drawing.Imaging;
global using static System.MathF;
global using static Cores;
global using V=System.Numerics.Vector3;
global using P=System.Numerics.Vector2;
using System.Runtime.InteropServices;
using System.Runtime.CompilerServices;
static class Cores {
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public static int Cor(int r,int g,int b)=> (Math.Clamp(r,0,255)<<16)|(Math.Clamp(g,0,255)<<8)|Math.Clamp(b,0,255);
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public static int Luz(int c,float k)=>Cor((int)((c>>16&255)*k),(int)((c>>8&255)*k),(int)((c&255)*k));
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public static int Mais(int c,int b,float f)=>Cor((c>>16&255)+(int)((b>>16&255)*f),(c>>8&255)+(int)((b>>8&255)*f),(c&255)+(int)((b&255)*f));
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public static int Mix(int a,int b,float f)=>Cor((int)((a>>16&255)*(1-f)+(b>>16&255)*f),(int)((a>>8&255)*(1-f)+(b>>8&255)*f),(int)((a&255)*(1-f)+(b&255)*f));
    public static float Lim(float x)=>Math.Clamp(x,0f,1f);
    public static float T(float a,float b,float x)=>Lim((x-a)/(b-a));
    public static float F(float a,float b,float x){float q=T(a,b,x);return q*q*(3-2*q);}
    public static float Jan(float a,float b,float c,float d,float t)=>F(a,b,t)*F(d,c,t);
    public static float L(float a,float b,float f)=>a+f*(b-a);
    public static float R(int seed){uint h=(uint)seed;h^=h>>16;h*=0x7feb352d;h^=h>>15;h*=0x846ca68b;h^=h>>16;return (h&0xffffff)/16777216f;}
}
sealed class Mapa {
    public readonly int w,h;
    public readonly int[] tex;
    public Mapa(string nome) {
        using Bitmap a=new Bitmap("arte/"+nome+".png");
        w=a.Width;h=a.Height;
        var b=a.LockBits(new Rectangle(0,0,w,h),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
        tex=new int[w*h];
        for(int i=0;i<h;i++)Marshal.Copy(b.Scan0+i*b.Stride,tex,i*w,w);
        a.UnlockBits(b);
    }
    public Mapa(int w,int h) {this.w=w;this.h=h;tex=new int[w*h];}
    public int Get(int x,int y)=>tex[Math.Clamp(y,0,h-1)*w+Math.Clamp(x,0,w-1)];
    public Mapa Cel(int x0,int y0,int xe,int ye,int nw,int nh) {
        var m=new Mapa(nw,nh);
        float dx=(xe-x0)/(float)nw,dy=(ye-y0)/(float)nh;
        for(int y=0;y<nh;y++)for(int x=0;x<nw;x++){
            int rr=0,gg=0,bb=0,a=0;
            // Box filtering in premultiplied alpha for sprite and wall mip levels.
            for(int j=0;j<4;j++)for(int i=0;i<4;i++){
                int c=Get((int)(x0+dx*(x+(i+.5f)*.25f)),(int)(y0+dy*(y+(j+.5f)*.25f)));
                int alpha=c>>>24;
                rr+=(c>>16&255)*alpha;gg+=(c>>8&255)*alpha;bb+=(c&255)*alpha;a+=alpha;
            }
            if(a>0)m.tex[y*nw+x]=(a/16<<24)|Cor(rr/a,gg/a,bb/a);
        }return m;
    }
}
enum Mat { Verde, Vent, Tubo, Laje, Rocha, Tijolo, Caveira, Vitral, Aco, Pedra, Grelha, Faixa, Pressao, Acido, Painel, Sol, Ferro, Metal, Cobre, Negro, Celeste, Alerta, Lima, Gelo, Brasa, Veneno, Lava, Vedacao, Teto, Caixa, Caldeira, Cartaz, Cruzeiro, Escudo, Piso, Portico }
sealed partial class Filme {
    const int N=400;
    readonly Mapa sky=new Mapa("ceus");
    readonly Mapa[] faces=new Mapa[9];
    readonly Mapa[][] actors=new Mapa[3][];
    readonly int[][] wall=new int[40][];
    readonly int[][] far=new int[40][];
    readonly int[][] mid=new int[40][];
    void Atlas() {
        var grid=new Mapa("paredes");
        for(int i=0;i<16;i++){
            int u=i%4*grid.w/4,v=i/4*grid.h/4;
            wall[i]=grid.Cel(u+1,v+1,u+grid.w/4-1,v+grid.h/4-1,128,128).tex;
        }
        var mug=new Mapa("operador");
        for(int i=0;i<9;i++){
            int u=i%3*mug.w/3,v=i/3*mug.h/3;
            faces[i]=mug.Cel(u,v,u+mug.w/3,v+mug.h/3,27,27);
        }
        for(int i=0;i<3;i++){
            var source=new Mapa(new[]{"carcereiro","mastim","regente"}[i]);
            actors[i]=new Mapa[12];
            for(int j=0;j<12;j++){
                int left=j%4*source.w/4,right=left+source.w/4,top=j/4*source.h/3,bottom=top+source.h/3;
                if(i==0 && j==10)right-=12;
                if(i==0 && j==11)left-=11;
                if(i==1 && j==9)right-=12;
                if(i==1 && j==10)left-=13;
                if(i==2 && j<4)bottom-=1;
                if(i==2 && j>=4 && j<8){top+=1;bottom-=4;}
                if(i==2 && j>=8)top+=2;
                int x1=right,x2=left,y1=bottom,y2=top;
                for(int y=top;y<bottom;y++){
                    for(int x=left;x<right;x++){
                        if((source.Get(x,y)>>>24)<150)continue;
                        x1=Math.Min(x1,x);x2=Math.Max(x2,x);y1=Math.Min(y1,y);y2=Math.Max(y2,y);
                    }
                }
                int w=x2-x1+1,h=y2-y1+1;
                actors[i][j]=source.Cel(x1,y1,x2+1,y2+1,Math.Max(1,w/2),Math.Max(1,h/2));
            }
        }
        for(int i=16;i<= (int)Mat.Portico;i++){
            var m=wall[i]=new int[128*128];
            for(int y=0;y<128;y++) for(int x=0;x<128;x++){
                float noise=R(x+128*y+i*39929)-.5f;
                int d=Math.Min(Math.Min(x,127-x),Math.Min(y,127-y));
                float a=Sin(x*.049087f+2*Sin(y*.098175f))+Cos(y*.098175f+Sin(x*.098175f))+.55f*Cos((y+x)*.147262f);
                int c=(Mat)i switch{
                    Mat.Ferro=>0x4f535d,Mat.Metal=>0x858990,Mat.Cobre=>0xb56327,Mat.Negro=>0x201c24,
                    Mat.Celeste=>0x2fe9ff,Mat.Alerta=>0xff3319,Mat.Lima=>0xb6fc46,Mat.Gelo=>0xf2fbff,Mat.Brasa=>0xffa323,
                    Mat.Veneno=>Mix(0x356909,0xb6fe24,Lim(.48f+.18f*a+.22f*noise)),
                    Mat.Lava=>Mix(0x9a1510,0xffc124,Lim(.48f+.29f*a+.22f*noise)),
                    Mat.Vedacao=>(x%32<4?0x0d0e17:x%32<8?0x625448:0x383335),
                    Mat.Teto=>d<3?0x201e23:d<5?0x77716b:y%32<4?0x2c2526:y%32<6?0x726760:0x454145,
                    Mat.Caixa=>d<3?0x191216:d<14||Abs(x-y)<10||Abs(127-x-y)<10?0x79502c:y%29<3?0x361a0d:0x97623b,
                    Mat.Caldeira=> y<6||y>121||Math.Abs(y-75)<3||Math.Abs(y-44)<3?0x2a1812:y>=47&&y<=72?0xbb9e59:0xa92914,
                    Mat.Cartaz=>d<3?0x26201c:d<8?0xe1b144:0x5f180f,
                    Mat.Cruzeiro=>d<4?0x322827:d<9?0x7a7376:Abs(x-64)<19&&Abs(y-64)<54||Abs(x-64)<45&&Abs(y-64)<21?0xe31508:0xddd4c0,
                    Mat.Escudo=>d<6?0x242632:d<12?0x484658:Abs(x-64)<14?0xffba39:0x344353,
                    Mat.Piso=>d<4?0x15151c:d<8?0x46484c:((x+y)%23<4)?0x64615a:0x504e49,
                    Mat.Portico=>Mix(0x00515a,0x88ffb2,Lim(.58f+.23f*a+.22f*noise)),_=>0xff00ff
                };
                if((Mat)i==Mat.Caixa && (x%128<4||y%128<5))c=0x291913;
                m[y*128+x]=Luz(c,1+noise*(i>=20&&i<=24?.04f:.22f));
            }
        }
        for(int i=0;i<wall.Length;i++){
            if(wall[i]==null)continue;
            mid[i]=Mip(wall[i],64);
            far[i]=Mip(mid[i],32);
        }
    }
    static int[] Mip(int[] src,int n){
        var a=new int[n*n];for(int j=0;j<n;j++)for(int i=0;i<n;i++){
            int k=j*4*n+2*i;
            a[j*n+i]=Mix(Mix(src[k],src[k+1],.5f),Mix(src[k+2*n],src[k+2*n+1],.5f),.5f);
        }return a;
    }
}
