// Lumen | Análise transitória da saída local. Sem escrita de arquivos, rede ou entrada de microfone.
// Console sem janela, iniciado apenas pelo Lumen. EOF no canal de controle encerra a captura.
// https://learn.microsoft.com/windows/win32/coreaudio/loopback-recording
// https://learn.microsoft.com/windows/win32/coreaudio/capturing-a-stream
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <wrl/client.h>
#include <ks.h>
#include <ksmedia.h>
#include <atomic>
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <memory>
#include <cstdio>
using Microsoft::WRL::ComPtr;
using std::array;
using std::max;
using std::min;
using Byte=unsigned char;
constexpr unsigned N=2048, Bands=32;
constexpr float Pi=3.14159265358979f;
struct Packet {
    Byte magic[4]={'S','L','M',1};
    Byte flag=0; // 0 níveis, 1 conexão, 2 sem saída, 3 nova saída
    Byte beat=0, energy=0, edge=0;
    Byte bars[Bands]={};
};
static_assert(sizeof(Packet)==40);
float clamp1(float x){return min(1.f,max(0.f,x));}
Byte unit(float x){return Byte(255.f*clamp1(x)+.5f);}
bool sendLevels(const Packet& x) {
    DWORD sent=0;
    return WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&x,sizeof(x),&sent,nullptr) && sent==sizeof(x);
}
bool report(Byte status) {
    Packet msg;
    msg.flag=status;
    return sendLevels(msg);
}

// Uma janela deslizante. O pacote publicado não contém amostras de som nem fases do espectro.
struct Analyser {
    array<float,N> pcm{},hann{},re{},im{};
    array<float,N/2> rotR{},rotI{};
    array<unsigned,N> reverse{};
    array<unsigned,Bands+1> bin{};
    array<float,Bands> level{};
    unsigned at=0,step=0,hop,bassEnd,delay=0;
    float bassMean=0,bassLast=0,peak=0,pulse=0;
    array<float,10> recent{};
    unsigned head=0;
    unsigned serial=0;
    explicit Analyser(unsigned rate) {
        hop=max(1u,rate/30);
        for(unsigned i=0;i<N;++i){
            unsigned j=i;
            for(unsigned k=N;k>1;k>>=1){reverse[i]=(reverse[i]<<1)|(j&1);j>>=1;}
            hann[i]=.5f-.5f*std::cos(2*Pi*i/N);
            if(i<N/2){rotR[i]=std::cos(2*Pi*i/N);rotI[i]=-std::sin(2*Pi*i/N);}
        }
        // Bandas graves contêm ao menos um bin, mesmo com áudio de alta resolução.
        float upper=min(16500.f,rate*.47f);
        bin[0]=1;
        for(unsigned i=1;i<=Bands;++i) {
            float hz=40.f*std::pow(upper/40.f, float(i)/Bands);
            bin[i]=min(N/2,max(bin[i-1]+1,unsigned(hz*N/rate+.5f)));
        }
        bassEnd=max(2u,unsigned(192.f*N/rate));
    }
    void spectrum(){
        for(unsigned k=0;k<N;++k){
            re[reverse[k]]=hann[k]*pcm[(at+k)&(N-1)];im[k]=0.f;
        }
        for(unsigned width=2;width<=N;width<<=1){
            unsigned half=width>>1,delta=N/width;
            for(unsigned i=0;i<N;i+=width){
                for(unsigned j=0;j<half;++j){
                    unsigned a=i+j,b=a+half,c=j*delta;
                    float r=rotR[c]*re[b]-rotI[c]*im[b];
                    float s=rotR[c]*im[b]+rotI[c]*re[b];
                    re[b]=re[a]-r;im[b]=im[a]-s;
                    re[a]+=r;im[a]+=s;
                }
            }
        }
    }
    Packet analyse(){
        spectrum();
        array<float,Bands> magnitudes{};
        float bass=0.f,maximum=0.f;
        for(unsigned j=0;j<Bands;++j){
            float s=0;
            for(unsigned k=bin[j];k<bin[j+1];++k) {
                float p=re[k]*re[k]+im[k]*im[k];s+=p;
                if(k<=bassEnd)bass+=p;
            }
            magnitudes[j]=std::sqrt(s)*(3.26f/N);
            maximum=max(maximum,magnitudes[j]);
        }
        bass=std::sqrt(bass)*(3.26f/N);
        // Todas as bandas e o ataque usam o mesmo referencial relativo. Uma
        // diminuição de volume de 20 dB não deve encolher as colunas. Só há
        // um piso absoluto muito baixo para rejeitar o ruído do conversor.
        constexpr float gate=.000021f;
        if(maximum<gate){maximum=bass=0.f;magnitudes.fill(0.f);}
        recent[head++%recent.size()]=maximum;
        float local=*std::max_element(recent.begin(),recent.end());
        // A amostra anterior e a média estão na escala de entrada. Alterar a
        // referência das barras não pode criar um transiente que nunca tocou.
        if(local<peak*.20f){peak=local;bassMean=min(bassMean,local*.72f);}
        peak=max(gate,max(maximum,peak*.974f));
        // Resposta rápida ao ataque e queda exponencial. Refratário de cerca de 165 ms.
        const float onset=max(0.f,bass-bassLast);
        if(delay)--delay;
        if(!delay && bass>max(peak*.064f,1.32f*bassMean) &&
           onset>max(peak*.005f,.125f*bassMean)) {
            pulse=1.f;delay=5;++serial;
        }else pulse*=.80f;
        bassMean+=.083f*(bass-bassMean);
        bassLast=bass;
        Packet out;
        out.beat=unit(pulse);
        out.edge=Byte(serial);
        out.energy=unit(std::sqrt(maximum/peak));
        for(unsigned i=0;i<Bands;++i){
            float x=max(0.f,magnitudes[i]/peak-.00025f);
            x=clamp1(std::sqrt(x)*(1.f+.60f*i/Bands));
            level[i]+= (x>level[i]?.84f:.32f)*(x-level[i]);
            out.bars[i]=unit(level[i]);
        }
        return out;
    }
    bool push(float x){
        pcm[at]=std::isfinite(x)?std::clamp(x,-1.f,1.f):0.f;
        at=(at+1)&(N-1);
        if(++step>=hop){step=0;return true;}
        return false;
    }
};
struct Format{
    bool floating=false;
    unsigned width=0,channels=0,stride=0;
    bool supported(const WAVEFORMATEX& f){
        bool pcm=f.wFormatTag==WAVE_FORMAT_PCM;
        floating=f.wFormatTag==WAVE_FORMAT_IEEE_FLOAT;
        if(f.wFormatTag==WAVE_FORMAT_EXTENSIBLE && f.cbSize>=22){
            auto& detail=reinterpret_cast<const WAVEFORMATEXTENSIBLE&>(f);
            floating=detail.SubFormat==KSDATAFORMAT_SUBTYPE_IEEE_FLOAT;
            pcm=detail.SubFormat==KSDATAFORMAT_SUBTYPE_PCM;
        }
        width=f.wBitsPerSample/8;channels=f.nChannels;stride=f.nBlockAlign;
        return f.nSamplesPerSec>=8000 && f.nSamplesPerSec<=384000 &&
               channels>=1 && channels<=32 && stride==channels*width && f.wBitsPerSample==width*8 &&
               ((pcm && width>=2 && width<=4)||(floating && width==4));
    }
    float read(const Byte* src) const {
        if(floating){float v;std::memcpy(&v,src,sizeof v);return v;}
        if(width==2){int16_t v;std::memcpy(&v,src,sizeof v);return v/32768.f;}
        if(width==3){
            int32_t n=src[0]|(src[1]<<8)|(src[2]<<16);
            return ((n^0x800000)-0x800000)/8388608.f;
        }
        int32_t v;std::memcpy(&v,src,sizeof v);return v/2147483648.f;
    }
    float mono(const Byte* src) const{
        float sum=0.f,strong=0.f;
        for(unsigned i=0;i<channels;++i){
            float v=read(src+width*i);
            if(!std::isfinite(v))continue;
            sum+=v;
            if(std::abs(v)>std::abs(strong))strong=v;
        }
        // Preservar sinais estéreo em contrafase.
        return sum*(.80f/channels)+.20f*strong;
    }
};

struct Handle {
    HANDLE value;
    explicit Handle(bool manual=false):value(CreateEventW(nullptr,manual,FALSE,nullptr)){}
    Handle(const Handle&)=delete;
    ~Handle(){if(value)CloseHandle(value);}
};
struct DefaultOutput final:IMMNotificationClient {
    std::atomic<ULONG> refs{1};
    Handle changed;
    ULONG STDMETHODCALLTYPE AddRef() override {return ++refs;}
    ULONG STDMETHODCALLTYPE Release() override {
        ULONG left=--refs;if(!left)delete this;return left;
    }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id,void** out) override {
        if(!out)return E_POINTER;
        *out=nullptr;
        if(id!=__uuidof(IUnknown)&&id!=__uuidof(IMMNotificationClient))return E_NOINTERFACE;
        *out=static_cast<IMMNotificationClient*>(this);AddRef();return S_OK;
    }
    HRESULT STDMETHODCALLTYPE OnDefaultDeviceChanged(EDataFlow f,ERole role,LPCWSTR) override {
        if(f==eRender && role==eMultimedia)SetEvent(changed.value);
        return S_OK;
    }
    HRESULT STDMETHODCALLTYPE OnDeviceAdded(LPCWSTR) override{return S_OK;}
    HRESULT STDMETHODCALLTYPE OnDeviceRemoved(LPCWSTR) override{return S_OK;}
    HRESULT STDMETHODCALLTYPE OnDeviceStateChanged(LPCWSTR,DWORD) override{return S_OK;}
    HRESULT STDMETHODCALLTYPE OnPropertyValueChanged(LPCWSTR,const PROPERTYKEY) override{return S_OK;}
};
struct FormatHolder {
    WAVEFORMATEX* ptr=nullptr;
    ~FormatHolder(){if(ptr)CoTaskMemFree(ptr);}
};

enum class Exit {stop,change,error};
Exit loopback(IMMDeviceEnumerator* enumerator,HANDLE stop,HANDLE changed){
    ComPtr<IMMDevice> device;
    ComPtr<IAudioClient> client;
    ComPtr<IAudioCaptureClient> source;
    FormatHolder fmt;
    Format map;
    Handle wake;
    if(!wake.value ||
       FAILED(enumerator->GetDefaultAudioEndpoint(eRender,eMultimedia,&device)) ||
       FAILED(device->Activate(__uuidof(IAudioClient),CLSCTX_INPROC_SERVER,nullptr,
                       reinterpret_cast<void**>(client.GetAddressOf()))) ||
       FAILED(client->GetMixFormat(&fmt.ptr)) || !fmt.ptr || !map.supported(*fmt.ptr))return Exit::error;
    DWORD flags=AUDCLNT_STREAMFLAGS_LOOPBACK|AUDCLNT_STREAMFLAGS_EVENTCALLBACK;
    if(FAILED(client->Initialize(AUDCLNT_SHAREMODE_SHARED,flags,0,0,fmt.ptr,nullptr)) ||
       FAILED(client->SetEventHandle(wake.value)) ||
       FAILED(client->GetService(IID_PPV_ARGS(source.GetAddressOf()))) ||
       FAILED(client->Start()))return Exit::error;
    if(!report(1)){client->Stop();return Exit::stop;}
    auto analyser=std::make_unique<Analyser>(fmt.ptr->nSamplesPerSec);
    HANDLE handles[]={stop,changed,wake.value};
    Exit result=Exit::stop;
    unsigned quiet=0;
    ULONGLONG prev=GetTickCount64();
    for(;;){
        DWORD reason=WaitForMultipleObjects(3,handles,FALSE,INFINITE);
        if(reason==WAIT_OBJECT_0)break;
        if(reason==WAIT_OBJECT_0+1){result=Exit::change;break;}
        if(reason!=WAIT_OBJECT_0+2){result=Exit::error;break;}
        ULONGLONG now=GetTickCount64();
        if(now-prev>700){analyser=std::make_unique<Analyser>(fmt.ptr->nSamplesPerSec);quiet=0;}
        prev=now;
        Packet latest;
        bool packet=false;
        for(int batch=0;batch<32;batch++){
            UINT32 count=0;
            if(FAILED(source->GetNextPacketSize(&count))){result=Exit::error;break;}
            if(!count)break;
            Byte* data=nullptr;DWORD status=0;
            HRESULT hr=source->GetBuffer(&data,&count,&status,nullptr,nullptr);
            if(hr==AUDCLNT_S_BUFFER_EMPTY)break;
            if(FAILED(hr)){result=Exit::error;break;}
            bool silence=(status&AUDCLNT_BUFFERFLAGS_SILENT)!=0 || !data;
            if(!silence || quiet<36){
                for(UINT32 i=0;i<count;++i){
                    float mono=silence?0.f:map.mono(data+size_t(i)*map.stride);
                    if(mono!=0.f)quiet=0;
                    if(analyser->push(mono) && quiet<36){
                        latest=analyser->analyse();
                        if(!latest.energy && !latest.beat)++quiet;
                        else quiet=0;
                        packet=true;
                    }
                }
            }
            if(FAILED(source->ReleaseBuffer(count))){result=Exit::error;break;}
        }
        if(result==Exit::error || (packet && !sendLevels(latest)))break;
    }
    client->Stop();
    return result;
}
DWORD WINAPI quitOnEOF(void* context){
    Byte ignored=0;DWORD n=0;
    ReadFile(GetStdHandle(STD_INPUT_HANDLE),&ignored,1,&n,nullptr);
    SetEvent(static_cast<HANDLE>(context));
    return 0;
}
int live(){
    Handle stop(true);
    ComPtr<IMMDeviceEnumerator> dev;
    if(!stop.value || FAILED(CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_INPROC_SERVER,
        IID_PPV_ARGS(dev.GetAddressOf())))){report(2);return 2;}
    ComPtr<DefaultOutput> listener;
    listener.Attach(new DefaultOutput);
    if(!listener->changed.value || FAILED(dev->RegisterEndpointNotificationCallback(listener.Get()))){report(2);return 2;}
    HANDLE quit=CreateThread(nullptr,0,quitOnEOF,stop.value,0,nullptr);
    if(!quit){dev->UnregisterEndpointNotificationCallback(listener.Get());report(2);return 2;}
    bool running=true;
    while(running){
        Exit result=loopback(dev.Get(),stop.value,listener->changed.value);
        if(result==Exit::stop)break;
        if(!report(result==Exit::change?3:2))break;
        // Quando a saída não existe, aguardar seu evento. Não varrer dispositivos.
        if(result==Exit::error){
            HANDLE handles[]={stop.value,listener->changed.value};
            if(WaitForMultipleObjects(2,handles,FALSE,INFINITE)!=WAIT_OBJECT_0+1)break;
        }
        if(WaitForSingleObject(stop.value,160)!=WAIT_TIMEOUT)running=false;
    }
    dev->UnregisterEndpointNotificationCallback(listener.Get());
    CancelSynchronousIo(quit);
    WaitForSingleObject(quit,200);
    CloseHandle(quit);
    return 0;
}
int test(){
    // Sinais determinísticos gerados em memória. Este caminho não inicializa dispositivos de áudio.
    for(unsigned rate:{44100u,48000u,96000u}){
        auto a=std::make_unique<Analyser>(rate);
        Packet last;
        unsigned beats=0,number=0,high=0,low=0;
        for(unsigned n=0;n<rate*4;n++){
            float t=float(n)/rate;
            float offset=std::fmod(t,.5f);
            float x=0;
            if(t<2.f && offset<.13f)x=.48f*std::sin(2*Pi*82*t)*std::exp(-offset*14);
            if(t>=2.2f && t<3.f)x=.32f*std::sin(2*Pi*5800*t);
            if(a->push(x)){
                last=a->analyse();number++;
                if(t<2.f && last.beat>248)beats++;
                if(t<.12f)low=max(low,unsigned(last.bars[0]+last.bars[1]+last.bars[2]+last.bars[3]));
                if(t>2.45f && t<2.8f)high=max(high,unsigned(*std::max_element(last.bars+10,last.bars+Bands)));
            }
        }
        std::printf("%u Hz   %u packets   %u attacks   bass %u   treble %u   silence %u\n",rate,number,beats,low,high,unsigned(last.energy));
        if(beats!=4||number!=120||low<150||high<188||last.energy||last.beat>2)return 4;
    }
    return 0;
}
int main(int argc,char** argv){
    if(argc==2 && !std::strcmp(argv[1],"--test"))return test();
    if(argc!=2 || std::strcmp(argv[1],"--saida") || GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE ||
       GetFileType(GetStdHandle(STD_INPUT_HANDLE))!=FILE_TYPE_PIPE)return 1;
    HRESULT hr=CoInitializeEx(nullptr,COINIT_MULTITHREADED);
    if(FAILED(hr)){report(2);return 2;}
    int rc=2;
    try{rc=live();}catch(...){report(2);}
    CoUninitialize();
    return rc;
}
