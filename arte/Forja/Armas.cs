// Dois modelos em perspectiva. A coronha recua ao disparar e o guarda-mão desliza ao ejetar o cartucho.
sealed partial class Filme {
    bool azul;
    float kick,lift,roll,drop,pump,offset,sway;
    V GunPosition(V p) {
        float c=Cos(roll),s=Sin(roll);
        float x=p.X*c-p.Y*s,y=p.X*s+p.Y*c;
        float z=p.Z-.335f;
        float f=Sin(lift),g=Cos(lift);
        return new V(x+offset+(p.Z-.3f)*sway,y*g+z*f-.210f-drop,.335f+z*g-y*f-.087f*kick);
    }
    void PrimeiraPessoa(){
        float oldHz=hz,oldF=focal;
        azul=t>=22.245f&&t<31.865f;
        float d=azul?energyAge:lastShot;
        float recoil=Jan(-.012f,.056f,.092f,.217f,d);
        kick=recoil*(azul?.34f:1f);
        float up=Jan(.138f,.275f,.367f,.605f,d);
        pump=azul?0:Jan(.183f,.327f,.375f,.509f,d);
        float move=azul?0:up;
        float walk=.014f*Sin(.75f*passo+.35f);
        lift=.016f+.006f*Sin(passo*1.5f)+.134f*kick+.292f*move;
        offset=walk-.016f*move;
        roll=-.058f*Sin(passo*.75f-.27f)-.257f*move;
        drop=.007f*Sin(passo*1.5f+.18f)+.025f*kick+.032f*move+.462f*(Jan(21.86f,22.214f,22.275f,22.68f,t)+Jan(31.52f,31.839f,31.895f,32.28f,t));
        sway=-walk*.67f-.074f*move+.004f*Sin(74*t)*kick;
        arma=true;hz=186;focal=255;
        Array.Clear(depth);
        if(azul)Canhao();else Escopeta();
        V ponta=GunPosition(new(0,.026f,azul?.885f:1.04f));
        P p=Screen(ponta);
        if(azul){
            float heat=F(.17f,.015f,d);
            Bloom(p+new P(0,14),64,0x04deff,.19f+.32f*heat);
            if(heat>0)Clarão(p,16+18*heat,heat,true);
        }else{
            float k=F(.14f,.035f,d);
            if(k>0)Clarão(p,37+13*k,k,false);
            if(d is >.035f and <.43f){
                for(int i=0;i<13;i++){
                    float a=d-i*.009f;
                    if(a<0)continue;
                    float h=F(.36f,.058f,a);
                    P v=new P(200+offset*208,222)+new P((R(9+i)-.5f)*49-54*a,-a*(94+71*R(i+32)));
                    Oval(v,4+35*a,4+46*a,0xd4d8d8,.081f*h);
                }
            }
            if(d>.268f&&d<.647f)Ejetar(d-.268f);
        }
        arma=false;hz=oldHz;focal=oldF;
    }
    void Ejetar(float age){
        float f=age/.379f;
        P p=new P(206+f*214,249-145*Sin(PI*f*.93f)+92*f*f);
        P axis=new P(Cos(f*8.6f),Sin(f*8.6f));
        float r=7.6f-f*3.1f;
        Dash(p-axis*r*1.45f,p+axis*r*1.46f,r*.87f,0x271818);
        Dash(p-axis*r*1.38f,p+axis*r*1.39f,r*.67f,0xcf2013);
        Dash(p-axis*r*1.19f-new P(0,1.55f),p+axis*r*.81f-new P(0,1.55f),r*.23f,0xff863b);
        Dash(p+axis*r*1.11f,p+axis*r*1.58f,r*.77f,0xc79339);
        Oval(p+axis*r*1.52f-new P(0,2),r*.51f,r*.51f,0xfff3b4);
    }
    void Clarão(P p,float r,float force,bool blue){
        float size=r*(.33f+.67f*force);
        int outer=blue?0x0d73ff:0xf84904,middle=blue?0x58faff:0xffb521;
        int seed=(int)Round(t*30);
        for(int i=0;i<22;i++){
            int k=seed*139+i*4;
            float a=R(k)*Tau;
            P u=new(Cos(a),Sin(a));
            float length=size*(.32f+.89f*R(k+1));
            if(u.Y>.28f)length*=.54f;
            for(int j=0;j<6;j++){
                float f=(j+1)/6f;
                P v=p+u*(length*f);
                float rad=(1-f*.91f)*size*(.115f+.145f*R(k+2));
                Oval(v,rad*1.09f,rad,outer,force);
                Oval(v,rad*.66f,rad*.71f,middle,force);
            }
        }
        Fogo(p,size*.63f,(1-force)*.4f,blue,.11f,seed);
        Bloom(p,r*2.06f,middle,.59f*force);
        Bloom(p,r*.69f,0xffffff,.74f*force);
    }
    void Tubo(float x,float y,float a,float b,float w,float h,Mat mat,float l=1,int n=16,bool mirror=false) {
        V Ponto(float ang,float z)=>new V(x+w*Cos(ang),y+h*Sin(ang),z);
        for(int i=0;i<n;i++){
            float u=(i+.5f)*Tau/n,v=(i+1.5f)*Tau/n;
            float lum=Max(0,Sin(.5f*(u+v)+.42f));
            float bright=l*(.3f+.63f*lum+.12f*Abs(Cos(v)));
            if(mirror)bright+=1.36f*Pow(lum,46)+.45f*Pow(Max(0,Cos(.5f*(u+v)-.53f)),23);
            V q=Ponto(u,a),r=Ponto(v,a);
            Quad(Ponto(u,b),Ponto(v,b),r,q,mat,bright);
            Quad(new V(x,y,a),q,r,new V(x,y,a),mat,l*(.4f+lum*.12f));
        }
    }
    void Mao(float z){
        // Antebraço, braçadeira, palma, dedos curvados e polegar da mão de apoio.
        Tubo(-.156f,-.161f,z-.33f,z-.045f,.084f,.09f,Mat.Negro,1.3f,9);
        for(int i=0;i<5;i++){
            float dz=z-.14f-i*.031f;
            Tubo(-.16f,-.158f,dz-.023f,dz,.085f,.097f,Mat.Verde,.71f,9);
        }
        Tubo(-.135f,-.108f,z-.096f,z-.05f,.07f,.071f,Mat.Ferro,1.15f,10,true);
        Tubo(-.119f,-.102f,z-.059f,z+.08f,.062f,.069f,Mat.Negro,1.11f,10);
        Tubo(-.082f,-.099f,z-.047f,z+.104f,.069f,.066f,Mat.Cobre,.97f,11);
        for(int i=0;i<4;i++){
            float center=z+.028f*i,y=-.06f+Sin(i*1.41f)*.008f;
            Tubo(-.095f,y,center,center+.025f,.034f,.041f,Mat.Cobre,.83f+.1f*i,10);
            Tubo(-.095f,y+.014f,center+.001f,center+.021f,.031f,.022f,Mat.Negro,1.6f,10);
            Tubo(.067f,-.069f,center,center+.026f,.027f,.035f,Mat.Cobre,.97f,9);
        }
        Tubo(-.077f,-.04f,z-.026f,z+.052f,.033f,.045f,Mat.Cobre,1.3f,9);
        Tubo(-.069f,-.017f,z-.007f,z+.048f,.025f,.026f,Mat.Negro,1.93f,9);
    }
    void Escopeta(){
        // Cano de aço pavonado, nervura superior, massa de mira e tampa do depósito.
        Tubo(0,0,.373f,1.013f,.049f,.052f,Mat.Ferro,1.25f,22,true);
        Tubo(0,-.074f,.441f,.951f,.034f,.034f,Mat.Metal,1,16,true);
        Tubo(0,0,.941f,1.026f,.054f,.056f,Mat.Negro,1.34f,16,true);
        Tubo(0,0,.951f,.981f,.056f,.058f,Mat.Ferro,1.23f,16,true);
        Block(0,.046f,.71f,.021f,.012f,.51f,Mat.Negro,1.2f,Mat.Ferro);
        Block(0,.057f,.966f,.012f,.016f,.038f,Mat.Ferro,1.13f);
        Block(0,.071f,.959f,.009f,.006f,.012f,Mat.Brasa);
        for(int i=0;i<4;i++){
            Tubo(0,0,.476f+i*.014f,.485f+i*.014f,.054f,.057f,Mat.Negro,1.23f,16,true);
        }
        float z=.683f-.164f*pump;
        Tubo(0,-.071f,z-.119f,z+.16f,.076f,.068f,Mat.Cobre,.92f,12);
        for(int k=0;k<11;k++){
            float u=z-.098f+k*.021f;
            Tubo(0,-.066f,u,u+.012f,.08f,.069f,Mat.Cobre,(k%3==0?.97f:1.28f),14);
        }
        Mao(z);
        Tubo(0,-.012f,.161f,.464f,.073f,.083f,Mat.Ferro,1.31f,16,true);
        Tubo(0,-.01f,.399f,.423f,.076f,.084f,Mat.Negro,1.15f,16,true);
        Block(0,.066f,.303f,.084f,.009f,.184f,Mat.Ferro,1.18f);
        for(int i=0;i<6;i++)Block(0,.075f,.308f-i*.011f,.069f,.003f,.006f,Mat.Negro,.89f);
        foreach(int s in new[]{-1,1}){
            Block(s*.046f,.054f,.32f,.011f,.013f,.18f,Mat.Negro,1.4f,Mat.Metal);
            Block(s*.022f,.075f,.336f,.008f,.002f,.01f,Mat.Cobre,1.5f);
            Block(s*.041f,.029f,.673f,.008f,.009f,.257f,Mat.Metal,1.37f);
        }
        Block(0,.076f,.367f,.071f,.013f,.026f,Mat.Negro,1f,Mat.Metal);
        foreach(int s in new[]{-1,1}){
            Block(.03f*s,.083f,.366f,.014f,.022f,.027f,Mat.Negro,1.76f,Mat.Metal);
            Block(.03f*s,.093f,.351f,.005f,.006f,.005f,Mat.Brasa);
        }
        Block(.068f,.006f,.314f,.023f,.038f,.151f,Mat.Negro,1);
        Block(.057f,.033f,.37f-.055f*pump,.029f,.014f,.05f,Mat.Metal,1.15f);
        for(int i=0;i<3;i++){
            float x=.08f+i*.015f;
            Tubo(x,-.018f,.272f,.38f,.012f,.016f,Mat.Caldeira,1.5f,10);
            Tubo(x,-.018f,.296f,.311f,.013f,.017f,Mat.Cobre,1.4f,10,true);
        }
    }
    void Canhao(){
        float pulse=F(.17f,.01f,energyAge);
        Tubo(0,0,.233f,.887f,.079f,.071f,Mat.Ferro,1.04f,12,true);
        Tubo(0,0,.747f,.895f,.1f,.087f,Mat.Negro,1.19f,12,true);
        Tubo(0,0,.851f,.899f,.111f,.099f,Mat.Cobre,1.08f,12,true);
        Tubo(0,0,.73f,.768f,.102f,.093f,Mat.Ferro,1.38f,12,true);
        for(int j=0;j<6;j++){
            float z=.43f+j*.047f-.014f*pulse;
            Tubo(0,0,z,z+.034f,.092f,.088f,Mat.Celeste,1.22f,12);
            Tubo(0,0,z-.01f,z+.012f,.098f,.094f,Mat.Ferro,1.23f,12,true);
        }
        foreach(int s in new[]{-1,1}){
            Tubo(.107f*s,.002f,.305f,.702f,.039f,.046f,Mat.Metal,1.11f,10,true);
            Tubo(.107f*s,.002f,.507f,.629f,.042f,.048f,Mat.Cobre,1.45f,10,true);
            Block(s*.104f,.047f,.414f,.021f,.012f,.153f,Mat.Celeste);
            Block(s*.091f,.061f,.75f,.032f,.037f,.166f,Mat.Negro,1,Mat.Cobre);
            Block(s*.091f,.083f,.664f,.009f,.009f,.017f,Mat.Gelo);
        }
        Tubo(0,0,.218f,.414f,.129f,.092f,Mat.Ferro,1.3f,10,true);
        Block(0,.089f,.32f,.11f,.017f,.126f,Mat.Negro);
        for(int j=0;j<5;j++)Block(0,.106f,.275f+j*.021f,.079f,.002f,.011f,
            cell*5<=(4-j)*40?Mat.Ferro:Mat.Celeste);
        Mao(.56f);
    }
}
