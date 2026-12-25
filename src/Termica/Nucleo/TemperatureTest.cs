using static Nucleo.Simulation;
namespace Nucleo;
internal static class TemperatureTest
{
    internal static void Test()
    {
        StartupTest.Test();
        foreach(int flag in new[]{0,1})
        for(int i=40;i<=920;i++)
        {
            uint word=((uint)(i+392*flag)<<21)|((uint)flag<<19)|0x4455u;
            Require(Lumen.Thermal.Plan.ZenValue(word)==i/8f,"temperatura e compensação");
        }
        Require(float.IsNaN(Lumen.Thermal.Plan.ZenValue(uint.MaxValue))&&float.IsNaN(Lumen.Thermal.Plan.ZenValue(0)),"SMN inválido");
        Require(Lumen.Thermal.Plan.Allowed("GenuineIntel","CPU Package") &&
            !Lumen.Thermal.Plan.Allowed("GenuineIntel","Core (Tctl/Tdie)") &&
            !Lumen.Thermal.Plan.Allowed("AuthenticAMD","CPU Package"),"identidade do sensor");
        var pairs=new Comparison();
        foreach(float? val in new float?[]{null,0,50.75f,float.NaN,117,float.PositiveInfinity})
            Require(!pairs.Add(45,val,1)&&!pairs.Add(val,45,1),"recusar divergência");
        Require(!pairs.Add(45,45,-1)&&!pairs.Add(45,45,251)&&pairs.Pairs==0,"tempo inválido");
        Require(pairs.Add(45,45.125f,10)&&pairs.Add(45,44,3)&&!pairs.Ready,"faltam pares");
        Require(pairs.Add(45,46.25f,22)&&pairs.Ready&&pairs.Difference==1.25f,"comparação completa");
        var s=new Shared{LastGap=12};
        var a=new Snapshot(Phase.SensorLost,20000,Submitted:264);
        byte[] raw=new byte[Portal.ReplySize];
        Portal.Reply(raw,a,0,0);
        Portal.Delivery(raw,a,s);
        Require(raw[3]==50&&raw[50]==8&&raw[51]==48,"entrega para R2");
        Portal.Delivery3(raw,a,s);
        Require(raw[3]==51&&raw[50]==8&&raw[51]==192&&raw[5]==0,"sem leitor na simulação");
        var control=new Regulator(true);
        long now=20000;
        int target=255;
        for(int i=0;i<60;i++)
        {
            var motor=control.Step(now,new(44+i%2,now,now),
                new((uint)now,target==255?1910:815,target,0,103),true,now);
            if(i>22)Require(motor.Ready&&motor.Raw==103,"acompanhar a placa");
            target=motor.Raw;
            now+=440;
        }
        var missed=control.Step(now,new(46,now-1300,now-1205),new((uint)now,816,103,0,103),true,now);
        Require(missed.Raw==255&&missed.Phase==Phase.SensorLost,"mesma proteção de tempo");
    }
}
