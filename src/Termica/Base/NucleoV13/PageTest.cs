using B=System.Buffers.Binary.BinaryPrimitives;
namespace Nucleo;

// Sem driver. Fila de IN, resposta antes do retorno de OUT e cancelamento.
internal static class PageTest
{
    static int checks;
    static void Check(bool ok)
    {
        checks++;
        if(!ok)throw new InvalidDataException("Falha na simulação de leitura antecipada "+checks);
    }
    sealed class Input(int old,int count,bool fails=false):IPageInput
    {
        internal int Sent,Cancelled,Arms,Completed;
        internal bool Pending;
        readonly byte[] queue=new byte[448];
        int capacity;
        public bool Arm(int bytes,out int early)
        {
            Check(!Pending);
            Arms++;capacity=bytes;
            early=old<0?-1:old>0?64:0;
            if(old!=0){old--;return false;}
            Pending=true;
            return true;
        }
        public void SendInquiry()
        {
            Check(Pending);
            Sent++;
            if(fails)throw new IOException("Escrita recusada.");
            for(int i=0;i<capacity;i++)queue[i]=(byte)(i/64+1);
        }
        public int Finish(byte[] buffer,bool cancel)
        {
            Check(Pending);
            Pending=false;
            if(cancel){Cancelled++;return 0;}
            Completed++;
            if(count>0&&count<=capacity)queue.AsSpan(0,count).CopyTo(buffer);
            return count;
        }
    }
    internal static void Test()
    {
        byte[] buffer=new byte[512];
        foreach(int old in new[]{0,1,2})
        foreach(int capacity in new[]{64,448})
        foreach(int n in new[]{0,64,128,320,384,448})
        {
            if(n>capacity)continue;
            Array.Fill(buffer,(byte)215);
            var input=new Input(old,n);var reader=new PageReader(input);
            Check(reader.Read(buffer,capacity)==n&&reader.Early==old);
            Check(!input.Pending&&input.Sent==1&&input.Arms==old+1&&input.Completed==1&&input.Cancelled==0);
            Check(buffer[n]==215);
            for(int i=0;i<n;i+=64)Check(buffer[i]==i/64+1&&buffer[i+63]==i/64+1);
        }
        var refused=new Input(-1,0);
        Check(new PageReader(refused).Read(buffer)==-1&&refused.Sent==0&&!refused.Pending);
        var stale=new Input(3,448);
        try{new PageReader(stale).Read(buffer);Check(false);}
        catch(IOException){Check(stale.Sent==0&&!stale.Pending&&stale.Arms==3);}
        var failed=new Input(0,0,true);
        try{new PageReader(failed).Read(buffer);Check(false);}
        catch(IOException){Check(failed.Cancelled==1&&failed.Sent==1&&!failed.Pending&&failed.Completed==0);}
        foreach(int size in new[]{-1,449}){
            var invalid=new Input(0,size);
            try{new PageReader(invalid).Read(buffer);Check(false);}
            catch(InvalidDataException ex)when(ex.Message.StartsWith("Comprimento")){Check(!invalid.Pending);}
        }
        var log=new RxLog();
        log.Pages.Hit(PageStats.Sent,30);log.Pages.Hit(PageStats.Complete,29);
        log.Pages.Motor(new(Phase.Curve,100,5150,819,102,40,true));
        log.Pages.Motor(new(Phase.Curve,200,5675,823,102,40,true));
        log.Pages.Motor(new(Phase.Curve,300,7040,1900,255,100,true));
        var packet=new byte[RxLog.Size+RxDetail.Size+PageStats.Size];
        log.Write(packet);
        int At(int i)=>B.ReadInt32LittleEndian(packet.AsSpan(RxLog.Size+RxDetail.Size+4*i));
        Check(At(PageStats.Sent)==30&&At(PageStats.Complete)==29&&At(PageStats.Hottest)==7040);
        Check(At(PageStats.MinRpm)==819&&At(PageStats.HighestRpm)==823&&At(PageStats.LowThreshold)==2);
        Console.WriteLine($"IN antecipado · {checks} verificações em memória, sem abrir USB.");
    }
}

