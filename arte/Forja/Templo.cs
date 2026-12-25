sealed partial class Filme {
    void Fundicao(){
        Slab(7.43f,31.8f,20.23f,42.33f,1.20f,Mat.Aco,.94f,4,3);
        Slab(7.43f,31.8f,20.23f,42.33f,6.17f,Mat.Teto,.68f,6,5);
        Wall(7.45f,31.89f,20.21f,31.89f,1.19f,6.3f,Mat.Tubo,.78f,4);
        Wall(20.24f,31.8f,20.24f,42.41f,1.19f,6.3f,Mat.Tijolo,.9f,3,1);
        Block(20.02f,2f,36,.55f,3.8f,4.27f,Mat.Painel,1.11f);
        for(int i=0;i<4;i++){
            float x=8.87f+i*3.23f;
            Coluna(x,32.72f,1.2f,4.92f,1.12f,Mat.Ferro,Mat.Cobre);
            Lampada(x,5.74f,36.16f,.48f,3.3f,i%2==0?Mat.Alerta:Mat.Gelo);
            Block(x,5.93f,36,.85f,.23f,8,Mat.Negro);
        }
        Block(10.43f,1.17f,41.08f,6.92f,5.2f,2.1f,Mat.Verde,.93f);
        Wall(7,40,13.55f,40,1.3f,5.8f,Mat.Vent,.93f,2);
        Block(19.32f,1.18f,42,2.41f,5.28f,1.21f,Mat.Painel,1);
        for(int i=0;i<2;i++)Block(17.94f,1.2f+1.6f*i,33.64f,1.56f,1.60f,1.56f,Mat.Caixa,1.2f);
        Block(16,5.22f,42,5.4f,1.05f,.85f,Mat.Ferro);
        Porta(16,42,1.2f,F(16.36f,17.38f,t),true);
        Slab(9,35,16,37,1.214f,Mat.Grelha,1.25f,4,1);
        Slab(15,37,17,42,1.215f,Mat.Grelha,1.23f,1,3);
        Wall(19.727f,34.41f,19.727f,37.58f,1.32f,1.66f,Mat.Faixa,1.13f);
    }
    void Tocha(float x,float z,float y){
        Block(x,y,z,.29f,1.72f,.29f,Mat.Cobre,.71f);
        Block(x,y+.03f,z,.48f,.17f,.48f,Mat.Ferro);
        Block(x,y+1.49f,z,.55f,.29f,.55f,Mat.Negro);
        Block(x,y+1.67f,z,.57f,.055f,.57f,Mat.Cobre,1.35f);
        float b=t*11+x+z;
        Lamp(new(x,y+2.06f,z),1.69f,0xff6909,.86f+.12f*Sin(b));
        for(int i=-2;i<=2;i++){
            float q=.61f-.132f*Abs(i)+.126f*Sin(1.7f*b+i*8);
            Block(x+.089f*i,y+1.77f,z,.106f,q,.18f,Mat.Brasa);
            Block(x+.09f*i+.05f*Sin(b+i),y+1.77f+q,z,.07f,.13f+.09f*Sin(b*2+i),.16f,Mat.Alerta);
            Block(x+.087f*i,y+1.767f,z-.102f,.06f,q*.68f,.06f,Mat.Gelo,1);
        }
    }
    void Arco(float x,float z,float baseY,float half,float height,float rise,float deep,Mat m){
        // Arquivoltas em aduelas, com as duas faces e o intradorso.
        float y=baseY+height;
        int n=16;
        for(int i=0;i<n;i++){
            V posicao(int k,float dw,float h,float depth){
                float a=k*PI/n;
                return new V(x+(half+dw)*Cos(a),y+(rise+h)*Sin(a),z+depth);
            }
            float l=.69f+.31f*R(i+53);
            V a=posicao(i,0,0,0),b=posicao(i+1,0,0,0);
            V ext=V.UnitZ*deep;
            Quad(posicao(i,.48f,.59f,0),posicao(i+1,.48f,.59f,0),b,a,m,l);
            Quad(a,b,b+ext,a+ext,m,l*.62f);
            Quad(a,b,posicao(i+1,-.078f,-.095f,-.021f),posicao(i,-.078f,-.095f,-.021f),Mat.Cobre,l*1.14f);
        }
    }
    void Templo(){
        Block(16,0,42.56f,5.68f,1.2f,1.06f,Mat.Pedra);
        for(int i=0;i<6;i++)Box(13.13f,43+i*.5f,18.87f,43.5f+.5f*i,-.75f,.2f*(5-i),Mat.Tijolo,.91f,2,1,Mat.Pedra);
        Slab(3.71f,42,28.28f,65,-.95f,Mat.Lava,1.12f,9,10);
        Box(11.45f,46,20.55f,54.1f,-1,0,Mat.Tijolo,.96f,4,1,Mat.Pedra);
        Box(8.39f,54,23.61f,62.12f,-1,0,Mat.Tijolo,.87f,6,1,Mat.Pedra);
        Box(12.54f,62,19.46f,64.7f,-1,0,Mat.Tijolo,.97f,3,1,Mat.Pedra);
        Slab(14.86f,45.99f,17.14f,64.01f,.009f,Mat.Tijolo,.9f,1,9);
        foreach(int s in new[]{-1,1}){
            float axis=16+s*11.85f;
            Wall(axis,41,axis,65,-1,7,Mat.Tijolo,.84f,5,2);
            Block(16+s*7.37f,-1,42.4f,9.3f,7.4f,.78f,Mat.Rocha,.95f,2);
            for(int j=0;j<4;j++){
                float b=44.6f+j*5.6f;
                Wall(axis-s*.026f,b-2,axis-s*.026f,b+2,.65f,6.4f,Mat.Vitral,1.25f);
                Coluna(axis-s*.39f,b+2.8f,-1,9.09f,1.29f,Mat.Rocha,Mat.Cobre);
                Block(axis-s*.39f,7.65f,b+2.8f,1.66f,.32f,1.66f,Mat.Cobre,.93f);
                Block(axis-s*.39f,7.9f,b+2.8f,1.08f,1.06f,1.08f,Mat.Rocha);
                Lamp(new(axis-s*.8f,3.2f,b),2.3f,0xff6313,.3f);
            }
            Coluna(16+s*4.49f,46.6f,-.99f,6,1.08f,Mat.Tijolo,Mat.Cobre);
            Coluna(16+s*7.08f,55.23f,-.99f,7.3f,1.56f,Mat.Rocha,Mat.Cobre);
            Block(16+s*7.08f,2.75f,54.41f,1.32f,1.53f,.21f,Mat.Caveira,1.3f);
            Block(16+s*7.08f,4.56f,55.23f,1.9f,.19f,1.87f,Mat.Cobre);
            Tocha(16+s*3.99f,49.34f,0);
            Tocha(16+s*6.13f,57.43f,0);
            Tocha(16+s*3.24f,61.88f,0);
            Block(16+s*7.34f,-1,64.29f,10.55f,8.41f,1.15f,Mat.Tijolo,1,3,2);
            Coluna(16+s*3.61f,63.26f,-1,7,.95f,Mat.Rocha,Mat.Cobre);
            Wall(16+s*4.55f,63.67f,16+s*7.1f,63.67f,1.22f,5.82f,Mat.Vitral,1.3f);
            Wall(16+s*7.9f,63.67f,16+s*10.99f,63.67f,1.32f,5.92f,Mat.Vitral,1.3f);
            for(int k=0;k<4;k++)Block(16+s*(2+3*k),7.29f,64.03f,1.54f,.98f,1.2f,Mat.Tijolo,.84f);
        }
        Arco(16,46,0,4.04f,4.85f,2.61f,.9f,Mat.Rocha);
        Arco(16,62.89f,0,3.19f,4.87f,2.13f,.61f,Mat.Pedra);
        Block(16,3.89f,64,5.68f,4.6f,1.02f,Mat.Tijolo,.87f);
        Block(16,4.51f,63.46f,2.82f,2.9f,.24f,Mat.Caveira,1.37f);
        Porta(16,64,0,F(31.27f,32.34f,t),true);
    }
}
