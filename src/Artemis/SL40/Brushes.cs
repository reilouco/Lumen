using Artemis.Core;
using Artemis.Core.LayerBrushes;
using SkiaSharp;

namespace Artemis.Plugins.Devices.SL40;

[PluginFeature(Name="Lumen · Luz e música", AlwaysEnabled=true)]
public sealed class LumenBrushProvider : LayerBrushProvider
{
    public override void Enable()
    {
        RegisterLayerBrushDescriptor<MusicBrush>("Lumen · Barras musicais",
            "Usa o espectro do Lumen. Selecione os LEDs no mapa e ajuste cor e intensidade por camada.","Equalizer");
        RegisterLayerBrushDescriptor<TrackBrush>("Lumen · Cenas por LED",
            "Glitch, festas e sequências de 84 pontos. Edite o movimento, as cores, a seleção e o ritmo.","AnimationPlay");
        RegisterLayerBrushDescriptor<SceneBrush>("Lumen · Efeitos",
            "Oito efeitos para a seleção de LEDs. Ajuste cores, intensidade e velocidade aqui mesmo.","Palette");
    }
    public override void Disable() {}
}

public sealed class MusicProperties : LayerPropertyGroup
{
    [PropertyDescription(Name="Usar uma cor nesta camada", Description="Desative para acompanhar as cores do Lumen.")]
    public BoolLayerProperty Custom {get;set;}=null!;
    [PropertyDescription(Name="Cor da camada")]
    public SKColorLayerProperty Color {get;set;}=null!;
    [PropertyDescription(Name="Intensidade", MinInputValue=0, MaxInputValue=100, InputAffix="%")]
    public IntLayerProperty Intensity {get;set;}=null!;
    protected override void PopulateDefaults(){
        Custom.DefaultValue=false;
        Color.DefaultValue=new SKColor(66,232,193);
        Intensity.DefaultValue=100;
    }
    protected override void EnableProperties() {}
    protected override void DisableProperties() {}
}

public sealed class MusicBrush : PerLedLayerBrush<MusicProperties>
{
    public override void EnableLayerBrush() {}
    public override void DisableLayerBrush() {}
    public override void Update(double deltaTime) {}
    public override SKColor GetColor(ArtemisLed led, SKPoint renderPoint) =>
        MixLink.ForLed(Rig.Slot(led.Device.Identifier,led.RgbLed.Id),
                       Properties.Custom.CurrentValue,Properties.Color.CurrentValue,Properties.Intensity.CurrentValue*.01f);
}

public enum Atmosphere { Aurora=1,Onda,Órbita,Confete,Fôlego,VagaLumes,Vinil,Amanhecer }

public sealed class SceneProperties : LayerPropertyGroup
{
    [PropertyDescription(Name="Movimento")]
    public EnumLayerProperty<Atmosphere> Style {get;set;}=null!;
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
        Style.DefaultValue=Atmosphere.Aurora;
        First.DefaultValue=new SKColor(10,238,200);
        Second.DefaultValue=new SKColor(85,106,244);
        Third.DefaultValue=new SKColor(237,124,224);
        Speed.DefaultValue=Intensity.DefaultValue=100;
    }
    protected override void EnableProperties() {}
    protected override void DisableProperties() {}
}
public sealed class SceneBrush : LayerBrush<SceneProperties>
{
    private Painter? painter;
    private double elapsed;
    private static uint Rgb(SKColor c)=>(uint)(c.Red<<16|c.Green<<8|c.Blue);
    public override void EnableLayerBrush() {painter??=new Painter();}
    public override void DisableLayerBrush(){painter?.Dispose();painter=null;}
    public override void Update(double deltaTime) {
        if(double.IsFinite(deltaTime) && deltaTime>=0)
            elapsed+=deltaTime*Math.Clamp(Properties.Speed.CurrentValue,0,400)*.01;
    }
    public override void Render(SKCanvas canvas,SKRect bounds,SKPaint paint){
        if(painter==null)return;
        var p=Properties;
        var cue=new Cue((int)p.Style.CurrentValue,0,0,Math.Clamp(p.Intensity.CurrentValue,0,100),
            Rgb(p.First.CurrentValue),Rgb(p.Second.CurrentValue),Rgb(p.Third.CurrentValue),
            MixLink.Current?.Energy??0);
        canvas.SaveLayer(paint);
        try{
            canvas.ClipRect(bounds);
            painter.Draw(canvas,cue,(long)(elapsed*1000));
        }finally{canvas.Restore();}
    }
}
