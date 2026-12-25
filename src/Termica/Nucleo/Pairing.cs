// Pareamento explícito de uma SL sem mestre. Nunca desfaz vínculos,
// nunca recupera por varredura de canais, nunca é chamado pelo serviço.
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal interface IPairPort:IDisposable
{
    byte[] Survey();
    byte[] Master(byte channel);
    void Verify();
    void Write(byte[] part);
    void Sleep(int millis);
    long Now {get;}
}
internal sealed class PairPort:IPairPort
{
    readonly (string tx,string rx) paths=Inventory.Radio();
    readonly UsbPort rx;
    UsbPort? tx;
    byte channel;
    internal PairPort()
    {
        Inventory.Free(true);
        rx=new(paths.rx,1,0);
    }
    public void Verify()
    {
        Inventory.Free(true);
        if(Deployment.Installed()||paths!=Inventory.Radio())throw new IOException("As interfaces do rádio mudaram.");
    }
    public byte[] Survey()=>rx.Query(out _).ToArray();
    public byte[] Master(byte ch)
    {
        if(ch is <1 or >39||tx!=null&&channel!=ch)throw new IOException("Canal da SL alterado.");
        channel=ch;
        tx??=new UsbPort(paths.tx,0,ch);
        return tx.Query(out _).ToArray();
    }
    public void Write(byte[] part)=>(tx??throw new InvalidOperationException()).Write(part);
    public long Now=>Time.Now;
    public void Sleep(int millis)=>Thread.Sleep(millis);
    public void Dispose(){try{tx?.Dispose();}finally{rx.Dispose();}}
}

internal static class Pairing
{
    static bool Empty(byte[] p)=>p.Length==PageReader.Length&&(!p.AsSpan().ContainsAnyExcept((byte)0)||
        p[0]==16&&p[1]==0&&(!p.AsSpan(4).ContainsAnyExcept((byte)0)||!p.AsSpan(4).ContainsAnyExcept((byte)255)));
    static void Only(byte[] p)
    {
        if(p.Length!=PageReader.Length||p[1]!=1)
            throw new InvalidDataException("Aproxime apenas a sua SL sem vínculo.");
    }
    // Três consultas com velocidade física e um único destino livre. Cada
    // consulta TX deve confirmar o mesmo mestre e o avanço do seu relógio.
    internal static Enrollment Preview(IPairPort port,Action? supervise=null)
    {
        port.Verify();
        long start=port.Now;
        Binding? target=null;
        uint tick=0,txTick=0;
        int n=0,header=-1;
        byte? radio=null;
        for(int i=0;i<Discovery.Attempts&&port.Now-start<4200;i++)
        {
            if(i!=0)port.Sleep(235);
            supervise?.Invoke();
            var page=port.Survey();
            if(Empty(page))continue;
            Only(page);
            var row=Discovery.Single(page,ReadOnlySpan<byte>.Empty);
            if(row[6..12].ContainsAnyExcept((byte)0)||row[13]!=0||row[12]>39||radio!=null&&radio!=row[12])
                throw new InvalidDataException("O receptor não está livre.");
            radio=row[12];
            int rpm=B.ReadUInt16BigEndian(row[28..])&4095;
            if(rpm is <400 or >2400)throw new InvalidDataException("Giro da SL não confirmado.");
            uint now=B.ReadUInt32BigEndian(row[14..]);
            if(now==tick)continue;
            if(tick>0&&unchecked(now-tick)>=16000)throw new InvalidDataException("Relógio do receptor inválido.");
            tick=now;
            byte ch=row[12]==0?(byte)8:row[12];
            byte[] tx=port.Master(ch);
            if(tx.Length is <13 or >64)throw new InvalidDataException("Resposta do transmissor inválida.");
            var next=new Binding(row[..6].ToArray(),tx[1..7],ch,1).Validate();
            if(target!=null&&!Enrollment.Same(next,target))throw new InvalidDataException("A SL ou o transmissor mudou.");
            target=next;
            uint current=new Protocol(next).Master(tx);
            if(txTick!=0&&(unchecked(current-txTick) is 0 or >=16000))throw new InvalidDataException("Relógio TX instável.");
            txTick=current;
            int value=Motherboard.Read(page[2],page[3]);
            if(value<0)continue;
            if(header>=0&&(header==0)!=(value==0))throw new InvalidDataException("PWM mudou durante a leitura.");
            header=value;
            if(++n<3)continue;
            port.Verify();
            supervise?.Invoke();
            if(port.Now-start>=4700)break;
            return new(next,rpm,header,n);
        }
        throw new IOException("A SL livre não confirmou o giro e o sinal da placa.");
    }

    // O receptor usa a própria identificação no conteúdo do primeiro relatório.
    // 0xff no cabeçalho USB é necessário porque ainda não existe posição atribuída.
    internal static byte[][] Link(Binding id)
    {
        var parts=new Protocol(id).Power(100);
        foreach(var part in parts)part[3]=255;
        return parts;
    }
    // 0x15 é a gravação do grupo deste transmissor. Só em ação explícita,
    // com uma única SL confirmada antes e depois. Nenhuma escrita no firmware.
    internal static byte[][] Store(Binding id)
    {
        id.Validate();
        var parts=new byte[4][];
        for(byte i=0;i<4;i++)
        {
            byte[] x=parts[i]=new byte[64];
            x[0]=16;x[1]=i;x[2]=id.Channel;x[3]=255;
            if(i!=0)continue;
            x[4]=18;x[5]=21;x.AsSpan(6,6).Fill((byte)255);
            id.Tx.CopyTo(x,12);x[18]=255;
        }
        return parts;
    }
    internal static void Connect(IPairPort port,Binding id,bool relay,Action supervise,Action begin)
    {
        var ready=Preview(port,supervise);
        ready.Match(id,relay);
        var command=Link(id);
        var store=Store(id);
        long start=port.Now;
        void Guard()
        {
            supervise();
            if(port.Now-start>=4350)throw new IOException("Pareamento excedeu o tempo da partida.");
        }
        void Send(byte[][] batch,int times,int gap)
        {
            for(int n=0;n<times;n++)
            {
                Guard();
                foreach(var part in batch){port.Write(part);port.Sleep(1);}
                port.Sleep(gap);
            }
        }
        var proto=new Protocol(id);
        uint last=0;
        void Confirm(bool saved)
        {
            var probe=new Discovery();
            for(int i=0;i<9;i++)
            {
                port.Sleep(155);
                Guard();
                var page=port.Survey();
                if(Empty(page))continue;
                Only(page);
                var row=Discovery.Single(page,id.Fan);
                if(!row[6..12].ContainsAnyExcept((byte)0))
                {
                    if(saved||last!=0)throw new IOException("O par voltou a ficar livre.");
                    continue;
                }
                var answer=proto.Parse(page);
                if(answer.Tick==last)continue;
                if(last!=0&&unchecked(answer.Tick-last)>=16000)
                    throw new InvalidDataException("O relógio do par mudou.");
                last=answer.Tick;
                if(answer.Pwm<250||answer.Rpm is <1600 or >2400)continue;
                var match=probe.Observe(page,b=>port.Master(b.Channel),id);
                if(match==null)continue;
                match.Match(id,relay);
                port.Verify();Guard();
                return;
            }
            throw new IOException("A SL não confirmou o novo vínculo em rotação máxima.");
        }
        begin();
        Send(command,6,30);
        Confirm(false);
        Send(store,3,200);
        Confirm(true);
    }
}
