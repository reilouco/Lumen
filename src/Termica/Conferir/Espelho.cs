// Primeira instalação. Identificadores derivados apenas das páginas do par USB.
// A interface não escolhe canal, slot, destino nem endereço do transmissor.
using System.Text.Json;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal sealed record Enrollment(Binding Pair, int Rpm, int Header, int Samples)
{
    internal bool Relay=>Header>0;
    internal static bool Same(Binding a,Binding b)=>a.Channel==b.Channel&&a.Slot==b.Slot&&
        a.Fan.SequenceEqual(b.Fan)&&a.Tx.SequenceEqual(b.Tx);
    internal void Match(Binding prior,bool relay)
    {
        if(!Same(prior,Pair))throw new InvalidDataException("A SL ou o transmissor mudou.");
        if(relay!=Relay)throw new InvalidDataException("O sinal da placa mudou.");
    }
    internal string Json()=>JsonSerializer.Serialize(new{schema=1,type=24,
        fan=Convert.ToHexString(Pair.Fan),master=Convert.ToHexString(Pair.Tx),
        channel=(int)Pair.Channel,slot=(int)Pair.Slot,rpm=Rpm,header=Header,samples=Samples});
}

// O cartão só restringe o conjunto de destinos. O canal, a posição, o cabo,
// a placa e os dois relógios sempre vêm das interfaces USB desta máquina.
internal sealed class PairHint
{
    internal readonly byte[] Fan,Tx;
    internal PairHint(ReadOnlySpan<byte> data)
    {
        if(data.Length!=12)throw new InvalidDataException("Identificação incompleta.");
        Fan=data[..6].ToArray();
        Tx=data[6..].ToArray();
        new Binding(Fan,Tx,1,1).Validate();
    }
    internal static PairHint Read(Stream source)
    {
        Span<byte> data=stackalloc byte[12];
        source.ReadExactly(data);
        if(source.ReadByte()!=-1)throw new InvalidDataException("Identificação longa demais.");
        return new PairHint(data);
    }
}

internal sealed class Discovery(PairHint? hint=null)
{
    internal const int Attempts=14;
    Binding? candidate;
    uint tick,masterTick;
    int samples,headers,zeros,verified;
    int header=-1,rpm;
    static bool Address(ReadOnlySpan<byte> v)=>v.Length==6&&v.ContainsAnyExcept((byte)0)&&v.ContainsAnyExcept((byte)255);
    internal static ReadOnlySpan<byte> Single(ReadOnlySpan<byte> data,ReadOnlySpan<byte> known)
    {
        if(data.Length!=PageReader.Length||data[0]!=16||data[1] is <1 or >10)
            throw new InvalidDataException("Página incompleta do receptor.");
        int pos=-1;
        for(int i=0;i<data[1];i++)
        {
            int offset=4+42*i;
            var x=data.Slice(offset,42);
            if(x[41]!=28||!Address(x[..6]) && x[18]!=255)throw new InvalidDataException("Registro de rádio inválido.");
            // Um receptor desconhecido nas proximidades não é uma indicação de propriedade.
            // Se já conhecemos a SL, exigir a identidade exata. Senão, não adivinhar entre duas.
            if(x[18]!=0||x[19]!=1||B.ReadUInt32LittleEndian(x[24..])!=24||
               (!known.IsEmpty&&!x[..6].SequenceEqual(known)))continue;
            if(pos>=0)throw new InvalidDataException("Mais de uma SL visível.");
            pos=offset;
        }
        if(pos<0)throw new InvalidDataException("Nenhuma SL LCD 120 individual localizada.");
        var row=data.Slice(pos,42);
        for(int i=0;i<data[1];i++)
        {
            int offset=4+42*i;
            if(offset==pos)continue;
            var x=data.Slice(offset,42);
            // O anúncio do mestre (tipo FF) pode repetir o endereço do TX
            // nesta mesma página. Não representa outro grupo de fans. Uma
            // colisão com a SL continua proibida, mesmo nesse tipo de anúncio.
            if(x[..6].SequenceEqual(row[..6])||x[6..12].SequenceEqual(row[..6])||
               x[18]!=255 && (x[6..12].SequenceEqual(row[6..12])||x[..6].SequenceEqual(row[6..12])))
                throw new InvalidDataException("Identidade duplicada ou mais de um aparelho neste dongle.");
        }
        if((row[28]&240)!=0)throw new BoardDetected();
        if(B.ReadUInt32BigEndian(row[14..])<2)throw new InvalidDataException("Relógio inválido.");
        for(int j=30;j<36;j+=2)if((B.ReadUInt16BigEndian(row[j..])&4095)!=0)
            throw new InvalidDataException("Outra fan no grupo.");
        return row;
    }
    internal sealed class Unpaired():IOException("A SL ainda não está pareada.");
    internal static Binding FromPage(ReadOnlySpan<byte> data,Binding? known,PairHint? card=null)
    {
        var row=Single(data,known?.Fan??card?.Fan??Array.Empty<byte>());
        if(!row[6..12].ContainsAnyExcept((byte)0))throw new Unpaired();
        var binding=new Binding(row[..6].ToArray(),row[6..12].ToArray(),row[12],row[13]).Validate();
        if(known!=null&&!Enrollment.Same(known,binding))throw new InvalidDataException("Vínculo diferente do registrado.");
        if(card!=null&&(!binding.Fan.SequenceEqual(card.Fan)||!binding.Tx.SequenceEqual(card.Tx)))
            throw new InvalidDataException("A fan e o dongle do cartão não conferem.");
        return binding;
    }
    static bool Advance(uint prior,uint now)
    {
        if(prior!=0&&unchecked(now-prior)>=16000)throw new InvalidDataException("O relógio do par mudou.");
        return now!=prior;
    }
    // O receptor lista outros grupos próximos. Uma página inteira que só traz
    // terceiros não comprova nem revoga o par. Nunca ignorar uma colisão com ele.
    bool Neighbors(ReadOnlySpan<byte> data,Binding? expected)
    {
        if(data[0]!=16 || data[1] is <1 or >10)return false;
        var fan=expected?.Fan??hint?.Fan;
        var tx=expected?.Tx??hint?.Tx;
        int matches=0;
        for(int i=0;i<data[1];i++)
        {
            var x=data.Slice(4+42*i,42);
            if(x[41]!=28||!Address(x[..6]) && x[18]!=255)return false;
            if(fan!=null && tx!=null)
            {
                if(x[..6].SequenceEqual(fan)||x[6..12].SequenceEqual(fan)||
                   x[18]!=255 && (x[..6].SequenceEqual(tx)||x[6..12].SequenceEqual(tx)))return false;
            }
            else if(x[18]==0 && x[19]==1 && B.ReadUInt32LittleEndian(x[24..])==24)
                matches++;
        }
        // Não escolher entre duas SLs sem saber a quem pertencem. Esperar uma
        // página inequívoca antes de sequer consultar o transmissor.
        return matches!=1;
    }
    internal bool Enough=>samples>=3 && (headers>=3||zeros>=3);
    internal bool SawReceiver=>candidate!=null;
    internal bool Receive(ReadOnlySpan<byte> packet,Binding? known=null)
    {
        if(packet.Length!=PageReader.Length)throw new InvalidDataException("Página parcial.");
        if(!packet.ContainsAnyExcept((byte)0)||packet[0]==16&&packet[1]==0&&
           (!packet[4..].ContainsAnyExcept((byte)0)||!packet[4..].ContainsAnyExcept((byte)255)))return false;
        var exact=known??(verified>0?candidate:null);
        if(Neighbors(packet,exact))return false;
        var binding=FromPage(packet,exact,hint);
        if(candidate!=null&&!Enrollment.Same(candidate,binding))throw new InvalidDataException("O grupo mudou na identificação.");
        candidate=binding;
        var protocol=new Protocol(binding);
        var reading=protocol.Parse(packet);
        if(reading.Rpm is <400 or >2400)throw new InvalidDataException("Confira a rotação física da SL.");
        if(!Advance(tick,reading.Tick))return false;
        samples++;tick=reading.Tick;rpm=reading.Rpm;
        if(reading.Header>=0)
        {
            if(reading.Header==0)zeros++;
            else{header=reading.Header;headers++;}
            if(zeros>0&&headers>0)throw new InvalidDataException("Sinal de PWM instável.");
        }
        return true;
    }
    internal void TransmitProof(ReadOnlySpan<byte> response)
    {
        var id=candidate??throw new InvalidDataException("Confirme o receptor primeiro.");
        uint current=new Protocol(id).Master(response);
        if(!Advance(masterTick,current))throw new InvalidDataException("Transmissor sem avanço do relógio.");
        verified++;masterTick=current;
    }
    internal Enrollment? Result(int masters)=>Enough&&verified==masters&&candidate!=null?
        new(candidate,rpm,headers>0?header:0,samples):null;
    // Na primeira ativação, dois avanços do TX e três do RX e do sinal da placa.
    internal Enrollment? Observe(ReadOnlySpan<byte> packet,Func<Binding,byte[]> master,Binding? known=null)
    {
        if(!Receive(packet,known))return null;
        if(verified==0||Enough)TransmitProof(master(candidate!));
        return Result(2);
    }
    internal static Enrollment Scan(Binding? prior=null,Action? supervise=null,PairHint? card=null)
    {
        Inventory.Free();
        var paths=Inventory.Radio();
        using var rx=new UsbPort(paths.rx,1,0);
        UsbPort? tx=null;
        try
        {
            var probe=new Discovery(card);
            long start=Time.Now;
            byte[] Master(Binding id)
            {
                tx??=new UsbPort(paths.tx,0,id.Channel);
                return ConferenciaLocal.Echo(tx.Query(out _),true);
            }
            for(int i=0;i<Attempts && Time.Now-start<4400;i++)
            {
                if(i!=0)Thread.Sleep(235);
                supervise?.Invoke();
                Enrollment? current;
                try{current=probe.Observe(ConferenciaLocal.Echo(rx.Query(out _),false),Master,prior);}
                catch(System.TimeoutException) when(tx==null){continue;}
                if(current==null)continue;
                supervise?.Invoke();
                Inventory.Free();
                if(Inventory.Radio()!=paths||Time.Now-start>=4700)
                    throw new IOException("As interfaces do rádio mudaram.");
                return current;
            }
            throw new IOException("O par não confirmou as leituras a tempo.");
        }
        finally{tx?.Dispose();}
    }
    internal static int Describe(bool pending=false,bool card=false)
    {
        // A resposta com os identificadores é entregue localmente ao assistente.
        if(!Environment.UserInteractive||!Console.IsOutputRedirected||Deployment.Installed())return 68;
        using var action=new Mutex(true,@"Global\SLStudio.AcaoNucleo.v1",out var first);
        if(!first)return 66;
        try
        {
            if(card&&(!Console.IsInputRedirected||pending))return 73;
            PairHint? restriction=card?PairHint.Read(Console.OpenStandardInput()):null;
            Inventory.Free(true);
            Enrollment pair;
            if(pending)
            {
                using var port=new PairPort();
                pair=Pairing.Preview(port);
            }
            else pair=Scan(card:restriction);
            Inventory.Free(true);
            if(Deployment.Installed())return 68;
            Console.WriteLine(pending?"LIVRE "+pair.Json():pair.Json());
            return 0;
        }
        catch(Unpaired){return 71;}
        catch(BoardDetected){return 72;}
        catch(InvalidDataException){return 73;}
        catch(System.ComponentModel.Win32Exception){return 74;}
        catch(IOException){return 75;}
    }
}

// Confere, sem usar o cadastro como entrada, o que o assistente teria visto.
// Uma falha deste diagnóstico não altera o ensaio da curva ou seu resultado.
// As provas do TX usam a identificação inicial e a releitura que o piloto
// usa antes de liberar o giro. Não é feita uma segunda abertura do rádio.
internal sealed class PassiveDiscovery(Binding expected)
{
    readonly Discovery probe=new();
    int observations;
    int checkedTx;
    bool stopped,requested;
    internal volatile bool Confirmed;
    byte[]? pending;
    internal bool FirstRead()
    {
        if(stopped||requested||checkedTx!=0||!probe.SawReceiver)return false;
        requested=true;
        return true;
    }
    internal void Receiver(ReadOnlySpan<byte> raw)
    {
        if(stopped||observations++>=Discovery.Attempts)return;
        try
        {
            if(!probe.Receive(raw))return;
            if(pending!=null){var tx=pending;pending=null;Transmitter(tx);}
            Check();
        }
        catch(Exception e) when(e is IOException or InvalidDataException)
        {
            // Uma página com dois candidatos não é uma escolha. Nunca usar
            // o cadastro para desempatar o diagnóstico da busca automática.
            if(probe.SawReceiver)stopped=true;
        }
    }
    internal void Transmitter(ReadOnlySpan<byte> raw)
    {
        if(stopped||checkedTx>=2)return;
        if(raw.Length is <13 or >64){stopped=true;return;}
        if(!probe.SawReceiver){pending=raw.ToArray();return;}
        try
        {
            probe.TransmitProof(raw);
            checkedTx++;
            Check();
        }
        catch(Exception e) when(e is IOException or InvalidDataException){stopped=true;}
    }
    void Check()
    {
        if(stopped||probe.Result(2) is not {} result)return;
        stopped=true;
        Confirmed=result.Relay&&Enrollment.Same(result.Pair,expected);
    }
}
