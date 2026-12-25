using Artemis.Plugins.Devices.LumenK580;
using RGB.NET.Core;
using System.IO.MemoryMappedFiles;
using System.Xml.Linq;
using System.Diagnostics;
[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")]
void Require(bool ok,string msg){if(!ok)throw new InvalidDataException(msg);}
using var keyboard=new Vata();
var device=(IRGBDevice)keyboard;
Require(device.DeviceInfo.DeviceType==RGBDeviceType.Keyboard && device.Count()==104,"keyboard");
var file=Path.GetFullPath(args[0]);
var layout=XDocument.Load(file).Descendants("Led").Select(i=>Enum.Parse<LedId>((string)i.Attribute("Id")!)).ToArray();
Require(layout.SequenceEqual(Ansi.Keys.Select(k=>k.Id))&&layout.Distinct().Count()==104,"xml");
if(args.Contains("--layout")){
 var asm=typeof(Artemis.Core.ArtemisLayout).Assembly;
 try {
 var ext=asm.GetTypes().Where(t=>t.IsAbstract&&t.IsSealed).SelectMany(t=>t.GetMethods()).First(m=>m.Name=="GetDeviceIdentifier");
 Console.WriteLine("Identifier="+ext.Invoke(null,new object[]{device}));
 } catch(Exception e) {Console.WriteLine(e.Message.Split("\n")[0]);}
 var art=new Artemis.Core.ArtemisLayout(file);
 Require(art.IsValid && art.Leds.Count==104,"layout");
 art.ApplyToDevice(device,true,true);
 Console.WriteLine("Artemis OK");
}
using var surface=new RGBSurface();
surface.Attach(device);
using var fileMap=MemoryMappedFile.OpenExisting(@"Local\Lumen.K580.v1."+Environment.ProcessId,MemoryMappedFileRights.Read);
using var map=fileMap.CreateViewAccessor(0,352,MemoryMappedFileAccess.Read);
Require(map.ReadUInt32(0)==0x31564b4c && map.ReadInt32(12)==104,"header");
void Fill(int part){
 for(int i=0;i<104;i++) device[layout[i]]!.Color=new Color(i+part,200-i,50+part);
 device.Update(true);
}
void Check(int part){
 Require(map.ReadInt64(16)>0 && map.ReadInt32(8)%2==0,"stamp");
 for(int i=0;i<104;i++)Require(map.ReadByte(32+3*i)==i+part&&map.ReadByte(33+3*i)==200-i&&map.ReadByte(34+3*i)==50+part,$"rgb {i} {map.ReadByte(32+3*i)}");
}
Fill(1);Check(1);Fill(3);Check(3);
Console.WriteLine("104 teclas, RGB.NET, 312 canais e dois quadros OK");
if(args.Contains("--stream")){
 Console.WriteLine($"pid={Environment.ProcessId}");Console.Out.Flush();
 var sw=Stopwatch.StartNew();
 while(sw.ElapsedMilliseconds<2500){Fill(3);Thread.Sleep(16);}
}
