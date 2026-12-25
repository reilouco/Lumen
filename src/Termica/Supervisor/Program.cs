using Lumen.Thermal;
using System.IO.Pipes;
using System.Security.Principal;
using System.Text;
using System.Text.Json;

sealed class Source
{
    public volatile Observation? latest;
    public volatile string? error;
    public volatile bool stop;
    public void Read()
    {
        try
        {
            using var source=new Auxiliary();
            long i=0;
            int missing=0;
            while(!stop)
            {
                long t=Program.Now;
                float? value=source.Read();
                long end=Program.Now;
                if(!value.HasValue)
                {
                    if(++missing>=8||end-t>900)throw new IOException("CPU sem amostra nova");
                    Thread.Sleep(55);
                    continue;
                }
                if(!Plan.Valid(value))throw new InvalidDataException("A temperatura da CPU está indisponível. Confira o PawnIO.");
                missing=0;
                latest=new(source.Identity.Name,source.Label,t,end,value.Value,i++,source.Identity.VendorId,source.Trip);
                Thread.Sleep(285);
            }
        }
        catch (Exception e) { error=e.Message; }
    }
}

static class Program
{
    [System.Runtime.InteropServices.DllImport("kernel32.dll")]
    static extern ulong GetTickCount64();
    internal static long Now => checked((long)GetTickCount64());
    static int Main(string[] args)
    {
        if (args.Length==1 && args[0]=="--autoteste") return Tests.Run();
        if (args.Length==1 && args[0]=="--verificar")
        {
            try { new Services().Check(); Console.WriteLine("Configuração de serviços compatível."); return 0; }
            catch(Exception e) { Console.Error.WriteLine(e.Message); return 1; }
        }
        if (args.Length!=2 || args[0] is not ("--ensaio" or "--prova" or "--perfil" or "--curva" or "--livre" or "--sensor")
            || !Guid.TryParseExact(args[1],"N",out _)) return 2;
        string mode = args[0];
        ILease? lease = mode is "--ensaio" or "--prova" or "--perfil" or "--curva" ? new Services() : null;
        using var pipe = new NamedPipeClientStream(".", "SL_GUARD_"+args[1],PipeDirection.InOut,
                                                PipeOptions.Asynchronous,TokenImpersonationLevel.Anonymous);
        try { pipe.Connect(2000); } catch { return 3; }
        var src = new Source();
        var thread = new Thread(src.Read) { IsBackground=true };
        thread.Start();
        int result = 1;
        string? failure = null;
        bool restored = true;
        try { result=Session(mode,pipe,src,lease); }
        catch (Exception ex)
        {
            failure=ex.Message;
            try { Send(pipe,new { state="alerta", failure, ms=Now, last=src.latest?.start }); } catch { }
        }
        finally
        {
            restored=lease?.Restore() ?? true;
            src.stop=true;
            try { Send(pipe,new { state="fim", failure, restored }); } catch { }
            thread.Join(1100);
        }
        return restored ? result : 4;
    }

    static void Send(Stream pipe,object obj)
    {
        var data=Encoding.UTF8.GetBytes(JsonSerializer.Serialize(obj)+"\n");
        using var timeout=new CancellationTokenSource(650);
        pipe.WriteAsync(data.AsMemory(),timeout.Token).AsTask().GetAwaiter().GetResult();
    }

    internal static int Session(string mode,Stream pipe,Source src,ILease? lease)
    {
        var check = new Criteria(mode);
        var until=Now+16000;
        var cmd=new byte[1];
        long lastSent=-1, lastWrite=0;
        long preflightStart=-1;
        int samples=0;
        bool running=false;
        bool latched=false;
        long lastAck=0;
        Task<int>? pending=null;
        lease?.Check();
        while (true)
        {
            bool continuous=running && (mode=="--curva" || mode=="--livre");
            if(src.error is not null && !continuous) throw new InvalidOperationException(src.error);
            if(!running && Now>until) throw new TimeoutException("Sessão não autorizada a tempo.");
            var s=src.latest;
            if(s==null) { Thread.Sleep(25); continue; }
            if(continuous && (Now-lastAck>=2000 || Now<lastAck))
                throw new InvalidOperationException("Pulso do controle interrompido.");
            // A perda do sensor isolado mantém o rádio em proteção até a saída.
            // Sem o pulso do processo que confirma o envio, recupere os serviços.
            if (continuous && (src.error!=null || Now-s.start>1200 || s.end-s.start>900))
                latched=true;
            if(!latched) check.Inspect(Now,s);
            if(latched && Now-lastWrite>=285)
            {
                Send(pipe,new {state="emergencia"});
                lastWrite=Now;
            }
            else if(!latched && s.index!=lastSent)
            {
                if(!running && lastWrite!=0 && Now-lastWrite>1000)
                    throw new InvalidOperationException("Intervalo grande entre amostras de partida");
                if(preflightStart<0)preflightStart=Now;
                Send(pipe,new {state=running?"ativo":"pronto",sample=s});
                lastSent=s.index;
                lastWrite=Now;
                samples++;
            }
            pending ??= pipe.ReadAsync(cmd,0,1);
            if (!pending.Wait(40)) continue;
            if (pending.Result==0) throw new EndOfStreamException("Controle desconectado.");
            pending=null;
            if(cmd[0]==(byte)'D') return 0;
            if (!running && cmd[0]==(byte)'G')
            {
                if(mode!="--sensor" && (Now-preflightStart<4800 || samples<10))
                    throw new InvalidOperationException("Tempo de partida insuficiente");
                check.Inspect(Now,src.latest!);
                long motorStart=0;
                lease?.Begin(() => {
                    if(src.error!=null) throw new InvalidOperationException(src.error);
                    check.Inspect(Now,src.latest!);
                    if(Now-src.latest!.start>900 || src.latest!.celsius>=Math.Min(57,src.latest!.trip-2))
                        throw new InvalidOperationException("A CPU não está em repouso antes da troca de controle.");
                    motorStart=Now;
                });
                check.Start(mode=="--perfil" && motorStart>0?motorStart:Now);
                check.Renew(Now);
                lastAck=Now;
                check.Inspect(Now,src.latest!);
                running=true;
                lastSent=-1;
            }
            else if(running && cmd[0]==(byte)'K') { lastAck=Now; check.Renew(Now); }
            else throw new InvalidDataException("Sequência de controle inválida.");
        }
    }
}
