// Cenário autoral em três setores. A saída da fortaleza coincide com a primeira sala.
sealed partial class Filme {
    void Mundo(){
        if(pos.Z<30)Usina(0,0,t);
        if(pos.Z<55)Ponte();
        if(pos.Z>13&&pos.Z<58)Fundicao();
        if(pos.Z>28)Templo();
        if(pos.Z>47)Usina(16,70,t-36);
    }
    void Lampada(float x,float y,float z,float w,float d,Mat m=Mat.Gelo){
        Block(x,y,z,w+.14f,.16f,d+.14f,Mat.Negro);
        Block(x,y-.05f,z,w,.071f,d,m);
        Lamp(new(x,y-.08f,z),Max(w,d)*.78f,m==Mat.Alerta?0xff280a:0xc2ecff,.215f);
    }
    void Coluna(float x,float z,float y,float h,float w,Mat m,Mat faixa){
        Block(x,y,z,w,h,w,m,.97f);
        foreach(var k in new[]{0f,h-.28f}){
            Block(x,y+k,z,w+.22f,.28f,w+.22f,Mat.Negro);
            Block(x,y+k+.08f,z,w+.23f,.096f,w+.23f,faixa,1.08f);
        }
    }
    void Porta(float x,float z,float baseY,float open,bool gold=false){
        float width=4.2f,h=3.85f;
        Mat door=gold?Mat.Sol:Mat.Pressao, jamb=gold?Mat.Cobre:Mat.Metal;
        foreach(float side in new[]{-1f,1f}){
            Block(x+side*2.35f,baseY,z,.55f,h+.33f,.92f,jamb,.74f);
            Block(x+side*2.34f,baseY+.24f,z-.48f,.23f,h-.5f,.07f,Mat.Negro);
            for(int i=0;i<5;i++){
                var m=gold?Mat.Brasa:open>.01f?Mat.Lima:Mat.Alerta;
                Block(x+side*2.34f,baseY+.49f+i*.585f,z-.52f,.148f,.36f,.04f,m);
            }
            Lamp(new(x+side*2.34f,baseY+2,z-.62f),1.25f,gold?0xff9a0b:open>.01f?0x97ff14:0xff2b0f,.26f);
        }
        Block(x,baseY+h,z,width+1.6f,.65f,1.02f,gold?Mat.Tijolo:Mat.Ferro,.82f);
        if(!gold)Block(x,baseY+h+.09f,z-.53f,4.7f,.32f,.06f,Mat.Faixa,.95f);
        else Block(x,baseY+h+.12f,z-.53f,4.2f,.15f,.08f,Mat.Cobre);
        Block(x,baseY+h*open,z,width,h,.28f,door,1.16f);
        Block(x,baseY+h*open,z,width,.145f,.32f,Mat.Negro,1);
        Block(x,baseY+h*open+.15f,z,width,.075f,.33f,jamb,1.17f);
        Slab(x-2.1f,z-.45f,x+2.1f,z+.45f,baseY+.012f,Mat.Grelha,1,3,1);
    }
    void Usina(float x,float z,float local) {
        Slab(x-5.8f,z-6.02f,x+5.8f,z+19.2f,0,Mat.Aco,.94f,3,7);
        Slab(x-5.8f,z-6.02f,x+5.8f,z+19,4.94f,Mat.Teto,.75f,5,10);
        Slab(x-.87f,z-6,x+.87f,z+17.9f,.004f,Mat.Grelha,.78f,1,13);
        foreach(int s in new[]{-1,1}){
            float outer=x+s*5.8f;
            for(int i=0;i<6;i++){
                float b=z-6+i*4;
                Mat m=i switch {0=>Mat.Tubo,1=>Mat.Vent,2=>Mat.Painel,3=>Mat.Acido,4=>Mat.Tubo,_=>Mat.Verde};
                Wall(outer,b,outer,b+4,0,4.95f,m,.96f,1,1);
                Block(outer-s*.25f,0,b+.1f,.77f,4.95f,.48f,Mat.Ferro,.65f);
                Block(outer-s*.61f,.9f,b+.1f,.125f,2.7f,.12f,i%2==0?Mat.Celeste:Mat.Alerta);
                Block(outer-s*.21f,0,b+2,.5f,.45f,4,Mat.Vedacao,.6f);
            }
            float dx=x+s*1.03f;
            Slab(dx-.07f,z-6,dx+.07f,z+17.93f,.007f,Mat.Faixa,.9f,1,16);
            Block(x+s*4.02f,0,z+18.28f,3.98f,6,.86f,Mat.Verde,.93f);
            Wall(x+s*2.68f,z+17.825f,x+s*5.56f,z+17.825f,.52f,3.75f,s<0?Mat.Painel:Mat.Tubo,1.01f);
            Block(x+s*4.03f,0,z-5.74f,3.92f,6,.65f,Mat.Vent,.9f);
            for(int i=0;i<4;i++){
                float b=z-1.6f+i*5.3f;
                Coluna(x+s*3.93f,b,0,4.92f,.69f,Mat.Verde,Mat.Metal);
                Block(x+s*3.93f,.51f,b-.368f,.41f,3.92f,.1f,Mat.Vedacao,.64f);
                Block(x+s*3.93f,2.36f,b-.44f,.13f,1.64f,.076f,Mat.Celeste,1.17f);
                Lamp(new(x+s*3.93f,3.19f,b-.54f),1.1f,0x04c9ff,.25f);
                Block(x+s*3.91f,4.12f,b+2.61f,.75f,.81f,5.3f,Mat.Tubo,.68f);
                if(s>0)Block(x,4.49f,b,8.29f,.45f,.72f,Mat.Ferro,.77f);
            }
        }
        for(int i=0;i<5;i++){
            float b=z-2.3f+4.4f*i;
            Lampada(x,4.23f,b,2.7f,.38f);
            Lampada(x,4.23f,b+.53f,2.7f,.18f);
        }
        Block(x,3.99f,z+18.1f,5.55f,2,.61f,Mat.Aco);
        Porta(x,z+18,0,F(5.58f,6.53f,local));
        Block(x-2.99f,0,z+6.02f,1.55f,1.44f,1.64f,Mat.Caixa);
        Block(x-3.32f,1.44f,z+6.02f,.95f,.95f,.95f,Mat.Caixa);
        Block(x+3.26f,0,z+13.21f,1.51f,1.5f,1.46f,Mat.Caixa);
        Block(x-3.43f,0,z+16.07f,1.83f,1.83f,1.83f,Mat.Vent);
        for(int k=0;k<2;k++)Barril(new(x+2.59f+k*.82f,0,z+4.1f-k),false);
    }
    void Barril(V o,bool red){
        int n=12;
        float r=.45f;
        for(int i=0;i<n;i++){
            float a=Tau*i/n,b=Tau*(i+1)/n;
            float x0=o.X+r*Cos(a),z0=o.Z+r*Sin(a),x1=o.X+r*Cos(b),z1=o.Z+r*Sin(b);
            float l=.84f-.35f*Sin(a*1.02f);
            Wall(x0,z0,x1,z1,o.Y,o.Y+1.16f,red?Mat.Caldeira:Mat.Verde,l);
            foreach(float h in new[]{.02f,.97f,1.14f})Wall(x0,z0,x1,z1,o.Y+h,o.Y+h+.045f,Mat.Ferro,l*1.45f);
            Quad(new(x0,o.Y+1.18f,z0),new(x1,o.Y+1.18f,z1),o+V.UnitY*1.18f,o+V.UnitY*1.18f,red?Mat.Negro:Mat.Veneno,1.1f);
        }
        if(red){
            Wall(o.X-.18f,o.Z-.46f,o.X+.18f,o.Z-.46f,o.Y+.37f,o.Y+.72f,Mat.Caveira,1.67f);
        } else Lamp(o+V.UnitY*1.25f,.75f,0x73ff1d,.36f);
    }
    static float Chao(float z){
        if(z<19)return 0;
        if(z<22)return ClampStep(z-19);
        if(z<43)return 1.2f;
        if(z<46)return 1.2f-ClampStep(z-43);
        return 0;
        static float ClampStep(float v)=>Math.Clamp(Floor(v*2)+1,0,6)*.2f;
    }
    void Ponte(){
        // Bacia e passarela central
        Slab(-13,18,14,44,-.67f,Mat.Veneno,1,9,10);
        for(int i=0;i<6;i++){
            Box(-2.39f,19+.5f*i,2.39f,19.5f+.5f*i,-.69f,.2f*(i+1),Mat.Ferro,1,2,1,Mat.Aco);
            Wall(-2.38f,18.994f+.5f*i,2.38f,18.994f+.5f*i,.2f*i,.2f*i+.08f,Mat.Faixa,1.11f,5);
        }
        Box(-2.38f,22,2.38f,32.1f,-.78f,1.2f,Mat.Laje,.83f,2,1,Mat.Aco);
        Slab(-1.83f,22,1.83f,32.15f,1.209f,Mat.Piso,1.15f,3,8);
        for(int s=-1;s<=1;s+=2){
            Slab(s*2.19f-.17f,22,s*2.19f+.17f,32.1f,1.213f,Mat.Faixa,1.15f,1,11);
            for(int i=0;i<3;i++){
                float z=22.54f+i*4.25f;
                Block(s*2.35f,1.18f,z,.3f,.62f,.35f,Mat.Ferro);
                Block(s*2.35f,1.79f,z,.35f,.1f,.38f,Mat.Lima);
                Lamp(new(s*2.35f,1.95f,z),.98f,0x8dff09,.47f);
            }
            // Outras margens, com condutos virados para a bacia
            Block(s*9.5f,-.9f,s>0?25.22f:28.5f,3.25f,2.4f,s>0?13.26f:19.8f,Mat.Laje,.84f);
            for(int i=0;i<5;i++){
                if(s>0&&i>=3)continue;
                float b=19.5f+4.78f*i;
                Block(s*10.4f,-.85f,b,3.32f,3.5f+R(i+s)*1.3f,3.52f,i%2==0?Mat.Acido:Mat.Tubo,.94f);
                if(i==1||i==3){
                    Coluna(s*10.4f,b,0,8.4f,2.16f,Mat.Tijolo,Mat.Metal);
                    Block(s*10.4f,7.77f,b,2.34f,.23f,2.34f,Mat.Brasa,1.05f);
                    for(int j=0;j<3;j++)Block(s*10.4f+.55f*(j-1),8.36f,b,.37f,1.51f,.54f,Mat.Ferro);
                }
            }
        }
        Box(-8.14f,27.34f,-3.85f,33.4f,-.85f,1.73f,Mat.Vent,1,2,1,Mat.Aco);
        Box(-5.4f,32,8.16f,40.5f,-.9f,1.2f,Mat.Laje,.95f,5,1,Mat.Aco);
        Box(-10,39.6f,8,41.6f,-.85f,4.9f,Mat.Tijolo,.84f,4,1);
        for(int i=0;i<4;i++){
            float x=-8+i*4.65f;
            Coluna(x,39.31f,-.68f,6.38f,1.42f,Mat.Rocha,Mat.Cobre);
            if(i<3)Wall(x+.76f,39.55f,x+3.92f,39.55f,1.23f,4.84f,i==1?Mat.Caveira:Mat.Vitral,1.11f);
        }
        for(int i=0;i<5;i++)Block(-8+i*4.1f,4.77f,40,1.6f,.91f,1.1f,Mat.Tijolo);
        foreach(int s in new[]{-1,1}){
            Block(7.5f,1.2f,36+s*3.86f,1.34f,5.36f,3.66f,Mat.Laje,1);
            Block(7.45f,1.22f,36+s*2.23f,1.52f,4.11f,.41f,Mat.Ferro,.84f);
            Block(6.65f,1.56f,36+s*2.23f,.125f,3.39f,.17f,Mat.Brasa);
        }
        Block(7.5f,5.2f,36,1.44f,1.44f,4.26f,Mat.Vent,.76f);
        Wall(6.76f,33.6f,6.76f,38.4f,5.22f,5.61f,Mat.Faixa,1.12f);
    }
}
