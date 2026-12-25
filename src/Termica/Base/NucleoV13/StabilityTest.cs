using static Nucleo.Simulation;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// Todos os relógios, a placa e os retornos são simulados. A decisão passa
// pelo laço de produção, com o mesmo limite de idade e as mesmas proteções.
internal sealed class StabilityTest:IRadio
{
    readonly Shared s=new(){Relay=true};
    readonly CancellationTokenSource stop=new();
    readonly Model model;
    readonly string fault;
    long now=15000;
    const long Cut=30000;
    long elapsed=>now-Cut;
    int hits,ids,peak;
    bool faulted,protectedState,lateFall,delivered;
    long cameBack=-1;
    Feedback last;
    internal StabilityTest(string kind)
    {
        fault=kind;
        model=new Model(()=>now){Header=()=>93};
    }
    public Anchor Clock=>model.Clock;
    public void Identify(){ids++;model.Identify();}
    public void Power(int pct)
    {
        if(elapsed>=0)peak=Math.Max(peak,pct);
        model.Power(pct);
    }
    public void Heartbeat()=>model.Heartbeat();
    public void Forward(int raw)
    {
        if(elapsed>=0)
        {
            if(faulted&&s.Return.Returns==0)lateFall=true;
            if((faulted||protectedState)&&cameBack<0)cameBack=elapsed;
            delivered|=raw==102;
        }
        model.Forward(raw);
    }
    public bool Paint(Scene scene)=>model.Paint(scene);
    public void Dispose()=>model.Dispose();
    public Feedback Read()
    {
        var next=model.Read();
        if(elapsed>=0)
        {
            hits++;
            if(fault=="curto"&&hits<=2){now+=95;throw new TimeoutException();}
            if(fault=="duplicado"&&hits==1)return last;
            if(fault=="eco"&&elapsed<4600)return next with{Rpm=828,Pwm=102};
            if(fault=="bloqueio")return next with{Rpm=828,Pwm=102};
            if(fault=="parada"&&elapsed<3200)return next with{Rpm=0};
            if(fault=="sem-placa"&&elapsed<10000)return next with{Header=0};
        }
        return last=next;
    }
    Sample? Temp()
    {
        if(fault is "eco" or "bloqueio"&&elapsed is >=0 and <1000)return null;
        return new(43+(int)(now/1000%2),now,now);
    }
    void Wait(int ms)
    {
        if(s.State.Phase==Phase.Fault)faulted=true;
        if(s.State.Phase==Phase.SensorLost)protectedState=true;
        now+=ms;
        if(elapsed>69000)stop.Cancel();
    }
    void Execute()
    {
        try{new Control(new Protocol(Pair),s,Temp,()=>this,()=>{},()=>now,Wait).Run(stop.Token);}
        finally{stop.Dispose();}
        if(fault is "curto" or "duplicado")
        {
            Require(peak==0&&!faulted&&!protectedState&&model.Raw==102&&s.Verified,"retorno breve "+fault);
            if(fault=="curto")Require(s.Receiver.Last is {Saved:1,Retries:2},"dois silêncios e sinal íntegro");
        }
        else if(fault=="bloqueio")
            Require(faulted&&!lateFall&&s.Return.Returns==0&&model.Pct==100,"eco errado não libera");
        else if(fault=="sem-placa")
            Require(protectedState&&cameBack>=20000&&model.Raw==102,"sem PWM da placa");
        else
        {
            Require(peak==100&&faulted&&!lateFall&&ids>=2&&s.Return.Returns==1&&s.Verified,"autocorreção "+fault);
            Require(cameBack>=(fault=="parada"?28000:18000)&&delivered&&model.Raw==102,"retorno gradual "+fault);
        }
        Console.WriteLine($"R12 {fault} · proteção={peak}%, identificações={ids}, recuperações={s.Return.Returns}, final={model.Pct}%");
    }
    internal static void Test()
    {
        foreach(string name in new[]{"curto","duplicado","eco","parada","bloqueio","sem-placa"})new StabilityTest(name).Execute();
        var s=new Shared{Relay=true,Verified=true,FirstCurve=5000};
        var snap=new Snapshot(Phase.Curve,10000,4400,830,102,40,Header:93,Aim:102,Guard:40);
        bool More(Sample? t)=>Control.ExtraRead(s,snap,t,10630,10000,10440,10000,default);
        Require(More(new(44,10600,10600))&&!More(null)&&!More(new(80,10600,10600))&&
            !More(new(47,10600,10600))&&!More(new(44,9800,9800)),"temperatura independente decide consulta adicional");
        s.AppLost=true;
        Require(!More(new(44,10600,10600)),"interrupção do cliente prevalece");
        var c=new Continuity();
        var a=c.Stamp(new(44,1000,1000));
        c.Stamp(new(45,1800,1800));
        Require(!Continuity.Missed(c.Stamp(new(45,2600,2601)),a.At),"amostras intercaladas");
        Require(Continuity.Missed(c.Stamp(new(45,3850,3851)),2600),"lacuna real");
        c.Stamp(new(float.NaN,4180,4181));
        Require(Continuity.Missed(c.Stamp(new(45,4500,4501)),3850),"leitura inválida intercalada");
        var q=new Qualification();
        q.Later(1000);
        Require(!q.Due(2000)&&q.Due(2400),"nova comparação após o boot");
        for(int i=0;i<30;i++)q.Later(4000);
        Require(!q.Due(63999)&&q.Due(64000),"espera limitada");
        Require(Qualification.Witness(45,81,1,1)?.Celsius==81&&Qualification.Witness(null,45,1,1)==null,"não ocultar pico");
        var w=new MotorReturn();
        for(int k=0;k<8;k++)
        {
            long start=100000+k*70000;
            w.Arm(MotorCause.Echo,start);
            for(int i=0;i<=150;i++)
            {
                long t=start+400*i;
                w.Observe(t,new(42+i%2,t,t),new((uint)t,1900,255,0,93),true);
            }
            Require(w.NeedMs<=60000&&w.Ready&&!w.Confirm(start+60000,null)&&w.Confirm(start+60000,
                new(43,start+60000,start+60000)),"sem bloqueio definitivo "+k);
        }
        var packet=new byte[Portal.ReplySize+LightMetrics.Size+FeedbackLog.Size+RxLog.Size+RxDetail.Size+PageStats.Size+Pulse.Size+4+Portal.CurveInfo+Portal.WatchInfo];
        var lost=new Snapshot(Phase.SignalLost,10000);
        Portal.Reply(packet,lost,0,0);
        Portal.Delivery12(packet,lost,s,new(47,14800,14800),15000);
        Require(B.ReadInt64LittleEndian(packet.AsSpan(8))==10000&&B.ReadInt32LittleEndian(packet.AsSpan(^48))==4700&&
            B.ReadInt32LittleEndian(packet.AsSpan(20))==0,"temperatura sem renovar RPM ou relógio do rádio");
        Portal.Delivery12(packet,lost,s,new(47,14800,14800),16001);
        Require(B.ReadInt32LittleEndian(packet.AsSpan(^48))==0,"sem reciclar temperatura expirada");
    }
}
