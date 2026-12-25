// Resumo do transporte no mesmo pipe do Studio. Nenhum pacote bruto ou
// endereço é persistido. O controle é o único escritor dos contadores.
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal sealed class RxDetail(uint previous,Anchor master,long since)
{
    internal const int Size=40*4;
    internal readonly int[] Values=new int[24];
    internal void Point(int index, Feedback? v,long elapsed)
    {
        Values[0]=unchecked((int)previous);Values[1]=unchecked((int)master.Tick);
        Values[2]=(int)Math.Clamp(since-master.At,0,int.MaxValue);
        int start=3+index*5;
        Values[start]=unchecked((int)(v?.Tick??0));
        Values[start+1]=v?.Rpm??0;
        Values[start+2]=v?.Pwm??0;
        Values[start+3]=v?.Header??0;
        Values[start+4]=(int)Math.Clamp(elapsed,0,int.MaxValue);
    }
    internal void Master(Anchor tx,int error)
    {
        Values[18]=unchecked((int)tx.Tick);Values[19]=error;
    }
    internal void Shift(){Values[20]=1;}
    internal void HeaderAge(long now,long at){Values[21]=(int)Math.Clamp(now-at,0,int.MaxValue);}
    internal void LastBad(int bytes,int kind){Values[22]=bytes;Values[23]=kind;}
}
internal sealed class RxTransport
{
    readonly int[] counts=new int[16];
    internal void Page(int bytes,int stale,bool firmware,int devices)
    {
        counts[bytes is >=64 and <=512&&bytes%64==0?bytes/64-1:8]++;
        counts[9]+=stale;
        if(firmware)counts[11]++;
        if(devices>1)counts[12]++;
    }
    internal void Reject(int bytes,int stale){counts[9]+=stale;counts[10]++;}
    internal void Halt(){counts[13]++;}
    internal void Shift(){counts[14]++;}
    internal void Full(){counts[15]++;}
    internal void Write(Span<byte> dest,RxDetail? detail)
    {
        for(int i=0;i<16;i++)B.WriteInt32LittleEndian(dest[(4*i)..],Volatile.Read(ref counts[i]));
        if(detail==null)return;
        for(int i=0;i<24;i++)B.WriteInt32LittleEndian(dest[(64+4*i)..],detail.Values[i]);
    }
}
