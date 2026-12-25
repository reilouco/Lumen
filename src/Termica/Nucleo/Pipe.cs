// O contrato entre sessões aceita apenas pixels já calibrados. Não há
// parâmetros de velocidade, sensor, caminho, endereço USB ou comandos do SCM.
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

internal sealed class Portal(Shared shared,string name,uint allowedPid=0)
{
    internal const int RequestSize=16+Protocol.Size*Protocol.Frames,ReplySize=64+Protocol.Size;
    internal const string Name="SLStudio.Nucleo.v1";
    long sequence;
    [DllImport("kernel32.dll",SetLastError=true)]
    static extern bool GetNamedPipeClientProcessId(SafePipeHandle file,out uint pid);

    internal static NamedPipeServerStream Create(string name,SecurityIdentifier? editor=null)
    {
        var acl=new PipeSecurity();
        acl.SetAccessRuleProtection(true,false);
        void Add(WellKnownSidType sid,PipeAccessRights rights,AccessControlType rule=AccessControlType.Allow)
            =>acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(sid,null),rights,rule));
        Add(WellKnownSidType.NetworkSid,PipeAccessRights.FullControl,AccessControlType.Deny);
        Add(WellKnownSidType.AnonymousSid,PipeAccessRights.FullControl,AccessControlType.Deny);
        Add(WellKnownSidType.LocalSystemSid,PipeAccessRights.FullControl);
        using var identity=WindowsIdentity.GetCurrent();
        var user=identity.User!;
        acl.AddAccessRule(new PipeAccessRule(user,PipeAccessRights.FullControl,AccessControlType.Allow));
        const PipeAccessRights data=PipeAccessRights.ReadData|PipeAccessRights.WriteData|PipeAccessRights.Synchronize;
        if(editor==null)Add(WellKnownSidType.InteractiveSid,data);
        else acl.AddAccessRule(new PipeAccessRule(editor,data,AccessControlType.Allow));
        return NamedPipeServerStreamAcl.Create(name,PipeDirection.InOut,1,PipeTransmissionMode.Byte,
            PipeOptions.Asynchronous|PipeOptions.FirstPipeInstance,RequestSize,ReplySize+LightMetrics.Size+FeedbackLog.Size+RxLog.Size+RxDetail.Size+PageStats.Size+Pulse.Size+4+CurveInfo+WatchInfo,acl);
    }

    internal bool Accept(ReadOnlySpan<byte> src,long now)
    {
        if(src.Length!=RequestSize || !src[..4].SequenceEqual("SLI1"u8)||src[4] is not (0 or 1 or Protocol.Frames)||
           src[5]>1 || src[6]>1 || src[7] is not (0 or 2 or 3 or 4 or 5 or 6 or 7 or 8 or 9 or 10 or 11 or 12 or 14) || src[5]==1&&src[4]!=0 ||
           src[6]==1&&(src[4]!=0||src[5]!=0||shared.Mode is not (0 or 2)))
            throw new InvalidDataException("Pedido inválido.");
        int end=16+src[4]*Protocol.Size;
        if(src[16..end].ContainsAnyExceptInRange((byte)0,(byte)Protocol.Max)||src[end..].ContainsAnyExcept((byte)0))
            throw new InvalidDataException("Pixels fora do contrato.");
        int lcd=B.ReadInt32LittleEndian(src[8..]),replies=B.ReadInt32LittleEndian(src[12..]);
        if(lcd<0||replies<0)throw new InvalidDataException("Contadores inválidos.");
        shared.LcdFrames=lcd;
        shared.LcdResponses=replies;
        if(src[5]==1)
        {
            shared.Latest=null;
            return false;
        }
        Interlocked.Exchange(ref shared.LastClient,now);
        shared.EverConnected=true;
        shared.Client=true;
        if(src[6]==1&&shared.State.Paused)
        {
            shared.Latest=null;
            Interlocked.Exchange(ref shared.ResumeLight,1);
        }
        if(src[4]!=0)shared.Latest=new(now,src[16..end].ToArray(),++sequence);
        return true;
    }

    internal static void Reply(Span<byte> dst,Snapshot s,byte mode,int result)
    {
        dst.Clear();
        "SLR1"u8.CopyTo(dst);
        dst[4]=(byte)s.Phase;
        dst[5]=(byte)((s.Full?1:0)|(s.Paused?2:0)|(s.Preview==null?0:4)|(s.Still?8:0)|(s.Retained?16:0));
        dst[6]=mode;
        dst[7]=(byte)result;
        B.WriteInt64LittleEndian(dst[8..],s.At);
        B.WriteInt32LittleEndian(dst[16..],s.Temp);
        B.WriteInt32LittleEndian(dst[20..],s.Rpm);
        B.WriteInt32LittleEndian(dst[24..],s.Pwm);
        B.WriteInt32LittleEndian(dst[28..],s.Pct);
        B.WriteInt32LittleEndian(dst[32..],s.Scenes);
        B.WriteInt32LittleEndian(dst[36..],s.Frames);
        B.WriteInt32LittleEndian(dst[40..],s.Delay);
        B.WriteInt32LittleEndian(dst[44..],s.Updates);
        if(s.Distinct is <0 or >40||s.Header is <0 or >255)throw new InvalidDataException("Estado da SL inválido.");
        dst[48]=(byte)s.Distinct;
        dst[49]=(byte)s.Header;
        if(s.Preview!=null)s.Preview.AsSpan().CopyTo(dst[64..]);
    }

    internal static void Record(Span<byte> dst,Shared state)
    {
        // Os 12 bytes reservados transportam apenas marcos desta execução.
        // Nada é gravado em disco ou lido novamente do receptor.
        if(state.Relay)dst[5]|=32;
        long at=Interlocked.Read(ref state.FirstCurve);
        B.WriteInt64LittleEndian(dst[52..],at);
        dst[60]=(byte)(at!=0&&state.BeforeStudio?1:0);
        dst[61]=(byte)state.Waking;
        dst[62]=(byte)state.Loss;
        dst[63]=(byte)state.Cause;
    }
    internal static void Delivery(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        // Contrato sob demanda. Os valores de envio não substituem o contador de ecos.
        dst[3]=(byte)'2';
        dst[50]=unchecked((byte)snapshot.Submitted);
        byte reason=state.LastGap;
        dst[51]=(byte)(((reason<12?reason:3)<<4)|((state.Reader?.RecoveredReads??0)&15));
    }
    internal static void Delivery3(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery(dst,snapshot,state);
        dst[3]=(byte)'3';
        if(state.Reader?.Focused==true)dst[5]|=64;
        if(snapshot.Phase==Phase.Warming && state.Mode==1 && state.Reader is Sensor sensor)
        {
            // Nesta fase não há rádio aberto. Dois bytes exclusivos do piloto
            // transportam o número de comparações e a diferença em centésimos.
            dst[48]=(byte)Math.Clamp(sensor.Paired,0,3);
            dst[49]=(byte)Math.Clamp(sensor.PairError,0,250);
        }
        dst[51]=(byte)((state.LastGap<<4)|((state.Reader?.RecoveredReads??0)&15));
    }
    internal static void Delivery4(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery3(dst,snapshot,state);
        dst[3]=(byte)'4';
        snapshot.Light.Write(dst[ReplySize..]);
    }
    internal static void Delivery5(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery4(dst,snapshot,state);
        dst[3]=(byte)'5';
        snapshot.RadioStats.Write(dst[(ReplySize+LightMetrics.Size)..]);
    }
    internal static void Delivery6(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery5(dst,snapshot,state);
        dst[3]=(byte)'6';
        state.Receiver.Write(dst[(ReplySize+LightMetrics.Size+FeedbackLog.Size)..]);
    }
    // Extensão somente de leitura. O cliente nunca informa PWM ou limites.
    internal static void Delivery10(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery6(dst,snapshot,state);
        dst[3]=(byte)'A';
        dst[^4]=checked((byte)snapshot.Aim);
        dst[^3]=checked((byte)snapshot.Guard);
        dst[^2]=snapshot.CpuLow;
        dst[^1]=snapshot.CpuHigh;
    }
    internal const int CurveInfo=FanCurve.Size+4;
    internal static void Delivery11(Span<byte> dst,Snapshot snapshot,Shared state)
    {
        Delivery10(dst[..^CurveInfo],snapshot,state);
        dst[3]=(byte)'B';
        var ext=dst[^CurveInfo..];
        (snapshot.Policy??state.Policy).Bytes.CopyTo(ext);
        ext[24]=snapshot.Stage;
        ext[25]=snapshot.Remaining;
        ext[26]=(byte)(state.CurveFallback?1:0);
        ext[27]=0;
    }
    internal const int WatchInfo=64;
    // Informações apenas de saída. O painel não pode escolher a fonte ou elevar o limite.
    internal static void Delivery14(Span<byte> dst,Snapshot snapshot,Shared state,long now)
    {
        var sensor=state.Reader;
        var sample=sensor?.Latest;
        Delivery12(dst,snapshot,state,sample,now);
        dst[3]=(byte)'E';
        // Apenas no piloto privado. Confirmação passiva, sem endereços ou bytes do rádio.
        if(state.Mode==1 && state.Audit?.Confirmed==true)dst[5]|=128;
        int trip=sample?.Trip??sensor?.Trip??0;
        if(trip is >=55 and <=80)dst[^(WatchInfo+1)]=(byte)trip;
    }
    internal static void Delivery12(Span<byte> dst,Snapshot snapshot,Shared state,Sample? sample,long now)
    {
        Delivery11(dst[..^WatchInfo],snapshot,state);
        dst[3]=(byte)'C';
        var ext=dst[^WatchInfo..];
        ext.Clear();
        B.WriteInt64LittleEndian(ext,now);
        // Horário próprio. Uma leitura externa nunca atualiza a idade do rádio.
        if(sample!=null&&sample.Fresh(now))
        {
            B.WriteInt64LittleEndian(ext[8..],sample.At);
            B.WriteInt32LittleEndian(ext[16..],(int)Math.Round(sample.Celsius*100));
        }
        if(state.Reader is Sensor s)
        {
            B.WriteInt32LittleEndian(ext[20..],Volatile.Read(ref s.Qualifications));
            B.WriteInt32LittleEndian(ext[24..],Volatile.Read(ref s.Switches));
            B.WriteInt32LittleEndian(ext[28..],Volatile.Read(ref s.Backups));
            B.WriteInt32LittleEndian(ext[32..],Volatile.Read(ref s.Reopens));
            B.WriteInt32LittleEndian(ext[36..],Volatile.Read(ref s.Gaps));
        }
        var w=state.Return;
        B.WriteInt32LittleEndian(ext[40..],Volatile.Read(ref w.Trips));
        B.WriteInt32LittleEndian(ext[44..],Volatile.Read(ref w.Returns));
        B.WriteInt32LittleEndian(ext[48..],(int)w.Pending);
        B.WriteInt32LittleEndian(ext[52..],(int)w.LastCause);
        B.WriteInt32LittleEndian(ext[56..],w.StableMs);
        B.WriteInt32LittleEndian(ext[60..],w.NeedMs);
    }
    internal async Task Run(CancellationToken cancel)
    {
        byte[] source=new byte[RequestSize],legacy=new byte[ReplySize],motion=new byte[ReplySize+LightMetrics.Size];
        byte[] feedback=new byte[motion.Length+FeedbackLog.Size];
        byte[] diagnostic=new byte[feedback.Length+RxLog.Size];
        byte[] detail=new byte[diagnostic.Length+RxDetail.Size];
        byte[] pages=new byte[detail.Length+PageStats.Size];
        byte[] timing=new byte[pages.Length+Pulse.Size];
        byte[] thermal=new byte[timing.Length+4];
        byte[] editable=new byte[thermal.Length+CurveInfo],watch=new byte[editable.Length+WatchInfo];
        using var pipe=Create(name);
        while(!cancel.IsCancellationRequested)
        {
            bool clean=false;
            try
            {
                await pipe.WaitForConnectionAsync(cancel);
                if(allowedPid!=0&&(!GetNamedPipeClientProcessId(pipe.SafePipeHandle,out var pid)||pid!=allowedPid))
                    throw new InvalidDataException("Cliente fora da sessão.");
                while(!cancel.IsCancellationRequested)
                {
                    using var step=CancellationTokenSource.CreateLinkedTokenSource(cancel);
                    step.CancelAfter(2000);
                    await pipe.ReadExactlyAsync(source,step.Token);
                    clean=!Accept(source,Time.Now);
                    var snapshot=shared.State;
                    var reply=source[7] is 12 or 14?watch:source[7]==11?editable:source[7]==10?thermal:source[7]==9?timing:source[7]==8?pages:source[7]==7?detail:source[7]==6?diagnostic:source[7]==5?feedback:source[7]==4?motion:legacy;
                    Reply(reply,snapshot,shared.Mode,shared.Result);
                    Record(reply,shared);
                    if(source[7]==2)Delivery(reply,snapshot,shared);
                    else if(source[7]==3)Delivery3(reply,snapshot,shared);
                    else if(source[7]==4)Delivery4(reply,snapshot,shared);
                    else if(source[7]==5)Delivery5(reply,snapshot,shared);
                    else if(source[7]==6)Delivery6(reply,snapshot,shared);
                    else if(source[7]==7){Delivery6(reply,snapshot,shared);reply[3]=(byte)'7';}
                    else if(source[7]==8){Delivery6(reply,snapshot,shared);reply[3]=(byte)'8';}
                    else if(source[7]==9){Delivery6(reply,snapshot,shared);reply[3]=(byte)'9';}
                    else if(source[7]==10)Delivery10(reply,snapshot,shared);
                    else if(source[7]==11)Delivery11(reply,snapshot,shared);
                    else if(source[7]==12)Delivery12(reply,snapshot,shared,shared.Reader?.Latest,Time.Now);
                    else if(source[7]==14)Delivery14(reply,snapshot,shared,Time.Now);
                    await pipe.WriteAsync(reply,step.Token);
                    if(clean)break;
                    // Limita também um cliente defeituoso. O motor nunca espera pelo pipe.
                    await Task.Delay(14,cancel);
                }
            }
            catch(Exception e) when(e is IOException or OperationCanceledException or InvalidDataException){}
            finally
            {
                if(shared.Client&&!clean&&!cancel.IsCancellationRequested)shared.AppLost=true;
                shared.Client=false;
                shared.Latest=null;
                Interlocked.Exchange(ref shared.ResumeLight,0);
                try{pipe.Disconnect();}catch(InvalidOperationException){}catch(IOException){}
            }
            if(!clean&&!cancel.IsCancellationRequested)await Task.Delay(200,cancel);
        }
    }
}
