namespace Nucleo;

static partial class Provas
{
    sealed class PersonalRadio(Binding id,string defect="",bool cable=true):IPairPort
    {
        public long Now {get;private set;}=3000;
        public int Reads,Saves,Parts,Starts;
        public bool Signed;
        public List<byte[]> Link=new(),Save=new();
        public void Verify(){if(defect=="dono"&&Reads>=3)throw new IOException();}
        public void Write(byte[] q)
        {
            Check(Signed&&Starts==1&&q.Length==64&&q[0]==16&&q[1]==Parts%4&&q[2]==id.Channel&&q[3]==255,"fragmento");
            if(Parts<24)Link.Add(q.ToArray());
            else{Save.Add(q.ToArray());Saves++;}
            Parts++;
        }
        public void Sleep(int millis)=>Now+=millis;
        public byte[] Master(byte channel)
        {
            var a=MasterPage(id,(uint)(Now+5600));
            if(defect=="tx"&&Reads>=2)a[1]++;
            return a;
        }
        public byte[] Survey()
        {
            Reads++;
            var x=Packet(id,(uint)Now,cable);
            if(Parts==0||defect=="falha"||defect=="perdeu"&&Saves>0)
            {
                if(defect!="preso"){x.AsSpan(10,6).Clear();x[17]=0;}
                if(id.Channel==8)x[16]=0;
            }
            if(defect=="canal")x[16]=127;
            if(defect=="slot")x[17]=4;
            if(defect=="troca"&&Reads==2||defect=="outro"&&Parts!=0)x[6]++;
            if(defect=="mais"||defect=="vizinho"&&Parts>0)x[1]=2;
            if(defect=="lento"&&Parts>0)x[32]=4;
            if(defect=="baixa"&&Parts>0)x[40]=125;
            if(defect=="externo")x[32]|=0x30;
            if(defect=="calor"&&Parts>0)Now+=4600;
            return x;
        }
        public void Dispose(){}
    }
    static partial void PairTests()
    {
        foreach(byte ch in new byte[]{1,8,39})
        foreach(bool via in new[]{true,false})
        {
            var b=Simulation.Pair with{Channel=ch,Slot=1};
            var p=new PersonalRadio(b,cable:via);
            var view=Pairing.Preview(p);
            view.Match(b,via);
            Check(p.Parts==0,"consulta não grava");
            Pairing.Connect(p,b,via,()=>{},()=>{p.Starts++;p.Signed=true;});
            Check(p.Parts==36&&p.Saves==12&&p.Reads>=12,"sequência completa");
            var link=p.Link.SelectMany(x=>x[4..]).Take(240).ToArray();
            var save=p.Save.SelectMany(x=>x[4..]).Take(240).ToArray();
            Check(link[0]==18&&link[1]==16&&link[2..8].SequenceEqual(b.Fan)&&link[8..14].SequenceEqual(b.Tx)&&
                 link[14]==1&&link[15]==ch&&link[16]==1&&link[17..21].All(x=>x==255)&&link[21..].All(x=>x==0),
                 "identificação do destino e máximo");
            Check(save[0]==18&&save[1]==21&&save[2..8].All(x=>x==255)&&save[8..14].SequenceEqual(b.Tx)&&
                 save[14]==255&&save[15..].All(x=>x==0),"persistência do grupo");
            foreach(string issue in new[]{"slot","canal","preso","troca","tx","mais","dono","externo","falha","outro","lento","baixa","vizinho","calor","perdeu","pwm","seleção","cliente"})
            {
                var sim=new PersonalRadio(b,issue,via);
                var desired=issue=="seleção"?b with{Fan=new byte[]{4,5,6,7,8,9}}:b;
                try
                {
                    Pairing.Connect(sim,desired,issue=="pwm"?!via:via,
                        ()=>{if(issue=="cliente")throw new IOException();},()=>{sim.Starts++;sim.Signed=true;});
                    Check(false,"não recusou "+issue);
                }
                catch(Exception e) when(e is IOException or InvalidDataException)
                {
                    if(e.Message.StartsWith("Falha:"))throw;
                    Check(sim.Saves==(issue=="perdeu"?12:0),"não gravar sem prova "+issue);
                    if(issue is not ("falha" or "outro" or "lento" or "baixa" or "vizinho" or "calor" or "perdeu"))
                        Check(sim.Parts==0,"não transmitir "+issue);
                }
            }
        }
        Console.WriteLine("Vínculo inicial e falhas: sem mestre, mudança, vizinho, cabo, tempo, perda e gravação.");
    }
}
