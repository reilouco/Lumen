using System.ServiceProcess;

namespace Nucleo;

// O controle térmico não depende do processamento gráfico, do login,
// de uma resposta do visor ou do ciclo de eventos do Studio.
internal sealed class Engine(Protocol protocol,Shared shared,Func<Sample?> source,Action? retire=null)
{
    readonly CancellationTokenSource cancel=new();
    readonly ManualResetEvent signal=new(false);
    Thread? thread;
    IRadio OpenRadio()
    {
#if LUMEN_LAB
        if(shared.Lab!=null)return shared.Lab();
#endif
        try{return new Radio(protocol,shared.Relay,shared.Receiver);}
        catch(System.ComponentModel.Win32Exception e) when(shared.Audit!=null&&
              e.NativeErrorCode is 32 or 170 && !cancel.IsCancellationRequested)
        {
            // O SCM pode sinalizar Stopped um instante antes da liberação do
            // identificador exclusivo. Nova abertura apenas antes de qualquer saída.
            if(signal.WaitOne(80) || shared.End || shared.Aborted || cancel.IsCancellationRequested)throw;
            Pilot.Ready(shared,source(),true);
            return new Radio(protocol,shared.Relay,shared.Receiver);
        }
    }
    void CheckOwner()
    {
#if LUMEN_LAB
        if(shared.Lab!=null)return;
#endif
        try{Inventory.Stopped();}catch{shared.Remember(Issue.Owner);throw;}
    }
    internal void Start(bool trial)
    {
        thread=new Thread(()=>Run(trial)){IsBackground=true,Name="SL · controle do rádio"};
        thread.Start();
    }
    void Run(bool trial)
    {
        if(!trial&&shared.Mode==0)Scheduling.FavorCurrent();
        int count=0;
        while(!cancel.IsCancellationRequested&&!shared.End)
        {
            long before=Interlocked.Read(ref shared.Receiver.Accepted);
            try
            {
                var radio=new Control(protocol,shared,source,OpenRadio,CheckOwner,
                    ()=>Time.Now,ms=>signal.WaitOne(ms),trial);
                radio.Run(cancel.Token);
                if(!trial&&shared.Recovering){count=0;continue;}
                break;
            }
            catch(BoardDetected e)
            {
                // Nunca competir com o conector CPU_FAN. A rota de LEDs
                // do cabo 4+2 já existe no Studio e precisa do par USB livre.
                shared.Aborted=true;
                shared.Remember(Issue.Board);
                shared.Receiver.LastHalt=17;
                shared.Error=e.Message;
                shared.State=new(Phase.Board,Time.Now);
                retire?.Invoke();
                return;
            }
            catch(Exception e)
            {
                // Quando já recebemos dados válidos do mesmo par, o recuo
                // de uma porta ausente não deve prolongar a reconexão.
                if(shared.Verified||shared.FirstCurve>0&&Interlocked.Read(ref shared.Receiver.Accepted)>before&&
                   e is RxFragment or System.TimeoutException)count=0;
                shared.Receiver.Transport.Halt();
                shared.LastGap=e switch {
                    System.TimeoutException=>5,
                    InvalidDataException when e.Message.Contains("vínculo")||e.Message.Contains("pareada")=>6,
                    InvalidDataException when e.Message.Contains("Relógio")=>7,
                    InvalidDataException=>8,
                    RxFragment=>8,
                    System.ComponentModel.Win32Exception=>9,
                    IOException=>10,
                    _=>11
                };
                shared.Receiver.LastHalt=e switch {
                    System.TimeoutException=>1,
                    RxFragment {Reason:RxReason.Tail}=>18,
                    RxFragment {Reason:RxReason.Rejected}=>3,
                    RxFragment g=>10+(int)g.Reason,
                    InvalidDataException when e.Message.Contains("Relógio")=>2,
                    InvalidDataException when e.Message.Contains("vínculo")||e.Message.Contains("pareada")=>3,
                    InvalidDataException when e.Message.Contains("registro")||e.Message.Contains("incompleta")=>4,
                    InvalidDataException when e.Message.Contains("longa")=>5,
                    InvalidDataException when e.Message.Contains("confirmação")=>6,
                    InvalidDataException=>7,
                    System.ComponentModel.Win32Exception=>8,
                    IOException=>9,
                    _=>10
                };
                shared.Error=e.Message;
                shared.Verified=false;
                shared.Recovering=true;
                shared.State=new(Phase.SignalLost,Time.Now);
                if(trial)
                {
                    shared.Remember(e is InvalidDataException?Issue.Identity:Issue.Radio);
                    shared.Aborted=true;
                    break;
                }
                // O rádio sumiu. Fechar os handles e buscar novamente o
                // próprio vínculo, sem procurar canais nem fazer pareamento.
                if(shared.End||signal.WaitOne(++count switch{1=>650,2=>1500,3=>3000,_=>10000}))break;
            }
        }
    }
    internal bool Done(int wait)=>thread==null||thread.Join(wait);
    internal bool Close()
    {
        shared.End=true;
        signal.Set();
        // Primeiro permitir que o rádio peça o máximo e libere o par USB.
        if(Done(1800))return true;
        cancel.Cancel();
        return Done(1000);
    }
}

// A confirmação acontece no serviço residente, depois que o piloto já
// liberou o rádio. O prazo só limita a espera do instalador, sem modificar
// o regulador, a validade das amostras ou o tempo do ensaio físico.
internal static class Startup
{
    internal const int VerifyMs=25000,LauncherSeconds=29;
    internal static Issue Check(Shared s,Sample? sample,bool focused,int pairs,int samples,
                                bool closed,long now,out bool ready)
    {
        ready=false;
        var snap=s.State;
        if(closed||s.Aborted||snap.Phase is Phase.Fault or Phase.SignalLost or Phase.Board)return Issue.Radio;
        if(snap.Phase==Phase.Hot||snap.Temp>=6500||sample?.TrialLimit==true)return Issue.Limit;
        if(samples>0&&!focused)return Issue.Sensor;
        if(!focused||pairs<3||sample==null||!sample.Fresh(now)||!s.Verified||
           snap.Phase!=Phase.Curve||snap.Temp<=0||now<snap.At||now-snap.At>1200)
            return Issue.None;
        ready=!s.Relay || (s.Forwarded>=3 && snap.Header>0 && snap.Guard is >=40 and <=100 && snap.Aim==snap.Requested && snap.Rpm is >=600 and <=2250 &&
               Math.Abs(snap.Pwm-snap.Requested)<=6);
        return Issue.None;
    }
}

internal sealed class Resident:ServiceBase
{
    readonly Shared shared=new();
    readonly CancellationTokenSource close=new();
    Engine? engine;
    Sensor? sensor;
    Task? pipe,editor;
    internal Resident()
    {
        ServiceName=Program.Name;
        AutoLog=false;
        CanStop=true;
        CanShutdown=true;
        CanPauseAndContinue=false;
        CanHandlePowerEvent=true;
    }
    protected override void OnStart(string[] args)
    {
        try
        {
            if(!Deployment.IsHere()||!Program.Admin())throw new InvalidOperationException("Instalação inválida.");
            var file=Path.Combine(Program.Home,"vinculo.json");
            var p=new Protocol(Binding.Load(file));
            shared.Relay=Receipt.Mode(file)??throw new InvalidDataException("A prova não corresponde a esta instalação.");
            var curves=CurveChannel.Open(shared);
            sensor=new Sensor();
            shared.Reader=sensor;
            engine=new(p,shared,()=>sensor.Latest,sensor.Retire);
            engine.Start(false);
            pipe=new Portal(shared,Portal.Name).Run(close.Token);
            editor=curves?.Run(close.Token);
            if(args is ["transferir"])
            {
                RequestAdditionalTime(Startup.LauncherSeconds*1000);
                long end=Time.Now+Startup.VerifyMs;
                while(Time.Now<end)
                {
                    var failure=Startup.Check(shared,sensor.Latest,sensor.Focused,sensor.Paired,
                        sensor.Readings,pipe.IsCompleted,Time.Now,out bool ready);
                    if(failure!=Issue.None)
                    {
                        ExitCode=0x20005300+(int)failure;
                        throw new IOException("O Núcleo recusou a transferência supervisionada.");
                    }
                    if(ready)
                    {
                        if(shared.Relay&&(editor==null||editor.IsCompleted||shared.CurveFallback))
                            throw new IOException("Edição de curva indisponível.");
                        return;
                    }
                    Thread.Sleep(125);
                }
                ExitCode=0x20005300+(int)Issue.Timing;
                throw new IOException("O Núcleo ainda não confirmou a curva.");
            }
        }
        catch
        {
            Finish();
            throw;
        }
    }
    protected override bool OnPowerEvent(PowerBroadcastStatus status)
    {
        // Se o SO ainda agenda o serviço, suspender as reduções de PWM.
        if(status is PowerBroadcastStatus.QuerySuspend or PowerBroadcastStatus.Suspend)
            shared.AppLost=true;
        if(status is PowerBroadcastStatus.ResumeAutomatic or PowerBroadcastStatus.ResumeSuspend
           or PowerBroadcastStatus.ResumeCritical)
            Interlocked.Exchange(ref shared.Wake,1);
        return true;
    }
    void Finish()
    {
        shared.End=true;
        close.Cancel();
        engine?.Close();
        sensor?.Dispose();
        try{pipe?.Wait(250);}catch{}
        try{editor?.Wait(250);}catch{}
    }
    protected override void OnShutdown()=>Finish();
    protected override void OnStop()=>Finish();
}

internal static class Pilot
{
    internal static void Require(bool good,string message)
    {
        if(!good)throw new InvalidOperationException(message);
    }
    internal static Issue Check(Shared s,Sample? sample,long now,bool before=false)
    {
        if(!s.Client||now-Interlocked.Read(ref s.LastClient) is <0 or >=1500)return Issue.Studio;
        if(sample==null||!sample.Fresh(now))return Issue.Sensor;
        if(before&&sample.TooWarm)return Issue.Warm;
        return sample.TrialLimit?Issue.Limit:Issue.None;
    }
    internal static bool Present(Shared s,Sample? sample,long now)=>Check(s,sample,now)==Issue.None;
    internal static void Ready(Shared s,Sample? sample,bool before=false)
    {
        var why=Check(s,sample,Time.Now,before);
        if(why==Issue.None)return;
        s.Remember(why);
        throw new InvalidOperationException("Condições diferentes das iniciais.");
    }
    internal static Issue Evidence(Shared s)
    {
        if(s.Cause!=Issue.None)return s.Cause;
        if(s.Error!=null)return Issue.Radio;
        if(s.Aborted)return Issue.Supervisor;
        if(s.Relay&&s.Forwarded<3)return Issue.Header;
        if(!s.Verified||s.High<3)return Issue.High;
        if(s.Reduced<3)return Issue.Reduced;
        if(s.Recovery<3)return Issue.Recover;
        if(s.State is not {Phase:Phase.Closing,Pct:100,Full:true,Temp:0,Rpm:>=1600 and <=2400})return Issue.Close;
        return Issue.None;
    }
    internal static bool Qualifies(Shared s)=>Evidence(s)==Issue.None;
    // Antes da troca, testar o leitor por um intervalo que cubra os
    // espaçamentos de ~32 s observados. O serviço anterior segue no rádio.
    internal static void ValidateReader(Shared s,Sensor sensor)
    {
        long start=Time.Now,clean=0;
        int opened=0,attempt=0,initial=0;
        while(Time.Now-start<44000)
        {
            var t=sensor.Latest;
            long now=Time.Now;
            s.State=new(Phase.Warming,now,t is not null&&t.Fresh(now)?(int)Math.Round(t.Celsius*100):0,
                        Rpm:0,Pwm:0,
                        Updates:sensor.Readings,Delay:sensor.LongestGap,Header:0);
            if(!s.Client||now-Interlocked.Read(ref s.LastClient) is <0 or >=1500)
            {s.Remember(Issue.Studio);break;}
            if((t!=null&&(!float.IsFinite(t.Celsius)||t.TooWarm))||sensor.LongestGap>900)
            {s.Remember(t?.TooWarm==true?Issue.Warm:Issue.Sensor);break;}
            if(sensor.Focused && sensor.Paired>=3 && t!=null && t.Fresh(now))
            {
                if(clean==0)
                {
                    clean=now;opened=sensor.Reopens;attempt=sensor.Qualifications;initial=sensor.Readings;
                }
                if(sensor.Reopens!=opened||sensor.Qualifications!=attempt)break;
                if(now-clean>=35500 && sensor.Readings-initial>=102 && sensor.PairError<=250)return;
            }
            else if(clean!=0||sensor.Readings>0&&!sensor.Focused)break;
            Thread.Sleep(125);
        }
        s.Remember(Issue.Sensor);
        throw new IOException("Leitura térmica isolada indisponível. Instalação interrompida.");
    }
    internal static void Warm(Shared s,Sensor sensor)
    {
        long start=Time.Now,good=0,last=0;
        int n=0;
        while(Time.Now-start<16500)
        {
            var t=sensor.Latest;
            long now=Time.Now;
            s.State=new(Phase.Warming,now,t is not null&&t.Fresh(now)?(int)Math.Round(t.Celsius*100):0);
            if(t is not null&&(!float.IsFinite(t.Celsius)||t.TooWarm))
            {
                s.Remember(float.IsFinite(t.Celsius)?Issue.Warm:Issue.Sensor);
                throw new InvalidOperationException("Temperatura inicial alta ou ausente.");
            }
            if(!Present(s,t,now)||t!.At<last||t.At-last>1200){good=0;n=0;}
            if(Present(s,t,now)&&sensor.Focused&&sensor.Paired>=3&&sensor.PairError<=250)
            {
                if(good==0)good=now;
                if(t!.At!=last){last=t.At;n++;}
                if(now-good>=5000&&n>=9)return;
            }
            Thread.Sleep(100);
        }
        var cause=Check(s,sensor.Latest,Time.Now);
        s.Remember(cause==Issue.None?Issue.Sensor:cause);
        throw new InvalidOperationException("Sensor ou janela do Studio indisponível.");
    }
    internal static void Free(Shared s)
    {
#if LUMEN_LAB
        if(s.Lab!=null)return;
#endif
        long start=Time.Now;
        while(true)
        {
            try{Inventory.Free();return;}
            catch(IOException) when(Time.Now-start<1500){Thread.Sleep(100);}
            catch{s.Remember(Issue.Owner);throw;}
        }
    }
    internal static int Test(Shared s,Sensor sensor,string file,ILease lease)
    {
        var binding=Binding.Load(file);
        var p=new Protocol(binding);
        if(lease is Upgrade && s.Mode==1 && s.Relay)
            p.Audit=s.Audit=new PassiveDiscovery(binding);
        var engine=new Engine(p,s,()=>sensor.Latest);
        long began=0;
        bool restored=false;
        var upgrade=lease as ITransfer;
        int transferResult=3;
        try
        {
            lease.Check();
            s.Reader=sensor;
            ValidateReader(s,sensor);
            lease.Begin(()=>{
                s.State=new(Phase.Transferring,Time.Now);
                Require(sensor.Focused&&sensor.Paired>=3,"Sensor alterado antes da troca.");
                Ready(s,sensor.Latest,true);
                began=Time.Now;
            });
            Free(s);
            Ready(s,sensor.Latest);
            if(Time.Now-began>=5200){s.Remember(Issue.Timing);throw new System.TimeoutException("Partida interrompida.");}
            s.State=new(Phase.Identifying,Time.Now);
            engine.Start(true);
            while(!engine.Done(125))
            {
                long now=Time.Now;
                var reason=!sensor.Focused?Issue.Sensor:Check(s,sensor.Latest,now);
                if(now-began>=34000 || reason!=Issue.None || s.State.At>0 && now-s.State.At>1550)
                {
                    s.Remember(reason!=Issue.None?reason:now-began>=34000?Issue.Timing:Issue.Radio);
                    s.Aborted=true;
                    break;
                }
            }
        }
        catch
        {
            s.Remember(began==0?Issue.Services:Issue.Supervisor);
            throw;
        }
        finally
        {
            bool closed=engine.Close();
            if(!closed){s.Remember(Issue.Close);s.Aborted=true;}
            s.Remember(Evidence(s));
            bool qualified=Qualifies(s);
            s.State=s.State with{Phase=Phase.Restoring,Still=false,Retained=false,At=Time.Now};
            if(upgrade!=null)
            {
                sensor.Dispose();
                if(!closed)closed=engine.Done(1200);
                if(closed)
                {
                    int result=transferResult=upgrade.Complete(qualified);
                    restored=result!=3;
                    qualified&=result==4;
                }
            }
            else restored=lease.Restore();
            s.Aborted|=!qualified;
            if(!restored)s.Result=3;
        }
        if(!restored)return 3;
        if(transferResult==6)return 6;
        if(s.Aborted)return 2;
        if(upgrade!=null)return 4;
        try{Receipt.Write(file,s.Relay);}catch{s.Remember(Issue.Receipt);throw;}
        return 1;
    }
}
