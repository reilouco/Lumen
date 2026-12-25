// Mede exclusivamente a aquisição da CPU. Não cria lease, rádio, controlador, prova ou serviço.
using System.Diagnostics;
using Lumen.Thermal;
using System.Text.Json;
namespace Nucleo;
internal static class DiagnosticoCpu
{
    internal static int Run(Guid? id=null, uint client=0, Func<ITemperature>? simulated=null)
    {
        using var pipe=id.HasValue?ReaderChannel.Accept(id.Value,client,true):null;
        if(pipe!=null)
        {
            using var timeout=new CancellationTokenSource(3000);
            byte[] request=new byte[1];
            if(pipe.ReadAsync(request.AsMemory(),timeout.Token).AsTask().GetAwaiter().GetResult()!=1||
               request[0]!=(byte)'R')return 2;
        }
        using var proc=Process.GetCurrentProcess();
        using var sensor=new Sensor(simulated);
        long open=Time.Now;
        while(!sensor.Focused&&Time.Now-open<7000&&Volatile.Read(ref sensor.Reopens)<2)Thread.Sleep(80);
        if(sensor.Focused)Thread.Sleep(1000);
        long start=Time.Now;
        int n=sensor.Readings, retry=sensor.FreshRetries,backup=sensor.Backups,attempts=sensor.Qualifications;
        int opens=sensor.Reopens;
        int reference=sensor.ReferenceCount,direct=sensor.DirectCount;
        double cpu=proc.TotalProcessorTime.TotalMilliseconds;
        bool clean=sensor.Focused&&sensor.Paired>=3;
        while(clean&&Time.Now-start<36000)
        {
            Thread.Sleep(500);
            var sample=sensor.Latest;
            clean=sensor.Focused&&sensor.Paired>=3&&sample!=null&&sample.Fresh(Time.Now)
                &&sensor.Qualifications==attempts&&sensor.Reopens==opens&&sensor.LongestGap<=900;
        }
        long elapsed=Time.Now-start;
        double used=Math.Max(0,proc.TotalProcessorTime.TotalMilliseconds-cpu);
        int reads=Math.Max(0,sensor.Readings-n);
        bool ok=clean&&elapsed>=35500&&reads>=102&&sensor.PairError<=250&&sensor.LongestGap<=900&&
            sensor.Latest is Sample last&&last.Fresh(Time.Now);
        var report=new{state=ok?"ok":!Program.Admin()?"permissao":sensor.Trip==0?"sem_sensor":"instavel",
            general=sensor.ReferenceCount-reference,direct=sensor.DirectCount-direct,cause=ok?0:sensor.LastFailure,
            vendor=sensor.Vendor,sensor=sensor.Label,trip=sensor.Trip,
            pairs=sensor.Paired,error=sensor.PairError,readings=reads,ms=elapsed,gap=sensor.LongestGap,
            retries=Math.Max(0,sensor.FreshRetries-retry),fallback=Math.Max(0,sensor.Backups-backup),
            cores=Environment.ProcessorCount,cpu_ms=Math.Round(used,3),
            cpu_pct=elapsed>0?Math.Round(100*used/(elapsed*Environment.ProcessorCount),5):0};
        var json=JsonSerializer.Serialize(report);
        if(pipe==null)Console.WriteLine(json);
        else
        {
            using var timeout=new CancellationTokenSource(1500);
            pipe.WriteAsync(System.Text.Encoding.UTF8.GetBytes(json+"\n").AsMemory(),timeout.Token).AsTask().GetAwaiter().GetResult();
        }
        return ok?0:1;
    }
}
