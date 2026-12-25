// Opcionais, só após consentimento. Escreve unicamente Y, N, D ou E no pipe local.
// Nenhum nome, remetente, texto, imagem ou título é consultado. A assinatura
// temporária serve para não sinalizar itens antigos nem remoções.
#define NOMINMAX
#include <windows.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.UI.Notifications.h>
#include <winrt/Windows.UI.Notifications.Management.h>
#include <atomic>
#include <cstring>
#include <thread>
#include <set>
#include <utility>
using namespace winrt;
using namespace Windows::UI::Notifications;
using namespace Windows::UI::Notifications::Management;
namespace {
    HANDLE stop{};
    HANDLE wake{};
    std::atomic<bool> granted{false};
    bool say(char value) noexcept{
        DWORD n{};return WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&value,1,&n,nullptr)&&n==1;
    }
    void pump(){
        MSG msg{};
        while(PeekMessage(&msg,nullptr,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessage(&msg);}
    }
    template<typename Async> bool done(Async const& job,DWORD limit){
        const auto start=GetTickCount64();
        while(job.Status()==Windows::Foundation::AsyncStatus::Started){
            const auto code=MsgWaitForMultipleObjectsEx(1,&stop,60,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
            if(code==WAIT_OBJECT_0||code==WAIT_FAILED){job.Cancel();return false;}
            if(code==WAIT_OBJECT_0+1)pump();
            if(GetTickCount64()-start>limit){job.Cancel();throw hresult_error(HRESULT_FROM_WIN32(ERROR_TIMEOUT));}
        }
        return WaitForSingleObject(stop,0)==WAIT_TIMEOUT;
    }
    using Keys=std::set<std::pair<uint32_t,int64_t>>;
    struct Changes {
        Keys last;
        bool ready=false;
        bool apply(Keys current){
            bool added=false;
            if(ready)for(auto const& k:current)if(!last.contains(k)){added=true;break;}
            last.swap(current);ready=true;
            return added;
        }
    };
    bool check(){
        Changes delta;
        return !delta.apply({{3,1},{5,1}})&&!delta.apply({{5,1},{3,1}})&&!delta.apply({{3,1}})&&
               delta.apply({{3,1},{8,2}})&&!delta.apply({{8,2}})&&delta.apply({{8,3}})&&
               !delta.apply({})&&delta.apply({{9,3}});
    }
    bool allowed(UserNotificationListener const& service){
        return service.GetAccessStatus()==UserNotificationListenerAccessStatus::Allowed;
    }
    bool sample(UserNotificationListener const& service,Changes& delta){
        if(!allowed(service)){say('D');return false;}
        auto job=service.GetNotificationsAsync(NotificationKinds::Toast);
        if(!done(job,5000))return false;
        if(!allowed(service)){say('D');return false;}
        auto items=job.GetResults();
        Keys keys;
        for(auto const& item:items)keys.emplace(item.Id(),item.CreationTime().time_since_epoch().count());
        return !delta.apply(std::move(keys))||say('N');
    }
}
int main(int argc,char** argv){
    if(argc==2 && !strcmp(argv[1],"--check"))return check()&&say('V')?0:1;
    if(argc!=2 || (strcmp(argv[1],"--enable")&&strcmp(argv[1],"--listen")))return 2;
    if(GetFileType(GetStdHandle(STD_INPUT_HANDLE))!=FILE_TYPE_PIPE||
       GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE)return 3;
    const bool request=strcmp(argv[1],"--enable")==0;
    try{
        init_apartment(apartment_type::single_threaded);
        stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
        wake=CreateEventW(nullptr,FALSE,FALSE,nullptr);
        if(!wake||!stop)throw_last_error();
        std::thread([](){char c;DWORD n;ReadFile(GetStdHandle(STD_INPUT_HANDLE),&c,1,&n,nullptr);SetEvent(stop);}).detach();
        auto service=UserNotificationListener::Current();
        if(request&&!allowed(service)){
            auto permission=service.RequestAccessAsync();
            if(!done(permission,120000))return 0;
            permission.GetResults();
        }
        if(!allowed(service)){say('D');return 4;}
        // No Windows sem identidade de pacote a inscrição pode falhar com
        // ERROR_NOT_FOUND, mesmo quando o acesso já foi concedido. Neste
        // caso, comparar apenas identificador e instante, sem ler a mensagem.
        Changes delta;
        UserNotificationListener::NotificationChanged_revoker revoker;
        bool by_event=false;
        try{
            revoker=service.NotificationChanged(auto_revoke,[](auto const&,UserNotificationChangedEventArgs const& e) noexcept{
                try{if(granted.load()&&e.ChangeKind()==UserNotificationChangedKind::Added)SetEvent(wake);}catch(...){}
            });
            by_event=true;
        }catch(hresult_error const& failure){
            if(!allowed(service)||failure.code()==E_ACCESSDENIED){say('D');return 4;}
            if(!sample(service,delta))return 0;
        }
        granted=true;
        if(!say('Y'))return 5;
        HANDLE events[]={stop,wake};
        const DWORD interval=by_event?60000u:2000u;
        auto next=GetTickCount64()+interval;
        for(;;){
            auto now=GetTickCount64();
            auto timeout=now>=next?0:static_cast<DWORD>(next-now);
            auto n=MsgWaitForMultipleObjectsEx(2,events,timeout,QS_ALLINPUT,MWMO_INPUTAVAILABLE);
            if(n==WAIT_OBJECT_0||n==WAIT_FAILED)break;
            if(n==WAIT_OBJECT_0+2)pump();
            bool signal=n==WAIT_OBJECT_0+1;
            if(signal||GetTickCount64()>=next){
                if(!allowed(service)){say('D');break;}
                if(by_event){if(signal&&!say('N'))break;}
                else if(!sample(service,delta))break;
                next=GetTickCount64()+interval;
            }
        }
        granted=false;revoker.revoke();return 0;
    } catch(...) {say('E');return 6;}
}
