// Somente dados artificiais. Nenhum rádio, driver, sensor físico, instalação ou mudança de serviço.
using Lumen.Thermal;
using LibreHardwareMonitor.Hardware;
using LibreHardwareMonitor.Hardware.Cpu;
namespace Nucleo;

static partial class Provas
{
    static int checks;
    static void Check(bool choice,string test)
    {
        if(!choice)throw new InvalidDataException("Falha: "+test);
        checks++;
    }
    static void Reject(Func<Plan> build,string test)
    {
        try{build();}
        catch(InvalidDataException){Check(true,test);return;}
        Check(false,test);
    }
    static Signal Temp(int n,string name,float? tj=null,float? offset=null)=>new(n,name,SensorType.Temperature,tj,offset);
    static Plan Amd(uint family,params Signal[] signals)=>Plan.Select(Host.Amd,Vendor.AMD,family,1,2,true,false,signals);
    static Plan Intel(int cores,bool package,params Signal[] signals)=>Plan.Select(Host.Intel,Vendor.Intel,6,1,cores,true,package,signals);
    static void Plans()
    {
        foreach(string chip in new[]{"AMD Ryzen 9 9950X3D","AMD EPYC","AMD Ryzen Threadripper","AMD Athlon","OEM v2"})
            Check(new Host(Host.Amd,chip).Valid,chip);
        foreach(string chip in new[]{"Intel Core i3","Intel Core Ultra","Intel Xeon","Intel Pentium","OEM v3"})
            Check(new Host(Host.Intel,chip).Valid,chip);
        Check(!new Host("other","Ryzen 5 5500").Valid&&!new Host(Host.Amd,"").Valid,"identidade incompleta");
        foreach(uint family in new uint[]{0x17,0x19,0x1a})
        {
            var zen=Amd(family,Temp(4,"CCD #1 (Tdie)"),Temp(2,"Core (Tctl/Tdie)"),Temp(0,"Core Average"));
            Check(zen is {Kind:Channel.Zen,Trip:80}&&zen.Selected.Single().Index==2,"sensor global Zen");
            var zenX=Amd(family,Temp(2,"Core (Tctl)"),Temp(4,"Core (Tdie)"));
            Check(zenX.Kind==Channel.ZenDie&&zenX.Selected[0].Index==4,"preferência Tdie");
            Reject(()=>Amd(family,Temp(0,"Core (Tctl)")),"temperatura de controle isolada");
            Reject(()=>Amd(family,Temp(0,"Core (Tdie)")),"offset ausente");
            Reject(()=>Amd(family,Temp(0,"CCD #1 (Tdie)")),"não usar CCD");
            Reject(()=>Amd(family,Temp(0,"Core (Tctl/Tdie)"),Temp(1,"Core (Tctl/Tdie)")),"sensor repetido");
            Reject(()=>Plan.Select(Host.Amd,Vendor.AMD,family,2,2,true,false,zen.Selected),"soquetes sem identificação distinta");
        }
        foreach(int delta in new[]{10,20,27})
        {
            Check(SensorSet.Package.Die(37.1f,37.1f+delta,0,out int actual)==37.1f&&actual==delta,"offset térmico");
            Check(float.IsNaN(SensorSet.Package.Die(41,41+delta,21,out _)!.Value),"offset alterado");
        }
        Check(SensorSet.Package.Die(null,52,10,out _)==null,"die ausente");
        Check(float.IsNaN(SensorSet.Package.Die(89,null,10,out _)!.Value),"pico ao faltar Tctl");
        Reject(()=>Amd(0x15,Temp(0,"Core (Tctl/Tdie)")),"família sem suporte seguro");
        Check(Amd(0x0F,Temp(0,"Core #1",null,-49),Temp(1,"Core #2",null,-49)).Kind==Channel.AmdCores,"núcleos AMD");
        Reject(()=>Amd(0x0F,Temp(0,"Core #1",null,0),Temp(1,"Core #2",null,-49)),"offset não documentado");
        var pkg=Temp(6,"CPU Package",100);
        foreach(bool package in new[]{true,false})
        {
            var native=Plan.IntelDts(Host.Intel,Vendor.Intel,0x1A,1,8,true,package,
                i=>(uint)(i==6?82:105)<<16);
            Check(native.Selected.Length==(package?1:8)&&native.Trip==(package?80:77),"DTS por capacidade de hardware");
            Check(native.Kind==(package?Channel.IntelPackage:Channel.IntelCores),"fonte térmica sem nome de modelo");
        }
        foreach(uint invalid in new uint[]{0u,0x003b0000u,0x007e0000u,uint.MaxValue})
            Reject(()=>Plan.IntelDts(Host.Intel,Vendor.Intel,6,1,6,true,true,i=>invalid),"sem alvo térmico verificável");
        Reject(()=>Plan.IntelDts(Host.Intel,Vendor.Intel,6,1,6,false,false,i=>throw new Exception()),"DTS ausente");
        Reject(()=>Plan.IntelDts(Host.Amd,Vendor.AMD,6,1,6,true,true,i=>throw new Exception()),"sem acesso indevido");
        var p=Temp(0,"P-Core #1",100);
        var e=Temp(1,"E-Core #1",100);
        var distance=Temp(2,"P-Core #1 Distance to TjMax",100);
        var avg=Temp(3,"CPU Core Average",100);
        var power=new Signal(6,"CPU Package",SensorType.Power,100);
        Check(Intel(2,true,e,p,pkg,distance,avg,power).Kind==Channel.IntelPackage,"pacote, inclusive CPU híbrida");
        Check(Intel(2,false,e,p,distance,avg,power).Selected[0]==p,"ordem pela afinidade dos núcleos");
        Check(Intel(1,false,Temp(0,"CPU Core",75)).Trip==70,"máximo antecipado");
        Check(Intel(2,false,Temp(0,"CPU Core #1",95),Temp(1,"CPU Core #2",70)).Trip==65,"menor limite");
        Check(Plan.Select(Host.Intel,Vendor.Intel,6,2,20,true,true,[pkg]).Label=="CPU Package","Xeon com dois soquetes");
        Reject(()=>Intel(2,false,p,distance,avg,power),"não usar média ou distância");
        Reject(()=>Intel(2,true,pkg,pkg with{Index=12}),"duas leituras globais");
        Reject(()=>Intel(2,false,pkg,p,e),"pacote sem capacidade declarada");
        Reject(()=>Intel(2,false,p,p with{Index=7}),"mesmo núcleo repetido");
        Reject(()=>Intel(2,false,p,e with{Index=0}),"índices em conflito");
        Reject(()=>Plan.Select(Host.Amd,Vendor.Intel,6,1,1,true,true,[pkg]),"fornecedor incorreto");
        foreach(float? bad in new float?[]{0,59,126,float.NaN,float.PositiveInfinity,null})
            Reject(()=>Intel(2,true,pkg with {Tj=bad}),"limite inválido");
        for(int tj=60;tj<=125;tj++)
        {
            Check(Intel(4,true,pkg with{Tj=tj}).Trip==Math.Min(80,tj-5),"limite conservador");
            for(int delta=0;delta<128;delta++)
                Check(Plan.IntelValue(0x80000000u|((uint)delta<<16),tj)==tj-delta,"DTS Intel");
        }
        Check(float.IsNaN(Plan.IntelValue(0x00090000,100))&&float.IsNaN(Plan.IntelValue(uint.MaxValue,100)),"DTS não confirmado");
        Check(Plan.Hottest([39f,48f,41f])==48,"pior núcleo ou soquete");
        Check(Plan.Hottest([39f,null])==null&&Plan.Hottest([])==null,"parcial ou vazio");
        Check(float.IsNaN(Plan.Hottest([null,85])!.Value),"pico com falha parcial");
        Check(Plan.Fresh(39,null,null)==null&&Plan.Fresh(40,40,40)==40,"cache da biblioteca");
        foreach(var bad in new[]{float.NaN,float.NegativeInfinity,0,4.99f,115.5f})
            Check(float.IsNaN(Plan.Fresh(bad,bad,bad)!.Value)&&float.IsNaN(Plan.Hottest([35,bad])!.Value),"descartar medição inválida");
    }
    static void Cooling()
    {
        foreach(int trip in Enumerable.Range(55,26))
        {
            var c=new Regulator(true);
            long now=20000;
            int target=255;
            for(int i=0;i<60;i++)
            {
                var m=c.Step(now,new(44+i%2,now,now){Trip=trip},
                    new((uint)now,target==255?1910:815,target,0,103),true,now);
                if(i>22)Check(m.Ready&&m.Raw==103,"receber a curva da placa");
                target=m.Raw;
                now+=440;
            }
            var hot=new Sample(trip,now,now){Trip=trip};
            var high=c.Step(now,hot,new((uint)now,816,103,0,103),true,now);
            Check(high.Raw==255&&hot.Hot&&hot.TrialLimit&&hot.TooWarm,"corte térmico");
            var peaks=new Peaks();
            var pr=new Progressive();
            peaks.Record(hot);
            peaks.Record(hot with{Celsius=34});
            peaks.Consume(pr,now);
            Check(pr.Percent==100&&pr.Stage==1,"reter pico mesmo entre amostras");
            void Step(float temp)
            {
                now+=300;
                pr.Update(now,new(temp,now,now){Trip=trip},true,true,FanCurve.Default,255,103);
            }
            for(int i=0;i<20;i++)Step(trip-1);
            Check(pr.Percent==100&&pr.Stage==2,"aguardar o resfriamento");
            for(int i=0;i<10;i++)Step(trip-2);
            Check(pr.Percent==100&&pr.Stage==2,"três segundos completos");
            Step(trip-2);
            Check(pr.Stage==3,"retomar gradualmente");
            Step(35);
            Check(pr.Percent>=99,"rampa limitada");
            Check(!(hot with{At=now-1201,End=now}).Fresh(now)&&!(hot with{Trip=81}).Fresh(now),"amostra vencida ou limite excessivo");
        }
    }
    sealed class Fake(bool intel) : ITemperature,IProbe
    {
        public Host Identity=>intel?new Host(Host.Intel,"Intel CPU (simulado)"):new Host(Host.Amd,"AMD CPU (simulado)");
        public string Label=>intel?"CPU Package":"Core (Tctl/Tdie)";
        public int Trip=>intel?68:80;
        public volatile int Depth;
        public int Scans;
        int n;
        public float? Read(){Scans++;return Depth==3?null:41f;}
        public IProbe Dedicated()=>this;
        float? IProbe.Read()=>Depth switch{1=>49,2=>Trip,3=>null,4=>float.NaN,_=>41+((n++%3)*.125f)};
        public void Dispose(){}
    }
    static bool Until(Func<bool> ok,int timeout=2400)
    {
        var clock=System.Diagnostics.Stopwatch.StartNew();
        do{if(ok())return true;Thread.Sleep(30);}while(clock.ElapsedMilliseconds<timeout);
        return ok();
    }
    static void Streams()
    {
        foreach(bool intel in new[]{true,false})
        {
            var input=new Fake(intel);
            using(var aux=new Auxiliary(input))
            {
                for(int i=0;i<120;i++)Check(Plan.Valid(aux.Read()),"temperatura auxiliar");
                Check(input.Scans==3,"leitor avulso sem varreduras após a partida");
                input.Depth=2;
                Check(aux.Read()==input.Trip,"não cobrir um pico");
                input.Depth=4;
                Check(float.IsNaN(aux.Read()!.Value),"não trocar dado inválido pela referência");
                input.Depth=3;
                Check(aux.Read()==null&&aux.Read()==null,"perda da referência");
                try{aux.Read();throw new InvalidDataException("A leitura auxiliar ignorou a perda do sensor");}
                catch(IOException ex) when(ex.Message.Contains("dedicado")){checks++;}
            }
            var s=new Fake(intel);
            using var reader=new Sensor(()=>s);
            Check(Until(()=>reader.Focused&&reader.Latest!=null&&reader.Paired==3),"validar o par");
            Check(reader.Latest!.Trip==s.Trip,"limite no leitor");
            int first=reader.ReferenceCount;
            Check(Until(()=>reader.Readings>=4)&&reader.ReferenceCount==first,"desligar leitura geral na rotina");
            s.Depth=2;
            Check(Until(()=>reader.Latest?.Hot==true),"pico no processo");
            s.Depth=3;
            Check(Until(()=>!reader.Focused&&reader.Latest==null,4300),"perda de sensor");
            s.Depth=0;
            Check(Until(()=>reader.Focused&&reader.Latest!=null,13000),"revalidar antes de retomar");
        }
        var divergent=new Fake(true){Depth=1};
        using var rejected=new Sensor(()=>divergent);
        Check(Until(()=>rejected.DirectCount>=7)&&!rejected.Focused&&rejected.Latest==null,"não aprovar leituras divergentes");
    }
    static int Main(string[] args)
    {
        if(args is ["--inicio"])return FirstTests();
        if(args is ["--primeira",var cookie,var owner,var kind,var path]&&uint.TryParse(owner,out var process))
            return FirstSession(Guid.ParseExact(cookie,"N"),process,kind,path);
        if(args is ["--falha-piloto"])
        {
            foreach(bool intel in new[]{true,false})
            {
                var client=new Shared{Mode=1,Client=true,Relay=true,LastClient=Time.Now};
                using var pulses=new Timer(_=>Interlocked.Exchange(ref client.LastClient,Time.Now),null,0,180);
                var input=new Fake(intel);
                using var reader=new Sensor(()=>input);
                client.Reader=reader;
                Check(Until(()=>reader.Focused&&reader.Latest!=null),"pré-validação ativa");
                using var lose=new Timer(_=>input.Depth=intel?4:3,null,600,Timeout.Infinite);
                long start=Time.Now;
                try{Pilot.ValidateReader(client,reader);return 1;}catch(IOException){}
                long elapsed=Time.Now-start;
                Check(client.Cause==Issue.Sensor&&client.State.Phase==Phase.Warming&&elapsed>=600&&elapsed<4500,
                    "interromper a troca diante de uma perda ou dado inválido");
                Console.WriteLine($"{input.Identity.VendorId} simulado · transferência bloqueada na pré-validação em {elapsed} ms.");
            }
            return 0;
        }
        if(args is ["--validar-piloto"])
        {
            var client=new Shared{Mode=1,Client=true,Relay=true,LastClient=Time.Now};
            using var pulses=new Timer(_=>Interlocked.Exchange(ref client.LastClient,Time.Now),null,0,180);
            using var stable=new Sensor(()=>new Fake(false));
            client.Reader=stable;
            Pilot.ValidateReader(client,stable);
            Check(stable.Focused&&stable.Readings>=102&&stable.ReferenceCount==3&&
                  client.State.Phase==Phase.Warming&&client.Cause==Issue.None,"pré-validação separada do rádio");
            Console.WriteLine($"Pré-validação AMD simulada: {stable.Readings} medições, {stable.ReferenceCount} leituras gerais de qualificação, intervalo máx. {stable.LongestGap} ms.");
            stable.Dispose();
            var fail=new Fake(true);
            using var unstable=new Sensor(()=>fail);
            client.Reader=unstable;
            Check(Until(()=>unstable.Focused&&unstable.Latest!=null),"entrada no piloto");
            fail.Depth=2;
            try{Pilot.ValidateReader(client,unstable);return 1;}catch(IOException){}
            Check(client.Cause==Issue.Warm&&client.State.Phase==Phase.Warming,"bloquear antes da pausa do serviço");
            Console.WriteLine("Limite antecipado Intel simulado recusou a transferência antes do controle.");
            return 0;
        }
        if(args is ["--resposta",var vendor])
        {
            var input=new Fake(vendor=="Intel");
            using var sensor=new Sensor(()=>input);
            Check(Until(()=>sensor.Focused&&sensor.Latest!=null),"primeira amostra");
            var state=new Shared{Reader=sensor,Mode=1,Relay=true};
            var snapshot=new Snapshot(Phase.Warming,Time.Now,4100);
            byte[] data=new byte[Portal.ReplySize+LightMetrics.Size+FeedbackLog.Size+RxLog.Size+
                RxDetail.Size+PageStats.Size+Pulse.Size+4+Portal.CurveInfo+Portal.WatchInfo];
            Portal.Reply(data,snapshot,state.Mode,0);
            Portal.Record(data,state);
            Portal.Delivery14(data,snapshot,state,Time.Now);
            Console.WriteLine(Convert.ToBase64String(data));
            return 0;
        }
        if(args is ["--simular-tempo",var session,var who] && uint.TryParse(who,out var readerPid))
            return DiagnosticoCpu.Run(Guid.ParseExact(session,"N"),readerPid,()=>new Fake(true));
        if(args is ["--simular-tempo"])return DiagnosticoCpu.Run(simulated:()=>new Fake(true));
        Plans();Cooling();
        Console.WriteLine($"Seleção e proteção: {checks} verificações em memória.");
        Streams();
        Console.WriteLine($"Total: {checks}. Inclui perda, retorno da fonte e divergência simulados.");
        return 0;
    }
}
