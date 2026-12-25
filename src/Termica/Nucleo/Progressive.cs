namespace Nucleo;

internal sealed class Peaks
{
    int hot,warm;
    internal void Record(Sample t)
    {
        if(!t.Fresh(t.End))return;
        if(t.Celsius>t.Release)Interlocked.Exchange(ref warm,1);
        if(t.Hot)Interlocked.Exchange(ref hot,1);
    }
    internal void Consume(Progressive p,long now)
    {
        if(Interlocked.Exchange(ref warm,0)!=0&&p.Stage==2)p.Interrupt();
        if(Interlocked.Exchange(ref hot,0)!=0)p.Heat(now);
    }
}

// Apenas no modo CPU_FAN do receptor original. Um pedido maior da placa
// atravessa sem conversão para porcentagem nem arredondamento.
internal sealed class Progressive
{
    internal const int Emergency=80;
    internal const int HoldMs=2000, FallPerSecond=3, ReleaseC=78, ReleaseMs=3000;
    int milliPercent;
    long last,hold,coolAt=-1,lastCoolSample=-1;
    // 0 curva, 1 pico, 2 aguardando arrefecimento, 3 descida após pico.
    internal byte Stage {get;private set;}
    internal byte Remaining {get;private set;}
    internal int Percent => (milliPercent+999)/1000;
    internal static int ToByte(int pct)=>(pct*255+50)/100;
    internal static int Minimum(float c)=>FanCurve.Default.At(c);
    internal void Recover(long now)
    {
        // Uma recuperação de confirmação começa no último comando seguro.
        // Reusar a descida progressiva e nunca encurtar um pico térmico real.
        if(Stage!=0)return;
        milliPercent=100000;
        last=hold=now;
        Stage=3;
    }
    internal void Heat(long now)
    {
        milliPercent=100000;
        last=hold=now;
        Stage=1;
        Interrupt();
    }
    internal void Interrupt()
    {
        if(Stage==3){Stage=2;milliPercent=100000;}
        coolAt=lastCoolSample=-1;
        Remaining=(byte)(Stage is 1 or 2?ReleaseMs/100:0);
    }
    internal static int Combined(int header,int floor)
        =>Math.Max(Math.Max(Motherboard.Floor,header),ToByte(floor));
    internal void Update(long now,Sample sample,bool allowFall,bool confirmed,FanCurve curve,int lastDuty,int header)
    {
        if(Stage is 1 or 2)
        {
            Stage=2;
            // Contar só o tempo entre medições independentes. Leituras
            // repetidas, falhas e a suspensão do PC não adiantam a rampa.
            if(!allowFall||sample.Celsius>sample.Release||now-last is <0 or >1200||
               lastCoolSample>=0 && sample.At-lastCoolSample is <0 or >1200)
                Interrupt();
            if(allowFall&&sample.Celsius<=sample.Release)
            {
                if(coolAt<0)coolAt=sample.At;
                lastCoolSample=sample.At;
                long elapsed=sample.At-coolAt;
                Remaining=(byte)Math.Max(0,(ReleaseMs-elapsed+99)/100);
                if(elapsed>=ReleaseMs&&confirmed)
                {
                    Stage=3;
                    Remaining=0;
                }
            }
            last=hold=now;
            return;
        }
        // Durante a volta de 100%, a placa pode manter o giro alto por mais
        // tempo. Se ela liberar o PWM de uma vez, continuar a partir do
        // comando que realmente foi enviado, sem pular a rampa que faltava.
        if(Stage==3&&lastDuty>ToByte(Percent)&&header<lastDuty)
        {
            milliPercent=Math.Max(milliPercent,(lastDuty*100000+127)/255);
            hold=Math.Min(hold,last);
        }
        int next=curve.At(sample.Celsius)*1000;
        if(next>=milliPercent)
        {
            milliPercent=next;
            hold=now+HoldMs;
        }
        else if(allowFall&&now>hold)
        {
            // Tempo real, sem acumular crédito durante pausa, eco atrasado
            // ou retomada. A rampa se aplica apenas ao piso local.
            int ms=(int)Math.Clamp(now-Math.Max(last,hold),0,1000);
            milliPercent=Math.Max(next,milliPercent-ms*FallPerSecond);
        }
        if(milliPercent==next&&header<=ToByte(Percent))Stage=0;
        last=now;
    }
}

