namespace Nucleo;
// Na partida, a leitura dedicada é comparada com a leitura geral. Nunca
// escolher o menor valor. As duas leituras precisam ser recentes e compatíveis.
internal sealed class Comparison
{
    internal int Pairs;
    internal float Difference;
    internal bool Add(float? standard,float? direct,long ms)
    {
        if(ms is <0 or >250 || standard is not (>=5 and <=115) ||
           direct is not (>=5 and <=115))return false;
        float delta=Math.Abs(standard.Value-direct.Value);
        if(delta>2.5f)return false;
        Difference=Math.Max(Difference,delta);
        Pairs++;
        return true;
    }
    internal bool Ready=>Pairs>=3;
}
