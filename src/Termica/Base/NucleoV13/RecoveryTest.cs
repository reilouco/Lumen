using static Nucleo.Simulation;
namespace Nucleo;

internal static class RecoveryTest
{
    static readonly byte[] custom=[5,37,43,51,50,68,71,75,92,80,100,0,0,0,0,0,0,0,0,0,0,0,0,0];
    internal static void Test()
    {
        Tables();
        var reg=new Regulator(true);
        var heat=new Progressive();
        long now=15000;
        int duty=255;
        var alternate=FanCurve.Parse(custom);
        Motor Step(float temp=45,int input=60,bool confirmed=true,bool hold=false,int ms=250,
                   int? echo=null,int? rpm=null,FanCurve? curve=null)
        {
            now+=ms;
            var m=reg.Step(now,new(temp,now,now),new((uint)now,rpm??(duty*19*100/255),echo??duty,0,input,32,10),
                confirmed,now,holdDuty:hold,policy:curve);
            duty=m.Raw;
            return m;
        }
        void Boot()
        {
            heat=new();reg=new(true,heat);duty=255;
            for(int i=0;i<32;i++)Step(44+i%2);
            Require(duty==102,"amostra anterior ao pico");
        }
        Boot();
        Require(Step(79.875f).Pct==99,"antes do limite");
        for(int i=0;i<20;i++)Require(Step(80+i%3).Phase==Phase.Hot&&duty==255,"calor sustentado");
        for(int i=0;i<12;i++)Require(Step(78).Pct==100&&heat.Stage==2,"aguardar 3 s");
        Require(Step(78.125f).Pct==100&&heat.Remaining==30,"histerese reinicia");
        for(int i=0;i<13;i++)Require(Step(70).Pct==100,"nova janela de 3 s");
        Require(heat.Stage==3,"rampa habilitada");
        for(int i=1;i<=40;i++)Require(Step(70).Pct==100-3*i/4,"rampa de 100 a 70");
        Require(heat.Stage==0&&Step(75).Pct==85,"volta sem reiniciar");
        Require(Step(80).Pct==100&&Step(40).Pct==100,"novo pico");
        for(int i=0;i<25;i++)Require(Step(42,hold:true).Pct==100,"eco pendente impede a queda");
        for(int i=0;i<13;i++)Require(Step(42).Pct==100,"tempo controlado");
        Require(Step(41,ms:1000).Pct==97,"ritmo real");
        Require(Step(41,input:253).Raw==253,"CPU_FAN durante rampa");
        Require(Step(79.5f).Pct==99,"subir sem aguardar");
        Require(Step(80).Phase==Phase.Hot&&Step(79).Raw==255,"pico durante a descida");
        for(int i=0;i<18;i++)Require(Step(77,rpm:1550).Pct==100,"sem confirmação do máximo");
        Require(Step(70).Pct==100&&Step(70).Pct==100&&Step(70).Pct==100,"três retornos válidos");
        for(int i=0;i<25;i++)Step(44+i%2);
        Require(duty<255&&duty>102,"queda em curso");
        Require(Step(float.NaN).Phase==Phase.SensorLost&&duty==255,"sensor ausente na rampa");
        for(int i=0;i<45;i++)Require(Step(45+i%2).Pct==100,"revalidar antes de desacelerar");
        // Após perda de sensor, somar os 10 s de revalidação e a retenção
        // de partida às janelas normais. Nunca permitir um degrau na saída.
        for(int i=0;i<115;i++)
        {
            int prior=Motherboard.Percent(duty);
            Require(prior-Step(43+i%2).Pct is >=0 and <=1,"rampa após revalidar o sensor");
        }
        Require(duty==102,$"retorno ao piso após sensor {duty}");
        Boot();
        var peaks=new Peaks();
        peaks.Record(new(81,now,now));peaks.Record(new(60,now+180,now+180));
        peaks.Consume(heat,now+190);
        Require(Step(60).Raw==255&&heat.Stage==2,"pico entre duas leituras do dongle");
        for(int i=0;i<11;i++)Step(57);
        peaks.Record(new(78.125f,now,now));peaks.Consume(heat,now);
        Require(Step(60).Raw==255&&heat.Remaining==30,"pico intercalado durante a espera");
        Require(Step(50,input:0).Phase==Phase.SensorLost&&duty==255,"sem sinal da placa");
        Boot();
        Step(82);
        for(int i=0;i<12;i++)Step(55,echo:102);
        Require(Step(46).Phase==Phase.Fault&&duty==255,"falha real continua retida");
        Boot();
        Require(Step(55,curve:alternate).Pct==55,"curva personalizada em tempo real");
        Require(Step(44).Pct==55,"baixar o ajuste respeita a rampa");
        Require(Step(81).Pct==100,"limite independe do perfil");
        for(int i=0;i<13;i++)Require(Step(70,curve:alternate).Pct==100,"trocar tabela durante arrefecimento");
        for(int i=0;i<41;i++)Step(70,curve:alternate);
        Require(reg.Guard==77&&duty==Progressive.ToByte(77),"retoma a curva configurada");
        Require(Step(70,input:223,curve:alternate).Raw==223,"a placa ainda pode pedir mais");
        Boot();
        Step(83);
        for(int i=0;i<100;i++)Require(Step(44+i%2,input:255).Raw==255,"máximo prolongado pela placa");
        for(int i=1;i<=20;i++)Require(Step(45).Pct==100-3*i/4,$"queda após a placa, amostra {i} alvo {100-3*i/4} medido {reg.Guard}");
        Boot();
        Step(82);
        for(int i=0;i<12;i++)Step(68);
        Require(Step(43,ms:1301).Phase==Phase.SignalLost&&duty==255,"atraso nunca conta como arrefecimento");
        reg=new(true,heat);
        for(int i=0;i<32;i++)Require(Step(43).Raw==255,"reabrir o rádio não apaga o pico");
        for(int i=0;i<105;i++)
        {
            int prior=Motherboard.Percent(duty);
            Require(prior-Step(44+i%2).Pct is >=0 and <=1,"rampa após reabrir o rádio");
        }
        Require(duty==102,"retorno após reconexão");
        VirtualGame();
    }

    static void VirtualGame()
    {
        long now=10000,begin=now,release=-1,drop=-1;
        var state=new Shared{Relay=true};
        var model=new Model(()=>now){Header=()=>60};
        using var cancel=new CancellationTokenSource();
        int last=100;
        bool hot=false,back=false;
        Sample Sensor()
        {
            long t=now-begin;
            float c=t switch {<12000=>45+t/1000%2,<15500=>81,<18000=>79,<36000=>70,_=>44+t/1000%2};
            return new(c,now,now);
        }
        void Wait(int delay)
        {
            long t=now-begin;
            if(state.State.Phase==Phase.Hot){Require(model.Raw==0&&model.Pct==100,"pico no motor");hot=true;}
            if(t>=18000)
            {
                if(release<0)release=t;
                if(model.Pct<100&&drop<0)drop=t;
                Require(last-model.Pct is >=0 and <=2,$"descida sem salto no rádio t={t} {last} → {model.Pct} {state.State.Phase}");
                if(t is >32000 and <36000)Require(model.Pct==70,"regresso a 70%");
                if(model.Pct==40&&state.State.Phase==Phase.Curve)back=true;
                last=model.Pct;
            }
            if(t>=51000)cancel.Cancel();
            now+=delay;
        }
        new Control(new Protocol(Pair),state,Sensor,()=>model,()=>{},()=>now,Wait).Run(cancel.Token);
        Require(hot&&back&&drop-release is >=3000 and <4400&&state.Verified,"jogo no mesmo motor");
        Console.WriteLine($"R11 · jogo virtual 81 → 79 → 70 → 45 °C · primeira redução {drop-release} ms após esfriar, 100 → 70 → 40%.");
    }
    static void Tables()
    {
        var table=FanCurve.Parse(custom);
        Require(table.At(37)==43&&table.At(68)==71&&table.At(70)==77&&table.At(80)==100,"interpolação personalizada");
        var raw=CurveChannel.Encode(table);
        Require(CurveChannel.Decode(raw).Bytes.SequenceEqual(custom),"recarga da curva salva");
        for(int i=0;i<raw.Length;i++)
        {
            raw[i]^=1;Reject(()=>CurveChannel.Decode(raw),"registro corrompido");raw[i]^=1;
        }
        foreach(var (i,b) in new (int,byte)[]{(0,0),(0,11),(1,15),(2,35),(3,37),(3,36),
              (4,42),(6,45),(8,76),(8,101),(9,81),(9,79),(10,99),(11,1),(23,1)})
        {
            var altered=custom.ToArray();altered[i]=b;Reject(()=>FanCurve.Parse(altered),"tabela insegura "+i);
        }
        var shared=new Shared{Relay=true,Verified=true,FirstCurve=1000};
        using var id=System.Security.Principal.WindowsIdentity.GetCurrent();
        int saves=0;
        var channel=new CurveChannel(shared,"virtual",id.User!,_=>{if(++saves==2)throw new IOException();});
        var request=new byte[64];"SLQ1"u8.CopyTo(request);
        Require(channel.Apply(request)==0&&saves==0,"leitura sem escrita");
        request[4]=1;
        FanCurve.Default.Bytes.CopyTo(request.AsSpan(8));
        table.Bytes.CopyTo(request.AsSpan(32));
        shared.Mode=1;
        Require(channel.Apply(request)==3&&saves==0,"piloto não edita");
        shared.Mode=0;
        request[63]=1;
        Require(channel.Apply(request)==1&&saves==0,"campo desconhecido");
        request[63]=0;
        Require(channel.Apply(request)==0&&saves==1&&shared.Policy.Bytes.SequenceEqual(custom),"salvar");
        Require(channel.Apply(request)==2&&saves==1,"evitar sobrescrita concorrente");
        table.Bytes.CopyTo(request.AsSpan(8));FanCurve.Default.Bytes.CopyTo(request.AsSpan(32));
        Require(channel.Apply(request)==4&&shared.Policy.Bytes.SequenceEqual(custom),"falha preserva curva ativa");
        Require(channel.Apply(request)==0&&shared.Policy.Bytes.SequenceEqual(FanCurve.Default.Bytes),"restaurar padrão");
    }
}
