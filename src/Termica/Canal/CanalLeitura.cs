// O leitor elevado cria uma única instância. A conta que abriu o Lumen é
// autorizada explicitamente, mesmo com as duas metades do token UAC.
// Nenhuma conta de rede, sessão diferente ou outro PID pode pedir leituras.
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Principal;
using Microsoft.Win32.SafeHandles;

namespace Lumen.Thermal;

internal static class ReaderChannel
{
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool GetNamedPipeClientProcessId(SafePipeHandle file,out uint pid);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool GetNamedPipeClientSessionId(SafePipeHandle file,out uint session);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool ProcessIdToSessionId(uint pid,out uint session);

    internal static NamedPipeServerStream Accept(Guid id, uint client, bool diagnostic)
    {
        if(id==Guid.Empty || client==0 || client==Environment.ProcessId ||
           !ProcessIdToSessionId((uint)Environment.ProcessId,out var ownSession) || ownSession==0 ||
           !ProcessIdToSessionId(client,out var expectedSession) || ownSession!=expectedSession)
            throw new UnauthorizedAccessException("Origem indisponível nesta sessão do Windows.");

        using var identity=WindowsIdentity.GetCurrent();
        var user=identity.User??throw new UnauthorizedAccessException();
        var acl=new PipeSecurity();
        acl.SetAccessRuleProtection(true,false);
        foreach(var deny in new[]{WellKnownSidType.NetworkSid,WellKnownSidType.AnonymousSid})
            acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(deny,null),
                PipeAccessRights.FullControl,AccessControlType.Deny));
        acl.AddAccessRule(new PipeAccessRule(user,PipeAccessRights.FullControl,AccessControlType.Allow));
        string name=(diagnostic?"Lumen_CPU_":"SL_RYZEN_")+id.ToString("N");
        var channel=NamedPipeServerStreamAcl.Create(name, PipeDirection.InOut,1,PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous|PipeOptions.FirstPipeInstance,4096,4096,acl);
        try
        {
            using var timeout=new CancellationTokenSource(4200);
            channel.WaitForConnectionAsync(timeout.Token).GetAwaiter().GetResult();
            if(!GetNamedPipeClientProcessId(channel.SafePipeHandle,out var actual) || actual!=client ||
               !GetNamedPipeClientSessionId(channel.SafePipeHandle,out var session) || session!=ownSession)
                throw new UnauthorizedAccessException("O processo não é o cliente que iniciou a leitura.");
            return channel;
        }
        catch
        {
            channel.Dispose();
            throw;
        }
    }
}
