// Somente SL Wireless LCD 120 de dois fios, já pareada, sozinha no rádio V1.
// A configuração contém só os endereços autorizados. Canal físico e posição
// também precisam coincidir. Não existem operações de gravação ou pareamento.
using System.Buffers.Binary;
using System.Text.Json;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal sealed record Binding(byte[] Fan,byte[] Tx,byte Channel,byte Slot)
{
    internal static Binding Load(string file)
    {
        if(new FileInfo(file).Length is <30 or >500 || File.GetAttributes(file).HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidDataException("Cadastro da SL ausente ou irregular.");
        using var doc=JsonDocument.Parse(File.ReadAllBytes(file),new JsonDocumentOptions { MaxDepth=2 });
        var x=doc.RootElement;
        if(x.GetProperty("schema").GetInt32()!=1 || x.GetProperty("type").GetInt32()!=24)
            throw new InvalidDataException("Modelo de SL incompatível.");
        return new Binding(Convert.FromHexString(x.GetProperty("fan").GetString()!),
            Convert.FromHexString(x.GetProperty("master").GetString()!),
            x.GetProperty("channel").GetByte(),x.GetProperty("slot").GetByte()).Validate();
    }
    internal Binding Validate()
    {
        bool Good(byte[] a)=>a.Length==6 && a.Any(v=>v!=0) && a.Any(v=>v!=255);
        if(!Good(Fan)||!Good(Tx)||Fan.SequenceEqual(Tx)||Channel is <1 or >39 || Slot is <1 or >13)
            throw new InvalidDataException("Confira o vínculo e o canal do receptor.");
        return this;
    }
}
internal sealed class BoardDetected:IOException
{
    internal BoardDetected():base("O receptor indica PWM e FG externos. Rádio liberado para a ligação da placa."){}
}
internal readonly record struct Feedback(uint Tick,int Rpm,int Pwm,uint Scene,int Header=-1,byte Low=0,byte High=0);
internal readonly record struct Anchor(uint Tick,long At)
{
    internal int Index(long now,int count)
    {
        long dt=now-At;
        uint tick=unchecked(Tick+(uint)((dt*16+5)/10));
        return (int)(tick/50%count);
    }
}
internal sealed record Scene(uint Key,int Count,byte[] Preview,byte[][] Reports);

internal sealed class Protocol(Binding input)
{
    readonly Binding b=input.Validate();
    // Existe apenas durante a passagem de uma instalação aprovada. Não abre portas.
    internal PassiveDiscovery? Audit;
    internal const int Points=40,Size=Points*3,Frames=8,Max=64;
    internal uint Master(ReadOnlySpan<byte> data)
    {
        if(data.Length is <13 or >64 || data[0]!=17 || !data[1..7].SequenceEqual(b.Tx)
           || B.ReadUInt32BigEndian(data[7..])<2)throw new InvalidDataException("Transmissor não reconhecido.");
        Audit?.Transmitter(data);
        return B.ReadUInt32BigEndian(data[7..]);
    }
    // Erros de estrutura recuperáveis apenas com o vínculo já estabelecido.
    // Parse permanece estrito. Este caminho nunca devolve dados parciais.
    // O dongle também enumera receptores próximos. Uma lista completa
    // que só menciona outros pares não fornece RPM, PWM nem identidade.
    // Permitir somente uma nova consulta no orçamento de RxWindow.
    // Qualquer menção ao nosso RX ou TX fica a cargo de Parse (inclusive
    // inversão, perda de pareamento, endereço duplicado ou cabo novo).
    bool InventoryMiss(ReadOnlySpan<byte> data)
    {
        if(data.Length!=PageReader.Length || data[0]!=16 || data[1] is <1 or >10)return false;
        for(int i=0;i<data[1];i++)
        {
            var x=data.Slice(4+42*i,42);
            var rx=x[..6];
            var tx=x[6..12];
            if(x[41]!=28 || !rx.ContainsAnyExcept((byte)0) || !rx.ContainsAnyExcept((byte)255) ||
               rx.SequenceEqual(b.Fan) || rx.SequenceEqual(b.Tx) ||
               tx.SequenceEqual(b.Tx) || tx.SequenceEqual(b.Fan))return false;
        }
        return true;
    }

    internal Feedback ReadCandidate(ReadOnlySpan<byte> data)
    {
        var value=CheckedPage(data);
        // Inclui as páginas válidas que passaram por Parse antecipadamente
        // quando o dongle anunciou também a si mesmo.
        Audit?.Receiver(data);
        return value;
    }
    Feedback CheckedPage(ReadOnlySpan<byte> data)
    {
        if(data.Length is >=4 and <=512 && !data.ContainsAnyExcept((byte)0))
            throw new RxFragment(RxReason.Empty,data.Length);
        // Uma cauda sem cabeçalho nunca identifica a fan. Não procurar
        // bytes "parecidos" em outro deslocamento e não montar respostas
        // juntando dados de duas consultas.
        if(data.Length is >=64 and <=512 && data.Length%64==0 &&
           data[0]!=16 && !data.Slice(4,6).SequenceEqual(b.Fan) && data[45]!=28)
            throw new RxFragment(RxReason.Tail,data.Length);
        if(data.Length is >=4 and <=512 && data[0]==16)
        {
            if(data[1]==0 && (!data[4..].ContainsAnyExcept((byte)0)||!data[4..].ContainsAnyExcept((byte)255)))
                throw new RxFragment(RxReason.Empty,data.Length);
            if(data[1] is >1 and <=10 && data.Length>=46)
            {
                // Listas com o registro da SL seguido por registros quebrados
                // são descartadas por inteiro. Uma segunda SL vinculada, outro
                // mestre no lugar da SL ou um cabo com PWM nunca entra aqui.
                bool broken=false,paired=false;
                Span<byte> only=stackalloc byte[46];
                for(int i=0;i<data[1];i++)
                {
                    int start=4+42*i;
                    if(start>=data.Length){broken=true;break;}
                    var x=data[start..Math.Min(data.Length,start+42)];
                    bool ours=x.Length>=6&&x[..6].SequenceEqual(b.Fan);
                    bool bound=x.Length>=12&&x[6..12].SequenceEqual(b.Tx);
                    if(ours||bound)
                    {
                        if(paired||!ours||!bound||x.Length<42||x[41]!=28)return Parse(data);
                        // Os campos deste registro também passam pela validação estrita.

                        data[..4].CopyTo(only);only[1]=1;x.CopyTo(only[4..]);
                        _=Parse(only);
                        paired=true;
                    }
                    else if(x.Length<42||x[41]!=28)broken=true;
                }
                if(broken&&paired)throw new RxFragment(RxReason.Marker,data.Length);
            }
            if(data[1]==1 && (data.Length<46 || data[45]!=28 ||
                    B.ReadUInt32BigEndian(data[18..])<2))
            {
                var r=data[4..Math.Min(46,data.Length)];
                bool same=r[..Math.Min(6,r.Length)].SequenceEqual(b.Fan.AsSpan(0,Math.Min(6,r.Length))) &&
                    (r.Length<=6||r[6..Math.Min(12,r.Length)].SequenceEqual(b.Tx.AsSpan(0,Math.Min(6,r.Length-6)))) &&
                    (r.Length<=12||r[12]==b.Channel)&&(r.Length<=13||r[13]==b.Slot)&&
                    (r.Length<=18||r[18]==0)&&(r.Length<=19||r[19]==1)&&
                    (r.Length<=24||r[24]==24)&&(r.Length<=25||!r[25..Math.Min(28,r.Length)].ContainsAnyExcept((byte)0))&&
                    (r.Length<=28||(r[28]&240)==0);
                for(int n=30;same&&n<36&&n<r.Length;n++)
                    same=(n%2==0?(r[n]&15):r[n])==0;
                if(same)
                    throw new RxFragment(data.Length<46?RxReason.Partial:
                        data[45]!=28?RxReason.Marker:RxReason.InvalidTick,data.Length);
            }
        }
        if(InventoryMiss(data))throw new RxFragment(RxReason.Rejected,data.Length);
        return Parse(data);
    }
    internal Feedback Parse(ReadOnlySpan<byte> data)
    {
        if(data.Length is <46 or >512 || data[0]!=16 || data[1] is <1 or >10 || data.Length<4+42*data[1])
            throw new InvalidDataException("Resposta incompleta do receptor.");
        int n=0,matched=0;
        Feedback one=default;
        for(int i=0;i<data[1];i++)
        {
            var r=data.Slice(4+42*i,42);
            if(r[41]!=28)throw new InvalidDataException("Registro de rádio incompleto.");
            bool fan=r[0..6].SequenceEqual(b.Fan);
            if(fan)matched++;
            if(r[18]==255||!r[6..12].SequenceEqual(b.Tx))continue;
            if(fan&&r[12]==b.Channel&&r[13]==b.Slot&&r[19]==1&&r[18]==0&&
               B.ReadUInt32LittleEndian(r[24..])==24&&(r[28]&0x30)==0x30)
                throw new BoardDetected();
            if(++n!=1 || !fan || r[12]!=b.Channel || r[13]!=b.Slot || r[18]!=0 || r[19]!=1 ||
                B.ReadUInt32LittleEndian(r[24..])!=24 || (r[28]&240)!=0)
                throw new InvalidDataException("Outro vínculo, mais de uma fan ou cabo com PWM. Controle bloqueado.");
            for(int j=30;j<36;j+=2)
                if((B.ReadUInt16BigEndian(r[j..])&4095)!=0)throw new InvalidDataException("Outra fan no grupo.");
            one=new(B.ReadUInt32BigEndian(r[14..]),B.ReadUInt16BigEndian(r[28..])&4095,r[36],B.ReadUInt32BigEndian(r[20..]),Motherboard.Read(data[2],data[3]),data[2],data[3]);
        }
        if(n!=1||matched!=1||one.Tick<2)throw new InvalidDataException("Falta a SL pareada ou o contador é inválido.");
        return one;
    }
    internal byte Channel=>b.Channel;
    byte[] Command(byte kind)
    {
        byte[] raw=new byte[240];
        raw[0]=18;raw[1]=kind;
        if(kind!=20)b.Fan.CopyTo(raw,2);
        b.Tx.CopyTo(raw,8);
        return raw;
    }
    byte[][] Split(byte[] block)
    {
        byte[][] items=new byte[4][];
        for(byte i=0;i<4;i++)
        {
            byte[] part=items[i]=new byte[64];
            part[0]=16;part[1]=i;part[2]=b.Channel;part[3]=block[1]==20?(byte)255:b.Slot;
            Buffer.BlockCopy(block,i*60,part,4,60);
        }
        return items;
    }
    internal static int Duty(int pct)=>pct is >=60 and <=100?(pct*255+50)/100:throw new InvalidDataException("PWM fora do limite.");
    internal byte[][] Power(int pct)=>MotorFrame(Duty(pct));
    internal byte[][] Forward(int raw)
    {
        if(raw is <Motherboard.Floor or >255)throw new InvalidDataException("PWM da placa fora dos limites.");
        return MotorFrame(raw);
    }
    byte[][] MotorFrame(int raw)
    {
        byte[] p=Command(16);
        p[14]=b.Slot;p[15]=b.Channel;p[16]=1;
        p.AsSpan(17,4).Fill((byte)raw);
        return Split(p);
    }
    internal byte[][] Clock()
    {
        byte[] p=Command(20);
        p.AsSpan(14,50).Fill(20);
        return Split(p);
    }
    internal Scene Colors(ReadOnlySpan<byte> rgb,int slot)
    {
        int count=rgb.Length/Size;
        if((rgb.Length!=Size&&rgb.Length!=Size*Frames)||slot<0||slot>=count||rgb.ContainsAnyExceptInRange((byte)0,(byte)Max))
            throw new InvalidDataException("RGB fora do intervalo.");
        // TinyUZ literal. Não aceitar instruções, blocos ou identificadores do cliente.
        byte[] buf=new byte[6+rgb.Length/8*9];
        buf[0]=1;buf[^2]=12;
        for(int i=0,j=4;i<rgb.Length;i+=8,j+=9)
        {
            buf[j]=255;
            rgb.Slice((i+(count-slot)*Size)%rgb.Length,8).CopyTo(buf.AsSpan(j+1));
        }
        ushort interval=count==1?(ushort)8000:(ushort)50;
        Span<byte> tag=stackalloc byte[11];
        tag.Clear();B.WriteUInt16BigEndian(tag,interval);
        tag[4]=(byte)count;tag[5]=Points;
        uint id=2166136261;
        foreach(byte x in buf)id=unchecked((id^x)*16777619);
        foreach(byte x in tag)id=unchecked((id^x)*16777619);
        id|=0x80000000;
        if(id==uint.MaxValue)throw new InvalidDataException("Identificador de luz inválido.");
        var h=Command(32);
        B.WriteUInt32BigEndian(h.AsSpan(14),id);
        h[19]=(byte)(1+(buf.Length+219)/220);
        B.WriteInt32BigEndian(h.AsSpan(20),buf.Length);
        h[26]=(byte)count;h[27]=Points;
        B.WriteUInt16BigEndian(h.AsSpan(32),interval);
        var parts=new List<byte[]>(36);
        var header=Split(h);
        for(int i=0;i<4;i++)parts.AddRange(header);
        h.AsSpan(20).Clear();
        for(int i=0;i<buf.Length;i+=220)
        {
            h[18]++;
            h.AsSpan(20).Clear();
            buf.AsSpan(i,Math.Min(220,buf.Length-i)).CopyTo(h.AsSpan(20));
            parts.AddRange(Split(h));
        }
        return new(id,count,rgb[^Size..].ToArray(),parts.ToArray());
    }
}
