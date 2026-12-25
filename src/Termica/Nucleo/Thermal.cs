using Lumen.Thermal;
using System.Diagnostics;
namespace Nucleo;

internal sealed record Sample(float Celsius,long At,long End)
{
    internal long Since {get;init;}
    internal int Trip {get;init;}=80;
    internal bool Hot=>Celsius>=Trip;
    internal int Release=>Trip-2;
    internal bool TrialLimit=>Celsius>=Math.Min(65,Trip);
    internal bool TooWarm=>Celsius>=Math.Min(57,Trip-2);
    internal bool Fresh(long now)=>Trip is >=55 and <=80 && float.IsFinite(Celsius) && Celsius is >=5 and <=115 &&
        At>0 && At<=End && End<=now && now-At<=1200 && End-At<=900;
}

internal sealed class Sensor:IDisposable
{
    readonly ManualResetEventSlim stop=new();
    readonly Thread worker;
    internal volatile Sample? Latest;
    internal readonly Peaks Peaks=new();
    internal volatile int FreshRetries,RecoveredReads;
    internal volatile bool Focused;
    internal volatile int Paired,PairError,LongestGap,Readings;
    internal int Qualifications,Switches,Backups,Reopens,Gaps;
    int disposed;
    internal void Retire()=>stop.Set();
    readonly Func<ITemperature> open;
    internal volatile string Vendor="",Label="";
    internal volatile int Trip;
    internal volatile int ReferenceCount,DirectCount,LastFailure;
    internal Sensor(Func<ITemperature>? source=null)
    {
        open=source??(()=>new SensorSet());
        worker=new Thread(Read){IsBackground=true,Name="SL · sensor da CPU"};
        worker.Start();
    }
    void Read()
    {
        Scheduling.FavorCurrent();
        // No boot, o serviço pode iniciar antes do driver do sensor.
        // Tentar novamente com intervalos crescentes é independente do rádio.
        int attempt=0;
        while(!stop.IsSet)
        {
            Capture();
            if(stop.IsSet)return;
            Interlocked.Increment(ref Reopens);
            if(attempt<7)attempt++;
            if(stop.Wait(attempt switch{1=>500,2=>1200,3=>2400,4=>5000,5=>10000,6=>30000,_=>60000}))return;
        }
    }
    void Capture()
    {
        // Espera progressiva, com no máximo uma reabertura por minuto após a partida.
        ITemperature? pc=null;
        Focused=false;Paired=0;PairError=0;LongestGap=0;Readings=0;
        try
        {
            pc=open();
            var host=pc.Identity;
            int trip=pc.Trip;
            if(!host.Valid||!Plan.Allowed(host.VendorId,pc.Label)||trip is <55 or >80)
                throw new InvalidDataException("Identificação térmica inválida.");
            Vendor=host.VendorId;
            Label=pc.Label;
            Trip=trip;
            float? ReadCurrent()
            {
                if(ReferenceCount<int.MaxValue)ReferenceCount++;
                return pc.Read();
            }
            IProbe? direct=null;
            float? ReadProbe()
            {
                if(DirectCount<int.MaxValue)DirectCount++;
                return direct!.Read();
            }
            var schedule=new Qualification();
            var chain=new Continuity();
            long prev=0;
            void Publish(Sample sample)
            {
                sample=chain.Stamp(sample with{Trip=trip});
                // Sem três pares válidos, uma temperatura baixa nunca autoriza
                // a redução. Picos e dados inválidos seguem para a proteção.
                if(!Focused&&sample.Fresh(sample.End)&&!sample.Hot)
                {
                    Latest=null;
                    return;
                }
                if(prev>0&&sample.Since>prev)Interlocked.Increment(ref Gaps);
                if(prev>0)LongestGap=Math.Max(LongestGap,(int)Math.Clamp(sample.At-prev,0,1000000));
                prev=sample.At;
                Peaks.Record(sample);
                Latest=sample;
                if(Readings<int.MaxValue)Readings++;
            }
            void Withdraw()
            {
                Focused=false;Paired=0;PairError=0;Latest=null;
                var old=direct;
                direct=null;
                try{old?.Dispose();}catch{}
                schedule.Later(Time.Now);
            }
            bool Qualify()
            {
                Interlocked.Increment(ref Qualifications);
                var fit=new Comparison();
                try
                {
                    direct=pc.Dedicated();
                    for(int i=0;i<7&&!fit.Ready&&!stop.IsSet;i++)
                    {
                        if(i!=0&&stop.Wait(90))return false;
                        long start=Time.Now;
                        var baseline=ReadCurrent();
                        float? probe;
                        try{probe=ReadProbe();}
                        catch
                        {
                            if(baseline.HasValue)Publish(new(baseline.Value,start,Time.Now));
                            throw;
                        }
                        long end=Time.Now;
                        LastFailure=!Plan.Valid(baseline)?2:!Plan.Valid(probe)?3:end-start>250?4:
                            Math.Abs(baseline!.Value-probe!.Value)>2.5?5:0;
                        var evidence=Qualification.Witness(baseline,probe,start,end);
                        if(evidence!=null)
                        {
                            // Não contar comparações na cadência usada pelo instalador.
                            // Registrar picos durante a qualificação, inclusive sem troca.
                            Peaks.Record(evidence with{Trip=trip});
                            if(Readings!=0||!evidence.Fresh(end)||evidence.Celsius>=Math.Min(70,trip))Publish(evidence);
                        }
                        if(probe>=Math.Min(70,trip)&&Qualification.Valid(probe)&&!Qualification.Valid(baseline))
                            Peaks.Record(new(probe.Value,start,end){Trip=trip});
                        if(baseline>=Math.Min(70,trip)||probe>=Math.Min(70,trip)||baseline.HasValue&&!Qualification.Valid(baseline)||
                           probe.HasValue&&!Qualification.Valid(probe)||end-start>250)break;
                        if(!fit.Add(baseline,probe,end-start))fit=new();
                    }
                    if(!fit.Ready||stop.IsSet)return false;
                    Paired=fit.Pairs;
                    PairError=(int)Math.Round(fit.Difference*100);
                    schedule.Passed();
                    Interlocked.Increment(ref Switches);
                    Focused=true;
                    return true;
                }
                catch{LastFailure=6;return false;}
            }
            try
            {
                var general=new SensorRead(()=>Time.Now,ReadCurrent,ms=>stop.Wait(ms));
                var dedicated=new SensorRead(()=>Time.Now,ReadProbe,ms=>stop.Wait(ms));
                int missed=0,broken=0;
                long identical=-1;
                float last=float.NaN;
                while(!stop.IsSet)
                {
                    if(!Focused&&schedule.Due(Time.Now)&&!Qualify())Withdraw();
                    if(stop.IsSet)return;
                    Sample? sample=null;
                    if(Focused)
                    {
                        try{sample=dedicated.Take();}
                        catch{Withdraw();}
                        if(sample==null)
                        {
                            // Só em ausência. Nunca filtrar um pico, zero ou NaN.
                            if(Focused&&++missed>=3)Withdraw();
                            if(stop.IsSet)return;
                            Interlocked.Increment(ref Backups);
                            sample=general.Take();
                        }
                        else if(!sample.Fresh(sample.End))
                        {
                            Publish(sample);
                            Withdraw();
                            continue;
                        }
                        else missed=0;
                    }
                    else sample=general.Take();
                    if(sample!=null)Publish(sample);
                    if(sample==null||!sample.Fresh(sample.End))
                    {
                        // Uma biblioteca aberta também pode perder acesso ao driver.
                        // Refazer a aquisição, não só a comparação, após falhas repetidas.
                        if(++broken>=10)throw new IOException("Sensor sem leituras válidas.");
                    }
                    else
                    {
                        broken=0;
                        if(last!=sample.Celsius){last=sample.Celsius;identical=sample.At;}
                        else if(identical>=0&&sample.At-identical>50000)
                            throw new IOException("Temperatura sem variação. Renovar os leitores.");
                    }
                    FreshRetries=general.Retries+dedicated.Retries;
                    RecoveredReads=general.Recovered+dedicated.Recovered;
                    if(stop.Wait(Focused?300:445))return;
                }
            }
            finally{direct?.Dispose();}
        }
        catch{Latest=null;Focused=false;Paired=0;if(LastFailure==0)LastFailure=1;}
        finally{try{pc?.Dispose();}catch{}}
    }
    public void Dispose()
    {
        if(Interlocked.Exchange(ref disposed,1)!=0)return;
        stop.Set();
        if(worker.Join(1050))stop.Dispose();
    }
}

internal enum Phase:byte {Waiting,Identifying,Starting,Curve,SensorLost,SignalLost,Hot,Fault,Released,Closing,Board,Warming,Transferring,Restoring,Protecting}
internal readonly record struct Motor(int Pct,Phase Phase,bool Confirmed,int Exact=0)
{
    internal int Raw=>Exact>0?Exact:Protocol.Duty(Pct);
    internal bool Ready=>Phase==Phase.Curve;
}
internal sealed class Regulator(bool relay=false,Progressive? progress=null,MotorReturn? watch=null)
{
    readonly Motherboard? board=relay?new():null;
    internal int Header=>board?.Raw??0;
    readonly Progressive thermal=progress??new();
    internal int Guard=>board!=null?thermal.Percent:0;
    internal int Requested=>Progressive.Combined(Header,Guard);
    internal byte CpuLow {get;private set;}
    internal byte CpuHigh {get;private set;}
    void Timing(Feedback report)
    {
        if(report.Header<0)return; // firmware não é uma amostra de PWM
        CpuLow=report.Low;
        CpuHigh=report.High;
    }
    internal byte SensorGap {get;private set;}
    internal bool HeaderMissing=>relay&&board!.Count<3;
    internal void RecordBoard(Feedback frame,long at)
    {
        if(board==null||frame.Header is <=0 or >255||at<=0)
            throw new InvalidDataException("Leitura do CPU_FAN inválida.");
        board.Update(at,frame,true);
        Timing(frame);
    }
    int highCount,expected,rpmBeforeRise;
    long first=-1,last=-1,holdUntil,badEcho=-1,lowRpm=-1,lastChange=-1,lastSample=-1,healthy=-1;
    float previous=float.NaN;
    double level=100;
    bool started,overheat,signalFault,sensorFault;
    Phase latched=Phase.Waiting;
    Motor Fault(MotorCause reason,long now)
    {
        latched=Phase.Fault;
        watch?.Arm(reason,now);
        return Full(Phase.Fault,now);
    }
    internal bool CanRecheck=>watch?.Ready==true;
    internal void Recheck(long now,Sample? current)
    {
        if(watch==null||signalFault||highCount<3||!watch.Confirm(now,current))return;
        latched=Phase.Waiting;
        badEcho=lowRpm=-1;
        started=true;
        lastSample=current!.At;
        previous=current.Celsius;
        lastChange=now;
        // A identificação só libera a revalidação normal. A próxima redução
        // ainda exige dez segundos estáveis, novos ecos, PWM e temperatura.
        Pause();
        thermal.Recover(now);
    }
    internal static int Target(float c)
    {
        if(!float.IsFinite(c)||c is <5 or >=70)return 100;
        if(c<=40)return 60;
        return (int)Math.Ceiling(c<=55?60+(double)c-40:75+((double)c-55)*25/15);
    }
    internal void Lost(){watch?.Break();thermal.Interrupt();signalFault=true;highCount=0;}
    internal void Pause(){thermal.Interrupt();sensorFault=true;healthy=-1;highCount=0;}
    internal void Revalidated()
    {
        if(!signalFault||highCount<3)return;
        signalFault=false;
        Pause();
    }
    Motor Full(Phase p,long now)
    {
        thermal.Interrupt();
        level=100;holdUntil=now+5000;expected=255;
        return new(100,p,highCount>=3);
    }
    internal Motor Step(long now,Sample? t,Feedback r,bool fresh,long lastRx,bool stopped=false,bool clientFault=false,bool holdDuty=false,FanCurve? policy=null)
    {
        if(first<0){first=now;lastChange=now;holdUntil=now+5000;}
        long dt=last<0?0:now-last;
        last=now;
        bool signal=board?.Update(now,r,fresh)??true;
        if(board!=null&&fresh)Timing(r);
        if(dt is <0 or >1200 || now<lastRx||now-lastRx>1200)Lost();
        if(fresh && expected==255 && r.Pwm>=250 && r.Rpm is >=1600 and <=2400)highCount++;
        else if(fresh || now-lastRx>1200)highCount=0;
        if(stopped)return Full(Phase.Closing,now);
        if(board!=null&&t!=null&&t.Fresh(now)&&t.Hot)
            thermal.Heat(now);
        if(signalFault)return Full(Phase.SignalLost,now);
        if(watch is {Pending:not MotorCause.None})
        {
            watch.Observe(now,t,r,fresh&&signal&&!holdDuty&&!clientFault&&highCount>=3);
            return Full(Phase.Fault,now);
        }
        if(latched!=Phase.Waiting)return Full(latched,now);
        if(!started)
        {
            if(highCount>=3&&now-first>=2000&&signal)started=true;
            else if(now-first>8000)return Fault(MotorCause.Start,now);
        }
        if(started)
        {
            if(Math.Abs(r.Pwm-expected)>14)
            {
                if(badEcho<0)badEcho=now;
                if(now-badEcho>=2500)return Fault(MotorCause.Echo,now);
            }
            else badEcho=-1;
            if(r.Rpm<(expected>=250?1500:relay?600:750)||r.Rpm>2400)
            {
                if(lowRpm<0){lowRpm=now;rpmBeforeRise=r.Rpm;}
                // Um novo máximo pode ser confirmado pelo PWM antes que o
                // rotor alcance a faixa esperada. Só reconhecer aceleração
                // com aumento real das RPM e PWM já em máxima potência.
                // Durante todo esse intervalo a redução permanece bloqueada.
                bool rising=expected==255&&r.Pwm>=250&&r.Rpm>=900&&r.Rpm>=rpmBeforeRise+75;
                if(now-lowRpm>=(rising?4100:3000) || r.Rpm is <500 or >2400)
                    return Fault(r.Rpm is <500 or >2400?MotorCause.Range:MotorCause.Rotation,now);
            }
            else lowRpm=-1;
        }
        if(t is null || !t.Fresh(now) || t.At<lastSample || !signal&&(started||now-first>=3200))
        {
            healthy=-1;sensorFault=true;
            return Full(Phase.SensorLost,now);
        }
        if(Continuity.Missed(t,lastSample)){SensorGap=12;sensorFault=true;healthy=-1;}
        lastSample=t.At;
        if(t.Celsius!=previous)
        {
            previous=t.Celsius;
            lastChange=now;
        }
        if(t.Hot)
        {
            // A temperatura sozinha não é uma falha permanente de PWM ou RPM.
            // O retorno validado continua sendo exigido mesmo durante o pico.
            if(board==null){overheat=true;return Full(Phase.Hot,now);}
            if(sensorFault||clientFault)healthy=-1;
            expected=255;
            return new(100,Phase.Hot,highCount>=3);
        }
        if(clientFault)
        {
            // O cliente deixou de enviar mensagens enquanto conectado. Não
            // depender do timeout do pipe nem reiniciar a contagem de ecos.
            sensorFault=true;healthy=-1;
            return Full(Phase.Protecting,now);
        }
        if(now-lastChange>=45000)
        {
            // Uma sequência idêntica por muito tempo é suspeita. Esperar
            // mudança real, leituras recentes e confirmação do máximo.
            SensorGap=13;
            Pause();
            return Full(Phase.SensorLost,now);
        }
        if(sensorFault)
        {
            if(healthy<0)healthy=now;
            // Durante o boot pode não haver medição antes da abertura do
            // PawnIO. Sem dez segundos de amostras e eco do máximo não reduzir.
            if(now-healthy<10000 || highCount<3 || !fresh || now-lastChange>9000)return Full(Phase.SensorLost,now);
            sensorFault=false;
            SensorGap=0;
        }
        if(!started)return Full(Phase.Starting,now);
        if(board!=null)
        {
            bool allowFall=fresh&&!holdDuty&&lowRpm<0&&badEcho<0;
            // Uma retenção de partida não pode consumir a rampa por baixo
            // de um pedido obrigatório de 100% após reconectar.
            if(now>=holdUntil||thermal.Stage==0)
                thermal.Update(now,t,allowFall,highCount>=3,policy??FanCurve.Default,expected,Header);
            if(now<holdUntil)return new(100,Phase.Curve,highCount>=3,expected=255);
            int raw=Requested;
            if(!allowFall)raw=Math.Max(expected,raw);
            expected=raw;
            return new(Motherboard.Percent(raw),Phase.Curve,highCount>=3,raw);
        }
        // Modo antigo sem CPU_FAN mantém a política anterior.
        if(t.Celsius>=70)overheat=true;
        if(t.Celsius<=Math.Min(65,t.Release))overheat=false;
        int target=overheat?100:Target(t.Celsius);
        if(target>=level){level=target;holdUntil=now+5000;}
        else if(fresh&&now>=holdUntil&&badEcho<0&&lowRpm<0)level=Math.Max(target,level-.003*Math.Min(1000,dt));
        int pct=(int)Math.Ceiling(level);
        expected=Protocol.Duty(pct);
        return new(pct,Phase.Curve,highCount>=3);
    }
}

internal sealed record Snapshot(Phase Phase,long At,int Temp=0,int Rpm=0,int Pwm=0,int Pct=0,
    bool Full=false,int Scenes=0,int Frames=0,int Delay=0,bool Paused=false,byte[]? Preview=null,
    int Updates=0,int Distinct=0,bool Still=false,bool Retained=false,int Header=0,int Submitted=0,LightMetrics Light=default,FeedbackLog RadioStats=default,
    int Aim=0,int Guard=0,byte CpuLow=0,byte CpuHigh=0,
    FanCurve? Policy=null,byte Stage=0,byte Remaining=0)
{
    internal int Requested=>Progressive.Combined(Header,Guard);
}
internal sealed record Input(long At,byte[] Data,long Series);

// O primeiro motivo da interrupção permanece disponível durante a devolução.
// Os números são parte do contrato local do Studio. Nunca enviar texto de exceções.
internal enum Issue:byte
{
    None=0,
    Sensor=1,
    Warm=2,
    Limit=3,
    Studio=4,
    Services=5,
    Owner=6,
    Timing=7,
    Identity=8,
    Board=9,
    Radio=10,
    Power=11,
    High=12,
    Reduced=13,
    Recover=14,
    Close=15,
    Setup=16,
    Receipt=17,
    Supervisor=18,
    Other=19,
    BoardHandover=20,
    Header=21
}

internal sealed class Shared
{
    internal PassiveDiscovery? Audit;
#if LUMEN_LAB
    internal Func<IRadio>? Lab;
#endif
    internal volatile FanCurve Policy=FanCurve.Default;
    internal volatile bool CurveFallback;
    // A redução pós-pico sobrevive à reabertura do rádio na mesma sessão.
    internal readonly Progressive Progress=new();
    internal readonly MotorReturn Return=new();
    internal readonly RxLog Receiver=new();
    int reason;
    internal Issue Cause=>(Issue)Volatile.Read(ref reason);
    internal void Remember(Issue value)
    {
        if(value!=Issue.None && Mode is 1 or 3)Interlocked.CompareExchange(ref reason,(int)value,0);
    }
    internal volatile Input? Latest;
    internal volatile Snapshot State=new(Phase.Waiting,0);
    internal volatile bool Client;
    internal volatile bool EverConnected;
    internal volatile bool BeforeStudio;
    internal volatile int Waking;
    internal volatile ReturnLoss Loss;
    internal long FirstCurve;
    internal void OnCurve(long at)
    {
        if(FirstCurve==0)
        {
            BeforeStudio=!EverConnected&&!Client;
            Interlocked.Exchange(ref FirstCurve,at);
        }
        if(Waking==1)Waking=2;
    }
    internal volatile bool AppLost;
    internal int ResumeLight,Wake;
    internal bool Relay;
    internal int Forwarded;
    internal byte Mode; // 0 serviço, 1 ensaio autolimitado, 2 simulação, 3 migração
    internal volatile int Result;
    internal volatile bool End;
    internal volatile bool Verified;
    internal volatile bool Aborted;
    internal volatile bool Recovering;
    internal volatile int LcdFrames;
    internal volatile int LcdResponses;
    internal Sensor? Reader;
    internal volatile byte LastGap;
    internal long LastClient;
    internal volatile string? Error;
    internal int High,Reduced,Recovery;
}

// O rádio publica uma cena de cada vez em ritmo próprio. A lista guarda
// somente identificadores e prévias recentes, nunca uma fila a reproduzir.
internal sealed class Colors(Protocol p,Shared shared,Func<long>? clock=null)
{
    internal const int Limit=6;
    internal const int ResponseMs=1800;
    readonly record struct Transfer(uint Key,int Count,byte[] Preview,long At,bool Retained,int Run=0);
    readonly List<Transfer> flight=new(Limit);
    Transfer? last;
    long sent,series=-1;
    uint baseline;
    int delay,scenes,frames,submitted,distinct;
    bool paused,uncertain;
    // Janela curta de IDs nossos que o RX já ultrapassou. Não são provas de envio.
    readonly (uint Key,long Until)[] seenRecently=new (uint,long)[8];
    readonly MotionLog log=new();
    // A fan pode reportar o efeito de fábrica (0 ou 1) enquanto troca
    // de animação. Isso não é uma confirmação nem um ID de outra cena.
    const int Grace=3000;
    int zero,one,evicted,recovered,low,high,longest,gated,noInput,busy;
    int changes,batches,echoes,attempts;
    long firstWrite,lastWrite,lastEcho=-1;
    bool awaiting;
    bool CanReplace(long now)
    {
        if(!shared.Verified||shared.Mode!=0||!shared.Relay||!shared.Client||
           lastEcho<0||now-lastEcho is <0 or >=Grace||attempts>=12||uncertain||
           !log.Active||flight.Count!=Limit||shared.Latest is not Input x||
           x.Data.Length!=Protocol.Size*Protocol.Frames||now-x.At is <0 or >175)return false;
        foreach(var f in flight)
            if(f.Count!=Protocol.Frames||f.Retained||f.Run!=log.Run)return false;
        return true;
    }
    void CountDefault(uint id)
    {
        if(id==0)zero++;else one++;
        awaiting=true;
    }
    internal void Gated(long now){if(Moving(now))gated++;}
    FeedbackLog Stats()=>new(zero,one,evicted,recovered,low,high,longest,gated,noInput,busy,
        changes,batches,echoes,attempts,firstWrite,lastWrite);
    int cursor,reordered,unexpected,resyncs,pauses,skipped;
    int overruns;
    uint sceneBeforeTimeout;
    long missedAt;
    long unsureAt=-1;
    LightStop reason;
    internal int InFlight=>flight.Count;
    internal bool Moving(long now)=>!paused&&shared.Client&&shared.Latest is Input x&&
        x.Data.Length>Protocol.Size&&now-x.At is >=0 and <=550;
    bool Recent(uint key,long now)
    {
        foreach(var item in seenRecently)
            if(item.Key==key&&item.Until>=now&&item.Until!=0)return true;
        return false;
    }
    void Remember(uint key,long now)
    {
        seenRecently[cursor]=(key,now+ResponseMs);
        cursor=(cursor+1)%seenRecently.Length;
    }
    void Suspend(LightStop why)
    {
        paused=true;
        reason=why;
        pauses++;
        log.Active=false;
        flight.Clear();
    }
    void Unknown(uint id,long now)
    {
        unexpected++;
        if(id<0x80000000)low++;else high++;
        if(!uncertain)unsureAt=now;
        uncertain=true;
        if(now<unsureAt||now-unsureAt>=ResponseMs||
           (flight.Count!=0&&now-flight[0].At>ResponseMs))Suspend(LightStop.Foreign);
    }
    internal void Observe(in Feedback r,long now)
    {
        if(paused)return;
        // Um lote cortado não tem confirmação. Só aceitar um NOVO lote depois
        // de uma leitura completa em que a cena anterior permaneça reconhecível.
        if(missedAt!=0)
        {
            bool known=r.Scene==sceneBeforeTimeout||last?.Key==r.Scene;
            for(int i=0;!known&&i<flight.Count;i++)known=flight[i].Key==r.Scene;
            if(!known||now<missedAt||now-missedAt>950)
            {
                Suspend(!known&&r.Scene>1?LightStop.Foreign:LightStop.TransferDeadline);
                return;
            }
            missedAt=0;
        }
        if(flight.Count==0)
        {
            if(last is not Transfer settled||r.Scene==settled.Key){uncertain=false;return;}
            // Um retorno atrasado não revoga uma cena confirmada. Reter as
            // escritas se persistir, sem declarar a prévia errada como estável.
            if(Recent(r.Scene,now))
            {
                reordered++;
                if(!uncertain)unsureAt=now;
                uncertain=true;
                if(now-unsureAt>=ResponseMs)Suspend(LightStop.LateEcho);
            }
            else if(r.Scene<=1)
            {
                CountDefault(r.Scene);
                if(!uncertain)unsureAt=now;
                uncertain=true;
                if(now-unsureAt>=ResponseMs)Suspend(LightStop.NoEcho);
            }
            else Unknown(r.Scene,now);
            return;
        }
        int pos=-1;
        for(int i=0;i<flight.Count;i++)
            if(r.Scene==flight[i].Key){pos=i;break;}
        if(pos<0)
        {
            if(flight[0].Retained){Suspend(LightStop.RetainedChanged);return;}
            if(r.Scene<=1)
            {
                if(r.Scene!=baseline||last!=null)CountDefault(r.Scene);
            }
            else if(r.Scene!=baseline)
            {
                if(!Recent(r.Scene,now)){Unknown(r.Scene,now);return;}
                reordered++;
            }
            uncertain=false;
            long elapsed=now-flight[0].At;
            if(elapsed<0)Suspend(LightStop.BadClock);
            else if(elapsed>ResponseMs||(attempts>Limit&&lastEcho>=0&&now-lastEcho>=Grace))
                Suspend(LightStop.NoEcho);
            return;
        }
        var ack=flight[pos];
        if(now<ack.At){Suspend(LightStop.BadClock);return;}
        if(now-ack.At>ResponseMs){Suspend(LightStop.LateEcho);return;}
        if(last is Transfer previous)Remember(previous.Key,now);
        for(int i=0;i<pos;i++)Remember(flight[i].Key,now);
        if(ack.Count==Protocol.Frames)
        {
            if(ack.Run==log.Run)log.Echoes++;
            echoes++;
            if(lastEcho>=0&&log.Active&&ack.Run==log.Run&&now>=lastEcho)
                longest=Math.Max(longest,(int)Math.Min(int.MaxValue,now-lastEcho));
        }
        if(awaiting||attempts>Limit)recovered++;
        awaiting=false;
        attempts=0;
        lastEcho=now;
        // O eco de B não prova que A também apareceu. Contar apenas B.
        flight.RemoveRange(0,pos+1);
        baseline=ack.Key;
        uncertain=false;
        last=ack;
        delay=ack.Retained?0:(int)(now-ack.At);
        if(!ack.Retained){scenes++;frames+=ack.Count;}
        Span<int> seen=stackalloc int[40];
        int n=0;
        var px=ack.Preview;
        for(int i=0;i<120;i+=3)
        {
            int color=px[i]*65536+px[i+1]*256+px[i+2];
            if(!seen[..n].Contains(color))seen[n++]=color;
        }
        distinct=Math.Max(distinct,n);
    }
    internal void Resume(bool safe)
    {
        if(Interlocked.Exchange(ref shared.ResumeLight,0)==0||!safe||!paused||!shared.Client)return;
        last=null;
        flight.Clear();
        series=-1;
        Array.Clear(seenRecently);
        unsureAt=-1;
        attempts=0;lastEcho=-1;awaiting=false;
        reason=LightStop.None;
        missedAt=0;overruns=0;
        paused=uncertain=false;
    }
    internal Snapshot Decorate(Snapshot s,bool fresh=false,long next=0)
    {
        bool stable=fresh&&!uncertain&&last is {Count:1}&&flight.Count==0&&!paused&&s.Phase==Phase.Curve;
        bool retained=last is {Retained:true};
        if(!shared.Client||s.Phase!=Phase.Curve||s.At-sent>1000&&shared.Latest is not {Data.Length:>Protocol.Size})
            log.Active=false;
        var metrics=new LightMetrics(reason,log.Active,uncertain,flight.Count,reordered,unexpected,
            resyncs,log.MaxWrite,log.SentAge,pauses,log.Batches,log.First,log.Last,next,log.Run,
            log.Changes,log.Worst16,log.MaxGap,log.Echoes,skipped);
        return s with{Scenes=scenes,Frames=frames,Submitted=submitted,Delay=delay,Paused=paused,
            Preview=retained&&!stable?null:last?.Preview,Distinct=distinct,Still=stable,Retained=stable&&retained,Light=metrics,RadioStats=Stats()};
    }
    internal void TrySend(IRadio radio,Feedback r,long now,long until=long.MaxValue,CancellationToken cancel=default)
    {
        if(paused||uncertain||missedAt!=0)return;
        if(flight.Count>=Limit&&!CanReplace(now)){if(Moving(now))busy++;return;}
        Input? next=shared.Latest;
        if(next==null||!shared.Client||now<next.At||now-next.At>(next.Data.Length==Protocol.Size?1200:175))
        {
            // Leitura e escrita do rádio podem atravessar uma publicação. Um lote
            // atrasado mantém o ritmo, mas não é reenviado como conteúdo atual.
            if(shared.Client&&next is not null&&next.Data.Length>Protocol.Size&&
                    (now<next.At||now-next.At<=550)){if(next.Series!=series)skipped++;return;}
            if(flight.Count>0||last is not Transfer known||known.Count<=1||now-sent<300)return;
            next=new(now,known.Preview,series);
        }
        else if(next.Series==series){if(Moving(now))noInput++;return;}
        if(flight.Count>0)
        {
            // Uma animação pode suceder uma cena fixa ainda sem eco. Continua
            // valendo o limite de seis escritas e o prazo do lote mais antigo.
            if(flight[0].Retained||flight[^1].Count==1&&next.Data.Length==Protocol.Size||
                now-sent<190||now-flight[0].At>ResponseMs)return;
        }
        try
        {
            int count=next.Data.Length/Protocol.Size;
            if(count>1&&radio is IColorClock sync&&sync.Due)
            {
                // A releitura do relógio nunca pode gastar o prazo de um lote.
                try{sync.Refresh();resyncs++;}
                catch{Suspend(LightStop.Recalibration);return;}
                long live=clock?.Invoke()??now;
                // Incluí-la no orçamento da leitura. Se não sobrar tempo para
                // iniciar o RGB, largar o lote antes do primeiro byte.
                if(live<now||live>=until||live-next.At>175||!shared.Client||
                   shared.End||cancel.IsCancellationRequested||Volatile.Read(ref shared.Wake)!=0||
                   !ReferenceEquals(next,shared.Latest)){skipped++;return;}
                now=live;
            }
            var scene=p.Colors(next.Data,radio.Clock.Index(now+104,count));
            if(scene.Key==r.Scene)
            {
                if(flight.Count!=0)return;
                series=next.Series;
                if(last!=null&&last.Value.Key==scene.Key)return;
                if(count==1&&last==null)
                {
                    sent=now;baseline=r.Scene;
                    flight.Add(new(scene.Key,1,scene.Preview,now,true));
                }
                return;
            }
            // Não enfileirar uma repetição de um identificador ainda pendente.
            for(int i=0;i<flight.Count;i++)if(flight[i].Key==scene.Key)return;
            if(flight.Count==0)baseline=r.Scene;
            sent=now;
            series=next.Series;
            if(!radio.Paint(scene))
            {
                // O limite USB continua o mesmo. Nunca terminar o fragmento,
                // repetir a sequência vencida ou contar o envio como aceito.
                // A decisão de giro precede todo retorno a este ponto.
                skipped++;
                if(shared.Mode==0&&shared.Verified&&shared.Client&&!shared.End&&!shared.Aborted&&
                   !cancel.IsCancellationRequested&&Volatile.Read(ref shared.Wake)==0&&
                   count==Protocol.Frames&&now>0&&++overruns<=2)
                {
                    sceneBeforeTimeout=r.Scene;missedAt=now;
                    return;
                }
                Suspend(LightStop.TransferDeadline);return;
            }
            overruns=0;
            long end=clock?.Invoke()??now;
            int priorChanges=log.Active?log.Changes:0;
            log.Record(next.Data,now,end,next.At);
            if(count==Protocol.Frames)
            {
                if(batches++==0)firstWrite=end;
                lastWrite=end;
                changes+=log.Changes-priorChanges;
            }
            if(flight.Count==Limit)
            {
                // Só há uma transmissão de luz por ciclo. Retirar o lote mais
                // antigo não cria eco fictício nem retransmite uma imagem antiga.
                Remember(flight[0].Key,now);
                flight.RemoveAt(0);
                evicted++;
            }
            attempts++;
            flight.Add(new(scene.Key,count,scene.Preview,now,false,log.Run));
            submitted+=count;
        }
        catch{Suspend(LightStop.Transport);}
    }
}

internal sealed class Control(Protocol protocol,Shared shared,Func<Sample?> sensor,Func<IRadio> open,
    Action owner,Func<long> clock,Action<int> wait,bool trial=false)
{
    // Uma lacuna curta pode ter uma última consulta dentro do orçamento
    // anterior. Somente com uma medição nova da CPU desde o último eco,
    // frio e estável, sem necessidade de acelerar. Nunca enviar PWM às cegas.
    internal static bool ExtraRead(Shared state,Snapshot prior,Sample? t,long now,
                                   long lastRx,long cycle,long headerAt,CancellationToken cancel)
        =>RxWindow.Safe(state,prior,t,now,lastRx,cycle,cancel)&&
          now-cycle<=225&&now-lastRx<=675&&headerAt>0&&now-headerAt is >=0 and <=950&&
          t!.At>=lastRx&&now-t.At<=375&&!t.TooWarm&&prior.Temp<5700&&
          t.Celsius*100<=prior.Temp+150&&prior.Pct is >=40 and <=85&&
          prior.Aim>=Progressive.Combined(prior.Header,state.Policy.At(t.Celsius))&&
          state.Progress.Stage==0;
    Feedback Recheck(IRadio dev,RxWindow window,uint previous,long lastRx,long cycle,Snapshot prior,
                     long headerAt,CancellationToken cancel,ref int tries)
    {
        void Check(int ms)
        {
            long age=clock()-cycle;
            if(age<0||age>ms||shared.End||cancel.IsCancellationRequested||
                Volatile.Read(ref shared.Wake)!=0)
                throw new IOException("Janela de recuperação do rádio encerrada.");
        }
        if(cycle-lastRx is <0 or >700)throw new IOException("Retorno anterior expirado.");
        Check(300);
        owner();
        Check(300);
        Feedback r;
        try
        {
            try{r=window.Query(dev);}
            catch(TimeoutException) when(shared.Relay&&shared.Mode==0)
            {
                var t=sensor();
                if(!ExtraRead(shared,prior,t,clock(),lastRx,cycle,headerAt,cancel))throw;
                owner();
                t=sensor();
                if(!ExtraRead(shared,prior,t,clock(),lastRx,cycle,headerAt,cancel))throw;
                tries=2;
                r=window.Query(dev);
            }
        }
        catch(TimeoutException)
        {
            Check(450);
            shared.State=new(Phase.SignalLost,clock());
            shared.Latest=null;
            shared.Verified=false;
            ReturnProtection.LastRequest(dev,shared,prior,cycle,lastRx,owner,clock,cancel);
            throw;
        }
        Check(450);
        // Read já conferiu IDs, tipo, canal, posição, pares, quantidade e cabo.
        if(unchecked(r.Tick-previous) is 0 or >=16000||r.Rpm is <0 or >2400)
            throw new InvalidDataException("A SL não avançou após a pausa.");
        dev.Identify();
        owner();
        Check(600);
        return r;
    }
    internal void Run(CancellationToken cancel)
    {
        using var dev=open();
        var watch=!trial&&shared.Mode==0&&shared.Relay?shared.Return:null;
        watch?.Break();
        var curve=new Regulator(shared.Relay,shared.Progress,watch);
        var window=new RxWindow(shared,sensor,clock,wait,owner);
        var lights=new Colors(protocol,shared,clock);
        int steps=0,pct=-1,previousDuty=-1,events=0,previousPeriod=-1;
        long due=0;
        uint tick=0;
        long lastRx=0,headerAt=0,power=-1000,beat=-1000,check=-1000,start=clock();
        bool permitted=false,release=false,recover=false,clientInterrupted=false,advanced=false;
        if(shared.Recovering){curve.Pause();shared.Recovering=false;}
        Phase phase=Phase.Identifying;
        while(!cancel.IsCancellationRequested)
        {
            if(!trial&&Interlocked.Exchange(ref shared.Wake,0)!=0)
            {
                // O relógio do receptor pode ter parado ou reiniciado no sono.
                // Reabrir o par e comprovar novamente as duas identidades.
                shared.Verified=false;
                shared.Recovering=true;
                shared.Latest=null;
                shared.Waking=1;
                shared.State=new(Phase.Identifying,clock());
                return;
            }
            long cycle=clock(),age=cycle-start;
            Sample? t=sensor();
            // Uma vez iniciado, um ensaio sem leitura ou sem cliente caminha
            // direto para o pedido final de máximo e a devolução aos serviços.
            if(trial)
            {
                Issue cause=Pilot.Check(s:shared,sample:t,now:cycle);
                if(cause!=Issue.None)
                {
                    shared.Remember(cause);
                    shared.Aborted=release=true;
                }
            }
            if(trial&&(age>=28500||age>=23600&&shared.Recovery>=3))release=true;
            if(shared.End)release=true;
            if(release&&!permitted)break;
            if(cycle-check>=800||release)
            {
                owner();
                check=clock();
                if(check-cycle>500)curve.Lost();
            }
            // A curva e as cores só podem usar a resposta do vínculo atual.
            Feedback r;
            bool confirmed=false,shifted=false,heldByTransport=false;
            try{r=window.Query(dev);}
            catch(Exception e) when(trial && shared.Audit!=null && !permitted && steps==0 && age<300 &&
                  e is RxFragment {Reason:RxReason.Empty or RxReason.Rejected} or TimeoutException &&
                  !release && !shared.End && !shared.Aborted && clock()-cycle<=155 &&
                  !cancel.IsCancellationRequested && Volatile.Read(ref shared.Wake)==0)
            {
                // Só a primeira leitura, antes de qualquer comando. A página
                // descartada não conta entre as três comprovações. Nunca usar
                // esta tolerância se o endereço ou o cabo mudou.
                owner();
                Pilot.Ready(shared,sensor(),true);
                r=window.Query(dev);
                t=sensor();
                Pilot.Ready(shared,t,true);
            }
            catch(Exception e) when(!trial&&!release&&shared.Relay&&shared.Mode==0&&
                  shared.FirstCurve>0&&(!permitted||!shared.Verified||shared.State.Phase!=Phase.Curve)&&
                  e is not RxFragment {Reason:RxReason.Rejected}&&
                  e is RxFragment or TimeoutException && !shared.End&&!shared.Aborted&&
                  !cancel.IsCancellationRequested&&Volatile.Read(ref shared.Wake)==0&&clock()-cycle<=155&&
                  !(permitted&&shared.Verified&&e is TimeoutException))
            {
                // A revalidação já está no máximo, ou ainda só identificando.
                // Um único fragmento não precisa encerrar os dois handles.
                // Não escrever até uma leitura completa, não reduzir aqui.
                owner();
                r=window.Query(dev);
                if(tick!=0&&!RxWindow.Coherent(r.Tick,tick,clock()-lastRx))throw;
                t=sensor();
                heldByTransport=true;
                shared.Receiver.Pages.Hit(PageStats.DuringHold);
            }
            catch(RxFragment e) when(!trial&&permitted&&shared.Verified&&!release)
            {
                r=window.Confirm(dev,e.Reason,e.Size,null,tick,lastRx,cycle,headerAt,cancel,ref t,out shifted);
                confirmed=true;
            }
            catch(TimeoutException) when(!trial&&permitted&&shared.Verified&&!release)
            {
                var prior=shared.State;
                if(shared.Mode==0)shared.Loss=ReturnLoss.None;
                bool candidate=RxWindow.Safe(shared,prior,t,clock(),lastRx,cycle,cancel,true);
                void Fail()
                {
                    shared.State=new(Phase.SignalLost,clock());
                    shared.Latest=null;
                    shared.Verified=false;
                }
                if(!candidate)Fail();
                var result=RxResult.Denied;
                Feedback? next=null;
                int attempts=1;
                try
                {
                    r=Recheck(dev,window,tick,lastRx,cycle,prior,headerAt,cancel,ref attempts);
                    next=r;
                    check=clock();
                    var recent=sensor();
                    if(candidate&&check-cycle<=395&&RxWindow.Safe(shared,prior,recent,check,lastRx,cycle,cancel,true)&&
                       recent!.At>=t!.At&&RxWindow.Coherent(r.Tick,tick,check-lastRx)&&
                       RxWindow.HeaderValid(r.Header,check,headerAt)&&r.Rpm is >=600 and <=2250&&Math.Abs(r.Pwm-prior.Pwm)<=14&&
                       Math.Abs(r.Pwm-(prior.Pct*255+50)/100)<=14)
                    {
                        t=recent;
                        confirmed=true;
                        result=RxResult.Clean;
                        if(r.Header==-1)shared.Receiver.Pages.Hit(PageStats.Soft);
                    }
                    else
                    {
                        result=RxResult.Protected;
                        Fail();
                        curve.Pause();
                    }
                }
                catch{Fail();throw;}
                finally
                {
                    long end=clock();
                    shared.Receiver.Remember(RxReason.Silent,result,attempts,0,0,
                        next.HasValue?unchecked((int)(next.Value.Tick-tick)):0,prior,next,
                        (int)Math.Clamp(end-cycle,0,int.MaxValue),end);
                }
            }
            var irregular=RxWindow.Jump(r.Tick,tick);
            // Uma resposta de versão é válida para a SL. Antecipar a próxima
            // consulta da placa sem perder as RPM nem renovar a idade do PWM.
            if(irregular!=RxReason.None&&!trial&&permitted&&shared.Verified&&!release&&!confirmed)
            {
                shared.Receiver.Sync.Jump(clock(),beat);
                r=window.Confirm(dev,irregular,0,r,tick,lastRx,cycle,headerAt,cancel,ref t,out shifted);
                confirmed=true;
            }
            if(confirmed)
            {
                if(shared.Receiver.Last?.Result!=RxResult.Clean)curve.Pause();
                check=clock();
            }
            long now=clock();
            bool distinct=tick!=r.Tick;
            if(distinct)
            {
                if(!shifted&&tick!=0&&unchecked(r.Tick-tick)>=16000)throw new InvalidDataException("Relógio do rádio alterado.");
                dev.Accept(r,now);
                Interlocked.Increment(ref shared.Receiver.Accepted);
                tick=r.Tick;lastRx=now;
                // A ordem das três páginas pode ser PWM/versão/PWM ou
                // versão/PWM/versão. Conservar a idade da medição real.
                if(shifted&&r.Header==-1&&window.VerifiedBoard is { } middle)
                {
                    if(middle.At<=headerAt||middle.At>now||now-middle.At>1200)
                        throw new InvalidDataException("Tempo da leitura da placa inválido.");
                    curve.RecordBoard(middle.Frame,middle.At);
                    shared.Receiver.Sync.WithMiddle();
                    headerAt=middle.At;
                }
                else if(r.Header>0)headerAt=now;
                else if(r.Header==0)headerAt=0;
                if(steps<3)steps++;
            }
            else Interlocked.Increment(ref shared.Receiver.Repetitions);
            if(now-cycle>650||now<cycle)curve.Lost();
            if(!permitted)
            {
                shared.State=new(Phase.Identifying,now);
                if(age>4500)throw new InvalidDataException("Sem três retornos válidos do rádio.");
                if(steps<3){wait(130);continue;}
                dev.Identify();
                now=clock();
                permitted=true;
            }
            bool disconnected=shared.AppLost;
            if(disconnected)
            {
                shared.AppLost=false;
                if(trial){shared.Remember(Issue.Studio);shared.Aborted=release=true;}
            }
            if(trial&&now-start>=20500&&!recover)
            {
                // Simular perda da medição somente para a curva.
                // A supervisão continua verificando o valor real a cada ciclo.
                recover=true;
                shared.Recovery=0;
            }
            if(now-check>=800){owner();check=clock();now=check;}
            // A leitura do início do ciclo pode ter envelhecido durante a USB.
            // Usar a amostra atual, sem repor um dado inválido por outro mais antigo.
            if(!trial&&shared.Relay&&shared.Reader!=null)
            {
                t=sensor();
                now=clock();
            }
            if(trial && (t is null||!t.Fresh(now)||t.TrialLimit))
            {
                shared.Remember(t is null||!t.Fresh(now)?Issue.Sensor:Issue.Limit);
                shared.Aborted=release=true;
            }
            if(trial&&now-start>=28500)release=true;
            if(cancel.IsCancellationRequested)break;
            if(!trial&&Volatile.Read(ref shared.Wake)!=0)continue;
            // Só monitorar o fluxo de uma sessão já estabelecida. O serviço
            // antes do logon e a saída normal do Studio têm curva autônoma.
            long clientAt=Interlocked.Read(ref shared.LastClient);
            bool silent=!trial&&shared.Mode==0&&shared.Client&&shared.EverConnected&&
                        clientAt>0&&now-clientAt>=1500;
            if(!trial&&(silent||disconnected))
            {
                if(!clientInterrupted)curve.Pause();
                clientInterrupted=true;
                shared.Latest=null;
            }
            var viewBefore=shared.State;
            // O leitor às vezes atualiza duas vezes em um único ciclo do
            // rádio. Conservar inclusive um pico nesse intervalo.
            if(shared.Relay)shared.Reader?.Peaks.Consume(shared.Progress,now);
            var policy=shared.Policy;
            var motor=curve.Step(now,recover?null:t,r,distinct,lastRx,release,silent||disconnected,confirmed||heldByTransport,policy);
            if(clientInterrupted&&motor.Phase==Phase.SensorLost&&t!=null&&t.Fresh(now))
                motor=motor with{Phase=Phase.Protecting};
            if(motor.Ready)clientInterrupted=false;
            if(permitted&&shared.FirstCurve!=0&&motor.Raw==255&&previousDuty!=255)
            {
                shared.Receiver.Transport.Full();
                shared.Receiver.Pages.Hit(previousDuty<0?PageStats.Continued:
                    motor.Phase==Phase.Hot||motor.Ready&&curve.Guard==100||(!shared.Relay&&motor.Ready&&t!=null&&t.Celsius>=70)?PageStats.HeatUps:
                    motor.Ready&&curve.Header==255?PageStats.BoardUps:PageStats.ProtectionUps);
            }
            if(motor.Raw!=previousDuty||now-power>=850||Math.Abs(r.Pwm-motor.Raw)>8||
               phase!=motor.Phase && !motor.Ready||release)
            {
                if(shared.Relay&&motor.Raw<255)dev.Forward(motor.Raw);
                else dev.Power(motor.Pct);
                previousDuty=motor.Raw;power=now;pct=motor.Pct;
            }
            phase=motor.Phase;
            if(release)
            {
                dev.Power(100);dev.Power(100);
                shared.State=lights.Decorate(new(phase,now,0,r.Rpm,r.Pwm,100,motor.Confirmed,Updates:events));
                break;
            }
            bool moving=lights.Moving(now);
            if(trial?now-beat>=880:Pulse.Due(now-beat,moving?250:440))
            {
                dev.Heartbeat();
                long delivered=clock();
                shared.Receiver.Sync.Written(delivered,beat,moving);
                beat=trial?now:delivered;
            }
            if(distinct)
            {
                if(shared.Loss==ReturnLoss.ToTransmitter && motor.Confirmed && motor.Pct==100 &&
                   r.Pwm>=250 && r.Rpm is >=1600 and <=2400)
                    shared.Loss=ReturnLoss.MaxAfterReconnect;
                if(motor.Confirmed&&!recover&&motor.Ready)shared.High++;
                if(recover&&r.Pwm>=250&&r.Rpm is >=1600 and <=2400)shared.Recovery++;
                else if(recover)shared.Recovery=0;
                if(shared.Relay)
                {
                    bool follows=motor.Ready&&curve.Header>0&&curve.Guard>=40&&motor.Raw==curve.Requested
                            &&Math.Abs(motor.Raw-r.Pwm)<=6&&r.Rpm is >=600 and <=2250;
                    if(follows)
                    {
                        if(shared.Forwarded<10000)shared.Forwarded++;
                        if(motor.Pct<=92&&r.Pwm<=239&&r.Rpm<1840)shared.Reduced++;
                    }
                }
                else if(motor.Ready&&motor.Pct<=92&&r.Pwm<=239&&r.Pwm>=145&&r.Rpm is >=900 and <1840)shared.Reduced++;
            }
            if(motor.Phase==Phase.SensorLost&&!recover)
            {
                if(t==null)shared.LastGap=1;
                else if(!float.IsFinite(t.Celsius)||t.Celsius is <5 or >115)shared.LastGap=2;
                else if(!t.Fresh(now))shared.LastGap=3;
                else if(curve.HeaderMissing)
                {
                    if(curve.Header==0)shared.LastGap=4;
                }
                else if(curve.SensorGap!=0 && viewBefore.Phase==Phase.Curve)
                {
                    // Um intervalo grande entre amostras pode terminar antes
                    // da próxima leitura do rádio. Não herdar um motivo antigo.
                    shared.LastGap=curve.SensorGap;
                }
            }
            if(distinct)lights.Observe(r,now);
            lights.Resume(motor.Ready&&distinct&&!trial);
            var view=new Snapshot(phase,now,t is not null&&t.Fresh(now)?(int)Math.Round(t.Celsius*100):0,
                                  r.Rpm,r.Pwm,pct,motor.Confirmed,Updates:++events,Header:curve.Header,
                                  Aim:motor.Raw,Guard:curve.Guard,CpuLow:curve.CpuLow,CpuHigh:curve.CpuHigh,
                                  Policy:policy,Stage:shared.Progress.Stage,Remaining:shared.Progress.Remaining);
            shared.Receiver.Pages.Motor(view);
            if(distinct&&motor.Ready&&t is not null&&now-t.At<780&&now-lastRx<=400&&r.Rpm>=(shared.Relay?600:750)&&
               Math.Abs(r.Pwm-motor.Raw)<=14 && now-cycle<110 && !cancel.IsCancellationRequested)
                lights.TrySend(dev,r,now,Math.Min(cycle+110,t.At+780),cancel);
            else lights.Gated(now);
            if(trial&&(phase is Phase.Hot or Phase.Fault or Phase.SignalLost||!recover&&phase is Phase.SensorLost))
            {
                shared.Remember(phase switch {Phase.SignalLost=>Issue.Radio,Phase.Hot=>Issue.Limit,
                                     Phase.SensorLost=>curve.HeaderMissing?Issue.Header:Issue.Sensor,_=>Issue.Power});
                shared.Aborted=release=true;
            }
            if(!trial&&phase==Phase.Fault)
            {
                shared.Latest=null;
                shared.Verified=false;
                if(curve.CanRecheck&&distinct&&motor.Confirmed&&!shared.End&&!cancel.IsCancellationRequested)
                {
                    dev.Identify();
                    owner();
                    var current=sensor();
                    if(Volatile.Read(ref shared.Wake)==0&&!shared.End&&!shared.AppLost)
                        curve.Recheck(clock(),current);
                }
            }
            if(!trial&&phase==Phase.SignalLost)
            {
                shared.Latest=null;
                shared.Verified=false;
                // Três ecos novos em máxima potência antes de reconfirmar o TX.
                // A revalidação não libera reduções até mais dez segundos estáveis.
                if(motor.Confirmed&&distinct)
                {
                    dev.Identify();
                    owner();
                    curve.Revalidated();
                }
            }
            if(motor.Ready&&distinct&&shared.High>=3&&(!shared.Relay||shared.Forwarded>=3))
            {
                shared.Verified=true;
                if(distinct&&now-lastRx<=400&&Math.Abs(r.Pwm-motor.Raw)<=14&&r.Rpm>=(shared.Relay?600:750)&&r.Rpm<=2250)
                    shared.OnCurve(now);
            }
            int period=lights.Moving(clock())?250:trial?295:440;
            // Prazo absoluto. Atrasos normais do agendador não se somam
            // ao período dos lotes nem induzem uma sequência de compensação.
            due=period==previousPeriod?due+period:cycle+period;
            previousPeriod=period;
            long delta=due-clock();
            if(delta<=0||delta>period+50){due=clock();delta=1;}
            if(distinct)advanced=false;
            else if(!advanced&&watch!=null&&shared.Verified&&motor.Ready&&now-lastRx is >0 and <=550&&
                    t!=null&&t.Fresh(now)&&!t.TrialLimit&&r.Rpm is >=600 and <=2250&&Math.Abs(motor.Raw-r.Pwm)<=14)
            {
                // Relógio repetido. Adiantar uma única consulta em vez de somar
                // outro período inteiro. Não contar o eco nem renovar o PWM.
                advanced=true;
                if(delta>125){delta=125;due=clock()+delta;}
            }
            if(!trial&&shared.Relay&&headerAt>0&&r.Header==-1&&motor.Ready&&now-headerAt>=735)
            {
                // 1,2 s desde a medição de placa, mesmo durante uma correção.
                // Adiantar uma leitura, sem girar em espera nem somar um
                // intervalo extra ao período da sequência.
                long until=Math.Clamp(headerAt+1000-clock(),45,135);
                if(delta>until){due=clock()+until;delta=until;}
            }
            shared.State=lights.Decorate(view,distinct,due);
            wait((int)delta);
        }
    }
}
