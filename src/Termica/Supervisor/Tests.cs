using Lumen.Thermal;
static class Tests
{
    static readonly Host cpu=new(Host.Amd,"AMD teste");
    static Observation Sample(long t,float c=46) => new(cpu.Name,"Core (Tctl/Tdie)",t,t,c,1,cpu.VendorId,80);
    static int checks=0;
    static void Check(bool success)
    {
        if(!success) throw new Exception("Falha no autoteste "+checks);
        checks++;
    }
    static void Refuses(Action f)
    {
        bool refused=false;
        try { f(); } catch(InvalidOperationException) { refused=true; }
        Check(refused);
    }
    public static int Run()
    {
        var c=new Criteria("--ensaio",cpu);
        c.Inspect(0,Sample(0));
        Refuses(()=>c.Inspect(1,Sample(1,57)));
        c.Start(2);
        for (int i=3;i<12002;i+=500){ c.Inspect(i,Sample(i));c.Renew(i); }
        Refuses(()=>c.Inspect(12002,Sample(12002)));
        foreach(var (mode,ms) in new[]{("--prova",20000),("--perfil",38000)})
        {
            var x=new Criteria(mode,cpu);
            x.Start(100);
            for(int t=100;t<100+ms;t+=285){x.Inspect(t,Sample(t));x.Renew(t);}
            x.Inspect(99+ms,Sample(99+ms));
            Refuses(()=>x.Inspect(100+ms,Sample(100+ms)));
        }
        foreach(string mode in new[]{"--ensaio","--prova","--perfil","--curva","--livre"})
        {
            var g=new Criteria(mode,cpu);
            g.Start(101);
            Refuses(()=>g.Inspect(100,Sample(100)));
            Refuses(()=>g.Inspect(200,Sample(200,0)));
            Refuses(()=>g.Inspect(200,Sample(200,float.NaN)));
            Refuses(()=>g.Inspect(200,Sample(200) with {cpu="GPU"}));
            Refuses(()=>g.Inspect(200,Sample(200) with {sensor="ACPI"}));
            Refuses(()=>g.Inspect(200,Sample(300)));
            Refuses(()=>g.Inspect(1901,Sample(102)));
            if(mode is "--ensaio" or "--prova" or "--perfil")Refuses(()=>g.Inspect(2000,Sample(2000,65)));
            else g.Inspect(2000,Sample(2000,70));
            Refuses(()=>g.Inspect(2101,Sample(2101)));
        }
        var intel=new Host(Host.Intel,"Intel teste");
        var intelCheck=new Criteria("--curva",intel);
        var pkg=new Observation(intel.Name,"CPU Package",1,1,39,0,intel.VendorId,75);
        intelCheck.Inspect(1,pkg);
        intelCheck.Start(1);
        Refuses(()=>intelCheck.Inspect(2,pkg with{sensor="Intel Core Max"}));
        Refuses(()=>intelCheck.Inspect(2,pkg with{sensor="Core Average"}));
        Refuses(()=>intelCheck.Inspect(2,pkg with{vendor=Host.Amd}));
        Refuses(()=>intelCheck.Inspect(2,pkg with{trip=80}));
        Refuses(()=>intelCheck.Inspect(2,pkg with{celsius=75}));
        Console.WriteLine(checks+" verificações de limites passaram. Sem USB, sensor ou serviços.");
        return 0;
    }
}
