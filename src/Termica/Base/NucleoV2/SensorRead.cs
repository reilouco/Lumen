namespace Nucleo;

// Uma atualização do LibreHardwareMonitor pode terminar sem preencher mínimo e
// máximo. Somente nesse caso há outra tentativa. Nunca renovar a idade do valor anterior.
internal sealed class SensorRead(Func<long> clock, Func<float?> update, Func<int,bool> wait)
{
    internal int Retries,Recovered,Misses;
    internal Sample? Take()
    {
        long first=clock();
        for(int attempt=0;attempt<3;attempt++)
        {
            long start=clock();
            if(start<first || start-first>195)break;
            float? value=update();
            long end=clock();
            if(value.HasValue)
            {
                var sample=new Sample(value.Value,start,end);
                if(attempt>0&&sample.Fresh(end))Recovered++;
                // Zero, NaN, leitura demorada, alerta térmico ou relógio inválido
                // seguem imediatamente ao regulador, sem "filtrar" um dado ruim.
                return sample;
            }
            if(attempt>=2||end<first||end-first>=110||wait(attempt==0?27:69))break;
            Retries++;
        }
        Misses++;
        return null;
    }
}
