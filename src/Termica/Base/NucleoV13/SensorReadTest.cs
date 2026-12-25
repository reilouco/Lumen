using static Nucleo.Simulation;
namespace Nucleo;

internal static class SensorReadTest
{
    internal static void Test()
    {
        long now=20000;
        int n=0,calls=0;
        bool Wait(int ms){now+=ms;return false;}
        float? Poll(){now+=10;calls++;return calls<=n?null:47.5f;}
        for(n=0;n<5;n++)
        {
            calls=0;
            var worker=new SensorRead(()=>now,Poll,Wait);
            long start=now;
            var reading=worker.Take();
            Require(calls==Math.Min(3,n+1)&&now-start<=126,"leitura sob contenção limitada");
            if(n<3)
            {
                Require(reading!=null&&reading.At==now-10&&reading.End==now&&reading.Celsius==47.5f&&
                        worker.Recovered==(n==0?0:1)&&worker.Misses==0,"somente dado recém medido");
            }
            else Require(reading==null&&worker.Misses==1&&worker.Recovered==0,"não renovar a leitura anterior");
        }
        foreach(float bad in new float[]{float.NaN,-1,0,4,80,81,120})
        {
            calls=0;
            var worker=new SensorRead(()=>now,()=>{calls++;return bad;},Wait);
            var read=worker.Take();
            Require(read!=null&&calls==1&&read.Celsius.Equals(bad)&&worker.Retries==0,"não esperar para proteger");
        }
        foreach(bool cancel in new[]{true,false})
        {
            calls=0;
            var worker=new SensorRead(()=>now,()=>{calls++;if(!cancel)now+=180;return null;},_=>cancel);
            Require(worker.Take()==null&&calls==1,"ignorar reinício tardio ou cancelado");
        }
        // Disputas curtas não alteram a curva. Perder amostras pelo prazo
        // normal mantém a solicitação de 100% até os ecos e a recuperação.
        now=20000;
        long last=now;
        Sample? sample=null;
        var reg=new Regulator(true);
        Motor motor=new(100,Phase.Starting,false);
        int high=0,unexpected=0,post=0;
        for(int i=0;i<78;i++)
        {
            var step=now;
            if(i%4==0&&i<32)n=2;
            else n=i is >=32 and <37?6:0;
            calls=0;
            var worker=new SensorRead(()=>now,Poll,Wait);
            var current=worker.Take();
            if(current!=null)
            {
                last=current.At;
                sample=current with{Celsius=46.5f+i%2};
            }
            int prev=motor.Raw;
            motor=reg.Step(now,sample,new((uint)now,prev==255?1910:823,prev,0,105),true,now);
            // Cinco segundos de retenção do máximo após a identificação e os ecos.
            if(i is >=16 and <32 && motor.Raw!=105)unexpected++;
            if(now-last>1200&&motor.Raw==255)high++;
            if(i is >70&&motor.Raw==105)post++;
            now=step+445;
        }
        Require(unexpected==0&&high>=3&&post>0,$"contenda ({unexpected}), perda prolongada, máximo ({high}) e volta à placa ({post}), fase {motor.Phase}");
    }
}
