// Só a tarefa de logon já existente do aplicativo original, nestas condições.
// Sem criar tarefas, alterar ações ou executar o aplicativo.
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Xml;
using System.Xml.Linq;

namespace Nucleo;

internal sealed record LogonJob(bool Enabled,string Stamp);
internal static class VendorLogon
{
    const string Name="L-Connect 3",Folder=@"\LianLi";
    internal static string Mark=>Path.Combine(Program.Home,"login.txt");
    internal static string Application=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
                                                      "Lian-Li",Name,Name+".exe");

    // Um registro reaproveitado pela loja ou alterado pelo usuário não
    // deve ganhar execução automática a partir de uma decisão antiga.
    internal static string Stamp(string xml)
    {
        using var buffer=new StringReader(xml);
        using var reader=XmlReader.Create(buffer,new XmlReaderSettings{
            DtdProcessing=DtdProcessing.Prohibit,XmlResolver=null,MaxCharactersInDocument=65536});
        var doc=XDocument.Load(reader);
        var root=doc.Root??throw new InvalidDataException("Abertura inválida.");
        XNamespace ns="http://schemas.microsoft.com/windows/2004/02/mit/task";
        var actions=root.Element(ns+"Actions");
        var exec=actions?.Elements().SingleOrDefault();
        var trigger=root.Element(ns+"Triggers")?.Elements().SingleOrDefault();
        var principal=root.Element(ns+"Principals")?.Elements().SingleOrDefault();
        var command=exec?.Element(ns+"Command")?.Value.Trim().Trim('"');
        Pilot.Require(root.Name==ns+"Task"&&exec?.Name==ns+"Exec"&&trigger?.Name==ns+"LogonTrigger"&&
            principal?.Name==ns+"Principal"&&
            string.Equals(command,Application,StringComparison.OrdinalIgnoreCase)&&
            exec!.Element(ns+"Arguments")?.Value.Trim()=="--background"&&
            string.IsNullOrWhiteSpace(exec.Element(ns+"WorkingDirectory")?.Value),
            "A tarefa de logon do L-Connect mudou. Confira a abertura automática.");
        string value=string.Join('\n',new[]{actions!,trigger!,principal!}.Select(x=>x.ToString(SaveOptions.DisableFormatting)));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value)));
    }
    static LogonJob? Access(bool? set=null,string? expected=null)
    {
        // Executado apenas sob demanda pelo instalador interativo ou em leitura
        // no diagnóstico. Não há consulta ao Agendador no serviço residente.
        dynamic? scheduler=null,folder=null,job=null;
        try
        {
            scheduler=Activator.CreateInstance(Type.GetTypeFromProgID("Schedule.Service",true)!)!;
            scheduler.Connect();
            try
            {
                folder=scheduler.GetFolder(Folder);
                job=folder.GetTask(Name);
            }
            catch(COMException e) when(e.HResult is unchecked((int)0x80070002) or unchecked((int)0x80070003))
            {
                if(set.HasValue)throw;
                return null;
            }
            Pilot.Require(string.Equals((string)job.Path,Folder+@"\"+Name,StringComparison.OrdinalIgnoreCase)
                &&File.Exists(Application),"Confira o L-Connect na pasta original.");
            string current=Stamp((string)job.Xml);
            if(set.HasValue)
            {
                Pilot.Require(current==expected,"A tarefa de logon mudou durante a troca.");
                if((bool)job.Enabled!=set.Value)
                {
                    Pilot.Require((int)job.State is 1 or 3,"A tarefa do L-Connect ainda está em execução.");
                    job.Enabled=set.Value;
                    Pilot.Require((bool)job.Enabled==set.Value,"O Windows não confirmou o ajuste de logon.");
                }
            }
            return new((bool)job.Enabled,current);
        }
        finally
        {
            foreach(object? com in new object?[]{job,folder,scheduler})
                if(com!=null&&Marshal.IsComObject(com))Marshal.ReleaseComObject(com);
        }
    }
    internal static LogonJob? Read()=>Access();
    internal static void Suspend(LogonJob? previous)
    {
        var current=Read();
        if(current!=previous)throw new IOException("O logon do L-Connect mudou durante a transferência.");
        if(current is not {Enabled:true})return;
        using(var file=new FileStream(Mark,FileMode.CreateNew,FileAccess.Write,FileShare.None))
        {
            file.Write(Encoding.ASCII.GetBytes(current.Stamp));
            file.Flush(true);
        }
        Access(false,current.Stamp);
    }
    internal static void Restore()
    {
        if(!File.Exists(Mark))return;
        var info=new FileInfo(Mark);
        if(info.Length!=64||info.Attributes.HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidDataException("Registro de logon inválido.");
        string stamp=File.ReadAllText(Mark,Encoding.ASCII);
        Access(true,stamp);
    }
}
