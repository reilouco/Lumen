// Somente para comprovar o reconhecimento neste PC. Fora do pacote público.
// O diagnóstico nunca envia um comando de motor, luz, LCD ou pareamento.
// O serviço que já existia é o único processo que regula a fan.
using System.IO.Pipes;
using Microsoft.Win32;
using System.ServiceProcess;
using System.Text.Json;
using System.Diagnostics;
using Lumen.Thermal;

namespace Nucleo;

internal static class ConferenciaLocal
{
    const string R15="D76917901684DC9A136C6149D9EC7A404A54BCA07E0BADA7AFF7614F0F1C450A";
    static string Link=>Path.Combine(Program.Home,"vinculo.json");
    static string Image=>Path.Combine(Program.Home,"NucleoSL.exe");
    static readonly List<byte[]> Rx=new(),Tx=new();
    static void Check(bool safe,string text){if(!safe)throw new IOException(text);}
    internal static byte[] Echo(ReadOnlySpan<byte> raw,bool master)
    {
        byte[] copy=raw.ToArray();
        (master?Tx:Rx).Add(copy);
        return copy;
    }
    static void VerifyOwner()
    {
        Deployment.CheckOwned();
        foreach(var f in new[]{Program.Home,Image,Link})
            Check(!File.GetAttributes(f).HasFlag(FileAttributes.ReparsePoint),"Pasta redirecionada.");
        using var root=Registry.LocalMachine.OpenSubKey(Receipt.PathKey);
        Check(Receipt.Hash(Image)==R15&&root?.GetValue("VerificadoV15") is string h&&
              h==R15+"."+Receipt.Hash(Link)+".CPU_FAN","O controlador ativo mudou.");
        Inventory.Free();
        Inventory.Radio();
        using var ctl=new ServiceController(Program.Name,".");
        Check(ctl.Status==ServiceControllerStatus.Running && ctl.CanStop &&
              ctl.DependentServices.Length==0 && ctl.StartType==ServiceStartMode.Automatic,"R15 indisponível.");
    }
    static void Send(NamedPipeServerStream channel,object message)
    {
        byte[] data=System.Text.Encoding.UTF8.GetBytes(JsonSerializer.Serialize(message)+"\n");
        Check(data.Length<1024,"Mensagem excedida.");
        using var expiry=new CancellationTokenSource(2500);
        channel.WriteAsync(data.AsMemory(),expiry.Token).AsTask().GetAwaiter().GetResult();
    }
    static void Request(NamedPipeServerStream channel,char marker)
    {
        using var expiry=new CancellationTokenSource(3000);
        var code=new byte[1];
        Check(channel.ReadAsync(code.AsMemory(),expiry.Token).AsTask().GetAwaiter().GetResult()==1&&
              code[0]==marker,"Cliente ausente.");
    }
    static void Restore()
    {
        Deployment.CheckOwned();
        using var ctl=new ServiceController(Program.Name,".");
        for(int i=0;i<2;i++)
        {
            try
            {
                ctl.Refresh();
                if(ctl.Status==ServiceControllerStatus.StopPending)
                    ctl.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromSeconds(4));
                ctl.Refresh();
                if(ctl.Status==ServiceControllerStatus.Stopped)ctl.Start();
                ctl.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromSeconds(6));
                return;
            }
            catch when(i==0){Thread.Sleep(250);}
        }
    }
    static bool Replay(Binding b,PairHint? card,bool saved)
    {
        try
        {
            int n=0;
            var test=new Discovery(card);
            foreach(var frame in Rx)
            {
                var response=test.Observe(frame,_=>Tx[n++],saved?b:null);
                if(response!=null)
                {
                    response.Match(b,true);
                    return n==2;
                }
            }
        }
        catch{}
        return false;
    }
    static void Thermal(Sensor s,bool starting)
    {
        var t=s.Latest;
        Check(s.Focused&&s.Paired>=3&&s.PairError<=250&&s.LongestGap<=900&&
              t!=null&&t.Fresh(Time.Now)&&!t.TrialLimit&&(!starting||!t.TooWarm),"Leitura fora dos limites.");
    }
    static void Prepare(Sensor s,Process client)
    {
        long start=Time.Now;
        while((!s.Focused||s.Latest==null)&&Time.Now-start<7000&&!client.HasExited)Thread.Sleep(90);
        Thermal(s,true);
        int reads=s.Readings,attempt=s.Qualifications,opened=s.Reopens;
        start=Time.Now;
        while(Time.Now-start<36000)
        {
            Thermal(s,true);
            Check(!client.HasExited && s.Reopens==opened&&s.Qualifications==attempt,"Leitor interrompido.");
            Thread.Sleep(125);
        }
        Thermal(s,true);
        Check(s.Readings-reads>=102&&!client.HasExited,"Leituras insuficientes.");
    }
    static void Exchange(Action pause, Action survey,Action restore)
    {
        try{pause();survey();}
        finally{restore();}
    }
    static string Reason(Exception e)
    {
        if(e is System.ComponentModel.Win32Exception os)return "Windows "+os.NativeErrorCode;
        if(e is InvalidDataException or IOException or System.TimeoutException)
        {
            var known=new[]{"Página","Identidade","Registro","Nenhuma","O par","O grupo","A SL","Mais de","O relógio","Relógio","Sinal",
                "Transmissor","A fan","Leitura","Consulta","Tempo","Aprovação","O controlador","Leitor","R15","Confira","A conexão","Outro","Fila","Resposta","Cliente","O inventário","Pasta"};
            if(known.Any(k=>e.Message.StartsWith(k,StringComparison.Ordinal))&&e.Message.Length<105&&
               !e.Message.Contains('\\')&&!e.Message.Contains('/'))return e.Message;
        }
        return e.GetType().Name;
    }
    static int Run(NamedPipeServerStream channel,Process client)
    {
        Request(channel,'R');
        bool began=false,resumed=false,match=false,viaCard=false,repeat=false;
        long duration=0;
        Enrollment? pair=null;
        string why="";
        try
        {
            using var mutex=new Mutex(true,@"Global\SLStudio.AcaoNucleo.v1",out bool alone);
            Check(alone,"Outro ensaio em andamento.");
            VerifyOwner();
            using var lockedImage=File.OpenRead(Image);
            using var lockedPair=File.OpenRead(Link);
            using var sensor=new Sensor();
            Prepare(sensor,client);
            VerifyOwner();
            Send(channel,new{stage="pronto",readings=sensor.Readings});
            Request(channel,'G');
            Thermal(sensor,true);
            Check(!client.HasExited,"Cliente ausente.");
            var service=new Deployment();
            Exchange(()=>{
                began=true;
                service.Release();
            },()=>{
                long start=Time.Now;
                void Guard()
                {
                    Thermal(sensor,false);
                    Check(!client.HasExited&&Time.Now-start<4400,"Tempo de identificação excedido.");
                }
                try
                {
                    Guard();
                    // O hardware determina o vínculo, sem entrada do cadastro ou cartão.
                    try{pair=Discovery.Scan(null,Guard);}
                    catch(System.ComponentModel.Win32Exception ex) when(ex.NativeErrorCode is 32 or 170 && Rx.Count==0&&Time.Now-start<200)
                    {
                        Thread.Sleep(85);Guard();pair=Discovery.Scan(null,Guard);
                    }
                }
                finally{duration=Time.Now-start;}
            },()=>{Restore();resumed=true;});
            VerifyOwner();
            // Só depois do retorno da R15 comparar a resposta com o vínculo aprovado.
            var b=Binding.Load(Link);
            pair!.Match(b,true);
            match=true;
            viaCard=Replay(b,new PairHint(b.Fan.Concat(b.Tx).ToArray()),false);
            repeat=Replay(b,null,true);
        }
        catch(Exception ex){why=Reason(ex);}
        if(began&&!resumed)
        {
            try{Restore();resumed=true;}catch{why="Confira a R15 imediatamente.";}
        }
        bool ok=match&&viaCard&&repeat&&resumed;
        int masters=0,groups=0,only=0,mixed=0,pwm=0,fw=0;
        foreach(var x in Rx)
        {
            if(x.Length!=448||x[0]!=16||x[1] is <1 or >10)continue;
            if(x[1]==1)only++;else mixed++;
            if(Motherboard.Read(x[2],x[3])>=0)pwm++;else fw++;
            for(int j=0;j<x[1];j++)
            {
                int i=4+j*42;
                if(x[i+18]==255)masters++;else groups++;
            }
        }
        Send(channel,new{stage="fim",ok,began,resumed,match,viaCard,repeat,why,duration,
            rx=Rx.Count,tx=Tx.Count,samples=pair?.Samples??0,masters,groups,only,mixed,pwm,fw});
        foreach(var a in Rx.Concat(Tx))Array.Clear(a);
        return ok?0:1;
    }
    static int Dry()
    {
        for(int fail=0;fail<=2;fail++)
        {
            string order="";
            try
            {
                Exchange(()=>{order+="p";if(fail==1)throw new IOException();},
                         ()=>{order+="q";if(fail==2)throw new IOException();},()=>order+="r");
            }
            catch(IOException){}
            Check(order==(fail==1?"pr":"pqr"),"Ordem de restauração incorreta.");
        }
        Console.WriteLine("Ensaio sem USB ou serviços. Retorno em sucesso, erro de liberação e erro de leitura.");
        return 0;
    }
    public static int Main(string[] args)
    {
        if(args is ["--simular"])return Dry();
        if(args is not ["--conferir",var id,var who]||!Guid.TryParseExact(id,"N",out var token)||
            !uint.TryParse(who,out var pid)||!Environment.UserInteractive||!Program.Admin())return 65;
        try
        {
            using var client=Process.GetProcessById((int)pid);
            using var channel=ReaderChannel.Accept(token,pid,true);
            return Run(channel,client);
        }
        catch{return 7;}
    }
}
