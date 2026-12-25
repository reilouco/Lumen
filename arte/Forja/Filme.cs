using System.Runtime.InteropServices;
using System.Diagnostics;
sealed partial class Filme{
    public Filme(){Atlas();Marcas();}
    readonly int[] film=new int[N*N];
    void Frame(float tempo){
        t=tempo;
        Camera();
        Start();
        Mundo();
        Batalha();
        LightPass();
        PrimeiraPessoa();
        Grade();
        Painel();
        if(circular)Visor();
    }
    void Grade(){
        for(int y=0;y<N;y+=2)for(int x=0;x<N;x+=2){
            int k=y*N+x;
            int a=im[k],b=im[k+1],c=im[k+N],d=im[k+N+1];
            int rgb=((((a&0xff00ff)+(b&0xff00ff)+(c&0xff00ff)+(d&0xff00ff))>>2)&0xff00ff)|
                ((((a&0xff00)+(b&0xff00)+(c&0xff00)+(d&0xff00))>>2)&0xff00);
            film[k]=film[k+1]=film[k+N]=film[k+N+1]=rgb;
        }
    }
    void Save(string path,int[] src,int w,int h){
        using Bitmap pic=new Bitmap(w,h,PixelFormat.Format32bppRgb);
        var reg=new Rectangle(0,0,w,h);
        var buf=pic.LockBits(reg,ImageLockMode.WriteOnly,PixelFormat.Format32bppRgb);
        Marshal.Copy(src,0,buf.Scan0,src.Length);
        pic.UnlockBits(buf);
        pic.Save(path,ImageFormat.Png);
    }
    void Sheet(string name,int size,int cols,float[] times){
        int w=cols*(size+10),h=(int)Ceiling(times.Length/(float)cols)*(size+25);
        int[] pixels=new int[w*h];
        Array.Fill(pixels,0x15151b);
        for(int k=0;k<times.Length;k++){
            Frame(times[k]);
            int l=k%cols*(size+10)+5,b=k/cols*(size+25)+4;
            for(int y=0;y<size;y++)for(int x=0;x<size;x++){
                float dx=x+.5f-size*.5f,dy=y+.5f-size*.5f;
                if(dx*dx+dy*dy>size*size*.25f)continue;
                pixels[(y+b)*w+l+x]=film[(y*N/size)*N+x*N/size];
            }
        }
        using Bitmap pic=new Bitmap(w,h,PixelFormat.Format32bppRgb);
        var buf=pic.LockBits(new Rectangle(0,0,w,h),ImageLockMode.WriteOnly,PixelFormat.Format32bppRgb);
        Marshal.Copy(pixels,0,buf.Scan0,pixels.Length);
        pic.UnlockBits(buf);
        using(var g=Graphics.FromImage(pic)){
            using var font=new Font("Consolas",10);
            for(int k=0;k<times.Length;k++)g.DrawString(times[k].ToString("00.00"),font,Brushes.Gainsboro,k%cols*(size+10)+size/2-14,k/cols*(size+25)+size+4);
        }
        pic.Save("provas/"+name+".png",ImageFormat.Png);
    }
    static void Main(string[] args){
        Process.GetCurrentProcess().PriorityClass=ProcessPriorityClass.BelowNormal;
        var f=new Filme();
        f.limpo=Environment.GetEnvironmentVariable("FORJA_LIMPA")=="1";
        if(args.Length==0){
            f.Sheet("rota",200,5,[0,1.9f,3.8f,5.1f,6.17f,7.88f,8.85f,10.37f,12,13.4f,14.06f,15.7f,17.42f,18.86f,20.33f,21.98f,24.6f,26.8f,31,34.8f]);return;
        }
        if(args[0]=="grid") {f.Sheet(args[1],int.Parse(args[2]),int.Parse(args[3]),args[4..].Select(float.Parse).ToArray());return;}
        if(args[0]=="frame") {f.Frame(float.Parse(args[2]));f.Save("provas/"+args[1]+".png",f.film,N,N);return;}
        if(args[0]=="raw"){
            using var stream=Console.OpenStandardOutput();
            int[] inicio=new int[N*N];
            for(int i=0;i<36*30;i++){
                f.Frame(i/30f);
                if(i==0)f.film.CopyTo(inicio,0);
                stream.Write(MemoryMarshal.AsBytes(f.film.AsSpan()));
            }
            stream.Flush();
            f.Fechar(inicio);
        }
    }
}
