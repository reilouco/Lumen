namespace Nucleo;

static partial class Provas
{
    sealed class LateRadio:IRadio
    {
        public Anchor Clock=>new(40000,1000);
        public bool Busy;
        public int Writes;
        public uint Seen=778;
        public Feedback Read()=>new(815,1500,170,Seen,130);
        public void Identify()=>throw new InvalidOperationException();
        public void Power(int pct)=>throw new InvalidOperationException("Potência não pertence às cores");
        public void Forward(int raw)=>throw new InvalidOperationException();
        public void Heartbeat()=>throw new InvalidOperationException();
        public bool Paint(Scene scene)
        {
            Writes++;
            if(Busy)return false;
            Seen=scene.Key;
            return true;
        }
        public void Dispose(){}
    }
    static void DeadlineTests()
    {
        var p=new Protocol(Simulation.Pair);
        foreach(var scenario in new[]{"recuperação","duplo","persistente","estranho","tempo","piloto","parado","sem validação"})
        {
            bool trial=scenario=="piloto";
            var state=new Shared{Mode=trial?(byte)1:(byte)0,Client=true,Relay=true,Verified=scenario!="sem validação"};
            var colors=new Colors(p,state);
            var dev=new LateRadio{Busy=true};
            long now=1500;
            Snapshot Status()=>colors.Decorate(new(Phase.Curve,now));
            void Frame(int n)
            {
                var data=new byte[960];
                for(int i=0;i<8;i++)data[i*120]=(byte)(n*9+i);
                state.Latest=new(now-30,data,n);
                colors.TrySend(dev,dev.Read(),now);
            }
            Frame(1);
            Check(dev.Writes==1&&Status().Submitted==0&&Status().Frames==0&&colors.InFlight==0,"não contar envio incompleto");
            if(trial||!state.Verified){Check(Status().Paused,"modo estrito");continue;}
            Check(!Status().Paused,"não bloquear por um único atraso");
            now+=10;Frame(2);
            Check(dev.Writes==1,"não repetir sem retorno fresco");
            if(scenario=="estranho")dev.Seen++;
            now+=scenario=="tempo"?970:240;
            colors.Observe(dev.Read(),now);
            if(scenario is "tempo" or "estranho")
            {
                Check(Status().Paused,"não ignorar troca ou perda do receptor");
                Check(Status().Light.Reason==(scenario=="estranho"?LightStop.Foreign:LightStop.TransferDeadline),"motivo");
                continue;
            }
            if(scenario=="parado")
            {
                state.Client=false;state.Latest=null;
                colors.TrySend(dev,dev.Read(),now);
                Check(dev.Writes==1,"nenhum comando após saída");continue;
            }
            if(scenario is "duplo" or "persistente")
            {
                Frame(3);
                now+=250;colors.Observe(dev.Read(),now);
            }
            dev.Busy=scenario=="persistente";
            Frame(4);
            if(dev.Busy){Check(Status().Paused&&Status().Light.Reason==LightStop.TransferDeadline,"limite de atrasos");continue;}
            Check(Status().Submitted==8&&Status().Frames==0,"aguardar confirmação de quadro novo");
            now+=250;
            colors.Observe(dev.Read(),now);
            Check(Status() is {Frames:8,Scenes:1,Paused:false}&&Status().Light.Skipped==(scenario=="duplo"?2:1),"retomar somente lote novo");
        }
        var sc=new Shared{Mode=0,Relay=true,Verified=true,Client=true};
        var light=new Colors(p,sc);
        var radio=new LateRadio();
        int submitted=0,missed=0;
        for(int i=0;i<=3600;i++)
        {
            int now=1500+250*i;
            light.Observe(radio.Read(),now);
            if(i==3600)break;
            radio.Busy=(i%17) is 5 or 6;
            var frame=new byte[960];
            for(int j=0;j<8;j++){frame[120*j]=(byte)((i+j)%61);frame[120*j+67]=(byte)((i>>4)%63);}
            sc.Latest=new(now-68,frame,i+1);
            light.TrySend(radio,radio.Read(),now);
            if(radio.Busy)missed++;else submitted++;
        }
        var result=light.Decorate(new(Phase.Curve,902000));
        Check(!result.Paused&&result.Frames==submitted*8&&result.Light.Skipped==missed&&radio.Writes==3600,"teste de duração");
        Console.WriteLine($"Atrasos USB: {missed} prazos excedidos em 3600 ciclos, {result.Frames} quadros confirmados, {result.Light.Suspensions} suspensões.");
    }
}
