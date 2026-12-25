using Microsoft.Win32.SafeHandles;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Diagnostics.CodeAnalysis;
using System.ServiceProcess;
using TimeoutException=System.TimeoutException;

namespace Nucleo;

internal interface IRadio:IDisposable
{
    Anchor Clock {get;}
    Feedback Read();
    // Só uma leitura já aceita pelo controle pode alimentar o tacômetro.
    void Accept(Feedback response,long now){}
    void Identify();
    void Power(int pct);
    void Forward(int raw)=>throw new InvalidOperationException("Repasse da placa desativado.");
    void Heartbeat();
    bool Paint(Scene scene);
}
internal static class Inventory
{
    static readonly Guid id=new("1d4b2365-4749-48ea-b38a-7c6fdddd7e26");
    [DllImport("cfgmgr32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern uint CM_Get_Device_Interface_List_SizeW(out uint n,in Guid g,IntPtr instance,uint flags);
    [DllImport("cfgmgr32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern uint CM_Get_Device_Interface_ListW(in Guid g,IntPtr instance,[Out] char[] list,uint n,uint flags);
    static string[] Paths()
    {
        if(CM_Get_Device_Interface_List_SizeW(out uint n,id,IntPtr.Zero,0)!=0 || n is <1 or >1048576)
            throw new IOException("Falha no inventário do L-Wireless.");
        char[] list=new char[n];
        if(CM_Get_Device_Interface_ListW(id,IntPtr.Zero,list,n,0)!=0)throw new IOException("O inventário USB mudou.");
        return new string(list).ToLowerInvariant().Split('\0',StringSplitOptions.RemoveEmptyEntries);
    }
    internal static bool HasPart(string p)=>
        p.StartsWith(@"\\?\usb#vid_0416&pid_8040",StringComparison.OrdinalIgnoreCase)||
        p.StartsWith(@"\\?\usb#vid_0416&pid_8041",StringComparison.OrdinalIgnoreCase);
    internal static void WithoutDongle()
    {
        if(Paths().Any(HasPart))throw new IOException("Desconecte o dongle somente após a validação do 4+2.");
    }
    internal static (string tx,string rx) Radio()
    {
        var paths=Paths();
        string One(int i)
        {
            var match=paths.Where(p=>p.StartsWith(@"\\?\usb#vid_0416&pid_804"+i+"#",StringComparison.Ordinal)
                   && p.EndsWith("#"+id.ToString("B"),StringComparison.Ordinal)).ToArray();
            if(match.Length!=1)throw new IOException("Conecte apenas o dongle SL V1.");
            return match[0];
        }
        return (One(0),One(1));
    }
    static readonly string[] Others={"L-Connect 3","L-Connect-Service","L-Connect-Service-Watcher","FanControl",
             "WirelessCanvasRGB","Lianli-Bridge","lianli-daemon","lianli_signalrgb_bridge","SLStudioBridge","LumaLi"};
    internal static void Stopped(bool absent=false)
    {
        foreach(var name in new[]{"LConnectServiceWatcher","LConnectService"})
        {
            using var svc=new ServiceController(name,".");
            try
            {
                if(svc.Status!=ServiceControllerStatus.Stopped || absent)
                    throw new IOException("O L-Connect ainda está instalado ou em execução.");
            }
            catch(InvalidOperationException ex) when(ex.InnerException is Win32Exception w && w.NativeErrorCode==1060){}
        }
    }
    internal static void Free(bool absent=false)
    {
        Stopped(absent);
        var apps=Process.GetProcesses();
        try
        {
            if(apps.Any(app=>Others.Contains(app.ProcessName,StringComparer.OrdinalIgnoreCase)))
                throw new IOException("Outro aplicativo de controle ainda está em execução.");
        }
        finally{foreach(var app in apps)app.Dispose();}
    }
}

internal sealed class UsbPort:IDisposable
{
    [StructLayout(LayoutKind.Sequential)] struct Pipe {internal int type;internal byte id;internal ushort size;internal byte interval;}
    [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true,ExactSpelling=true)]
    static extern SafeFileHandle CreateFileW(string file,uint access,uint share,IntPtr security,uint creation,uint flags,IntPtr template);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_Initialize(SafeFileHandle h,out IntPtr u);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_Free(IntPtr u);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_QueryInterfaceSettings(IntPtr u,byte alt,[Out] byte[] bytes);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_QueryPipe(IntPtr u,byte alt,byte i,out Pipe desc);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_GetDescriptor(IntPtr u,byte type,byte index,ushort lang,[Out] byte[] buf,uint size,out uint n);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_SetPipePolicy(IntPtr u,byte p,uint policy,uint n,in uint timeout);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_WritePipe(IntPtr u,byte p,byte[] buf,uint n,out uint sent,IntPtr asyncData);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_ReadPipe(IntPtr u,byte p,[Out] byte[] buf,uint n,out uint seen,IntPtr asyncData);
    [DllImport("winusb.dll",SetLastError=true)]static extern bool WinUsb_FlushPipe(IntPtr u,byte p);
    IntPtr usb;
    readonly SafeFileHandle raw;
    readonly byte[] incoming=new byte[64],request=new byte[64],response=new byte[512];
    readonly byte type;
    uint readTimeout;
    bool drained;
    UsbPage? page;
    readonly PageStats? metrics;
    bool useSplit,headerFirst;
    internal int Discarded {get;private set;}
    internal UsbPort(string path,byte index,byte channel,PageStats? stats=null)
    {
        if(index>1)throw new ArgumentOutOfRangeException(nameof(index));
        type=index;
        metrics=stats;
        request[0]=(byte)(17-index);request[1]=index==0?channel:(byte)1;
        raw=CreateFileW(path,0xc0000000,0,IntPtr.Zero,3,0x40000000,IntPtr.Zero);
        try
        {
            if(raw.IsInvalid||!WinUsb_Initialize(raw,out usb))throw new Win32Exception();
            byte[] d=new byte[18],i=new byte[9];
            if(!WinUsb_GetDescriptor(usb,1,0,0,d,18,out var count)||count!=18||d[0]!=18||d[1]!=1||
               d[8]!=22||d[9]!=4||d[10]!=64+index||d[11]!=128||!WinUsb_QueryInterfaceSettings(usb,0,i)||i[4]!=2)
                throw new InvalidDataException("Descritor incompatível com SL V1.");
            var endpoints=new HashSet<byte>();
            for(byte k=0;k<2;k++)
            {
                if(!WinUsb_QueryPipe(usb,0,k,out var p)||p.type is not (2 or 3)||p.size!=64)
                    throw new InvalidDataException("Canal USB inválido.");
                endpoints.Add(p.id);
            }
            if(!endpoints.SetEquals(new byte[]{1,129}))throw new InvalidDataException("Portas USB incompatíveis.");
            SetTimeout(1,100);SetTimeout(129,70);
            if(type==1)page=new UsbPage(usb,raw,()=>Write(request));
        }
        catch{Dispose();throw;}
    }
    void SetTimeout(byte pipe,uint ms)
    {
        if(pipe==129&&readTimeout==ms)return;
        if(!WinUsb_SetPipePolicy(usb,pipe,3,4,ms))throw new Win32Exception();
        if(pipe==129)readTimeout=ms;
    }
    public void Dispose()
    {
        page?.Dispose();page=null;
        if(usb!=IntPtr.Zero)WinUsb_Free(usb);
        usb=IntPtr.Zero;raw.Dispose();
    }
    internal void Write(byte[] data)
    {
        if(data.Length!=64||usb==IntPtr.Zero||type!=0&&data!=request)
            throw new InvalidDataException("Escrita inválida.");
        if(!WinUsb_WritePipe(usb,1,data,64,out uint n,IntPtr.Zero))throw new Win32Exception();
        if(n!=64)throw new IOException("Transferência incompleta.");
    }
    int Read(uint ms)
    {
        SetTimeout(129,ms);
        if(WinUsb_ReadPipe(usb,129,incoming,64,out uint n,IntPtr.Zero))return checked((int)n);
        int e=Marshal.GetLastWin32Error();
        if(e is 121 or 1460)return 0;
        throw new Win32Exception(e);
    }
    internal ReadOnlySpan<byte> Query(out long sample,int tach=0)
    {
        if(type==1)Motherboard.Tach(request,tach);
        else if(tach!=0)throw new InvalidDataException("Destino do tacômetro inválido.");
        // O RX publica uma página de até sete blocos de 64 bytes.
        // Evitar iniciar e cancelar uma transferência de 5 ms antes de cada
        // página. Só dispensar a sondagem quando a página anterior terminou.
        // A limpeza do cache não esvazia a fila física no próprio dongle.
        Discarded=0;
        if(type==0||!drained||!WinUsb_FlushPipe(usb,129))
        {
            for(int i=0;Read(5)>0;i++)
            {
                Discarded++;
                if(i>=9)throw new IOException("Fila do dongle ocupada.");
            }
        }
        drained=false;
        long start=Time.Now;
        if(page!=null&&!useSplit)
        {
            SetTimeout(129,90);
            // Após um prazo esgotado, preparar primeiro o cabeçalho da
            // consulta seguinte. Nunca aproveitar bytes do pedido cancelado.
            bool lead=headerFirst;
            headerFirst=false;
            int length=page.Reader.Read(response,lead?64:PageReader.Length);
            metrics?.Hit(PageStats.Stale,page.Reader.Early);
            if(length<0)
            {
                useSplit=true;
                metrics?.Hit(PageStats.Unsupported);
            }
            else
            {
                metrics?.Hit(PageStats.Sent);
                if(lead)metrics?.Hit(PageStats.Lead);
                long end=Time.Now;
                metrics?.Peak(PageStats.Longest,(int)Math.Clamp(end-start,0,int.MaxValue));
                sample=(start+end)/2;
                if(length==0)
                {
                    metrics?.Hit(PageStats.TimedOut);
                    headerFirst=true;
                    // O dado parcial de uma operação cancelada nunca é usado.
                    // Conservar o caminho de recuperação de dois silêncios.
                    throw new TimeoutException("Página USB sem retorno.");
                }
                if(length==PageReader.Length)
                {
                    drained=true;
                    metrics?.Hit(PageStats.Complete);
                    return response.AsSpan(0,length);
                }
                // Um prefixo de 64 bytes pede o resto da mesma consulta.
                // Só mudar para a forma antiga se o driver não agregar blocos.
                if(!lead)metrics?.Hit(PageStats.Short);
                if(length%64!=0)throw new RxFragment(RxReason.Partial,length);
                if(!lead)useSplit=true;
                return Tail(length,start);
            }
        }
        if(type==1)metrics?.Hit(PageStats.Split);
        Write(request);
        int used=Read(100);
        sample=(start+Time.Now)/2;
        if(used==0)throw new TimeoutException("O rádio não respondeu.");
        incoming.AsSpan(0,used).CopyTo(response);
        return Tail(used,start);
    }
    ReadOnlySpan<byte> Tail(int used,long start)
    {
        for(int i=0;i<9;i++)
        {
            // Uma folga entre blocos não é o fim da página. Colher os
            // blocos no mesmo buffer com limite para a transação inteira.
            long elapsed=Time.Now-start;
            int gap=type==1&&used<448?30:12;
            int n=Read((uint)Math.Clamp(128-elapsed,1,gap));
            if(n==0){drained=type==1&&used==448;break;}
            if(used+n>(type==0?64:512))throw new InvalidDataException("Resposta do rádio longa demais.");
            incoming.AsSpan(0,n).CopyTo(response.AsSpan(used));
            used+=n;
        }
        return response.AsSpan(0,used);
    }
}

internal static class Time
{
    [DllImport("kernel32.dll",ExactSpelling=true)] static extern ulong GetTickCount64();
    internal static long Now=>(long)GetTickCount64();
}

// Espera de alta resolução restrita às transferências de cor. Nenhum spin
// ou alteração da resolução global do relógio do Windows.
internal sealed class Interval:IDisposable
{
    [DllImport("kernel32.dll",SetLastError=true,ExactSpelling=true)]
    static extern SafeWaitHandle CreateWaitableTimerExW(IntPtr s,IntPtr name,uint flags,uint access);
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool SetWaitableTimer(SafeWaitHandle timer,in long due,int period,IntPtr cb,IntPtr state,bool resume);
    readonly EventWaitHandle gate=new(false,EventResetMode.AutoReset);
    internal Interval()
    {
        var h=CreateWaitableTimerExW(IntPtr.Zero,IntPtr.Zero,2,0x100002);
        if(h.IsInvalid){h.Dispose();gate.Dispose();throw new Win32Exception();}
        gate.SafeWaitHandle=h;
    }
    internal void Wait(int ms)
    {
        long due=-10000L*ms;
        if(!SetWaitableTimer(gate.SafeWaitHandle,due,0,IntPtr.Zero,IntPtr.Zero,false)||!gate.WaitOne(ms+32))
            throw new TimeoutException("Intervalo do lote de cor.");
    }
    public void Dispose()=>gate.Dispose();
}

internal interface IColorClock
{
    bool Due {get;}
    void Refresh();
}
internal sealed class Radio:IRadio,IColorClock
{
    readonly Protocol proto;
    readonly (string tx,string rx) paths;
    readonly UsbPort tx,rx;
    Interval? timer;
    int batch;
    readonly byte[][] heartbeat;
    readonly byte[][][] pwm;
    bool identified;
    public Anchor Clock {get;private set;}
    readonly bool relay;
    int speed;
    uint tick;
    long measured;
    readonly RxLog? diagnostic;
    internal Radio(Protocol p,bool viaHeader=false,RxLog? trace=null)
    {
        proto=p;
        relay=viaHeader;
        diagnostic=trace;
        heartbeat=proto.Clock();
        pwm=Enumerable.Range(60,41).Select(proto.Power).ToArray();
        Inventory.Free();
        paths=Inventory.Radio();
        rx=new(paths.rx,1,proto.Channel,trace?.Pages);
        try{tx=new(paths.tx,0,proto.Channel);}
        catch{rx.Dispose();throw;}
    }
    public Feedback Read()
    {
        int prior=relay&&identified&&Time.Now-measured is >=0 and <1200?speed:0;
        var packet=rx.Query(out _,prior);
        try{
            var value=proto.ReadCandidate(packet);
            // Uma prova extra da identidade apenas na migração supervisionada,
            // antes de qualquer saída. Usa as portas que o piloto já abriu.
            if(!identified && proto.Audit is {} audit && audit.FirstRead())
            {
                try{audit.Transmitter(tx.Query(out _));}
                catch(Exception e) when(e is IOException or TimeoutException or Win32Exception or InvalidDataException)
                {
                    // A identificação obrigatória do motor continua independente.
                    audit.Transmitter(ReadOnlySpan<byte>.Empty);
                }
            }
            diagnostic?.Transport.Page(packet.Length,rx.Discarded,value.Header<0,packet[1]);
            return value;
        }
        catch(Exception e) when(e is RxFragment or InvalidDataException)
        {
            diagnostic?.Transport.Reject(packet.Length,rx.Discarded);
            diagnostic?.RejectedPacket(packet);
            throw;
        }
    }
    public void Accept(Feedback response,long now)
    {
        if(!relay||response.Tick==tick)return;
        measured=now;
        speed=response.Rpm is >=1 and <=2400?response.Rpm:0;
        tick=response.Tick;
    }
    public void Identify()
    {
        identified=false;
        Inventory.Free();
        if(paths!=Inventory.Radio())throw new IOException("Interface USB alterada.");
        uint count=proto.Master(tx.Query(out long at));
        Clock=new(count,at);
        identified=true;
    }
    void Send(byte[][] parts)
    {
        if(!identified)throw new InvalidDataException("Identificação pendente.");
        foreach(var p in parts)tx.Write(p);
    }
    public void Power(int pct)
    {
        if(pct is <60 or >100)throw new ArgumentOutOfRangeException(nameof(pct));
        Send(pwm[pct-60]);
    }
    public void Forward(int raw)
    {
        if(!relay)throw new InvalidOperationException("Repasse da placa desativado.");
        Send(proto.Forward(raw));
    }
    public void Heartbeat()=>Send(heartbeat);
    public bool Due=>batch>=480;
    public void Refresh()
    {
        if(!identified||!Due)throw new InvalidOperationException("Recalibração inesperada.");
        uint counter=proto.Master(tx.Query(out long at));
        Clock=new(counter,at);
        batch=0;
    }
    public bool Paint(Scene scene)
    {
        if(!identified || scene.Reports.Length is not (20 or 36))throw new InvalidDataException("Lote inesperado.");
        timer??=new();
        long t=Stopwatch.GetTimestamp();
        // Nenhuma consulta adicional entre montar o lote e concluir as escritas.
        for(int i=0;i<scene.Reports.Length;i++)
        {
            if(Stopwatch.GetElapsedTime(t).TotalMilliseconds>=158)return false;
            tx.Write(scene.Reports[i]);
            if(i+1<scene.Reports.Length)timer.Wait(i is 3 or 7 or 11?21:1);
        }
        if(scene.Count>1)batch++;
        return true;
    }
    public void Dispose()
    {
        identified=false;
        tx.Dispose();rx.Dispose();timer?.Dispose();
    }
}
