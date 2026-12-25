// Simulação ponta a ponta. Só relógio virtual e a classe Control de produção.
using static Nucleo.Simulation;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal sealed class RxWindowTest : IRadio
{
    readonly string fault;
    readonly Protocol proto=new(Pair);
    readonly Model model;
    readonly Shared s=new(){Relay=true,Client=true,EverConnected=true};
    readonly CancellationTokenSource stop=new();
    long now=20000,issue=-1;
    int hits,changes,pulses,accepted,late,following,maximum,released;
    bool risky,painted,ownerDenied,slow;
    uint old;
    int verifiedAgain;
    const uint shift=548400553;
    bool Timeline=>fault.StartsWith("epoca-");
    RxWindowTest(string kind)
    {
        fault=kind;
        model=new(()=>now){Header=()=>fault=="reduzir"&&hits<2?158:60};
    }
    public Anchor Clock=>fault=="epoca-tx"&&verifiedAgain>0?model.Clock with{Tick=model.Clock.Tick+100000}:model.Clock;
    static byte[] Frame(Feedback v)
    {
        byte[] raw=new byte[64];raw[0]=16;raw[1]=1;raw[2]=65;raw[3]=20;
        Pair.Fan.CopyTo(raw,4);Pair.Tx.CopyTo(raw,10);raw[16]=3;raw[17]=4;
        B.WriteUInt32BigEndian(raw.AsSpan(18),v.Tick);raw[23]=1;
        B.WriteUInt32BigEndian(raw.AsSpan(24),v.Scene);
        raw[28]=24;B.WriteUInt16BigEndian(raw.AsSpan(32),(ushort)v.Rpm);
        raw[40]=(byte)v.Pwm;raw[45]=28;
        return raw;
    }
    static byte[] Foreign(Feedback f,int count=1)
    {
        var page=new byte[PageReader.Length];
        var v=Frame(f);
        v.AsSpan(0,4).CopyTo(page);page[1]=(byte)count;
        for(int i=0;i<count;i++)
        {
            var x=page.AsSpan(4+42*i,42);
            v.AsSpan(4,42).CopyTo(x);
            x[0]^=(byte)(123+i);x[6]^=123;
        }
        return page;
    }
    public Feedback Read()
    {
        now+=19;
        Feedback good=model.Read();
        if(fault=="evento-real"&&now is >=34560 and <35000)return good with{Header=-1};
        if(now<35000)return Timeline&&fault!="epoca-frente"?good with{Tick=good.Tick+shift}:good;
        if(issue<0){issue=now;following=model.Pct;}
        hits++;
        if(fault.StartsWith("ausente-"))
        {
            if(hits==1||fault=="ausente-persistente"||hits==2&&fault=="ausente-dupla")
            {
                risky=true;
                return proto.ReadCandidate(Foreign(good with{Header=255,Rpm=201,Scene=1},hits));
            }
            if(fault=="ausente-conflito")
            {
                var invalid=Foreign(good);
                Pair.Tx.CopyTo(invalid,10);
                return proto.ReadCandidate(invalid);
            }
            if(fault=="ausente-troca")throw new BoardDetected();
            if(fault=="ausente-repetida")return good with{Tick=old};
            return good;
        }
        if(Timeline)
        {
            if(hits==1)risky=true;
            if(fault=="epoca-frente")return good with{Tick=good.Tick+shift};
            if(fault=="epoca-parada")return good with{Tick=36000};
            if(fault=="epoca-eco"&&hits==2)return good with{Pwm=55};
            if(fault=="epoca-sem-pwm"&&hits==3)return good with{Header=0};
            if((fault=="epoca-intercalada"||fault.StartsWith("epoca-quente"))&&hits is 1 or 3)return good with{Header=-1};
            if(fault=="epoca-placa-ausente"&&hits<=3)return good with{Header=-1};
            if(fault=="epoca-placa-zero"&&hits<=3)return good with{Header=hits==2?0:-1};
            if(fault=="epoca-placa-antiga"&&hits is 2 or 3)return good with{Header=-1};
            if(fault=="epoca-alta"&&hits<=3)return good with{Header=hits==2?255:-1};
            if(fault=="epoca-cabo"&&hits==3)throw new BoardDetected();
            if(fault=="epoca-um"&&hits==2)return good with{Tick=old};
            if(fault=="epoca-velocidade"&&hits==3)return good with{Rpm=1440};
            if(fault=="epoca-reinicio")return good with{Tick=good.Tick-77000};
            return good;
        }
        if(hits==1)
        {
            risky=true;
            switch(fault)
            {
                case "evento-real":
                case "quente":
                case "quente-protecao":
                case "versao-expira":return proto.ReadCandidate(new byte[64]);
                case "versao":
                case "versao-pwm":
                case "versao-repetida":return proto.ReadCandidate(new byte[320]);
                case "cauda":var tail=new byte[320];tail[0]=14;return proto.ReadCandidate(tail);
                case "lista-quebrada":var pack=new byte[192];Frame(good).CopyTo(pack,0);
                    pack[1]=2;return proto.ReadCandidate(pack);
                case "salto":return good with{Tick=good.Tick+19000};
                case "lista":return proto.ReadCandidate(new byte[]{16,0,66,21});
                case "fragmento":return proto.ReadCandidate(Frame(good)[..35]);
                case "marcador":var bad=Frame(good);bad[45]=0;return proto.ReadCandidate(bad);
                case "zero":return proto.ReadCandidate(Frame(good with{Tick=0}));
                case "silencio":now+=98;throw new System.TimeoutException();
                case "dono":ownerDenied=true;break;
                case "suspender":s.Wake=1;break;
                case "cancelar":stop.Cancel();break;
                case "final":s.End=true;break;
                case "sem-interface":s.AppLost=true;break;
                case "atraso":now+=380;break;
                case "pwm-ausente":return good with{Tick=5,Header=0};
                case "rpm-baixa":return good with{Tick=5,Rpm=201};
            }
            return good with{Tick=5};
        }
        if(hits==2)
        {
            if(fault is "evento-real" or "versao-expira" or "versao" or "versao-pwm" or "versao-repetida")
            {
                var firmware=Frame(good);firmware[2]=0x81;
                return proto.ReadCandidate(firmware);
            }
            if(fault=="repetido")return good with{Tick=old};
            if(fault=="troca")throw new BoardDetected();
            if(fault=="outro")throw new InvalidDataException("outro vínculo");
            if(fault=="demora")now+=380;
            if(fault=="cliente")s.LastClient=now-1700;
            if(fault=="timeout")throw new System.TimeoutException();
            if(fault=="falha-usb")throw new IOException();
            if(fault=="fora")return good with{Tick=old+12100};
        }
        if(fault=="evento-real"&&hits==3)return proto.ReadCandidate(new byte[128]);
        if(fault=="versao-expira")return good with{Header=-1};
        if(hits==3&&fault=="versao-pwm")return good with{Header=231};
        if(hits is 3 or 4&&fault=="versao-repetida")return good with{Header=-1};
        if(fault=="sempre")return good with{Tick=5};
        if(fault=="incompleto")throw new RxFragment(RxReason.Partial,35);
        if(fault=="congelada")return good with{Tick=old};
        if(fault=="reset")return good with{Tick=(uint)(hits*40)};
        if(fault=="coerente-sem-sinal"&&hits==2)return good with{Header=0};
        if(fault=="pwm-alto"&&hits==2)return good with{Header=255};
        if(fault=="motor-lento"&&hits==2)return good with{Rpm=330};
        if(fault=="eco-errado"&&hits==2)return good with{Pwm=21};
        return good;
    }
    public void Accept(Feedback v,long at)
    {
        if(issue>=0&&accepted==0)
        {
            if(!(Timeline&&s.Receiver.Last?.Detail?.Values[20]==1)&&!RxWindow.Coherent(v.Tick,old,at-(issue-440)))late++;
            if(fault=="reduzir")Require(model.Pct==following,"ainda sem redução");
            accepted++;
            risky=false;
        }
        old=v.Tick;
    }
    public void Power(int pct)
    {
        if(risky)changes++;
        if(issue>=0&&pct==100)maximum++;
        model.Power(pct);
    }
    public void Forward(int raw)
    {
        if(risky)changes++;
        if(issue>=0&&fault=="reduzir"&&hits==2)Require(raw>=158,"redução no ciclo recuperado");
        if(issue>=0&&raw==255)maximum++;
        model.Forward(raw);
    }
    public void Heartbeat(){if(risky)pulses++;model.Heartbeat();}
    public void Identify()
    {
        if(issue>=0&&Timeline)
        {
            verifiedAgain++;
            if(fault=="epoca-mudanca")throw new IOException();
            if(fault is "epoca-atraso" or "epoca-quente-atraso")now+=430;
        }
        model.Identify();
    }
    public bool Paint(Scene scene)
    {
        if(risky)painted=true;
        return model.Paint(scene);
    }
    public void Dispose(){released++;model.Dispose();}
    void Wait(int delay)
    {
        now+=delay;
        if(fault!="cliente"||hits<2)s.LastClient=now;
        if(issue>=0&&s.State.Phase!=Phase.Curve)slow=true;
        if(now>39000)stop.Cancel();
        var rgb=new byte[120];rgb[2]=(byte)(now/103%63+1);
        s.Latest=new Input(now,rgb,now);
    }
    Sample? Temp()=>hits>0&&fault=="perde-sensor"?null:
        new(fault.StartsWith("epoca-quente")?(hits>0&&fault=="epoca-quente-max"?73:67):
            fault.StartsWith("quente")?(hits>0&&fault=="quente-protecao"?73:67):hits>0&&fault=="calor"?78:43+(int)(now/1000%3),now,now);
    void Run()
    {
        bool error=false,board=false;
        s.LastClient=now;
        var ctl=new Control(proto,s,Temp,()=>this,
            ()=>{if(ownerDenied)throw new IOException();},()=>now,Wait);
        try{ctl.Run(stop.Token);}
        catch(BoardDetected){board=error=true;}
        catch(Exception ex) when(ex is IOException or InvalidDataException or System.TimeoutException){error=true;}
        finally{stop.Dispose();}
        Require(released==1&&issue>0&&following is >=40 and <100&&model.Paints>0,"pré-condições "+fault);
        Require(changes==0&&pulses==0&&!painted&&late==0,"nada usado antes da aceitação "+fault);
        var e=s.Receiver.Last!;
        Require(e!=null&&e.Sequence==(fault=="evento-real"?2:1)&&e.Retries<=2&&e.Saved+e.Failures==e.Sequence,"métrica "+fault);
        if(Timeline)
        {
            var d=e!.Detail!;
            if(fault is "epoca-tras" or "epoca-frente" or "epoca-intercalada" or "epoca-quente")
                Require(!error&&e.Saved==1&&e.Retries==2&&accepted==1&&maximum==0&&!slow&&s.Verified&&
                     verifiedAgain==1&&e.FreshDelta is >0 and <1000&&d.Values[20]==1&&
                     Math.Abs(d.Values[19])<=1&&model.Pct==(fault=="epoca-quente"?64:40),"nova referência confirmada "+fault+" "+e);
            else if(fault=="epoca-quente-max")
                Require(!error&&e.Saved==1&&e.Elapsed<=300&&maximum==0&&verifiedAgain==1&&model.Pct==79,
                        "o salto não adia a proteção térmica");
            else if(fault=="epoca-alta")
                Require(!error&&e.Saved==1&&accepted==1&&maximum>0&&verifiedAgain==1&&d.Values[20]==1,
                        "o PWM alto intermediário precisa chegar à fan");
            else
                Require(error&&e.Failures==1&&accepted==0&&maximum==0&&d.Values[20]==0&&
                       board==(fault=="epoca-cabo"),"referência inválida rejeitada "+fault+" "+e);
        }
        else if(fault.StartsWith("ausente-"))
        {
            Require(e!.Reason==RxReason.Rejected&&e.Length==PageReader.Length,"lista sem a SL");
            if(fault is "ausente-uma" or "ausente-dupla")
                Require(!error&&e.Saved==1&&e.Retries==(fault=="ausente-uma"?1:2)&&
                        accepted==1&&maximum==0&&!slow&&s.Verified&&model.Pct==40&&
                        s.State.Phase==Phase.Curve,"usar apenas a leitura nova "+fault);
            else
                Require(error&&e.Failures==1&&hits<=3&&accepted==0&&maximum==0&&
                        board==(fault=="ausente-troca"),"ignorar ausência e conflito "+fault);
        }
        else if(fault is "evento-real" or "quente")
        {
            Require(!error&&e!.Saved==e.Sequence&&maximum==0&&!slow&&s.Verified&&model.Pct==(fault=="quente"?64:40),
                    "manter a curva após a sequência observada "+fault+" "+e);
            if(fault=="evento-real")Require(e!.Length==128&&e.Retries==1&&e.Rpm>=600,
                    "segunda cauda sem perder a medição de rotação");
            else Require(e!.Elapsed<=100&&e.Retries==1,"verificação imediata sob carga");
        }
        else if(fault is "quente-protecao" or "versao-expira")
            Require(!error&&(fault=="quente-protecao"
                ?maximum==0&&model.Pct==79&&s.State.Phase==Phase.Curve
                :maximum>0&&model.Pct==100&&s.State.Phase==Phase.SensorLost),"proteção continua obrigatória "+fault);
        else if(fault is "versao" or "versao-repetida" or "versao-pwm" or "cauda" or "lista-quebrada")
        {
            Require(!error&&e!.Saved==e.Sequence&&maximum==0&&accepted==1&&!slow&&s.Verified&&
                 model.Pct==40&&(!fault.StartsWith("versao")||e.Length==320||e.Sequence==2),
                 "descartar fragmento sem pico "+fault+" "+e);
            if(fault=="versao")Require(e!.Header==-1&&e.Detail?.Values[21] is >0 and <1200,
                                      "versão não é PWM zero");
        }
        else if(fault is "coerente-sem-sinal" or "motor-lento" or "eco-errado" or "pwm-alto")
            Require(!error&&maximum>0&&accepted==1,"elevação real mantida "+fault);
        else if(fault is "recuo" or "salto" or "fragmento" or "marcador" or "lista" or "zero" or
                     "repetido" or "fora" or "silencio" or "reduzir")
            Require(!error&&e!.Saved==1&&e.Elapsed<=RxWindow.MaxCycle&&
                e.Retries==(fault is "repetido" or "fora"?2:1)&&accepted==1&&maximum==0&&
                !slow&&s.Verified&&s.State.Phase==Phase.Curve&&model.Pct==40,
                "confirmação sem pico "+fault+" "+e);
        else
            Require(error&&e!.Failures==1&&hits<=3&&accepted==0&&maximum==0&&
                board==(fault=="troca"),"falha persistente ou identidade "+fault);
    }
    internal static void Test()
    {
        foreach(string name in new[]{"ausente-uma","ausente-dupla","ausente-persistente","ausente-conflito",
             "ausente-troca","ausente-repetida","recuo","salto","fragmento","marcador","lista","zero","silencio",
             "repetido","fora","reduzir","outro","troca","sem-interface","dono","calor","atraso","demora",
             "cancelar","suspender","final","sempre","perde-sensor","timeout","incompleto","congelada",
             "reset","falha-usb","cliente","pwm-ausente","rpm-baixa","coerente-sem-sinal","motor-lento",
             "eco-errado","pwm-alto","versao","cauda","versao-repetida","versao-pwm","lista-quebrada",
             "epoca-tras","epoca-frente","epoca-tx","epoca-parada","epoca-eco","epoca-sem-pwm",
             "epoca-quente","epoca-quente-max","epoca-quente-atraso",
             "epoca-alta","epoca-intercalada","epoca-placa-ausente","epoca-placa-zero","epoca-placa-antiga",
             "epoca-cabo","epoca-um","epoca-velocidade","epoca-reinicio","epoca-mudanca","epoca-atraso","evento-real","quente","quente-protecao","versao-expira"})
            new RxWindowTest(name).Run();
        var p=new Protocol(Pair);
        foreach(int count in new[]{1,2,10})
        {
            var page=Foreign(new(45000,800,102,1),count);
            Reject(()=>p.Parse(page),"lista sem vínculo");
            bool missing=false;
            try{p.ReadCandidate(page);}catch(RxFragment w){missing=w.Reason==RxReason.Rejected;}
            Require(missing,"consulta obrigatória se faltar a SL");
            int pos=4+(count-1)*42;
            foreach(var addr in new[]{Pair.Fan,Pair.Tx})
                foreach(int offset in new[]{pos,pos+6})
                {
                    var bad=page.ToArray();addr.CopyTo(bad,offset);
                    Reject(()=>p.ReadCandidate(bad),"vínculo parcial nunca autoriza recuperação");
                }
            foreach(byte fill in new byte[]{0,255})
            {
                var bad=page.ToArray();bad.AsSpan(pos,6).Fill(fill);
                Reject(()=>p.ReadCandidate(bad),"endereço reservado");
            }
            Reject(()=>p.ReadCandidate(page[..(pos+42)]),"formato curto sem SL");
            var local=Frame(new(45000,800,102,1));
            local.AsSpan(4,42).CopyTo(page.AsSpan(pos));
            Require(p.ReadCandidate(page).Tick==45000,"SL no fim da lista");
            foreach(int offset in new[]{0,6,12,13,18,19,24})
            {
                var bad=page.ToArray();bad[pos+offset]^=1;
                Reject(()=>p.ReadCandidate(bad),"mudança da SL");
            }
        }
        Require(RxWindow.Coherent(100,uint.MaxValue-300,250),"virada natural do contador");
        Require(!RxWindow.Coherent(100,100,250)&&!RxWindow.Coherent(100,500,250)&&
                !RxWindow.Coherent(17000,200,600)&&!RxWindow.Coherent(2000,600,1000),"não mascarar perda");
        var raw=Frame(new(45000,800,102,1));
        foreach(int i in new[]{0,1,4,10,16,17,22,23,28,32,35,37,39})
        {
            var bad=raw.ToArray();bad[45]=0;bad[i]^=0x81;
            Reject(()=>p.ReadCandidate(bad),"marcador inválido não oculta troca "+i);
        }
        raw[32]|=0x30;
        bool detected=false;
        try{p.ReadCandidate(raw);}catch(BoardDetected){detected=true;}
        Require(detected,"transição para receptor com PWM independente");
        var state=new Shared();
        var req=new byte[Portal.RequestSize];"SLI1"u8.CopyTo(req);req[7]=6;
        Require(new Portal(state,"modelo").Accept(req,2000),"pedido SLR6");
        state.Receiver.Remember(RxReason.Backward,RxResult.Clean,1,0,-41000,712,
            new(Phase.Curve,1100,4300,811,102,40,Header:60),new(1000,812,102,1,60),132,2000);
        var dst=new byte[Portal.ReplySize+LightMetrics.Size+FeedbackLog.Size+RxLog.Size];
        Portal.Reply(dst,state.State,0,0);Portal.Delivery6(dst,state.State,state);
        Require(dst.AsSpan(0,4).SequenceEqual("SLR6"u8)&&B.ReadInt32LittleEndian(dst.AsSpan(dst.Length-RxLog.Size+68))==-41000,
             "relatório SLR6 preserva direção");
        Require(RxWindow.HeaderValid(-1,2100,900)&&!RxWindow.HeaderValid(-1,2101,900)&&
                !RxWindow.HeaderValid(0,1000,900)&&!RxWindow.HeaderValid(-1,500,0),"prazo do CPU_FAN");
        var extra=new byte[dst.Length+RxDetail.Size];state.Receiver.Transport.Page(448,0,true,1);
        state.Receiver.Transport.Reject(64,2);state.Receiver.Transport.Shift();
        Portal.Delivery6(extra,state.State,state);
        Require(B.ReadInt32LittleEndian(extra.AsSpan(dst.Length+24))==1&&
                B.ReadInt32LittleEndian(extra.AsSpan(dst.Length+36))==2&&
                B.ReadInt32LittleEndian(extra.AsSpan(dst.Length+40))==1&&
                B.ReadInt32LittleEndian(extra.AsSpan(dst.Length+44))==1&&
                B.ReadInt32LittleEndian(extra.AsSpan(dst.Length+56))==1,"detalhes de transporte");
        Console.WriteLine("RX · 69 cenários, mais inventários de 1, 2 e 10 registros. Vínculo estrito e confirmação sem escrita.");
    }
}
