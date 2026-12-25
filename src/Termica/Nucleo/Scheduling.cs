namespace Nucleo;

// Restringir a preferência aos dois trabalhadores que dormem entre amostras.
// Sem elevar o processo, alterar afinidade, resolução global ou prioridade em tempo real.
internal static class Scheduling
{
    internal static void FavorCurrent()
    {
        try
        {
            var worker=Thread.CurrentThread;
            if(worker.Priority==ThreadPriority.Normal)worker.Priority=ThreadPriority.AboveNormal;
        }
        catch(SystemException){} // A indisponibilidade da preferência não interrompe a proteção.
    }
}
