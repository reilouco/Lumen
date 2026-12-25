using Artemis.Core;
using Artemis.Core.LayerBrushes;
using SkiaSharp;

namespace Artemis.Plugins.Devices.SL40;

// Os valores ficam registrados nos perfis. Só acrescentar ao final.
public enum Pattern { Glitch=9, Natal, AnoNovo, Aniversário, Carnaval, Páscoa, Namorados,
    FestaJunina, Halloween, SãoPatrício, Forja93, ÚltimaPorta, ChuvaDeCódigo, RaliNeon,
    MaréViva, Prisma, EclipseLunar, Sonar }

internal sealed class Track
{
    internal const int First=9,Last=26,Magic=0x3158464c;
    private const int Stride=Rig.Count*6;
    public readonly int Count;
    private readonly byte[] colors,frames;
    private static readonly Lazy<Track[]> Library=new(Read,true);
    private Track(BinaryReader data){
        Count=data.ReadInt32();
        if(Count<1 || Count>2400)throw new InvalidDataException("Quantidade de quadros");
        colors=data.ReadBytes(12);
        frames=data.ReadBytes(Count*Stride);
        if(frames.Length!=Count*Stride)throw new EndOfStreamException();
    }
    private static Track[] Read(){
        using var s=typeof(Track).Assembly.GetManifestResourceStream("Lumen.Tracks")!;
        using var reader=new BinaryReader(s);
        if(reader.ReadInt32()!=Magic||reader.ReadInt32()!=40||reader.ReadInt32()!=Last-First+1)
            throw new InvalidDataException("Versão dos efeitos");
        var result=new Track[Last-First+1];
        for(int i=0;i<result.Length;i++)result[i]=new Track(reader);
        if(s.Position!=s.Length)throw new InvalidDataException("Tamanho dos efeitos");
        return result;
    }
    public static Track At(int style)=>Library.Value[Math.Clamp(style,First,Last)-First];
    public static int Slot(int k,int flip){
        int l=Rig.Lane(k);
        return (flip&(1<<l))==0 ? k : Rig.Start[l]*2+Rig.Length[l]-k-1;
    }
    public SKColor Pixel(long frame,int k,SKColor a,SKColor b,SKColor c,int gain){
        int j=(int)(Math.Max(frame,0L)%Count)*Stride+k*6;
        int u=frames[j+3],v=frames[j+4],w=frames[j+5];
        byte Channel(int i,int r,int g,int bl) {
            int value=frames[j+i]*255+u*(r-colors[i])+v*(g-colors[3+i])+w*(bl-colors[6+i]);
            return (byte)((Math.Clamp(value,0,65025)*gain+12750)/25500);
        }
        return new(Channel(0,a.Red,b.Red,c.Red),Channel(1,a.Green,b.Green,c.Green),Channel(2,a.Blue,b.Blue,c.Blue));
    }
}

public sealed class TrackProperties : LayerPropertyGroup
{
    [PropertyDescription(Name="Movimento")]
    public EnumLayerProperty<Pattern> Style {get;set;}=null!;
    [PropertyDescription(Name="Primeira cor")]
    public SKColorLayerProperty First {get;set;}=null!;
    [PropertyDescription(Name="Segunda cor")]
    public SKColorLayerProperty Second {get;set;}=null!;
    [PropertyDescription(Name="Terceira cor")]
    public SKColorLayerProperty Third {get;set;}=null!;
    [PropertyDescription(Name="Velocidade", MinInputValue=0, MaxInputValue=400, InputAffix="%")]
    public IntLayerProperty Speed {get;set;}=null!;
    [PropertyDescription(Name="Intensidade", MinInputValue=0, MaxInputValue=100, InputAffix="%")]
    public IntLayerProperty Intensity {get;set;}=null!;
    protected override void PopulateDefaults(){
        Style.DefaultValue=Pattern.Glitch;
        First.DefaultValue=new SKColor(0,207,255);
        Second.DefaultValue=new SKColor(255,0,81);
        Third.DefaultValue=new SKColor(132,0,247);
        Speed.DefaultValue=Intensity.DefaultValue=100;
    }
    protected override void EnableProperties() {}
    protected override void DisableProperties() {}
}

// Uma camada pode abranger os 84 LEDs. O perfil é autônomo, inclusive com o Lumen fechado.
public sealed class TrackBrush : PerLedLayerBrush<TrackProperties>
{
    private double elapsed;
    private int seen,flip;
    private long next;
    public override void EnableLayerBrush(){elapsed=0;seen=flip=0;next=0;}
    public override void DisableLayerBrush(){}
    public override void Update(double deltaTime){
        if(double.IsFinite(deltaTime) && deltaTime>=0)
            elapsed+=deltaTime*Math.Clamp(Properties.Speed.CurrentValue,0,400)*.4;
        long now=Environment.TickCount64;
        if(now>=next){seen=0;next=now+1600;}
    }
    private void Direction(int lane,ArtemisLed led){
        int n=Rig.Start[lane],end=n+Rig.Length[lane]-1;
        float? first=null,last=null;
        foreach(var item in led.Device.Leds) {
            int i=Rig.Slot(led.Device.Identifier,item.RgbLed.Id);
            if(i==n)first=item.AbsoluteRectangle.MidY;
            if(i==end)last=item.AbsoluteRectangle.MidY;
        }
        int bit=1<<lane;
        if(first>last)flip|=bit;else flip&=~bit;
        seen|=bit;
    }
    public override SKColor GetColor(ArtemisLed led,SKPoint renderPoint) {
        int k=Rig.Slot(led.Device.Identifier,led.RgbLed.Id);
        if(k<0)return SKColors.Transparent;
        int lane=Rig.Lane(k);
        if(lane<6&&(seen&(1<<lane))==0)Direction(lane,led);
        var p=Properties;
        return Track.At((int)p.Style.CurrentValue).Pixel((long)(elapsed+1e-7),Track.Slot(k,flip),
               p.First.CurrentValue,p.Second.CurrentValue,p.Third.CurrentValue,Math.Clamp(p.Intensity.CurrentValue,0,100));
    }
}
