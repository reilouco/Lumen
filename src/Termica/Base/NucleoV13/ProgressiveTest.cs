using static Nucleo.Simulation;
namespace Nucleo;

internal static class ProgressiveTest
{
    internal static void Test()
    {
        foreach(var (temp,pct) in new (float,int)[]{(5,40),(45,40),(55,45),(60,50),(65,60),
            (69.875f,70),(70,70),(70.125f,70),(71.625f,75),(75,85),(79.875f,99),(80,100),
            (84,100),(float.NaN,100),(float.PositiveInfinity,100),(4,100)})
            Require(Progressive.Minimum(temp)==pct,"piso "+temp);
        int prior=40;
        for(int i=40;i<=640;i++)
        {
            int pct=Progressive.Minimum(i/8f);
            Require(pct>=prior&&pct-prior<=1&&pct<=100,"sem salto no passo do sensor");
            prior=pct;
        }
        // Pontos da R9, separados por até um minuto: só comparar o piso
        // instantâneo. Não inferir a temperatura entre duas amostras.
        float[] observed=[63.88f,69.12f,68.75f,66.62f,68f,65.75f,64f,68.12f,64.5f,53.5f,56f,54f,49.75f,53.12f,51.38f,51.25f,51.75f,53.62f,54.5f,48.62f,53f,50.75f,53f,48.5f,56.12f,53.38f,47.12f,50f,47.12f,46.25f,46.38f,45.88f,46.25f,48.5f];
        var floors=observed.Select(t=>Progressive.Minimum(t)).ToArray();
        Require(floors.Min()==40&&floors.Max()==68,"intervalo instantâneo da R9");
        Console.WriteLine($"R9 · {observed.Length} pontos esparsos, piso calculado {floors.Min()}–{floors.Max()}% com entrada 60/255");
        var c=new Regulator(true);
        long now=20000;
        int previous=255;
        Motor Step(float temp,int header=60,bool hold=false,int ms=250,int? pwm=null)
        {
            now+=ms;
            var m=c.Step(now,new(temp,now,now),new((uint)now,760+1140*(previous-102)/153,
                pwm??previous,0,header,65,20),true,now,holdDuty:hold);
            previous=m.Raw;
            return m;
        }
        void Start()
        {
            c=new Regulator(true);previous=255;
            for(int i=0;i<27;i++)Require(Step(44+i%2).Raw==255,"máximo de partida");
            Require(Step(45).Raw==102,"piso baixo após partida");
        }
        Start();
        Require(Step(55).Pct==45&&Step(60).Pct==50&&Step(65).Pct==60&&Step(70).Pct==70&&Step(75).Pct==85,
            "aumento por patamares, sem máximo a 70");
        for(int i=0;i<8;i++)Require(Step(40).Pct==85,"retenção curta");
        for(int i=0;i<16;i++)Require(Step(40,ms:1000).Pct==Math.Max(40,82-i*3),"descida gradual");
        for(int raw=60;raw<=255;raw++)
            Require(Step(44+raw%2,raw).Raw==Math.Max(102,raw),"pedido maior da placa preservado byte a byte");
        Require(Step(55,60,true).Raw==255&&Step(55).Pct==45,"sem queda até retorno limpo");
        Require(Step(65,201).Raw==201&&Step(65,60).Pct==60,"mínimo e sinal independentes");
        Require(Step(78,60,true).Pct==94,"aquecimento durante confirmação");
        Require(Step(80).Phase==Phase.Hot&&previous==255&&Step(42).Ready&&previous==255,
            "pico e primeira amostra fria ainda a 100%");
        Start();
        Require(Step(70).Pct==70&&Step(71,0).Phase==Phase.SensorLost&&previous==255,"perda de CPU_FAN");
        Start();
        Require(Step(68).Pct==66&&Step(float.NaN).Phase==Phase.SensorLost&&previous==255,"sensor inválido em carga");
        Start();
        Require(Step(62,ms:1201).Phase==Phase.SignalLost&&previous==255,"atraso de rádio");
        Start();
        for(int i=0;i<12;i++)Step(67,pwm:102);
        Require(previous==255&&Step(45).Phase==Phase.Fault,"eco permanentemente abaixo do piso");
        Start();
        Require(Step(70).Raw==179&&c.Guard==70&&c.Requested==179,"resolução do comando");
        var state=new Shared{Relay=true,Verified=true,Forwarded=3,FirstCurve=now-5000};
        var snapshot=new Snapshot(Phase.Curve,now,7000,1330,179,70,Header:60,Aim:179,Guard:70,CpuLow:c.CpuLow,CpuHigh:c.CpuHigh);
        Require(RxWindow.Safe(state,snapshot,new(70,now,now),now+10,now,now+1,default,true),"correção com alvo térmico confirmado");
        Require(!RxWindow.Safe(state,snapshot with{Pwm=102},new(70,now,now),now+10,now,now+1,default,true),"eco antigo recusado");
        byte[] report=new byte[Portal.ReplySize+LightMetrics.Size+FeedbackLog.Size+RxLog.Size+RxDetail.Size+PageStats.Size+Pulse.Size+4];
        Portal.Reply(report,snapshot,0,0);
        Portal.Record(report,state);
        Portal.Delivery10(report,snapshot,state);
        Require(report.AsSpan()[..4].SequenceEqual("SLRA"u8)&&report.AsSpan()[^4..].SequenceEqual(new byte[]{179,70,65,20})&&
            Motherboard.Read(report[^2],report[^1])==report[49],"diagnóstico em bytes, só de saída");
        state.State=snapshot with{Temp=6000,Pct=50,Guard=50,Aim=128,Pwm=128};
        var cpu=new Sample(60,now,now);
        Require(Startup.Check(state,cpu,true,3,200,false,now,out bool ready)==Issue.None&&ready,"partida acima de 45");
        state.State=state.State with{Pwm=102};
        Require(Startup.Check(state,cpu,true,3,200,false,now,out ready)==Issue.None&&!ready,"eco sem proteção recusado");
    }
}

