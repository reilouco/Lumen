// Somente leitura. A saída é privada, binária, limitada e ligada à vida do Studio.
#define NOMINMAX
#include <windows.h>
#include <mmdeviceapi.h>
#include <endpointvolume.h>
#include <functiondiscoverykeys_devpkey.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Media.Control.h>
#include <winrt/Windows.Storage.Streams.h>
#include <cstdint>
#include <algorithm>
#include <vector>
#include <cmath>
#include <string>
#include <atomic>
#include <thread>
using namespace winrt;
using namespace Windows::Media::Control;
using namespace Windows::Storage::Streams;
using Manager = GlobalSystemMediaTransportControlsSessionManager;
using Session = GlobalSystemMediaTransportControlsSession;
using State = GlobalSystemMediaTransportControlsSessionPlaybackStatus;
namespace {
enum Change : unsigned { Sessions=1, Media=2, Status=4, Clock=8, Device=16, Volume=32, Exit=64 };
std::atomic<unsigned> flags{Sessions|Device};
HANDLE trigger;
void signal(unsigned change) noexcept { flags.fetch_or(change); SetEvent(trigger); }

struct VolumeChanged : implements<VolumeChanged, IAudioEndpointVolumeCallback> {
    HRESULT __stdcall OnNotify(PAUDIO_VOLUME_NOTIFICATION_DATA) noexcept override {
        signal(Volume); return S_OK;
    }
};
struct DeviceChanged : implements<DeviceChanged, IMMNotificationClient> {
    HRESULT __stdcall OnDefaultDeviceChanged(EDataFlow f,ERole r,LPCWSTR) noexcept override {
        if(f==eRender&&r==eMultimedia) signal(Device); return S_OK;
    }
    HRESULT __stdcall OnDeviceStateChanged(LPCWSTR,DWORD) noexcept override {return S_OK;}
    HRESULT __stdcall OnDeviceAdded(LPCWSTR) noexcept override {return S_OK;}
    HRESULT __stdcall OnDeviceRemoved(LPCWSTR) noexcept override {return S_OK;}
    HRESULT __stdcall OnPropertyValueChanged(LPCWSTR,const PROPERTYKEY) noexcept override {return S_OK;}
};
struct Endpoint {
    com_ptr<IMMDeviceEnumerator> devices;
    com_ptr<IAudioEndpointVolume> master;
    com_ptr<DeviceChanged> deviceChanged=make_self<DeviceChanged>();
    com_ptr<VolumeChanged> volumeChanged=make_self<VolumeChanged>();
    std::string name;
    void detach() {
        if(master) master->UnregisterControlChangeNotify(volumeChanged.get());
        master=nullptr; name.clear();
    }
    void reset() {
        detach();
        if(devices) devices->UnregisterEndpointNotificationCallback(deviceChanged.get());
        devices=nullptr;
    }
    ~Endpoint(){reset();}
    void bind(){
        detach();
        if(!devices){
            if(FAILED(CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_INPROC_SERVER,IID_PPV_ARGS(devices.put()))))return;
            devices->RegisterEndpointNotificationCallback(deviceChanged.get());
        }
        com_ptr<IMMDevice> dev;
        if(FAILED(devices->GetDefaultAudioEndpoint(eRender,eMultimedia,dev.put())))return;
        if(SUCCEEDED(dev->Activate(__uuidof(IAudioEndpointVolume),CLSCTX_INPROC_SERVER,nullptr,master.put_void())))
            master->RegisterControlChangeNotify(volumeChanged.get());
        com_ptr<IPropertyStore> props;
        if(SUCCEEDED(dev->OpenPropertyStore(STGM_READ,props.put()))){
            PROPVARIANT value{};
            if(SUCCEEDED(props->GetValue(PKEY_Device_FriendlyName,&value))&&value.vt==VT_LPWSTR&&value.pwszVal)
                name=to_string(hstring(value.pwszVal));
            PropVariantClear(&value);
        }
        if(name.size()>2048)name.clear();
    }
    int level(){
        float level=0; BOOL mute=FALSE;
        if(!master||FAILED(master->GetMasterVolumeLevelScalar(&level))||FAILED(master->GetMute(&mute)))return -1;
        return mute ? 0 : std::clamp(int(std::lround(100.f*level)),0,100);
    }
};
bool spotifyId(hstring const& id) {
    // IDs exatos. Uma aba com nome Spotify em outro player não vale.
    for(auto s:{L"SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",L"Spotify.exe",L"Spotify",L"SpotifyAB.SpotifyMusic_zpdnekdrzrea0!App"})
        if(_wcsicmp(id.c_str(),s)==0)return true;
    return false;
}
struct Track {
    std::string title, artist;
    std::vector<uint8_t> art;
    int64_t pos=-1, duration=-1;
    double rate=1.0;
    int state=0;
    void properties(Session const& s) {
        auto props=s.TryGetMediaPropertiesAsync().get();
        if(!props)return;
        auto t=to_string(props.Title()), a=to_string(props.Artist());
        if(t!=title||a!=artist)art.clear();
        title=t.size()<=4096?t:""; artist=a.size()<=4096?a:"";
        auto ref=props.Thumbnail();
        if(!ref)return;
        auto stream=ref.OpenReadAsync().get();
        auto n=stream.Size();
        if(!n||n>3072*1024)return;
        DataReader reader(stream.GetInputStreamAt(0));
        if(reader.LoadAsync(unsigned(n)).get()==n){
            std::vector<uint8_t> bytes(size_t(n),0);
            reader.ReadBytes(bytes);
            art=std::move(bytes);
        }
    }
    bool timing(Session const& s){
        auto info=s.GetPlaybackInfo();
        if(!info)return false;
        state=info.PlaybackStatus()==State::Playing?2:1;
        rate=1.;
        if(auto r=info.PlaybackRate()){double d=r.Value();if(d>0.0&&d<=4)rate=d;}
        pos=duration=-1;
        auto clock=s.GetTimelineProperties();
        if(!clock)return true;
        int64_t start=clock.StartTime().count()/10000, end=clock.EndTime().count()/10000;
        auto position=clock.Position().count()/10000-start;
        if(end<=start||end-start>604800000||position<0||position>end-start+1500)return true;
        duration=end-start;
        int64_t age=(winrt::clock::now()-clock.LastUpdatedTime()).count()/10000;
        if(state==2&&age>0&&age<duration)position+=int64_t(double(age)*rate);
        pos=std::min(position,duration);
        return true;
    }
};
bool writeAll(void const* data,size_t n){
    auto ptr=static_cast<uint8_t const*>(data);
    while(n){
        DWORD w=0;
        if(!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),ptr,DWORD(n),&w,nullptr)||!w)return false;
        n-=w;ptr+=w;
    }
    return true;
}
// 48 octetos little endian, seguidos de UTF-8 e, apenas nas trocas, da capa.
bool emit(Track const& song,Endpoint& e,bool art){
    uint32_t size=art?uint32_t(song.art.size()):0xffffffffU;
    uint32_t header[]={0x31505353U,uint32_t(song.state),uint32_t(e.level()),uint32_t(song.rate*1000),
        uint32_t(song.pos),uint32_t(song.duration),uint32_t(song.title.size()),uint32_t(song.artist.size()),
        uint32_t(e.name.size()),size,0,0};
    return writeAll(header,sizeof(header))&&writeAll(song.title.data(),song.title.size())&&
           writeAll(song.artist.data(),song.artist.size())&&writeAll(e.name.data(),e.name.size())&&
           (!art||writeAll(song.art.data(),size));
}
struct SessionEvents {
    Session s{nullptr};
    event_token media{},status{},clock{};
    void bind(Session const& session){
        reset();s=session;
        if(!s)return;
        media=s.MediaPropertiesChanged([](auto const&,auto const&){signal(Media);});
        status=s.PlaybackInfoChanged([](auto const&,auto const&){signal(Status);});
        clock=s.TimelinePropertiesChanged([](auto const&,auto const&){signal(Clock);});
    }
    void reset(){
        if(s){
            if(media)s.MediaPropertiesChanged(media);
            if(status)s.PlaybackInfoChanged(status);
            if(clock)s.TimelinePropertiesChanged(clock);
            media=status=clock={};s=nullptr;
        }
    }
    ~SessionEvents(){reset();}
};
int run(){
    Manager manager=Manager::RequestAsync().get();
    if(!manager)return 3;
    auto changes=manager.SessionsChanged(auto_revoke,[](auto const&,auto const&){signal(Sessions);});
    Endpoint endpoint;
    SessionEvents events;
    Track song;
    bool initial=true;
    int retries=0;
    for(;;){
        DWORD timeout=initial?0:retries>0?1400:song.state==2?15000:60000;
        auto wait=WaitForSingleObject(trigger,timeout);
        if(wait==WAIT_OBJECT_0&&!initial)Sleep(55); // coalesce events from the same track
        unsigned dirty=flags.exchange(0);
        if(dirty&Exit)return 0;
        if(wait==WAIT_TIMEOUT)dirty|=Sessions|Status|(retries>0?Media:0);
        bool hasArt=false;
        try{
            if(dirty&Sessions){
                Session found{nullptr};
                for(auto const& s:manager.GetSessions()){
                    if(!spotifyId(s.SourceAppUserModelId()))continue;
                    found=s;
                    auto pb=s.GetPlaybackInfo();
                    if(pb&&pb.PlaybackStatus()==State::Playing)break;
                }
                if(found!=events.s){
                    events.bind(found);song=Track{};dirty|=Media|Status;retries=0;
                    hasArt=true;
                }else if(!found&&!initial){retries=0;continue;}
            }
            if(events.s){
                if(!song.timing(events.s))throw hresult_error(E_FAIL);
                if(dirty&Media){
                    try{song.properties(events.s);}catch(...){}
                    hasArt=true;
                    if(song.title.empty()||song.art.empty())retries=retries>=3?0:retries+1;
                    else retries=0;
                }
                if(!endpoint.devices||(dirty&Device))endpoint.bind();
            }else endpoint.reset();
        }catch(...){
            events.reset();endpoint.reset();song=Track{};hasArt=true;
            retries=retries>=3?0:retries+1;
        }
        if(!emit(song,endpoint,hasArt||initial))return 0;
        initial=false;
    }
}
}
int wmain(int argc,wchar_t **argv){
    if(argc!=2||wcscmp(argv[1],L"--spotify")!=0||GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE)return 2;
    trigger=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    if(!trigger)return 2;
    std::thread([]{char b;DWORD n;while(ReadFile(GetStdHandle(STD_INPUT_HANDLE),&b,1,&n,nullptr)&&n){}signal(Exit);}).detach();
    try {init_apartment(apartment_type::multi_threaded);return run();}
    catch(...){Track song;song.state=3;Endpoint e;emit(song,e,false);return 3;}
}
