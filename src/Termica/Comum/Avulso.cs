namespace Lumen.Thermal;

// O LCD avulso e o supervisor legado também evitam atualizar todas as cargas e relógios.
// O Núcleo residente mantém seu próprio controle de picos, cadência, retomada e prazos.
internal sealed class Auxiliary : IDisposable
{
    readonly ITemperature source;
    readonly IProbe direct;
    internal Host Identity=>source.Identity;
    internal string Label=>source.Label;
    internal int Trip=>source.Trip;
    int missed;
    internal Auxiliary(ITemperature? input=null)
    {
        source=input??new SensorSet();
        try
        {
            if(!Identity.Valid||!Plan.Allowed(Identity.VendorId,Label)||Trip is <55 or >80)
                throw new InvalidDataException("Identificação térmica incompatível.");
            direct=source.Dedicated();
            try
            {
                int pairs=0;
                for(int i=0;i<7&&pairs<3;i++)
                {
                    if(i!=0)Thread.Sleep(90);
                    long start=System.Diagnostics.Stopwatch.GetTimestamp();
                    var baseline=source.Read();
                    var focused=direct.Read();
                    var elapsed=System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
                    if(elapsed>250||baseline.HasValue&&!Plan.Valid(baseline)||focused.HasValue&&!Plan.Valid(focused))
                        throw new InvalidDataException("Amostra de temperatura inválida.");
                    pairs=baseline.HasValue&&focused.HasValue&&MathF.Abs(baseline.Value-focused.Value)<=2.5f?pairs+1:0;
                }
                if(pairs<3)throw new IOException("As leituras de CPU não coincidiram.");
            }
            catch{direct.Dispose();throw;}
        }
        catch{source.Dispose();throw;}
    }
    internal float? Read()
    {
        float? result=direct.Read();
        if(result.HasValue)
        {
            missed=0;
            return result;
        }
        if(++missed>=3)throw new IOException("O sensor dedicado da CPU deixou de responder.");
        // Uma leitura inválida ou um pico nunca é substituído. Somente ausência real.
        return source.Read();
    }
    public void Dispose()
    {
        try{direct.Dispose();}finally{source.Dispose();}
    }
}
