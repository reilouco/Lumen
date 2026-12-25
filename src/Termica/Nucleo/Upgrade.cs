// Migração local de CPU_FAN para CPU_FAN. Sem alterar a configuração do
// serviço, o login, o receptor, a curva ou a instalação do L-Connect.
using Microsoft.Win32;
using System.Security.AccessControl;
using System.Security.Principal;
using System.ServiceProcess;

namespace Nucleo;

internal interface IEdition
{
    void SaveProof();
    void Promote();
    void StartAndCheck();
    void Previous();
}

internal static class Promotion
{
    internal static int Finish(IEdition edition,bool approved)
    {
        if(approved)
        {
            try
            {
                edition.SaveProof();
                edition.Promote();
                edition.StartAndCheck();
                return 4;
            }
            catch { }
        }
        try{edition.Previous();return 2;}
        catch{return 3;}
    }
}

internal sealed class Upgrade(Shared state,string file):ITransfer,IEdition
{
    internal const string Baseline="116CAFE00CE7BEC23450A42FF89B2B6118C5FA298D754023B6CC62BFD5E86159";
    static string Active=>Path.Combine(Program.Home,"NucleoSL.exe");
    internal static string Backup=>Path.Combine(Program.Home,"NucleoSL.r13.anterior");
    static string Pending=>Path.Combine(Program.Home,"NucleoSL.r15.pendente");
    static string Link=>Path.Combine(Program.Home,"vinculo.json");
    readonly Deployment service=new();
    bool ownsCopy,began,changed,recorded;
    string Next=>Receipt.Hash(Environment.ProcessPath!);
    static void CheckDirectory()
    {
        var dir=new DirectoryInfo(Program.Home);
        var acl=dir.GetAccessControl();
        var admin=new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null);
        var system=new SecurityIdentifier(WellKnownSidType.LocalSystemSid,null);
        Pilot.Require(!dir.Attributes.HasFlag(FileAttributes.ReparsePoint)&&acl.AreAccessRulesProtected&&
                      admin.Equals(acl.GetOwner(typeof(SecurityIdentifier)))&&
                      acl.GetAccessRules(true,true,typeof(SecurityIdentifier)).Cast<FileSystemAccessRule>()
                         .All(a=>admin.Equals(a.IdentityReference)||system.Equals(a.IdentityReference)),
                      "Pasta do serviço fora da instalação original.");
        foreach(string name in new[]{Active,Link,Pending,Backup})
            if(File.Exists(name)&&File.GetAttributes(name).HasFlag(FileAttributes.ReparsePoint))
                throw new IOException("Arquivo de serviço redirecionado.");
        Deployment.CheckOwned();
    }
    void ValidatePrevious(bool requireNoBoard=true)
    {
        CheckDirectory();
        var digest=Receipt.Hash(Link);
        using var root=Registry.LocalMachine.OpenSubKey(Receipt.PathKey);
        Pilot.Require(Receipt.Hash(file)==digest&&Receipt.Hash(Active)==Baseline&&
                  root?.GetValue("VerificadoV13") is string old&&old==Baseline+"."+digest+".CPU_FAN"&&
                  !File.Exists(Backup)&&!Directory.Exists(Backup)&&(!requireNoBoard||!File.Exists(Path.Combine(Path.GetDirectoryName(file)!,"placa.json"))),
                  "A aprovação deste CPU_FAN ou o serviço mudou.");
    }
    public void Check()
    {
        ValidatePrevious();
        Pilot.Require(state.Relay&&state.Mode==1&&state.Client&&!File.Exists(Pending)&&
                      !Directory.Exists(Pending)&&Next!=Baseline,"Confira a versão e o modo de controle.");
        using var current=new ServiceController(Program.Name,".");
        Pilot.Require(current.Status==ServiceControllerStatus.Running&&current.StartType==ServiceStartMode.Automatic&&
                      current.DependentServices.Length==0,"O Núcleo anterior não está pronto.");
        Inventory.Free();
        bool removed=OriginalsAbsent();
        if(!removed)foreach(string name in new[]{Deployment.Watch,Deployment.Motor})
        {
            using var s=new ServiceController(name,".");
            Deployment.CheckOriginal(name);
            Pilot.Require(s.Status==ServiceControllerStatus.Stopped&&s.StartType==ServiceStartMode.Disabled,
                          "O L-Connect não está desativado.");
        }
    }
    static bool OriginalsAbsent()
    {
        try{Inventory.Stopped(true);return true;}
        catch(IOException){return false;}
    }
    public void Begin(Action before)
    {
        Check();
        using(var input=File.OpenRead(Environment.ProcessPath!))
        using(var output=new FileStream(Pending,FileMode.CreateNew,FileAccess.Write,FileShare.None))
        {
            ownsCopy=true;
            input.CopyTo(output);
            output.Flush(true);
        }
        Pilot.Require(Next==Receipt.Hash(Pending),"A cópia do novo Núcleo mudou.");
        before();
        began=true;
        service.Release();
        // A prova local já foi conferida. O piloto abre o par uma única vez,
        // confere cada resposta contra o vínculo e só então permite o giro.
        // A descoberta de uma instalação limpa observa essas mesmas páginas.
    }
    public void SaveProof()
    {
        // A versão anterior permanece com sua própria prova e pode iniciar
        // inclusive após uma queda de energia antes da substituição atômica.
        ValidatePrevious();
        Pilot.Require(state.Client&&state.Verified&&state.Forwarded>=3&&
                      Time.Now-Interlocked.Read(ref state.LastClient) is >=0 and <1500&&
                      state.Reader is {Focused:true,Paired:>=3} && !state.State.Paused &&
                      state.Cause==Issue.None&&state.State.Pct==100&&state.State.Full&&
                      state.State.Phase==Phase.Restoring&&state.State.Rpm is >=1600 and <=2400&&
                      state.State.Pwm>=250&&ownsCopy&&Receipt.Hash(Pending)==Next,
                      "Faltou a confirmação do máximo ou a leitura isolada.");
        Inventory.Free();
        using var svc=new ServiceController(Program.Name,".");
        Pilot.Require(svc.Status==ServiceControllerStatus.Stopped&&svc.StartType==ServiceStartMode.Automatic,
                      "O serviço voltou antes da transferência.");
        recorded=true;
        Receipt.Write(file,true);
        Pilot.Require(Receipt.Mode(Link)==true,"Faltou a prova do novo pacote.");
    }
    public void Promote()
    {
        File.Replace(Pending,Active,Backup);
        changed=true;
        ownsCopy=false;
        Pilot.Require(Receipt.Hash(Backup)==Baseline&&Receipt.Hash(Active)==Next,"Confira as duas versões.");
    }
    public void StartAndCheck()
    {
        Deployment.RequireVersion(file);
        service.Launch(Program.Name);
        service.Confirm();
    }
    public void Previous()
    {
        CheckDirectory();
        if(changed||File.Exists(Backup))
        {
            Pilot.Require(Receipt.Hash(Backup)==Baseline,"A versão anterior mudou.");
            service.Release();
            if(File.Exists(Active))File.Replace(Backup,Active,null);
            else File.Move(Backup,Active);
        }
        ValidatePrevious(false);
        if(recorded)try{Receipt.Invalidate();}catch{}
        Inventory.Free();
        // Mesmo com sensor indisponível, a partida normal da versão aprovada
        // mantém o máximo enquanto confere a montagem e a temperatura.
        using var svc=new ServiceController(Program.Name,".");
        if(svc.Status==ServiceControllerStatus.Stopped)svc.Start();
        svc.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromSeconds(8));
        service.Confirm();
    }
    public int Complete(bool eligible)
    {
        try
        {
            if(!began)return 2;
            int code=Promotion.Finish(this,eligible);
            if(code==2&&eligible)state.Remember(Issue.Setup);
            return code;
        }
        finally
        {
            try
            {
                if(ownsCopy&&File.Exists(Pending)&&!File.GetAttributes(Pending).HasFlag(FileAttributes.ReparsePoint))
                    File.Delete(Pending);
            }
            catch{}
        }
    }
    public bool Restore()=>Complete(false)==2;
}
