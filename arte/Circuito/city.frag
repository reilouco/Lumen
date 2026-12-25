// Circuito · cena original em perspectiva, sem texturas ou recursos externos.
uniform vec2 sizePx;
uniform float clockTime;
out vec4 frag;
const float pi=3.14159265;
float sat(float v){return clamp(v,0.,1.);}
float hash(vec2 p){
    vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float noise(vec2 p){
    vec2 k=floor(p),a=fract(p);
    a=a*a*(3.-2.*a);
    return mix(mix(hash(k),hash(k+vec2(1,0)),a.x),
               mix(hash(k+vec2(0,1)),hash(k+1.),a.x),a.y);
}
float sdBox(vec2 p,vec2 b){
    vec2 q=abs(p)-b;
    return length(max(q,0.))+min(max(q.x,q.y),0.);
}
float edge(float d){return 1.-smoothstep(-.7/sizePx.y,.7/sizePx.y,d);}
float glow(float d,float w){return w/(abs(d)+w);}
float track(float d,float w){return 1.-smoothstep(w,w*1.24,abs(d));}
vec3 sky(vec2 p,float t,vec3 sun,vec3 skyColor){
    float alt=max(.0,p.y);
    vec3 col=mix(sun*.65+vec3(.22,.08,.08),skyColor*.17+vec3(.01,.012,.07),smoothstep(.0,.47,alt));
    float cl=noise(p*vec2(5.,21.)+vec2(t*.042,0.))*.65+noise(p*vec2(16.,35.)-t*.047)*.35;
    col*=.52+.92*smoothstep(.15,.83,cl);
    vec2 c=p-vec2(.17*sin(t*.71)-.085,.134+.042*cos(t*.7));
    float r=length(c);
    col+=.8*sun*exp(-r*7.);
    col=mix(col,vec3(1.,.79,.52)+sun*.6,.98*(1.-smoothstep(.077,.078,r))*step(.15,fract((c.y+.081)*108.)));
    col+=step(.997,hash(floor(p*320.)))*smoothstep(.18,.38,alt)*.7;
    return col;
}
vec3 skyline(vec2 uv,vec3 col,float t,vec3 left,vec3 right){
    for(int i=0;i<3;i++){
        float k=float(i);
        float u=uv.x*(47.-k*11.)+t*.15+k*61.;
        float id=floor(u);
        float h=.026+(.23-k*.056)*hash(vec2(id,k*11.))*(.32+smoothstep(.0,.23,abs(uv.x)));
        float x=fract(u);
        if(uv.y<h && x<.93){
            float j=hash(vec2(id,92.));
            vec2 grid=vec2(x*6.,uv.y*240.);
            float lit=step(.49,hash(floor(grid)+id));
            vec3 tint=mix(left,right,j);
            vec3 tower=tint*(.08-.025*k)+vec3(.029,.032,.066)*(1.-.33*k);
            tower+=step(.65,fract(grid.y))*step(.35,fract(grid.x))*lit*tint*.58;
            tower+=tint*2.*track((h-uv.y),.0008);
            col=tower;
        }
    }
    return col;
}
// Voitures projetées par leur distance sur la voie.
vec3 car(vec3 col,vec2 p,float z,float x,float t,vec3 paint,vec3 rim,float hero){
    vec2 v=p*z-vec2(x,-1.47);
    v.y+=.018*sin(t*16.+z);
    v.x+=v.y*.08*sin(t*1.85+z);
    vec2 q=vec2(abs(v.x),v.y);
    float r=length(vec2(q.x*.68,q.y*2.7));
    col*=1.-.8*exp(-r*r*2.);
    col+=.55*rim*exp(-r*r*2.5);
    float bodyW=1.03-.40*max(0.,q.y-.51)-.52*max(0.,q.y-.8);
    float line=max(q.x-bodyW,abs(q.y-.562)-.455);
    vec3 tire=vec3(.007,.009,.017);
    float wheel=sdBox(q-vec2(.853,.19),vec2(.152,.178));
    col=mix(col,tire,1.-smoothstep(.002,.02,wheel));
    float hatch=max(q.y-1.026+.11*q.x*q.x,abs(q.y-.762)-.258);
    float body=max(line,q.y-1.06+.23*q.x*q.x);
    vec3 base=mix(paint*.14,paint*.77,smoothstep(.19,.62,q.y));
    base*=.45+.7*step(.61,q.y)+.65*step(.81,q.x);
    base+=rim*.95*track(abs(q.x-bodyW)-.03,.024);
    base=mix(base,tire,.94*step(.024, .417-q.y-.14*q.x));
    base+=step(.774,q.x)*paint*.19;
    float glass=max(hatch,max(q.x-.824+.46*(q.y-.56),.625-q.y));
    vec3 wind=mix(vec3(.004,.012,.029),rim*.34,smoothstep(.65,1.08,q.y));
    wind+=paint*.23*track(q.y-.69-.31*q.x+.06*sin(t*3.),.023);
    base=mix(base,wind,1.-smoothstep(-.015,.002,glass));
    base+=rim*track(q.y-.60+.026*q.x,.013);
    base=mix(base,tire,step(.735,q.x)*step(.32,q.y)*step(q.y,.43));
    float brake=sdBox(q-vec2(.68,.492+.079*q.x),vec2(.29,.027));
    float lower=sdBox(q-vec2(.76,.419+.086*q.x),vec2(.18,.014));
    float bar=sdBox(q-vec2(.0,.542),vec2(.39,.012));
    base+=vec3(2.,.035,.051)*max(track(brake,.017),max(track(lower,.008),track(bar,.007)));
    base+=vec3(1.,.0,.03)*.9*exp(-max(.0,brake)*19.);
    float plate=sdBox(q-vec2(.0,.356),vec2(.216,.061));
    base=mix(base,vec3(.022,.028,.05),1.-smoothstep(.0,.015,plate));
    base+=vec3(.8,.87,1.)*float(abs(q.y-.36)<.028 && q.x<.13 && fract((q.x+.6*q.y)*32.)>.46);
    base+=vec3(.15,.92,1.)*track(length(vec2(q.x-.59,q.y-.193))-.053,.012);
    base+=rim*track(q.y-.106-.076*q.x,.009);
    col=mix(col,base,1.-smoothstep(-.005,.014,body));
    if(hero>.5) {
        float wing=sdBox(q-vec2(.01,.789-.04*q.x),vec2(1.079,.024));
        float post=sdBox(q-vec2(.69,.656),vec2(.021,.11));
        col=mix(col,tire,1.-smoothstep(.0,.012,min(wing,post)));
        col+=rim*track(q.y-.808+.04*q.x,.009)*step(q.x,1.08);
    }
    col+=vec3(1.,.008,.065)*.28*exp(-max(brake,0.)*9.);
    if(q.y<0.) col+=vec3(1.,.009,.09)*exp(-abs(q.x-.71)*5.+q.y*2.3)*.65;
    return col;
}
float digit(vec2 p,int n){
    int bits[10]=int[10](63,6,91,79,102,109,125,7,127,111);
    vec2 at[7]=vec2[7](vec2(0,1),vec2(.5,.5),vec2(.5,-.5),vec2(0,-1),vec2(-.5,-.5),vec2(-.5,.5),vec2(0,0));
    float s=4.;
    for(int j=0;j<7;j++){
        if((bits[n]&(1<<j))!=0){
            vec2 b=(j==0||j==3||j==6)?vec2(.42,.053):vec2(.053,.42);
            s=min(s,sdBox(p-at[j],b));
        }
    }
    return 1.-smoothstep(.0,.06,s);
}
vec3 dashboard(vec3 src,vec2 p,float t,float speed){
    vec3 white=vec3(.89,.97,1.),mint=vec3(.24,1.,.93);
    float w=.5*sizePx.x/sizePx.y;
    vec2 g=p-vec2(w-.161,-.355);
    if(length(g)<.15) {
        float a=atan(g.x,g.y)+2.22, r=length(g);
        if(a>=0.&&a<4.44){
            float arc=a/4.44;
            vec3 ac=arc<speed/225.?(arc>.77?vec3(1.,.22,.14):mint):vec3(.12,.2,.3);
            src=mix(src,ac,edge(abs(r-.099)-.003));
            float ticks=.7*edge(abs(r-.111)-.003)*step(.75,fract(a*10.));
            src=mix(src,white,ticks);
        }
        vec2 q=g/.027;
        q.x-=q.y*.15;
        for(int i=0;i<3;i++){
            int n=(int(speed)/(i==0?100:i==1?10:1))%10;
            src=mix(src,white,digit(q-vec2(float(i-1)*1.41,0.),n));
        }
        src=mix(src,mint,edge(sdBox(g+vec2(0,.048),vec2(.038,.002))));
    }
    vec2 v=p-vec2(-w+.164,-.358);
    if(length(v)<.117){
        src=mix(src,vec3(.017,.039,.093),.65*edge(length(v)-.106));
        src+=.45*mint*edge(abs(length(v)-.105)-.001);
        float x=v.x-.043*sin(v.y*34.+t*.73)-.14*v.y;
        float path=edge(abs(x)-.0035);
        float d=length(vec2(x,v.y+.016));
        src=mix(src,vec3(.72,.81,.94),.65*path);
        src=mix(src,mint,edge(d-.009));
    }
    vec2 bar=p-vec2(0,.454);
    float marker=sat(t/18.);
    float strip=edge(sdBox(bar,vec2(.219,.0020)));
    src=mix(src,bar.x<.438*marker-.219?mint:vec3(.22,.24,.34),strip);
    src+=white*edge(length(bar-vec2(.438*marker-.219,0.))-.0042);
    return src;
}

vec3 tint(float x){
    x=fract(x);
    return .025+1.5*pow(.5+.5*cos(6.283185*(vec3(x)+vec3(.0,.667,.333))),vec3(2.3));
}
void main(){
    float t=clockTime;
    vec2 screen=(gl_FragCoord.xy-.5*sizePx)/sizePx.y;
    float bend=.038*sin(t*1.35)+.035*sin(t*.71);
    float off=1.28*sin(t*1.58)+.82*sin(t*.8);
    float zpos=42.*t-9.*cos(t*1.6)+4.*sin(2.8*t);
    float km=153.+37.*sin(1.6*t)+19.*cos(2.8*t);
    vec2 v=screen-vec2(bend,.055+.006*sin(t*2.7));
    float lean=.028*sin(t*1.56);
    v=mat2(cos(lean),sin(lean),-sin(lean),cos(lean))*v;
    float x=abs(v.x);
    float phase=.56+.065*t+.11*sin(t*1.3);
    vec3 L=tint(phase);
    vec3 R=tint(phase+.43+.095*cos(t*1.2));
    vec3 side=v.x<0.?L:R;
    vec3 sun=tint(.05+.082*t+.015*sin(t*.56));
    vec3 city=skyline(v,sky(v,t,sun,side),t,L,R);
    // Façades en profondeur de part et d'autre de la voie.
    for(int k=3;k>=0;k--){
        float j=float(k);
        float wall=9.4+5.25*j;
        float z=(wall-sign(v.x)*off)/max(.001,x);
        float h=1.48+v.y*z;
        float along=z+zpos+67.*j;
        float cell=floor(along/18.);
        float local=fract(along/18.);
        float rnd=hash(vec2(cell,j+step(0.,v.x)*11.));
        float height=6.+rnd*rnd*43.+4.*j;
        if(h>=0.&&h<height&&z<195.&&local<.88){
            float fade=smoothstep(42.,192.,z);
            vec3 tint1=mix(side,tint(phase+.25*rnd+.45*step(0.,v.x)),.6);
            vec2 grid=vec2(local*9.,h/1.49);
            vec2 g=fract(grid);
            float light=step(.51,hash(floor(grid)+cell));
            float window=step(.23,g.x)*step(.45,g.y);
            vec3 tile=vec3(.008,.015,.045)+.028*tint1;
            tile+=window*(tint1*.68+vec3(.092,.12,.19))*light;
            tile+=tint1*(2.5*track(local-.015,.011)+.34*glow(local-.015,.035));
            tile+=tint1*1.25*track(h-1.6,.062);
            tile+=tint1*1.1*track(height-h,.075);
            if(h>1.7 && h<6.9 && local>.07 && local<.81){
                vec2 p=vec2((local-.07)/.74,(h-1.7)/5.2);
                float ad=fract(5.*p.x-.65*abs(p.y-.5)+t*.52);
                float ink=step(.50,ad)*step(ad,.82);
                if(rnd>.36){
                    tile=tint1*(.31+.78*ink)+.18*sun*step(.79,p.x);
                    tile+=tint1*1.7*step(.485,abs(p.y-.5));
                }else{
                    tile=vec3(.018,.012,.06)+tint1*step(.4,fract(p.y*8.))*.31;
                    tile+=tint1*2.*track(p.y-.5-.22*sin(p.x*11.+t*4.),.058);
                }
            }
            city=mix(tile,city,fade);
        }
    }
    // Chaussée mouillée, marquages et halos des panneaux.
    if(v.y<0.){
        float z=1.47/max(-v.y,.001);
        float y=zpos+z;
        float rx=v.x*z+off;
        float ax=abs(rx);
        vec3 col=mix(L,R,smoothstep(-1.1,1.1,rx));
        float groove=noise(vec2(rx*16.,y*3.1));
        float wav=noise(vec2(rx*4.,y*.44))-.45;
        float wet=noise(vec2(rx*2.,y*.072));
        float lane=min(abs(ax-1.85),abs(ax-5.45));
        float stripe=step(.5,fract(y/10.))*track(lane,.067);
        float rim=track(ax-6.84,.12);
        float a=sin(y*.57+.11*rx)*.5+.5;
        float f=pow(sat(.47+wet*.45+wav*.5),2.);
        vec3 asphalt=vec3(.011,.018,.04)+vec3(.061,.079,.102)*groove*groove;
        asphalt+=col*(.065+.64*f*a)*(.35+smoothstep(.0,4.9,ax));
        asphalt+=col*glow(ax-4.9+wav*1.91,.54)*wet*.74;
        asphalt+=sun*glow(rx+wav,.51)*(.17+.85*wet)*exp(-17.*abs(v.y));
        asphalt+=vec3(.91,.97,1.)*stripe*(.24+.54*groove);
        asphalt+=col*(rim+glow(ax-6.84,.07));
        asphalt*=.5+.56*smoothstep(.15,.83,groove);
        city=mix(asphalt,city,smoothstep(90.,190.,z));
    }
    float wallZ=(7.1-sign(v.x)*off)/max(x,.001);
    float barH=v.y*wallZ+1.47;
    float gutter=wallZ+zpos;
    if(barH>0. && barH<1.17 && wallZ<160.){
        vec3 bar=vec3(.03,.036,.055)*(.55+.55*step(.52,fract(gutter/3.)));
        bar+=side*(track(barH-.99,.076)*2.5+track(barH-.18,.031)*2.+.5*glow(barH-.93,.12));
        bar+=vec3(1.)*.69*step(.84,fract(gutter/6.))*step(.6,barH);
        city=mix(bar,city,smoothstep(75.,160.,wallZ));
    }
    // Portiques de la piste, balises et éclairage de tunnel.
    float spacing=16.;
    for(int i=6;i>=0;i--){
        float z=spacing*(float(i)+1.)-mod(zpos,spacing);
        vec2 p=v*z+vec2(off,1.47);
        float id=floor(zpos/spacing)+float(i)+1.;
        vec2 q=vec2(abs(p.x),p.y);
        float high=6.9+.7*sin(id*.46);
        float sideDist=abs(q.x-7.33);
        vec3 c=p.x<0.?L:R;
        float arch=max(q.x-7.3,q.y-high);
        arch=max(arch,(q.x+q.y-high-5.9)*.707);
        float mask=step(.08,p.y)*step(arch,1.05)*step(0.,arch);
        float crossbar=step(.37,fract(id*.312));
        float exists=max(crossbar,step(6.8,q.x)*step(q.y,high-.6));
        vec3 beam=vec3(.012,.029,.056)+c*.16;
        beam+=track(arch-.25,.105)*(c*2.3+vec3(.4));
        beam+=c*track(arch-.84,.04);
        city=mix(city,beam,mask*exists);
        city+=c*exp(-abs(arch-.25)*3.)*.52*step(.1,p.y)*exists;
        float lamp=length((q-vec2(6.9,high-.87))*vec2(.65,1.1));
        city+=(vec3(1.,.76,.46)+c)*(.55*exp(-lamp*1.47)+2.6*exp(-lamp*10.));
        if(crossbar>.5 && q.y<high && q.y>high-1.05 && q.x<2.1){
            float a=fract((p.x+.41*abs((p.y-high)+.525))*1.82);
            city=mix(vec3(.016,.022,.042),c*1.8,step(.49,a));
        }
    }
    // Densité de trafic variable avec dépassements.
    for(int j=4;j>=0;j--){
        float i=float(j);
        float z=5.+mod(i*12.+30.-t*(6.+.78*i),65.);
        float lane=(mod(i,2.)<.5?-1.:1.)*3.9+.31*sin(i*1.7+t*.85)-off;
        if(abs(v.x*z-lane)<2.)city=car(city,v,z,lane,t,tint(i*.63+.51),side,0.);
    }
    city=car(city,v,3.55,-bend*2.8+.16*sin(t*1.47),t,vec3(.36,.43,.69),mix(L,R,smoothstep(-.19,.19,v.x)),1.);
    city*=1.-.33*dot(screen,screen);
    city=pow(1.-exp(-city*1.29),vec3(.69));
    city+=.018*(hash(gl_FragCoord.xy)-.5);
    frag=vec4(dashboard(city,screen,t,km),1.);
}

