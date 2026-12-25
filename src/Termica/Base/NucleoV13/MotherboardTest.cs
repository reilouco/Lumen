using static Nucleo.Simulation;
namespace Nucleo;

internal static class MotherboardTest
{
    internal static void Test()
    {
        var p=new Protocol(Pair);
        byte[] query=new byte[64];query[0]=16;query[1]=1;
        Motherboard.Tach(query,841);
        Require(query[2]==3&&query[3]==73&&query[4..].All(v=>v==0),"RPM reais em ordem de rede");
        Motherboard.Tach(query,0);
        Require(query[2]==0&&query[3]==0,"sem RPM antigas");
        Reject(()=>Motherboard.Tach(query,65535),"giro inválido");
        Reject(()=>Motherboard.Tach(new byte[64],877),"RPM na porta errada");
        Require(Motherboard.Read(128,88)==-1&&Motherboard.Read(0,0)==0&&Motherboard.Read(30,0)==0&&
                Motherboard.Read(0,40)==255&&Motherboard.Read(30,21)==105,"controle e firmware");
        foreach(int raw in new[]{-1,0,6,101,256})Reject(()=>p.Forward(raw),"repasse fora do limite");
        for(int raw=102;raw<=255;raw++)
        {
            var bytes=p.Forward(raw);
            Require(bytes[0][21..25].All(n=>n==raw)&&bytes[0][5]==16,"repasse fiel sem arredondamento");
        }
        foreach(string variant in new[]{"normal","sem-pwm","firmware","alternado","piso","sinal","sem-cpu","quente","servico"})
            RunBoard(p,variant);
    }
    static void RunBoard(Protocol p,string mode)
    {
        long time=20000,initial=time,frame=0;
        var s=new Shared{Relay=true,Client=true,Mode=(byte)(mode=="servico"?0:1),LastClient=time};
        int age()=>checked((int)(time-initial));
        var device=new Model(()=>time);
        device.Header=()=>mode switch{
            "sem-pwm"=>0,"firmware"=>-1,"piso"=>60,"sinal" when age()>=14000=>0,
            "alternado" when (device.Queries&1)==0=>-1,_=>age()<10000?105:115};
        bool valid=false,ceiling=false,lost=false,raised=false,follow=false;
        Sample? Sensor()=>mode=="sem-cpu"&&age()>=14000?null:
            new(mode=="quente"&&age()>=14000?68:43+age()/1000%3,time,time);
        void Wait(int duration)
        {
            var st=s.State;
            if(age()>=7000&&age()<9400&&device.Raw==(mode=="piso"?102:105))valid=true;
            if(age()>=11000&&age()<13300&&device.Raw==115)follow=true;
            if(age()>=15000&&device.Pct==100)raised=true;
            if(age()<5000&&device.Commands>0&&device.Pct==100)ceiling=true;
            if(st.Phase==Phase.SensorLost&&device.Pct==100)lost=true;
            time+=duration;
            s.LastClient=time;
            byte[] pattern=new byte[120];pattern[0]=45;pattern[61]=24;pattern[119]=63;
            s.Latest=new Input(time,pattern,++frame);
            if(age()>=26000)s.End=true;
            if(age()>34000)throw new IOException("Tempo do modelo.");
        }
        var c=new Control(p,s,Sensor,()=>device,()=>{},()=>time,Wait,s.Mode==1);
        c.Run(CancellationToken.None);
        Require(ceiling&&device.Pct==100&&device.Closed,"máximo protegido "+mode);
        if(mode is "sem-pwm" or "firmware" or "sinal" or "sem-cpu" or "quente")
        {
            var reason=mode switch{"sem-cpu"=>Issue.Sensor,"quente"=>Issue.Limit,_=>Issue.Header};
            Require(!Pilot.Qualifies(s)&&s.Cause==reason,"causa "+mode+" / "+s.Cause);
            if(mode is "sem-pwm" or "firmware")Require(s.Forwarded==0&&device.Paints==0,"sem repasse sem sinal");
            return;
        }
        Require(valid&&(mode=="piso"||follow)&&s.Verified&&s.Forwarded>=3&&device.Paints>0,"curva da placa e LEDs "+mode);
        if(mode!="servico")Require(Pilot.Qualifies(s)&&lost&&raised,"recuperação do piloto "+mode+" / "+Pilot.Evidence(s));
        else Require(!raised&&!lost&&s.FirstCurve>0,"serviço contínuo");
    }
}
