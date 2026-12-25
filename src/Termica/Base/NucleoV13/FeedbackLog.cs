using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// Contadores de diagnóstico independentes do PWM e dos pixels. Um lote só
// ganha crédito quando o próprio identificador volta dentro do seu prazo.
internal readonly record struct FeedbackLog(int Zero,int One,int Replaced,int Recovered,
    int UnexpectedLow,int UnexpectedHigh,int Longest,int Gated,int NoInput,int Busy,
    int Changes,int Batches,int Echoes,int Attempts,long First,long Last)
{
    internal const int Size=72;
    internal void Write(Span<byte> b)
    {
        B.WriteInt32LittleEndian(b,Zero);
        B.WriteInt32LittleEndian(b[4..],One);
        B.WriteInt32LittleEndian(b[8..],Replaced);
        B.WriteInt32LittleEndian(b[12..],Recovered);
        B.WriteInt32LittleEndian(b[16..],UnexpectedLow);
        B.WriteInt32LittleEndian(b[20..],UnexpectedHigh);
        B.WriteInt32LittleEndian(b[24..],Longest);
        B.WriteInt32LittleEndian(b[28..],Gated);
        B.WriteInt32LittleEndian(b[32..],NoInput);
        B.WriteInt32LittleEndian(b[36..],Busy);
        B.WriteInt32LittleEndian(b[40..],Changes);
        B.WriteInt32LittleEndian(b[44..],Batches);
        B.WriteInt32LittleEndian(b[48..],Echoes);
        B.WriteInt32LittleEndian(b[52..],Attempts);
        B.WriteInt64LittleEndian(b[56..],First);
        B.WriteInt64LittleEndian(b[64..],Last);
    }
}
