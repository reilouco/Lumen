namespace Nucleo;

internal enum MotorCause:byte { None, Start, Echo, Rotation, Range }

// Sobrevive à reabertura da USB. Nenhuma escrita, espera ou consulta própria.
// Só abandonar a proteção depois de identificar o mesmo par novamente.
internal sealed class MotorReturn
{
    internal volatile MotorCause Pending,LastCause;
    internal int Trips,Returns;
    internal volatile int StableMs,NeedMs;
    long first=-1,last=-1,previousSample=-1,lastReturn=-1;
    float firstC;
    int count,cycles;
    bool changed;
    internal bool Ready=>Pending!=MotorCause.None&&count>=6&&changed&&StableMs>=NeedMs;
    internal void Break()
    {
        first=last=previousSample=-1;
        count=StableMs=0;
        changed=false;
    }
    internal void Arm(MotorCause why,long now)
    {
        Break();
        // Não alternar rapidamente entre falha e curva. Falhas próximas exigem
        // mais tempo em máxima potência, mas uma partida limpa sempre é possível.
        if(lastReturn<0||now-lastReturn is <0 or >120000)cycles=0;
        else cycles=Math.Min(cycles+1,4);
        NeedMs=Math.Min(60000,(why is MotorCause.Range or MotorCause.Rotation?15000:3500)<<cycles);
        LastCause=Pending=why;
        Interlocked.Increment(ref Trips);
    }
    internal void Observe(long now,Sample? t,Feedback r,bool clean)
    {
        if(Pending==MotorCause.None)return;
        if(!clean||t==null||!t.Fresh(now)||t.Celsius>t.Release||
           r.Pwm is <250 or >255||r.Rpm is <1600 or >2250||
           r.Header==0||r.Header is <-1 or >255)
        {
            Break();
            return;
        }
        if(last>=0&&(now-last is <=0 or >1200||t.At<previousSample||Continuity.Missed(t,previousSample)))Break();
        if(first<0){first=now;firstC=t.Celsius;}
        if(previousSample!=t.At)
        {
            count++;
            changed|=t.Celsius!=firstC;
            previousSample=t.At;
        }
        last=now;
        StableMs=(int)Math.Min(60000,now-first);
    }
    internal bool Confirm(long now,Sample? current)
    {
        if(!Ready||now-last is <0 or >400||current==null||!current.Fresh(now)||
           current.At<previousSample||current.Celsius>current.Release||
           Continuity.Missed(current,previousSample))return false;
        lastReturn=now;
        Pending=MotorCause.None;
        Interlocked.Increment(ref Returns);
        Break();
        return true;
    }
}
