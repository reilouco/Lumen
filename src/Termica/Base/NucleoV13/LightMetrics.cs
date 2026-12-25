using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal enum LightStop : byte
{
    None, NoEcho, Foreign, RetainedChanged, LateEcho, TransferDeadline, Transport, Recalibration, BadClock
}

// O período inclui a transmissão real até a conclusão do último relatório USB.
// Só se contam diferenças entre quadros contíguos. Nenhum pixel sai no diagnóstico.
internal readonly record struct LightMetrics(LightStop Reason,bool Active,bool Waiting,int Pending,
    int Reordered,int Unexpected,int Resyncs,int MaxWrite,int SentAge,int Suspensions,int Batches,
    long First,long Last,long Next,int Run,int Changes,int Worst16,int MaxGap,int Echoes,int Skipped)
{
    internal const int Size=80;
    internal void Write(Span<byte> b)
    {
        b[0]=(byte)Reason;b[1]=Active?(byte)1:(byte)0;
        b[2]=Waiting?(byte)1:(byte)0;b[3]=(byte)Pending;
        B.WriteInt32LittleEndian(b[4..],Reordered);
        B.WriteInt32LittleEndian(b[8..],Unexpected);
        B.WriteInt32LittleEndian(b[12..],Resyncs);
        B.WriteInt32LittleEndian(b[16..],MaxWrite);
        B.WriteInt32LittleEndian(b[20..],SentAge);
        B.WriteInt32LittleEndian(b[24..],Suspensions);
        B.WriteInt32LittleEndian(b[28..],Batches);
        B.WriteInt64LittleEndian(b[32..],First);
        B.WriteInt64LittleEndian(b[40..],Last);
        B.WriteInt64LittleEndian(b[48..],Next);
        B.WriteInt32LittleEndian(b[56..],Run);
        B.WriteInt32LittleEndian(b[60..],Changes);
        B.WriteInt32LittleEndian(b[64..],Worst16);
        B.WriteInt32LittleEndian(b[68..],MaxGap);
        B.WriteInt32LittleEndian(b[72..],Echoes);
        B.WriteInt32LittleEndian(b[76..],Skipped);
    }
}

internal sealed class MotionLog
{
    readonly long[] ticks=new long[16];
    readonly byte[] previous=new byte[Protocol.Size];
    internal bool Active;
    internal int Run,Batches,Changes,MaxGap,Worst16,MaxWrite,SentAge,Echoes;
    internal long First,Last;
    internal void Record(ReadOnlySpan<byte> payload,long started,long end,long published)
    {
        if(payload.Length!=Protocol.Size*Protocol.Frames){Active=false;return;}
        if(!Active)
        {
            Active=true;
            Run++;
            Batches=Changes=MaxGap=Worst16=MaxWrite=SentAge=Echoes=0;
            First=end;
        }
        if(Batches>0)MaxGap=Math.Max(MaxGap,(int)(end-Last));
        MaxWrite=Math.Max(MaxWrite,(int)(end-started));
        SentAge=Math.Max(SentAge,(int)(started-published));
        if(Batches>=16)Worst16=Math.Max(Worst16,(int)(end-ticks[Batches%16]));
        ticks[Batches++%16]=Last=end;
        ReadOnlySpan<byte> prior=previous;
        while(!payload.IsEmpty)
        {
            var frame=payload[..Protocol.Size];
            if(!prior.SequenceEqual(frame)||Batches==1&&payload.Length==Protocol.Size*Protocol.Frames)Changes++;
            prior=frame;
            payload=payload[Protocol.Size..];
        }
        prior.CopyTo(previous);
    }
}
