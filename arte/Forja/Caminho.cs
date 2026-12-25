sealed partial class Filme {
    // Metros no chão e segundos. A câmera percorre um circuito, inclusive durante a emenda.
    readonly record struct Passo(float tempo,float x,float z);
    readonly Passo[] passos=[
        new(-1.1f,-.21f,-2.62f),new(0,-.35f,0),new(1,-.81f,2.4f),new(1.51f,-.55f,3.18f),
        new(2.4f,.45f,4.2f),new(3.15f,1.24f,5.74f),new(3.87f,1.05f,7.2f),new(4.5f,.06f,8.85f),
        new(5.2f,-.86f,10.43f),new(5.77f,-.85f,12.31f),new(6.15f,-.53f,13.73f),new(7.2f,.02f,18.05f),
        new(8.36f,-.24f,21.98f),new(8.93f,.33f,23.86f),new(9.6f,.68f,24.88f),
        new(10.4f,-.57f,26.01f),new(10.91f,-.74f,27.06f),new(12,.77f,29.4f),new(12.94f,.65f,33.04f),
        new(13.34f,1.17f,34.41f),new(14.07f,3.43f,35.88f),new(14.91f,6.37f,35.92f),
        new(15.73f,9.63f,36.73f),new(16.57f,12.35f,36.12f),new(17.07f,14.61f,37.44f),
        new(17.46f,15.67f,39.01f),new(18.67f,16.32f,43.25f),new(19.73f,16.79f,46.24f),
        new(20.3f,16.23f,47.02f),new(21,15.67f,48.38f),new(21.54f,14.8f,49.35f),new(22.27f,14.86f,51.85f),
        new(23.53f,16,54.1f),new(24.72f,17.66f,54.42f),new(25.47f,18.25f,54.66f),
        new(26.63f,16.58f,53.79f),new(27.93f,13.55f,53.23f),new(28.58f,13.27f,53.88f),new(29.33f,14.61f,54.2f),
        new(30.2f,16.73f,54.49f),new(30.86f,16.13f,55.55f),new(31.35f,15.06f,56.82f),
        new(32.04f,14.84f,59.42f),new(32.78f,16.16f,61.65f),new(33.55f,16.21f,64.57f),new(34.9f,15.79f,67.38f),
        new(36,15.65f,70),new(37,15.19f,72.4f)];
    P Rota(float tempo) {
        int i=1;
        while(i<passos.Length-3 && passos[i+1].tempo<tempo)i++;
        var a=passos[i-1];var b=passos[i];var c=passos[i+1];var d=passos[i+2];
        float f=T(b.tempo,c.tempo,tempo),dur=c.tempo-b.tempo;
        float interp(float w,float x,float y,float z){
            float dx=(y-w)*dur/(c.tempo-a.tempo),dy=(z-x)*dur/(d.tempo-b.tempo);
            return x+f*(dx+f*(3*(y-x)-2*dx-dy+f*(2*(x-y)+dx+dy)));
        }
        return new(interp(a.x,b.x,c.x,d.x),interp(a.z,b.z,c.z,d.z));
    }
    readonly List<(float tempo, float yaw,float pitch)> olhar=new();
    static float Bearing(P o,P target)=>Atan2(target.X-o.X,target.Y-o.Y);
    void Marcas(){
        void A(float tempo,float a,float pitch=0)=>olhar.Add((tempo,a,pitch));
        void Alvo(float tempo,float x,float z,float pitch=0)=>A(tempo,Bearing(Rota(tempo),new(x,z)),pitch);
        A(0,-.074f,-1);
        Alvo(1,-1.12f,5.63f);A(1.3f,-.08f,2);A(1.89f,.265f,-5);
        Alvo(2.4f,2.18f,7.02f);A(2.7f,.45f,0);A(3.08f,-.19f,-2);
        Alvo(3.8667f,-.94f,9.96f,-22);A(4.12f,-.48f,-13);A(4.66f,.11f,-2);
        Alvo(5.2f,.82f,13.54f,-29);A(5.58f,.36f,-17);A(6.21f,.14f,3);A(7.16f,-.016f,8);
        A(7.97f,.039f,21);A(8.27f,-.1f,13);Alvo(8.9333f,-4.45f,27.75f,9);
        A(9.19f,-.865f,5);A(9.83f,-.06f,1);Alvo(10.4f,.47f,28.96f,-19);
        A(10.63f,.285f,-17);A(11.25f,-.135f,-1);Alvo(12,1.53f,33.53f,-27);
        A(12.35f,.2f,-18);A(12.86f,.11f,-6);A(13.34f,.855f,-3);A(13.72f,1.408f,-2);
        Alvo(14.0667f,7.5f,35.88f);A(14.38f,1.58f,4);A(14.98f,1.38f,-7);
        Alvo(15.7333f,12.4f,35.54f,-20);A(16.02f,1.865f,-14);A(16.5f,1.045f,-7);
        A(16.98f,.385f,-3);A(17.49f,.048f,7);A(18.26f,-.065f,1);A(18.77f,.04f,-11);
        Alvo(19.7333f,13.87f,49.12f,-3);A(19.98f,-.701f,-2);A(20.49f,.156f,5);
        Alvo(21,18,51.58f);A(21.29f,.512f,-4);A(21.72f,.053f,-24);A(22.22f,-.05f,-7);
        A(22.96f,.32f,-9);Alvo(23.5333f,17.33f,57.22f,-18);A(23.78f,.248f,-7);A(24.22f,-.474f,2);
        Alvo(24.7333f,13.5f,57.23f);A(24.96f,-.87f,7);A(25.56f,-.313f,10);
        A(26.33f,-.16f,15);A(27.09f,.084f,17);A(28.29f,.4f,15);
        A(29.12f,.25f,19);A(30.2f,-.12f,16);A(30.79f,-.04f,-6);
        A(31.33f,.175f,-22);A(31.98f,.264f,-8);A(32.8f,-.036f,7);A(33.48f,-.118f,4);
        A(34.23f,.044f,-4);A(35.25f,-.127f,1);A(36,-.074f,-1);
    }
    void Camera(){
        P a=Rota(t);
        float chao=t<15?1.2f*F(18.75f,22.17f,a.Y):t<19.92f?1.2f*F(46.1f,42.71f,a.Y):0;
        passo=t*Tau*2;
        float bob=.042f*Sin(passo*1.5f-.86f)+.011f*Sin(passo*3);
        pos=new(a.X,chao+1.53f+bob,a.Y);
        int i=1;
        while(i<olhar.Count-1 && olhar[i].tempo<t)i++;
        var l=olhar[i-1];var n=olhar[i];
        float f=F(l.tempo,n.tempo,t);
        angle=L(l.yaw,n.yaw,f);
        hz=182+L(l.pitch,n.pitch,f)+1.2f*Sin(passo*.75f);
        focal=237;
        CombateCamera();
    }
    float passo;
}
