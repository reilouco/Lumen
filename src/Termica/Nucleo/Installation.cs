// Somente as ações de migração do Studio, abertas com UAC pelo usuário.
// Nunca carregamos uma rotina, caminho de executável ou linha de comando do cliente.
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.ServiceProcess;

namespace Nucleo;

internal static class Receipt
{
    internal const string PathKey=@"SOFTWARE\SL Studio\Nucleo";
    internal static string Hash(string file)
    {
        using var r=File.OpenRead(file);
        return Convert.ToHexString(SHA256.HashData(r));
    }
    static string Value(string file)=>Hash(Environment.ProcessPath!)+"."+Hash(file);
    internal static bool? Mode(string file)
    {
        using var root=Registry.LocalMachine.OpenSubKey(PathKey);
        if(root?.GetValue("VerificadoV15") is not string h)return null;
        string digest=Value(file);
        return h==digest+".CPU_FAN"?true:h==digest?false:null;
    }
    internal static bool Valid(string file)=>Mode(file).HasValue;
    internal static void Invalidate()
    {
        using var root=Registry.LocalMachine.OpenSubKey(PathKey,true);
        root?.DeleteValue("VerificadoV15",false);
    }
    internal static void Write(string file,bool relay)
    {
        using var root=Registry.LocalMachine.CreateSubKey(PathKey,true);
        using var identity=WindowsIdentity.GetCurrent();
        if(relay)root.SetValue(CurveChannel.OwnerKey,identity.User!.Value);
        root.SetValue("VerificadoV15",Value(file)+(relay?".CPU_FAN":""));
    }
}

internal sealed class ManagerHandle:SafeHandleZeroOrMinusOneIsInvalid
{
    [DllImport("advapi32.dll",SetLastError=true)]
    static extern bool CloseServiceHandle(IntPtr h);
    public ManagerHandle():base(true){}
    protected override bool ReleaseHandle()=>CloseServiceHandle(handle);
}

internal static class Scm
{
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern ManagerHandle OpenSCManagerW(string? machine,string? database,uint flags);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern ManagerHandle OpenServiceW(ManagerHandle manager,string name,uint flags);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern ManagerHandle CreateServiceW(ManagerHandle manager,string name,string display,uint access,
        uint kind,uint start,uint error,string path,string? group,IntPtr tag,string? deps,string? user,string? pass);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern bool ChangeServiceConfigW(ManagerHandle svc,uint type,uint mode,uint error,string? file,
        string? group,IntPtr tag,string? deps,string? user,string? pass,string? display);
    [DllImport("advapi32.dll",SetLastError=true,CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern bool ChangeServiceConfig2W(ManagerHandle svc,uint info,in Failure config);
    [DllImport("advapi32.dll",SetLastError=true)]
    static extern bool DeleteService(ManagerHandle svc);
    [StructLayout(LayoutKind.Sequential)] struct Recovery{internal int Action,Delay;}
    [StructLayout(LayoutKind.Sequential)] struct Failure
    {
        internal uint Reset;
        internal IntPtr Reboot,Command;
        internal int Count;
        internal IntPtr Actions;
    }
    static ManagerHandle Open(bool create=false)
    {
        var h=OpenSCManagerW(null,null,create?3u:1u);
        if(h.IsInvalid)throw new Win32Exception();
        return h;
    }
    internal static void Probe()
    {
        using var mgr=Open();
        using var service=OpenServiceW(mgr,"PawnIO",4);
        if(service.IsInvalid)throw new Win32Exception();
    }
    internal static void Register()
    {
        using var mgr=Open(true);
        using var svc=CreateServiceW(mgr,Program.Name,"SL Studio · Núcleo",0x10012,16,3,1,
                                     Deployment.Command,null,IntPtr.Zero,null,null,null);
        if(svc.IsInvalid)throw new Win32Exception();
        try
        {
            Recovery[] items=[new(){Action=1,Delay=2000},new(){Action=1,Delay=5000},
                              new(){Action=1,Delay=15000},new(){Action=0,Delay=0}];
            var pin=GCHandle.Alloc(items,GCHandleType.Pinned);
            try
            {
                Failure f=new(){Reset=3600,Count=items.Length,Actions=pin.AddrOfPinnedObject()};
                if(!ChangeServiceConfig2W(svc,2,in f))throw new Win32Exception();
            }
            finally{pin.Free();}
        }
        catch{DeleteService(svc);throw;}
    }
    internal static void Delete()
    {
        Deployment.CheckOwned();
        using var mgr=Open();
        using var svc=OpenServiceW(mgr,Program.Name,0x10000);
        if(svc.IsInvalid||!DeleteService(svc))throw new Win32Exception();
    }
    internal static void Mode(string name,ServiceStartMode mode)
    {
        if(name==Program.Name)Deployment.CheckOwned();
        else Deployment.CheckOriginal(name);
        if(mode is not (ServiceStartMode.Automatic or ServiceStartMode.Manual or ServiceStartMode.Disabled))
            throw new InvalidDataException("Partida inesperada.");
        using var mgr=Open();
        using var svc=OpenServiceW(mgr,name,2);
        if(svc.IsInvalid||!ChangeServiceConfigW(svc,uint.MaxValue,(uint)mode,uint.MaxValue,
            null,null,IntPtr.Zero,null,null,null,null))throw new Win32Exception();
    }
}

internal sealed class Deployment:IHandover
{
    internal const string Watch="LConnectServiceWatcher",Motor="LConnectService";
    LogonJob? logon;
    public void PauseLogin()=>VendorLogon.Suspend(logon);
    public void ReturnLogin()=>VendorLogon.Restore();
    static string Exe=>Path.Combine(Program.Home,"NucleoSL.exe");
    static string FileName=>Path.Combine(Program.Home,"vinculo.json");
    internal static string Command=>"\""+Exe+"\" --servico";
    static string ServiceKey(string name)=>@"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\"+name;
    static string? Image(string name)=>Registry.GetValue(ServiceKey(name),"ImagePath",null) as string;
    static bool Same(string? a,string b)=>string.Equals(a,b,StringComparison.OrdinalIgnoreCase);
    internal static bool Installed()=>Image(Program.Name)!=null;
    internal static bool IsHere()=>Same(Environment.ProcessPath,Exe)&&Same(Image(Program.Name),Command);
    internal static void CheckOwned()
    {
        Pilot.Require(Same(Image(Program.Name),Command),"O serviço não corresponde a esta instalação.");
    }
    internal static void CheckOriginal(string name)
    {
        var filename=name switch{Watch=>"L-Connect-Service-Watcher.exe",Motor=>"L-Connect-Service.exe",
            _=>throw new InvalidOperationException("Outro serviço.")};
        var file=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"Lian-Li","L-Connect 3",filename);
        Pilot.Require(File.Exists(file)&&Same(Image(name)?.Trim('"'),file),"Verifique a instalação original do L-Connect.");
    }
    static void CheckStoppedOriginal(string name)
    {
        CheckOriginal(name);
        using var s=new ServiceController(name,".");
        Pilot.Require(s.Status==ServiceControllerStatus.Stopped&&s.DependentServices.Length==0,"O L-Connect voltou a ser usado.");
    }
    internal static void Prepare(string binding)
    {
        var dir=new DirectoryInfo(Program.Home);
        var sys=new SecurityIdentifier(WellKnownSidType.LocalSystemSid,null);
        var admin=new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null);
        Pilot.Require(!dir.Exists&&!File.Exists(dir.FullName),"A pasta de instalação já existe. Confira a instalação.");
        DirectorySecurity policy=new();
        policy.SetAccessRuleProtection(true,false);
        policy.SetOwner(admin);
        foreach(var sid in new[]{sys,admin})
            policy.AddAccessRule(new FileSystemAccessRule(sid,FileSystemRights.FullControl,
                InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit,PropagationFlags.None,AccessControlType.Allow));
        dir.Create(policy);
        dir.Refresh();
        var actual=dir.GetAccessControl();
        Pilot.Require(!dir.Attributes.HasFlag(FileAttributes.ReparsePoint)&&actual.AreAccessRulesProtected&&
            admin.Equals(actual.GetOwner(typeof(SecurityIdentifier)))&&
            actual.GetAccessRules(true,true,typeof(SecurityIdentifier)).Cast<FileSystemAccessRule>().All(x=>
                x.IdentityReference.Equals(sys)||x.IdentityReference.Equals(admin)),"Destino sem isolamento.");
        try
        {
            File.Copy(Environment.ProcessPath!,Exe,false);
            File.Copy(binding,FileName,false);
            Pilot.Require(Receipt.Valid(FileName)&&Receipt.Hash(Exe)==Receipt.Hash(Environment.ProcessPath!),
                "A cópia do Núcleo mudou.");
        }
        catch{Cleanup();throw;}
    }
    internal static void Cleanup()
    {
        // Nunca remover uma pasta recursivamente ou desalocar arquivos de terceiros.
        try
        {
            if(Installed()||!Directory.Exists(Program.Home)||
                File.GetAttributes(Program.Home).HasFlag(FileAttributes.ReparsePoint))return;
            if(File.Exists(Upgrade.Backup)&&!File.GetAttributes(Upgrade.Backup).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(Upgrade.Backup)==Upgrade.Baseline)File.Delete(Upgrade.Backup);
            string eleventh=Path.Combine(Program.Home,"NucleoSL.r11.anterior");
            if(File.Exists(eleventh)&&!File.GetAttributes(eleventh).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(eleventh)=="E7D734F3FD27D3359669FE399671A38E541483053F1886E45DF1371B0839C7EE")File.Delete(eleventh);
            string seventh=Path.Combine(Program.Home,"NucleoSL.r7.anterior");
            if(File.Exists(seventh)&&!File.GetAttributes(seventh).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(seventh)=="32A825B12CB36F8B906E2251883B2DD5A26020A9B8A22189121861291E5177E4")File.Delete(seventh);
            string sixth=Path.Combine(Program.Home,"NucleoSL.r6.anterior");
            if(File.Exists(sixth)&&!File.GetAttributes(sixth).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(sixth)=="490E4A17D6C76B9F77D9F111BF2D294FB56A57B2856A08BDF6D8F25596ABB0F3")File.Delete(sixth);
            string fifth=Path.Combine(Program.Home,"NucleoSL.r5.anterior");
            if(File.Exists(fifth)&&!File.GetAttributes(fifth).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(fifth)=="B392D3FD23DC7FDA3F3D5362549CB5BE41C0E5E39B32BD0B40EFBCBD1622F07F")
                File.Delete(fifth);
            string fourth=Path.Combine(Program.Home,"NucleoSL.r4.anterior");
            if(File.Exists(fourth)&&!File.GetAttributes(fourth).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(fourth)=="7B9F46F29959CA63DEB247D074ED14041A95F858DA8759EBE2A3ABE59B04EF25")
                File.Delete(fourth);
            string third=Path.Combine(Program.Home,"NucleoSL.r3.anterior");
            if(File.Exists(third)&&!File.GetAttributes(third).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(third)=="BA9E4C26179EE4B9BC59BC7AE7BA8C38A2E656AA1055570976238F25823264FB")
                File.Delete(third);
            string second=Path.Combine(Program.Home,"NucleoSL.r2.anterior");
            if(File.Exists(second)&&!File.GetAttributes(second).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(second)=="7329605C56C3D96694C2A6A2DC75702AA5633509358E1949FFBEDF94691A3CF1")
                File.Delete(second);
            string original=Path.Combine(Program.Home,"NucleoSL.anterior");
            if(File.Exists(original)&&!File.GetAttributes(original).HasFlag(FileAttributes.ReparsePoint)&&
               Receipt.Hash(original)=="F94D223B64769D7E91E6F2557B2A1F176687CBF34EFE2605AC3D3B677D2603A0")
                File.Delete(original);
            foreach(string item in new[]{Exe,FileName,VendorLogon.Mark})if(File.Exists(item))File.Delete(item);
            Directory.Delete(Program.Home,false);
        }
        catch{}
    }
    static void Stop()
    {
        CheckOwned();
        using var svc=new ServiceController(Program.Name,".");
        svc.Refresh();
        if(svc.Status==ServiceControllerStatus.StartPending)
        {
            try{svc.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromSeconds(4));}catch{}
            svc.Refresh();
        }
        if(svc.Status==ServiceControllerStatus.Running)svc.Stop(false);
        svc.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromSeconds(5));
    }
    static void Start(string name,int limit=7)
    {
        if(name==Program.Name)CheckOwned();else CheckOriginal(name);
        using var svc=new ServiceController(name,".");
        if(svc.Status==ServiceControllerStatus.Stopped)
        {
            if(name==Program.Name)svc.Start(["transferir"]);else svc.Start();
        }
        long begin=Time.Now;
        while(true)
        {
            svc.Refresh();
            if(svc.Status==ServiceControllerStatus.Running)return;
            Pilot.Require(svc.Status==ServiceControllerStatus.StartPending&&Time.Now-begin<limit*1000,
                "O serviço não confirmou a partida.");
            Thread.Sleep(125);
        }
    }

    public void Register()=>Scm.Register();
    public void Set(string service,ServiceStartMode mode)=>Scm.Mode(service,mode);
    public void Launch(string service)=>Start(service,service==Program.Name?Startup.LauncherSeconds:7);
    public void CheckOriginals(){CheckStoppedOriginal(Watch);CheckStoppedOriginal(Motor);}
    public void Confirm()
    {
        using var check=new ServiceController(Program.Name,".");
        Pilot.Require(check.Status==ServiceControllerStatus.Running,"Partida perdida.");
    }
    public void Release()=>Stop();
    public void Remove(){Scm.Delete();Cleanup();}

    internal static int Install(Shared s,Sensor sensor,string file,ILease lease)
    {
        Pilot.Require(Receipt.Mode(file)==s.Relay&&!Installed(),"Primeiro conclua o teste do Núcleo.");
        lease.Check();
        s.Reader=sensor;
        Pilot.Warm(s,sensor);
        var system=new Deployment{logon=VendorLogon.Read()};
        Prepare(file);
        void Before()
        {
            s.State=new(Phase.Transferring,Time.Now);
            Pilot.Require(sensor.Focused&&sensor.Paired>=3,"Sensor alterado antes da troca de controle.");
            Pilot.Ready(s,sensor.Latest,true);
        }
        void Clear()
        {
            Pilot.Free(s);
            Pilot.Require(sensor.Focused&&sensor.Paired>=3,"Sensor alterado durante a troca de controle.");
            Pilot.Ready(s,sensor.Latest);
            // Evitar dois leitores de temperatura ativos no barramento.
            sensor.Dispose();
        }
        try
        {
            int code=Handover.Install(system,lease,Before,Clear);
            if(code!=4)s.Remember(Issue.Setup);
            return code;
        }
        finally{Cleanup();}
    }
    internal static void RequireVersion(string file)
    {
        Pilot.Require(Receipt.Valid(file)&&Receipt.Valid(FileName)&&Receipt.Hash(Exe)==Receipt.Hash(Environment.ProcessPath!),
                      "A versão instalada ou o receptor mudou.");
    }
    internal static int Resume(string file)
    {
        CheckOwned();
        RequireVersion(file);
        Inventory.Free();
        using var svc=new ServiceController(Program.Name,".");
        Pilot.Require(svc.Status==ServiceControllerStatus.Stopped&&
                      svc.StartType is ServiceStartMode.Automatic or ServiceStartMode.Disabled,
                      "Confira a partida do serviço.");
        // Quando o usuário reinstala o cabo original, Retomar é uma ação explícita.
        // Confirmar a partida antes de reativar a inicialização automática.
        bool parked=svc.StartType==ServiceStartMode.Disabled;
        if(parked)Scm.Mode(Program.Name,ServiceStartMode.Manual);
        try
        {
            if(parked)Start(Program.Name,Startup.LauncherSeconds);
            else
            {
                svc.Start();
                svc.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromSeconds(7));
            }
            if(parked)Scm.Mode(Program.Name,ServiceStartMode.Automatic);
        }
        catch
        {
            if(parked)
            {
                svc.Refresh();
                if(svc.Status==ServiceControllerStatus.Stopped)Scm.Mode(Program.Name,ServiceStartMode.Disabled);
            }
            throw;
        }
        return 4;
    }
    internal static int Undo()
    {
        CheckOwned();
        return Handover.Undo(new Deployment());
    }
}

internal interface IHandover
{
    void Register();
    void PauseLogin();
    void ReturnLogin();
    void Set(string service,ServiceStartMode mode);
    void Launch(string service);
    void CheckOriginals();
    void Confirm();
    void Release();
    void Remove();
}
internal static class Handover
{
    const string Motor=Deployment.Motor,Watch=Deployment.Watch,New=Program.Name;
    const ServiceStartMode Auto=ServiceStartMode.Automatic,Off=ServiceStartMode.Disabled;
    internal static int Install(IHandover system,ILease lease,Action before,Action clear)
    {
        bool registered=false,changed=false;
        try
        {
            system.Register();
            registered=true;
            lease.Begin(before);
            clear();
            // A partida "transferir" só retorna com a curva comprovada.
            system.Launch(New);
            system.CheckOriginals();
            system.Confirm();
            system.PauseLogin();
            system.Confirm();
            changed=true;
            system.Set(New,Auto);
            system.Set(Watch,Off);
            system.Set(Motor,Off);
            system.Confirm();
            return 4;
        }
        catch
        {
            if(!registered)return 2;
            if(changed)
            {
                try{system.Set(Motor,Auto);system.Set(Watch,Auto);}
                catch
                {
                    // Um controlador que ainda responde é melhor do que
                    // parar o último dono antes de ter o antigo disponível.
                    try{system.Confirm();return 3;}catch{}
                }
            }
            // Não chamar Restore enquanto o novo ainda puder estar no rádio.
            try{system.Release();}catch{return 3;}
            bool restored=lease.Restore();
            if(restored)
            {
                return FinishReturn(system,2);
            }
            return Rescue(system);
        }
    }
    internal static int Undo(IHandover system)
    {
        system.CheckOriginals();
        try
        {
            system.Set(Motor,Auto);
            system.Set(Watch,Auto);
            system.Release();
            system.Launch(Motor);
            system.Launch(Watch);
        }
        catch{return Rescue(system);}
        return FinishReturn(system,5);
    }
    static int FinishReturn(IHandover system,int success)
    {
        // A abertura da janela não pode impedir a recuperação dos serviços.
        try{system.ReturnLogin();}catch{success=9;}
        try
        {
            system.Set(New,ServiceStartMode.Manual);
            system.Remove();
            return success;
        }
        catch{return 8;}
    }
    static int Rescue(IHandover system)
    {
        // Só retomar o controle independente se os dois originais
        // estiverem inequivocamente parados, sem dúvida de propriedade.
        try
        {
            system.CheckOriginals();
            system.Set(Motor,Off);
            system.Set(Watch,Off);
            system.Set(New,Auto);
            system.Launch(New);
            system.Confirm();
            return 6;
        }
        catch{return 3;}
    }
}
