// O tipo vem do CPUID e do objeto da CPU. O nome comercial serve apenas para exibição.
using LibreHardwareMonitor.Hardware;
using LibreHardwareMonitor.Hardware.Cpu;
using Microsoft.Win32;
using System.Runtime.Intrinsics.X86;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
namespace Lumen.Thermal;

internal readonly record struct Host(string VendorId,string Name)
{
    internal const string Amd="AuthenticAMD",Intel="GenuineIntel";
    internal bool Valid=>VendorId is Amd or Intel && Name is {Length:>0 and <=128} &&
        Name==Name.Trim() && !Name.Any(char.IsControl);
    internal static Host Detect()
    {
        if(!X86Base.IsSupported||!OperatingSystem.IsWindows())throw new PlatformNotSupportedException();
        var (_,b,c,d)=X86Base.CpuId(0,0);
        string maker=Encoding.ASCII.GetString(MemoryMarshal.AsBytes<int>([b,d,c]));
        using var id=Registry.LocalMachine.OpenSubKey(@"HARDWARE\DESCRIPTION\System\CentralProcessor\0");
        var host=new Host(maker,(id?.GetValue("ProcessorNameString") as string)?.Trim()??"");
        if(!host.Valid||id?.GetValue("VendorIdentifier") as string!=maker)
            throw new InvalidDataException("A identificação AMD ou Intel da CPU não foi confirmada.");
        return host;
    }
    // Ao contrário da contagem de threads, esta consulta informa os soquetes físicos.
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool GetLogicalProcessorInformationEx(int relationship,byte[]? buffer,ref uint length);
    internal static int Packages()=>Count(3);
    internal static int CoreCount()=>Count(0);
    static int Count(int relationship)
    {
        uint length=0;
        if(GetLogicalProcessorInformationEx(relationship,null,ref length)||Marshal.GetLastWin32Error()!=122||
            length is <8 or >1048576)throw new IOException("Topologia da CPU indisponível.");
        var bytes=new byte[length];
        if(!GetLogicalProcessorInformationEx(relationship,bytes,ref length)||length>bytes.Length)throw new IOException();
        int count=0;
        for(int p=0;p<length;count++)
        {
            if(p+8>length||BitConverter.ToInt32(bytes,p)!=relationship)throw new InvalidDataException();
            int size=BitConverter.ToInt32(bytes,p+4);
            if(size<8||size>length-p)throw new InvalidDataException();
            p+=size;
        }
        if(count==0)throw new InvalidDataException();
        return count;
    }
}
internal enum Channel {Zen,ZenDie,AmdCores,IntelPackage,IntelCores}
internal readonly record struct Signal(int Index,string Name,SensorType Type,float? Tj=null,float? Offset=null);
internal sealed record Plan(Channel Kind, Signal[] Selected,int Trip)
{
    internal string Label=>Kind switch {
        Channel.Zen=>"Core (Tctl/Tdie)", Channel.ZenDie=>"Core (Tdie)",
        Channel.AmdCores=>"AMD Core Max",Channel.IntelPackage=>"CPU Package",
        Channel.IntelCores=>"Intel Core Max", _=>throw new InvalidDataException()};
    internal static bool Allowed(string vendor,string label)=>vendor switch{
        Host.Amd=>label is "Core (Tctl/Tdie)" or "Core (Tdie)" or "AMD Core Max",
        Host.Intel=>label is "CPU Package" or "Intel Core Max",
        _=>false};
    internal static bool Valid(float? value)=>value is >=5 and <=115;
    static bool CoreName(string text,bool intel)
    {
        if(intel&&text=="CPU Core")return true;
        int split=text.LastIndexOf('#');
        if(split<1 || !int.TryParse(text.AsSpan(split+1),NumberStyles.None,CultureInfo.InvariantCulture,out var id)||id<1)
            return false;
        return intel?text[..split] is "CPU Core " or "P-Core " or "E-Core " or "Core ":text[..split]=="Core ";
    }
    static InvalidDataException Unsupported()=>new("A CPU não expôs uma leitura de temperatura completa e verificável. Confira o PawnIO e as permissões.");
    internal static Plan Select(string maker,Vendor vendor,uint family,int packages,int cores,
                                bool dts,bool pkg,IEnumerable<Signal> offered)
    {
        if(packages<1||cores<1)throw Unsupported();
        var values=offered.Where(x=>x.Type==SensorType.Temperature).OrderBy(x=>x.Index).ToArray();
        if(values.Any(x=>x.Index<0)||values.Select(s=>s.Index).Distinct().Count()!=values.Length)throw Unsupported();
        Signal[] Named(string name)=>values.Where(x=>x.Name==name).ToArray();
        Signal[] AllCores(bool intel)
        {
            var set=values.Where(x=>CoreName(x.Name,intel)).ToArray();
            if(set.Length!=cores||set.Select(s=>s.Name).Distinct().Count()!=cores)throw Unsupported();
            return set;
        }
        if(maker==Host.Amd && vendor==Vendor.AMD)
        {
            // Leitura SMN da biblioteca não dispõe de índice de soquete.
            // Uma identidade Zen sem escopo físico distinto não pode representar dois soquetes.
            if(family is 0x17 or 0x19 or 0x1a && packages==1)
            {
                var joint=Named("Core (Tctl/Tdie)");
                var die=Named("Core (Tdie)");
                var ctl=Named("Core (Tctl)");
                if(joint.Length==1&&ctl.Length==0&&die.Length==0)return new(Channel.Zen,joint,80);
                if(joint.Length==0&&die.Length==1&&ctl.Length==1)return new(Channel.ZenDie,[die[0],ctl[0]],80);
            }
            if(family==0x0f && dts)
            {
                var coresOld=AllCores(false);
                if(coresOld.Any(x=>x.Offset is not (-49f or -28f)))throw Unsupported();
                return new(Channel.AmdCores,coresOld,80);
            }
        }
        if(maker==Host.Intel && vendor==Vendor.Intel)
        {
            // O pacote é o canal térmico global. Sem DTS de pacote, exigir todos os
            // núcleos físicos, inclusive P e E. Nunca aceitar média ou distância ao TjMax.
            var packagesFound=Named("CPU Package");
            if(packagesFound.Length>1||(!pkg&&packagesFound.Length!=0))throw Unsupported();
            bool package=packagesFound.Length==1;
            if(!package&&!dts)throw Unsupported();
            var sensors=package?packagesFound:AllCores(true);
            if(sensors.Any(s=>s.Tj is not (>=60 and <=125)))throw Unsupported();
            // Uma CPU de limite inferior pode adiantar o máximo, jamais adiá-lo.
            int trip=Math.Min(80,(int)sensors.Min(s=>s.Tj!.Value)-5);
            return new(package?Channel.IntelPackage:Channel.IntelCores,sensors,trip);
        }
        throw Unsupported();
    }
    internal static float IntelValue(uint sample,float target)
    {
        if(sample==uint.MaxValue||target is not (>=60 and <=125)||(sample&0x80000000u)==0)return float.NaN;
        return target-((sample>>16)&0x7fu);
    }
    // CPUs Intel com DTS que ainda não têm nome de microarquitetura no catálogo.
    // A identificação do canal e a escala provêm do hardware, nunca de um padrão de 100 °C.
    internal static int IntelTarget(uint word)
    {
        int tj=(int)((word>>16)&255);
        if(word==uint.MaxValue||tj is <60 or >125)throw Unsupported();
        return tj;
    }
    internal static Plan IntelDts(string maker,Vendor vendor,uint family,int packages,int cores,
                                  bool dts,bool pkg,Func<int,uint> target)
    {
        if(maker!=Host.Intel||vendor!=Vendor.Intel||!dts&&!pkg||cores<1||packages<1)throw Unsupported();
        var known=new Signal[pkg?1:cores];
        for(int i=0;i<known.Length;i++)
        {
            int tj=IntelTarget(target(i));
            known[i]=new(i,pkg?"CPU Package":FormattableString.Invariant($"CPU Core #{i+1}"),SensorType.Temperature,tj);
        }
        return Select(maker,vendor,family,packages,cores,dts,pkg,known);
    }
    internal static float ZenValue(uint word)
    {
        if(word is 0 or uint.MaxValue)return float.NaN;
        float c=(word>>21)/8f;
        return (word&0x80000u)==0?c:c-49f;
    }
    internal static float? Fresh(float? value,float? min,float? max)
    {
        if(value==null)return null;
        if(!Valid(value))return float.NaN;
        if(!min.HasValue||!max.HasValue)return null;
        return min==value && max==value?value:float.NaN;
    }
    internal static float? Hottest(ReadOnlySpan<float?> values)
    {
        float max=0;
        bool lost=values.IsEmpty;
        foreach(float? v in values)
        {
            if(!v.HasValue){lost=true;continue;}
            if(!Valid(v))return float.NaN;
            max=Math.Max(max,v.Value);
        }
        // Um conjunto parcial nunca vale como uma amostra fria. Também não se
        // ignora uma leitura alta de outro núcleo durante uma falha parcial.
        if(lost)return max>=55?float.NaN:null;
        return max;
    }
}
