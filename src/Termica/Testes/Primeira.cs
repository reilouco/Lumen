// Exclusivo do projeto de testes. Não registra serviços nem abre o rádio.
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

static partial class Provas
{
    static byte[] Packet(Binding b,uint tick,bool relay=true)
    {
        byte[] raw=new byte[PageReader.Length];
        raw[0]=16;raw[1]=1;
        if(relay){raw[2]=30;raw[3]=21;}
        b.Fan.CopyTo(raw,4);b.Tx.CopyTo(raw,10);
        raw[16]=b.Channel;raw[17]=b.Slot;
        B.WriteUInt32BigEndian(raw.AsSpan(18),tick);
        raw[23]=1;raw[28]=24;raw[32]=7;raw[33]=4;raw[40]=255;raw[45]=28;
        return raw;
    }
    static byte[] MasterPage(Binding b,uint tick)
    {
        byte[] tx=new byte[64];tx[0]=17;b.Tx.CopyTo(tx,1);
        B.WriteUInt32BigEndian(tx.AsSpan(7),tick);
        return tx;
    }
    static Enrollment Proof(Binding b,bool relay,Binding? mustMatch=null)
    {
        var d=new Discovery();
        int calls=0;
        byte[] Identify(Binding id)
        {
            Check(Enrollment.Same(b,id),"canal de consulta");
            return MasterPage(id,(uint)(31000+calls++*210));
        }
        Check(d.Observe(new byte[PageReader.Length],Identify,mustMatch)==null&&calls==0,"página vazia");
        Check(d.Observe(Packet(b,10,relay),Identify,mustMatch)==null,"aguardar avanço");
        Check(d.Observe(Packet(b,10,relay),Identify,mustMatch)==null,"ignorar repetida");
        var fw=Packet(b,15,relay);fw[2]=128;fw[3]=32;
        Check(d.Observe(fw,Identify,mustMatch)==null,"não interpretar firmware");
        Check(d.Observe(Packet(b,200,relay),Identify,mustMatch)==null&&calls==1,"duas leituras");
        var info=d.Observe(Packet(b,600,relay),Identify,mustMatch);
        Check(calls==2&&info is {Rpm:1796,Samples:4}&&info.Header==(relay?105:0),"prova TX/RX");
        info!.Match(b,relay);
        return info;
    }
    static void Refuses<T>(Action check,string name) where T:Exception
    {
        try{check();}catch(T){Check(true,name);return;}
        Check(false,name);
    }
    sealed class InstallModel(int fault=0):IFreshSystem
    {
        public string Order="";
        bool running;
        public void Stage(){Order+="S";if(fault==1)throw new IOException();}
        public void StartAndCheck(){Order+="V";if(fault is 2 or 5)throw new IOException();running=true;}
        public void Automatic(){Order+="A";if(fault==3)throw new IOException();if(fault==4)running=false;}
        public bool Running()=>running;
        public bool Revert(){Check(!running,"não parar único controlador");Order+="R";return fault!=5;}
    }
    static int FirstTests()
    {
        var b=Simulation.Pair;
        foreach(byte ch in Enumerable.Range(1,39).Select(i=>(byte)i))
        foreach(byte slot in Enumerable.Range(1,13).Select(i=>(byte)i))
        foreach(bool via in new[]{true,false})
        {
            var device=b with{Channel=ch,Slot=slot};
            var p=Proof(device,via);
            var prior=Proof(device,via,p.Pair);
            Check(prior.Json()==p.Json(),"formatação");
        }
        foreach(int i in new[]{0,1,16,17,22,23,28,29,30,31,34,36,38,45})
        {
            var frame=Packet(b,250);frame[i]^=0x81;
            Refuses<InvalidDataException>(()=>Discovery.FromPage(frame,null),"quebra de identidade "+i);
        }
        var original=Packet(b,102);var lost=original.ToArray();
        lost.AsSpan(10,6).Clear();
        Refuses<Discovery.Unpaired>(()=>Discovery.FromPage(lost,null),"sem par");
        var external=original.ToArray();external[32]|=0x30;
        Refuses<BoardDetected>(()=>Discovery.FromPage(external,null),"4+2");
        Refuses<InvalidDataException>(()=>Discovery.FromPage(original[..46],null),"página incompleta");
        foreach(int i in new[]{4,10,16,17})
        {
            var moved=original.ToArray();moved[i]++;
            Refuses<InvalidDataException>(()=>Discovery.FromPage(moved,b),"outro vínculo "+i);
        }
        var duplicate=original.ToArray();duplicate[1]=2;
        original.AsSpan(4,42).CopyTo(duplicate.AsSpan(46));
        Refuses<InvalidDataException>(()=>Discovery.FromPage(duplicate,null),"duas SLs");
        var noGuess=new Discovery();
        Check(noGuess.Observe(duplicate,_=>throw new Exception("consulta sem dono"))==null &&
            !noGuess.SawReceiver,"sem seleção entre duas SLs");
        duplicate[46]++;duplicate[70]=14;
        Refuses<InvalidDataException>(()=>Discovery.FromPage(duplicate,b),"outra no mesmo mestre");
        duplicate[52]++;
        Check(Enrollment.Same(Discovery.FromPage(duplicate,null),b),"aparelho vizinho");
        var vicinity=duplicate.ToArray();vicinity[1]=1;
        duplicate.AsSpan(46,42).CopyTo(vicinity.AsSpan(4,42));
        var recovering=new Discovery();
        int calls=0;
        byte[] Identify(Binding i)=>MasterPage(i,(uint)(700+200*calls++));
        Check(recovering.Observe(vicinity,Identify)==null&&calls==0,"vizinho não escolhe canal");
        Check(recovering.Observe(original,Identify)==null&&calls==1,"primeira identificação");
        Check(recovering.Observe(vicinity,Identify)==null&&calls==1,"sem contato extra");
        Check(recovering.Observe(Packet(b,168),Identify)==null&&calls==1,"após o vizinho");
        Check(recovering.Observe(Packet(b,804),Identify)?.Relay==true&&calls==2,"par após página sem a SL");
        var monitor=new PassiveDiscovery(b);
        var pilot=new Protocol(b){Audit=monitor};
        for(uint i=0;i<6;i++)
        {
            var next=duplicate.ToArray();
            B.WriteUInt32BigEndian(next.AsSpan(18),500+240*i);
            if((i&1)==0)next[2]=128;
            var actual=pilot.ReadCandidate(next);
            Check(actual==new Protocol(b).ReadCandidate(next),"observador sem alteração do piloto");
            Check(monitor.FirstRead()==(i==0),"apenas uma consulta de descoberta");
            if(i==0)monitor.Transmitter(MasterPage(b,5));
            if(i==2)Check(pilot.Master(MasterPage(b,19))==19,"TX original no piloto");
            Check(monitor.Confirmed==(i==5),"marco após três PWM e TX verdadeiro");
        }
        var unknown=new PassiveDiscovery(b with{Slot=5});
        unknown.Transmitter(MasterPage(b,19));
        for(uint i=0;i<5;i++)unknown.Receiver(Packet(b,i+42));
        unknown.Transmitter(MasterPage(b,40));
        Check(!unknown.Confirmed,"descoberta independente exige coincidência final");
        var skipped=new PassiveDiscovery(b);
        skipped.Transmitter(otherTx(b));
        for(uint i=0;i<5;i++)skipped.Receiver(Packet(b,i+42));
        Check(!skipped.Confirmed,"não aceitar outro TX com a mesma opção");
        CardAndMaster(b);
        static byte[] otherTx(Binding x){var page=MasterPage(x,300);page[1]++;return page;}
        var other=MasterPage(b,205);other[1]++;
        Refuses<InvalidDataException>(()=>new Discovery().Observe(original,_=>other),"TX desconhecido");
        var steady=new Discovery();
        for(uint i=0;i<2;i++)steady.Observe(Packet(b,5+i),id=>MasterPage(id,9));
        Refuses<InvalidDataException>(()=>steady.Observe(original,id=>MasterPage(id,9)),"relógio TX parado");
        Refuses<InvalidDataException>(()=>steady.Observe(Packet(b,101),id=>MasterPage(id,12)),"relógio RX regressivo");
        var mix=new Discovery();mix.Observe(original,id=>MasterPage(id,17));
        Refuses<InvalidDataException>(()=>mix.Observe(Packet(b,200,false),id=>MasterPage(id,20)),"perda do cabo");
        Refuses<InvalidDataException>(()=>new Enrollment(b,1300,0,3).Match(b,true),"queda sem migração");
        var stopped=original.ToArray();stopped[32]=stopped[33]=0;
        Refuses<InvalidDataException>(()=>new Discovery().Observe(stopped,id=>MasterPage(id,40)),"giro inválido");
        foreach(var (f,code,order) in new[]{(0,4,"SVA"),(1,2,"SR"),(2,2,"SVR"),(3,6,"SVA"),(4,2,"SVAR"),(5,3,"SVR")})
        {
            var m=new InstallModel(f);
            Check(FirstBoot.Commit(m,false)==2&&m.Order=="","não criar sem prova");
            Check(FirstBoot.Commit(m,true)==code&&m.Order==order,"transação "+f);
        }
        long now=0;
        var model=new Model(()=>now);
        Check(Independent.Protect(model,()=>now,d=>now+=d)&&model.Commands==2&&model.Pct==100,"retorno ao máximo");
        var stuck=new Model(()=>now){Stuck=true};
        Check(!Independent.Protect(stuck,()=>now,d=>now+=d)&&stuck.Pct==100,"não declarar máximo por transmissão");
        var freeze=new Model(()=>now);
        Check(!Independent.Protect(freeze,()=>now,_=>{})&&freeze.Commands==0,"rádio sem avanço");
        var session=new Shared{Mode=1,Client=true,Relay=true,Verified=true,High=3,Reduced=3,Recovery=3,Forwarded=3,LastClient=970,
            State=new(Phase.Restoring,990,Rpm:1700,Pwm:255,Pct:100,Full:true)};
        Check(FirstBoot.FinalState(session,1000)&&!FirstBoot.FinalState(session,2500),"validade");
        session.Forwarded=2;
        Check(!FirstBoot.FinalState(session,1000),"sem repasse");
        session.Relay=false;
        Check(FirstBoot.FinalState(session,1000),"curva local");
        session.State=session.State with{Pwm=130};
        Check(!FirstBoot.FinalState(session,1000),"sem confirmação de máxima");
        PairTests();
        DeadlineTests();
        Console.WriteLine($"Primeira ativação: {checks} verificações, 39 canais, 13 slots, com e sem CPU_FAN.");
        return 0;
    }
    static void CardAndMaster(Binding b)
    {
        var addresses=b.Fan.Concat(b.Tx).ToArray();
        var card=PairHint.Read(new MemoryStream(addresses));
        Refuses<EndOfStreamException>(()=>PairHint.Read(new MemoryStream(addresses[..11])),"cartão curto");
        Refuses<InvalidDataException>(()=>PairHint.Read(new MemoryStream(new byte[13])),"cartão comprido");
        Refuses<InvalidDataException>(()=>new PairHint(b.Fan.Concat(b.Fan).ToArray()),"cartão repetido");
        Refuses<InvalidDataException>(()=>new PairHint(new byte[12]),"cartão vazio");
        var alt=b with{Fan=b.Fan.ToArray(),Tx=b.Tx.ToArray()};
        alt.Fan[3]^=0x40;alt.Tx[4]^=0x20;
        var both=Packet(b,8);
        both[1]=2;
        Packet(alt,18).AsSpan(4,42).CopyTo(both.AsSpan(46));
        var ambiguous=new Discovery();
        Check(ambiguous.Observe(both,_=>throw new Exception("duas SLs sem dono"))==null,"duas SLs sem pista");
        Check(Enrollment.Same(Discovery.FromPage(both,null,card),b),"pista entre duas SLs");
        Refuses<InvalidDataException>(()=>Discovery.FromPage(Packet(alt,7),null,card),"outro receptor");
        Refuses<InvalidDataException>(()=>Discovery.FromPage(Packet(b with{Tx=alt.Tx},7),null,card),"outro transmissor");
        Refuses<InvalidDataException>(()=>Discovery.FromPage(Packet(b,7),alt,card),"cartão não substitui cadastro");
        foreach(bool txFirst in new[]{true,false})
        foreach(bool loop in new[]{true,false})
        foreach(bool same in new[]{true,false})
        {
            var passive=new PassiveDiscovery(b);
            var live=new Protocol(b){Audit=passive};
            var automatic=new Discovery();
            var backup=new Discovery(card);
            var pinned=new Discovery();
            var train=new Discovery(card);
            for(uint i=0;i<6;i++)
            {
                var p=Packet(b,i+35);
                if(i%2==0)p[2]=128;
                var fanRow=p.AsSpan(4,42).ToArray();
                var advert=new byte[42];advert[18]=255;advert[41]=28;
                (same?b.Tx:alt.Tx).CopyTo(advert,0);
                if(loop)b.Tx.CopyTo(advert,6);
                p[1]=2;
                advert.CopyTo(p,txFirst?4:46);
                fanRow.CopyTo(p,txFirst?46:4);
                var more=p.ToArray();more[1]=3;
                Packet(alt,i+120).AsSpan(4,42).CopyTo(more.AsSpan(88));
                Check(live.ReadCandidate(p).Tick==i+35,"mesma leitura do piloto");
                if(passive.FirstRead())passive.Transmitter(MasterPage(b,19));
                if(i==2)live.Master(MasterPage(b,29));
                Check(passive.Confirmed==(i==5),"reconhecimento sem cadastro e com o anúncio do TX");
                byte[] Master(Binding id)=>MasterPage(b,i+70);
                Check((automatic.Observe(p,Master)!=null)==(i==5),"identificação limpa com anúncio");
                Check((backup.Observe(p,Master)!=null)==(i==5),"cartão com anúncio");
                Check((pinned.Observe(p,Master,b)!=null)==(i==5),"revalidação com anúncio");
                Check((train.Observe(more,Master)!=null)==(i==5),"segunda SL próxima com cartão");
                var self=new byte[PageReader.Length];
                self[0]=16;self[1]=1;advert.CopyTo(self,4);
                Check(!new Discovery(card).Receive(self),"TX sozinho não identifica fan");
                var other=txFirst?4:46;
                p[other+41]=0;
                Refuses<InvalidDataException>(()=>Discovery.FromPage(p,b),"anúncio incompleto");
                p[other+41]=28;
                b.Fan.CopyTo(p,other);
                Refuses<InvalidDataException>(()=>Discovery.FromPage(p,b),"anúncio com colisão RX");
            }
        }
    }
    static partial void PairTests();
    sealed class Transfer(Shared state, Binding b):ITransfer,IFreshSystem
    {
        public readonly InstallModel Install=new();
        public void Check(){}
        public bool Restore()=>false;
        public void Begin(Action beforeMotor){Proof(b,state.Relay,b);Pilot.Ready(state,state.Reader?.Latest,true);beforeMotor();}
        public int Complete(bool eligible)=>FirstBoot.Commit(this,eligible);
        public void Stage()
        {
            Provas.Check(FirstBoot.FinalState(state,Time.Now),"encerramento supervisionado");
            Provas.Check(state.Reader is {Focused:true,Paired:>=3,PairError:<=250,LongestGap:<=900},"fonte na transição");
            Pilot.Ready(state,state.Reader?.Latest);
            Install.Stage();
        }
        public void StartAndCheck(){Install.StartAndCheck();}
        public void Automatic()=>Install.Automatic();
        public bool Running()=>Install.Running();
        public bool Revert()=>Install.Revert();
    }
    static int FirstSession(Guid token,uint pid,string kind,string file)
    {
        var id=Binding.Load(file);
        Check(Enrollment.Same(id,Simulation.Pair),"somente aparelho fictício");
        bool relay=kind=="pwm";
        var s=new Shared{Mode=1,Relay=relay};
        var model=new Model(()=>Time.Now){Header=relay?()=>132:null};
        s.Lab=()=>model;
        var transfer=new Transfer(s,id);
        using var cancel=new CancellationTokenSource(105000);
        var task=new Portal(s,Portal.Name+"."+token.ToString("N"),pid).Run(cancel.Token);
        if(!Until(()=>s.Client,7500))return 69;
        using var reader=new Sensor(()=>new Fake(relay));
        int code=7;
        try{code=Pilot.Test(s,reader,file,transfer);}
        finally
        {
            Console.Error.WriteLine($"Teste {kind}  {code}  {s.State.Phase}  {s.Cause}  {s.Error}  {s.High}/{s.Reduced}/{s.Recovery}  PWM {s.State.Pwm}  {s.State.Rpm}  {transfer.Install.Order}  sensor {reader.Focused} amostras {reader.Readings}");
            s.State=s.State with{Phase=Phase.Released,Still=false,Retained=false,At=Time.Now};
            s.Result=code;
            Until(()=>!s.Client,1450);
            cancel.Cancel();
            try{task.Wait(500);}catch{}
        }
        Check(code==4&&transfer.Install.Order=="SVA"&&model.Closed&&model.Pct==100,"ativação supervisionada");
        return code;
    }
}
