// Roteiro da câmera. Nenhuma entrada de teclado, simulação de controle ou acesso a hardware.
sealed partial class Filme {
    readonly record struct Ente(int tipo,float inicio,float fim,V origem,V alvo,float altura=2.43f,float ataque=-9,float surgir=-9,int grupo=0,bool mira=false){
        public V Lugar(float u){
            float d=T(inicio,fim,u);
            V q=V.Lerp(origem,alvo,d*(.67f+.33f*d));
            if(tipo==2){
                q.X+=1.17f*Sin((u-inicio)*1.02f);
                q.Z+=.53f*Sin((u-inicio)*1.61f);
            }
            return q;
        }
    }
    const float Kill=30.2f;
    readonly Ente[] elenco=[
        new(0,-.8f,1,new(-.84f,0,10.05f),new(-1.12f,0,5.63f),2.48f,1.08f,grupo:1),
        new(0,.68f,2.4f,new(4.78f,0,10.83f),new(2.18f,0,7.02f),2.39f,1.91f,grupo:1),
        new(1,1.49f,3.86667f,new(-4.47f,0,14.18f),new(-.94f,0,9.96f),1.81f,3.85f,grupo:1),
        new(0,2.32f,5.23333f,new(4.6f,0,16.45f),new(1.48f,0,14.43f),2.51f,5.33f,grupo:1),
        new(1,3.03f,5.26667f,new(-2.78f,0,17.4f),new(-.61f,0,14.79f),1.76f,5.29f,grupo:1),
        new(0,6.53f,8.93333f,new(-5.3f,1.73f,30.77f),new(-4.45f,1.73f,27.75f),2.69f,8.34f),
        new(1,7.06f,10.4f,new(1.64f,1.2f,35.81f),new(.47f,1.2f,28.96f),1.88f,10.35f),
        new(0,8.78f,12.0667f,new(5.96f,1.2f,37.31f),new(2.43f,1.2f,34.24f),2.49f,12.15f),
        new(0,9.04f,12.1f,new(-3.86f,1.2f,37.12f),new(.36f,1.2f,34.68f),2.22f,11.67f),
        new(0,11.68f,14.06667f,new(12.02f,1.2f,36.73f),new(7.5f,1.2f,35.88f),2.52f,13.63f),
        new(1,13.71f,15.73333f,new(18,1.2f,34.79f),new(12.4f,1.2f,35.54f),1.88f,15.7f),
        new(0,17.07f,19.73333f,new(12.18f,0,53.42f),new(13.87f,0,49.12f),2.5f,19.47f),
        new(0,18.05f,21,new(19.2f,0,56.94f),new(18,0,51.58f),2.49f,20.44f),
        new(1,21.75f,23.53333f,new(19.42f,0,59.68f),new(17.33f,0,57.22f),2,23.48f,21.73f),
        new(0,22.38f,24.73333f,new(10.49f,0,61.08f),new(13.5f,0,57.23f),2.62f,24.38f,22.26f),
        new(2,25,Kill,new(16,0,61.8f),new(16,0,59.92f),4.79f,25.9f,24.57f,mira:true)
    ];
    readonly record struct Lancamento(int dono,float inicio,float fim,float desvio,float desvioAlto=0);
    readonly Lancamento[] hostil=[
        new(1,1.91f,2.54f,0),
        new(5,8.34f,9.36f,0),
        new(8,11.67f,12.69f,-1.7f),
        new(9,13.63f,14.42f,0),
        new(11,19.47f,20.18f,-1.14f),
        new(12,20.44f,21.21f,0),
        new(14,24.38f,25.21f,-1.69f),
        new(15,25.9f,26.67f,0),new(15,25.9f,26.67f,-1.86f),new(15,25.9f,26.67f,1.86f),
        new(15,27.23f,28.07f,2.41f),new(15,27.23f,28.07f,1.29f),new(15,27.23f,28.07f,3.62f),
        new(15,28.55f,29.34f,-1.71f),new(15,28.55f,29.34f,0),new(15,28.55f,29.34f,1.71f),
        new(15,29.69f,30.4f,-1.71f)
    ];
    readonly float[] tiros=[1,2.4f,3.86667f,5.2f,8.93333f,10.4f,12,14.06667f,15.73333f,19.73333f,21];
    readonly (float time,V center)[] bombas=[(5.2f,new(.82f,0,13.54f)),(12,new(1.53f,1.2f,33.53f))];
    readonly (float time,V center,int type)[] itens=[
        (6.21f,new(-.51f,0,14.49f),0),(11.34f,new(-.32f,1.2f,28.81f),1),
        (17.38f,new(15.56f,1.2f,39.16f),0),(22.24f,new(14.86f,0,52.61f),2),
        (32.06f,new(14.96f,0,60.09f),1),(32.85f,new(16.13f,0,62.76f),0)
    ];
    float lastShot,damage,recover,boost,shake,energyAge,burst;
    int life,ammo,cell;
    static float[] Rajadas(){
        List<float> a=new();
        foreach(var (impact,n) in new (int,int)[]{(706,4),(742,4),(791,5),(839,7),(884,7),(906,4)})
            for(int i=n-1;i>=0;i--)a.Add((impact-4*i)/30f);
        return a.ToArray();
    }
    readonly float[] pulsos=Rajadas();
    int PlasmaAlvo(float time)=>time<24?13:time<25?14:15;
    static float Voo(float time)=>time<25?.102f:.156f;
    void CombateCamera(){
        life=100;ammo=14;cell=40;damage=recover=boost=shake=0;
        lastShot=energyAge=10;
        foreach(float at in tiros){
            if(t+.0001f<at)continue;
            lastShot=Math.Max(0,t-at);ammo--;
        }
        foreach(var at in pulsos){
            float k=t-at+Voo(at);
            if(k<-.0001f)continue;
            energyAge=Max(0,k);cell--;
        }
        float lastHeal=-10;
        foreach(var (at,_,type) in itens){
            if(t<at)continue;
            if(type==0)lastHeal=at;
            if(type==1)ammo+=at<20?5:6;
            if(type==2)boost=Jan(at,at+.07f,at+.18f,at+.55f,t);
            else recover=Jan(at,at+.04f,at+.09f,at+.43f,t);
        }
        foreach(var s in hostil){
            if(s.desvio!=0||t<s.fim||s.fim<lastHeal)continue;
            life-=s.dono==15?16:12;
            damage=Max(damage,Jan(s.fim-.01f,s.fim+.04f,s.fim+.095f,s.fim+.335f,t));
        }
        foreach(var b in bombas)shake=Max(shake,Jan(b.time,b.time+.083f,b.time+.18f,b.time+.59f,t));
        burst=Jan(Kill,Kill+.067f,Kill+.45f,Kill+1.12f,t);
        shake+=.94f*burst+.62f*damage;
        flare=.66f*F(.157f,.013f,lastShot)+.24f*shake;
        plasma=.27f*F(.163f,.002f,energyAge)+.29f*burst;
        // Acompanha o alvo durante as rajadas, inclusive ao mudar de lado.
        foreach(var (j,a,b) in new (int,float,float)[]{(13,22.93f,23.62f),(14,24.15f,24.79f),(15,25.45f,30.29f)}){
            var e=elenco[j];
            float k=Jan(a-.23f,a+.108f,b,b+.23f,t);
            var p=e.Lugar(Min(t+.12f,e.fim));
            angle=L(angle,Bearing(new(pos.X,pos.Z),new(p.X,p.Z)),k);
            if(j==15)hz+=k*18;
        }
        float jerk=F(.228f,0,lastShot);
        angle+=.009f*Sin(74*t)*shake+.0018f*Sin(52*t)*jerk;
        hz+=jerk*5.7f+1.5f*plasma+4.4f*Cos(71*t)*shake;
        focal-=jerk*3+2*shake;
    }
    void Batalha(){
        if(t>31){
            var volta=new V(16,0,70);
            Barril(bombas[0].center+volta,true);
            Item(itens[0].center+volta,itens[0].type);
        }
        foreach(var b in bombas){
            if(t<b.time+.025f && pos.Z>b.center.Z-17)Barril(b.center,true);
        }
        foreach(var (at,p,kind) in itens)if(t<at&&at-t<9f)Item(p,kind);
        for(int i=elenco.Length-1;i>=0;i--){
            var e=elenco[i];
            if(e.grupo==1 && t>31)Inimigo(i,e,t-36,new V(16,0,70));
            else Inimigo(i,e,t,V.Zero);
        }
        foreach(var b in bombas)if(t>=b.time&&t<b.time+1.42f)Explosao(b.center+new V(0,.68f,0),t-b.time,1.65f,false);
        foreach(var q in hostil)Projetil(q);
        foreach(float at in pulsos)Pulso(at);
        foreach(var (at,c) in bombas){
            float d=t-at;
            if(d>=0&&d<.23f)Estilha(c+V.UnitY*.63f,d,117,1.12f,0xffbd3d,11,false);
        }
    }
    static int Caminhar(float u,int type){
        int i=(int)Floor(u*(type==1?10:type==2?5:7))&3;
        return type==1?new[]{0,1,3,2}[i]:i;
    }
    void Inimigo(int j,Ente e,float u,V off){
        if(u>e.fim+5.25f||u<e.inicio-5.3f || u<e.surgir-.24f)return;
        float age=u-e.fim;
        bool boss=e.tipo==2, dog=e.tipo==1;
        V p=e.Lugar(Math.Min(u,e.fim))+off;
        if(e.surgir>0&&u<e.surgir+.58f)Nascer(p,u-e.surgir,e.altura);
        if(u<e.surgir)return;
        float wind=e.ataque;
        if(boss)foreach(var b in hostil)if(b.dono==15&&b.inicio-u<.51f)wind=b.inicio;
        float move=u-e.inicio;
        int n=move>=0?Caminhar(move,e.tipo):0;
        float cast=u-wind;
        if(cast is >-.51f and <.23f)n=cast<-.11f?4:5;
        float flash=0,stun=0,fall=boss?age*.68f:age;
        if(age>=-.00005f) {
            n=fall switch{<.105f=>6,<.219f=>8,<.346f=>9,<.492f=>10,_=>11};
            p.Z+=F(0,.38f,age)*.42f;
            p.X+=(j%2==0?1:-1)*.18f*F(0,.28f,age);
            flash=F(.144f,0,age);
        }
        if(j>=13 && age<0)foreach(var h in pulsos){
            float since=t-h;
            if(PlasmaAlvo(h)!=j||since<0||since>.119f)continue;
            stun=F(.123f,0,since);
            if(boss&&cast is >-.52f and <.21f)continue;
            if(((int)Round(h*30))%12==2||!boss)n=7;
            else if(stun>.69f)n=6;
        }
        var a=actors[e.tipo][n];
        float ratio=e.altura/(boss?172f:170f);
        float w=ratio*a.w,hgt=ratio*a.h;
        float k=F(e.surgir,e.surgir+.211f,u);
        float jump=dog?.48f*Jan(-.37f,-.046f,.04f,.25f,age):0;
        float bob=n<4&&move>0?.033f*(.5f+.5f*Cos(move*Tau*3.5f)):0;
        V foot=p+V.UnitY*(jump+bob);
        Sombra(p,w*(n>=9?.5f:.33f));
        float effect=.35f*F(.18f,0,age)*T(-.03f,0,age);
        float brightness=(age>.4f?.76f:1.28f)+.36f*flare+effect;
        int count=Sprite(a,foot,hgt,w,brightness,j%2==0&&!boss,flash*.9f+(1-k)*1.36f,stun*.75f);
        Track(j,count,p,age,n);
        if(cast is >-.42f and <.02f&&age<0&&!dog){
            V q=OrigemTiro(j,p,wind);
            Bola(q,.18f*F(-.46f,0,cast)+.045f,boss);
        }
        if(age>=-.0001f && age<.65f){
            int color=boss?0x49e3ff:0xb40d05;
            float a0=Max(0,age);
            V hit=p+V.UnitY*(e.altura*(dog?.57f:.62f)+jump);
            Estilha(hit,a0,187*j+389,boss?1.74f:.91f,color,boss?43:23,true);
            if(a0<.12f&&j<13)Estilha(hit,a0,181*j+300,.58f,0xffc457,9,false);
        }
        if(boss&&age>=0&&age<1.46f){
            Explosao(p+V.UnitY*2.35f,age,2.72f,true);
            if(age>.18f)Explosao(p+new V(-1f,.71f,0),age-.18f,1.64f,false);
            if(age>.3f)Explosao(p+new V(1,.82f,.12f),age-.3f,1.72f,false);
        }
    }
    void Sombra(V p,float r){
        V q=ToCamera(p);
        if(q.Z<.32f)return;
        P o=Screen(q); float rr=focal*r/q.Z;
        Oval(o,rr,rr*.21f,0x14080c,.58f,Max(.05f,q.Z-.32f));
    }
    V OrigemTiro(int j,V p,float hora){
        var e=elenco[j];
        P player=Rota(hora);
        var dir=V.Normalize(new V(player.Y-p.Z,0,p.X-player.X));
        float side=e.tipo==2?-1.27f:(j%2==0?-.51f:.51f);
        return p+V.UnitY*(e.altura*.61f)+dir*side;
    }
}
