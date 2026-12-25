using System.Runtime.InteropServices;
using System.Security.Principal;
using System.ServiceProcess;

[assembly:DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
namespace Nucleo;

internal static class Program
{
    internal const string Name="SLStudioNucleo";
    internal static string Home=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"SL Studio Nucleo");
    internal static bool Admin()
    {
        using var id=WindowsIdentity.GetCurrent();
        return new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator);
    }
    static int Info()
    {
        Console.WriteLine("Núcleo SL · diagnóstico local sem transferência USB");
        try{Inventory.Radio();Console.WriteLine("Par USB V1 presente.");}
        catch(Exception ex){Console.WriteLine(ex.Message);}
        try{Scm.Probe();Console.WriteLine("Driver PawnIO localizado.");}
        catch(Exception ex){Console.WriteLine(ex.Message);}
        try{
            var task=VendorLogon.Read();
            Console.WriteLine(task==null?"Aplicativo sem tarefa de logon.":task.Enabled?
                "Logon do L-Connect ativo, tarefa original reconhecida.":"Logon do L-Connect já desativado.");
        }
        catch(Exception ex){Console.WriteLine("Não foi possível conferir o logon do L-Connect. "+ex.Message);}
        try
        {
            string file=Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,"..","..","work","estado-slguard","vinculo.json"));
            Binding.Load(file);
            Console.WriteLine(Receipt.Valid(file)?"Teste aprovado para esta versão.":"Vínculo local válido. Teste pendente.");
            Console.WriteLine(Deployment.Installed()?"Serviço registrado.":"Núcleo ainda sem registro de serviço.");
        }
        catch(Exception ex){Console.WriteLine(ex.Message);}
        try{Inventory.Free();Console.WriteLine("Sem outro controlador conhecido em execução.");}
        catch(Exception ex){Console.WriteLine(ex.Message);}
        return 0;
    }
    static int AdminAction(string cmd,Guid token,uint pid)
    {
        bool upgrade=cmd=="--atualizar";
        bool bind=cmd is "--vincular-sl" or "--vincular-sl-pwm";
        bool direct=bind||cmd is "--independente" or "--independente-pwm";
        bool relay=upgrade||cmd is "--testar-pwm" or "--ativar-pwm" or "--independente-pwm" or "--vincular-sl-pwm";
        if(relay&&!upgrade)cmd=cmd[..^4];
        if(!Admin()||!Environment.UserInteractive||pid<1||pid==Environment.ProcessId)return 65;
        using var holder=new Mutex(true,@"Global\SLStudio.AcaoNucleo.v1",out var first);
        if(!first)return 66;
        if(!string.Equals(Path.GetFileName(Environment.ProcessPath),"NucleoSL.exe",StringComparison.OrdinalIgnoreCase))return 67;
        string folder=Path.GetFullPath(Path.Combine(AppContext.BaseDirectory,"..","..","work","estado-slguard"));
        string file=Path.Combine(folder,"vinculo.json");
        using var image=File.OpenRead(Environment.ProcessPath!);
        using var link=File.OpenRead(file);
        Binding.Load(file);
        var board=Path.Combine(folder,"placa.json");
        if(cmd=="--placa")
        {
            if(!Deployment.Installed()||!File.Exists(board))return 68;
        }
        else if(File.Exists(board)||Deployment.Installed()!=(cmd is "--retomar" or "--voltar" or "--atualizar"))return 68;
        var shared=new Shared{Relay=relay,Mode=upgrade||direct||cmd=="--testar"?(byte)1:(byte)3};
        using var cancel=new CancellationTokenSource();
        var task=new Portal(shared,Portal.Name+"."+token.ToString("N"),pid).Run(cancel.Token);
        long limit=Time.Now+8000;
        while(!shared.Client&&!task.IsCompleted&&Time.Now<limit)Thread.Sleep(60);
        if(!shared.Client)return 69;
        int code=7;
        try
        {
            if(cmd!="--placa")
            {
                try{Inventory.Radio();}catch{shared.Remember(Issue.Identity);throw;}
            }
            if(cmd=="--placa")code=BoardHandover.Transfer(shared,file,board);
            else if(cmd=="--voltar")code=Deployment.Undo();
            else if(cmd=="--retomar")code=Deployment.Resume(file);
            else if(direct)
            {
                var independent=new Independent(shared,file,bind);
                independent.Check();
                using var sensor=new Sensor();
                shared.Reader=sensor;
                code=Pilot.Test(shared,sensor,file,independent);
            }
            else if(upgrade)
            {
                using var sensor=new Sensor();
                shared.Reader=sensor;
                var previous=new Upgrade(shared,file);
                code=Pilot.Test(shared,sensor,file,previous);
            }
            else
            {
                var lease=new Services();
                try{lease.Check();}catch{shared.Remember(Issue.Services);throw;}
                using var sensor=new Sensor();
                if(cmd=="--testar")
                {
                    Receipt.Invalidate();
                    code=Pilot.Test(shared,sensor,file,lease);
                }
                else if(cmd=="--ativar")code=Deployment.Install(shared,sensor,file,lease);
            }
        }
        catch(Exception e)
        {
            shared.Remember(cmd=="--placa"?Issue.BoardHandover:cmd=="--testar"?Issue.Other:Issue.Setup);
            Console.Error.WriteLine(e.Message);
            code=shared.Result==3?3:7;
        }
        finally
        {
            shared.State=shared.State with{Phase=Phase.Released,Still=false,Retained=false,At=Time.Now};
            shared.Result=code;
            long deadline=Time.Now+1400;
            while(shared.Client&&Time.Now<deadline)Thread.Sleep(75);
            cancel.Cancel();
            try{task.Wait(200);}catch{}
        }
        return code;
    }
    internal static int Main(string[] args)
    {
        try
        {
            if(args is ["--autoteste"])return Simulation.Test();
            if(args is ["--identificar-sl"])return Discovery.Describe();
            if(args is ["--identificar-cartao"])return Discovery.Describe(card:true);
            if(args is ["--consultar-par"])return Discovery.Describe(true);
            if(args is ["--verificar-cpu"])return DiagnosticoCpu.Run();
            if(args is ["--verificar-cpu",var cpuToken,var cpuClient] && Guid.TryParseExact(cpuToken,"N",out var cpuId)
                && cpuToken==cpuId.ToString("N") && uint.TryParse(cpuClient,out var readerPid))
                return DiagnosticoCpu.Run(cpuId,readerPid);
            if(args is ["--vetores"])return Simulation.Vectors();
            if(args is ["--simular-pwm",var header]&&Guid.TryParseExact(header,"N",out var board))return Simulation.Run(board,true);
            if(args is ["--simular-retorno"])return ReturnLossTest.Report();
            if(args is ["--simular",var model]&&Guid.TryParseExact(model,"N",out var key))return Simulation.Run(key);
            if(args is ["--diagnostico"])return Info();
            if(args is ["--servico"]&&!Environment.UserInteractive&&Deployment.IsHere())
            {
                Environment.CurrentDirectory=Environment.SystemDirectory;
                ServiceBase.Run(new Resident());
                return 0;
            }
            if(args is [var cmd,var name,var who]&&cmd is "--testar" or "--ativar" or "--testar-pwm" or "--ativar-pwm" or "--voltar" or "--retomar" or "--atualizar" or "--placa" or "--independente" or "--independente-pwm" or "--vincular-sl" or "--vincular-sl-pwm"&&
                Guid.TryParseExact(name,"N",out var tag)&&uint.TryParse(who,out uint pid))
                return AdminAction(cmd,tag,pid);
            Console.Error.WriteLine("Use o SL Studio para configurar o Núcleo.");
            return 64;
        }
        catch(Exception e)
        {
            Console.Error.WriteLine(e.Message);
            // 1 é reservado ao piloto qualificado e com os serviços restaurados.
            return args.Length>0&&args[0] is "--testar" or "--ativar" or "--testar-pwm" or "--ativar-pwm" or "--voltar" or "--retomar" or "--atualizar" or "--placa" or "--independente" or "--independente-pwm" or "--vincular-sl" or "--vincular-sl-pwm"?7:1;
        }
    }
}
