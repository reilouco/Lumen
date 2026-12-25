// O painel fica dentro da área útil de um visor circular de 400 px. Letreiros em pixels próprios.
sealed partial class Filme{
    readonly Dictionary<char,string> letras=new() {
        ['A']="010101111101101",['B']="110101110101110",['C']="111100100100111",['D']="110101101101110",
        ['E']="111100110100111",['F']="111100110100100",['G']="111100101101111",['H']="101101111101101",
        ['I']="111010010010111",['K']="101101110101101",['L']="100100100100111",['M']="101111111101101",
        ['N']="101111111111101",['O']="111101101101111",['P']="111101111100100",['R']="110101110101101",
        ['S']="111100111001111",['T']="111010010010010",['U']="101101101101111",['V']="101101101101010",
        ['X']="101101010101101",['0']="111101101101111",['1']="010110010010111",['2']="111001111100111",
        ['3']="111001111001111",['4']="101101111001001",['5']="111100111001111",['6']="111100111101111",
        ['7']="111001010010010",['8']="111101111101111",['9']="111101111001111",['%']="101001010100101",
        [' ']="000000000000000"
    };
    readonly string[][] digitos=[
        ["01110","11011","11011","11011","11011","11011","01110"],
        ["00110","01110","10110","00110","00110","00110","01111"],
        ["01110","11011","00011","00110","01100","11000","11111"],
        ["11110","00011","00011","01110","00011","00011","11110"],
        ["00011","00111","01111","11011","11111","00011","00011"],
        ["11111","11000","11000","11110","00011","11011","01110"],
        ["01110","11000","11000","11110","11011","11011","01110"],
        ["11111","00011","00110","00110","01100","01100","01100"],
        ["01110","11011","11011","01110","11011","11011","01110"],
        ["01110","11011","11011","01111","00011","00011","01110"]
    ];
    void Pix(int x,int y,int c){
        if((uint)x>=200||(uint)y>=200)return;
        int i=x*2+N*2*y;
        film[i]=film[i+1]=film[i+N]=film[i+N+1]=c&0xffffff;
    }
    void Rect(int x,int y,int w,int h,int c){
        for(int i=0;i<w;i++)for(int j=0;j<h;j++)Pix(x+i,y+j,c);
    }
    void Caixa(int l,int top,int w,int h,int hi,int lo,int middle){
        Rect(l,top,w,h,lo);
        Rect(l,top,w-1,h-1,hi);
        Rect(l+1,top+1,w-2,h-2,middle);
    }
    void Letra(string s,int mx,int top,int c,int shade=0x100b0b){
        int l=mx-s.Length*2;
        for(int b=1;b>=0;b--){
            for(int j=0;j<s.Length;j++)for(int i=0;i<15;i++){
                if(letras[s[j]][i]=='1')Pix(l+j*4+i%3+b,top+i/3+b,b==1?shade:c);
            }
        }
    }
    void Numero(int v,int center,int top,bool energy=false){
        string s=v.ToString("00");int left=center-6*s.Length+1;
        for(int b=1;b>=0;b--)for(int k=0;k<s.Length;k++){
            var digit=digitos[s[k]-'0'];
            for(int i=0;i<14;i++)for(int j=0;j<10;j++){
                if(digit[i/2][j/2]=='0')continue;
                bool shine=j==0||j%2==0&&digit[i/2][j/2-1]=='0';
                int color=energy?Mix(0x9fffff,0x2592d8,i/14f):Mix(0xff5d2f,0xcf0d0a,i/14f);
                if(shine||i==0)color=energy?0xe8feff:0xff9b58;
                if(i==13)color=energy?0x2a97bc:0x9b1608;
                Pix(left+k*12+j+b,top+i+b,b==1?0x070507:color);
            }
        }
    }
    void CorTela(){
        if(damage+boost+recover<.005f)return;
        for(int y=0;y<200;y++)for(int x=0;x<200;x++){
            float r=((x-100)*(x-100)+(y-100)*(y-100))*.0001f;
            float a=.119f+.325f*r;
            int c=film[y*2*N+x*2];
            if(damage>0)c=Mix(c,0xe01200,damage*a);
            if(boost>0)c=Mais(c,0x2dcdfa,boost*a*.71f);
            if(recover>0)c=Mais(c,0xfebe4c,recover*a*.64f);
            Pix(x,y,c);
        }
    }
    void Painel(){
        CorTela();
        if(limpo)return;
        int top=160;
        for(int y=top;y<200;y++)for(int x=0;x<200;x++){
            int tex=wall[(int)Mat.Aco][((y+15)&127)*128+(x&127)];
            Pix(x,y,Luz(Mix(tex,0x65605f,.4f),y>187?.61f:.87f));
        }
        Rect(0,top,200,1,0x0c090a);
        Rect(0,top+1,200,1,0xaba9a4);
        Rect(0,top+2,200,1,0x625b55);
        Rect(0,top+27,200,2,0x171820);
        Rect(0,top+29,200,1,0x717271);
        for(int j=0;j<2;j++){
            int x=j==0?25:160;
            Caixa(x-9,top+2,33,24,0x1b1715,0xaaa19a,0x3c3934);
            for(int i=0;i<6;i++)Caixa(x-6,top+4+i*3,27,3,0x1d1b19,0x57524c,0x121314);
            int l=j==0?46:115;
            Caixa(l,top+2,39,23,0xa39a8b,0x251e1c,0x595450);
            Caixa(l+1,top+3,37,17,0x332220,0x897d6a,0x271815);
            Rect(l+1,top+19,37,6,0x46413c);
            for(int k=0;k<8;k++){
                int dx=(j==0?58:115)+k*3;
                Rect(dx,top+26,2,1,k*13<life?0xffbd3b:0x392c1b);
            }
        }
        for(int j=0;j<3;j++){
            int x=35+j*3;
            Rect(x,166,2,8,azul?0x37deff:0xd34121);
            Rect(x,164,2,3,azul?0xd4faff:0xffce6f);
            Rect(x,173,2,1,0xffac27);
        }
        Rect(157,166,9,3,0xdd260b);Rect(160,163,3,9,0xff3920);
        Rect(157,166,9,1,0xff9577);Rect(160,163,3,1,0xffac86);
        Numero(azul?cell:ammo,66,164,azul);
        Numero(life,134,164);
        Letra(azul?"CEL":"MUN",68,180,0xfadca1);
        Letra("VIDA",132,180,0xffe6bc);
        Caixa(84,top-2,32,34,0x110e0d,0x1a1618,0x736356);
        Caixa(85,top-1,30,31,0xbcb2a2,0x39291b,0x241914);
        Caixa(86,top,28,29,0x1f1917,0x9f9082,0x241b1e);
        int frame=0;
        float glance=Sin(Tau*t*13/36);
        if(glance<-.51f)frame=1;
        if(glance>.51f)frame=2;
        if(life<90)frame+=6;
        if(lastShot<.31f||azul&&energyAge<.23f)frame=3;
        if(boost>.18f||recover>.37f||t>30.28f&&t<31.45f)frame=4;
        if(damage>.28f)frame=5;
        Mapa face=faces[frame];
        for(int y=0;y<27;y++)for(int x=0;x<27;x++){
            int c=face.tex[x+face.w*y];
            int rgb=Luz(c,1.14f+flare*.27f);
            if(damage>.13f)rgb=Mais(rgb,0xff2200,damage*.28f);
            Pix(87+x,161+y,rgb);
        }
        for(int i=0;i<7;i++)Caixa(84+i*5,192,4,3,0x191618,0x716962,0x09090d);
        foreach(int x in new[]{47,80,116,150})Caixa(x,161,3,3,0xcebfad,0x171412,0x52443b);
    }
    bool limpo;
}
