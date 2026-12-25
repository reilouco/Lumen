using static Nucleo.Simulation;
namespace Nucleo;

// Reproduz a distribuição dos retornos medida em 21/12. Nem informações
// de velocidade nem identificadores de teste são enviados a dispositivos.
internal static class DeliveryTest
{
    static readonly int[] Distances=[1000,984,766,1000,1000,1250,734,1016,1000];
    internal static void Test()
    {
        foreach(int delay in new[]{0,250,750,1000,1250})Run(delay);
        Failure();
        Unexpected();
        Interrupted();
        Encoding();
    }
    static void Encoding()
    {
        var s=new Shared{LastGap=6};
        byte[] raw=new byte[Portal.ReplySize];
        Snapshot snap=new(Phase.Curve,100,Submitted:264);
        Portal.Reply(raw,snap,0,0);
        Require(raw[3]==49&&raw[50]==0&&raw[51]==0,"compatibilidade com o Studio inicial");
        Portal.Delivery(raw,snap,s);
        Require(raw[3]==50&&raw[50]==8&&raw[51]==96,"somente dados de entregas e interrupções");
    }
    static byte[] Frame(int k,int count=8)
    {
        byte[] v=new byte[count*120];
        for(int i=0;i<8&&i<count;i++)
        {
            v[120*i]=(byte)(1+k%63);
            v[120*i+7]=(byte)i;
            v[120*i+119]=(byte)(k/63+1);
        }
        return v;
    }
    static void Run(int spacing)
    {
        long now=20000;
        using var dev=new Model(()=>now){Capture=[]};
        dev.Identify();
        var shared=new Shared{Client=true};
        var light=new Colors(new Protocol(Pair),shared);
        Feedback rx=dev.Read();
        long next=now+(spacing==0?Distances[0]:spacing);
        int returned=0;
        Snapshot view=new(Phase.Waiting,0);
        for(int n=0;n<40;n++,now+=250)
        {
            if(now>=next)
            {
                returned++;
                rx=dev.Read();
                next+=spacing==0?Distances[returned%Distances.Length]:spacing;
            }
            light.Observe(rx,now);
            shared.Latest=new(now-80,Frame(n),n);
            light.TrySend(dev,rx,now);
            view=light.Decorate(new(Phase.Curve,now),true);
            Require(!view.Paused&&light.InFlight is >=1 and <=6,"retornos independentes");
            Require(view.Frames==returned*8&&view.Scenes==returned,"eco não atribuído a lote anterior");
            Require(view.Submitted==(n+1)*8&&dev.Paints==n+1,"uma entrega nova a cada 250 ms");
        }
        // Mudança de perfil com um lote ainda em trânsito, inclusive o caso
        // em que o receptor pula quatro identificadores de uma vez.
        shared.Latest=new(now,Frame(47,1),44);
        light.TrySend(dev,rx,now);
        int after=dev.Paints;
        Require(after==41,"cor final enviada na primeira oportunidade");
        now+=440;
        light.Observe(dev.Read(),now);
        light.TrySend(dev,dev.Read(),now);
        view=light.Decorate(new(Phase.Curve,now),true);
        Require(view.Frames==returned*8+1&&view.Submitted==321&&view.Still&&view.Preview![0]==48&&
                dev.Paints==after,"travar cor sem duplicações");
        if(spacing==0)Console.WriteLine($"Retornos medidos reproduzidos · {view.Submitted-1} quadros submetidos em 10 s, {(view.Scenes-1)*8} nos lotes com eco.");
    }
    static void Failure()
    {
        long now=11000;
        using var dev=new Model(()=>now){NoColor=true};
        dev.Identify();
        var s=new Shared{Client=true};
        var light=new Colors(new Protocol(Pair),s);
        for(int n=0;n<21;n++,now+=250)
        {
            light.Observe(dev.Read(),now);
            s.Latest=new(now,Frame(n),n);
            light.TrySend(dev,dev.Read(),now);
        }
        var state=light.Decorate(new(Phase.Curve,now),true);
        Require(state.Paused&&state.Frames==0&&state.Submitted==48&&dev.Paints==6,"sem eco, seis lotes no máximo");
        s.Latest=null;
        s.ResumeLight=1;
        light.Resume(true);
        light.TrySend(dev,dev.Read(),now);
        Require(dev.Paints==6,"retomar exige nova seleção");
    }
    static void Unexpected()
    {
        long now=9000;
        using var dev=new Model(()=>now);
        dev.Identify();
        var s=new Shared{Client=true};
        var light=new Colors(new Protocol(Pair),s);
        var rx=dev.Read();
        s.Latest=new(now,Frame(0),0);
        light.TrySend(dev,rx,now);
        now+=250;
        var unknown=rx with{Scene=1234};
        light.Observe(unknown,now);
        s.Latest=new(now,Frame(1),1);
        light.TrySend(dev,unknown,now);
        Require(dev.Paints==1,"não cobrir um efeito imprevisto");
        light.Observe(unknown,now+1800);
        Require(light.Decorate(new(Phase.Curve,now+1800)).Paused,"pausar no efeito estranho");
    }
    static void Interrupted()
    {
        long now=5000;
        using var dev=new Model(()=>now);
        dev.Identify();
        var s=new Shared{Client=true};
        var light=new Colors(new Protocol(Pair),s);
        var rx=dev.Read();
        for(int i=0;i<3;i++)
        {
            s.Latest=new(now,Frame(i),i);
            light.TrySend(dev,rx,now);
            now+=250;
        }
        s.Client=false;s.Latest=null;
        now+=400;
        light.Observe(dev.Read(),now);
        light.TrySend(dev,dev.Read(),now);
        now+=440;
        light.Observe(dev.Read(),now);
        Require(dev.Paints==4&&light.Decorate(new(Phase.Curve,now),true).Still,"sem cliente, congelar o último quadro");
    }
}
