sealed partial class Filme{
    void Item(V origin,int kind){
        var p=origin;
        if(kind==0){
            Block(p.X,p.Y,p.Z,.97f,.62f,.6f,Mat.Cruzeiro,1.08f,Mat.Metal);
            Block(p.X,p.Y+.6f,p.Z,.45f,.13f,.24f,Mat.Negro);
            Lamp(p+V.UnitY*.42f,.83f,0xfe7557,.21f);
        }else if(kind==1){
            Block(p.X,p.Y,p.Z,.9f,.42f,.52f,Mat.Negro);
            for(int i=0;i<5;i++){
                float x=p.X-.32f+i*.16f;
                Block(x,p.Y+.22f,p.Z,.129f,.45f,.13f,Mat.Alerta);
                Block(x,p.Y+.65f,p.Z,.132f,.10f,.13f,Mat.Brasa);
            }
            Lamp(p+V.UnitY*.5f,.66f,0xff8828,.23f);
        }else{
            float y=p.Y+.61f+.075f*Sin(6*t);
            Block(p.X,p.Y,p.Z,1.5f,.16f,1.24f,Mat.Aco);
            Block(p.X,p.Y+.12f,p.Z,1.28f,.09f,1.01f,Mat.Celeste);
            Block(p.X,y,p.Z,1.54f,.41f,.59f,Mat.Metal);
            Block(p.X-.13f,y-.28f,p.Z,.27f,.32f,.33f,Mat.Ferro);
            Block(p.X-.8f,y+.06f,p.Z,.32f,.34f,.33f,Mat.Cobre);
            Block(p.X+.94f,y+.04f,p.Z,.48f,.33f,.34f,Mat.Ferro);
            for(int i=0;i<5;i++)Block(p.X+.13f*i,y+.06f,p.Z,.074f,.32f,.62f,Mat.Celeste);
            Block(p.X+1.23f,y,p.Z,.17f,.43f,.43f,Mat.Celeste);
            Lamp(new(p.X,y+.13f,p.Z-.36f),.97f,0x24efff,.33f*T(22.17f,21.77f,t));
        }
    }
    void Bola(V p,float size,bool azul){
        V q=ToCamera(p);
        if(q.Z<.08f||size<.001f)return;
        float z=q.Z,r=Min(96,size*focal/z);
        P o=Screen(q);
        int color=azul?0x0879ff:0xf11a04;
        Oval(o,r,r,color,1,z);
        Oval(o,r*.76f,r*.76f,azul?0x58ecff:0xff9a0b,1,z-.01f);
        Oval(o+new P(-.05f,-.062f)*r,r*.41f,r*.44f,0xfffbf4,1,z-.02f);
        Lamp(p,size*3.1f,azul?0x23aeff:0xff5605,.68f);
    }
    void Projetil(Lancamento s){
        float age=t-s.inicio;
        if(age<0||t>=s.fim+.05f)return;
        var enemy=elenco[s.dono];
        V o=OrigemTiro(s.dono,enemy.Lugar(s.inicio),s.inicio);
        P f=Rota(s.fim);
        float heading=Atan2(o.X-f.X,o.Z-f.Y);
        V target=new V(f.X,Chao(f.Y)+1.55f+s.desvioAlto,f.Y)+new V(Cos(heading),0,-Sin(heading))*s.desvio;
        bool blue=s.dono==15;
        for(int i=4;i>=0;i--){
            float u=(age-i*.026f)/(s.fim-s.inicio);
            if(u<0||u>=1)continue;
            V p=V.Lerp(o,target,u);
            p.Y+=Sin(PI*u)*.16f;
            float k=T(1,.83f,u);
            if(i==0)Bola(p,(blue?.26f:.19f)*k,blue);
            else {V q=ToCamera(p);if(q.Z<=.46f)continue;
                float r=(5-i)*.045f*focal/q.Z*k;
                Oval(Screen(q),r,r,blue?0x178bff:0xff6304,.79f,q.Z);
            }
        }
    }
    void Pulso(float at){
        float age=t-at;
        int j=PlasmaAlvo(at);
        float flight=Voo(at);
        if(age<-flight||age>.23f)return;
        Ente e=elenco[j];
        V toward=e.Lugar(at)+new V(0,e.altura*.6f,0);
        if(j==13)toward.Y+=Jan(23.23f,23.5f,23.61f,23.77f,at)*.42f;
        int seed=(int)Round(at*30);
        toward.X+=(R(seed)-.5f)*.51f;toward.Y+=(R(seed+1)-.5f)*.49f;
        if(age<0){
            float f=1+age/flight;
            V muzzle=pos+new V(sn,-.23f,cs)*.95f;
            for(int i=4;i>=0;i--){
                float u=Max(0,f-i*.053f);
                V p=V.Lerp(muzzle,toward,u);
                if(i==0)Bola(p,.066f+.080f*u,true);
                else Lamp(p,.14f+.065f*u,0x1de8ff,.6f);
            }
        }
        else{
            Estilha(toward,age,seed,.83f,0x64edff,12,false);
            if(age<.15f)Bola(toward-Facing()*.34f,.28f*F(.163f,0,age),true);
        }
    }
    V Facing()=>new V(sn,0,cs);
    void Estilha(V origin,float u,int seed,float force,int col,int count,bool bits){
        for(int i=0;i<count;i++){
            int k=seed+7*i;
            float limit=bits?.27f+.31f*R(k+2):.072f+.133f*R(k+2);
            if(u<0||u>=limit)continue;
            float f=F(limit,limit*.68f,u);
            float a=R(k)*Tau,speed=(bits?2.16f:5.87f)*(.52f+1.08f*R(k+1));
            V vel=(new V(Cos(a)*cs,Sin(a),-Cos(a)*sn)*speed+new V(0,bits?1.57f:0,0)-Facing()*(R(k+3)*1.6f+.42f))*force;
            V Traj(float v)=>origin+vel*(v+.037f)-V.UnitY*(v*v*(bits?9:5));
            V cam=ToCamera(Traj(u));
            if(cam.Z<.20f)continue;
            P o=Screen(cam);
            float radius=f*.041f*focal/cam.Z*(.64f+1.17f*R(k+4))*force;
            int c=bits?Luz(col,.51f+R(k+6)*1.14f):Mix(col,0xfffff1,R(k+6)*.8f);
            Dash(o,Screen(ToCamera(Traj(Max(0,u-(bits?.022f:.055f))))),Max(.77f,radius),c,.98f,Math.Max(.21f,cam.Z-.34f));
        }
    }
    void Nascer(V p,float u,float scale){
        float k=Jan(-.24f,.013f,.058f,.49f,u);
        if(k<=0)return;
        int col=scale>4?0x43f9ff:0xffb032;
        V a=p+V.UnitY*.07f;
        Lamp(a+V.UnitY*scale*.43f,scale*.91f,col,.93f*k);
        for(int i=0;i<16;i++){
            float ang=i*Tau/16;
            V j=a+new V(Cos(ang),0,Sin(ang))*(scale*.42f);
            var v=ToCamera(j);
            if(v.Z<.27f)continue;
            float power=scale*(.44f+.77f*R(i+77))*k;
            Dash(Screen(v),Screen(v+new V(0,power,0)),1.54f,col,.82f,v.Z);
        }
    }
    void Explosao(V o,float u,float r,bool frio){
        if(u<0||u>1.3f)return;
        int color=frio?0x00afff:0xff4a03;
        float power=Jan(-.042f,.047f,.113f,.46f,u);
        V origem=ToCamera(o);
        if(origem.Z<.21f)return;
        P centro=Screen(origem);
        Lamp(o,1.98f*r,color,power*.62f);
        if(u<.23f){
            float scale=(.39f+.85f*F(-.05f,.28f,u))*r*focal/origem.Z;
            for(int i=0;i<40;i++){
                float a=i*Tau/40;
                P dir=new P(Cos(a),Sin(a));
                Dash(centro+dir*(scale*.98f),centro+dir*scale,2.1f,frio?0xb7ffff:0xffdc64,.82f*T(.23f,.10f,u),origem.Z-.38f);
            }
        }
        for(int j=0;j<11;j++){
            float h=u-R(j+3)*.117f,life=.24f+.45f*R(j+6);
            if(h<0||h>=life)continue;
            float s=h/life;
            V p=o+new V(2*R(j+29)-1,2*R(j+67)-.71f,R(j+193)-.78f)*r*(.09f+.74f*F(0,.61f,s));
            p.Y+=s*s*1.13f;
            V v=ToCamera(p);
            if(v.Z<.36f)continue;
            P c=Screen(v);
            float radius=Min(59f,r*focal/v.Z*(.19f+.20f*R(j+39))*(.15f+.87f*F(0,.23f,s))*F(1,.35f,s));
            Fogo(c,radius,s,frio,v.Z,j);
        }
        Estilha(o,u,71,1.92f,frio?0x8ffcfe:0xfca436,47,true);
        if(u<.51f)Fogo(centro,r*focal/origem.Z*(.43f+.41f*F(0,.19f,u))*F(.51f,.11f,u),u/.51f,frio,origem.Z-.56f,72);
    }
    static float Ruido(float x,float y) {
        int a=(int)Floor(x),b=(int)Floor(y),s=a*37+b*773;
        float u=x-a,v=y-b;
        return L(L(R(s),R(s+37),u),L(R(s+773),R(s+810),u),v);
    }
    void Fogo(P o,float r,float s,bool ice,float z,int seed) {
        if(r<2)return;
        int l=Math.Max(0,(int)(o.X-r*1.15f)),u=Math.Max(0,(int)(o.Y-r*1.25f));
        int right=Math.Min(N,(int)(o.X+r*1.15f)),b=Math.Min(N,(int)(o.Y+r));
        float inv=1/Max(.18f,z-.55f);
        int hot=ice?0x0792ee:0xf74304,mid=ice?0x9fffff:0xffbb1d;
        for(int y=u;y<b;y++)for(int x=l;x<right;x++){
            int idx=y*N+x;
            if(depth[idx]>inv)continue;
            float px=(x-o.X)/r,py=(y-o.Y)/r,dist=px*px+py*py*.86f;
            if(dist>1.3f)continue;
            float a=seed+px*4.05f,b0=py*3.1f+s*3;
            float h=.61f*Ruido(a,b0)+.29f*Ruido(a*2.35f+s,b0*2.59f)+.10f*Ruido(px*28,py*27+s);
            float q=1-dist+(h-.5f)*1.03f;
            if(q<.18f)continue;
            float k=Floor((.33f+.83f*q-.88f*s+(.5f-h)*.21f)*13)/13;
            int color=k<.14f?Mix(0x241d24,0x75615c,h):k<.53f?Mix(0x55202a,hot,T(.14f,.53f,k)):
                   k<.77f?Mix(hot,mid,T(.53f,.77f,k)):Mix(mid,0xffffed,T(.77f,.97f,k));
            float alpha=F(1,.43f,s)*F(.18f,.31f,q);
            im[idx]=Mix(im[idx],color,alpha);
        }
    }
}
