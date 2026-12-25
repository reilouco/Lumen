// Modelo de uma SL já identificada. Nenhum acesso a USB, sensor, registro ou serviços.
using static Nucleo.Simulation;
namespace Nucleo;

internal sealed class SignalTest(string fault):IRadio
{
    readonly Shared s=new(){Client=true};
    readonly CancellationTokenSource end=new();
    long now=15000;
    const long Cut=29000;
    long Since=>now-Cut;
    long loss=-1,firstMax=-1,firstPartial=-1,restarted=-1;
    int pre,requested=60,identities,after,reads,colors;
    bool closed,raised,denied;
    uint scene;
    Feedback last;
    public Anchor Clock {get;private set;}
    public Feedback Read()
    {
        if(Since>=0&&fault!="sensor")
        {
            if(loss<0){loss=now;pre=requested;}
            reads++;
            if(fault=="congelada"&&Since<2200||fault=="duplicada"&&reads==1)return last;
            if(fault is not ("congelada" or "duplicada"))
            {
                if(reads==1||fault=="silencio")
                {
                    now+=100;
                    throw new TimeoutException("sem pacote");
                }
                if(reads==2)
                {
                    if(fault=="mesmo")return last;
                    if(fault=="tempo")now+=430;
                    if(fault=="reinicio")return last with{Tick=3};
                    if(fault=="placa")throw new BoardDetected();
                    if(fault=="diferente")throw new InvalidDataException("outro vínculo");
                    if(fault=="cancelar")end.Cancel();
                }
            }
        }
        last=new((uint)(now*16/10+1100),19*requested,Protocol.Duty(requested),scene);
        return last;
    }
    public void Identify()
    {
        identities++;
        Clock=new(last.Tick,now);
        if(identities==2&&fault=="dono")denied=true;
        if(identities==2&&fault=="tx")throw new InvalidDataException("outro transmissor");
    }
    void Owner()
    {
        if(denied)throw new IOException("ocupado");
    }
    public void Power(int pct)
    {
        if(loss>=0)
        {
            after++;
            if(pct==100&&firstMax<0)firstMax=now;
            if(pct<100&&firstMax>=0&&firstPartial<0)firstPartial=now;
            if(fault=="duplicada"&&reads==1)Require(pct>=pre,"nenhuma redução na duplicata");
            if(fault=="congelada"&&Since<2200)Require(pct>=pre,"nenhuma redução no silêncio");
        }
        requested=pct;
    }
    public void Heartbeat()
    {
        if(loss>=0&&fault is not ("breve" or "congelada" or "duplicada" or "sensor"))
            throw new Exception("Pulso indevido.");
    }
    public bool Paint(Scene p)
    {
        colors++;
        if(loss>=0&&fault!="duplicada")
            Require(firstMax>=0&&now-firstMax>=10000,"cor aguarda a retomada");
        if(loss>=0&&fault=="duplicada")Require(reads>1,"cor não usa retorno antigo");
        scene=p.Key;
        return true;
    }
    public void Dispose()=>closed=true;
    Sample? Temp()
    {
        if(fault=="sensor"&&Since is >=0 and <2500)
        {
            if(loss<0){loss=now;pre=requested;}
            return null;
        }
        return new(41+(int)(now/1000%3),now,now);
    }
    void Wait(int delay)
    {
        now+=delay;
        if(loss>=0&&s.State.Phase==Phase.Curve&&firstMax>0&&restarted<0)restarted=now;
        s.LastClient=now;
        var pixels=new byte[120];pixels[117]=(byte)(now/101%63+1);
        s.Latest=new Input(now,pixels,now);
        if(Since>25000)end.Cancel();
    }
    void Run()
    {
        var control=new Control(new Protocol(Pair),s,Temp,()=>this,Owner,()=>now,Wait);
        try{control.Run(end.Token);}
        catch(Exception ex) when(ex is InvalidDataException or IOException or TimeoutException){raised=true;}
        finally{end.Dispose();}
        Require(loss>0&&closed&&pre is >=60 and <95&&colors>1,"fase anterior a "+fault);
        switch(fault)
        {
            case "duplicada":
                Require(!raised&&requested<80&&firstMax<0,"amostra repetida breve");break;
            case "congelada":
            case "breve":
            case "sensor":
                int ms=fault=="breve"?600:fault=="congelada"?1600:0;
                Require(!raised&&firstMax>=loss&&firstMax-loss<=ms&&firstPartial-firstMax>=10000&&
                    restarted>firstMax&&s.Verified&&requested<95&&(fault=="sensor"||identities==2),
                    $"recuperação {fault}, máximo {firstMax-loss}, curva {restarted-loss}, parcial {firstPartial-loss}");
                break;
            default:
                Require(raised&&reads==2&&after==0&&firstMax<0&&!s.Verified&&s.Latest==null,
                   "sem escrita depois de "+fault);break;
        }
    }
    internal static void Test()
    {
        foreach(var scenario in new[]{"duplicada","congelada","breve","sensor","silencio","mesmo",
                        "tempo","reinicio","placa","diferente","cancelar","dono","tx"})
            new SignalTest(scenario).Run();
    }
}
