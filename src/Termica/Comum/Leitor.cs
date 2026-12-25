// Os três programas usam esta fonte local e apenas o grupo de CPU do LHM.
// A interface não pode escolher registradores, offsets, limites ou canais.
using LibreHardwareMonitor.Hardware;
using LibreHardwareMonitor.Hardware.Cpu;
using LibreHardwareMonitor.PawnIo;
using System.Security.AccessControl;
namespace Lumen.Thermal;

internal interface ITemperature : IDisposable
{
    Host Identity {get;}
    string Label {get;}
    int Trip {get;}
    float? Read();
    IProbe Dedicated();
}
internal interface IProbe : IDisposable {float? Read();}

internal sealed class SensorSet : ITemperature
{
    readonly Computer computer = new(){IsCpuEnabled=true};
    readonly Package[] packages;
    readonly float?[] values;
    readonly IntelMsr? dtsBackup;
    public Host Identity {get;}
    public string Label {get;}
    public int Trip {get;}
    internal SensorSet()
    {
        Identity=Host.Detect();
        int expected=Host.Packages();
        try
        {
            computer.Open();
            var objects=computer.Hardware.Where(h=>h.HardwareType==HardwareType.Cpu).ToArray();
            if(objects.Length!=expected||objects.Any(c=>c is not GenericCpu)||
               objects.Select(c=>c.Identifier.ToString()).Distinct().Count()!=expected)
                throw new InvalidDataException("A contagem dos processadores e dos sensores divergiu.");
            packages=objects.Cast<GenericCpu>().Select(h=>new Package(h,Identity.VendorId,expected)).ToArray();
            if(packages.Select(p=>p.Plan.Kind).Distinct().Count()!=1)throw new InvalidDataException("Sensores incompatíveis entre soquetes.");
            var affinity=packages.SelectMany(p=>p.Affinity).ToArray();
            if(affinity.Distinct().Count()!=affinity.Length||
               packages[0].Plan.Kind is Channel.IntelCores or Channel.AmdCores && affinity.Length!=Host.CoreCount())
                throw new InvalidDataException("Nem todos os núcleos estão disponíveis.");
            values=new float?[packages.Length];
            Label=packages[0].Plan.Label;
            Trip=packages.Min(p=>p.Plan.Trip);
            if(packages.Any(p=>p.RawDts))dtsBackup=new IntelMsr();
        }
        catch{computer.Close();throw;}
    }
    public float? Read()
    {
        if(packages.Length==1)return packages[0].Read(dtsBackup);
        for(int i=0;i<packages.Length;i++)values[i]=packages[i].Read(dtsBackup);
        return Plan.Hottest(values);
    }
    public IProbe Dedicated()=>new Fast(packages);
    public void Dispose()
    {
        try{dtsBackup?.Close();}
        finally{computer.Close();}
    }

    internal sealed class Package
    {
        readonly GenericCpu cpu;
        readonly ISensor[] sensors;
        readonly float?[] current;
        internal readonly Plan Plan;
        internal readonly GroupAffinity[] Affinity;
        readonly bool rawDts;
        internal bool RawDts=>rawDts;
        internal int Index=>cpu.Index;
        internal int DieOffset {get;private set;}
        internal Package(GenericCpu component,string maker,int count)
        {
            cpu=component;
            var topology=cpu.CpuId;
            if(topology.Length==0||topology.Any(group=>group.Length==0))throw new InvalidDataException();
            var id=topology[0][0];
            if(topology.SelectMany(t=>t).Any(t=>t.Vendor!=id.Vendor||t.Family!=id.Family))
                throw new InvalidDataException("Topologia de CPU inconsistente.");
            // Descoberta única. Desativar a coleta de históricos internos. A janela de
            // segurança usa somente o instante monotônico da própria medição.
            var all=cpu.Sensors;
            foreach(var s in all)s.ValuesTimeWindow=TimeSpan.Zero;
            var thermal=all.Where(s=>s.SensorType==SensorType.Temperature).ToArray();
            if(thermal.Length==0)
            {
                cpu.Update();
                thermal=cpu.Sensors.Where(s=>s.SensorType==SensorType.Temperature).ToArray();
                foreach(var s in thermal)s.ValuesTimeWindow=TimeSpan.Zero;
            }
            static float? Parameter(ISensor s,string key)=>s.Parameters.SingleOrDefault(p=>p.Name==key)?.Value;
            var signals=thermal.Select(s=>new Signal(s.Index,s.Name,s.SensorType,
                Parameter(s,"TSlope [°C]")==1?Parameter(s,"TjMax [°C]"):null,Parameter(s,"Offset [°C]")));
            uint features=id.Data.GetLength(0)>6?id.Data[6,0]:0;
            bool dts=id.Vendor==Vendor.Intel?(features&1)!=0:id.ExtData.GetLength(0)>7&&(id.ExtData[7,3]&1)!=0;
            Affinity=topology.Select(c=>c[0].Affinity).ToArray();
            if(Affinity.Any(a=>a==GroupAffinity.Undefined||a.Mask==0)||
                Affinity.Distinct().Count()!=Affinity.Length)throw new InvalidDataException("Afinidade da CPU indisponível.");
            bool pkg=(features&0x40)!=0;
            rawDts=thermal.Length==0&&id.Vendor==Vendor.Intel&&maker==Host.Intel&&(dts||pkg);
            if(rawDts)
            {
                var reference=new IntelMsr();
                try
                {
                    Plan=Plan.IntelDts(maker,id.Vendor,id.Family,count,topology.Length,dts,pkg,
                        i=>Target(reference,Affinity[i]));
                }
                finally{reference.Close();}
                sensors=[];
            }
            else
            {
                Plan=Plan.Select(maker,id.Vendor,id.Family,count,topology.Length,dts,pkg,signals);
                sensors=Plan.Selected.Select(signal=>thermal.Single(s=>s.Index==signal.Index)).ToArray();
            }
            current=new float?[Plan.Selected.Length];
        }
        static uint Target(IntelMsr module,GroupAffinity affinity)
        {
            if(!module.ReadMsr(0x1A2u,out uint target,out uint _,affinity))
                throw new InvalidDataException("TjMax não confirmado pelo processador.");
            return target;
        }
        internal void CheckDts(IntelMsr module)
        {
            if(Plan.Kind is not (Channel.IntelPackage or Channel.IntelCores))return;
            // O catálogo do LHM conhece os limites de processadores Intel antigos
            // sem MSR de alvo. Em processadores com DTS de pacote o alvo é obrigatório.
            for(int i=0;i<Plan.Selected.Length;i++)
            {
                var signal=Plan.Selected[i];
                if(!rawDts&&Plan.Kind==Channel.IntelCores&&cpu.CpuId[0][0].Family==6&&
                   cpu.CpuId[0][0].Model is 0x0F or 0x17 or 0x1C)continue;
                if(Plan.IntelTarget(Target(module,Affinity[i]))!=signal.Tj)
                    throw new InvalidDataException("O TjMax não coincide com o limite do processador.");
            }
        }
        float? ReadDtsReference(IntelMsr reference)
        {
            // Apenas descoberta, comparação e contingência. Reconfirmar o alvo
            // por um canal separado do leitor residente, sem sondar outros sensores.
            CheckDts(reference);
            for(int i=0;i<current.Length;i++)
            {
                bool ok=reference.ReadMsr(Plan.Kind==Channel.IntelPackage?0x1B1u:0x19Cu,
                    out uint word,out uint _,Affinity[i]);
                current[i]=ok?Plan.IntelValue(word,Plan.Selected[i].Tj!.Value):null;
            }
            return Plan.Hottest(current);
        }
        internal float? Read(IntelMsr? reference)
        {
            if(rawDts)return ReadDtsReference(reference!);
            foreach(var t in sensors){t.ResetMin();t.ResetMax();}
            cpu.Update();
            for(int i=0;i<sensors.Length;i++)
            {
                var s=sensors[i];
                current[i]=Plan.Fresh(s.Value,s.Min,s.Max);
            }
            if(Plan.Kind==Channel.ZenDie)
            {
                // A diferença entre o controle e o die é publicada pelo próprio LHM.
                // Só usar o offset quando as duas leituras do mesmo ciclo o confirmarem.
                float? value=Die(current[0],current[1],DieOffset,out int offset);
                if(Plan.Valid(value))DieOffset=offset;
                return value;
            }
            return sensors.Length==1?current[0]:Plan.Hottest(current);
        }
        internal static float? Die(float? die,float? ctl,int prior,out int offset)
        {
            offset=0;
            if(die.HasValue&&!Plan.Valid(die)||ctl.HasValue&&!Plan.Valid(ctl))return float.NaN;
            if(!die.HasValue||!ctl.HasValue)return die>=55?float.NaN:null;
            float diff=ctl.Value-die.Value;
            int corrected=(int)MathF.Round(diff);
            if(corrected is not (10 or 20 or 27)||MathF.Abs(diff-corrected)>.01f||
               prior!=0&&corrected!=prior)return float.NaN;
            offset=corrected;
            return die;
        }
    }

    sealed class Fast : IProbe
    {
        readonly Package[] packages;
        readonly float?[] readings;
        readonly Mutex? pci;
        readonly AmdFamily17? zen;
        readonly AmdFamily0F? amd;
        readonly IntelMsr? intel;
        internal Fast(Package[] units)
        {
            packages=units;
            readings=new float?[units.Sum(p=>p.Plan.Kind==Channel.ZenDie?1:p.Plan.Selected.Length)];
            switch(units[0].Plan.Kind)
            {
                case Channel.IntelPackage:case Channel.IntelCores:
                    intel=new IntelMsr();
                    try{foreach(var cpu in packages)cpu.CheckDts(intel);}
                    catch{intel.Close();throw;}
                    break;
                case Channel.Zen:case Channel.ZenDie:case Channel.AmdCores:
                    pci=MutexAcl.OpenExisting(@"Global\Access_PCI",MutexRights.Synchronize|MutexRights.Modify);
                    try
                    {
                        if(units[0].Plan.Kind==Channel.AmdCores)amd=new AmdFamily0F();
                        else zen=new AmdFamily17();
                    }
                    catch{pci.Dispose();throw;}
                    break;
                default:throw new InvalidDataException();
            }
        }
        public float? Read()
        {
            if(pci==null)return ReadLocked();
            try{if(!pci.WaitOne(10))return null;}
            catch(AbandonedMutexException){pci.ReleaseMutex();return null;}
            try{return ReadLocked();}
            finally{pci.ReleaseMutex();}
        }
        float? ReadLocked()
        {
            // Mesmas leituras térmicas da versão 0.9.6 da biblioteca. O caminho
            // dedicado não percorre cargas, relógios ou dispositivos auxiliares.
            int pos=0;
            foreach(var cpu in packages)
            {
                var p=cpu.Plan;
                if(zen!=null)
                {
                    if(p.Kind==Channel.ZenDie&&cpu.DieOffset==0)return null;
                    float ctl=Plan.ZenValue(zen.ReadSmn(0x00059800));
                    if(!Plan.Valid(ctl))return float.NaN;
                    return ctl-cpu.DieOffset;
                }
                for(int i=0;i<p.Selected.Length;i++)
                {
                    Signal sensor=p.Selected[i];
                    if(intel!=null)
                    {
                        // IA32_PACKAGE_THERM_STATUS ou IA32_THERM_STATUS. Não
                        // interpretar um DTS sem a confirmação de leitura válida.
                        bool ok=intel.ReadMsr(p.Kind==Channel.IntelPackage?0x1B1u:0x19Cu,
                            out uint word,out uint _,cpu.Affinity[i]);
                        readings[pos++]=ok?Plan.IntelValue(word,sensor.Tj!.Value):null;
                    }
                    else
                    {
                        uint raw=amd!.GetThermtrip(cpu.Index,(uint)i);
                        readings[pos++]=raw is 0 or uint.MaxValue?float.NaN:((raw>>16)&255)+sensor.Offset;
                    }
                }
            }
            return Plan.Hottest(readings);
        }
        public void Dispose()
        {
            try{intel?.Close();zen?.Close();amd?.Close();}
            finally{pci?.Dispose();}
        }
    }
}
