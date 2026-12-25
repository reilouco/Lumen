namespace Nucleo;

// Nunca enumera USB ou serviços. O rádio de teste usa o mesmo controle e o
// mesmo contrato IPC da instalação, com relógio real ou virtual.
internal sealed class Model(Func<long> time) : IRadio
{
    internal int Pct=60,Commands,Queries,Heartbeats,Paints;
    internal bool Identified,Fail,Stuck,Closed,NoColor;
    internal int Raw;
    internal Func<int>? Header;
    internal Action<int>? Trace;
    internal List<Scene>? Capture;
    uint scene;
    public Anchor Clock {get;private set;}
    public Feedback Read()
    {
        if(Fail)throw new IOException("Rádio simulado desligado.");
        Queries++;
        int level=Stuck?60:Pct;
        return new((uint)(time()*16/10+21000),19*level,Raw>0&&!Stuck?Raw:Protocol.Duty(level),scene,Header?.Invoke()??-1);
    }
    public void Identify(){Identified=true;Clock=new((uint)(time()*16/10+21000),time());}
    public void Power(int pct)
    {
        if(!Identified || Closed || Queries<3||Fail)throw new InvalidOperationException("Saída prematura.");
        Raw=0;
        Pct=pct;Commands++;Trace?.Invoke(pct);
    }
    public void Forward(int raw)
    {
        if(Header==null||raw is <102 or >255||!Identified||Closed||Queries<3||Fail)
            throw new InvalidOperationException("Repasse inválido.");
        Raw=raw;Pct=Motherboard.Percent(raw);Commands++;Trace?.Invoke(Pct);
    }
    public void Heartbeat()=>Heartbeats++;
    public bool Paint(Scene s)
    {
        if(!Identified||Closed||Fail)throw new InvalidOperationException("Pintura prematura.");
        if(!NoColor)scene=s.Key;
        Paints++;Capture?.Add(s);
        return true;
    }
    public void Dispose()=>Closed=true;
}

internal static class Simulation
{
    internal static readonly Binding Pair=new(Convert.FromHexString("020000000001"),Convert.FromHexString("020000000002"),3,4);
    static readonly Protocol p=new(Pair);
    internal static int Run(Guid key,bool relay=false)
    {
        var shared=new Shared{Mode=2,Relay=relay};
        long start=Time.Now,detached=0;
        using var cancel=new CancellationTokenSource(60000);
        var task=new Portal(shared,Portal.Name+"."+key.ToString("N")).Run(cancel.Token);
        using var identity=System.Security.Principal.WindowsIdentity.GetCurrent();
        if(relay)_=new CurveChannel(shared,CurveChannel.Name+"."+key.ToString("N"),identity.User!,_=>{}).Run(cancel.Token);
        Sample Temp()=>new(43+(Time.Now-start)/1000%3,Time.Now,Time.Now);
        var control=new Control(p,shared,Temp,()=>new Model(()=>Time.Now){Header=relay?()=>105:null},()=>{},()=>Time.Now,
            ms=>{
                Thread.Sleep(ms);
                long now=Time.Now;
                if(shared.Client)detached=0;
                else if(!shared.EverConnected)shared.End=now-start>12000;
                else if(detached==0)detached=now;
                else if(now-detached>1850)shared.End=true;
            });
        control.Run(cancel.Token);
        cancel.Cancel();
        try{task.GetAwaiter().GetResult();}catch(OperationCanceledException){}
        return 0;
    }
    // Dados sintéticos fixos. A comparação externa usa uma implementação
    // independente em Python, inclusive o empacotamento dos 40 pontos.
    internal static int Vectors()
    {
        using var output=Console.OpenStandardOutput();
        void Write(byte[][] packets){foreach(var q in packets)output.Write(q);}
        foreach(int i in Enumerable.Range(60,41))Write(p.Power(i));
        Write(p.Clock());
        for(int i=0;i<40;i++)
        {
            byte[] data=new byte[120];data[i*3+i%3]=64;
            Write(p.Colors(data,0).Reports);
        }
        byte[] all=Enumerable.Range(0,960).Select(i=>(byte)(i%65)).ToArray();
        for(int n=0;n<8;n++)Write(p.Colors(all,n).Reports);
        return 0;
    }
    static int checks;
    internal static void Require(bool ok,string detail)
    {
        if(!ok)throw new InvalidDataException("Falha na simulação de "+detail);
        checks++;
    }
    internal static void Reject(Action action,string detail)
    {
        try{action();}catch(InvalidDataException){checks++;return;}
        throw new Exception("Faltou recusa de "+detail);
    }
    static void ParseTests()
    {
        byte[] raw=new byte[46];
        raw[0]=16;raw[1]=1;Pair.Fan.CopyTo(raw,4);Pair.Tx.CopyTo(raw,10);
        raw[16]=3;raw[17]=4;raw[21]=15;raw[23]=1;raw[28]=24;raw[32]=7;raw[33]=4;raw[40]=255;raw[45]=28;
        var r=p.Parse(raw);
        Require(r==new Feedback(15,1796,255,0,0),"leitura RX");
        raw[2]=30;raw[3]=21;
        Require(p.Parse(raw).Header==105,"PWM da placa com vínculo válido");
        foreach(int i in new[]{0,1,4,10,16,17,21,22,23,28,32,35,37,39,45})
        {
            byte[] modified=raw.ToArray();modified[i]=i==21?(byte)1:(byte)(modified[i]^0x81);
            Reject(()=>p.Parse(modified),"identidade "+i);
        }
        var board=raw.ToArray();board[32]|=0x30;
        bool refused=false;
        try{p.Parse(board);}catch(BoardDetected){refused=true;}
        Require(refused,"entrega ao 4+2");
        Reject(()=>p.Parse(raw[..45]),"truncamento");
        var same=raw.Concat(raw[4..]).ToArray();same[1]=2;
        Reject(()=>p.Parse(same),"duplicata");
        var tx=new byte[13];Pair.Tx.CopyTo(tx,1);tx[0]=17;tx[10]=2;
        Require(p.Master(tx)==2,"TX");
        tx[1]++;
        Reject(()=>p.Master(tx),"outro TX");
        foreach(int i in new[]{0,59,101})Reject(()=>p.Power(i),"limite");
        Reject(()=>p.Colors(new byte[240],0),"dois quadros");
        Reject(()=>p.Colors(new byte[120],1),"fase de cor");
        Reject(()=>p.Colors(Enumerable.Repeat((byte)65,120).ToArray(),0),"limite de intensidade");
    }
    static void PipeTests()
    {
        var shared=new Shared();var portal=new Portal(shared,"sim");
        byte[] raw=new byte[Portal.RequestSize];"SLI1"u8.CopyTo(raw);
        Require(portal.Accept(raw,1)&&shared.Client&&shared.Latest==null,"somente leitura");
        raw[4]=1;raw[135]=64;
        Require(portal.Accept(raw,2)&&shared.Latest!.Data[119]==64,"LED 40");
        foreach(int i in new[]{0,4,5,6,7,11,15,16,135,136,975})
        {
            var bad=raw.ToArray();bad[i]=255;
            Reject(()=>portal.Accept(bad,3),"pacote "+i);
        }
        raw[4]=8;raw[975]=5;
        Require(portal.Accept(raw,4)&&shared.Latest!.Data.Length==960,"oito quadros");
        raw[5]=1;
        Reject(()=>portal.Accept(raw,4),"encerramento com pixels");
        raw[4]=0;raw.AsSpan(16).Clear();
        Require(!portal.Accept(raw,5)&&shared.Latest==null,"despedida");
        raw[6]=1;
        Reject(()=>portal.Accept(raw,6),"retomada e encerramento juntos");
        raw[5]=0;raw[4]=1;
        Reject(()=>portal.Accept(raw,6),"retomada com imagem antiga");
        raw[4]=0;shared.Mode=1;
        Reject(()=>portal.Accept(raw,6),"retomada no ensaio");
        shared.Mode=0;shared.State=new(Phase.Curve,10,Paused:true);
        Require(portal.Accept(raw,10)&&shared.ResumeLight==1&&shared.Latest==null,"só nova cena");
    }
    static void TestControl(string scenario)
    {
        long time=20000,initial=time,frame=0;
        var shared=new Shared{Client=true,LastClient=time};
        var sim=new Model(()=>time){Trace=a=>Require(a is >=60 and <=100,"faixa PWM"),
            Stuck=scenario=="eco",NoColor=scenario is "sem-cor" or "retomar",Capture=new()};
        bool trial=scenario is "piloto" or "aborto";
        if(trial)shared.Mode=1;
        Sample? Sensor()
        {
            var t=time-initial;
            if(scenario=="perda"&&t>=13000)return null;
            if(scenario=="demora"&&t>=13000)return new(39,time-1300,time);
            if(scenario=="alerta"&&t>13000||scenario=="aborto"&&t>13500)return new(83,time,time);
            if(scenario=="invalida"&&t>13000)return new(float.NaN,time,time);
            if(scenario=="fria")return new(37,time,time);
            return new(44+(int)(t/1000%2),time,time);
        }
        void Wait(int duration)
        {
            time+=duration;
            long age=time-initial;
            if(scenario=="retomar"&&age>=14500&&sim.NoColor&&shared.State.Paused)
            {
                sim.NoColor=false;
                shared.ResumeLight=1;
            }
            if(scenario=="porta"&&age>=12000)sim.Fail=true;
            if(scenario=="interface"&&age is >=12000 and <18000){shared.Client=false;shared.AppLost=true;}
            if(scenario=="partida"&&age>=13000)shared.Client=false;
            if(scenario=="agendamento"&&age>=12500&&age<14000)time+=2350;
            if(scenario=="controle"&&age>=14000)shared.End=true;
            if(shared.Client)
            {
                shared.LastClient=time;
                var data=new byte[scenario=="movimento"?960:120];
                data[117]=scenario=="movimento"?(byte)(frame%64):(byte)64;
                shared.Latest=new Input(time,data,++frame);
            }
            if(age>=(scenario=="fria"?48000:26000))cancel!.Cancel();
        }
        using var source=new CancellationTokenSource();
        cancel=source;
        var control=new Control(p,shared,Sensor,()=>sim,
            ()=>{if(scenario=="ocupado")throw new InvalidDataException("Dono");},()=>time,Wait,trial);
        try{control.Run(source.Token);}
        catch(InvalidDataException) when(scenario=="ocupado"){}
        catch(IOException) when(scenario=="porta"){}
        Require(sim.Closed,"liberação");
        switch(scenario)
        {
            case "ocupado":Require(sim.Commands==0&&sim.Paints==0,"dono");break;
            case "porta":Require(sim.Fail,"USB perdido");break;
            case "piloto":Require(Pilot.Qualifies(shared)&&sim.Pct==100,"ensaio");break;
            case "aborto":Require(shared.Aborted&&shared.Cause==Issue.Limit&&sim.Pct==100&&shared.Recovery==0,"corte");break;
            case "movimento":Require(sim.Paints>85&&shared.State.Frames>660&&sim.Heartbeats>=24,"animação");break;
            case "retomar":Require(sim.Paints==2&&!shared.State.Paused&&sim.Pct<80&&shared.State.Scenes==1,"retomar luz sem tocar na curva");break;
            case "sem-cor":Require(sim.Paints==1&&shared.State.Paused&&sim.Pct<80,"isolamento RGB");break;
            case "partida":case "normal":
                Require(shared.State.Phase==Phase.Curve&&sim.Pct is >=64 and <=68&&sim.Paints==1&&
                    sim.Capture[0].Preview[117]==64&&sim.Capture[0].Preview.Count(c=>c!=0)==1,"curva sem interface");break;
            default:Require(sim.Pct==100&&shared.State.Phase!=Phase.Curve,scenario);break;
        }
    }
    static CancellationTokenSource? cancel;
    static void WakeTests()
    {
        long now=15000;
        var shared=new Shared{Client=true,LastClient=now};
        var a=new Model(()=>now);
        Sample Temp()=>new(38+(int)(now/1000%3),now,now);
        void Wait(int delay)
        {
            now+=delay;
            shared.LastClient=now;
            shared.Latest=new Input(now,new byte[120],now);
            if(now>=37000){now+=60000;Interlocked.Exchange(ref shared.Wake,1);}
        }
        new Control(p,shared,Temp,()=>a,()=>{},()=>now,Wait).Run(CancellationToken.None);
        Require(a.Closed&&a.Pct<100&&!shared.Verified&&shared.Latest==null&&shared.Recovering,
            "suspensão com curva e descarte dos pixels antigos");
        long start=now;
        bool maximum=false,reduced=false;
        using var limit=new CancellationTokenSource();
        var b=new Model(()=>now);
        b.Trace=pct=>{
            if(now-start<10000)
            {
                Require(pct==100,"máximo após suspensão");
                maximum=true;
            }
            if(pct<100)reduced=true;
        };
        new Control(p,shared,Temp,()=>b,()=>{},()=>now,ms=>{
            now+=ms;
            if(now-start>=23500)limit.Cancel();
        }).Run(limit.Token);
        Require(maximum&&reduced&&b.Closed&&b.Identified&&shared.Verified&&shared.State.Phase==Phase.Curve&&
            b.Paints==0&&!shared.Recovering,"reidentificação com dados novos ao acordar");
        byte[] receipt=new byte[Portal.ReplySize];
        Portal.Record(receipt,shared);
        Require(receipt[60]==0&&receipt[61]==2&&shared.FirstCurve is >15000 and <37000,
            "a interface já existia ao iniciar");
        var alone=new Shared();
        alone.OnCurve(120);
        alone.Client=true;
        alone.OnCurve(130);
        Portal.Record(receipt,alone);
        Require(receipt[60]==1&&receipt[61]==0&&alone.FirstCurve==120,
            "curva antes da interface preservada na reconexão");
    }
    static void LogonTests()
    {
        var xml=$"""
          <Task xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
          <Principals><Principal id="P"/></Principals><Settings><Enabled>true</Enabled></Settings>
          <Triggers><LogonTrigger/></Triggers><Actions><Exec><Command>"{VendorLogon.Application}"</Command>
          <Arguments>--background</Arguments></Exec></Actions></Task>
          """;
        string before=VendorLogon.Stamp(xml);
        Require(before.Length==64&&before==VendorLogon.Stamp(xml.Replace("true","false")),
            "preservar a assinatura da tarefa original");
        Require(before!=VendorLogon.Stamp(xml.Replace("id=\"P\"","id=\"Q\"")),"mudança de responsável");
        foreach(var changed in new[]{xml.Replace("--background","--outro"),xml.Replace("LogonTrigger","BootTrigger"),
                    xml.Replace(VendorLogon.Application,VendorLogon.Application+".old")})
        {
            bool refused=false;
            try{VendorLogon.Stamp(changed);}catch(InvalidOperationException){refused=true;}
            Require(refused,"não alterar outra tarefa");
        }
    }
    // Simula atrasos compatíveis com o que já foi registrado no cabo
    // original em 19/12 e 21/12. Não são medições físicas do novo serviço.
    static void DelayedFeedback()
    {
        foreach(bool slow in new[]{false,true})
        {
            long now=15000,start=now;
            var shared=new Shared{Mode=1,Client=true,LastClient=now};
            var model=new Delayed(()=>now,slow);
            var controller=new Control(p,shared,()=>new(44+(int)(now/1000%2),now,now),
                ()=>model,()=>{},()=>now,
                ms=>{
                    now+=ms;
                    shared.LastClient=now;
                    if(now-start>=30100)throw new IOException("Prazo da simulação excedido.");
                    byte[] data=new byte[960];
                    data[117]=(byte)(now%65);
                    shared.Latest=new Input(now,data,now);
                },true);
            controller.Run(CancellationToken.None);
            Require(model.Closed&&model.Pct==100&&now-start<30000,"giro final e prazo");
            Require(slow?(!Pilot.Qualifies(shared)&&shared.Aborted):
                Pilot.Qualifies(shared)&&shared.State.Scenes>0,
                $"eco assíncrono, parado={slow}, tempo={now-start}, alto={shared.High}, parcial={shared.Reduced}, recuperação={shared.Recovery}");
        }
    }
    sealed class Delayed(Func<long> time,bool stuck):IRadio
    {
        long issued=-1,again=-1,lastLow=-1;
        uint scene;
        long painted=-1;
        uint pending;
        readonly List<(long stamp,int value)> history=new();
        public bool Closed;
        public int Pct=60;
        public Anchor Clock{get;private set;}
        public void Identify()=>Clock=new(17000,time());
        public void Power(int pct)
        {
            if(issued<0)issued=time();
            if(pct<98)lastLow=time();
            else if(lastLow>=0&&again<0)again=time();
            Pct=pct;history.Add((time(),pct));
        }
        public Feedback Read()
        {
            long t=time();
            if(painted>0&&t-painted>=240)scene=pending;
            int prior=history.LastOrDefault(x=>x.stamp<=t-980).value;
            int baseRpm=history.LastOrDefault(x=>x.stamp<=t-1500).value;
            int rpm=baseRpm==0?1066:baseRpm*19;
            if(issued>=0&&t-issued<4100)
                rpm=(t-issued) switch{<2030=>1066,<3547=>1329,_=>1624};
            if(again>0&&t-again<4100)
                rpm=(t-again) switch{<2030=>1310,<3547=>1444,_=>1640};
            if(stuck&&again>0)rpm=1310;
            return new((uint)(t*16/10+17000),rpm,prior==0?137:Protocol.Duty(prior),scene);
        }
        public void Heartbeat(){}
        public bool Paint(Scene s){pending=s.Key;painted=time();return true;}
        public void Dispose()=>Closed=true;
    }
    static void CheckRetained()
    {
        long now=15000;
        using var model=new Model(()=>now);
        model.Identify();
        byte[] rgb=new byte[120];rgb[111]=64;
        model.Paint(p.Colors(rgb,0));
        var s=new Shared{Client=true,Latest=new(now,rgb,1)};
        var c=new Colors(p,s);
        Snapshot State()=>c.Decorate(new(Phase.Curve,now),true);
        c.TrySend(model,model.Read(),now);
        Require(State().Preview==null&&model.Paints==1,"uma única leitura não confirma a cor anterior");
        now+=440;c.Observe(model.Read(),now);
        var v=State();
        Require(v.Still&&v.Retained&&v.Preview![111]==64&&v.Scenes==0&&v.Frames==0&&model.Paints==1,
                "cor mantida no receptor, sem reenvio");
        byte[] reply=new byte[Portal.ReplySize];
        Portal.Reply(reply,v,0,0);
        Require(reply[5]==28&&reply[175]==64&&reply[176]==0,"identificação da cena conservada");
        byte[] next=new byte[120];next[0]=64;
        s.Latest=new(now,next,2);
        c.TrySend(model,model.Read(),now);
        Require(!State().Still&&!State().Retained&&State().Preview==null,"nova escrita em trânsito");
        now+=440;c.Observe(model.Read(),now);
        v=State();
        Require(v.Still&&!v.Retained&&v.Scenes==1&&v.Frames==1&&v.Preview![0]==64&&v.Preview[111]==0
                &&model.Paints==2,"um ponto novo substituiu o anterior");
        c=new Colors(p,s);
        c.TrySend(model,model.Read(),now);
        model.Paint(p.Colors(rgb,0));
        now+=440;c.Observe(model.Read(),now);
        Require(State().Paused&&State().Preview==null,"identificador alterado não comprova a cena anterior");
    }
    static void CheckReasons()
    {
        var s=new Shared{Mode=1,Client=true,LastClient=3000};
        Require(Pilot.Check(s,null,3000)==Issue.Sensor,"sensor indisponível");
        Require(Pilot.Check(s,new(57,3000,3000),3000,true)==Issue.Warm,"repouso");
        Require(Pilot.Check(s,new(65,3000,3000),3000)==Issue.Limit,"corte");
        Require(Pilot.Check(s,new(46,4500,4500),4500)==Issue.Studio,"interface");
        Require(Pilot.Evidence(s)==Issue.High,"falta máximo inicial");
        s.Verified=true;s.High=3;
        Require(Pilot.Evidence(s)==Issue.Reduced,"falta redução");
        s.Reduced=3;
        Require(Pilot.Evidence(s)==Issue.Recover,"falta recuperação");
        s.Recovery=3;
        Require(Pilot.Evidence(s)==Issue.Close,"falta encerramento");
        s.Remember(Issue.Sensor);s.Remember(Issue.Close);
        var receipt=new byte[Portal.ReplySize];
        Portal.Record(receipt,s);
        Require(s.Cause==Issue.Sensor&&receipt[63]==1&&receipt[62]==0&&!Pilot.Qualifies(s),"primeiro motivo preservado");
        var service=new Shared();
        service.Remember(Issue.Radio);
        Require(service.Cause==Issue.None,"o serviço permanente não herda o erro do ensaio");
    }
    internal static int Test()
    {
        StabilityTest.Test();
        SensorReadTest.Test();
        TemperatureTest.Test();
        ProgressiveTest.Test();
        RecoveryTest.Test();
        DeliveryTest.Test();
        CadenceTest.Test();
        RxWindowTest.Test();
        PageTest.Test();
        ObservedClocks.Test();
        Pulse.Test();
        UpgradeTest.Test();
        MotherboardTest.Test();
        ParseTests();PipeTests();ModelHandover.Test();WakeTests();LogonTests();DelayedFeedback();
        SignalTest.Test();ReturnLossTest.Test();ClientLossTest.Test();CheckReasons();CheckRetained();
        foreach(string name in new[]{"normal","ocupado","alerta","eco","perda","fria","agendamento","invalida",
                "controle","demora","porta","interface","movimento","sem-cor","retomar","partida","piloto","aborto"})TestControl(name);
        Require(Regulator.Target(40)==60&&Regulator.Target(55)==75&&Regulator.Target(70)==100&&
            Regulator.Target(83)==100&&Regulator.Target(float.NaN)==100,"curva base");
        Console.WriteLine($"OK · {checks} verificações em memória, sem abrir dispositivos ou serviços.");
        return 0;
    }
}
