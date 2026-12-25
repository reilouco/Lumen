using Microsoft.Win32.SafeHandles;
using System.ComponentModel;
using System.Runtime.InteropServices;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// O L-Wireless V1 desta montagem envia uma página em sete pacotes. Agendar
// uma leitura ANTES de escrever 0x10 reduz a dependência do agendador entre
// pacotes. Um único pedido de leitura pode estar pendente. TX fica inalterado.
internal interface IPageInput
{
    bool Arm(int bytes,out int early);
    int Finish(byte[] buffer,bool cancel);
    void SendInquiry();
}
internal sealed class PageReader(IPageInput input)
{
    internal const int Length=7*64;
    internal int Early {get;private set;}
    internal int Read(byte[] destination,int bytes=Length)
    {
        if(bytes is not (Length or 64)||destination.Length<bytes)throw new ArgumentException("Área RX inválida.");
        Early=0;
        // Nenhuma resposta concluída antes da pergunta é atual.
        for(int i=0;i<3;i++)
        {
            if(!input.Arm(bytes,out int residual))
            {
                if(residual<0)return -1; // driver não aceita a solicitação, ainda sem escrita
                Early++;continue;
            }
            bool sent=false;
            try
            {
                input.SendInquiry();
                sent=true;
            }
            finally
            {
                // A escrita falhou. Encerrar a leitura sem permitir novo envio.
                if(!sent)input.Finish(destination,true);
            }
            int size=input.Finish(destination,false);
            if(size<0||size>bytes)throw new InvalidDataException("Comprimento da página inválido.");
            return size;
        }
        throw new IOException("Dados anteriores à solicitação de leitura.");
    }
}

// Buffer e OVERLAPPED próprios por handle. O retorno de Finish é a barreira
// de conclusão, inclusive depois de CancelIoEx. Reuso só após a conclusão.
internal sealed class UsbPage : IDisposable,IPageInput
{
    [DllImport("winusb.dll",SetLastError=true,EntryPoint="WinUsb_ReadPipe",ExactSpelling=true)]
    static extern bool Begin(IntPtr u,byte ep,IntPtr buffer,uint bytes,IntPtr size,IntPtr overlapped);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_GetOverlappedResult(
        IntPtr u,IntPtr overlapped,out uint size,bool wait);
    [DllImport("kernel32.dll",SetLastError=true,ExactSpelling=true)]
    static extern bool CancelIoEx(SafeFileHandle h,IntPtr overlapped);
    readonly IntPtr device;
    readonly SafeFileHandle raw;
    readonly ManualResetEvent signal=new(false);
    readonly Action send;
    readonly IntPtr[] state=new IntPtr[4];
    readonly byte[] page=new byte[PageReader.Length];
    GCHandle control,block;
    bool pending;
    internal readonly PageReader Reader;
    internal UsbPage(IntPtr handle,SafeFileHandle file,Action request)
    {
        if(IntPtr.Size!=8)throw new PlatformNotSupportedException("A leitura requer Windows x64.");
        device=handle;raw=file;send=request;
        Reader=new PageReader(this);
        try{
            control=GCHandle.Alloc(state,GCHandleType.Pinned);
            block=GCHandle.Alloc(page,GCHandleType.Pinned);
        }catch{Dispose();throw;}
    }
    public bool Arm(int bytes,out int early)
    {
        if(pending)throw new InvalidOperationException("Leitura anterior em aberto.");
        early=0;
        signal.Reset();
        state[0]=state[1]=state[2]=IntPtr.Zero;
        state[3]=signal.SafeWaitHandle.DangerousGetHandle();
        var op=control.AddrOfPinnedObject();
        if(Begin(device,129,block.AddrOfPinnedObject(),checked((uint)bytes),IntPtr.Zero,op))
        {
            if(!WinUsb_GetOverlappedResult(device,op,out uint n,true))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            early=checked((int)n);return false;
        }
        int error=Marshal.GetLastWin32Error();
        if(error is 1 or 50 or 87){early=-1;return false;}
        if(error!=997)throw new Win32Exception(error);
        pending=true;
        if(!signal.WaitOne(0))return true;
        early=Finish(page,false);return false;
    }
    public void SendInquiry()=>send();
    public int Finish(byte[] destination,bool cancel)
    {
        if(!pending)throw new InvalidOperationException("Nenhum pedido RX.");
        var op=control.AddrOfPinnedObject();
        bool late=!cancel&&!signal.WaitOne(128);
        if(cancel||late)CancelIoEx(raw,op);
        bool success=WinUsb_GetOverlappedResult(device,op,out uint n,true);
        int error=success?0:Marshal.GetLastWin32Error();
        pending=false;
        if(cancel||late||error is 121 or 1460 or 995)return 0;
        if(!success)throw new Win32Exception(error);
        if(n>PageReader.Length)throw new IOException("Resposta do rádio longa demais.");
        if(destination!=page)Buffer.BlockCopy(page,0,destination,0,(int)n);
        return (int)n;
    }
    public void Dispose()
    {
        if(pending)Finish(page,true);
        if(control.IsAllocated)control.Free();
        if(block.IsAllocated)block.Free();
        signal.Dispose();
    }
}

internal sealed class PageStats
{
    internal const int Size=20*4;
    internal const int Sent=0,Complete=1,TimedOut=2,Unsupported=3,Short=4,Stale=5,Split=6,
                       Longest=7,Hottest=8,Soft=9,Recheck=10,DuringHold=11,Lead=12,HighestRpm=13,
                       LowThreshold=14,MinRpm=15,HeatUps=16,BoardUps=17,ProtectionUps=18,Continued=19;
    readonly int[] values=new int[20];
    internal void Hit(int index,int add=1)=>values[index]+=add;
    internal void Peak(int index,int value)=>values[index]=Math.Max(values[index],value);
    internal void Motor(Snapshot view)
    {
        if(view.Phase is not (Phase.Curve or Phase.Hot))return;
        Peak(Hottest,view.Temp);
        if(view.Pct==40&&view.Pwm==102&&view.Rpm>0)
        {
            Hit(LowThreshold);
            Peak(HighestRpm,view.Rpm);
            if(values[MinRpm]==0||view.Rpm<values[MinRpm])values[MinRpm]=view.Rpm;
        }
    }
    internal void Write(Span<byte> dest)
    {
        for(int i=0;i<values.Length;i++)
            B.WriteInt32LittleEndian(dest[(i*4)..],Volatile.Read(ref values[i]));
    }
}
