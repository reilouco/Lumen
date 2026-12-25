// Tempo virtual. Usa Control.Run de produção e não enumera nem toca USB.
using static Nucleo.Simulation;
namespace Nucleo;

internal sealed class ReturnLossTest(string fault):IRadio
{
    const long Begin=20000,Cut=35000;
    readonly Shared shared=new();
    readonly CancellationTokenSource cancel=new();
    readonly List<int> writes=[];
    bool returned,closed,refuse;
    long now=Begin,failure=-1,sent=-1,stable=-1,partial=-1;
    int requested=60,low,silent,checks,echoes;
    uint scene;
    public Anchor Clock{get;private set;}
    uint Tick()=>unchecked((uint)(now*16/10+(fault=="volta-contador"?0xFFFFFFFFL-56600:4300)));
    public Feedback Read()
    {
        if(!returned&&now>=Cut)
        {
            if(failure<0){failure=now;low=requested;}
            silent++;
            now+=115;
            if(silent==2)
            {
                if(fault=="pacote")throw new InvalidDataException("Resposta sem vínculo.");
                if(fault=="pwm")throw new BoardDetected();
                if(fault=="suspenso")shared.Wake=1;
                if(fault=="tarde")now+=500;
            }
            throw new TimeoutException("sem RX");
        }
        if(returned&&requested==100)echoes++;
        return new(Tick(),19*requested,Protocol.Duty(requested),scene);
    }
    public void Identify()
    {
        if(failure<0||returned){Clock=new(Tick(),now);return;}
        checks++;
        now+=26;
        if(fault=="tx-ausente")throw new IOException("Sem TX.");
        if(fault=="tx-diferente"&&checks==2)throw new InvalidDataException("Outro TX.");
        if(fault=="tx-reinicio")Clock=new((uint)(100+checks*41),now);
        else if(fault=="tx-antigo")Clock=new(Tick(),now-180);
        else if(fault=="tx-parado"&&checks==2)Clock=new(Clock.Tick,now);
        else Clock=new(Tick(),now);
        if(checks==2)
        {
            if(fault=="dono")refuse=true;
            if(fault=="parada")shared.End=true;
            if(fault=="cancelado")cancel.Cancel();
            if(fault=="demora")now+=370;
            if(fault=="retomada")shared.Wake=1;
        }
    }
    void Owner(){if(refuse)throw new IOException("Outro controlador.");}
    public void Power(int pct)
    {
        if(failure>=0&&!returned)
        {
            writes.Add(pct);sent=now;
            if(fault=="escrita")throw new IOException("Interrupção no envio.");
        }
        if(returned&&pct<100&&partial<0)partial=now;
        requested=pct;
    }
    public void Heartbeat()=>Require(failure<0||returned,"sem pulso durante silêncio");
    public bool Paint(Scene s)
    {
        Require(failure<0||returned,"sem iluminação durante silêncio");
        scene=s.Key;
        return true;
    }
    public void Dispose()=>closed=true;
    void Wait(int delay)
    {
        now+=delay;
        if(returned&&shared.Loss==ReturnLoss.MaxAfterReconnect&&stable<0)
        {
            Require(echoes>=3,"não atribuir três ecos ao pedido sem RX");
            stable=now;
        }
        if(returned&&now-failure>18000)cancel.Cancel();
        if(now>Cut+25000)throw new Exception("Modelo fora do prazo.");
    }
    void Pass()=>new Control(new Protocol(Pair),shared,()=>new(43+(int)(now/1000%3),now,now),
        ()=>this,Owner,()=>now,Wait).Run(cancel.Token);
    object Run()
    {
        bool expected=fault is "so-rx" or "volta-contador";
        bool lost=false;
        try{Pass();}
        catch(Exception ex) when(ex is IOException or InvalidDataException or TimeoutException){lost=true;}
        Require(closed&&lost&&low is >=60 and <95&&silent==2&&!shared.Verified&&
                shared.State.Phase==Phase.SignalLost&&!shared.State.Full,"perda real no modelo "+fault);
        var status=shared.Loss;
        if(expected||fault=="escrita")
        {
            Require(checks==2&&writes.SequenceEqual(new[]{100})&&sent-failure is >0 and <=570,
                    "somente um comando endereçado de máximo "+fault);
            Require(status==(expected?ReturnLoss.ToTransmitter:ReturnLoss.WriteFault),
                    "um envio ao TX não confirma a fan");
        }
        else Require(writes.Count==0&&status is ReturnLoss.None or ReturnLoss.Withheld,"impedir envio "+fault);
        var buf=new byte[Portal.ReplySize];
        Portal.Record(buf,shared);
        Require(buf[62]==(byte)status&&buf[63]==0,"preservar diagnóstico de RX");
        if(expected)
        {
            // O comando pode não ter chegado. Recomeçar no nível anterior.
            now+=650;returned=true;closed=false;requested=low;
            shared.Recovering=true;
            Pass();
            Require(shared.Loss==ReturnLoss.MaxAfterReconnect&&stable>sent&&partial-stable>=8500&&
                    requested<95&&closed,"retomar com novas confirmações");
        }
        cancel.Dispose();
        return new{caso=fault,pct_anterior=low,consultas_extra_tx=checks,pedidos_pct=writes,
            pedido_ms=sent<0?(long?)null:sent-failure,estado_sem_retorno=status.ToString(),
            maximo_reconfirmado=stable>0,primeira_reducao_ms=partial<0?(long?)null:partial-failure};
    }
    internal static object[] Test()
    {
        return new[]{"so-rx","volta-contador","tx-ausente","tx-diferente","tx-reinicio","tx-antigo","tx-parado",
               "demora","dono","parada","cancelado","retomada","escrita","pacote","pwm","suspenso","tarde"}
               .Select(x=>new ReturnLossTest(x).Run()).ToArray();
    }
    internal static int Report()
    {
        var data=new{escopo="Modelo com relógio virtual. Sem hardware, USB, UAC ou serviços. Tempos ilustrativos.",
                     casos=Test(),studio=ClientLossTest.Test()};
        Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(data,new System.Text.Json.JsonSerializerOptions{WriteIndented=true}));
        return 0;
    }
}
