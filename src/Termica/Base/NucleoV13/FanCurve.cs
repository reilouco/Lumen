namespace Nucleo;

// Objeto imutável. Só a configuração aceita pelo serviço entra no controle.
// Cada ponto é um par de inteiros (temperatura em °C, percentual mínimo).
internal sealed class FanCurve
{
    internal const int Size=24,MaxNodes=10,MinC=25;
    internal static readonly FanCurve Default=Parse(new byte[Size]{
        7,45,40,55,45,60,50,65,60,70,70,75,85,80,100,0,0,0,0,0,0,0,0,0});
    readonly byte[] data;
    FanCurve(byte[] bytes)=>data=bytes;
    internal ReadOnlySpan<byte> Bytes=>data;
    internal static int LowerLimit(int c)=>Math.Max(40,100-4*(Progressive.Emergency-c));
    internal static FanCurve Parse(ReadOnlySpan<byte> src)
    {
        if(src.Length!=Size||src[0] is <2 or >MaxNodes||
           src[2*src[0]-1]!=Progressive.Emergency||src[2*src[0]]!=100||
           src[(1+2*src[0])..].ContainsAnyExcept((byte)0))
            throw new InvalidDataException("Curva incompleta ou sem o ponto de 80 °C.");
        int last=MinC-1,previous=40;
        for(int i=1;i<=2*src[0];i+=2)
        {
            int c=src[i],pct=src[i+1];
            if(c<=last||c>Progressive.Emergency||pct<previous||pct>100||pct<LowerLimit(c))
                throw new InvalidDataException("Pontos fora dos limites térmicos da SL.");
            last=c;previous=pct;
        }
        return new(src.ToArray());
    }
    internal int At(float c)
    {
        if(!float.IsFinite(c)||c<5||c>=Progressive.Emergency)return 100;
        if(c<=data[1])return data[2];
        for(int i=3;i<=2*data[0];i+=2)
        {
            if(c>data[i])continue;
            int x=data[i-2],a=data[i-1],b=data[i+1];
            double pct=a+((double)c-x)*(b-a)/(data[i]-x);
            // Um ponto explícito de 100% pode antecipar o máximo.
            return c==data[i]?b:Math.Min(a==100?100:99,(int)Math.Floor(pct+.5));
        }
        return 100;
    }
}
