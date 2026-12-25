using System.ServiceProcess;
using static Nucleo.Simulation;
namespace Nucleo;

// Mesma sequência da entrega, sem nenhuma consulta ou alteração no Windows.
internal sealed class ModelHandover(string fault=""):IHandover,ILease
{
    const string New=Program.Name,Motor=Deployment.Motor,Watch=Deployment.Watch;
    readonly HashSet<string> running=new(){Motor,Watch};
    readonly Dictionary<string,ServiceStartMode> mode=new()
    {
        [Motor]=ServiceStartMode.Automatic,[Watch]=ServiceStartMode.Automatic
    };
    bool registered,failed,ready;
    internal bool LoginEnabled=true,WasChanged;
    public void PauseLogin()
    {
        Step("antes-login");
        if(LoginEnabled){WasChanged=true;LoginEnabled=false;}
        Step("depois-login");
    }
    public void ReturnLogin()
    {
        Step("devolver-login");
        if(WasChanged)LoginEnabled=true;
    }
    int confirms;
    bool conflict;
    void Step(string operation)
    {
        if(running.Contains(New)&&(running.Contains(Motor)||running.Contains(Watch)))conflict=true;
        if(!failed&&operation==fault){failed=true;throw new IOException(operation);}
    }
    public void Register()
    {
        Step("cadastro");
        mode[New]=ServiceStartMode.Manual;
        registered=true;
    }
    public void Set(string service,ServiceStartMode state)
    {
        Step(service+"-"+state);
        if(!mode.ContainsKey(service))throw new InvalidOperationException();
        if(state==ServiceStartMode.Disabled&&running.Contains(service))conflict=true;
        if(state==ServiceStartMode.Disabled&&!ready)conflict=true;
        mode[service]=state;
    }
    public void Launch(string service)
    {
        Step("iniciar-"+service);
        if(mode[service]==ServiceStartMode.Disabled)throw new IOException("Desativado");
        if(service==New)ready=true;
        running.Add(service);
        Step("rodando-"+service);
    }
    public void CheckOriginals()
    {
        if(running.Contains(Watch)||running.Contains(Motor))throw new IOException("Em uso");
    }
    public void Confirm()
    {
        Step("confirmar-"+(++confirms));
        if(!ready||!running.Contains(New))throw new IOException("Ausente");
    }
    public void Release(){Step("parar-nucleo");running.Remove(New);}
    public void Remove()
    {
        Step("retirar");
        if(running.Contains(New))throw new InvalidOperationException();
        registered=false;
        mode.Remove(New);
    }
    public void Check(){Require(Original,"início");}
    public void Begin(Action beforeMotor)
    {
        Step("antes");
        running.Remove(Watch);beforeMotor();
        Step("segundo");
        running.Remove(Motor);
    }
    public bool Restore()
    {
        if(running.Contains(New))conflict=true;
        return running.Add(Motor)|running.Add(Watch)||Original;
    }
    bool Original=>running.SetEquals(new[]{Motor,Watch})&&mode[Motor]==ServiceStartMode.Automatic&&
        mode[Watch]==ServiceStartMode.Automatic&&!conflict;
    bool Independent=>registered&&running.SetEquals(new[]{New})&&mode[New]==ServiceStartMode.Automatic&&
        mode[Motor]==ServiceStartMode.Disabled&&mode[Watch]==ServiceStartMode.Disabled&&!conflict;
    int Take()=>Handover.Install(this,this,()=>Step("pré-teste"),()=>Step("livre"));
    static void CheckBoard()
    {
        const string example="""{"profile":"4+2","date":"2026-12-20T08:30:55.121218","confirmed":true,"source":"entrada manual do usuário","rpm":[1860,1400,1880,1810],"temperature":44.5}""";
        static bool Read(string x)=>BoardHandover.Valid(System.Text.Encoding.UTF8.GetBytes(x));
        Require(Read(example),"registro manual com CPU_FAN verificado");
        foreach(var bad in new[]{example.Replace("true","false"),example.Replace("4+2","2 fios"),
            example.Replace("1400","1770"),example.Replace("1810","1510"),example.Replace("44.5","65"),
            example.Replace("1860","2300"),example.Replace("usuário","sistema"),example.Replace("1400","true"),
            example.Replace("1880","\"1880\""),example.Replace("1810","1810,1810"),"{}","{","[]"})
            Require(!Read(bad),"excluir confirmação parcial do 4+2");
        Require(Inventory.HasPart(@"\\?\USB#VID_0416&PID_8041#TESTE")&&
                Inventory.HasPart(@"\\?\usb#vid_0416&pid_8040#2")&&!Inventory.HasPart(@"\\?\usb#vid_1cbe&pid_0005#1"),
                "basta uma interface do dongle para bloquear a pausa");
        foreach(int stop in new[]{1,2,3})
        {
            var h=new ModelHandover();
            Require(h.Take()==4,"serviço no cabo original");
            h.mode.Remove(Watch);h.mode.Remove(Motor);
            int i=0;
            try{BoardHandover.Pause(h,()=>{if(++i==stop)throw new IOException();});}
            catch(IOException){}
            Require(!h.conflict&&!h.LoginEnabled&&h.mode.Count==1&&h.registered&&
                    h.mode[New]==(stop==3?ServiceStartMode.Disabled:ServiceStartMode.Automatic)&&
                    h.running.Contains(New)==(stop==1),"a pausa no 4+2 dispensa o L-Connect");
        }
    }
    internal static void Test()
    {
        CheckBoard();
        var h=new ModelHandover();
        Require(h.Take()==4&&h.Independent&&!h.LoginEnabled,"partida do Núcleo");
        Require(Handover.Undo(h)==5&&h.Original&&!h.registered&&h.LoginEnabled,"devolução");
        h=new ModelHandover(){LoginEnabled=false};
        Require(h.Take()==4&&Handover.Undo(h)==5&&!h.LoginEnabled&&!h.WasChanged,"manter aplicativo desmarcado");
        h=new ModelHandover("devolver-login");
        Require(h.Take()==4&&Handover.Undo(h)==9&&h.Original&&!h.registered,"serviços restaurados sem a janela");
        foreach(var f in new[]{"cadastro","antes","pré-teste","segundo","livre","iniciar-"+New,"rodando-"+New,
                  "confirmar-1",New+"-Automatic",Watch+"-Disabled",Motor+"-Disabled","confirmar-2","antes-login","depois-login","confirmar-3"})
        {
            h=new ModelHandover(f);
            Require(h.Take()==2&&h.failed&&h.Original&&h.LoginEnabled&&!h.registered,"retorno após "+f);
        }
        foreach(var f in new[]{Watch+"-Automatic",Motor+"-Automatic","parar-nucleo","iniciar-"+Motor})
        {
            h=new ModelHandover(f);
            Require(h.Take()==4&&h.Independent,"preparo "+f);
            Require(Handover.Undo(h)==6&&h.Independent,"resgate "+f);
        }
        h=new ModelHandover("iniciar-"+Watch);
        Require(h.Take()==4&&Handover.Undo(h)==3&&h.running.SetEquals(new[]{Motor})&&!h.conflict,
                "não abrir TX após falha do Watcher");
        h=new ModelHandover("retirar");
        Require(h.Take()==4&&Handover.Undo(h)==8&&h.Original,"sem disputa após falha de limpeza");
    }
}
