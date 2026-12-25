using Artemis.Plugins.Devices.SL40;
using System.IO.Compression;
using SkiaSharp;
using System.Text.Json;
using System.Buffers.Binary;
using System.Diagnostics;
using Cfg=Artemis.Storage.Entities.Profile.ProfileConfigurationEntity;
using P=Artemis.Storage.Entities.Profile.ProfileEntity;
internal static class ProvaTracks {
   static JsonSerializerOptions Opt=Artemis.Core.CoreJson.GetJsonSerializerOptions();
   static string TestPack(Stream stream) {
      using var archive=new ZipArchive(stream,ZipArchiveMode.Read,true);
      T Item<T>(string file){
         using var s=archive.GetEntry(file)!.Open();
         return JsonSerializer.Deserialize<T>(s,Opt)!;
      }
      var c=Item<Cfg>("configuration.json");var p=Item<P>("profile.json");
      if(c.ProfileId!=p.Id || c.Name!=p.Name || !c.IsSuspended || p.Folders.Single().ParentId!=p.Id)
          throw new InvalidDataException(c.Name);
      HashSet<int> leds=[]; var names=new List<object>();
      foreach(var l in p.Layers){
         if(l.ParentId!=p.Folders.Single().Id || !l.Leds.Any() || l.LayerBrush==null)
             throw new Exception("Seleção");
         foreach(var led in l.Leds) {
            int k=Rig.Slot(led.DeviceIdentifier,Enum.Parse<RGB.NET.Core.LedId>(led.LedName));
            if(k<0 || !leds.Add(k))throw new Exception("Posição "+k);
         }
         names.Add(new{l.Name,l.Leds,l.LayerBrush,l.GeneralPropertyGroup,l.TransformPropertyGroup});
      }
      return Artemis.Core.CoreJson.Serialize(names);
   }
   static SKColor Tone(string s)=>Rig.Tint(Convert.ToInt32(s.Substring(3),16));
   public static void Validate(string folder){
       int profiles=0,frames=0;
       var q=new Meter();
       foreach(var name in Directory.GetFiles(folder,"*.bin")){
          var data=File.ReadAllBytes(name);
          var p=Preset.Decode(data,17,1003)??throw new InvalidDataException(name);
          using var direct=p.Pack();
          using var zip=File.OpenRead(Path.ChangeExtension(name,"zip"));
          var doc=TestPack(direct);
          if(doc!=TestPack(zip))throw new Exception(p.Title+" incongruente");
          profiles++;
          if(p.Effect<Track.First||p.Mode!=2)continue;
          if(!doc.Contains(typeof(TrackBrush).FullName!))throw new Exception("Pincel");
          var file=Path.ChangeExtension(name,"rgb");
          using var rgb=new BinaryReader(File.OpenRead(file));
          var track=Track.At(p.Effect);
          var col=p.Colors.Select(Tone).ToArray();
          while(rgb.BaseStream.Position<rgb.BaseStream.Length){
             int frame=rgb.ReadInt32(),ori=rgb.ReadInt32();
             for(int k=0;k<84;k++){
                var pixel=track.Pixel(frame,Track.Slot(k,ori),col[0],col[1],col[2],p.Gain);
                if(data[243+4*k]==0)pixel=SKColors.Black;
                if(pixel.Red!=rgb.ReadByte()||pixel.Green!=rgb.ReadByte()||pixel.Blue!=rgb.ReadByte())
                   throw new Exception($"{name} · {k} · {frame} · {ori}");
             }
             frames++;
          }
          byte[] msg=File.ReadAllBytes(Path.ChangeExtension(name,"mix"));
          msg.CopyTo(q.Block,0);
          if(!q.Load(1100)||q.Read(76)!=p.Effect)throw new Exception("Id incorreto");
          BinaryPrimitives.WriteInt32LittleEndian(data.AsSpan(36),Track.Last+1);
          if(Preset.Decode(data,17,1003)!=null)throw new Exception("Limite");
       }
       if(profiles<32||frames<1500)throw new Exception("Cobertura insuficiente");
       Console.WriteLine($"{profiles} pares de perfis ZIP e transferência decodificados no Artemis.Core. {frames} quadros. {frames*84} pontos conferidos.");
   }
}
