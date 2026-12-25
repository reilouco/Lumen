using Artemis.Plugins.Devices.SL40;
using System.IO.MemoryMappedFiles;
using System.Buffers.Binary;
internal static class ProvaPacote
{
    static void Check(bool good,string why){if(!good)throw new Exception(why);}
    public static void Validar()
    {
        using var section=MemoryMappedFile.CreateNew(null,2048);
        using var page=section.CreateViewAccessor();
        var meter=new Meter();
        var src=new byte[464];
        void Publish(uint n,long t,byte value){
            BinaryPrimitives.WriteUInt32LittleEndian(src,Meter.Magic);
            BinaryPrimitives.WriteUInt32LittleEndian(src.AsSpan(4),n-1);
            BinaryPrimitives.WriteInt64LittleEndian(src.AsSpan(8),t);
            BinaryPrimitives.WriteInt32LittleEndian(src.AsSpan(16),2);
            Array.Fill(src,value,128,336);
            page.Write(4,n-1);
            Thread.MemoryBarrier();
            page.WriteArray(0,src,0,src.Length);
            Thread.MemoryBarrier();
            page.Write(4,n);
        }
        bool Read(long now,bool expect,byte col){
            bool valid=meter.Acquire(page,now,out uint seq,out bool held);
            if(valid){
                Check(held==expect && held==(seq==0),"Estado incoerente");
                Check(meter.Block[128]==col && meter.Block[463]==col,"Mistura de quadros");
            }
            return valid;
        }
        Check(!Read(1000,false,0),"Primeira leitura");
        Publish(2,1000,33);
        Check(Read(1000,false,33),"Primeiro quadro válido");
        page.Write(4,3u);
        page.Write(128,~0);
        Check(Read(1050,true,33),"Publicação parcial");
        page.Write(20,101);
        page.Write(4,4u);
        Check(Read(1200,true,33),"Corrompido com contador par");
        Check(!Read(2251,true,33),"Passou do prazo");
        Publish(2,3000,66);
        Check(Read(3000,false,66),"Retomada do produtor");
        Publish(4,3002,0);
        Check(Read(3003,false,0),"O preto explícito também é um quadro");
        meter.Reset();
        page.Write(4,5u);
        Check(!Read(3008,true,0),"Usou um quadro após desconexão");
        Publish(2,4010,50);
        Check(Read(4012,false,50),"Nova sessão");
        int heldCount=0;int got=0;
        using var step=new Barrier(2);
        void Sync(){if(!step.SignalAndWait(3000))throw new Exception("Tempo da leitura");}
        var worker=Task.Run(()=>{
            for(uint n=4;n<100004;n+=2){
                if(n%100==0){
                    page.Write(4,n-1);
                    page.Write(128,~0);
                    Sync();Sync();
                }
                Publish(n,4010,(byte)n);
            }
        });
        for(int round=0;round<1000;round++){
            Sync();
            Check(meter.Acquire(page,4012,out _,out bool held),"Piscada em publicação concorrente");
            if(held)heldCount++;
            got++;
            byte value=meter.Block[128];
            for(int i=128;i<464;i++)Check(meter.Block[i]==value,"Quadro incompleto");
            Sync();
            for(int j=0;j<20;j++){
                Check(meter.Acquire(page,4013,out _,out held),"Lacuna");
                if(held)heldCount++;
                got++;
                value=meter.Block[128];
                for(int k=128;k<464;k++)Check(meter.Block[k]==value,"Mistura");
            }
        }
        worker.GetAwaiter().GetResult();
        Check(heldCount>=1000,"Sem contenção");
        Check(Read(4013,false,unchecked((byte)100002)),"Último quadro");
        Console.WriteLine($"50.000 publicações, {got} leituras ({heldCount} retenções), zero lacunas ou misturas. Expiração, cancelamento e reabertura OK.");
    }
}
