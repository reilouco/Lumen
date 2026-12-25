using System.Buffers.Binary;
using System.IO.MemoryMappedFiles;
using System.Runtime.Versioning;
using Artemis.Core;
using Artemis.Core.Services;
using RGB.NET.Core;
using SkiaSharp;

namespace Artemis.Plugins.Devices.SL40;

// Dados locais de cor e nível, sem áudio, nomes de faixa, caminhos ou comandos.
// Os quatro dispositivos são identificados, não inferidos pela ordem de detecção.
internal static class Rig
{
    internal const int Count=84;
    public static readonly int[] Start=[0,12,20,32,40,52,64];
    public static readonly int[] Length=[12,8,12,8,12,12,20];
    public static int Slot(string device, LedId id)
    {
        (int first,int n,LedId origin)=device switch{
            "SL Wireless LCD 120-Lian Li-12SLLCD1W1B-Fan"=>(0,40,LedId.Fan1),
            "Corsair Dominator Platinum-Corsair-Dominator Platinum-DRAM"=>(40,12,LedId.DRAM1),
            "Corsair Dominator Platinum (2)-Corsair-Dominator Platinum-DRAM"=>(52,12,LedId.DRAM1),
            "ASUS ROG STRIX B550-I GAMING (2)-ASUS-ROG STRIX B550-I GAMING-Mainboard"=>(64,20,LedId.Mainboard1),
            _=>(0,0,(LedId)0)
        };
        int offset=(int)id-(int)origin;
        return offset>=0 && offset<n ? first+offset : -1;
    }
    public static int Lane(int k)=>k<12?0:k<20?1:k<32?2:k<40?3:k<52?4:k<64?5:6;
    public static SKColor Tint(int v)=>new((byte)(v>>16),(byte)(v>>8),(byte)v);
    public static SKColor Blend(SKColor a,SKColor b,float t)
    {
        t=Math.Clamp(t,0,1);
        return new((byte)(a.Red+(b.Red-a.Red)*t+.5f),(byte)(a.Green+(b.Green-a.Green)*t+.5f),(byte)(a.Blue+(b.Blue-a.Blue)*t+.5f));
    }
}
// Ler num espaço separado. O produtor pode publicar outro quadro durante
// ReadArray. Nenhum byte dessa tentativa pode aparecer no quadro em uso.
internal static class PacketReader
{
    public static bool TryCopy(MemoryMappedViewAccessor view,byte[] buffer,out uint seq)
    {
        for(int i=0;i<2;i++){
            seq=view.ReadUInt32(4);
            if((seq&1)!=0)continue;
            Thread.MemoryBarrier();
            int n=view.ReadArray(0,buffer,0,buffer.Length);
            Thread.MemoryBarrier();
            if(n==buffer.Length && seq==view.ReadUInt32(4) &&
               seq==BinaryPrimitives.ReadUInt32LittleEndian(buffer.AsSpan(4)))return true;
        }
        seq=0;
        return false;
    }
}
internal sealed class Meter
{
    internal const uint Magic=0x32554D4C; // LMU2
    public byte[] Block {get;private set;}=new byte[464];
    private byte[] pending=new byte[464];
    public readonly float[] Level=new float[7],Peak=new float[7];
    public readonly SKColor[] Palette=new SKColor[3];
    public readonly float[] Gate=new float[Rig.Count];
    public readonly SKColor[] Output=new SKColor[Rig.Count];
    public int Flags,Amount,Reverse,Style,Background;
    private uint revision;
    private long received;
    private readonly float[] from=new float[7],to=new float[7];
    public int Read(int pos)=>BinaryPrimitives.ReadInt32LittleEndian(Block.AsSpan(pos));
    public void Reset()
    {
        revision=0;received=0;
        Array.Clear(Block);
    }
    public bool Acquire(MemoryMappedViewAccessor view,long now,out uint seq,out bool held)
    {
        if(PacketReader.TryCopy(view,pending,out seq)){
            (Block,pending)=(pending,Block);
            if(Load(now)){
                held=false;
                return true;
            }
            (Block,pending)=(pending,Block);
        }
        // A retenção nunca renova o prazo da origem. Ao sair ou morrer
        // o cliente, o Artemis reassume os LEDs dentro do prazo original.
        held=true;seq=0;
        return revision!=0 && Load(now);
    }
    public bool Load(long now)
    {
        var b=Block.AsSpan();
        if(BinaryPrimitives.ReadUInt32LittleEndian(b)!=Magic)return false;
        long tick=BinaryPrimitives.ReadInt64LittleEndian(b.Slice(8));
        if(tick<=0||tick>now+90||now-tick>1250)return false;
        uint seq=BinaryPrimitives.ReadUInt32LittleEndian(b.Slice(4));
        int flags=Read(16),amount=Read(20),flip=Read(24),pattern=Read(28);
        if(seq==0||(seq&1)!=0||flags is <0 or >127||amount is <0 or >100||
           Read(76) is <0 or >Track.Last || Read(112) is <0 or >400 ||
           flip is <0 or >127||pattern is <0 or >2||Read(72) is <0 or >100)return false;
        for(int i=0;i<7;i++)
            if(Read(32+4*i) is <0 or >1000 || Read(80+4*i) is <0 or >1000)return false;
        if(revision!=seq || tick!=received)
        {
            Flags=flags;Amount=amount;Reverse=flip;Style=pattern;Background=Read(72);
            for(int i=0;i<3;i++)Palette[i]=Rig.Tint(Read(60+4*i));
            for(int i=0;i<7;i++){
                from[i]=revision==0?Read(32+4*i)*.001f:Level[i];
                to[i]=Read(32+4*i)*.001f;
                Peak[i]=Read(80+4*i)*.001f;
            }
            revision=seq;received=tick;
        }
        // Entre dois pacotes a 30 Hz, o Artemis pode pintar 60 ou 120 vezes por segundo.
        float t=Math.Clamp((now-received+6)*.030f,0f,1f);
        float hold=Math.Clamp((550-(now-tick))/250f,0,1);
        for(int i=0;i<7;i++)Level[i]=(from[i]+(to[i]-from[i])*t)*hold;
        return true;
    }
    public void Colorize(int orientation)
    {
        for(int k=0;k<Rig.Count;k++)
        {
            int lane=Rig.Lane(k),n=Rig.Length[lane];
            int i=k-Rig.Start[lane];
            bool flip=((Reverse^orientation)&(1<<lane))!=0;
            // Posição 0 na base das colunas. As duas partes da fita têm a mesma origem central.
            if(lane<6?!flip:flip)i=n-1-i;
            float m=Level[lane],peak=Peak[lane];
            if(lane==6 && Style==0){
                bool right=i>=10;i=right?i-10:9-i;n=10;
                m=.73f*m+.27f*Level[right?2:0];
                peak=0;
            }
            float f=(i+.5f)/n;
            float bar=Math.Clamp(m*n-i,0,1);
            if(lane==6 && Style==2){
                int band=Math.Min(5,i*6/20);
                bar=Math.Clamp(.06f*m+.94f*Level[band],0,1);
                f=bar;peak=0;
            }
            SKColor c=f<.52f?Rig.Blend(Palette[0],Palette[1],f/.52f):Rig.Blend(Palette[1],Palette[2],(f-.52f)/.48f);
            float light=Background*.01f+bar*(1-Background*.01f);
            if(peak>.15f && i==Math.Min(n-1,(int)(peak*n)) && peak>m+.025f) {
                c=Rig.Blend(Palette[2],SKColors.White,.46f);light=.75f;
            }
            Gate[k]=light;
            Output[k]=Rig.Blend(SKColors.Black,c,light);
        }
    }
    public SKColor Pixel(int k)
    {
        int i=128+k*4;
        return new(Block[i],Block[i+1],Block[i+2],Block[i+3]);
    }
}

[SupportedOSPlatform("windows")]
internal sealed class MixLink(IDeviceService devices,IProfileService profiles):IDisposable
{
    private readonly Transfer transfer=new(profiles);
    public bool Editing {get;private set;}
    public bool InArtemis {get;private set;}
    public static volatile MixLink? Current;
    private readonly object gate=new();
    private MemoryMappedFile? map;
    private MemoryMappedViewAccessor? view;
    private SKPaint? paint;
    private Painter? atmosphere;
    private SKPath? selection;
    private readonly byte[] mask=new byte[Rig.Count];
    private int effect,speed;
    private long epoch;
    private readonly string channel=@"Local\Lumen.Mix2."+Environment.ProcessId;
    private readonly Meter m=new();
    private ArtemisLed?[] points=new ArtemisLed?[Rig.Count],nextPoints=new ArtemisLed?[Rig.Count];
    private readonly byte[] samples=new byte[Rig.Count*4];
    private long checkAt,reportAt,topologyAt,nativeUntil;
    private int count,bars,previews,orientation,missed,requests,heldFrames,drops,refreshConflicts;
    private bool closed,valid;
    public bool MusicVisible{get;private set;}
    public bool Preview{get;private set;}
    public int Energy=>valid&&(m.Flags&4)!=0?(int)(m.Level[6]*100):0;
    public static SKColor ForLed(int slot,bool custom,SKColor color,float gain)
    {
        var self=Current;
        if(self==null||slot<0||slot>=Rig.Count)return SKColors.Transparent;
        self.nativeUntil=Environment.TickCount64+650;
        if(!self.valid||(self.m.Flags&4)==0)return SKColors.Transparent;
        var meter=self.m;
        var c=custom?Rig.Blend(SKColors.Black,color,meter.Gate[slot]):meter.Output[slot];
        return Rig.Blend(SKColors.Black,c,Math.Clamp(gain,0,1));
    }
    private void Locate(long now)
    {
        // A redetecção do OpenRGB pode modificar a coleção no meio da leitura.
        // Publicar o desenho todo de uma só vez, inclusive remoções legítimas.
        Array.Clear(nextPoints);
        int nextCount=0,nextOrientation=0;
        foreach(var dev in devices.EnabledDevices)
        foreach(var led in dev.Leds){
            int k=Rig.Slot(dev.Identifier,led.RgbLed.Id);
            if(k<0 || nextPoints[k]!=null)continue;
            nextPoints[k]=led;nextCount++;
        }
        for(int i=0;i<6;i++) {
            int first=Rig.Start[i],last=first+Rig.Length[i]-1;
            if(nextPoints[first]?.AbsoluteRectangle.MidY>nextPoints[last]?.AbsoluteRectangle.MidY)nextOrientation|=1<<i;
        }
        selection?.Dispose();selection=null;
        (points,nextPoints)=(nextPoints,points);
        count=nextCount;orientation=nextOrientation;
        topologyAt=now+(count<Rig.Count?650:1800);
    }
    private void Drop()
    {
        if(valid)drops++;
        m.Reset();
        epoch=0;
        valid=Preview=MusicVisible=Editing=InArtemis=false;
        view?.Dispose();view=null;
        map?.Dispose();map=null;
        reportAt=topologyAt=0;
    }
    private void PaintAtmosphere(SKCanvas canvas,long now){
        int kind=m.Read(76),rate=m.Read(112);
        if(kind!=effect || speed!=rate || epoch==0){
            effect=kind;speed=rate;epoch=now;
        }
        if(kind>=Track.First){
            // O mesmo banco de quadros da prévia. Nenhuma escrita no disco nem temporizador extra.
            var movie=Track.At(kind);
            long frame=(now-epoch)*rate/2500L;
            if(kind==(int)Pattern.Glitch && rate==100){
                long clock=BinaryPrimitives.ReadInt64LittleEndian(m.Block.AsSpan(8));
                frame=(Math.Max(0,m.Read(116))+(long)Math.Max(0,now-clock))/25;
            }
            paint??=new SKPaint{IsAntialias=false,BlendMode=SKBlendMode.SrcOver};
            for(int i=0;i<points.Length;i++) {
                if(points[i] is not {} led || m.Block[131+4*i]==0)continue;
                paint.Color=movie.Pixel(frame,Track.Slot(i,orientation),m.Palette[0],m.Palette[1],m.Palette[2],m.Amount);
                canvas.DrawRect(led.AbsoluteRectangle,paint);
            }
            return;
        }
        bool refresh=selection==null;
        for(int k=0;k<points.Length;k++){
            byte a=m.Block[131+4*k];
            if(mask[k]!=a){mask[k]=a;refresh=true;}
        }
        if(refresh){
            selection??=new SKPath();
            selection.Reset();
            for(int k=0;k<points.Length;k++)if(mask[k]!=0 && points[k] is {} led)
                selection.AddRect(led.AbsoluteRectangle);
        }
        atmosphere??=new Painter();
        var cue=new Cue(kind,0,0,m.Amount,(uint)m.Read(60),(uint)m.Read(64),(uint)m.Read(68),Energy);
        canvas.Save();
        try{
            canvas.ClipPath(selection!);
            atmosphere.Draw(canvas,cue,(now-epoch)*rate/100);
        }finally{canvas.Restore();}
    }
    public void Render(object? sender,FrameRenderingEventArgs args)
    {
        long now=Environment.TickCount64;
        if(now<checkAt||!Monitor.TryEnter(gate))return;
        try{
            if(closed)return;
            if(view==null){
                map=MemoryMappedFile.OpenExisting(channel,MemoryMappedFileRights.ReadWrite);
                view=map.CreateViewAccessor(0,2048,MemoryMappedFileAccess.ReadWrite);
            }
            var v=view;
            if(!m.Acquire(v,now,out uint seq,out bool held)){
                if(valid)missed++;
                Drop();checkAt=now+100;return;
            }
            if(held)heldFrames++;
            valid=true;
            int command=m.Read(108);
            if(!held && command>0 && transfer.Last?.Token!=command){
                byte[] request=new byte[576];
                v.ReadArray(1024,request,0,request.Length);
                Thread.MemoryBarrier();
                if(seq==v.ReadUInt32(4))transfer.Begin(command,request,now);
            }
            if(now>=topologyAt){
                try{Locate(now);}
                catch(InvalidOperationException){refreshConflicts++;topologyAt=now+180;}
            }
            bool native=now<nativeUntil;
            Editing=profiles.FocusProfile!=null;
            if(now>=reportAt){
                try{InArtemis=profiles.ProfileCategories.Any(c=>c.Name=="Lumen"&&c.ProfileConfigurations.Any(x=>x.Profile!=null&&!x.IsSuspended));}
                catch(InvalidOperationException){refreshConflicts++;}
            }
            Preview=(m.Flags&(2|64))!=0;
            bool draw=Preview||(!Editing&&!InArtemis&&!native);
            MusicVisible=(m.Flags&4)!=0&&(((m.Flags&1)!=0&&draw)||native);
            bool automatic=draw&&(m.Flags&5)==5 && m.Amount>0;
            bool still=draw&&(m.Flags&(2|32))!=0;
            if((m.Flags&4)!=0)m.Colorize(orientation);
            if(draw&&(m.Flags&16)!=0){
                PaintAtmosphere(args.Canvas,now);
                previews++;
            }else epoch=0;
            if(automatic||still){
                paint??=new SKPaint{IsAntialias=false,BlendMode=SKBlendMode.SrcOver};
                for(int k=0;k<points.Length;k++) {
                    var item=points[k];
                    if(item==null)continue;
                    var px=m.Pixel(k);
                    var col=still?px:m.Output[k].WithAlpha((byte)((m.Amount*px.Alpha+50)/100));
                    if(col.Alpha==0)continue;
                    var r=item.AbsoluteRectangle;
                    paint.Color=col;
                    args.Canvas.DrawRect(r,paint);
                }
                if(still)previews++;else bars++;
            }
            if(now>=reportAt){
                reportAt=now+150;
                v.Write(512,0);
                v.Write(940,Track.Magic);
                v.Write(516,Environment.ProcessId);
                v.Write(520,now);
                v.Write(528,count);v.Write(532,orientation);
                v.Write(536,bars);v.Write(540,previews);
                v.Write(544,native?1:0);v.Write(548,missed);
                v.Write(552,m.Flags);v.Write(556,++requests);
                v.Write(560,Editing?1:0);v.Write(564,InArtemis?1:0);
                v.Write(944,heldFrames);v.Write(948,drops);v.Write(952,refreshConflicts);
                v.Write(956,0x314D434Cu); // LCM1, diagnóstico opcional de continuidade
                if(transfer.Last is {} res){
                    v.Write(912,res.Token);v.Write(916,res.State);
                    if(res.State==2 && (v.ReadInt32(936)!=res.Token)){
                        v.WriteArray(920,res.Id.ToByteArray(),0,16);
                        v.Write(936,res.Token);
                    }
                }
                if((m.Flags&8)!=0){
                    for(int i=0;i<points.Length;i++) {
                        int j=i*4;
                        if(points[i] is not {} p){samples[j+3]=0;continue;}
                        var c=p.RgbLed.Color;
                        samples[j]=RGBColor.GetR(c);samples[j+1]=RGBColor.GetG(c);samples[j+2]=RGBColor.GetB(c);samples[j+3]=255;
                    }
                    v.WriteArray(576,samples,0,samples.Length);
                }
                Thread.MemoryBarrier();
                v.Write(512,0x32524D4Cu);
            }
            // Ocioso e sem editor ativo, basta ler o sinal do aplicativo algumas vezes por segundo.
            if(!MusicVisible&&!Preview&&(m.Flags&(8|16|32))==0)checkAt=now+85;
        }
        catch(Exception){Drop();checkAt=now+800;}
        finally{Monitor.Exit(gate);}
    }
    public void Dispose()
    {
        lock(gate){
            closed=true;transfer.Closed=true;Drop();Array.Clear(points);Array.Clear(nextPoints);paint?.Dispose();paint=null;
            atmosphere?.Dispose();selection?.Dispose();atmosphere=null;selection=null;
        }
    }
}
