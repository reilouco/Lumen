namespace Nucleo;

// As duas leituras medem o mesmo Tctl/Tdie. A leitura geral valida o caminho
// dedicado. Uma falha de comparação no boot não vale pelo resto da sessão.
internal sealed class Qualification
{
    int misses;
    long after;
    internal bool Due(long now)=>now>=after;
    internal void Passed(){misses=0;after=0;}
    internal void Later(long now)
    {
        if(misses<6)misses++;
        after=now+(misses switch {1=>1300,2=>3400,3=>7000,4=>15000,5=>30000,_=>60000});
    }
    internal static bool Valid(float? value)=>value is >=5 and <=115;
    // Só usar o maior dos dois quando houver referência válida. Não inventar
    // uma leitura válida a partir de uma sonda ainda em comparação.
    internal static Sample? Witness(float? standard,float? probe,long start,long end)
    {
        if(!Valid(standard))return standard.HasValue?new(standard.Value,start,end):null;
        float c=Valid(probe)?Math.Max(standard!.Value,probe!.Value):standard!.Value;
        return new(c,start,end);
    }
}

// Prova de continuidade produzida no leitor. O rádio pode consumir só parte
// das amostras. Nenhum timestamp é renovado ao reutilizar uma leitura.
internal sealed class Continuity
{
    Sample? prev;
    internal Sample Stamp(Sample item)
    {
        var p=prev;
        if(!item.Fresh(item.End)){prev=null;return item with{Since=0};}
        long first=p!=null&&item.At>=p.End&&p.Fresh(item.End)?p.Since:item.At;
        return prev=item with{Since=first};
    }
    internal static bool Missed(Sample sample,long last)=>last>=0 &&
        (sample.Since==0?sample.At-last>1200:sample.Since>last);
}
