namespace Nucleo;

// O código descreve o último silêncio do RX. Entrega ao TX e giro confirmado
// são evidências diferentes. Só a recuperação normal pode fornecer a segunda.
internal enum ReturnLoss:byte { None, Withheld, WriteFault, ToTransmitter, MaxAfterReconnect }

internal static class ReturnProtection
{
    // Único caso sem outra leitura de RX: duas consultas sem nenhum byte.
    // Exclusivo do serviço que já controlava a SL. Os handles permanecem
    // abertos e exclusivos. Não reabrir portas, procurar canais, enviar o
    // pulso geral nem escrever se a resposta tiver sido inválida.
    internal static void LastRequest(IRadio radio,Shared s,Snapshot prior,long cycle,long lastRx,
                                     Action owner,Func<long> clock,CancellationToken cancel)
    {
        if(s.Mode!=0||s.FirstCurve<=0)return;
        s.Loss=ReturnLoss.Withheld;
        bool Window()
        {
            long t=clock();
            return !s.End&&!s.Aborted&&!cancel.IsCancellationRequested&&
                   Volatile.Read(ref s.Wake)==0&&s.State.Phase==Phase.SignalLost&&
                   t-cycle is >=0 and <=570 && t-lastRx is >=0 and <=1000;
        }
        if(!Window()||s.FirstCurve>lastRx||prior.At!=lastRx||
            prior.Phase!=Phase.Curve||prior.Pct<(s.Relay?40:60)||prior.Pct>=100||
            prior.Rpm<(s.Relay?600:750)||prior.Rpm>2250||
            (s.Relay&&prior.Header<1)||Math.Abs(prior.Pwm-(prior.Pct*255+50)/100)>14||
            cycle-lastRx is <0 or >600)return;
        // Cada Identify exige o mesmo par USB, o mesmo transmissor e o
        // controle exclusivo. O contador precisa avançar entre duas consultas
        // novas. Rejeitar um reinício, uma resposta antiga e uma espera longa.
        var reference=radio.Clock;
        long begin=clock();
        if(reference.Tick<2||reference.At<=0||reference.At>begin)return;
        owner();
        if(!Window())return;
        radio.Identify();
        var a=radio.Clock;
        if(!Window()||a.At<begin||a.At>clock()||a.Tick<2)return;
        long elapsed=a.At-reference.At;
        // A estimativa usa o mesmo relógio de 1600 Hz da iluminação.
        // Tolerância para o USB, a resolução do relógio e a deriva da placa.
        uint prediction=unchecked(reference.Tick+(uint)(elapsed*16/10));
        long error=Math.Abs((long)unchecked((int)(a.Tick-prediction)));
        if(error>160+Math.Min(180000L,elapsed/100))return;
        long second=clock();
        radio.Identify();
        var b=radio.Clock;
        long ms=b.At-a.At;
        uint ticks=unchecked(b.Tick-a.Tick);
        if(!Window()||b.At<second||b.At>clock()||b.Tick<2||ms is <1 or >220||
            ticks is 0 or >450||Math.Abs((long)ticks*10-ms*16)>800)return;
        owner();
        if(!Window()||clock()-b.At is <0 or >160)return;
        // Um único comando endereçado ao vínculo já validado e apenas para
        // o máximo. O retorno de Write não diz se o receptor o recebeu.
        s.Loss=ReturnLoss.WriteFault;
        radio.Power(100);
        s.Loss=ReturnLoss.ToTransmitter;
    }
}
