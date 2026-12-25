// Leitura do rádio da SL. Não há retentativa de escrita, troca de canal,
// reemparelhamento ou aceitação do conteúdo de um pacote descartado.
using TimeoutException=System.TimeoutException;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal enum RxReason { None, Backward, Jump, Empty, Partial, Marker, InvalidTick, Silent, Rejected, Frozen, Tail, Firmware }
internal enum RxResult { None, Clean, Blocked, OutOfTime, NoFresh, Denied, Protected }
internal sealed class RxFragment(RxReason reason,int size):IOException("Resposta isolada sem registro utilizável.")
{
    internal RxReason Reason=>reason;
    internal int Size=>size;
}

// Somente contagens e tempos. Um escritor no controle e leitura independente
// pelo pipe. Sem dados brutos da USB, endereço do dispositivo ou pixels.
internal sealed record RxEvent(int Sequence,int Saved,int Attempts,int Failures,int WaitMax,
    RxReason Reason,RxResult Result,int Retries,int Length,int Delta,int FreshDelta,
    int PriorRpm,int Rpm,int Header,int Pwm,int Elapsed,long At,int PriorDuty,int PriorHeader,RxDetail? Detail);
internal sealed class RxLog
{
    internal const int Size=112;
    internal readonly RxTransport Transport=new();
    internal readonly PageStats Pages=new();
    internal readonly Pulse Sync=new();
    internal long Reads,Accepted,Repetitions;
    internal volatile int PacketInfo,LastHalt;
    internal void RejectedPacket(ReadOnlySpan<byte> raw)
    {
        // Tamanho e campos públicos do cabeçalho. Nenhum endereço do par.
        int kind=raw.Length==0?0:raw[0]==16?1:raw[0]==0?2:3;
        int count=kind==1&&raw.Length>=2?raw[1]:0;
        int marker=kind==1&&count>0&&raw.Length>=46?(raw[45]==28?1:2):0;
        PacketInfo=Math.Min(raw.Length,1023)|(kind<<10)|(count<<12)|(marker<<20);
    }
    internal volatile RxEvent? Last;
    internal void Remember(RxReason reason,RxResult result,int tries,int bytes,int delta,int freshDelta,
                           Snapshot prior,Feedback? final,int ms,long now,RxDetail? detail=null)
    {
        var old=Last;
        bool saved=result==RxResult.Clean;
        Last=new((old?.Sequence??0)+1,(old?.Saved??0)+(saved?1:0),(old?.Attempts??0)+tries,
            (old?.Failures??0)+(saved?0:1),Math.Max(old?.WaitMax??0,ms),reason,result,tries,bytes,delta,
            freshDelta,prior.Rpm,final?.Rpm??0,final?.Header??0,final?.Pwm??0,ms,now,
            prior.Pct,prior.Header,detail);
    }
    internal void Write(Span<byte> b)
    {
        b.Clear();
        var e=Last;
        B.WriteInt64LittleEndian(b,Interlocked.Read(ref Accepted));
        B.WriteInt64LittleEndian(b[8..],Interlocked.Read(ref Repetitions));
        B.WriteInt64LittleEndian(b[16..],Interlocked.Read(ref Reads));
        B.WriteInt32LittleEndian(b[104..],PacketInfo);
        B.WriteInt32LittleEndian(b[108..],LastHalt);
        bool extended=b.Length>=Size+RxDetail.Size;
        if(extended)Transport.Write(b[Size..],e?.Detail);
        if(b.Length>=Size+RxDetail.Size+PageStats.Size)Pages.Write(b[(Size+RxDetail.Size)..]);
        const int offset=Size+RxDetail.Size+PageStats.Size;
        bool pulse=b.Length>=offset+Pulse.Size;
        if(pulse)Sync.Write(b[offset..]);
        if(e==null)return;
        // O cliente antigo não tem campos para versão ou nova referência.
        // Manter os limites da mensagem antiga.
        int h=extended?e.Header:Math.Max(e.Header,0);
        // Clientes anteriores à R9 só aceitam a troca de referência com a
        // medição de placa. Entregar a medição de fato validada no trio.
        if(extended&&!pulse&&h==-1&&e.Detail?.Values[20]==1&&e.Detail.Values[11]>0)
            h=e.Detail.Values[11];
        int reason=!extended&&(int)e.Reason>9?(int)RxReason.Rejected:(int)e.Reason;
        int result=!extended&&e.Result==RxResult.Clean&&(h==0||e.Elapsed>395)?(int)RxResult.Denied:(int)e.Result;
        B.WriteInt64LittleEndian(b[24..],e.At);
        ReadOnlySpan<int> stats=stackalloc int[]{e.Sequence,e.Saved,e.Attempts,e.Failures,e.WaitMax,
          reason,result,e.Retries,e.Length,e.Delta,e.FreshDelta,e.PriorRpm,e.Rpm,
          h,e.Pwm,e.Elapsed,e.PriorDuty,e.PriorHeader};
        for(int i=0;i<stats.Length;i++)B.WriteInt32LittleEndian(b[(32+4*i)..],stats[i]);
    }
}

internal sealed class RxWindow(Shared s,Func<Sample?> thermal,Func<long> clock,
                               Action<int> wait,Action owner)
{
    internal const int MaxCycle=520,MaxSinceGood=1040,MaxRetries=2;
    readonly RxLog log=s.Receiver;
    // Disponível somente depois de uma sequência validada e de um TX contínuo.
    // A hora é a da resposta que trouxe o PWM, nunca a do pacote de versão.
    internal (Feedback Frame,long At)? VerifiedBoard { get; private set; }

    internal static RxReason Jump(uint tick,uint prior)
    {
        uint diff=unchecked(tick-prior);
        if(prior==0||diff<16000)return RxReason.None;
        return diff>int.MaxValue?RxReason.Backward:RxReason.Jump;
    }

    // Nunca usar como referência um contador inválido. Comparar apenas
    // com o último retorno consumido. A soma modular aceita a virada natural.
    internal static bool Coherent(uint tick,uint previous,long elapsed)
    {
        if(tick<2||previous<2||elapsed is <=0 or >975)return false;
        uint delta=unchecked(tick-previous);
        return delta>0&&delta<16000&&Math.Abs((long)delta*10-elapsed*16)<=6400;
    }

    internal static bool Safe(Shared shared,Snapshot prior,Sample? sample,long now,
                              long lastRx,long cycle,CancellationToken cancel,bool quick=false)
        =>shared.Relay&&shared.Mode==0&&shared.Verified&&shared.FirstCurve>0&&
          shared.FirstCurve<=lastRx&&!shared.Aborted&&!shared.End&&!shared.AppLost&&
          !cancel.IsCancellationRequested&&Volatile.Read(ref shared.Wake)==0&&
          (!shared.Client||!shared.EverConnected||now-Interlocked.Read(ref shared.LastClient) is >=0 and <1400)&&
          prior.At==lastRx&&prior.Phase==Phase.Curve&&prior.Pct is >=40 and <=100&&
          prior.Temp>=500&&prior.Temp<(sample?.Trip??80)*100&&(prior.Temp<6500||quick)&&prior.Header>0&&prior.Rpm is >=600 and <=2250&&
          (prior.Pct==100?prior.Pwm>=250&&prior.Rpm>=1500:Math.Abs(prior.Pwm-prior.Requested)<=14)&&
          Math.Abs(prior.Pwm-((prior.Pct*255+50)/100))<=14&&
          sample is not null&&sample.Fresh(now)&&(!sample.TrialLimit||quick&&!sample.Hot&&now-cycle<=300)&&
          now-cycle is >=0 and <=MaxCycle&&cycle-lastRx is >=0 and <=600&&
          now-lastRx is >0 and <=MaxSinceGood;

    internal Feedback Query(IRadio dev)
    {
        Interlocked.Increment(ref log.Reads);
        return dev.Read();
    }

    // Uma versão não renova o prazo do PWM. Se a medição já não é
    // recente, não a aceitar como se fosse uma nova leitura do CPU_FAN.
    internal static bool HeaderValid(int header,long now,long measured)
        =>header is >0 and <=255||header==-1&&measured>0&&now-measured is >=0 and <=1200;
    internal static bool SameMotor(Feedback f,Snapshot previous)
        =>f.Rpm is >=600 and <=2250 && f.Header!=0 &&
          Math.Abs(f.Pwm-previous.Pwm)<=14&&Math.Abs(f.Pwm-((previous.Pct*255+50)/100))<=14;
    internal static bool Progress(uint tick,uint prior,long elapsed)
    {
        uint diff=unchecked(tick-prior);
        return elapsed is >0 and <=400 && diff is >0 and <1000&&
               Math.Abs((long)diff*10-elapsed*16)<=1800;
    }
    internal static bool MasterCurrent(Anchor original,Anchor current,long start,long end,out int error)
    {
        long dt=current.At-original.At;
        error=unchecked((int)(current.Tick-original.Tick-(uint)(dt*16/10)));
        return original.Tick>=2&&original.At>0&&original.At<=start&&
               current.Tick>=2&&current.At>=start&&current.At<=end&&dt>0&&
               Math.Abs((long)error)<=160+Math.Min(180000L,dt/100);
    }

    internal Feedback Confirm(IRadio dev,RxReason reason,int bytes,Feedback? refused,
                               uint tick,long lastRx,long cycle,long headerAt,CancellationToken cancel,
                               ref Sample? sample,out bool shifted)
    {
        var prior=s.State;
        var result=RxResult.Blocked;
        int tries=0;
        int firstDelta=refused.HasValue?unchecked((int)(refused.Value.Tick-tick)):0;
        Feedback? fresh=null;
        shifted=false;
        VerifiedBoard=null;
        var master=dev.Clock;
        var detail=new RxDetail(tick,master,lastRx);
        var firstAt=clock();
        detail.Point(0,refused,firstAt-lastRx);
        if(bytes!=0)detail.LastBad(bytes,(int)reason);
        Feedback? candidate=null;
        long before=0;
        uint basis=tick;
        // Acima de 65 °C, um fragmento permite apenas uma leitura imediata.
        // Um salto com registro íntegro ainda exige três leituras e o TX.
        // Nesse caso o orçamento total encolhe para 300 ms, sem redução.
        // O ensaio de instalação não usa esta recuperação.
        bool quick=prior.Temp>=6500||sample?.TrialLimit==true;
        bool fastClock=quick && refused.HasValue && reason is RxReason.Backward or RxReason.Jump;
        int budget=fastClock?300:MaxCycle;
        try
        {
            // Vale só para um repasse já estável. Não prolongar o prazo do
            // sensor, do cliente, do último eco, da espera USB ou do ensaio.
            for(int i=0;i<(quick&&!fastClock?1:MaxRetries);i++)
            {
                if(!Safe(s,prior,sample,clock(),lastRx,cycle,cancel,quick))break;
                if(refused is Feedback bad&&(bad.Rpm<600||bad.Rpm>2250||bad.Header==0))break;
                result=RxResult.Denied;
                owner();
                result=RxResult.OutOfTime;
                int delay=fastClock?(i==0?30:45):quick?0:i==0?(refused.HasValue?58:24):80;
                if(clock()-cycle+delay+130>Math.Min(budget,i==0?395:MaxCycle))break;
                if(delay>0)wait(delay);
                var t=thermal();
                if(!Safe(s,prior,t,clock(),lastRx,cycle,cancel,quick)||t!.At<sample!.At)break;
                sample=t;
                tries++;
                result=RxResult.Denied;
                Feedback r;
                try{r=Query(dev);}
                catch(RxFragment fragment){detail.LastBad(fragment.Size,(int)fragment.Reason);result=RxResult.NoFresh;continue;}
                catch(TimeoutException){result=RxResult.NoFresh;break;}
                long at=clock();
                detail.Point(tries,r,at-lastRx);
                result=RxResult.OutOfTime;
                if(at-cycle>395||at-lastRx>975||!Safe(s,prior,t,at,lastRx,cycle,cancel,quick))break;
                result=RxResult.NoFresh;
                if(!Coherent(r.Tick,tick,at-lastRx))
                {
                    if(!SameMotor(r,prior))break;
                    // Um salto isolado jamais substitui a referência. Exigir
                    // duas novas consultas da mesma SL em progressão local,
                    // medição de placa, eco, RPM e a continuidade do próprio TX.
                    if(i==0){candidate=r;before=at;continue;}
                    if(candidate is not Feedback middle || refused is not Feedback initial ||
                       reason is not (RxReason.Backward or RxReason.Jump) ||
                       !SameMotor(initial,prior) || r.Tick<5000 || middle.Tick<5000 ||
                       initial.Tick<5000 ||
                       !(r.Header is >0 and <=255 ||
                         r.Header==-1&&middle.Header is >0 and <=255&&before>headerAt&&
                         HeaderValid(-1,before,headerAt)) ||
                       Jump(r.Tick,tick)==RxReason.None||Jump(middle.Tick,tick)==RxReason.None||
                       !Progress(middle.Tick,initial.Tick,before-firstAt)||
                       !Progress(r.Tick,middle.Tick,at-before)||Math.Abs(r.Rpm-prior.Rpm)>200||
                       Math.Abs(middle.Rpm-prior.Rpm)>200||Math.Abs(initial.Rpm-prior.Rpm)>200||
                       at-cycle+140>budget||at-lastRx+140>MaxSinceGood)break;
                    result=RxResult.Denied;
                    dev.Identify();
                    var current=dev.Clock;
                    bool continuous=MasterCurrent(master,current,at,clock(),out var error);
                    detail.Master(current,error);
                    if(!continuous)break;
                    basis=middle.Tick;
                }
                // Um retorno íntegro com firmware e PWM anterior válido é
                // usado agora. A próxima medição será antecipada pelo controle,
                // sem rejeitar a leitura de RPM se outro bloco chegar danificado.
                // O pacote inteiro foi validado por Protocol.Parse. Não
                // repetir uma leitura coerente só para obter um giro favorável.
                fresh=r;
                result=RxResult.Denied;
                owner();
                t=thermal();
                long end=clock();
                result=RxResult.OutOfTime;
                if(end<at||end-cycle>Math.Min(budget,basis==tick?395:MaxCycle)||end-lastRx>(basis==tick?975:MaxSinceGood)||
                   s.End||s.Aborted||Volatile.Read(ref s.Wake)!=0||cancel.IsCancellationRequested)break;
                result=RxResult.Protected;
                if(!Safe(s,prior,t,end,lastRx,cycle,cancel,quick)||t!.At<sample.At)
                {
                    sample=t;
                    return r; // com identidade confirmada a proteção pode pedir o máximo imediatamente
                }
                sample=t;
                bool middlePwm=basis!=tick&&r.Header==-1;
                long measured=middlePwm?before:headerAt;
                detail.HeaderAge(end,measured);
                if(!HeaderValid(r.Header,end,measured)||!SameMotor(r,prior))
                    return r; // um alerta real segue para o regulador
                if(r.Header==-1)log.Pages.Hit(PageStats.Soft);
                if(quick)log.Pages.Hit(PageStats.Recheck);
                if(basis!=tick)
                {
                    if(middlePwm)VerifiedBoard=(candidate!.Value,before);
                    shifted=true;
                    detail.Shift();
                    log.Transport.Shift();
                }
                result=RxResult.Clean;
                return r;
            }
            throw new InvalidDataException(reason is RxReason.Backward or RxReason.Jump?
                "Relógio do rádio alterado.":"Resposta irregular da SL sem confirmação.");
        }
        finally
        {
            long end=clock();
            log.Remember(reason,result,tries,bytes,firstDelta,
                fresh.HasValue?unchecked((int)(fresh.Value.Tick-basis)):0,prior,fresh,
                (int)Math.Clamp(end-cycle,0,int.MaxValue),end,detail);
        }
    }
}

