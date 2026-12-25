// Receiver-independent supervision. No USB control, files or commands supplied by the UI.
using System.ServiceProcess;
using Microsoft.Win32;
using Lumen.Thermal;

internal interface ILease
{
    void Check();
    void Begin(Action beforeMotor);
    bool Restore();
}

internal sealed class Services : ILease
{
    private readonly string[] names = ["LConnectServiceWatcher","LConnectService"];
    private readonly bool[] changed = new bool[2];

    public void Check()
    {
        foreach (var name in names)
        {
            using var svc = new ServiceController(name,".");
            var filename = name == names[0] ? "L-Connect-Service-Watcher.exe" : "L-Connect-Service.exe";
            var dll = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                                    "Lian-Li", "L-Connect 3", filename);
            var image = Registry.GetValue(@"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Services\"+name,
                                          "ImagePath",null) as string;
            if (!string.Equals(image?.Trim('"'),dll,StringComparison.OrdinalIgnoreCase) || !File.Exists(dll)
                || svc.Status != ServiceControllerStatus.Running || svc.DependentServices.Length != 0
                || !svc.CanStop || svc.StartType != ServiceStartMode.Automatic)
                throw new InvalidOperationException("Estado de serviço inesperado em "+name);
        }
    }

    public void Begin(Action beforeMotor)
    {
        Check();
        for (int i=0;i<2;i++)
        {
            using var svc = new ServiceController(names[i],".");
            if (svc.Status != ServiceControllerStatus.Running)
                throw new InvalidOperationException("O serviço mudou de estado");
            if (i==1) beforeMotor();
            changed[i]=true;
            svc.Stop(false);
            // O Watcher espera seu ciclo periódico. Durante essa espera o serviço
            // do motor permanece ativo e ainda não há acesso ao rádio.
            svc.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromSeconds(i==0?7:3));
        }
    }

    public bool Restore()
    {
        for (int attempt=0;attempt<3;attempt++)
        {
            for (int i=1;i>=0;i--)
            {
                if (!changed[i]) continue;
                try
                {
                    using var svc = new ServiceController(names[i],".");
                    if (svc.Status == ServiceControllerStatus.StopPending)
                        svc.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(6));
                    svc.Refresh();
                    if (svc.Status == ServiceControllerStatus.Stopped) svc.Start();
                    svc.WaitForStatus(ServiceControllerStatus.Running, TimeSpan.FromSeconds(6));
                    changed[i] = false;
                }
                catch { /* try the other service even when the first one fails */ }
            }
            if (!changed.Any(x=>x)) return true;
            Thread.Sleep(500);
        }
        return false;
    }
}

internal sealed record Observation(string cpu, string sensor, long start, long end, float celsius, long index,string vendor,int trip);

internal sealed class Criteria
{
    private readonly bool trial;
    private readonly long window;
    private readonly bool monitorOnly;
    private readonly Host expected;
    private (string label,int ceiling)? channel;
    private long opened = -1;
    private long lastMessage = -1;
    private long lastSample = -1;
    internal Criteria(string mode,Host? host=null)
    {
        expected=host??Host.Detect();
        trial = mode is "--ensaio" or "--prova" or "--perfil";
        window = mode switch {"--ensaio"=>12000, "--prova"=>20000, "--perfil"=>38000, _=>long.MaxValue};
        monitorOnly = mode=="--sensor";
    }
    public void Start(long now) => opened = lastMessage = now;
    public void Renew(long now) => lastMessage = now;
    public void Inspect(long now,Observation sample)
    {
        if (sample.start>sample.end || sample.end>now || now-sample.start>1600 ||
            sample.start<0 || sample.start<lastSample || sample.end-sample.start>900 ||
            !expected.Valid || sample.cpu!=expected.Name || sample.vendor!=expected.VendorId ||
            !Plan.Allowed(sample.vendor,sample.sensor) || sample.trip is <55 or >80 ||
            channel.HasValue && channel.Value!=(sample.sensor,sample.trip) ||
            !float.IsFinite(sample.celsius) || sample.celsius<5 || sample.celsius>115)
            throw new InvalidOperationException("Sinal inválido ou atrasado do sensor ("+(now-sample.start)+" ms)");
        channel??=(sample.sensor,sample.trip);
        lastSample = sample.start;
        if (monitorOnly) return;
        if (opened<0 && sample.celsius>=Math.Min(57,sample.trip-2))
            throw new InvalidOperationException($"Aguarde a CPU ficar abaixo de {Math.Min(57,sample.trip-2)} °C em repouso");
        if (opened>=0 && trial && sample.celsius>=Math.Min(65,sample.trip))
            throw new InvalidOperationException("Teste interrompido pela temperatura");
        if (opened>=0 && sample.celsius>=sample.trip)
            throw new InvalidOperationException("Limite de proteção da CPU atingido.");
        if (opened>=0 && ((now-opened)>=window || now-lastMessage>=2000 ||
                         now<opened || now<lastMessage))
            throw new InvalidOperationException("Prazo da sessão ou pulso do controle expirou");
    }
}
