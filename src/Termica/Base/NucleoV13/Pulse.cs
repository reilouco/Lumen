using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// O pulso 0x14 mantém a referência de tempo do grupo. Ele vai pelo mesmo
// escritor, depois do comando de velocidade. Nunca criar um segundo timer.
internal sealed class Pulse
{
    internal const int Size=8*4;
    readonly int[] values=new int[8];
    static int Ms(long elapsed)=>(int)Math.Clamp(elapsed,0,int.MaxValue);
    internal static bool Due(long elapsed,int nextPeriod)
    {
        // Dois ciclos estáticos de 440 ms podem marcar 875 ms no relógio
        // do Windows. Não deixar a diferença empurrar o envio até 1,32 s.
        // Na animação, quatro ciclos de 250 ms. Não gerar rajadas ao trocar.
        return elapsed>=820||elapsed>=580&&elapsed+nextPeriod>1030;
    }
    internal void Written(long now,long previous,bool moving)
    {
        values[0]++;
        if(previous<0)return;
        int ms=Ms(now-previous);
        values[1]=Math.Max(values[1],ms);
        if(ms>1050)values[2]++;
        if(ms<880)values[3]++;
        if(moving)values[7]=Math.Max(values[7],ms);
    }
    internal void Jump(long now,long previous)
    {
        values[4]++;
        values[5]=previous<0?0:Ms(now-previous);
    }
    internal void WithMiddle()=>values[6]++;
    internal void Write(Span<byte> dest)
    {
        for(int i=0;i<values.Length;i++)
            B.WriteInt32LittleEndian(dest[(4*i)..],Volatile.Read(ref values[i]));
    }
    internal static void Test()
    {
        // Quantização simulada de GetTickCount64 em passos de 15,625 ms.
        long Longest(bool current,int period)
        {
            long last=0,max=0;
            for(long t=0;t<=100000;t+=period)
            {
                long now=t*8/125*125/8;
                if(current?Due(now-last,period):now-last>=880)
                {max=Math.Max(max,now-last);last=now;}
            }
            return max;
        }
        long old=Longest(false,440),fresh=Longest(true,440),color=Longest(true,250);
        Simulation.Require(old>1300&&fresh<905&&color==1000,"quantização e pulso");
        Simulation.Require(!Due(390,440)&&!Due(750,250)&&Due(750,440)&&Due(875,440)&&
            Due(1000,250)&&!Due(95,440),"sem pulsos em rajada");
        Console.WriteLine($"Pulso simulado · intervalo máximo parado {old} para {fresh} ms. Movimento {color} ms.");
    }
}

