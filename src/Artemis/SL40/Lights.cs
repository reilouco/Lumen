using System.IO.MemoryMappedFiles;
using System.Runtime.Versioning;
using SkiaSharp;
using Artemis.Core;
using System.Buffers.Binary;

namespace Artemis.Plugins.Devices.SL40;

// Canal local com formato fechado. Sem caminho, texto, código ou acesso a hardware.
// O Studio escreve os primeiros 64 bytes. O plugin só acusa atividade na segunda metade.
internal readonly record struct Cue(int Kind,long Start,int Span,int Amount,uint A,uint B,uint C,int Energy)
{
    public static bool Read(ReadOnlySpan<byte> src, long now, out Cue cue)
    {
        cue=default;
        if(src.Length<64 || BinaryPrimitives.ReadUInt32LittleEndian(src)!=0x31414C53u)return false;
        int kind=BinaryPrimitives.ReadInt32LittleEndian(src[8..]);
        int amount=BinaryPrimitives.ReadInt32LittleEndian(src[12..]);
        long stamp=BinaryPrimitives.ReadInt64LittleEndian(src[16..]);
        long start=BinaryPrimitives.ReadInt64LittleEndian(src[24..]);
        int span=BinaryPrimitives.ReadInt32LittleEndian(src[32..]);
        int energy=BinaryPrimitives.ReadInt32LittleEndian(src[48..]);
        if(kind<0 || kind>8 || amount<0 || amount>100 || stamp<1 || stamp>now+90 ||
           now-stamp>1800 || start<0 || start>now+90 || span<0 || span>3600000 ||
           energy<0 || energy>100)return false;
        cue=new Cue(kind,start,span,amount,
            BinaryPrimitives.ReadUInt32LittleEndian(src[36..])&0xffffff,
            BinaryPrimitives.ReadUInt32LittleEndian(src[40..])&0xffffff,
            BinaryPrimitives.ReadUInt32LittleEndian(src[44..])&0xffffff,energy);
        return true;
    }
}

internal sealed class Painter : IDisposable
{
    private readonly SKPaint paint=new(){IsAntialias=true,Style=SKPaintStyle.Fill};
    private readonly SKColor[] stops=new SKColor[5];
    private readonly float[] positions=[0,.24f,.5f,.76f,1];
    private readonly float[] narrow=[0,.30f,.50f,.70f,1];
    private static float Smooth(float x){x=Math.Clamp(x,0f,1f);return x*x*(3-2*x);}
    private static SKColor Tint(uint rgb,float alpha) =>
        new((byte)(rgb>>16),(byte)(rgb>>8),(byte)rgb,(byte)Math.Clamp((int)(alpha*255+.5f),0,255));

    public bool Draw(SKCanvas canvas,Cue f,long now)
    {
        if(f.Kind==0 || f.Amount==0 || now<f.Start || (f.Span>0 && now-f.Start>=f.Span))return false;
        SKRect r=canvas.LocalClipBounds;
        if(!float.IsFinite(r.Width+r.Height) || r.Width<=0 || r.Height<=0)return false;
        float w=r.Width,h=r.Height,diag=MathF.Sqrt(w*w+h*h);
        float age=(now-f.Start)*.001f,t=age%1200;
        float fade=Smooth(age/.48f)*(f.Span==0?1:Smooth((f.Span*.001f-age)/.60f));
        float a=fade*f.Amount*.01f;
        if(a<=.0001f)return false;
        float e=f.Energy*.01f;
        float x=r.Left,y=r.Top;
        float wave=MathF.Sin(t*1.35f), roll=MathF.Cos(t*.85f);
        SKPoint p=new(x+w*.5f,y+h*.5f);
        using var save=new SKAutoCanvasRestore(canvas,true);
        canvas.ClipRect(r);
        paint.Color=SKColors.White;
        paint.BlendMode=SKBlendMode.SrcOver;
        void linear(float x0,float y0,float x1,float y1,bool band=false) {
            using var shader=SKShader.CreateLinearGradient(new(x+x0*w,y+y0*h),new(x+x1*w,y+y1*h),
                stops,band?narrow:positions,SKShaderTileMode.Mirror);
            paint.Shader=shader;
            canvas.DrawRect(r,paint);
            paint.Shader=null;
        }
        void radial(SKPoint center,float radius){
            using var shader=SKShader.CreateRadialGradient(center,Math.Max(1f,radius),stops,positions,SKShaderTileMode.Mirror);
            paint.Shader=shader;
            canvas.DrawRect(r,paint);
            paint.Shader=null;
        }
        void colors(uint c0,uint c1,uint c2,uint c3,uint c4,float gain) {
            stops[0]=Tint(c0,gain);stops[1]=Tint(c1,gain);stops[2]=Tint(c2,gain);
            stops[3]=Tint(c3,gain);stops[4]=Tint(c4,gain);
        }
        void sparks(bool celebration) {
            for(int i=0;i<24;i++) {
                float phase=(i*.618034f+t*(celebration?.22f:.073f)*(1+(i%4)*.26f))%1;
                float px=(((i+1)*.381966f)%1+.05f*MathF.Sin(i*2.7f+t*1.6f));
                float py=celebration?phase:1-phase;
                float amp=Smooth(phase*6)*Smooth((1-phase)*6);
                paint.Color=Tint(i%3==0?f.C:i%3==1?f.B:f.A,a*amp);
                float size=diag*(celebration?.051f:.035f)*(1+.25f*MathF.Sin(i+t*2));
                canvas.DrawCircle(x+w*px,y+h*py,size,paint);
            }
        }
        switch(f.Kind) {
          case 1: // Aurora
            colors(f.A,f.B,f.C,f.B,f.A,a);
            float drift=.33f*wave;
            linear(-.12f+drift,.2f+.18f*roll,.98f+drift,.75f+.18f*roll);break;
          case 2: // Onda
            float xx=(t*.32f)%2-1;
            stops[0]=stops[4]=Tint(f.A,a*.15f);stops[1]=stops[3]=Tint(f.B,a*.48f);
            stops[2]=Tint(f.C,a);
            linear(xx,.4f,xx+1,.6f,true);break;
          case 3: // Órbita
            colors(f.C,f.B,f.A,f.B,f.C,a);
            radial(new(p.X+w*.38f*MathF.Cos(t*1.44f),p.Y+h*.38f*MathF.Sin(t*1.44f)),diag*.67f);break;
          case 4: // Confete
            colors(f.A,f.B,f.C,f.A,f.B,a*.66f);
            linear(0,.15f*roll,1,.50f+.15f*roll);
            sparks(true);break;
          case 5: // Fôlego
            colors(f.A,f.B,f.C,f.B,f.A,a*(.68f+.32f*wave));
            radial(p,diag*(.56f+.19f*roll));break;
          case 6: // Vaga-lumes
            colors(f.B,f.A,f.B,f.A,f.B,a*.45f);
            linear(0,0,.4f+.16f*roll,1);
            sparks(false);break;
          case 7: // Vinil, ligado ao nível musical
            colors(f.A,f.B,f.C,f.B,f.A,a*(.76f+.24f*e));
            radial(new(p.X+.22f*w*wave,p.Y+.14f*h*roll),diag*(.42f+.18f*e+.10f*roll));break;
          case 8: // Amanhecer
            colors(f.C,f.B,f.A,f.B,f.C,a);
            linear(.40f,-.35f+.32f*roll,.57f,1.10f+.32f*roll);break;
          default:return false;
        }
        return true;
    }
    public void Dispose()=>paint.Dispose();
}

[SupportedOSPlatform("windows")]
internal sealed class Lights : IDisposable
{
    private readonly object gate=new();
    private MemoryMappedFile? map;
    private MemoryMappedViewAccessor? view;
    private Painter? painter;
    private byte[] bytes=new byte[64],candidate=new byte[64];
    private readonly string channel=@"Local\SLStudio.Luzes1."+Environment.ProcessId;
    private long next, nextReport;
    private int frames,devices,pixels,width,height;
    private bool closed;
    private void Release() {
        Array.Clear(bytes);
        view?.Dispose();view=null;
        map?.Dispose();map=null;
        nextReport=0;
    }
    private void Connect() {
        if(view!=null)return;
        map=MemoryMappedFile.OpenExisting(channel,MemoryMappedFileRights.ReadWrite);
        view=map.CreateViewAccessor(0,128);
    }
    public void Render(object? sender,FrameRenderingEventArgs args){
        long now=Environment.TickCount64;
        if(now<next || !Monitor.TryEnter(gate))return;
        try {
            if(closed)return;
            Connect();
            var v=view!;
            Cue f;
            if(PacketReader.TryCopy(v,candidate,out _) && Cue.Read(candidate,now,out f)){
                (bytes,candidate)=(candidate,bytes);
            }else if(!Cue.Read(bytes,now,out f)){
                Release();next=now+150;return;
            }
            if(f.Kind!=0 && f.Amount>0 && MixLink.Current is not ({Preview:true} or {Editing:true} or {InArtemis:true}) &&
               !(f.Kind==7 && MixLink.Current?.MusicVisible==true)){
                painter??=new Painter();
                if(painter.Draw(args.Canvas,f,now))frames++;
            } else next=now+70;
            if(now>=nextReport){
                nextReport=now+180;
                var surface=args.RgbSurface;
                devices=surface.Devices.Count;
                pixels=surface.Leds.Count();
                width=(int)args.Canvas.LocalClipBounds.Width;
                height=(int)args.Canvas.LocalClipBounds.Height;
                v.Write(64,0);
                v.Write(68,Environment.ProcessId);
                v.Write(72,now);
                v.Write(80,frames);v.Write(84,devices);v.Write(88,pixels);
                v.Write(92,width);v.Write(96,height);v.Write(100,f.Kind);
                Thread.MemoryBarrier();
                v.Write(64,0x31524c53);
            }
        }
        catch(Exception) {Release();next=now+1800;}
        finally {Monitor.Exit(gate);}
    }
    public void Dispose(){
        lock(gate){closed=true;Release();painter?.Dispose();painter=null;}
    }
}
