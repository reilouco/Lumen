// O primeiro vínculo sem fornecedor tem destino e retorno próprios.
// Só o piloto elevado, após a comprovação do giro, pode criar o serviço.
using System.ServiceProcess;

namespace Nucleo;

internal interface ITransfer:ILease
{
    int Complete(bool eligible);
}

internal interface IFreshSystem
{
    void Stage();
    void StartAndCheck();
    void Automatic();
    bool Running();
    bool Revert();
}

internal static class FirstBoot
{
    // Não parar o único controlador já confirmado por falha ao gravar o modo de partida.
    // 6 indica que a operação ficou incompleta e requer correção, nunca sucesso.
    internal static int Commit(IFreshSystem system,bool qualified)
    {
        if(!qualified)return 2;
        try
        {
            system.Stage();
            system.StartAndCheck();
            system.Automatic();
            return system.Running()?4:system.Revert()?2:3;
        }
        catch
        {
            try
            {
                if(system.Running())return 6;
                return system.Revert()?2:3;
            }
            catch{return 3;}
        }
    }

    internal static bool FinalState(Shared s,long now)
    {
        return s.Mode==1&&s.Verified&&s.Client&&!s.Aborted&&s.Cause==Issue.None&&
            now-Interlocked.Read(ref s.LastClient) is >=0 and <1500&&
            s.High>=3&&s.Reduced>=3&&s.Recovery>=3&&(!s.Relay||s.Forwarded>=3)&&
            s.State is {Phase:Phase.Restoring,Pct:100,Full:true,Temp:0,Rpm:>=1600 and <=2400,Pwm:>=250}&&
            now-s.State.At is >=0 and <1500;
    }
}

internal sealed class Independent(Shared state,string file,bool bind=false):ITransfer,IFreshSystem
{
    readonly Deployment service=new();
    readonly Binding identity=Binding.Load(file);
    bool began,stored,staged,registered,attempted;
    public void Check()
    {
        Pilot.Require(!Deployment.Installed()&&!Directory.Exists(Program.Home)&&!File.Exists(Program.Home)
            && !File.Exists(Path.Combine(Path.GetDirectoryName(file)!,"placa.json"))
            && state.Mode==1&&state.Client&&Enrollment.Same(Binding.Load(file),identity),
            "Confira o serviço, o vínculo e o cabo de dois fios.");
        Inventory.Free(true);
        Scm.Probe();
    }
    public void Begin(Action beforeMotor)
    {
        Check();
        try
        {
            if(bind)
            {
                using var port=new PairPort();
                Pairing.Connect(port,identity,state.Relay,()=>Pilot.Ready(state,state.Reader?.Latest,!attempted),
                    ()=>{Check();beforeMotor();attempted=true;});
                began=true;
                return;
            }
            var current=Discovery.Scan(identity,()=>Pilot.Ready(state,state.Reader?.Latest,true));
            if(current.Relay!=state.Relay)state.Remember(Issue.Header);
            current.Match(identity,state.Relay);
        }
        catch(BoardDetected){state.Remember(Issue.Board);throw;}
        catch{state.Remember(Issue.Identity);throw;}
        Check();
        beforeMotor();
        began=true;
    }
    public bool Restore()=>!began;
    public void Stage()
    {
        Check();
        Pilot.Require(began&&FirstBoot.FinalState(state,Time.Now)&&
            state.Reader is {Focused:true,Paired:>=3,PairError:<=250,LongestGap:<=900},
            "A prova de partida está incompleta.");
        Pilot.Ready(state,state.Reader?.Latest);
        stored=true;
        Receipt.Write(file,state.Relay);
        Deployment.Prepare(file);
        staged=true;
        Inventory.Free(true);
        Pilot.Require(FirstBoot.FinalState(state,Time.Now),"A sessão do instalador foi interrompida.");
        service.Register();
        registered=true;
    }
    public void StartAndCheck()
    {
        Inventory.Free(true);
        Deployment.RequireVersion(file);
        service.Launch(Program.Name);
        service.Confirm();
    }
    internal static void ConfirmAutomatic()
    {
        Deployment.CheckOwned();
        using var svc=new ServiceController(Program.Name,".");
        Pilot.Require(svc.Status==ServiceControllerStatus.Running&&svc.StartType==ServiceStartMode.Automatic,
            "Partida automática do Núcleo não confirmada.");
    }
    public void Automatic()
    {
        service.Confirm();
        service.Set(Program.Name,ServiceStartMode.Automatic);
        ConfirmAutomatic();
    }
    public bool Running()
    {
        if(!registered)return false;
        Deployment.CheckOwned();
        using var svc=new ServiceController(Program.Name,".");
        return svc.Status==ServiceControllerStatus.Running;
    }
    public bool Revert()
    {
        if(registered)
        {
            // Uma partida pendente pode estar no rádio. Não competir com ela.
            Deployment.CheckOwned();
            using(var serviceState=new ServiceController(Program.Name,"."))
                if(serviceState.Status!=ServiceControllerStatus.Stopped)return false;
            service.Remove();
            if(Deployment.Installed())return false;
        }
        if(staged)Deployment.Cleanup();
        if(stored)Receipt.Invalidate();
        return !Deployment.Installed();
    }

    internal static bool Protect(IRadio dev,Func<long> clock,Action<int> wait)
    {
        // Somente o mesmo par reconhecido, nunca um endereço inferido durante a falha.
        // Sem tentativas de recuperar o controle se o vínculo ou o cabo mudou.
        long start=clock();
        uint tick=0;
        int fresh=0,echoes=0;
        for(int i=0;i<14&&clock()-start<2750;i++)
        {
            var r=dev.Read();
            if(r.Tick==tick){wait(140);continue;}
            if(r.Tick<2||tick!=0&&unchecked(r.Tick-tick)>=16000||r.Rpm>2400)return false;
            tick=r.Tick;
            if(++fresh==3)
            {
                dev.Identify();
                dev.Power(100);
                dev.Power(100);
            }
            else if(fresh>3)
            {
                if(r.Pwm>=250&&r.Rpm is >=1600 and <=2400)
                {
                    if(++echoes>=2)return true;
                }
                else echoes=0;
                if(fresh==6)dev.Power(100);
            }
            wait(150);
        }
        return false;
    }
    public int Complete(bool eligible)
    {
        if(!began)return attempted?3:2;
        int result=FirstBoot.Commit(this,eligible);
        if(result==4)return result;
        if(eligible)state.Remember(Issue.Setup);
        if(result!=2)return result;
        // A prova já termina com a confirmação de 100%. Se falhou, o retorno
        // apenas tenta o máximo. Não pressupor que o firmware o manterá.
        try
        {
            if(Deployment.Installed())return 3;
            Inventory.Free(true);
            using var dev=new Radio(new Protocol(identity));
            return Protect(dev,()=>Time.Now,Thread.Sleep)?2:3;
        }
        catch{return 3;}
    }
}
