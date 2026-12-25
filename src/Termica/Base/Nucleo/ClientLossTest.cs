// O serviço funciona no boot sem a janela. A perda inesperada de uma sessão
// aberta e a saída normal são eventos diferentes. O cenário sem fluxo também
// testa o caso em que nem o timeout do servidor do pipe chegou a executar.
using static Nucleo.Simulation;
namespace Nucleo;

internal static class ClientLossTest
{
    static object One(string name)
    {
        const long Begin=20000,Cut=35000,Resume=53500;
        long now=Begin,last=0,at=-1,high=-1,confirmed=-1,lower=-1,back=-1;
        int previous=0;
        bool lost=name is "fechamento-inesperado" or "fluxo-parado" or "fluxo-retomado";
        bool stall=name is "fluxo-parado" or "fluxo-retomado";
        var s=new Shared();
        var input=new Portal(s,"simulado");
        var data=new byte[Portal.RequestSize];
        "SLI1"u8.CopyTo(data);
        using var cancel=new CancellationTokenSource();
        var device=new Model(()=>now);
        device.Trace=pct=>
        {
            if(at<0)return;
            if(pct==100&&high<0)high=now;
            if(pct<100&&high>0&&lower<0)lower=now;
        };
        void Wait(int duration)
        {
            if(s.State is {Phase:Phase.Protecting,Full:true} && confirmed<0)confirmed=now;
            now+=duration;
            if(now>=Cut&&at<0)
            {
                at=now;last=s.LastClient;previous=device.Pct;
                Require(s.State.Phase==Phase.Curve&&previous is >60 and <92,"curva estável antes do corte");
                if(name is "saida-normal" or "fechamento-inesperado")
                {
                    if(name=="saida-normal")
                    {
                        data[5]=1;
                        Require(!input.Accept(data,now),"saída pelo canal normal");
                    }
                    else s.AppLost=true;
                    s.Client=false;s.Latest=null;
                }
            }
            if(name!="sem-login"&&(now<Cut||name=="fluxo-retomado"&&now>=Resume||
                name=="atraso-curto"&&now>=Cut+740))
            {
                if(now>=Cut&&back<0)back=now;
                Require(input.Accept(data,now),"mensagem normal do Studio");
            }
            if(now>=Resume+18500)cancel.Cancel();
        }
        new Control(new Protocol(Pair),s,()=>new(43+(int)(now/1000%3),now,now),
                    ()=>device,()=>{},()=>now,Wait).Run(cancel.Token);
        if(lost)
        {
            Require(high>=at&&confirmed>=high&&confirmed-high is >=1200 and <2200,
                    "máximo com ecos novos "+name);
            if(stall)Require(high-last is >=1500 and <=1940,"limite de silêncio do Studio");
            else Require(high-at<=440,"perda explícita sem espera");
            if(name=="fluxo-parado")
                Require(lower<0&&s.State is {Phase:Phase.Protecting,Full:true,Pct:100},"silêncio sustentado");
            else Require(lower-(back>0?back:high)>=10000&&device.Pct<100&&s.State.Phase==Phase.Curve,
                    "retomada gradual somente após período saudável");
        }
        else Require(high<0&&s.State.Phase==Phase.Curve&&device.Pct<80,"autonomia normal "+name);
        return new{caso=name,pct_anterior=previous,pedido_maximo=high>=0,
            ms_desde_ultima_mensagem=last>0&&high>0?(long?)(high-last):null,
            ms_ate_confirmar=confirmed<0?(long?)null:confirmed-high,
            ms_para_reduzir_apos_normalizar=lower<0?(long?)null:lower-(back>0?back:high),
            pct_final=device.Pct};
    }
    internal static object[] Test()=>new[]{"sem-login","saida-normal","atraso-curto","fechamento-inesperado",
        "fluxo-parado","fluxo-retomado"}.Select(One).ToArray();
}
