using System.Buffers.Binary;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Artemis.Core;
using Artemis.Core.Services;
using Avalonia.Threading;

namespace Artemis.Plugins.Devices.SL40;

// Este decodificador só aceita um conjunto de LEDs e ajustes limitados. Não abre
// arquivos recebidos, não recebe ZIP, não usa atalhos ou scripts e não substitui perfis.
internal sealed class Preset
{
    internal Guid Id;
    internal string Title="";
    internal int Mode,Effect,Gain,Speed;
    internal readonly string[] Colors=new string[3];
    internal bool Split;
    private readonly Dictionary<int,string> pixels=new();
    private static string Rgb(int rgb)=>"#ff"+(rgb&0xffffff).ToString("x6");
    public static Preset? Decode(byte[] src,int token,long now)
    {
        if(src.Length!=576 || token<=0)return null;
        int Read(int i)=>BinaryPrimitives.ReadInt32LittleEndian(src.AsSpan(i));
        long written=BinaryPrimitives.ReadInt64LittleEndian(src.AsSpan(8));
        if(Read(0)!=0x3150584c || Read(4)!=token || written<1 || written>now+90 || now-written>3800)return null;
        var p=new Preset{Id=new Guid(src.AsSpan(16,16)),Mode=Read(32),Effect=Read(36),Gain=Read(40),Speed=Read(44),Split=Read(48)==1};
        if(p.Id==Guid.Empty || p.Mode is <0 or >2 || p.Effect is <1 or >Track.Last || p.Gain is <0 or >100 ||
            p.Speed is <0 or >400 || Read(48) is <0 or >1 || Read(64) is <1 or >168)return null;
        p.Title=Encoding.UTF8.GetString(src,72,Read(64)).Trim();
        if(p.Title.Length is <1 or >96 || p.Title.Any(c=>char.IsControl(c) || c=='�' || "\\/:*?\"<>|".Contains(c)))return null;
        for(int i=0;i<3;i++)p.Colors[i]=Rgb(Read(52+4*i));
        for(int k=0;k<Rig.Count;k++){
            int i=240+4*k;
            if(src[i+3]==255)p.pixels.Add(k,Rgb((src[i]<<16)|(src[i+1]<<8)|src[i+2]));
            else if(src[i+3]!=0)return null;
        }
        return p.pixels.Count==0?null:p;
    }
    private static void Put(JsonNode group,string field,object value){
        foreach(var prop in group["Properties"]!.AsArray()){
            if(prop!["Identifier"]!.GetValue<string>()==field){
                prop["Value"]=JsonSerializer.Serialize(value);
                return;
            }
        }
        throw new InvalidDataException(field);
    }
    public MemoryStream Pack()
    {
        using var resource=typeof(Preset).Assembly.GetManifestResourceStream("Lumen.Profile")!;
        var b=JsonNode.Parse(resource)!;
        var c=b["config"]!.DeepClone();c["ProfileId"]=Id;c["Name"]=Title;
        if(Mode==1)c["MaterialIcon"]="Equalizer";
        var root=b["root"]!.DeepClone();
        var fid=Guid.NewGuid();root["Id"]=fid;root["ParentId"]=Id;
        var layers=new JsonArray();
        var p=new JsonObject{
            ["Id"]=Id,["Name"]=Title,["IsFreshImport"]=false,["Folders"]=new JsonArray(root),["Layers"]=layers
        };
        bool single=Mode==0||Split;
        foreach(var group in pixels.Keys.GroupBy(k=>single?k:Mode==1?Rig.Lane(k):0)){
            int idx=group.First(),lane=Rig.Lane(idx);
            string name=b["lanes"]![lane]!.GetValue<string>();
            if(single)name+=" · "+(idx+1-Rig.Start[lane]).ToString("00");
            else if(Mode==2)name=Title;
            var l=b["layer"]!.DeepClone();
            l["Name"]=name;l["Id"]=Guid.NewGuid();l["ParentId"]=fid;l["Order"]=layers.Count+1;
            var leds=l["Leds"]!.AsArray();
            foreach(int k in group)leds.Add(b["leds"]![k]!.DeepClone());
            var brush=b["brushes"]![Mode]!.DeepClone();
            if(Mode==2 && Effect>=Track.First)
                brush["BrushType"]=typeof(TrackBrush).FullName;
            l["LayerBrush"]=brush;
            Put(l["GeneralPropertyGroup"]!,"BrushReference",
                new{LayerBrushProviderId=brush["ProviderId"]!.GetValue<string>(),BrushType=brush["BrushType"]!.GetValue<string>().Split('.').Last()});
            var data=brush["PropertyGroup"]!;
            if(Mode==0)Put(data,"Color",pixels[idx]);
            else if(Mode==1){Put(data,"Intensity",Gain);Put(data,"Color",Colors[0]);}
            else {
                Put(data,"Style",Effect);Put(data,"Speed",Speed);Put(data,"Intensity",Gain);
                Put(data,"First",Colors[0]);Put(data,"Second",Colors[1]);Put(data,"Third",Colors[2]);
            }
            layers.Add(l);
        }
        var result=new MemoryStream();
        using(var archive=new ZipArchive(result,ZipArchiveMode.Create,true)){
            void AddEntry(string name,JsonNode obj){
                using var stream=archive.CreateEntry(name,CompressionLevel.Fastest).Open();
                JsonSerializer.Serialize(stream,obj);
            }
            AddEntry("configuration.json",c);
            AddEntry("profile.json",p);
        }
        result.Position=0;
        return result;
    }
}

// Lançado apenas para um pedido explícito do editor. O desenho das luzes
// nunca aguarda a interface do Artemis e a interface não acessa o mapa de memória.
internal sealed class Transfer(IProfileService service)
{
    internal sealed record Result(int Token,int State,Guid Id);
    internal volatile Result? Last;
    internal volatile bool Closed;
    private long next;
    public void Begin(int token,byte[] block,long now)
    {
        if(token==0 || Last?.Token==token || Last?.State==1 || Closed)return;
        var preset=Preset.Decode(block,token,now);
        if(preset==null || now<next){Last=new(token,-2,Guid.Empty);return;}
        next=now+1200;
        Last=new(token,1,preset.Id);
        Dispatcher.UIThread.Post(async ()=>{
            try{
                if(Closed || Environment.TickCount64-now>4500){Last=new(token,-2,Guid.Empty);return;}
                var groups=service.ProfileCategories;
                var cat=groups.FirstOrDefault(c=>c.Name=="Lumen");
                if(groups.Any(c=>c.ProfileConfigurations.Any(x=>x.ProfileId==preset.Id))||
                   cat!=null && cat.ProfileConfigurations.Any(x=>x.Name.Equals(preset.Title,StringComparison.OrdinalIgnoreCase))){
                    Last=new(token,-3,Guid.Empty);return;
                }
                using var zip=preset.Pack();
                cat??=service.CreateProfileCategory("Lumen",true);
                var added=await service.ImportProfile(zip,cat,false,false,null,null);
                Last=new(token,added.IsSuspended && added.ProfileId==preset.Id?2:-4,added.ProfileId);
            }
            catch(Exception){ Last=new(token,-1,Guid.Empty); }
        });
    }
}
