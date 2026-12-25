namespace Nucleo;

// O dongle recebe o PWM do conector da placa e emula o tacômetro da SL.
// A consulta 0x10 transporta o último giro lido. A resposta pode trazer
// versão no lugar de uma medição. O serviço nunca publica RPM calculadas.
internal sealed class Motherboard
{
    internal const int Floor=102; // 40%, somente com o cabo original em sincronismo.
    internal static int Read(byte low,byte high)
    {
        if((low&128)!=0)return -1; // versão de firmware
        int total=low+high;
        if(total==0)return 0;
        return 255*high/total;
    }
    internal static void Tach(Span<byte> question,int rpm)
    {
        if(question.Length!=64||question[0]!=16||question[1]!=1||rpm is <0 or >2400)
            throw new InvalidDataException("Tacômetro inválido.");
        System.Buffers.Binary.BinaryPrimitives.WriteUInt16BigEndian(question[2..],(ushort)rpm);
    }
    internal static int Percent(int raw)=>(raw*100+127)/255;
    internal int Raw {get;private set;}
    internal int Count {get;private set;}
    long measured=-1;
    internal int Duty=>Math.Max(Floor,Raw);
    internal bool Update(long now,Feedback report,bool fresh)
    {
        if(report.Header==0||report.Header is <-1 or >255||now<measured||
           (measured>=0&&now-measured>1200))
        {
            Raw=Count=0;measured=-1;
        }
        if(fresh && report.Header is >0 and <=255)
        {
            measured=now;
            Raw=report.Header;
            if(Count<3)Count++;
        }
        return Count>=3;
    }
}
