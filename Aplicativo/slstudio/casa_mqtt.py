"""MQTT Discovery para o Home Assistant. Nenhuma operação de rede na thread do Tk."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib,json,select,socket,ssl,sys,threading,time
from .casa_artemis import Options

PAHO='paho_mqtt-2.1.0-py3-none-any.whl'
SHA256='6db9ba9b34ed5bc6b6e3812718c7e06e2fd7444540df2455d2c51bd58808feee'
def paho():
    path=Path(__file__).with_name(PAHO)
    if path.resolve()!=path or hashlib.sha256(path.read_bytes()).hexdigest()!=SHA256:
        raise ImportError('Pacote MQTT alterado.')
    if str(path) not in sys.path:sys.path.insert(0,str(path))
    import paho.mqtt.client as mqtt
    if not Path(mqtt.__file__).is_relative_to(path):raise ImportError('Outra biblioteca MQTT.')
    return mqtt

@dataclass(frozen=True)
class Snapshot:
    profiles:Options|None
    scenes:Options
    profile:str
    scene:str
    foreground:str
    status:str
    artemis:bool
    display:bool

@dataclass(frozen=True)
class Request:
    channel:str
    key:str
    label:str
    until:float
    session:int

COMPONENTS={
    'profile':('select','Perfil do Artemis','mdi:palette'),
    'scene':('select','Cena do LCD','mdi:image-multiple'),
    'resume':('button','Retomar programação do LCD','mdi:play-circle-outline'),
    'active':('sensor','Perfil em primeiro plano','mdi:layers-triple'),
    'display':('sensor','Estado do LCD','mdi:monitor-eye'),
}
SELECT=('profile','scene')
def compact(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def topic(cfg,ch):
    return cfg.prefix+'/'+COMPONENTS[ch][0]+'/'+cfg.key+'/'+ch+'/config'
def discovery(cfg,ch,items=None):
    domain,name,icon=COMPONENTS[ch]
    root=cfg.root
    base=root+'/'+ch+'/'
    availability=[{'topic':root+'/availability'}]
    if ch in ('profile','active','scene','resume'):
        availability.append({'topic':root+('/profile/ready' if ch in ('profile','active') else '/scene/ready')})
    data=dict(name=name,unique_id=cfg.key+'_'+ch,icon=icon,availability=availability,availability_mode='all',
              device={'identifiers':[cfg.key],'name':cfg.label,'manufacturer':'Lumen','model':'Lumen para Windows'},
              qos=1)
    if domain!='button':data['state_topic']=base+'state'
    if domain!='sensor':
        data.update(command_topic=base+'set',retain=False)
        if domain=='button':data.update(payload_press='PRESS')
        else:data.update(optimistic=False,options=list(items.keys))
    return compact(data)
def unpack_command(channel,data,view):
    if not view or not data or len(data)>1024:return None
    if channel=='resume':
        return ('resume','PRESS') if data==b'PRESS' and view.display else None
    if channel not in SELECT:return None
    if not (view.artemis if channel=='profile' else view.display):return None
    try:label=data.decode('utf-8')
    except UnicodeError:return None
    names=view.profiles if channel=='profile' else view.scenes
    key=names and names.keys.get(label)
    return (key,label) if key else None

class Stream:
    """Diferencial de catálogo, disponibilidade e estado. Só o worker chama publish."""
    def __init__(self,cfg):
        self.cfg=cfg
        self.names={}
        self.sent={}
        self.view=None
    def sync(self,s,pub,all_new=False):
        if not s:return
        cfg=self.cfg
        root=cfg.root
        if all_new:self.sent.clear()
        def send(key,value):
            if self.sent.get(key)==value:return
            pub(key,value)
            self.sent[key]=value
        for ch in COMPONENTS:
            names=s.profiles if ch=='profile' else s.scenes if ch=='scene' else None
            if ch=='profile' and names is None:continue
            if ch not in self.names or self.names[ch] is not names or all_new:
                self.names[ch]=names
                send(topic(cfg,ch),discovery(cfg,ch,names))
        for ch,value in (('profile',s.profile),('scene',s.scene),('active',s.foreground),('display',s.status)):
            send(root+'/'+ch+'/state',value or 'None')
        for ch,ready in (('profile',s.artemis),('scene',s.display)):
            send(root+'/'+ch+'/ready','online' if ready else 'offline')
        send(root+'/availability','online')
        self.view=s
    def forget(self,pub):
        for ch in COMPONENTS:pub(topic(self.cfg,ch),'')
        for path in ('profile/ready','scene/ready','profile/state','scene/state','active/state','display/state','availability'):
            pub(self.cfg.root+'/'+path,'')

class Link:
    """Um socket e um único worker bloqueado em select. O estado novo substitui o pendente."""
    def __init__(self,config):
        self.cfg=config
        self.started=time.monotonic()
        self.status='starting'
        self.online=False
        self.publications=self.received=self.connections=self.rejections=0
        self.cpu_ns=0
        self.session=0
        self._stop=threading.Event()
        self._forget=False
        self.removed=False
        self._gate=threading.Lock()
        self._input={}
        self._view=None
        self._rx,self._tx=socket.socketpair()
        self._rx.setblocking(False);self._tx.setblocking(False)
        self.thread=threading.Thread(target=self._run,name='Lumen · MQTT',daemon=True)
        self.thread.start()
    def _wake(self):
        try:self._tx.send(b'+')
        except OSError:pass
    def offer(self,view):
        self._view=view
        self._wake()
    def requests(self):
        with self._gate:
            todo=self._input
            self._input={}
            return todo
    def close(self,forget=False):
        if not self._stop.is_set():
            self._forget=forget
            self._stop.set()
            self._wake()
    def _receive(self,ch,payload,view):
        pair=unpack_command(ch,payload,view)
        if not pair:
            self.rejections+=1
            return
        self.received+=1
        request=Request(ch,*pair,time.monotonic()+8.,self.session)
        with self._gate:
            if ch in ('scene','resume'):
                self._input.pop('scene',None);self._input.pop('resume',None)
            self._input[ch]=request

    def _run(self):
        cpu=time.thread_time_ns()
        try:
            try:module=paho()
            except Exception:
                self.status='library'
                return
            delay=2
            while not self._stop.is_set():
                self.status='connecting'
                self._error='network'
                self._since=0.
                try:self._session(module,cpu)
                except ssl.SSLError:self._error='tls'
                except Exception:pass
                self.session+=1
                self.online=False
                self.requests()
                self.cpu_ns=time.thread_time_ns()-cpu
                if self._stop.is_set():break
                self.status=self._error
                if self._since and time.monotonic()-self._since>30:delay=2
                if self.status in ('access','tls','acl'):delay=60
                self._stop.wait(delay)
                delay=min(60,delay*2)
            self.status='stopped'
        finally:
            self.online=False
            self._rx.close();self._tx.close()
    def _session(self,mqtt,cpu):
        c=self.cfg
        root=c.root
        routes={root+'/'+k+'/set':k for k in ('profile','scene','resume')}
        birth={c.prefix+'/status','homeassistant/status'}
        stream=Stream(c)
        client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id=c.key,clean_session=True,
                           protocol=mqtt.MQTTv311,reconnect_on_failure=False)
        client.connect_timeout=5.
        client.max_queued_messages_set(96)
        if c.username:client.username_pw_set(c.username,c.password)
        if c.tls:client.tls_set_context(ssl.create_default_context())
        client.will_set(root+'/availability','offline',1,True)
        synced=None
        replay=0.
        failed=False
        def put(key,val):
            info=client.publish(key,val,qos=1,retain=True)
            if info.rc:raise ConnectionError()
            self.publications+=1
            return info
        def connected(m,u,flags,reason,props):
            nonlocal failed
            if reason.is_failure:
                self._error='access' if reason.value in (134,135) else 'network'
                failed=True
                return
            if self._stop.is_set():return
            result,mid=m.subscribe([(k,1) for k in routes]+[(k,0) for k in sorted(birth)])
            if result:failed=True
        def subscribed(m,u,mid,reasons,props):
            nonlocal failed
            if len(reasons)<len(routes) or any(t.is_failure for t in reasons[:len(routes)]):
                self._error='acl';failed=True;return
            self._since=time.monotonic()
            self.session+=1
            self.connections+=1
            self.online=True
            self.status='online'
        def inbound(m,u,msg):
            nonlocal replay
            if msg.retain or self._stop.is_set() or not self.online:return
            if msg.topic in birth:
                if msg.payload==b'online' and not replay:replay=time.monotonic()+1.
                return
            if msg.topic in routes:self._receive(routes[msg.topic],msg.payload,stream.view)
        client.on_connect=connected;client.on_subscribe=subscribed;client.on_message=inbound
        sock=None
        def step(timeout):
            nonlocal sock
            sock=client.socket()
            if sock is None:raise ConnectionError()
            pending=c.tls and sock.pending()>0
            rd,wr,_=select.select([sock,self._rx],[sock] if client.want_write() else [],[],0 if pending else timeout)
            if self._rx in rd:
                try:self._rx.recv(65536)
                except BlockingIOError:pass
            if (pending or sock in rd) and client.loop_read():raise ConnectionError()
            if (sock in wr or client.want_write()) and client.loop_write():raise ConnectionError()
            if client.loop_misc() or failed:raise ConnectionError()
        try:
            if client.connect(c.host,c.port,45):raise ConnectionError()
            start=time.monotonic()
            while not self._stop.is_set():
                now=time.monotonic()
                if not self.online and now-start>9:raise TimeoutError()
                current=self._view
                again=bool(replay and now>=replay)
                if self.online and current is not None and (current is not synced or again):
                    stream.sync(current,put,all_new=again)
                    synced=current
                    if again:replay=0.
                self.cpu_ns=time.thread_time_ns()-cpu
                delay=6. if self.online else 1.
                step(max(.01,min(delay,replay-now)) if replay and current is not None else delay)
            if self.online:
                # Aguardar o PUBACK final em segundo plano. Se não chegar, vale o testamento.
                ack=put(root+'/availability','offline')
                if self._forget:
                    def remove(key,payload):
                        nonlocal ack
                        ack=put(key,payload)
                    stream.forget(remove)
                end=time.monotonic()+1.3
                while not ack.is_published() and time.monotonic()<end:step(.08)
                if ack.is_published():
                    client.disconnect()
                    self.removed=self._forget
        finally:
            sock=client.socket()
            if sock is not None:
                try:sock.close()
                except OSError:pass
