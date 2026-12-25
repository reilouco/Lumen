using System.IO.Pipes;
using System.Security.Principal;
using System.Security.Cryptography;
using Microsoft.Win32;
using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// Configuração local independente do canal de pixels. Só o usuário que
// instalou o Núcleo pode trocar a tabela. Não se aceitam caminhos, destinos,
// comandos imediatos de giro nem alterações de limites de segurança.
internal sealed class CurveChannel(Shared shared,string name,SecurityIdentifier owner,Action<FanCurve> persist)
{
    internal const string Name="SLStudio.Curva.v1",OwnerKey="EditorCurvaV11",Key="CurvaV11";
    internal const int Size=64;
    internal static byte[] Encode(FanCurve curve)
    {
        byte[] raw=new byte[FanCurve.Size+32];
        curve.Bytes.CopyTo(raw);
        SHA256.HashData(curve.Bytes,raw.AsSpan(FanCurve.Size));
        return raw;
    }
    internal static FanCurve Decode(ReadOnlySpan<byte> raw)
    {
        if(raw.Length!=FanCurve.Size+32||!raw[FanCurve.Size..].SequenceEqual(SHA256.HashData(raw[..FanCurve.Size])))
            throw new InvalidDataException("A curva salva está incompleta.");
        return FanCurve.Parse(raw[..FanCurve.Size]);
    }
    internal static CurveChannel? Open(Shared state)
    {
        if(!state.Relay||state.Mode!=0)return null;
        try
        {
            using var root=Registry.LocalMachine.OpenSubKey(Receipt.PathKey);
            if(root?.GetValue(OwnerKey) is not string user)return null;
            var channel=new CurveChannel(state,Name,new SecurityIdentifier(user),Save);
            try
            {
                if(root.GetValue(Key) is { } raw)state.Policy=Decode((byte[])raw);
            }
            catch{state.Policy=FanCurve.Default;state.CurveFallback=true;}
            return channel;
        }
        catch{state.CurveFallback=true;return null;}
    }
    static void Save(FanCurve curve)
    {
        using var root=Registry.LocalMachine.OpenSubKey(Receipt.PathKey,true)??throw new IOException();
        // Um único valor binário. O rádio nunca aguarda a gravação, nem lê disco.
        root.SetValue(Key,Encode(curve),RegistryValueKind.Binary);
        if(root.GetValue(Key) is not byte[] saved||!Decode(saved).Bytes.SequenceEqual(curve.Bytes))
            throw new IOException("O Windows não confirmou a gravação.");
    }
    internal byte Apply(ReadOnlySpan<byte> request)
    {
        if(request.Length!=Size||!request[..4].SequenceEqual("SLQ1"u8)||request[4]>1||
           request[5..8].ContainsAnyExcept((byte)0)||request[56..].ContainsAnyExcept((byte)0))return 1;
        if(!shared.Relay||shared.Mode is not (0 or 2)||shared.End||shared.Aborted)return 3;
        if(request[4]==0)return (byte)(request[8..].ContainsAnyExcept((byte)0)?1:0);
        if(shared.Mode==0&&(!shared.Verified||Interlocked.Read(ref shared.FirstCurve)==0))return 3;
        if(!request[8..32].SequenceEqual(shared.Policy.Bytes))return 2;
        FanCurve proposed;
        try{proposed=FanCurve.Parse(request[32..56]);}
        catch(InvalidDataException){return 1;}
        if(!shared.CurveFallback&&proposed.Bytes.SequenceEqual(shared.Policy.Bytes))return 0;
        try{persist(proposed);}
        catch{return 4;}
        shared.Policy=proposed;
        shared.CurveFallback=false;
        return 0;
    }
    internal void Reply(Span<byte> reply,byte code)
    {
        reply.Clear();
        "SLC1"u8.CopyTo(reply);
        reply[4]=code;
        reply[5]=(byte)(shared.CurveFallback?1:0);
        shared.Policy.Bytes.CopyTo(reply[8..32]);
        var s=shared.State;
        if(s.Policy!=null && s.At>0 && Time.Now-s.At is >=0 and <=1200)
        {
            s.Policy.Bytes.CopyTo(reply[32..56]);
            B.WriteUInt16LittleEndian(reply[56..],(ushort)s.Temp);
            reply[58]=(byte)s.Guard;reply[59]=(byte)s.Pct;
            reply[60]=(byte)s.Header;reply[61]=(byte)s.Pwm;
            reply[62]=(byte)s.Phase;reply[63]=s.Stage;
        }
    }
    internal async Task Run(CancellationToken cancel)
    {
        byte[] request=new byte[Size],reply=new byte[Size];
        using var pipe=Portal.Create(name,owner);
        while(!cancel.IsCancellationRequested)
        {
            try
            {
                await pipe.WaitForConnectionAsync(cancel);
                using var step=CancellationTokenSource.CreateLinkedTokenSource(cancel);
                step.CancelAfter(2000);
                await pipe.ReadExactlyAsync(request,step.Token);
                Reply(reply,Apply(request));
                await pipe.WriteAsync(reply,step.Token);
                // Aguardar a leitura do cliente antes de descartar o buffer.
                _=await pipe.ReadAsync(request.AsMemory(0,1),step.Token);
            }
            catch(Exception e) when(e is IOException or OperationCanceledException){}
            finally{try{pipe.Disconnect();}catch(InvalidOperationException){}catch(IOException){}}
            if(!cancel.IsCancellationRequested)await Task.Delay(35,cancel);
        }
    }
}
