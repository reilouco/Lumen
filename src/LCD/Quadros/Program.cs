using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.ServiceProcess;
using System.Diagnostics;
using System.Threading;
using FanLCD;
using FanLCD.Native;
using static System.StringComparison;

[assembly:DefaultDllImportSearchPaths(DllImportSearchPath.System32)]

namespace FanLCD.Util
{
    // Do not log USB identifiers, physical addresses, frames or serial numbers.
    internal static class Log
    {
        public static void Info(string _) { }
        public static string Hex(byte[] _, int start, int count) => "";
    }
}

namespace SLStudio
{
    internal static class Program
    {
        const int W=400;
        const int H=400;
        const ushort Vid=0x1cbe;
        const ushort Pid=0x0005;
        static readonly string[] Incompatible = {
            "L-Connect-Service", "L-Connect-Service-Watcher", "L-Connect 3",
            "FanLCD","LumaLi","WirelessCanvasRGB","LianLi-Bridge","lianli-daemon","SLStudioBridge"
        };

        static bool Exclusive()
        {
            foreach (var name in new[]{"LConnectService","LConnectServiceWatcher"})
            {
                try
                {
                    using var svc=new ServiceController(name);
                    if (svc.Status!=ServiceControllerStatus.Stopped) return false;
                }
                catch (InvalidOperationException e) when (e.InnerException is System.ComponentModel.Win32Exception w && w.NativeErrorCode==1060) { }
            }
            var apps=Process.GetProcesses();
            try{return !apps.Any(p=>Incompatible.Contains(p.ProcessName,StringComparer.OrdinalIgnoreCase));}
            finally{foreach(var p in apps)p.Dispose();}
        }

        static List<DevicePathInfo> Inventory() =>
            DeviceFinder.FindWinUsb(Vid,Pid).Where(d=>d.Path.StartsWith(@"\\?\usb#vid_1cbe&pid_0005#",OrdinalIgnoreCase)
                                    && d.InstanceId.StartsWith(@"USB\VID_1CBE&PID_0005\",OrdinalIgnoreCase)).ToList();

        static readonly Lazy<ImageCodecInfo> EncoderJpeg=new(()=>
            ImageCodecInfo.GetImageEncoders().Single(c=>c.FormatID==ImageFormat.Jpeg.Guid));
        static byte[] Jpeg(Bitmap src,bool boot=false)
        {
            var codec=EncoderJpeg.Value;
            foreach(long quality in boot ? new long[]{95,92,88,84,80,74,68,60,54,46,38,28} : new long[]{94,88,80,70,56,40,28})
            {
                using var buf=new MemoryStream();
                using var p=new EncoderParameters(1);
                p.Param[0]=new EncoderParameter(Encoder.Quality,quality);
                src.Save(buf,codec,p);
                if(buf.Length>0 && buf.Length<=(boot ? LcdDevice.BootLimit : LcdDevice.MaxJpeg))return buf.ToArray();
            }
            throw new InvalidDataException();
        }
        static byte[] Transparent()
        {
            using var png=new Bitmap(W,H,PixelFormat.Format32bppArgb);
            using var b=new MemoryStream();
            png.Save(b,ImageFormat.Png);
            return b.ToArray();
        }
        internal static int Main(string[] args)
        {
            if(args.Length!=1)return 2;
            if(args[0]=="--inventario")
            {
                try{Console.WriteLine($"SL {Inventory().Count} LIVRE {(Exclusive()?1:0)}");return 0;}
                catch{Console.WriteLine("ERRO INVENTARIO");return 5;}
            }
            if(args[0]=="--amostra" || args[0]=="--amostra-inicio")
            {
                using var src=new Bitmap(W,H,PixelFormat.Format24bppRgb);
                using var input=Console.OpenStandardInput();
                using var output=Console.OpenStandardOutput();
                var raw=new byte[W*H*3];
                input.ReadExactly(raw);
                var bits=src.LockBits(new Rectangle(0,0,W,H),ImageLockMode.WriteOnly,src.PixelFormat);
                try{Marshal.Copy(raw,0,bits.Scan0,raw.Length);}
                finally{src.UnlockBits(bits);}
                output.Write(Jpeg(src, args[0]=="--amostra-inicio"));
                return 0;
            }
            bool real=args[0]=="--tela";
            if(!real && args[0]!="--simular")return 2;
            using var single=new Mutex(false,@"Local\SLStudio.SingleLCD.v1",out var fresh);
            if(real && !fresh){Console.WriteLine("ERRO OCUPADO");return 3;}
            LcdDevice display=null;
            string failure="FORMATO";
            try
            {
                using var rgb=new Bitmap(W,H,PixelFormat.Format24bppRgb);
                using var input=Console.OpenStandardInput();
                var raw=new byte[W*H*3];
                byte[] blank=Jpeg(rgb), clear=Transparent();
                long next=0, checkAt=0;
                int sent=0;
                long bootAfter=0;
                int missed=0,frameReplies=0,frameMissing=0;
                // Um único ciclo. Nunca aceitar bytes JPEG prontos da interface.
                // Até 90 s a 15 q/s. Não ampliar o limite de bytes dos antigos 540 JPEGs.
                const int CachedFrames = 1350;
                const int CachedBytes = 540 * LcdDevice.MaxJpeg;
                int cacheBytes=0;
                var cache=new List<byte[]>(540);
                Console.WriteLine("PRONTO 400 400");
                while(true)
                {
                    int command=input.ReadByte();
                    if(command==-1 || command==0)break;
                    if(command==0xb7)
                    {
                        // Mensagem separada do fluxo e do cache. Nunca gravar ao receber
                        // um índice, uma imagem estática, um brilho ou uma reconexão.
                        failure="FORMATO";
                        byte[] marker=new byte[12], expected=new byte[32];
                        input.ReadExactly(marker);
                        if(!marker.AsSpan().SequenceEqual("LUMEN:BOOT:1"u8))return 2;
                        input.ReadExactly(expected);
                        input.ReadExactly(raw);
                        var bitsPhoto=rgb.LockBits(new Rectangle(0,0,W,H),ImageLockMode.WriteOnly,rgb.PixelFormat);
                        try{Marshal.Copy(raw,0,bitsPhoto.Scan0,raw.Length);}
                        finally{rgb.UnlockBits(bitsPhoto);}
                        byte[] photo=Jpeg(rgb,true);
                        if(!System.Security.Cryptography.SHA256.HashData(photo).AsSpan().SequenceEqual(expected))
                        {Console.WriteLine("INICIO DIFERENTE 0");continue;}
                        if(!real){Console.WriteLine($"INICIO SIMULADO {photo.Length}");continue;}
                        if(display==null || sent==0 || frameReplies==0 || missed!=0 || Environment.TickCount64<bootAfter)
                        {Console.WriteLine("INICIO AGUARDE 0");continue;}
                        failure="OCUPADO";
                        if(!Exclusive()){Console.WriteLine("INICIO OCUPADO 0");continue;}
                        failure="ALVO";
                        var devices=Inventory();
                        if(devices.Count!=1){Console.WriteLine("INICIO MODELO 0");continue;}
                        bootAfter=Environment.TickCount64+10000;
                        string result;
                        try{result=display.SaveStartup(devices[0],photo);}
                        catch(Exception){result="INCERTO";}
                        Console.WriteLine($"INICIO {result} {photo.Length}");
                        continue;
                    }
                    // Uma alteração voluntária de brilho acompanha um quadro.
                    // Nunca abrir a tela nem enviar dados USB só pelo ajuste.
                    int level=0;
                    if(command==5)
                    {
                        level=input.ReadByte();
                        if(level is not (25 or 50 or 75 or 100))return 2;
                        command=input.ReadByte();
                    }
                    failure="FORMATO";
                    byte[] jpeg;
                    if(command==4 || command==6)
                    {
                        int index=input.ReadByte();
                        if(index<0)return 2;
                        if(command==6)
                        {
                            int high=input.ReadByte();
                            if(high<0)return 2;
                            index|=high<<8;
                        }
                        if(index<0||index>=cache.Count)return 2;
                        jpeg=cache[index];
                    }
                    else
                    {
                        if(command is <1 or >3)return 2;
                        if(command!=3){cache.Clear();cacheBytes=0;}
                        if(command==3&&(cache.Count==0||cache.Count>=CachedFrames))return 2;
                        input.ReadExactly(raw);
                        BitmapData data=rgb.LockBits(new Rectangle(0,0,W,H),ImageLockMode.WriteOnly,rgb.PixelFormat);
                        try
                        {
                            if(data.Stride!=W*3)throw new InvalidDataException();
                            Marshal.Copy(raw,0,data.Scan0,raw.Length);
                        }
                        finally{rgb.UnlockBits(data);}
                        jpeg=Jpeg(rgb);
                        if(command is 2 or 3)
                        {
                            if(jpeg.Length>CachedBytes-cacheBytes)return 2;
                            cache.Add(jpeg);
                            cacheBytes+=jpeg.Length;
                        }
                    }
                    if(real)
                    {
                        long pause=next-Environment.TickCount64;
                        if(pause>0)Thread.Sleep((int)Math.Min(100,pause));
                        failure="OCUPADO";
                        if(Environment.TickCount64>=checkAt)
                        {
                            if(!Exclusive())throw new IOException();
                            checkAt=Environment.TickCount64+400;
                        }
                        if(display==null)
                        {
                            failure="ALVO";
                            var sl=Inventory().Single();
                            failure="USB";
                            display=LcdDevice.Open(sl,Pid);
                            display.Initialize(blank,clear);
                            if(!Exclusive())throw new IOException();
                        }
                        failure="USB";
                        if(level!=0)display.SetBrightness(level);
                        next=Environment.TickCount64+66;
                        int prev=display.RepliesMissed,seen=display.RepliesSeen;
                        display.ShowJpeg(jpeg);
                        if(display.RepliesSeen>seen)frameReplies++;
                        if(display.RepliesMissed>prev)frameMissing++;
                        missed=display.RepliesMissed>prev ? missed+1 : 0;
                        if(missed>=4 || display.RepliesSeen==0 && display.RepliesMissed>=4)throw new IOException();
                    }
                    sent++;
                    // A sondagem de revisão, a imagem de partida e o brilho não são quadros do Studio.
                    Console.WriteLine(real
                        ? $"ENVIADO {sent} {jpeg.Length} {frameReplies} {frameMissing} {display.RepliesSeen-frameReplies} {display.RepliesMissed-frameMissing}"
                        : $"SIMULADO {sent} {jpeg.Length} 0 0");
                }
                return 0;
            }
            catch(Exception){Console.WriteLine($"ERRO {failure}");return 4;}
            finally{try{display?.Dispose();}catch{}}
        }
    }
}
