using static Nucleo.Simulation;
namespace Nucleo;

// O mesmo roteiro pode ser compilado contra a R3 (somente --autoteste).
// O relógio e os dois lados do rádio são inteiramente simulados.
internal static class CadenceTest
{
    static byte[] Frame(int k,int count=8)
    {
        byte[] data=new byte[count*120];
        for(int i=0;i<count;i++)
        for(int j=0;j<40;j++)
        {
            int o=i*120+3*j;
            data[o]=(byte)((8*k+i)%64);
            data[o+1]=(byte)(k/8%64);
            data[o+2]=(byte)j;
        }
        return data;
    }
    internal static void Test()
    {
        var p=new Protocol(Pair);
        long now=15000;
        using var dev=new Model(()=>now);
        dev.Identify();
        Shared s=new(){Client=true};
        Colors c=new(p,s);
        Snapshot State()=>c.Decorate(new(Phase.Curve,now),true);
        var rx=dev.Read();
        void Submit(int n,int count=8)
        {
            s.Latest=new(now-70,Frame(n,count),n);
            c.Observe(rx,now);
            c.TrySend(dev,rx,now);
        }
        Submit(1,1);
        now+=250;
        Submit(2);
        int start=State().Submitted-1;
        var a=dev.Read();
        now+=250;
        rx=a;
        Submit(3);
        now+=250;
        rx=dev.Read();
        c.Observe(rx,now);
        var confirmed=State();
        now+=250;
        c.Observe(a,now);
        bool stuck=State().Paused;
        Require(State().Frames==confirmed.Frames,"um eco antigo não duplica a confirmação");
        now+=250;
        Submit(4);
        int resumed=State().Submitted-confirmed.Submitted;
        c=new(p,s);
        s.Latest=new(now-192,Frame(5),5);
        bool late=c.Moving(now);
        s.Latest=new(now+40,Frame(6),6);
        // O Controle consulta o horário depois, não antes, da escrita USB.
        bool during=c.Moving(now+110);
        Console.WriteLine($"Atraso · pausado={stuck} retomados={resumed} abertura={start} intervalo192={late} duranteUSB={during}");
        Require(!stuck&&resumed==8&&start==8&&late&&during,"retomar no lote seguinte sem sacrificar a mudança de perfil");
        VerifySuspensions();
        foreach(uint unknown in new uint[]{0,1,12345,0xF1234567})
            CheckInterrupt(unknown,false);
        CheckInterrupt(0,true);
        CheckInterrupt(1,true);
        Schedule();
    }
    sealed class Fake(Func<long> time,Action<int> advance) : IRadio,IColorClock
    {
        public Anchor Clock {get;private set;}
        internal uint key,feedback;
        internal int count,recal,beats;
        internal int failure;
        internal Action? during;
        long response;
        public void Identify()=>Clock=new(125000,time());
        public void Power(int pct)=>Require(pct is >=60 and <=100,"faixa do controle");
        public void Heartbeat()=>beats++;
        public bool Due=>count>=480&&recal==0;
        public void Refresh(){advance(24);Identify();recal++;}
        public Feedback Read()
        {
            advance(20+count%9);
            if(time()>=response)
            {
                feedback=key;
                response=time()+900;
            }
            return new((uint)(time()*16/10+7000),1900,255,feedback,255);
        }
        public bool Paint(Scene scene)
        {
            if(failure==1)return false;
            if(failure==2)throw new IOException();
            advance(115+count%25);
            key=scene.Key;
            during?.Invoke();
            count++;
            return true;
        }
        public void Dispose(){}
    }
    static void VerifySuspensions()
    {
        foreach(int failure in new[]{0,1,2,3,4,5})
        {
            long now=17000;
            var s=new Shared{Client=true};
            using var dev=new Fake(()=>now,x=>now+=x){failure=failure};
            dev.Identify();
            var c=new Colors(new Protocol(Pair),s,()=>now);
            var baseline=dev.Read();
            s.Latest=new(now,Frame(1),1);
            c.TrySend(dev,baseline,now);
            if(failure==0)c.Observe(baseline,now+1850);
            if(failure==3)c.Observe(baseline with{Scene=dev.key},now+1850);
            if(failure>=4)
            {
                c.Observe(baseline with{Scene=dev.key},now+250);
                c.Observe(baseline with{Scene=111},now+500);
                s.Latest=new(now+750,Frame(2),2);
                c.TrySend(dev,baseline with{Scene=111},now+750);
                Require(dev.count==1&&!c.Decorate(new(Phase.Curve,now)).Paused,"aguardar antes de cobrir uma cena desconhecida");
                c.Observe(baseline with{Scene=failure==4?111:dev.key},now+2400);
            }
            var v=c.Decorate(new(Phase.Curve,now),true);
            var reason=failure switch{0=>LightStop.NoEcho,1=>LightStop.TransferDeadline,2=>LightStop.Transport,
                      3=>LightStop.LateEcho,4=>LightStop.Foreign,_=>LightStop.None};
            Require(v.Light.Reason==reason&&v.Paused==(failure!=5)&&v.Light.Suspensions==(failure!=5?1:0),"motivo RGB separado do estado térmico");
            byte[] data=new byte[Portal.ReplySize+LightMetrics.Size];
            Portal.Reply(data,v,0,0);
            Portal.Delivery4(data,v,s);
            Require(data[3]=='4'&&data[Portal.ReplySize]==(byte)reason&&data[51]==0,"telemetria optativa sem alterar diagnóstico geral");
        }
    }
    static void CheckInterrupt(uint id,bool prolonged)
    {
        long now=15000;
        using var dev=new Model(()=>now);
        dev.Identify();
        Shared s=new(){Client=true,Relay=true,Verified=true};
        Colors c=new(new Protocol(Pair),s);
        var rx=dev.Read();
        bool builtin=id<2;
        int n=0;
        Snapshot Step(uint key)
        {
            rx=rx with{Scene=key};
            s.Latest=new(now-70,Frame(n),++n);
            c.Observe(rx,now);
            c.TrySend(dev,rx,now);
            var v=c.Decorate(new(Phase.Curve,now),true);
            now+=250;
            Require(c.InFlight<=6,"no máximo seis identificadores");
            return v;
        }
        var first=Step(rx.Scene);
        var v=Step(dev.Read().Scene);
        Require(v.Scenes==1&&v.Submitted==16,"uma confirmação anterior");
        for(int i=0;i<5;i++)v=Step(id);
        if(!builtin)
        {
            Require(v.Submitted==16&&v.RadioStats.UnexpectedHigh+v.RadioStats.UnexpectedLow==5,
                    "bloquear ID externo no primeiro ciclo");
            v=Step(id);v=Step(id);v=Step(id);
            Require(v.Paused&&v.Light.Reason==LightStop.Foreign,"conflito persistente suspende a luz");
            return;
        }
        Require(!v.Paused&&v.Light.Waiting==false&&v.Submitted==56&&v.Frames==8,
                "cinco respostas padrão não são confirmações nem conflitos");
        if(prolonged)
        {
            for(int i=0;i<16;i++)v=Step(id);
            Require(v.Paused&&v.Light.Reason==LightStop.NoEcho&&v.RadioStats.Attempts<=12&&v.Frames==8,
                    "perda real permanece limitada");
            return;
        }
        for(int i=0;i<3;i++)v=Step(id);
        Require(!v.Paused&&v.RadioStats.Replaced==3&&v.Frames==8,"nenhum crédito para envios substituídos");
        v=Step(dev.Read().Scene);
        Require(!v.Paused&&v.RadioStats.Recovered==1&&v.RadioStats.Zero+v.RadioStats.One==8&&
                v.RadioStats.Batches==11&&v.Submitted==88&&v.Frames==16&&v.Light.MaxGap==250,
                "recuperação com dados atuais sem lacuna artificial");
        var dst=new byte[Portal.ReplySize+LightMetrics.Size+FeedbackLog.Size];
        Portal.Reply(dst,v,0,0);
        Portal.Delivery5(dst,v,s);
        Require(dst[3]==53&&dst[Portal.ReplySize+LightMetrics.Size+(int)id*4]==8,
                "identificar retornos do firmware sem expor o ID da cena");
    }
    static void Schedule()
    {
        long now=20000,initial=now;
        using var stop=new CancellationTokenSource();
        var s=new Shared{Client=true,Relay=true,LastClient=now};
        var dev=new Fake(()=>now,x=>now+=x);
        int sequence=0;
        long next=0;
        void Publish()
        {
            if(now-initial<15000||now<next)return;
            if(next==0)next=now;
            s.Latest=new(next,Frame(sequence%500),++sequence);
            next+=250;
        }
        dev.during=Publish;
        void Wait(int duration)
        {
            now+=duration+sequence%5;
            s.LastClient=now;
            Publish();
            if(now-initial>=145000)stop.Cancel();
        }
        Sample Sensor()=>new(43+(int)(now/1000%2),now,now);
        new Control(new Protocol(Pair),s,Sensor,()=>dev,()=>{},()=>now,Wait).Run(stop.Token);
        var m=s.State.Light;
        double rate=(m.Batches-1)*8000d/(m.Last-m.First);
        Console.WriteLine($"Controle simulado · {m.Batches} lotes, {m.Changes} mudanças, {rate:F2} q/s, {m.Echoes} ecos, maior intervalo {m.MaxGap} ms, correções de relógio {m.Resyncs}");
        Require(s.State.Phase==Phase.Curve&&!s.State.Paused&&m.Active&&m.Run==1&&m.Resyncs==1&&
                rate>=30&&m.Changes==m.Batches*8&&m.Worst16<=4267&&m.Echoes<m.Batches&&
                dev.beats>=125&&m.MaxWrite is >=115 and <=140,"ritmo realista, sem contagem presumida ou bloqueio do motor");
    }
}
