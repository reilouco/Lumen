using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Buffers.Binary;
using System.Reflection;
using FanLCD;
using FanLCD.Native;
class PhotoProof
{
    static int checks=0;
    static void Check(bool ok){ if (!ok) throw new Exception($"Prova {checks}"); checks++; }
    static void Refuse(Action act){try{act();}catch(InvalidDataException){Check(true);return;}throw new Exception("Não recusou");}
    static void Main(){
        // Não enumera, abre ou aciona USB. Apenas o formato da mensagem e dois alvos de memória.
        var info = new DevicePathInfo{Path=@"\\?\usb#vid_1cbe&pid_0005#TEST",InstanceId=@"USB\VID_1CBE&PID_0005\TEST"};
        string compatible="SL-LCD Wireless-1.2";
        Check(LcdDevice.Matches(info,info.Path,"TEST",5,compatible));
        Check(!LcdDevice.Matches(info,info.Path,"TEST",6,compatible));
        Check(!LcdDevice.Matches(info,info.Path,"TEST",5,"TL-LCD Wireless-1.2"));
        Check(!LcdDevice.Matches(info,info.Path,"other",5,compatible));
        Check(!LcdDevice.Matches(info,"outro","TEST",5,compatible));
        Check(LcdDevice.ParseRevision(null)==null);
        var rev=new byte[512]; rev[8]=2;
        Check(LcdDevice.ParseRevision(rev)==null);
        rev[0]=0x80;Check(LcdDevice.ParseRevision(rev)==2);
        Check(LcdDevice.ParseRevision(rev[..9])==null);
        foreach (int? r in new int?[]{null,0,1,2}) foreach(int n in new[]{516,42000,100000}){
            byte[] jpg=new byte[n];new Random(n).NextBytes(jpg);
            jpg[0]=jpg[^2]=0xff;jpg[1]=0xd8;jpg[^1]=0xd9;
            byte[] packet=LcdDevice.PhotoPacket(jpg,r,(cmd,args)=>{
                Check(cmd==40);
                Check(BinaryPrimitives.ReadInt32BigEndian(args)==args.Length-8);
                Check(BinaryPrimitives.ReadInt32BigEndian(args.AsSpan(4))==n);
                Check(Encoding.ASCII.GetString(args.AsSpan(8))==(r==2?"boot.jpg":"/usr/data/boot.jpg"));
                return Enumerable.Repeat((byte)79,512).ToArray();
            });
            Check(packet.Length==102400 && packet[..512].All(v=>v==79));
            Check(packet.AsSpan(512,n).SequenceEqual(jpg));
            Check(packet[(512+n)..].All(v=>v==0));
        }
        Refuse(()=>LcdDevice.PhotoArgs(100001,false));
        Refuse(()=>LcdDevice.PhotoArgs(0,true));
        Refuse(()=>LcdDevice.PhotoPacket(new byte[500],null,(_,_)=>new byte[512]));
        var buf = new byte[102400];
        int writes=0,reads=0;
        int Write(byte[] data){writes++;return data.Length;}
        Check(LcdDevice.TransferOnce(buf,Write,b=>{reads++;b[0]=40;return 512;})=="RESPOSTA");
        Check(LcdDevice.TransferOnce(buf,Write,b=>{reads++;b[0]=101;return 512;})=="TRANSFERIDO");
        Check(LcdDevice.TransferOnce(buf,Write,b=>{reads++;return 0;})=="TRANSFERIDO");
        Check(LcdDevice.TransferOnce(buf,Write,b=>{reads++;throw new IOException();})=="INCERTO");
        Check(LcdDevice.TransferOnce(buf,b=>{writes++;return 7;},b=>{reads++;return 0;})=="INCERTO");
        Check(LcdDevice.TransferOnce(buf,b=>{writes++;throw new IOException();},b=>{reads++;return 0;})=="INCERTO");
        Check(writes==6 && reads==4);
        Console.WriteLine($"{checks} verificações em memória. Destino, tamanhos, 2 formatos, confirmação, falha e ausência de repetição. USB não aberto.");
    }
}
