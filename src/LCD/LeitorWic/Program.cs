// Decodificação opcional com os codecs locais do Windows. Só lê stdin.
// Nunca recebe um caminho para abrir, uma URL ou acesso a um aparelho.
using System;
using System.IO;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Runtime.InteropServices;
[assembly:DefaultDllImportSearchPaths(DllImportSearchPath.System32)]
internal static class LeitorWic {
    const int Limit=128*1024*1024;
    static int Orientation(BitmapFrame f){
        try {
            var meta=f.Metadata as BitmapMetadata;
            foreach(string k in new[]{"/app1/ifd/{ushort=274}","/ifd/{ushort=274}","/ifd/exif/{ushort=274}"}){
                try {
                    int r=Convert.ToInt32(meta?.GetQuery(k));
                    if(r>=1 && r<=8)return r;
                } catch(Exception){}
            }
        } catch(Exception){}
        return 1;
    }
    [STAThread]
    static int Main(string[] args){
        if(args.Length!=1 || args[0]!="--imagem")return 2;
        try {
            using var stream=Console.OpenStandardInput();
            using var read=new BinaryReader(stream);
            int length=read.ReadInt32();
            if(length<8 || length>Limit)return 3;
            byte[] data=read.ReadBytes(length);
            if(data.Length!=length)return 3;
            using var raw=new MemoryStream(data,false);
            var decoder=BitmapDecoder.Create(raw,BitmapCreateOptions.IgnoreImageCache,BitmapCacheOption.OnDemand);
            var frame=decoder.Frames[0];
            int w=frame.PixelWidth,h=frame.PixelHeight;
            if(w<=0 || h<=0 || w>65535 || h>65535 || (long)w*h>89000000)return 4;
            int angle=Orientation(frame);
            // Pré-multiplicação equivale a compor sobre o fundo preto do LCD.
            var rgb=new FormatConvertedBitmap(frame,PixelFormats.Pbgra32,null,0);
            using var stdout=Console.OpenStandardOutput();
            using var writer=new BinaryWriter(stdout);
            writer.Write(w);writer.Write(h);writer.Write(angle);
            int step=Math.Min(64,h),stride=w*4;
            byte[] block=new byte[stride*step];
            for(int y=0;y<h;y+=step){
                int rows=Math.Min(step,h-y);
                rgb.CopyPixels(new System.Windows.Int32Rect(0,y,w,rows),block,stride,0);
                writer.Write(block,0,stride*rows);
            }
            return 0;
        } catch(Exception){return 5;}
    }
}
