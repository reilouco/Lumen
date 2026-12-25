// Reprodução local da mudança de ida e volta observada na R8.
// Os seis ticks, PWM, giros e tempos relativos vêm do registro do serviço.
// A consulta final ao TX não ocorreu na R8. Simulamos as duas respostas.
using static Nucleo.Simulation;
namespace Nucleo;
internal sealed class ObservedClocks:IRadio
{
    const long First=13676469,Second=13677797;
    long now,origin;
    int index,reads,rechecks;
    readonly bool altered;
    readonly Shared shared=new(){Relay=true,Verified=true,FirstCurve=13564281};
    readonly RxWindow window;
    public Anchor Clock {get;private set;}=new(279628456,First-120547);
    ObservedClocks(bool change)
    {
        altered=change;
        window=new(shared,()=>new Sample(53.25f,now,now),()=>now,delay=>now+=delay,()=>{});
    }
    public Feedback Read()
    {
        reads++;
        var (elapsed,tick,rpm,pwm)=(index,reads) switch{
            (1,1)=>(500,4022567060u,816,-1),
            (1,2)=>(594,4022567209u,816,60),
            (2,1)=>(484,279824162u,824,60),
            (2,2)=>(578,279824310u,824,-1),
            _=>throw new InvalidOperationException("Consulta além da sequência gravada.")};
        Require(now<=origin+elapsed,"tempo virtual anterior ao retorno");
        now=origin+elapsed;
        return new(tick,rpm,102,44,pwm);
    }
    public void Identify()
    {
        rechecks++;
        now+=31;
        Clock=index==1?new(279822268,now):
            new(Clock.Tick+(uint)((now-Clock.At)*16/10)+(altered?22000u:0),now);
        now+=31;
    }
    public void Power(int pct)=>throw new InvalidOperationException();
    public void Heartbeat()=>throw new InvalidOperationException();
    public bool Paint(Scene scene)=>throw new InvalidOperationException();
    public void Dispose(){}
    void Play(int pass)
    {
        reads=0;
        index=pass;
        origin=pass==1?First:Second;
        uint previous=pass==1?279821254u:4022568368u;
        shared.State=new(Phase.Curve,origin,5325,pass==1?816:822,102,40,true,Header:60);
        now=origin+(pass==1?437:422);
        long stamp=pass==1?origin-438:origin;
        Sample? temp=new(53.25f,now,now);
        Feedback initial=pass==1?new(4022566937u,816,102,44,60):new(279824040u,824,102,44,-1);
        var value=window.Confirm(this,RxWindow.Jump(initial.Tick,previous),0,initial,previous,
            origin,now,stamp,CancellationToken.None,ref temp,out var shifted);
        Require(shifted&&shared.Receiver.Last?.Result==RxResult.Clean&&reads==2&&rechecks==pass,
            "seis leituras observadas e conferência do TX");
        if(pass==1){
            Require(value.Tick==4022567209u&&value.Header==60&&window.VerifiedBoard==null&&
                shared.Receiver.Last!.Detail!.Values[19]==-63,"mudança de referência da R8");
            return;
        }
        var actual=window.VerifiedBoard;
        Require(value.Tick==279824310u&&value.Header==-1&&actual.HasValue&&actual.Value.Frame.Tick==279824162u&&
              actual.Value.Frame.Header==60&&actual.Value.At==Second+484,"hora real do sinal intermediário");
        var board=new Motherboard();
        for(int i=2;i>=0;i--)board.Update(origin-350*i,new(101,822,102,1,60),true);
        var accepted=actual!.Value;
        Require(board.Update(accepted.At,accepted.Frame,true)&&board.Update(now,value,true)&&board.Raw==60&&
                board.Update(accepted.At+1200,value,true)&&!board.Update(accepted.At+1201,value,true),
                "a versão não renova o prazo do sinal da placa");
    }
    internal static void Test()
    {
        using var a=new ObservedClocks(false);
        a.Play(1);a.Play(2);
        using var b=new ObservedClocks(true);
        b.Play(1);
        bool failed=false;
        try{b.Play(2);}catch(InvalidDataException){failed=true;}
        Require(failed&&b.rechecks==2&&b.shared.Receiver.Last?.Result==RxResult.Denied&&
                b.window.VerifiedBoard==null,"novo relógio do TX bloqueia a confirmação");
        Console.WriteLine("R8 · seis retornos observados. TX contínuo aceita a volta, TX alterado bloqueia. Prazo do PWM preservado.");
    }
}

