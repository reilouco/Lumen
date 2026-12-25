using Artemis.Plugins.Devices.SL40;
using SkiaSharp;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Buffers.Binary;
using System.Text;
using System.Runtime.Versioning;
[SupportedOSPlatform("windows")]
internal static class Demo {
    const int W=1280,H=720;
    static readonly SKColor White=Hex("F6F7FF"),Soft=Hex("A7B3D2"),Mint=Hex("64EED2"),Muted=Hex("6F7898"),Lines=Hex("2A324C");
    static readonly SKTypeface Face=SKTypeface.FromFamilyName("Segoe UI",SKFontStyle.Normal);
    static readonly SKTypeface Bold=SKTypeface.FromFamilyName("Segoe UI",SKFontStyle.Bold);
    static readonly SKTypeface Mid=SKTypeface.FromFamilyName("Segoe UI Semibold",SKFontStyle.Normal);
    static readonly SKTypeface Mono=SKTypeface.FromFamilyName("Consolas",SKFontStyle.Normal);
    static readonly SKPaint Filter=new(){IsAntialias=true,FilterQuality=SKFilterQuality.High};
    static readonly SKPaint Ink=new(){IsAntialias=true};
    static readonly SKBitmap Scene=new(W,H,SKColorType.Bgra8888,SKAlphaType.Opaque);
    static readonly SKBitmap Faceplate=new(400,400,SKColorType.Bgra8888,SKAlphaType.Opaque);
    static readonly SKCanvas G=new(Scene);
    static readonly SKBitmap Logo=SKBitmap.Decode("logo-lumen.png");

    static readonly string[] Visual=["Espectro","Pulso","Vinil","Ondas","Aurora","Órbita"];
    static readonly string[] Color=["Espectro","Neon","Cor fixa","Ciclo de cores","No ritmo","Aurora"];
    static readonly string[] Strip=["Centro às pontas","Ponta a ponta","Frequências"];
    static SKColor Hex(string c)=>SKColor.Parse(c);
    static SKPaint Brush(SKColor col,float line=0){
        Ink.Style=line>0?SKPaintStyle.Stroke:SKPaintStyle.Fill;
        Ink.StrokeWidth=line;
        Ink.Color=col;
        return Ink;
    }
    static void Label(string s,float x,float y,int size,SKColor color,SKTypeface? face=null,SKTextAlign align=SKTextAlign.Left){
        var key=(size,face??Face);
        using var paint=new SKPaint{IsAntialias=true,Color=color,Typeface=key.Item2,TextSize=size,TextAlign=align,SubpixelText=true};
        G.DrawText(s,x,y,paint);
    }
    static void Disk(float x,float y,float r,SKColor c,float border=0)=>G.DrawCircle(x,y,r,Brush(c,border));
    static void Box(float x,float y,float w,float h,float r,SKColor c,float border=0)=>G.DrawRoundRect(new SKRect(x,y,x+w,y+h),r,r,Brush(c,border));
    static void Aura(float x,float y,float radius,SKColor c) {
        using var s=SKShader.CreateRadialGradient(new(x,y),radius,[c,c.WithAlpha(0)],SKShaderTileMode.Clamp);
        Brush(SKColors.White).Shader=s;G.DrawCircle(x,y,radius,Ink);Ink.Shader=null;
    }
    static void Plate(){
        G.Clear(Hex("0D101B"));
        Aura(310,252,558,Hex("413175").WithAlpha(97));Aura(691,565,459,Hex("195766").WithAlpha(82));
        G.DrawBitmap(Logo,new SKRect(51,34,98,81),Filter);
        Label("Lumen",112,68,31,White,Mid);
        Label("MÚSICA   /   SIMULAÇÃO",239,65,17,Soft,Mono);
        Label("ReiLouco",1226,65,20,Soft,Mid,SKTextAlign.Right);
        G.DrawLine(52,100,1228,100,Brush(Lines,1));
        for(int x=70;x<737;x+=21)for(int y=139;y<582;y+=21)Disk(x,y,1,Hex("A4BAFA").WithAlpha(40));
        Box(88,136,438,410,39,Hex("1A2033"));Box(88,136,438,410,39,Hex("424A6E"),2);
        Box(95,143,424,396,34,Hex("0B101D"));Box(95,143,424,396,34,Hex("313B56"),1);
        for(int i=0;i<4;i++){float x=(i%2==0?107:507),y=(i<2?154:528);Disk(x,y,7,Hex("22293C"));Disk(x,y,4,Hex("090D18"));}
        Disk(307,341,175,Hex("111729"));Disk(307,341,175,Hex("27314D"),3);
        for(int j=0;j<2;j++){
            float x=572+67*j;
            Box(x-25,138,50,408,11,Hex("0A0E1A"));Box(x-25,138,50,408,11,Hex("424A6E"),2);
            for(int i=-1;i<=1;i++)Box(x-1+i*8,145,3,5,1,Soft);
            for(int i=0;i<4;i++)Box(x-13+i*8,531,3,6,1,Muted);
        }
        Box(51,566,659,45,14,Hex("090D19"));Box(51,566,659,45,14,Hex("3B4966"),1.6f);
        // As cotas seguem a ordem dos pontos no mapa do Lumen.
        Label("40  FAN",83,640,17,Soft,Mono);
        Label("12 + 12  MEMÓRIAS",304,640,17,Soft,Mono,SKTextAlign.Center);
        Label("20  FITA",678,640,17,Soft,Mono,SKTextAlign.Right);
        G.DrawLine(756,137,756,633,Brush(Lines,1));
        Label("Barras musicais",797,183,42,White,Bold);
        Label("84 LEDs ligados ao mesmo som",799,218,23,Soft);
        Label("PALETA",801,279,17,Mint,Mono);
        Label("VISUAL DO LCD",801,374,17,Mint,Mono);
        Label("FITA",1022,374,17,Mint,Mono);
        Box(797,451,431,151,20,Hex("181E30"));Box(797,451,431,151,20,Lines,1);
        Label("SINAL DE TESTE",820,489,17,Mint,Mono);
        Label("0,5% da amplitude",820,529,27,White,Mid);
        Label("Faixa original em volume normal no vídeo.",820,573,18,Soft);
        Label("120 BPM",1200,489,16,Soft,Mono,SKTextAlign.Right);
        Label("01",52,686,17,Soft,Mono);
        Label("06",1228,686,17,Soft,Mono,SKTextAlign.Right);
    }
    static void Draw(Meter meter,int n){
        int k=n/240;
        float t=n/60f;
        G.Save();G.Translate(307,341);G.RotateDegrees(t*32);
        using var blade=new SKPath();
        blade.MoveTo(0,-95);blade.CubicTo(30,-101,74,-137,102,-126);
        blade.CubicTo(75,-110,74,-72,44,-68);blade.Close();
        for(int i=0;i<12;i++){G.DrawPath(blade,Brush(Hex("20283C")));G.RotateDegrees(30);}
        G.Restore();
        Disk(307,341,136,Hex("080D19"));Disk(307,341,136,Hex("4B5475"),2);
        Disk(307,341,128,Hex("22273E"));Disk(307,341,125,Hex("566181"),1);
        using(var path=new SKPath()){
            path.AddCircle(307,341,122);
            G.Save();G.ClipPath(path,SKClipOperation.Intersect,true);G.DrawBitmap(Faceplate,new SKRect(185,219,429,463),Filter);G.Restore();
        }
        for(int i=0;i<84;i++){
            int lane=Rig.Lane(i),j=i-Rig.Start[lane],total=Rig.Length[lane];
            float width=22,height=26,x,y;
            if(lane<4){
                int sign=lane<2?-1:1;
                float inset=42*Math.Max(0,2-Math.Min(j,total-1-j));
                x=307+sign*(lane%2==0?166-inset:193);
                y=173+336f*j/(total-1);
                if(lane%2==1){width=13;height=38;}
            }else if(lane<6){x=572+(lane-4)*67;y=173+336f*j/11;width=31;height=26;}
            else{x=75+32.15f*j;y=588;width=27;height=20;}
            var c=meter.Output[i];
            float glow=Math.Max(c.Red,Math.Max(c.Green,c.Blue))/255f;
            if(glow>.1f){
                Box(x-width*.5f-3,y-height*.5f-3,width+6,height+6,5,c.WithAlpha((byte)(glow*29)));
                Box(x-width*.5f-1.6f,y-height*.5f-1.6f,width+3.2f,height+3.2f,4,c.WithAlpha((byte)(glow*34)));
            }
            Box(x-width*.5f,y-height*.5f,width,height,3.8f,Rig.Blend(c,Hex("192236"),.91f*(1-glow)*(1-glow)));
            Box(x-width*.5f,y-height*.5f,width,height,3.8f,glow<.18f?Lines:SKColors.White.WithAlpha(85),1.2f);
        }
        Label(Color[k],800,323,31,White,Mid);
        for(int i=0;i<3;i++)Box(1079+51*i,295,45,30,8,meter.Palette[i]);
        Label(Visual[k],800,412,25,White,Mid);
        Label(Strip[k%3],1021,412,23,White,Mid);
        for(int j=0;j<7;j++){
            float h=meter.Level[j]*37;
            Box(1100+j*15,533-h,10,h,3,meter.Palette[j%3]);
        }
        for(int i=0;i<6;i++){
            float x=91+185*i,pct=Math.Clamp(n/240f-i,0,1);
            Box(x,677,175,6,3,Lines);
            if(pct>0)Box(x,677,175*pct,6,3,i==k?Mint:Hex("8572E6"));
        }
    }
    public static void Make(bool single){
        Plate();
        using var plate=Scene.Copy();
        using var f=File.OpenRead("lumen-av.bin");
        using var proc=new Process();
        var psi=new ProcessStartInfo(File.ReadAllText("caminho-ffmpeg.txt").Trim()){CreateNoWindow=true,UseShellExecute=false,RedirectStandardInput=true};
        foreach(string arg in new string[]{"-hide_banner","-v","error","-y","-f","rawvideo","-pix_fmt","bgra","-s","1280x720","-r","60","-i","pipe:0","-i","ensaio.wav","-c:a","aac","-b:a","160k","-shortest","-c:v","libx264","-pix_fmt","yuv420p","-preset","veryfast","-crf","16","-threads","3","-movflags","+faststart","Lumen - Barras musicais.mp4"})psi.ArgumentList.Add(arg);
        if(!single){proc.StartInfo=psi;proc.Start();proc.PriorityClass=ProcessPriorityClass.BelowNormal;}
        Meter meter=new();byte[] image=new byte[400*400*4];byte[] buffer=new byte[W*H*4];
        int[] seen=new int[84];int different=0,frames=0;

        for(int n=0;n<1440;n++){
            long now=1000000+(long)Math.Round(n*1000d/60);
            if(n%2==0){
                f.ReadExactly(meter.Block);f.ReadExactly(image);
                Marshal.Copy(image,0,Faceplate.GetPixels(),image.Length);Faceplate.NotifyPixelsChanged();
            }
            if(!meter.Load(now))throw new Exception("Pacote "+n);
            meter.Colorize(0);
            for(int k=0;k<84;k++){
                if(meter.Gate[k]>.2f)seen[k]++;
                if(meter.Pixel(k).Alpha!=255)throw new Exception("Máscara");
            }
            if(!meter.Output.AsSpan(0,20).SequenceEqual(meter.Output.AsSpan(20,20)))different++;
            if(single && n!=105 && n!=510 && n!=1195)continue;
            G.DrawBitmap(plate,0,0);
            Draw(meter,n);
            if(single){
                using var png=Scene.Encode(SKEncodedImageFormat.Png,100);File.WriteAllBytes("frame-"+n+".png",png.ToArray());
            }else{
                Marshal.Copy(Scene.GetPixels(),buffer,0,buffer.Length);
                proc.StandardInput.BaseStream.Write(buffer);frames++;
            }
        }
        if(!single){
            proc.StandardInput.Close();
            if(!proc.WaitForExit(25000)||proc.ExitCode!=0||frames!=1440)throw new Exception("Exportação");
        }
        Console.WriteLine("LEDs acima de 20% por canal • "+string.Join("  ",Rig.Start.Select((pos,i)=>seen.Skip(pos).Take(Rig.Length[i]).Min())));
        Console.WriteLine($"Atividade {seen.Count(a=>a>0)}/84 • lados diferentes em {different}/1440 quadros • exportados {frames}");
        if(seen.Any(a=>a==0)||different<1200)throw new Exception("Cobertura dos LEDs");
    }
}
