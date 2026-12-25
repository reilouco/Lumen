using System.IO.Compression;
using Artemis.Storage.Entities.Profile;
[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")]
using var root=ZipFile.OpenRead(args[0]);
int profiles=0, layers=0, icons=0;
foreach(var e in root.Entries.Where(x=>x.FullName.StartsWith("Artemis/",StringComparison.Ordinal))) {
    using var blob = new MemoryStream();
    using(var src=e.Open())src.CopyTo(blob);
    blob.Position=0;
    using var z=new ZipArchive(blob,ZipArchiveMode.Read);
    T Entity<T>(string name){
        using var r=z.GetEntry(name)!.Open();
        return System.Text.Json.JsonSerializer.Deserialize<T>(r,Artemis.Core.CoreJson.GetJsonSerializerOptions())!;
    }
    var c=Entity<ProfileConfigurationEntity>("configuration.json");
    var p=Entity<ProfileEntity>("profile.json");
    if (c.ProfileId!=p.Id || String.IsNullOrEmpty(c.Name))throw new Exception("Identidade");
    profiles++;layers+=p.Layers.Count;
    if(z.GetEntry("icon.png")!=null)icons++;
}
if(profiles==0) throw new Exception("Sem perfis");
Console.WriteLine($"Artemis.Core + Artemis.Storage | {profiles} perfis, {layers} camadas, {icons} ícones");
