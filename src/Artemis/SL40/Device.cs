using System.IO.MemoryMappedFiles;
using Artemis.Core;
using Artemis.Core.DeviceProviders;
using Artemis.Core.Services;
using RGB.NET.Core;
using Point = RGB.NET.Core.Point;
using Size = RGB.NET.Core.Size;

[assembly: System.Runtime.Versioning.SupportedOSPlatform("windows")]

namespace Artemis.Plugins.Devices.SL40;

[PluginFeature(Name = "SL Wireless LCD 120 · 40 LEDs", AlwaysEnabled = true)]
public sealed class SL40DeviceProvider(IDeviceService devices, IRenderService renderer, IProfileService profiles) : DeviceProvider
{
    private Source? _source;
    private Lights? _lights;
    private MixLink? _mix;
    public override IRGBDeviceProvider RgbDeviceProvider => _source ??= new Source();
    public override ArtemisLayout LoadLayout(ArtemisDevice device) =>
        new(Path.Combine(Plugin.Directory.FullName, "SL40.xml"));

    public override void Enable()
    {
        devices.AddDeviceProvider(this);
        _mix=new MixLink(devices,profiles);
        MixLink.Current=_mix;
        renderer.FrameRendering += _mix.Render;
        _lights = new Lights();
        renderer.FrameRendering += _lights.Render;
    }
    public override void Disable()
    {
        if(_mix!=null){
            renderer.FrameRendering -= _mix.Render;
            if(MixLink.Current==_mix)MixLink.Current=null;
            _mix.Dispose();
            _mix=null;
        }
        if (_lights != null)
        {
            renderer.FrameRendering -= _lights.Render;
            _lights.Dispose();
            _lights = null;
        }
        if (_source == null) return;
        try { devices.RemoveDeviceProvider(this); }
        finally { _source.Dispose(); _source = null; }
    }
}

public sealed class Source : AbstractRGBDeviceProvider
{
    protected override void InitializeSDK() { }
    protected override IEnumerable<IRGBDevice> LoadDevices()
    {
        yield return new FanDevice();
    }
}

public sealed class FanInfo : IRGBDeviceInfo
{
    public RGBDeviceType DeviceType => RGBDeviceType.Fan;
    public string DeviceName => "SL Wireless LCD 120";
    public string Manufacturer => "Lian Li";
    public string Model => "12SLLCD1W1B";
    public object? LayoutMetadata { get; set; }
}

public sealed class FanDevice : AbstractRGBDevice<FanInfo>, IFan
{
    public FanDevice() : base(new FanInfo(), new LocalFrames())
    {
        Size = new Size(120,120);
        RequiresFlush = true;
        for (int i=0; i<40; i++)
        {
            int bank = i / 20, p=i%20;
            bool inside = p<12;
            float x=10 + (p%12)*100f/(inside ? 11 : 7);
            float y=60 + (bank == 0 ? -1 : 1)*(inside ? 38 : 50);
            float w=inside ? 7 : 10;
            AddLed(LedId.Fan1 + i, new Point(x - w/2, y - 3), new Size(w,6), i);
        }
    }
}

// One-way shared memory, local Windows session only. No listener, hardware, or commands.
internal sealed class LocalFrames : AbstractReferenceCounting, IUpdateQueue
{
    private readonly MemoryMappedFile _map;
    private readonly MemoryMappedViewAccessor _data;
    private readonly byte[] _frame = new byte[120];
    private readonly object _lock = new();
    private uint _seq;
    private bool _disposed;
    public bool RequiresFlush => true;
    public LocalFrames()
    {
        _map = MemoryMappedFile.CreateNew(@"Local\SLStudio.RGB40.v1." + Environment.ProcessId,160,
                                          MemoryMappedFileAccess.ReadWrite);
        _data = _map.CreateViewAccessor(0,160);
        _data.Write(0, 0x314C5341U); // ASL1
        _data.Write(4, Environment.ProcessId);
        _data.Write(12, 40);
    }
    public void SetData(ReadOnlySpan<(object,Color)> values)
    {
        lock (_lock)
        {
            if (_disposed) return;
            foreach (var (key,c) in values)
            {
                int i = key switch { int j=>j, LedId id=>id - LedId.Fan1, _=>-1 };
                if ((uint)i >= 40) continue;
                _frame[i*3]=RGBColor.GetR(c);
                _frame[i*3+1]=RGBColor.GetG(c);
                _frame[i*3+2]=RGBColor.GetB(c);
            }
            _data.Write(8, ++_seq);
            Thread.MemoryBarrier();
            _data.Write(16,Environment.TickCount64);
            _data.Write(24,values.Length);
            _data.WriteArray(32,_frame,0,_frame.Length);
            Thread.MemoryBarrier();
            _data.Write(8, ++_seq);
        }
    }
    public void Reset() { lock (_lock) { if (!_disposed) { Array.Clear(_frame); _data.Write(16,0L); } } }
    public void Dispose()
    {
        lock (_lock)
        {
            if (_disposed) return;
            _disposed=true;
            _data.Write(0,0);
            _data.Dispose();
            _map.Dispose();
        }
    }
}
