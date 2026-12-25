using Artemis.Plugins.Devices.SL40;
using SkiaSharp;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Buffers.Binary;
[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")]
MixLink.Current=null;
if(args.Length==1 && args[0]=="--estabilidade"){ProvaPacote.Validar();return;}
if(args.Length==2&&args[0]=="--tracks"){ProvaTracks.Validate(args[1]);return;}
if(args.Length>0 && args[0]=="--lumen"){Demo.Make(args.Contains("--frame"));return;}
using var paint=new Painter();
using var bitmap=new SKBitmap(800,480);
using var canvas=new SKCanvas(bitmap);
byte[] block=new byte[64];
BinaryPrimitives.WriteUInt32LittleEndian(block,0x31414c53u);
BinaryPrimitives.WriteInt32LittleEndian(block.AsSpan(8),2);
BinaryPrimitives.WriteInt32LittleEndian(block.AsSpan(12),55);
BinaryPrimitives.WriteInt64LittleEndian(block.AsSpan(16),1000);
BinaryPrimitives.WriteInt64LittleEndian(block.AsSpan(24),1000);
if(!Cue.Read(block,1050,out _)||Cue.Read(block,2801,out _)||Cue.Read(block.AsSpan(0,63),1050,out _))throw new Exception("TTL");
foreach(int offset in new[]{8,12,32,48}) {
  block[offset+3]=255;
  if(Cue.Read(block,1010,out _))throw new Exception("Bounds");
  block[offset+3]=0;
}
var sw=Stopwatch.StartNew();
for(int i=1;i<=8;i++){
    var f=new Cue(i,1000,8000,75,0x457def,0xb63baa,0xfec467,65);
    if(paint.Draw(canvas,f,9000))throw new Exception("Duração");
    var hashes=new HashSet<(SKColor,SKColor,SKColor)>();
    for(int t=0;t<24;t++){
        canvas.Clear(SKColors.Black);
        if(!paint.Draw(canvas,f,1500+t*200))throw new Exception("Pintura");
        hashes.Add((bitmap.GetPixel(70,190),bitmap.GetPixel(330,260),bitmap.GetPixel(735,200)));
    }
    if(hashes.Count<8)throw new Exception("Imóvel, efeito "+i);
    Console.Write(i+"="+hashes.Count+" ");
}
Console.WriteLine("quadros distintos, "+sw.ElapsedMilliseconds+" ms");


var m=new Meter();
var header=File.ReadAllBytes("niveis.bin");
header.CopyTo(m.Block,0);
if(!m.Load(1100)||m.Load(2300))throw new Exception("Pacote");
m.Colorize(0);
for(int i=0;i<6;i++) {
    int k=Rig.Start[i],last=k+Rig.Length[i]-1;
    if(m.Gate[k]>=m.Gate[last])throw new Exception("Orientação das colunas");
}
m.Colorize(0x3f);
for(int i=0;i<6;i++){
    int k=Rig.Start[i],last=k+Rig.Length[i]-1;
    if(m.Gate[k]<=m.Gate[last])throw new Exception("Orientação invertida");
}
m.Block[4]=3;
if(m.Load(1200))throw new Exception("Pacote incompleto");
int[] counts={84,7,1,56,42};
for(int i=0;i<counts.Length;i++){
    var msg=File.ReadAllBytes($"campo-{i}.bin");
    var p=Preset.Decode(msg,3,1001)??throw new Exception("Formato");
    if(Preset.Decode(msg,3,8000)!=null||Preset.Decode(msg,1,1001)!=null)throw new Exception("Repetição");
    using var memory=p.Pack();
    using var file=File.OpenRead($"preset-{i}.zip");
    var a=Verify(memory,counts[i]);
    var b=Verify(file,counts[i]);
    if(a!=b)throw new Exception("Propriedades ZIP e cópia direta divergem em "+i);
    Console.Write($" {i}={counts[i]}");
}
Console.WriteLine(" | Duas rotas de importação compatíveis.");
string Verify(Stream stream,int count){
    using var z=new System.IO.Compression.ZipArchive(stream,System.IO.Compression.ZipArchiveMode.Read,true);
    T Entity<T>(string name){
        using var r=z.GetEntry(name)!.Open();
        return System.Text.Json.JsonSerializer.Deserialize<T>(r,Artemis.Core.CoreJson.GetJsonSerializerOptions())!;
    }
    var c=Entity<Artemis.Storage.Entities.Profile.ProfileConfigurationEntity>("configuration.json");
    var p=Entity<Artemis.Storage.Entities.Profile.ProfileEntity>("profile.json");
    if(c.ProfileId!=p.Id || c.Name!=p.Name || !c.IsSuspended || p.Folders.Single().ParentId!=p.Id || p.Layers.Count!=count)throw new Exception("Identidade");
    HashSet<int> leds=new();
    var names=new List<object>();
    foreach(var l in p.Layers){
        if(l.ParentId!=p.Folders.Single().Id || !l.Leds.Any() || l.LayerBrush==null)throw new Exception("Seleção");
        foreach(var led in l.Leds){
            int k=Rig.Slot(led.DeviceIdentifier,Enum.Parse<RGB.NET.Core.LedId>(led.LedName));
            if(k<0 || !leds.Add(k))throw new Exception("Posição "+k);
        }
        names.Add(new{l.Name,l.Leds,l.LayerBrush,l.GeneralPropertyGroup,l.TransformPropertyGroup});
    }
    return Artemis.Core.CoreJson.Serialize(names);
}
