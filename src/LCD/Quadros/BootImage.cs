// Somente a foto da SL LCD Wireless 120. Usa o mesmo transporte do visor em execução.
using System;
using System.IO;
using System.Text;
using System.Threading;
using Microsoft.Win32;
using FanLCD.Native;

namespace FanLCD
{
    public sealed partial class LcdDevice
    {
        internal const int BootLimit = 100000;
        internal const byte WritePhoto = 0x28;
        int? _revision;
        internal static int? ParseRevision(byte[] reply) =>
            reply != null && reply.Length > 9 && reply[0] == 0x80 ? reply[8] : null;
        internal static bool Matches(DevicePathInfo info, string path, string serial, ushort pid, string model)
        {
            return info != null && pid == 0x0005 && !string.IsNullOrWhiteSpace(serial)
                && string.Equals(model, "SL-LCD Wireless-1.2", StringComparison.OrdinalIgnoreCase)
                && info.InstanceId.StartsWith(@"USB\VID_1CBE&PID_0005\", StringComparison.OrdinalIgnoreCase)
                && info.Path.StartsWith(@"\\?\usb#vid_1cbe&pid_0005#", StringComparison.OrdinalIgnoreCase)
                && string.Equals(info.Serial, serial, StringComparison.OrdinalIgnoreCase)
                && string.Equals(path, info.Path, StringComparison.OrdinalIgnoreCase);
        }
        internal bool CanSave(DevicePathInfo info)
        {
            string model = Registry.GetValue(@"HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Enum\" + info.InstanceId,
                                                "FriendlyName", "") as string;
            return Matches(info, _usb.Path, Serial, Pid, model);
        }
        // O destino nunca vem da interface nem do nome de arquivo do usuário.
        internal static byte[] PhotoArgs(int length, bool shortName)
        {
            if (length <= 0 || length > BootLimit) throw new InvalidDataException();
            byte[] name = Encoding.ASCII.GetBytes(shortName ? "boot.jpg" : "/usr/data/boot.jpg");
            byte[] fields = new byte[8 + name.Length];
            Be32(name.Length).CopyTo(fields, 0);
            Be32(length).CopyTo(fields, 4);
            name.CopyTo(fields, 8);
            return fields;
        }
        internal static byte[] PhotoPacket(byte[] jpeg, int? revision, Func<byte,byte[],byte[]> header)
        {
            if (jpeg == null || jpeg.Length < 4 || jpeg[0] != 255 || jpeg[1] != 216 ||
                jpeg[^2] != 255 || jpeg[^1] != 217) throw new InvalidDataException();
            var fields = PhotoArgs(jpeg.Length, revision == 2);
            var first = header(WritePhoto, fields);
            if (first.Length != 512) throw new InvalidDataException();
            var frame = new byte[FramePacket];
            first.CopyTo(frame, 0);
            jpeg.CopyTo(frame, 512);
            return frame;
        }
        internal string SaveStartup(DevicePathInfo info, byte[] jpeg)
        {
            if (!CanSave(info)) return "MODELO";
            // Se o painel não respondeu na abertura, repetir só a consulta de revisão.
            // A SL 1.2 original usa o nome completo. Apenas a revisão 2 usa o nome curto.
            _usb.Flush();
            if (_revision == null)
                _revision = ParseRevision(Exchange(HeaderWinUsb(0x80), "Revision", 120));
            var packet = PhotoPacket(jpeg, _revision, Header);
            _usb.Flush();
            // Uma única tentativa. Um retorno USB não constitui leitura da memória após o boot.
            return TransferOnce(packet, x => _usb.Write(x, 2000), b => _usb.Read(b, 1250));
        }
        internal static string TransferOnce(byte[] packet, Func<byte[],int> write, Func<byte[],int> read)
        {
            if (packet == null || packet.Length != FramePacket) throw new InvalidDataException();
            var reply = new byte[512];
            try {
                if (write(packet) != packet.Length) return "INCERTO";
                int n = read(reply);
                // Após escrever, dar tempo ao controlador antes de retomar o fluxo.
                if (n > 0) Thread.Sleep(350);
                return n >= 8 && reply[0] == WritePhoto ? "RESPOSTA" : "TRANSFERIDO";
            }
            catch (Exception) { return "INCERTO"; }
        }
    }
}
