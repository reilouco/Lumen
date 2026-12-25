using System.Globalization;
using System.ServiceProcess;
using System.Text.Json;

namespace Nucleo;

// Somente depois da troca física. O arquivo reflete a validação manual na
// UEFI. Não permite escrever no dongle nem na placa. Sem vínculo com o LC.
internal static class BoardHandover
{
    internal static bool Valid(ReadOnlyMemory<byte> data)
    {
        if(data.Length is 0 or >4096)return false;
        try
        {
            using var json=JsonDocument.Parse(data,new JsonDocumentOptions{MaxDepth=4});
            var r=json.RootElement;
            if(r.ValueKind!=JsonValueKind.Object||r.EnumerateObject().Count()!=6||
               r.GetProperty("profile").GetString()!="4+2"||
               r.GetProperty("confirmed").ValueKind!=JsonValueKind.True||
               r.GetProperty("source").GetString()!="entrada manual do usuário"||
               !DateTime.TryParseExact(r.GetProperty("date").GetString(),"yyyy-MM-dd'T'HH:mm:ss.ffffff",
                                        CultureInfo.InvariantCulture,DateTimeStyles.None,out _)||
               !r.GetProperty("temperature").TryGetDouble(out double c)||!(c>=5&&c<65))return false;
            var rpm=r.GetProperty("rpm");
            if(rpm.GetArrayLength()!=4)return false;
            var sample=rpm.EnumerateArray().Select(x=>x.GetInt32()).ToArray();
            int low=Math.Min(sample[0],sample[2]);
            int peak=Math.Max(sample[0],sample[2]);
            return Math.Min(low,sample[3])>=1600 && Math.Max(peak,sample[3])<=2300 &&
                   Math.Max(peak,sample[3])-Math.Min(low,sample[3])<=200 &&
                   sample[1]>=1000&&sample[1]<=low-180&&sample[3]>sample[1];
        }
        catch(Exception ex) when(ex is JsonException or InvalidOperationException or
                                       FormatException or KeyNotFoundException){return false;}
    }
    internal static void Pause(IHandover service,Action check)
    {
        // Não desligar o serviço se a indicação do USB ou o registro tiver mudado.
        check();
        service.Release();
        check();
        service.Set(Program.Name,ServiceStartMode.Disabled);
    }
    internal static int Transfer(Shared state,string binding,string report)
    {
        Deployment.CheckOwned();
        Deployment.RequireVersion(binding);
        using var sample=File.OpenRead(report);
        Pilot.Require(sample.Length is >0 and <=4096,"Registro de instalação ausente.");
        var data=new byte[sample.Length];
        sample.ReadExactly(data);
        Pilot.Require(Valid(data),"Confira as quatro leituras registradas na UEFI.");
        using var self=new ServiceController(Program.Name,".");
        void Check()
        {
            Pilot.Require(state.Client&&Time.Now-Interlocked.Read(ref state.LastClient) is >=0 and <1500,
                          "O Studio não respondeu.");
            Inventory.Stopped();
            Inventory.WithoutDongle();
            self.Refresh();
            Pilot.Require(self.Status is ServiceControllerStatus.Stopped or ServiceControllerStatus.Running &&
                          self.DependentServices.Length==0,"O serviço do Núcleo mudou.");
        }
        Check();
        Thread.Sleep(500);
        Pause(new Deployment(),Check);
        self.Refresh();
        Pilot.Require(self.Status==ServiceControllerStatus.Stopped&&self.StartType==ServiceStartMode.Disabled,
                      "Pausa do Núcleo não confirmada.");
        return 10;
    }
}
