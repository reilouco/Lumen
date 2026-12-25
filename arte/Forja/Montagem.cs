using System.Text.Json;
sealed partial class Filme {
    // O LCD tem área circular. O filtro subpixel evita cintilação de detalhes
    // menores do que os pixels de jogo e economiza cache na tela de 400 px.
    readonly bool circular=Environment.GetEnvironmentVariable("FORJA_QUADRADA")!="1";
    readonly int[] filtro=new int[N*N];
    static int Filtro(int a,int b,int c,int peso) {
        int centro=64-peso*2;
        uint rb=unchecked((uint)((a&0xff00ff)+(c&0xff00ff))*(uint)peso+(uint)(b&0xff00ff)*(uint)centro+0x200020u);
        int g=((a&0xff00)+(c&0xff00))*peso+(b&0xff00)*centro+0x2000;
        return (int)((rb>>6)&0xff00ff)|((g>>6)&0xff00);
    }
    void Visor(){
        for(int y=0;y<N;y++){
            int row=y*N;
            int peso=y>=318&&!limpo?9:12;
            int a=row,b=row+N-1;
            filtro[a]=film[a];filtro[b]=film[b];
            for(int i=a+1;i<b;i++)filtro[i]=Filtro(film[i-1],film[i],film[i+1],peso);
        }
        for(int y=0;y<N;y++)for(int x=0;x<N;x++){
            int k=y*N+x;
            float r=(x-199.5f)*(x-199.5f)+(y-199.5f)*(y-199.5f);
            if(r>201*201){film[k]=0;continue;}
            int c=y==0||y==N-1?filtro[k]:Filtro(filtro[k-N],filtro[k],filtro[k+N],y>=318&&!limpo?9:12);
            if(r>149*149){
                float brilho=1-(y>=318&&!limpo?.10f:.23f)*F(149*149,201*201,r);
                film[k]=Luz(c,brilho*F(201*201,199*199,r));
            }else film[k]=c;
        }
    }
    readonly List<object> entradas=new();
    void Track(int j,int pixels,V p,float age,int pose){
        if(age<-.42f||age>.86f)return;
        var q=ToCamera(p+V.UnitY*elenco[j].altura*.59f);
        if(q.Z<.1f)return;
        var s=Screen(q);
        entradas.Add(new {id=j+1,seg=t,age,pixels,pose,x=s.X,y=s.Y});
    }
    void Fechar(int[] inicio) {
        Frame(36f);
        int diferentes=0;
        double soma=0;
        for(int i=0;i<film.Length;i++){
            if(film[i]==inicio[i])continue;
            diferentes++;
            for(int shift=0;shift<=16;shift+=8)
                soma+=Math.Abs(((film[i]>>shift)&255)-((inicio[i]>>shift)&255));
        }
        var dados=new { quadros=36*30, alvos=elenco.Length, cartuchos=tiros.Length,
            pulsos=pulsos.Length, barris=bombas.Length, vidaNaVolta=life, municaoNaVolta=ammo,
            pixelsDiferentes=diferentes, deltaRgb=soma/(3*film.Length),entradas };
        Directory.CreateDirectory("provas");
        File.WriteAllText(limpo?"provas/metricas_sem_painel.json":"provas/metricas.json",JsonSerializer.Serialize(dados));
    }
}
