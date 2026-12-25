using System.IO.MemoryMappedFiles;
using Artemis.Core;
using Artemis.Core.DeviceProviders;
using Artemis.Core.Services;
using RGB.NET.Core;
using Point = RGB.NET.Core.Point;
using Size = RGB.NET.Core.Size;
[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")]
namespace Artemis.Plugins.Devices.LumenK580;

[PluginFeature(Name = "Redragon K580PRO VATA · USB", AlwaysEnabled = true)]
public sealed class KeyboardProvider(IDeviceService devices) : DeviceProvider
{
    private Source? _source;
    public override IRGBDeviceProvider RgbDeviceProvider => _source ??= new Source();
    public override ArtemisLayout LoadLayout(ArtemisDevice device) =>
        new(Path.Combine(Plugin.Directory.FullName, "K580.xml"));
    public override void Enable() => devices.AddDeviceProvider(this);
    public override void Disable()
    {
        if (_source == null) return;
        try { devices.RemoveDeviceProvider(this); }
        finally { _source.Dispose(); _source = null; }
    }
}
public sealed class Source : AbstractRGBDeviceProvider
{
    protected override void InitializeSDK() { }
    protected override IEnumerable<IRGBDevice> LoadDevices() { yield return new Vata(); }
}
public sealed class VataInfo : IKeyboardDeviceInfo
{
    public RGBDeviceType DeviceType => RGBDeviceType.Keyboard;
    public string DeviceName => "K580PRO VATA";
    public string Manufacturer => "Redragon";
    public string Model => "K580RGB-PRO";
    public RGB.NET.Core.KeyboardLayoutType Layout => RGB.NET.Core.KeyboardLayoutType.ANSI;
    public object? LayoutMetadata { get; set; }
}
public sealed class Vata : AbstractRGBDevice<VataInfo>, IKeyboard
{
    IKeyboardDeviceInfo IKeyboard.DeviceInfo => DeviceInfo;
    public Vata() : base(new VataInfo(), new Feed())
    {
        Size = new Size(450,125);
        RequiresFlush = true;
        int n=0;
        foreach(var k in Ansi.Keys) AddLed(k.Id,new Point(k.X,k.Y),new Size(k.W,k.H),n++);
    }
}
// Unidirecional. Sem USB, captura de teclas, comandos, rede ou gravação em disco.
// Uma sequência ímpar impede que o leitor use uma combinação de quadros diferentes.
internal sealed class Feed : AbstractReferenceCounting,IUpdateQueue
{
    static readonly Dictionary<LedId,int> Ids=Ansi.Keys.Select((k,i)=>(k.Id,i)).ToDictionary(v=>v.Id,v=>v.i);
    readonly MemoryMappedFile _file;
    readonly MemoryMappedViewAccessor _data;
    readonly byte[] _frame = new byte[312];
    readonly object _lock = new();
    uint _seq;
    bool _disposed;
    public bool RequiresFlush => true;
    public Feed()
    {
        _file=MemoryMappedFile.CreateNew(@"Local\Lumen.K580.v1."+Environment.ProcessId,352,MemoryMappedFileAccess.ReadWrite);
        _data=_file.CreateViewAccessor(0,352);
        _data.Write(0,0x31564b4cU);  // LKV1
        _data.Write(4,Environment.ProcessId);
        _data.Write(12,104);
    }
    public void SetData(ReadOnlySpan<(object,Color)> values)
    {
        lock (_lock)
        {
            if (_disposed) return;
            foreach (var (key,c) in values)
            {
                int i=key switch { int j=>j, LedId id=>Ids.GetValueOrDefault(id,-1), _=>-1 };
                if((uint)i>=104) continue;
                _frame[i*3]=RGBColor.GetR(c);
                _frame[i*3+1]=RGBColor.GetG(c);
                _frame[i*3+2]=RGBColor.GetB(c);
            }
            _data.Write(8,++_seq);
            Thread.MemoryBarrier();
            _data.Write(16,Environment.TickCount64);
            _data.Write(24,Math.Min(104,values.Length));
            _data.WriteArray(32,_frame,0,_frame.Length);
            Thread.MemoryBarrier();
            _data.Write(8,++_seq);
        }
    }
    public void Reset()
    {
        lock (_lock)
        {
            if (_disposed) return;
            _data.Write(8,++_seq);
            Thread.MemoryBarrier();
            Array.Clear(_frame);
            _data.Write(16,0L);
            Thread.MemoryBarrier();
            _data.Write(8,++_seq);
        }
    }
    public void Dispose()
    {
        lock (_lock)
        {
            if (_disposed) return;
            _disposed=true;
            _data.Write(0,0);
            _data.Dispose();
            _file.Dispose();
        }
    }
}
