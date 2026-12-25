// Canal local para o visor. Sem arquivos de configuração ou parâmetros de hardware.
using System.Text.Json;
using Lumen.Thermal;

sealed record Reading(long start,long end,float celsius,long index,string cpu,string vendor,string sensor,int trip);

static class Program
{
    const int PeriodMs = 1000;
    // Mesmo relógio do cliente do Studio, inclusive após suspensão do sistema.
    [System.Runtime.InteropServices.DllImport("kernel32.dll", ExactSpelling = true)]
    private static extern ulong GetTickCount64();
    static long Now => checked((long)GetTickCount64());

    static async Task<char> Command(Stream pipe, int ms)
    {
        byte[] value = new byte[1];
        using var limit = new CancellationTokenSource(ms);
        if (await pipe.ReadAsync(value.AsMemory(), limit.Token) != 1) return 'D';
        return (char)value[0];
    }

    static async Task Emit(Stream pipe, string state, Reading? sample)
    {
        var line = JsonSerializer.SerializeToUtf8Bytes(new { state, sample });
        Array.Resize(ref line, line.Length + 1);
        line[^1] = (byte)'\n';
        using var limit = new CancellationTokenSource(650);
        await pipe.WriteAsync(line.AsMemory(), limit.Token);
    }

    static Reading Read(Auxiliary source, long index)
    {
        var start = Now;
        var value = source.Read()??throw new InvalidDataException();
        var end = Now;
        if (!float.IsFinite(value) || value is < 5f or > 115f || end < start || end - start > 1000)
            throw new InvalidDataException();
        return new(start,end,value,index,source.Identity.Name,source.Identity.VendorId,source.Label,source.Trip);
    }

    static async Task<int> Session(Stream pipe)
    {
        // A janela confere o PID no outro extremo antes de autorizar a abertura.
        if (await Command(pipe, 2400) != 'R') return 3;
        using var source = new Auxiliary();
        Reading sample = Read(source, 0);
        await Emit(pipe, "pronto", sample);
        var command = await Command(pipe, 2000);
        if (command != 'G') return command == 'D' ? 0 : 4;
        while (true)
        {
            await Emit(pipe, "ativo", sample);
            // K solicita somente a próxima amostra. Sem solicitação, o leitor
            // dorme no sistema operacional e encerra ao expirar o prazo.
            command = await Command(pipe, 2400);
            if (command == 'D') return 0;
            if (command != 'K') return 4;
            long age = Now - sample.start;
            if (age < 0 || age > 2300) return 4;
            if (age < PeriodMs)
            {
                await Task.Delay((int)(PeriodMs - age) + 16);
                age = Now - sample.start;
                if (age < PeriodMs || age > 2300) return 4;
            }
            sample = Read(source, checked(sample.index + 1));
        }
    }

    public static async Task<int> Main(string[] args)
    {
        if (args.Length != 3 || args[0] != "--sensor" || !uint.TryParse(args[2],out uint client) ||
            !Guid.TryParseExact(args[1], "N", out var id) || args[1] != id.ToString("N"))
            return 2;
        System.IO.Pipes.NamedPipeServerStream channel;
        try { channel=ReaderChannel.Accept(id,client,false); }
        catch(Exception) { return 3; }
        using var pipe=channel;
        try
        {
            return await Session(pipe);
        }
        catch (Exception)
        {
            try { if (pipe.IsConnected) await Emit(pipe, "indisponivel", null); }
            catch (Exception) { }
            return 1;
        }
    }
}
