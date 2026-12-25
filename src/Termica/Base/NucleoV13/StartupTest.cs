using static Nucleo.Simulation;
namespace Nucleo;

// Simula o serviço, incluindo três identificações do rádio, a espera do
// termômetro, os intervalos entre retornos e a confirmação do CPU_FAN.
// O relógio só avança com o agendamento feito pelo próprio Control.Run.
internal static class StartupTest
{
    internal static void Test()
    {
        const int priorLimit=16900;
        Require(Startup.VerifyMs+3500<Startup.LauncherSeconds*1000,"margem para o serviço encerrar");
        var probe=new Shared{Relay=true,Verified=true,Forwarded=3,
            State=new(Phase.Curve,10000,4200,823,105,41,Header:105,Aim:105,Guard:40)};
        var valid=new Sample(42,9980,9981);
        Require(Startup.Check(probe,valid,true,3,101,false,10000,out bool accept)==Issue.None&&accept,"leitor e giro confirmados");
        Require(Startup.Check(probe,new(65,9980,9981),true,3,101,false,10000,out accept)==Issue.Limit&&!accept,"corte na partida");
        Require(Startup.Check(probe,valid,false,3,4,false,10000,out accept)==Issue.Sensor&&!accept,"recusa do leitor geral na migração");
        Require(Startup.Check(probe,valid,true,2,100,false,10000,out accept)==Issue.None&&!accept,"comparação incompleta");
        Require(Startup.Check(probe,valid,true,3,100,false,11201,out accept)==Issue.None&&!accept,"amostra expirada");
        Require(Startup.Check(probe,valid,true,3,100,true,10000,out accept)==Issue.Radio&&!accept,"canal interrompido");
        probe.Forwarded=2;
        Require(Startup.Check(probe,valid,true,3,100,false,10000,out accept)==Issue.None&&!accept,"menos de três repasses");
        probe.Forwarded=3;
        probe.State=probe.State with{Pwm=255};
        Require(Startup.Check(probe,valid,true,3,100,false,10000,out accept)==Issue.None&&!accept,"resposta anterior ao repasse");
        foreach(int delay in new[]{0,450,970,2600,5300})
        {
            long now=10000,initial=now,firstCommand=-1,ready=-1;
            var state=new Shared{Relay=true};
            var model=new Model(()=>now){Header=()=>105};
            model.Trace=pct=>{if(pct<100 && firstCommand<0)firstCommand=now-initial;};
            Sample? Read()
            {
                if(now-initial<delay)return null;
                long n=(now-initial-delay)/300;
                long stamp=initial+delay+n*300;
                return new(42+0.125f*(n%3),stamp,stamp);
            }
            using var cancel=new CancellationTokenSource();
            var control=new Control(new Protocol(Pair),state,Read,()=>model,()=>{},()=>now,
                ms=>{
                    var sample=Read();
                    var issue=Startup.Check(state,sample,sample!=null,sample!=null?3:0,sample!=null?1:0,false,now,out bool ok);
                    if(issue!=Issue.None)throw new InvalidDataException("A partida virtual foi recusada.");
                    if(ok)
                    {
                        ready=now-initial;
                        cancel.Cancel();
                    }
                    now+=ms;
                    if(now-initial>=30000)cancel.Cancel();
                });
            control.Run(cancel.Token);
            Require(ready>0&&ready+125<Startup.VerifyMs&&state.Forwarded>=3&&state.High>=3&&state.Reduced>=1&&
                    state.FirstCurve>0&&model.Paints==0,"partida do serviço e confirmação da placa");
            Console.WriteLine($"Partida simulada · sensor {delay} ms · primeiro repasse {firstCommand} ms · curva confirmada {ready} ms");
            if(delay>0)
            {
                Require(firstCommand>=delay+14500,"proteção térmica antes de repassar");
                Require(ready>priorLimit,"reprodução do prazo curto na partida a frio");
            }
        }
    }
}
