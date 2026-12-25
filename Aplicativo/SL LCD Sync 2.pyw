# -*- coding: utf-8 -*-
"""SL LCD Sync 2 · Windows, Python 3.11+. Integração local, sem dependências externas."""
import math, statistics, colorsys, collections, copy, logging
from logging.handlers import RotatingFileHandler
import base64, ctypes, gzip, http.client, json, os, queue, socket, struct, sys
import threading, time, urllib.parse
from pathlib import Path
from contextlib import closing

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent / 'work' if HERE.name == 'outputs' else HERE
DATA = FOLDER / 'estado-sl2'
LEGACY = FOLDER / 'estado-sl' / 'restaurar.json'
PENDING = DATA / 'restaurar.json'
LI = Path(os.environ.get('PROGRAMDATA', r'C:\ProgramData')) / 'Lian-Li' / 'L-Connect 3'
TARGET = 'SL W_LCDG1'
ZONES = ('Inner','Outer')
NOW = time.monotonic
PACK = lambda n:struct.pack('<I', n)
SHORT = lambda n:struct.pack('<H', n)
def check(test, reason):
    if not test: raise RuntimeError(reason)

def readjson(f):
    return json.loads(gzip.decompress(f.read_bytes()))

def atomic(f, obj):
    tmp = f.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False),encoding='utf-8')
    tmp.replace(f)

def rgb(c):
    return tuple(c[k] for k in 'RGB')

def hexcolor(c):
    return '#%02X%02X%02X' % tuple(c)

def mean(cs):
    check(len(cs)>0,'A origem está sem LEDs.')
    return tuple(round(sum(v)/len(cs)) for v in zip(*cs))

class Fan:
    """Somente inventário, leitura e iluminação individual pelo serviço do fabricante."""
    def __init__(self):
        cfg=readjson(LI/'settings'/'common')
        check(cfg['ServicePort']==11021,'A porta do L-Connect mudou.')
        keys=[k for k in self.request({'action':'SyncControllerList'}) if k.lower().replace('\\\\','\\').startswith('usb\\vid_0416&pid_8040\\')]
        check(len(keys)==1,'Verifique o L-Wireless V1 no L-Connect.')
        self.key=base64.b64encode(keys[0].encode()).decode()
        self.mac = self.status()['MacStr']
        self.file = None
        for f in (LI/'device').glob('*/*.0'):
            try: x=readjson(f)
            except Exception: continue
            if (x.get('DeviceID')=='LWireless-Controller' and x.get('Type')=='Lighting'
                    and self.mac in x['Data'].get('FanLightingByScope',{})):
                self.file=f
                break
        check(self.file is not None, 'O perfil de iluminação não foi localizado.')

        self.path=LI / 'slv3' / 'config' / (self.mac.replace(':','')+'.effect')
        self.path.resolve().relative_to((LI/'slv3'/'config').resolve())
        check(self.path.is_file(),'Efeito da SL não encontrado no L-Connect.')
        self.curve=[]
        for f in (LI/'device').glob('*/*.0'):
            try:
                cfg=readjson(f)
                if cfg.get('DeviceID')=='LWireless-Controller' and cfg.get('Type')=='Fan':
                    rpm=cfg['Data'][self.mac]['RPMConfig']
                    if rpm.get('Reference')==0:
                        self.curve=[(item['Temperature'],item['Speed']) for item in rpm['Phases']]
                    break
            except (OSError,ValueError,TypeError,KeyError,EOFError):
                continue

    def request(self, params, data=None):
        # A única escrita permitida nesta ponte é a iluminação do grupo identificado.
        if params.get('action')=='Device':
            check(params.get('type') in ('FanGroupStatus','FanLightingSetting') and
                  params.get('devicePath')==self.key,'Operação incompatível.')
            if params['type']=='FanLightingSetting':
                check(data['MacStr']==self.mac and data['FanCount']==1 and data['LedNum']==40,
                      'Grupo de destino incorreto.')
        else:
            check(params.get('action') in ('SyncControllerList','SystemResource','GetMotherboardRPMSync','GetThermalAlertSettings'),
                  'Leitura não suportada.')
        with closing(http.client.HTTPConnection('localhost',11021,timeout=3)) as c:
            c.request('POST','/?'+urllib.parse.urlencode(params),
                b'' if data is None else json.dumps(data).encode(),
                {'Content-Type':'text/plain' if data is None else 'application/json'})
            r=c.getresponse()
            check(r.status==200,'O serviço do L-Connect não respondeu corretamente.')
            return json.loads(r.read(2_000_000))

    def status(self):
        found=[f for f in self.request(dict(action='Device',devicePath=self.key,type='FanGroupStatus'),{})
               if f.get('GroupName')==TARGET and f.get('bind_to_master') and f.get('FanNum')==1
               and f.get('LedNum')==40 and f['RecType'][0]==20 and f['BindLcd'][0]]
        check(len(found)==1 and getattr(self,'mac',found[0]['MacStr'])==found[0]['MacStr'],
              'Confira o emparelhamento da SL W_LCDG1.')
        return found[0]

    def profile(self):
        for i in range(4):
            try:
                x=readjson(self.file)['Data']
                return dict(zones=x['FanLightingByScope'][self.mac],last=x['FanLighting'][self.mac]['EffectScope'])
            except (OSError,ValueError,KeyError,EOFError,TypeError):
                if i==3: raise
                time.sleep(.09)

    def effect(self):
        for i in range(5):
            try:
                return json.loads(self.path.read_bytes())
            except (OSError,ValueError):
                if i==4:raise
                time.sleep(.045)

    def sensors(self):
        s=self.status()
        d=dict(rpm=s['Speeds'][0],pwm=s.get('IsPWMLineOn'),fg=s.get('IsFGOn'),
               speed=s['PWMS'][0],curve=self.curve,index=s['effect_index'])
        try:
            r=self.request({'action':'SystemResource'},{})
            d.update(cpu=r.get('CPUTemperature'),cpu_fan=r.get('CPUFanSpeed'),
                     cha=r.get('FanSpeeds',{}).get('Chassis1'),
                     mb=self.request({'action':'GetMotherboardRPMSync'},{}))
        except Exception:
            pass
        return d

    def check_lighting(self):
        # Cede a indicação visual ao aviso térmico do fabricante.
        cfg=self.request({'action':'GetThermalAlertSettings'},{})
        if any(cfg[k]['IsEnabled'] for k in ('Cpu','Gpu')):
            r=self.request({'action':'SystemResource'},{})
            for k in ('Cpu','Gpu'):
                if cfg[k]['IsEnabled']:
                    v=r.get(k.upper()+'Temperature')
                    check(isinstance(v,(int,float)) and 0<v<cfg[k]['Threshold']-2,
                          'Iluminação suspensa para preservar o alerta térmico do L-Connect.')
    def apply(self,b):
        check(not LEGACY.exists(),'Pause o SL LCD Sync anterior antes de usar a versão 2.')
        return self.request(dict(action='Device',devicePath=self.key,type='FanLightingSetting'),b)

def recv(s,n):
    buf=bytearray()
    while len(buf)<n:
        v=s.recv(n-len(buf))
        if not v:raise ConnectionError('Conexão encerrada.')
        buf.extend(v)
    return bytes(buf)

class Mirror:
    """Cliente somente leitura. Consulta as cores calculadas pelo Artemis."""
    def __init__(self):
        self.s=socket.create_connection(('127.0.0.1',6742),timeout=2)
        try:
            self.s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
            ver=int.from_bytes(self.call(0,40,PACK(4)),'little')
            check(ver>=4,'Versão do SDK OpenRGB incompatível.')
            self.call(0,50,b'SL LCD Sync\0')
            self.ids={}
            self.names={}
            n=int.from_bytes(self.call(0,0),'little')
            check(0<n<=128,'O OpenRGB está sem dispositivos.')
            for i in range(n):
                b=self.call(i,1,PACK(4))
                name=self.name(b)
                if name=='ASUS ROG STRIX B550-I GAMING':
                    self.ids[0]=i
                elif name=='Corsair Dominator Platinum':
                    self.ids[4 if 4 not in self.ids else 5]=i
                self.names[i]=name
        except Exception:
            self.close()
            raise
    def close(self):self.s.close()
    def call(self,i,cmd,data=b''):
        self.s.sendall(struct.pack('<4sIII',b'ORGB',i,cmd,len(data))+data)
        if cmd==50:return
        m,j,k,n=struct.unpack('<4sIII',recv(self.s,16))
        check(m==b'ORGB' and k==cmd and i==j and n<2**21,'A lista do OpenRGB mudou.')
        return recv(self.s,n)
    def name(self,d):
        return d[10:9+int.from_bytes(d[8:10],'little')].decode(errors='replace')
    def sample(self,src):
        if src==5:return self.leds(0)+self.leds(4)+self.leds(5)
        return self.leds((0,4,5)[src])
    def leds(self,idx):
        check(idx in self.ids,'Origem ausente no OpenRGB. Verifique os dispositivos.')
        i=self.ids[idx]
        b=self.call(i,1,PACK(4))
        check(self.name(b)==self.names[i],'A lista do OpenRGB mudou.')
        n=22 if idx==0 else 12
        pos=len(b)-4*n
        check(pos>=2 and b[pos-2:pos]==SHORT(n),'A quantidade de LEDs da origem mudou.')
        if idx==0:
            check(b'Aura Addressable 1, LED 20\0' in b,'Verifique a faixa ARGB da ASUS.')
            pos+=8   # dois conectores RGB antes dos 20 LEDs ARGB
        return [tuple(b[j:j+3]) for j in range(pos,len(b),4)]

# Modo opcional de dispositivo independente. SDK OpenRGB v4, somente no loopback.
def string(s):
    b=s.encode()+b'\0'
    return SHORT(len(b))+b

def description(colors,version=4):
    n=len(colors)
    title='SL W_LCDG1' if n==2 else 'SL W_LCDG1 - 40 entradas'
    b=PACK(4)+string(title)
    if version>=1:b+=string('Lian Li')
    b+=string('SL LCD Sync')+string('1.0')+string('SL-LCD-G1' if n==2 else 'SL-LCD-G1-IN40')+string('Local: SL LCD Sync')
    b+=SHORT(1)+PACK(0)+string('Direct')
    b+=b''.join(PACK(x) for x in [0,32]+[0]*(9 if version>=3 else 6)+[1])+SHORT(0)
    b+=SHORT(1)+string('SL LCD')+PACK(1)+PACK(n)*3+SHORT(0)
    if version>=4:b+=SHORT(0)
    b+=SHORT(n)
    for i in range(n):
        pos=i%20
        name=('Inner','Outer')[i] if n==2 else ('%s %s %02d' % ('AB'[i//20], 'Inner' if pos<12 else 'Outer',pos+1 if pos<12 else pos-11))
        b+=string(name)+PACK(i)
    b+=SHORT(n)+b''.join(bytes(c)+b'\0' for c in colors)
    return PACK(len(b)+4)+b

class Direct:
    def __init__(self,size=2):
        check(size in (2,40),'Quantidade de pontos incompatível.')
        self.size=size
        self.colors=None
        self.lock=threading.Lock()
        self.connected=set()
        self.stopped=threading.Event()
        self.server=socket.socket()
        try:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                self.server.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            self.server.bind(('127.0.0.1',6743))
            self.server.listen(3)
            self.server.settimeout(.75)
        except Exception:
            self.server.close()
            raise
        self.thread=threading.Thread(target=self.listen,daemon=True)
        self.thread.start()
    def close(self):
        self.stopped.set()
        self.server.close()
        with self.lock:
            for c in self.connected:
                try:c.shutdown(socket.SHUT_RDWR)
                except OSError:pass
        self.thread.join(1)
    def listen(self):
        while not self.stopped.is_set():
            try:c,_=self.server.accept()
            except TimeoutError:continue
            except OSError:break
            with self.lock:
                if len(self.connected)>=6 or self.stopped.is_set():
                    c.close()
                    continue
                self.connected.add(c)
            threading.Thread(target=self.client,args=(c,),daemon=True).start()
    def client(self,c):
        token=object()
        with c:
            c.settimeout(10)
            ver=0
            colors=[(0,0,0)]*self.size
            try:
                while not self.stopped.is_set():
                    m,i,k,n=struct.unpack('<4sIII',recv(c,16))
                    if m!=b'ORGB' or i!=0 or n>4096:return
                    d=recv(c,n)
                    ans=None
                    if k==40:
                        ver=min(int.from_bytes(d,'little'),4)
                        ans=PACK(4)
                    elif k==0:ans=PACK(1)
                    elif k==1:ans=description(colors,min(ver,int.from_bytes(d,'little')) if n==4 else ver)
                    elif k in (150,200):ans=PACK(6)+SHORT(0)
                    elif k in (1050,1051,1052):
                        if k==1052:
                            if n!=8:return
                            j=int.from_bytes(d[:4],'little')
                            if j>=self.size:return
                            colors[j]=tuple(d[4:7])
                        else:
                            if k==1051:
                                if d[4:8]!=PACK(0):return
                                d=d[:4]+d[8:]
                            if len(d)!=6+4*self.size or d[4:6]!=SHORT(self.size):return
                            colors=[tuple(d[p:p+3]) for p in range(6,len(d),4)]
                        with self.lock:
                            self.owner=token
                            self.colors=colors.copy()
                    elif k not in (50,1100,1101,1102):return
                    if ans is not None:c.sendall(struct.pack('<4sIII',b'ORGB',0,k,len(ans))+ans)
            except (OSError,ValueError,struct.error):pass
            finally:
                with self.lock:
                    self.connected.discard(c)
                    if getattr(self,'owner',None) is token:self.colors=None



# Leitura limitada do formato TinyUZ, conforme https://github.com/sisong/tinyuz
def unpack(payload,cap=40*3*4096):
    if not 4<len(payload)<=20000:raise ValueError("invalid input length")
    tokens=iter(payload[4:])
    out=bytearray()
    acc=count=0
    lit=False
    last=1
    def bits(n):
        nonlocal acc,count
        if n>count:
            acc|=next(tokens)<<count
            count+=8
        mask=(1<<n)-1
        value=acc&mask
        acc>>=n
        count-=n
        return value
    def number(n):
        val=0
        for _ in range(24):
            val=(val<<n)+bits(n)
            if not bits(1):return val
            val+=1
        raise ValueError('bad length')
    while len(out)<=cap:
        if bits(1):
            out.append(next(tokens))
            lit=True
            continue
        length=number(1)
        if lit and bits(1):distance=last
        else:
            distance=next(tokens)
            if distance>=128:distance=distance+(number(2)<<7)
            if distance>2687:length+=1
        lit=False
        if distance:
            if distance>len(out) or length+2>cap-len(out):raise ValueError('invalid range')
            last=distance
            for _ in range(length+2):out.append(out[-distance])
        elif length==1:
            block=number(2)+15
            if block>cap-len(out):raise ValueError('invalid block')
            for _ in range(block):out.append(next(tokens))
            lit=True
        elif length==2:
            acc=count=0
            last=1
        elif length==3:
            return bytes(out)
        else: raise ValueError('bad tag')
    raise ValueError('invalid size')
def expand(effect):
    check(effect['led_num']==40,'Tamanho de efeito inválido.')
    blob=base64.b64decode(effect['data'])
    raw=unpack(blob)
    if len(raw)%120: raise ValueError(('unexpected rows',len(raw)))
    return [tuple(tuple(frame[i:i+3]) for i in range(0,120,3)) for frame in (raw[j:j+120] for j in range(0,len(raw),120))]

# L-Connect mantém uma entrada All antiga após voltar ao controle por zonas.
# O último comando e as entradas ativas identificam o efeito de fato.
def snapshot(p):
    z=p['zones']
    if p['last']==2 and 'All' in z:
        return [z['All']]
    if PENDING.exists() and p['last'] in (0,1) and sum(k in z for k in ZONES)==1:
        return [z[k] for k in ZONES if k in z and z[k]['EffectScope']==p['last']]
    check(all(k in z for k in ZONES) and p['last'] in (0,1),
          'Escolha o controle individual das duas zonas no L-Connect.')
    return sorted((z[k] for k in ZONES),key=lambda t:t['EffectScope']==p['last'])

def command(fan, t):
    return dict(MacStr=fan.mac, FanCount=1,LedNum=40,SLV3Mode=t['Slv3Effect'],Scope=t['EffectScope'],
                TLV2Mode=t['TLEffect'],SLINFWMode=t['SLINFEffect'],H2Mode=t['H2Effect'],
                CLMode=t['CLEffect'],SLV4Mode=t['Slv4Effect'],Speed=t['SpeedType'],
                Direction=t['iDir'],Brightness=t['BrightnessType'],Color=t['UserColors'],MergeMode=t['UIEffect'])

def actions(fan):
    return [command(fan,v) for v in snapshot(fan.profile())]

def signature(a):
    return (a['Scope'],a['SLV3Mode'],a['Speed'],a['Brightness'],a['Direction'],
            tuple(rgb(c) for c in a['Color']))

def fingerprint(aa):
    return {a['Scope']:signature(a) for a in aa}

def combine(aa,b):
    if b['Scope']==2:return [b]
    return [a for a in aa if a['Scope'] not in (2,b['Scope'])]+[b]

def clamp(color):
    c=tuple(max(0,min(255,round(v))) for v in color)
    # O serviço normaliza brancos intensos acima do limite total de canais.
    # Preserva a tonalidade e evita confundir essa correção com uma edição do usuário.
    return tuple(int(v*599/sum(c)) for v in c) if sum(c)>599 else c

def intended(base,scope,mode,colors,speed,reverse):
    src=next((a for a in base if a['Scope']==scope),base[-1])
    cs=[dict(R=r,G=g,B=b,A=255) for r,g,b in map(clamp,colors)]
    cs.extend([cs[-1]]*(4-len(cs)))
    bright=min(b['Brightness'] for b in base) if scope==2 else src['Brightness']
    return dict(src,Scope=scope,SLV3Mode=mode,Speed=speed,Direction=int(reverse),Color=cs,Brightness=bright)

class ManualChange(RuntimeError):pass

def metadata(e):
    seq=expand(e)
    check(0<len(seq)<=4096 and 0<e['interval']<=65536,'Animação inválida.')
    # Período no cabeçalho de rádio em passos de 0,625 ms.
    rate=1600.0/e['interval']
    moving=len(set(seq))>1
    outer_main=bool(moving and all(f[:12]==seq[0][:12] and f[20:32]==seq[0][20:32] for f in seq))
    return dict(first=seq[0],frames=seq,n=len(seq),rate=rate if moving else 0.0,
                paths=len(set(zip(*seq))),unique=len(set(seq)),peak=max(max(map(max,s)) for s in seq),
                shade=max(len(set(f)) for f in seq),
                index=e['effect_index'],outer_main=outer_main,sub=e.get('total_sub_frame',0),
                subperiod=e.get('sub_interval',0),start=NOW())

class Session:
    def __init__(self,fan):
        self.fan=fan
        self.base=self.current=actions(fan)
        self.active=False
        self.count=0
        self.rtt=None
        self.candidates=[]
        self.last_index=None
        check(not LEGACY.exists(),'Pause a versão anterior para evitar dois controles de luz.')
        if PENDING.exists():
            rec=json.loads(PENDING.read_text(encoding='utf-8'))
            check(rec['device']==fan.mac,'A cópia de recuperação pertence a outra fan.')
            if fingerprint(self.current) in [fingerprint(s) for s in rec['candidates']]:
                self.base=rec['base']
                self.active=True
                self.candidates=rec['candidates']
            else:
                PENDING.unlink(missing_ok=True)
                raise ManualChange('O L-Connect mudou enquanto o app estava fechado. Mantive a escolha atual.')
        check(set(fingerprint(self.base)) in ({0,1},{2}), 'O perfil de luz está incompleto.')
        for b in self.base:
            check(b['Scope'] in (0,1,2) and b['SLV3Mode'] in range(1,26) and b['MacStr']==fan.mac
                  and b['FanCount']==1 and b['LedNum']==40 and 0<len(b['Color'])<=4,
                  'Escolha um efeito individual simples no L-Connect antes de começar.')

    def guard(self):
        check(not LEGACY.exists(),'A versão anterior assumiu a luz. Pause-a antes de continuar.')
        p=actions(self.fan)
        if fingerprint(self.current)!=fingerprint(p):
            self.active=False
            PENDING.unlink(missing_ok=True)
            raise ManualChange('O perfil mudou no L-Connect. Mantive sua nova iluminação.')

    def response_pause(self,attempt,partial):
        # A edição anterior continua com o intervalo original. O Studio
        # pode aguardar mais quando o grupo ainda não recebeu a nova cor.
        delays=getattr(type(self.fan),'LIGHT_ACK_STEPS',(.075,))
        return delays[0] if partial else delays[min(attempt,len(delays)-1)]

    def wait_idle(self,timeout=6):
        until=NOW()+timeout
        while True:
            d=self.fan.status()
            if not d['changingEffect']:return d
            check(NOW()<until,'A fan ainda está aplicando um efeito.')
            time.sleep(.12)

    def commit(self,commands,restore=False):
        d=self.wait_idle()
        self.guard()
        self.fan.check_lighting()
        if not restore:
            check(self.fan.effect()['effect_index']==d['effect_index'],
                  'O efeito do rádio mudou. Verifique a sincronização no L-Connect.')
        if not restore:
            check(d['Speeds'][0]>0,'A SL informa zero RPM. Confira a refrigeração antes de continuar.')
        states=[self.current]
        for b in commands:
            states.append(combine(states[-1],b))
        self.candidates=states
        atomic(PENDING,dict(device=self.fan.mac,base=self.base,candidates=states))
        self.active=True
        t0=NOW()
        for b in commands:
            check(self.fan.apply(b) is True,'O L-Connect recusou a mudança de cor.')
        # Não basta receber HTTP 200. Confere o registro do serviço e o ID devolvido pelo rádio.
        end=NOW()+7
        expected=fingerprint(states[-1])
        while True:
            saved=actions(self.fan)
            if fingerprint(saved)==expected:break
            check(NOW()<t0+1.6,'O L-Connect alterou os parâmetros recebidos. Confira a cor.')
            time.sleep(.08)
        self.current=saved
        ef=self.fan.effect()
        while ef['effect_index']==d['effect_index'] and NOW()-t0<1:
            time.sleep(.06)
            ef=self.fan.effect()
        t_ack=None
        attempt=0
        while NOW()<end:
            time.sleep(min(self.response_pause(attempt,t_ack is not None),max(0.,end-NOW())))
            if NOW()>=end:break
            attempt+=1
            after=self.fan.status()
            current_file=self.fan.effect()
            if current_file['effect_index']!=ef['effect_index']:
                ef=current_file
                t_ack=None
                attempt=0
            if after['effect_index']==ef['effect_index']:
                if t_ack is None:t_ack=NOW()
                if not after['changingEffect']:break
            else:
                t_ack=None
        check(t_ack is not None and NOW()<end and not after['changingEffect'],
              'A fan não confirmou o efeito. Verifique a conexão sem fio.')
        self.guard()
        check(self.fan.effect()['effect_index']==ef['effect_index'],'O efeito mudou durante o envio.')
        self.last_index=ef['effect_index']
        self.rtt=round(t_ack-t0,3)
        if not restore:self.count+=1
        return ef

    def restore(self):
        if not self.active:return
        actual=actions(self.fan)
        if fingerprint(actual) in [fingerprint(v) for v in self.candidates]:
            self.current=actual
        self.guard()
        if fingerprint(self.current)!=fingerprint(self.base) or self.current[-1]['Scope']!=self.base[-1]['Scope']:
            self.commit(self.base,True)
        self.guard()
        check(fingerprint(self.current)==fingerprint(self.base),'Confira a restauração no L-Connect.')
        PENDING.unlink(missing_ok=True)
        self.active=False

EFFECTS={
    5: ('Rastro',2,'Uma faixa de luz percorre os 40 LEDs sobre uma cor de fundo.'),
    6: ('Meteoro',4,'Um ponto percorre as duas barras e deixa um rastro curto.'),
    30: ('Pulso e fundo',2,'Uma zona pulsa suavemente enquanto a outra mantém a cor de fundo.'),
    31: ('Pulso duplo',2,'As zonas interna e externa pulsam juntas, cada uma com sua cor.'),
    8: ('Alternar',2,'Metades opostas acendem e apagam suavemente em duas cores.'),
    7: ('Órbita',3,'Três cores percorrem as barras em blocos, com espaços escuros.'),
    11: ('Onda de cor',4,'As cores da paleta avançam e preenchem as barras.'),
    25: ('Cintilar',4,'Pontos de luz surgem e desaparecem de forma gradual.'),
    4: ('Respirar',1,'O contorno inteiro varia de intensidade, sem trocar de cor a cada quadro.'),
    3: ('Duas zonas ao vivo',2,'As zonas interna e externa recebem juntas as últimas cores da fonte.'),
}
SOURCES=('Faixa ARGB da ASUS','Corsair 1','Corsair 2','Artemis · 2 entradas','Artemis · 40 entradas','ASUS + duas Corsair')
SIZES=(20,12,12,2,40,44)
SPEEDS=('Muito lenta','Lenta','Média','Rápida','Máxima')
DEF=dict(mode=5,source=0,speed=3,reverse=False,select=False,points=[0,19,6,13])
def getcfg():
    try:
        x=json.loads((DATA/'opcoes.json').read_text(encoding='utf-8'))
        if (x['source'] in range(len(SOURCES)) and x['mode'] in EFFECTS and x['speed'] in range(3,8)
                and len(x['points'])==4 and all(isinstance(v,int) and v in range(SIZES[x['source']]) for v in x['points'])
                and type(x['reverse'])==bool and type(x['select'])==bool):
            return dict(DEF,**x)
    except Exception:pass
    return copy.deepcopy(DEF)

def delta(a,b):
    return max(abs(u-v) for u,v in zip(a,b))
def blend(a,b,t):
    return tuple(round((1-t)*u+t*v) for u,v in zip(a,b))
def light(c):
    return (3*c[0]+5*c[1]+2*c[2])/10

def center(cs):
    return tuple(round(statistics.median(col)) for col in zip(*cs))
def luminance_palette(raw):
    # Extrai detalhes claros sem perder a cor dominante da faixa. Cores raras isoladas
    # não devem mudar a cena nem transformar os brancos em preto ao girar o matiz.
    a=sorted(raw,key=light)
    n=len(a)
    def part(p,q):
        return a[min(n-1,int(p*n)):max(int(p*n)+1,int(q*n))]
    low=center(part(.03,.20))
    high=center(part(.992,.9999))
    mid=center(part(.32,.68))
    hue=[p for p in raw if max(p)-min(p)>35 and max(p)>60]
    if hue:
        bins=collections.defaultdict(list)
        for c in hue:
            h=colorsys.rgb_to_hsv(*c)[0]
            bins[round(h*12)%12].append(c)
        largest=max(bins,key=lambda i:len(bins[i]))
        strong=sorted(bins[largest],key=lambda c:max(c)-min(c))
        if len(strong)>.55*len(hue):
            vivid=center(strong[int(.87*len(strong)):])
            mid=blend(mid,vivid,.88)
        elif len(bins)>2:
            # Ao variar pelo espectro, conserva cores reais em vez de uma média cinza.
            picks=[]
            for b in sorted(bins,key=lambda k:(-len(bins[k]),k)):
                col=mean(bins[b])
                if all(delta(cl,col)>63 for cl in picks):picks.append(col)
                if len(picks)==4:break
            if len(picks)>=3:
                picks.sort(key=lambda c:colorsys.rgb_to_hsv(*c)[0])
                return tuple(map(clamp,(picks+[picks[0]])[:4]))
    if delta(high,mid)<18 and delta(low,mid)>38:high,low=low,high
    if delta(low,mid)<22:low=center(part(.72,.86))
    return tuple(map(clamp,(high,mid,low,blend(mid,high,.52))))

def slots(cfg,row,window):
    mode=cfg['mode']; n=len(row)
    if cfg['select']:
        return tuple(clamp(row[k%n]) for k in cfg['points'])
    if mode==3:
        if n==40:
            return tuple(map(clamp,(mean(row[:12]+row[20:32]),mean(row[12:20]+row[32:]))))
        width=max(1,n//5)
        return tuple(map(clamp,(mean(row[:width]),mean(row[-width:]))))
    if n==2:
        a,b=map(clamp,row)
        return (a,b,blend(a,b,.33),blend(a,b,.66))
    a,b,c,d=luminance_palette(window)
    if mode in (5,8,30,31):return (a,b)
    if mode==4:return (b,)
    if mode==7:return (a,b,c)
    if mode==11:return (c,b,a,d)
    return (a,b,c,d)

class Scene:
    """Usa os quadros recentes para atualizar cores sem reiniciar a animação a cada amostra."""
    def __init__(self):
        self.history=collections.deque(maxlen=100)
        self.last_eval=-100
        self.last=None
        self.last_t=-100
        self.changed=None
        self.first=None
        self.anchor=None
        self.still=None
        self.last_conf=None
    def step(self,cfg,row,t):
        mode=cfg['mode']
        conf=(mode,cfg['source'],cfg['speed'],cfg['reverse'],cfg['select'],tuple(cfg['points']))
        if self.last_conf!=conf or (self.history and t-self.history[-1][0]>3):
            self.__init__()
            self.last_conf=conf
        if not self.history:self.first=t
        row=tuple(row)
        if self.anchor is None or max(delta(u,v) for u,v in zip(row,self.anchor))>=5:
            self.anchor=row
            self.still=t
        self.history.append((t,row))
        while self.history and t-self.history[0][0]>11.5:self.history.popleft()
        stable=t-self.still>.6
        if (not self.last and mode!=3 and not cfg['select'] and t-self.first<.64
                and any(max(c)>3 for c in row)):return None
        dark=max(map(max,row))<4
        auto=not cfg['select'] and mode!=3 and len(row)>2
        if auto and not stable and not dark and self.last and t-self.last_eval<.22:return None
        self.last_eval=t
        if stable or dark or not auto:raw=list(row)
        else:raw=[c for tick,r in self.history for c in r]
        count=EFFECTS[mode][1]
        colors=slots(cfg,row,raw)[:count]
        if self.last:
            dist=max(delta(a,b) for a,b in zip(self.last,colors))
            age=t-self.last_t
            if not dist and (stable or dark or not auto):
                self.changed=None
                return None
            if mode==3:
                if age<.40 or (dist<10 and not stable):return None
            elif (stable and age>=1) or dark:
                self.history.clear()
                self.history.append((t,row))
            elif cfg['select'] or cfg['source']==3:
                if dist<28 or age<1.6:return None
            else:
                recent=[c for ts,r in self.history if t-ts<=.7 for c in r]
                newest=slots(cfg,row,recent)[:count]
                def chroma(c):
                    return tuple(round(255*x/max(35,max(c))) for x in c)
                # Mudança rápida de tema. Uma única faixa branca em movimento não basta.
                old_base=self.last[0 if mode==4 else 1]
                new_base=newest[0 if mode==4 else 1]
                shift=delta(chroma(old_base),chroma(new_base))
                if shift>95 and age>1.1 and delta(old_base,new_base)>70:
                    colors=newest
                    self.history.clear()
                    self.history.append((t,row))
                else:
                    if age<3.6 or dist<42:
                        self.changed=None
                        return None
                    if self.changed is None:self.changed=t
                    if t-self.changed<1.25:return None
        self.changed=None
        self.last=colors
        self.last_t=t
        return colors

def resolve_colors(cfg,colors,base):
    if cfg['mode']==3:
        return [intended(base,scope,3,[colors[i]],7,False) for i,scope in enumerate((1,0))]
    if cfg['mode'] in (30,31):
        scopes=(0,1) if cfg['mode']==30 and cfg['reverse'] else (1,0)
        return [intended(base,scope,4 if i==0 or cfg['mode']==31 else 3,[colors[i]],cfg['speed'],False)
                for i,scope in enumerate(scopes)]
    return [intended(base,2,cfg['mode'],colors,cfg['speed'],cfg['reverse'] and cfg['mode'] in (5,6,7,11))]

def fmt_error(exc):
    if isinstance(exc,StopIteration):return 'Efeito de iluminação incompleto. Verifique o L-Connect.'
    if isinstance(exc,ConnectionRefusedError):return 'Verifique se o L-Connect e o servidor do OpenRGB estão ativos.'
    if isinstance(exc,TimeoutError):return 'O serviço demorou a responder. Confira a conexão e tente de novo.'
    if getattr(exc,'winerror',None)==10048:return 'Porta 6743 ocupada. Feche a outra ponte ou selecione a faixa ARGB.'
    return str(exc) or type(exc).__name__

class Sampler:
    """A amostragem do OpenRGB independe do tempo de confirmação no rádio."""
    def __init__(self,src,emit):
        self.emit=emit
        self.src=src
        self.stopped=threading.Event()
        self.io=Direct(SIZES[src]) if src in (3,4) else Mirror()
        self.frames=queue.Queue(maxsize=32)
        self.thread=threading.Thread(target=self.worker,daemon=True)
        self.thread.start()
    def worker(self):
        try:
            last=None
            while not self.stopped.is_set():
                t=NOW()
                row=self.io.colors if self.src in (3,4) else self.io.sample(self.src)
                if self.stopped.is_set():break
                if row!=last:
                    self.emit('input',row or [])
                    last=row
                if self.frames.full():
                    try:self.frames.get_nowait()
                    except queue.Empty:pass
                self.frames.put_nowait((t,row))
                self.stopped.wait(max(.04,.125-(NOW()-t)))
        except Exception as e:
            if not self.stopped.is_set():
                self.error=e
    def close(self):
        self.stopped.set()
        self.io.close()
        self.thread.join(.8)
    def take(self):
        if getattr(self,'error',None):raise self.error
        try:fr=self.frames.get(timeout=.35)
        except queue.Empty:return []
        out=[fr]
        while not self.frames.empty():out.append(self.frames.get_nowait())
        return out

def session_loop(stop,getcfg_live,emit,restore_only=False):
    live=src=None
    error=None
    try:
        f=Fan()
        live=Session(f)
        if live.active:
            emit('status','Recuperando as cores anteriores…')
            live.restore()
        emit('sensors',f.sensors())
        emit('preview',metadata(f.effect()))
        if restore_only:return
        cfg=getcfg_live()
        src=Sampler(cfg['source'],emit)
        scene=Scene()
        last_poll=0
        prev=None
        last_touch=0
        waiting=False
        invalid_rpm=0
        last_reply=NOW()
        emit('status','Lendo as cores do Artemis…')
        while not stop.is_set():
            cfg=getcfg_live()
            check(cfg['source']==src.src,'Pause antes de trocar a origem.')
            if NOW()-last_poll>2.1:
                if live.active:live.guard()
                d=f.sensors()
                emit('sensors',d)
                last_poll=NOW()
                invalid_rpm=(invalid_rpm+1) if not d.get('rpm') else 0
                check(invalid_rpm<2,'A SL informa zero RPM. Confira a refrigeração no L-Connect.')
            batch=src.take()
            if not batch:
                check(NOW()-last_reply<3,'O OpenRGB parou de responder.')
                continue
            last_reply=NOW()
            tick,row=batch[-1]
            if not row:
                if not waiting:
                    emit('input',[])
                    emit('status','Aguardando o Artemis na porta 6743')
                    if live.active:
                        live.restore()
                        emit('preview',metadata(f.effect()))
                        scene=Scene()
                    waiting=True
                continue
            waiting=False
            # Se o rádio estava ocupado, não reenvia o passado. Mantém só as amostras
            # necessárias para escolher a paleta e decide com base no último quadro.
            if len(batch)>1 and scene.last_conf is not None:
                for t,r in batch[:-1]:
                    if r:scene.history.append((t,tuple(r)))
            colors=scene.step(cfg,row,tick)
            if colors is None:continue
            if stop.is_set():break
            cmds=resolve_colors(cfg,colors,live.base)
            if fingerprint(cmds)==fingerprint(live.current):
                emit('status','Cores em sincronia')
                emit('palette',colors)
                continue
            if stop.wait(max(0,.075-(NOW()-last_touch))):break
            if stop.is_set():break
            if cfg!=getcfg_live():
                scene=Scene()
                continue
            if not live.count or prev!=cfg['mode']:emit('status','Aguardando confirmação da fan…')
            prev=cfg['mode']
            if len(cmds)==2 and len(live.current)==2:
                now=fingerprint(live.current)
                cmds=[c for c in cmds if now.get(c['Scope'])!=signature(c)]
            ef=live.commit(cmds)
            last_touch=NOW()
            info=metadata(ef)
            emit('preview',info)
            emit('ack',live.count,live.rtt)
            emit('palette',colors)
            emit('status','Em sincronia' if cfg['mode']==3 else 'Animação em reprodução')
            logging.info('Efeito %s · %d quadros · %.2f fps programados · retorno %.2f s',
                         cfg['mode'],info['n'],info['rate'],live.rtt)
    except Exception as e:
        error=fmt_error(e)
        logging.exception('Pausa')
    finally:
        if src:
            try:src.close()
            except Exception:logging.exception('Encerrando leitura')
        if live and live.active:
            emit('status','Restaurando a iluminação…')
            try:
                live.restore()
                emit('preview',metadata(live.fan.effect()))
                emit('sensors',live.fan.sensors())
                logging.info('Cores anteriores confirmadas')
            except Exception as e:
                logging.exception('Restaurando')
                error=fmt_error(e)
        emit('done',error)
    return error

import tkinter as tk
from tkinter import ttk

BG='#0c1018'
PANEL='#141c29'
FIELD='#202c3e'
HOVER='#2c3b50'
FG='#f0f5ff'
SOFT='#adbed5'
ACCENT='#72edca'
ALERT='#ffc478'
EDGE='#354359'
BLUE='#98baff'

def num(v):
    return '—' if not isinstance(v,(int,float)) else f'{int(v):,}'.replace(',','.')
def dec(v,d=1):
    return '—' if not isinstance(v,(int,float)) else f'{v:.{d}f}'.replace('.',',')
def onoff(v):
    return 'sim' if v is True else 'não' if v is False else '—'

def sample_frame(md,t):
    # A fase é indicativa. O índice do efeito recebido não expõe o relógio interno.
    if not md['rate']:return md['first']
    elapsed=max(0,t-md['start'])
    a=md['frames'][int(elapsed*md['rate'])%md['n']]
    if md['subperiod'] and 0<md['sub']<=md['n']:
        b=md['frames'][int(elapsed*1600/md['subperiod'])%md['sub']]
        if md.get('outer_main'):a,b=b,a
        a=a[:12]+b[12:20]+a[20:32]+b[32:40]
    return a

def read_idle(post,source,with_source=True):
    try:
        f=Fan()
        post('sensors',f.sensors())
        try:post('preview',metadata(f.effect()))
        except Exception:logging.exception('Leitura da prévia')
        if with_source and source not in (3,4):
            try:
                with closing(Mirror()) as m:post('sample',source,m.sample(source))
            except Exception:
                post('sample',source,[])
    except Exception as e:
        post('note',fmt_error(e))
    finally:post('inspected')

class App:
    def __init__(self,root):
        self.root=root
        self.cfg=getcfg()
        self.pending_cfg=self.cfg
        self.last_edit=0
        self.events=queue.Queue()
        self.stop=None
        self.worker=None
        self.closing=self.inspecting=self.stopping=False
        self.next_peek=0
        self.batch_count=0
        self.err=None
        self.sensors={}
        self.last_sensor=None
        self.preview=None
        self.swatches=[]
        self.palette=[]
        self.row=[]
        self.slot=0
        self.tab=-1
        self.preview_items=[]
        self.preview_cache=None
        self.tiles=[]
        self.inspect_id=0
        self.scale=min(1.6,max(.8,min(root.winfo_fpixels('1i')/96,(root.winfo_screenheight()-96)/656)))
        q=self.q
        root.title('SL LCD Sync 2')
        root.configure(background=BG)
        root.minsize(q(720),q(640))
        root.geometry('%dx%d'%(q(766),q(656)))
        root.protocol('WM_DELETE_WINDOW',self.finish)
        self.style=ttk.Style(root)
        self.style.theme_use('clam')
        self.style.configure('SL.TCombobox',fieldbackground=FIELD,background=FIELD,foreground=FG,
                             arrowcolor=ACCENT,arrowsize=q(14),bordercolor=EDGE,padding=q(6),
                             lightcolor=FIELD,darkcolor=FIELD,selectbackground=FIELD,selectforeground=FG)
        self.style.map('SL.TCombobox',fieldbackground=[('disabled',PANEL),('readonly',FIELD)],
                       foreground=[('disabled',SOFT),('readonly',FG)],
                       selectbackground=[('disabled',PANEL),('readonly',FIELD)],
                       selectforeground=[('disabled',SOFT),('readonly',FG)],
                       arrowcolor=[('disabled',EDGE),('readonly',ACCENT)],bordercolor=[('focus',ACCENT)])
        for k,v in (('background',FIELD),('foreground',FG),('selectBackground',HOVER),('selectForeground',ACCENT),('font',self.font(14))):
            root.option_add('*TCombobox*Listbox.'+k,v)
        self.body=self.box(root)
        self.body.pack(fill='both',expand=True,padx=q(23),pady=q(18))
        head=self.box(self.body)
        head.pack(fill='x')
        name=self.box(head)
        name.pack(side='left',anchor='n')
        self.label(name,'SL LCD Sync',25,FG,True).pack(anchor='w')
        self.label(name,'SL W_LCDG1    /    L-Wireless    /    40 LEDs',12,SOFT).pack(anchor='w')
        self.badge=self.label(head,'  PAUSADO  ',11,ACCENT,True,bg=FIELD)
        self.badge.pack(side='right',pady=q(7),ipady=q(5))
        self.temp=self.label(head,'CPU  — °C',14,SOFT,True)
        self.temp.pack(side='right',padx=q(15))
        self.rpm=self.label(head,'— RPM',17,FG,True)
        self.rpm.pack(side='right')
        nav=self.box(self.body)
        nav.pack(fill='x',pady=(q(17),q(11)))
        self.nav=[]
        for i,name in enumerate(('Iluminação','Pontos de cor','Refrigeração')):
            btn=self.btn(nav,name,lambda j=i:self.show(j),BG,SOFT,13,5)
            btn.pack(side='left',padx=(0,q(4)))
            self.nav.append(btn)
        self.sender=self.label(nav,'',12,SOFT)
        self.sender.pack(side='right')
        foot=self.box(self.body)
        foot.pack(side='bottom',fill='x',pady=(q(8),0))
        deck=self.box(foot)
        deck.pack(side='bottom',fill='x')
        self.go=self.btn(deck,'Iniciar sincronização',self.toggle,ACCENT,BG,15,10)
        self.go.pack(side='left',fill='x',expand=True)
        self.help_btn=self.btn(deck,'Guia',self.help,FIELD,FG,14,10)
        self.help_btn.pack(side='left',padx=(q(10),0))
        self.minimize=self.btn(deck,'Minimizar',root.iconify,FIELD,FG,14,10)
        self.minimize.pack(side='left',padx=(q(10),0))
        self.msg=self.label(foot,'',13,SOFT)
        self.msg.configure(wraplength=q(663),justify='left')
        self.msg.pack(side='bottom',anchor='w',pady=(q(3),q(9)))
        self.panel=self.box(self.body)
        self.panel.pack(fill='both',expand=True)
        self.tabs=[self.box(self.panel) for _ in range(3)]
        self.build_effects(self.tabs[0])
        self.build_points(self.tabs[1])
        self.build_monitor(self.tabs[2])
        self.update_cfg()
        self.show(0)
        self.ready()
        self.root.after(70,self.poll)
        self.root.after(30,self.animate)
        self.root.after(160,self.peek)
        self.root.bind('<Control-Key-1>',lambda e:self.show(0))
        self.root.bind('<Control-Key-2>',lambda e:self.show(1))
        self.root.bind('<Control-Key-3>',lambda e:self.show(2))
    def help(self):
        try:os.startfile(HERE/'Guia SL LCD Sync 2.html')
        except OSError:self.message('Deixe o guia HTML na mesma pasta desta versão.',ALERT)
    def q(self,x):return round(x*self.scale)
    def font(self,size,heavy=False):
        return ('Segoe UI',-max(10,self.q(size)),'bold' if heavy else 'normal')
    def box(self,parent,bg=None,**kw):
        return tk.Frame(parent,bg=bg or parent['bg'],bd=0,highlightthickness=0,**kw)
    def label(self,parent,text,size=13,color=FG,bold=False,bg=None):
        return tk.Label(parent,text=text,font=self.font(size,bold),fg=color,bg=bg or parent['bg'],
                        bd=0,highlightthickness=0,padx=0,pady=0,anchor='w',justify='left')
    def btn(self,p,title,cmd,bg=FIELD,fg=FG,size=13,pady=7):
        return tk.Button(p,text=title,command=cmd,font=self.font(size,True),bg=bg,fg=fg,relief='flat',
                         activebackground='#b0f9e3' if bg==ACCENT else HOVER,
                         activeforeground=BG if bg==ACCENT else FG,bd=0,padx=self.q(15),
                         pady=self.q(pady),highlightthickness=0,cursor='hand2',disabledforeground='#7689a6')
    def combo(self,p,vals,cmd,width=15):
        w=ttk.Combobox(p,style='SL.TCombobox',values=vals,width=width,font=self.font(14),
                       state='readonly',height=11,exportselection=False)
        w.bind('<<ComboboxSelected>>',lambda e:cmd(w.current()))
        w.bind('<MouseWheel>',lambda e:'break')
        return w
    def canvas(self,p,height):
        return tk.Canvas(p,bg=p['bg'],bd=0,highlightthickness=0,height=self.q(height),width=1)
    def switch(self,p,title,var,cmd):
        return tk.Checkbutton(p,text=title,variable=var,command=cmd,fg=FG,bg=p['bg'],
                              activebackground=p['bg'],activeforeground=ACCENT,selectcolor=FIELD,
                              disabledforeground='#6d819d',bd=0,highlightthickness=0,anchor='w',
                              font=self.font(13),padx=0,pady=0,cursor='hand2')
    def show(self,i):
        if self.tab>=0:self.tabs[self.tab].pack_forget()
        for k,b in enumerate(self.nav):
            b.configure(bg=FIELD if k==i else BG,fg=ACCENT if k==i else SOFT)
        self.tab=i
        self.tabs[i].pack(fill='both',expand=True)
        if i==0:self.invalidate()
        if i==1:self.draw_source()
        if i==2:self.draw_curve()
    def build_effects(self,p):
        q=self.q
        split=self.box(p,PANEL)
        split.pack(fill='x')
        block=self.box(split)
        block.pack(fill='x',padx=q(16),pady=(q(11),q(13)))
        for j,c in enumerate((33,40,27)):block.columnconfigure(j,weight=c)
        for i,name in enumerate(('Efeito na fan','Origem das cores','Velocidade da luz')):
            self.label(block,name,12,SOFT,True).grid(row=0,column=i,sticky='w',pady=(0,q(5)))
        self.mode=self.combo(block,[a[0] for a in EFFECTS.values()],lambda i:self.edit(mode=list(EFFECTS)[i]),15)
        self.source=self.combo(block,SOURCES,self.new_source,19)
        self.speed=self.combo(block,SPEEDS,lambda i:self.edit(speed=7-i),11)
        for j,w in enumerate((self.mode,self.source,self.speed)):
            w.grid(row=1,column=j,sticky='ew',padx=(0,q(10 if j!=2 else 0)))
        self.rev=tk.BooleanVar(master=self.root)
        self.revbtn=self.switch(block,'Inverter direção',self.rev,lambda:self.edit(reverse=self.rev.get()))
        self.revbtn.grid(row=2,column=2,sticky='w',pady=(q(10),0))
        self.origin=self.label(block,'',12,ACCENT,True)
        self.origin.grid(row=2,column=0,columnspan=2,sticky='w',pady=(q(10),0))
        self.desc=self.label(p,'',13,FG)
        self.desc.configure(wraplength=q(655))
        self.desc.pack(anchor='w',pady=(q(11),q(11)))
        c=self.box(p,PANEL)
        c.pack(fill='both',expand=True)
        bar=self.box(c)
        bar.pack(fill='x',padx=q(16),pady=(q(11),0))
        self.label(bar,'Prévia do efeito gravado',14,FG,True).pack(side='left')
        self.timing=self.label(bar,'Lendo…',12,BLUE)
        self.timing.pack(side='right')
        self.lights=self.canvas(c,97)
        self.lights.pack(fill='both',expand=True,padx=q(10),pady=(q(2),0))
        self.lights.bind('<Configure>',lambda e:self.invalidate())
        self.lednote=self.label(c,'Escala de brilho ilustrativa. A fase pode variar.',12,SOFT)
        self.lednote.pack(anchor='w',padx=q(16),pady=(0,q(11)))
        self.band=self.box(p)
        self.band.pack(fill='x',pady=(q(10),0))
        self.label(self.band,'Paleta enviada',12,SOFT,True).pack(side='left',padx=(0,q(10)))
        for i in range(4):
            w=self.label(self.band,'   —   ',12,SOFT,True,FIELD)
            w.configure(anchor='center',width=10)
            w.pack(side='left',ipady=q(4),padx=(0,q(5)))
            self.swatches.append(w)
        self.btn(self.band,'Editar pontos',lambda:self.show(1),FIELD,ACCENT,12,4).pack(side='right')

    def build_points(self,p):
        q=self.q
        top=self.box(p,PANEL)
        top.pack(fill='x')
        topbar=self.box(top)
        topbar.pack(fill='x',padx=q(15),pady=(q(11),q(5)))
        self.mode_info=self.label(topbar,'',14,FG,True)
        self.mode_info.pack(side='left')
        self.reset=self.btn(topbar,'Paleta automática',self.auto,FIELD,ACCENT,12,4)
        self.reset.pack(side='right')
        self.explain=self.label(top,'',13,SOFT)
        self.explain.configure(wraplength=q(630))
        self.explain.pack(anchor='w',padx=q(15))
        self.dest=self.box(top)
        self.dest.pack(fill='x',pady=q(13),padx=q(15))
        for i in range(4):
            self.dest.columnconfigure(i,weight=1,uniform='pal')
            t=self.btn(self.dest,'',lambda k=i:self.choose(k),FIELD,FG,13,9)
            t.configure(padx=q(3))
            t.grid(row=0,column=i,sticky='ew',padx=(0,q(6 if i<3 else 0)))
            self.tiles.append(t)
        bot=self.box(p,PANEL)
        bot.pack(fill='both',expand=True,pady=(q(12),0))
        title=self.box(bot)
        title.pack(fill='x',padx=q(15),pady=(q(13),q(2)))
        self.pointname=self.label(title,'',14,FG,True)
        self.pointname.pack(side='left')
        self.sample_state=self.label(title,'',12,BLUE)
        self.sample_state.pack(side='right')
        self.grid=self.canvas(bot,120)
        self.grid.pack(fill='both',expand=True,padx=q(10),pady=q(3))
        self.grid.configure(cursor='hand2',takefocus=True)
        self.grid.bind('<Configure>',lambda e:self.draw_source())
        self.grid.bind('<Button-1>',self.pick)
        self.grid.bind('<Left>',lambda e:self.shift(-1))
        self.grid.bind('<Right>',lambda e:self.shift(1))
        self.grid.bind('<Motion>',self.hover)
        self.grid.bind('<Leave>',lambda e:self.sample_caption())
        self.pointkeys=[]
        self.hint=self.label(bot,'',12,SOFT)
        self.hint.configure(wraplength=q(635))
        self.hint.pack(anchor='w',padx=q(15),pady=(0,q(13)))
        self.label(p,'A escolha define as cores de entrada. O efeito da fan define o movimento nos 40 LEDs.',12,SOFT).pack(anchor='w',pady=(q(9),0))
    def build_monitor(self,p):
        q=self.q
        top=self.box(p,PANEL)
        top.pack(fill='x')
        self.metrics=[]
        for i,label in enumerate(('SL W_LCDG1','CPU','CPU_FAN','CHA_FAN')):
            top.columnconfigure(i,weight=1,uniform='metrics')
            self.label(top,label,12,SOFT,True).grid(row=0,column=i,sticky='w',padx=q(15),pady=(q(11),q(1)))
            w=self.label(top,'—',18,ACCENT if i==0 else FG,True)
            w.grid(row=1,column=i,sticky='w',padx=q(15),pady=(0,q(12)))
            self.metrics.append(w)
        card=self.box(p,PANEL)
        card.pack(fill='both',expand=True,pady=(q(10),q(7)))
        row=self.box(card)
        row.pack(fill='x',padx=q(15),pady=(q(11),q(2)))
        self.label(row,'Curva de CPU salva no L-Connect',14,FG,True).pack(side='left')
        self.label(row,'●   Leitura da SL',12,ACCENT).pack(side='right')
        self.chart=self.canvas(card,146)
        self.chart.pack(fill='both',expand=True,padx=q(12))
        self.chart.bind('<Configure>',lambda e:self.draw_curve())
        self.signal=self.label(card,'',12,BLUE)
        self.signal.pack(anchor='w',padx=q(15),pady=(0,q(11)))
        self.label(p,'Somente leitura',13,ACCENT,True).pack(anchor='w')
        line=self.label(p,'A ponte envia apenas luz. Para confirmar o controle pela BIOS é preciso identificar o cabo e testar a resposta da própria SL antes de iniciar o Windows.',13,SOFT)
        line.configure(wraplength=q(651))
        line.pack(anchor='w',pady=(q(3),0))
    def edit(self,**change):
        self.cfg=dict(self.cfg,**change)
        self.last_edit=NOW()
        try:atomic(DATA/'opcoes.json',self.cfg)
        except OSError:self.message('Não foi possível salvar as preferências.',ALERT)
        self.update_cfg()
    def provide(self):
        if NOW()-self.last_edit>.32:self.pending_cfg=self.cfg
        return self.pending_cfg
    def new_source(self,i):
        if self.stop is not None:
            self.source.current(self.cfg['source'])
            return
        if self.cfg['source']==i:return
        n=SIZES[i]
        self.row=[]
        self.set_colors([])
        points=[0,32,20,19] if i==5 else [0,n-1,n//3,min(n-1,(2*n)//3)]
        self.edit(source=i,points=points,select=(i==5))
        self.next_peek=0
    def update_cfg(self):
        c=self.cfg
        main,n,txt=EFFECTS[c['mode']]
        self.mode.current(list(EFFECTS).index(c['mode']))
        self.source.current(c['source'])
        self.speed.current(7-c['speed'])
        self.speed.configure(state='disabled' if c['mode']==3 else 'readonly')
        self.rev.set(c['reverse'])
        self.revbtn.configure(text='Pulsar na externa' if c['mode']==30 else 'Inverter direção',
                              state='normal' if c['mode'] in (5,6,7,11,30) else 'disabled')
        if self.slot>=n:self.slot=0
        self.desc.configure(text=txt)
        scope='Pontos escolhidos' if c['select'] else 'Cores automáticas'
        if c['source'] in (3,4):scope+='   ·   127.0.0.1  /  6743'
        else:scope+='   ·   OpenRGB  /  6742'
        self.origin.configure(text=scope)
        self.mode_info.configure(text=main+'    /    '+('seleção manual' if c['select'] else 'automático'))
        self.explain.configure(text='Selecione uma posição da paleta e clique em um número da origem para associar a cor desse LED. As setas ajustam a seleção.')
        self.pointname.configure(text=SOURCES[c['source']])
        self.tiles_update()
        self.draw_source()
        if self.stop is None and not self.err:self.ready()
    def tiles_update(self):
        c=self.cfg
        mode=c['mode']
        n=EFFECTS[mode][1]
        keys={3:['Interna','Externa'],5:['Rastro','Fundo'],4:['Luz'],30:['Pulso','Fundo'],31:['Interna','Externa']}.get(mode,['Cor '+str(i) for i in range(1,5)])
        for i,t in enumerate(self.tiles):
            if i>=n:
                t.configure(text='—',state='disabled',bg=PANEL,fg=SOFT,cursor='arrow')
                continue
            p=str(c['points'][i]+1) if c['select'] else 'auto'
            t.configure(text=keys[i]+'  ·  '+p,state='normal',cursor='hand2',
                        bg=ACCENT if i==self.slot else FIELD,fg=BG if i==self.slot else FG)
        self.hint.configure(text=('O ponto 1 representa a parte interna e o 2, a externa.' if c['source']==3 else
                               'A e B usam 12 posições internas e 8 externas cada. O envio direto usa a porta 6743.' if c['source']==4 else
                               '1–20   ASUS ARGB       /       21–32   Corsair 1       /       33–44   Corsair 2' if c['source']==5 else
                               'Clique para usar uma cor específica. O botão de paleta automática volta a calcular todas as cores.'))
    def choose(self,i):
        self.slot=i
        self.tiles_update()
        self.draw_source()
        self.grid.focus_set()
    def auto(self):
        self.slot=0
        self.edit(select=False)
    def set_point(self,i):
        c=self.cfg
        if i not in range(SIZES[c['source']]):return
        pts=c['points'].copy()
        pts[self.slot]=i
        self.edit(select=True,points=pts)
    def shift(self,d):
        self.set_point((self.cfg['points'][self.slot]+d)%SIZES[self.cfg['source']])
    def at(self,x,y):
        for i,(l,t,r,b) in enumerate(self.pointkeys):
            if l<=x<=r and t<=y<=b:return i
        return -1
    def pick(self,e):
        self.grid.focus_set()
        self.set_point(self.at(e.x,e.y))
    def hover(self,e):
        i=self.at(e.x,e.y)
        if i<0:return self.sample_caption()
        self.sample_state.configure(text='LED '+str(i+1)+(('   ·   '+hexcolor(self.row[i])) if i<len(self.row) else ''))
    def sample_caption(self):
        t='Prévia da origem' if self.row and self.stop is None else 'Entrada ao vivo' if self.row else (
            'Aguardando Artemis' if self.cfg['source'] in (3,4) else 'Sem amostra')
        self.sample_state.configure(text=t)
    def draw_source(self):
        self.sample_caption()
        cv=self.grid
        w,h=cv.winfo_width(),cv.winfo_height()
        if self.tab!=1 or min(w,h)<10:return
        cv.delete('all')
        self.pointkeys=[]
        n=SIZES[self.cfg['source']]
        cols=10 if n==20 else 20 if n==40 else 6 if n==12 else 22 if n==44 else 2
        q=self.q
        dx=(w-q(4))/cols
        dy=(h-q(4))/(n//cols)
        sel=self.cfg['points'][self.slot] if self.cfg['select'] else -1
        for i in range(n):
            col=self.row[i] if i<len(self.row) else (42,55,72)
            x=(i%cols)*dx+q(2)
            y=(i//cols)*dy+q(2)
            l,r=x+q(2),x+dx-q(2)
            t,b=y+q(3),y+dy-q(3)
            self.pointkeys.append((x,y,x+dx,y+dy))
            cv.create_rectangle(l,t,r,b,fill=hexcolor(col),width=q(3) if i==sel else 1,outline=ACCENT if i==sel else EDGE)
            cv.create_text((l+r)/2,(t+b)/2,text=str(i+1),font=self.font(12 if n in (40,44) else 14,True),
                           fill=BG if light(col)>141 else FG)

    def draw_curve(self):
        cv=self.chart
        w,h=cv.winfo_width(),cv.winfo_height()
        if self.tab!=2 or min(w,h)<50:return
        cv.delete('all')
        q=self.q
        points=self.sensors.get('curve') or []
        if not points:
            cv.create_text(w/2,h/2,text='Curva de CPU indisponível',font=self.font(13),fill=SOFT)
            return
        left,right,top,bottom=q(50),w-q(25),q(15),h-q(30)
        cap=max(2000,500*math.ceil(max(v for t,v in points)/500))
        def xy(t,r):return (left+(right-left)*max(0,min(100,t))/100,bottom-(bottom-top)*max(0,min(r,cap))/cap)
        for rpm in range(0,cap+1,500):
            x,y=xy(0,rpm)
            cv.create_line(left,y,right,y,fill=EDGE if rpm==0 else FIELD)
            cv.create_text(left-q(10),y,text=num(rpm),font=self.font(11),fill=SOFT,anchor='e')
        for t in (0,25,40,55,70,90,100):
            x,y=xy(t,0)
            cv.create_text(x,y+q(14),text=str(t)+'°',font=self.font(11),fill=SOFT)
        path=[xy(t,r) for t,r in points]
        if len(path)>1:cv.create_line(*[v for pair in path for v in pair],fill=BLUE,width=q(2))
        for x,y in path:cv.create_oval(x-q(3),y-q(3),x+q(3),y+q(3),fill=BLUE,outline='')
        a,r=self.sensors.get('cpu'),self.sensors.get('rpm')
        if all(isinstance(z,(int,float)) for z in (a,r)):
            x,y=xy(a,r)
            cv.create_line(x,bottom,x,y,fill=ACCENT,dash=(3,4))
            cv.create_oval(x-q(6),y-q(6),x+q(6),y+q(6),fill=ACCENT,outline=BG,width=q(2))
    def display_sensors(self,d):
        self.sensors=d
        self.last_sensor=NOW() if d else None
        values=[num(d.get('rpm'))+' RPM',dec(d.get('cpu'))+' °C',num(d.get('cpu_fan'))+' RPM',num(d.get('cha'))+' RPM']
        self.rpm.configure(text=values[0],fg=ALERT if d.get('rpm')==0 else FG)
        self.temp.configure(text='CPU  '+values[1])
        for item,txt in zip(self.metrics,values):item.configure(text=txt)
        self.signal.configure(text='MB RPM Sync  '+onoff(d.get('mb'))+'     /     Sinal PWM  '+onoff(d.get('pwm'))+'     /     Retorno FG  '+onoff(d.get('fg')))
        self.draw_curve()
    def set_colors(self,colors):
        self.palette=colors
        for i,w in enumerate(self.swatches):
            if i>=len(colors):w.configure(text='—',bg=FIELD,fg=SOFT)
            else:
                col=colors[i]
                w.configure(text=hexcolor(col),bg=hexcolor(col),fg=BG if light(col)>141 else FG)
    def invalidate(self):
        self.preview_items=[]
        self.preview_cache=None
    def load_preview(self,md):
        if self.preview and self.preview['index']==md['index']:return
        self.preview=md
        self.preview_cache=None
        if md['rate']:
            rate=dec(md['rate'])
            self.timing.configure(text=f"{md['n']} quadros   /   {rate} fps nominais")
            self.lednote.configure(text='Simulação do ciclo local. A fase e o brilho percebidos na fan podem variar.')
        else:
            self.timing.configure(text='Imagem estática   /   40 LEDs')
            self.lednote.configure(text='Cada barra representa 12 LEDs internos e 8 externos. Brilho ilustrativo.')
    def layout_preview(self):
        cv=self.lights
        cv.delete('all')
        self.preview_items=[]
        w,h=cv.winfo_width(),cv.winfo_height()
        q=self.q
        if w<100 or h<32:return
        left=q(34)
        step=(w-left-q(26))/20
        height=min(q(23),h/4)
        for row in (0,1):
            y=(.30+.40*row)*h
            cv.create_text(q(13),y,text='AB'[row],font=self.font(12,True),fill=SOFT)
            for i in range(20):
                x=left+i*step+(q(16) if i>=12 else 0)
                tile=cv.create_rectangle(x,y-height/2,x+step-q(3),y+height/2,fill=FIELD,outline='')
                self.preview_items.append(tile)
        self.preview_cache=None
    def paint(self):
        if not self.preview_items:self.layout_preview()
        md=self.preview
        if not md or not self.preview_items:return
        row=sample_frame(md,NOW())
        if row==self.preview_cache:return
        gain=min(4.0,240/max(1,md['peak']))
        palette={}
        for i,c in enumerate(row):
            if self.preview_cache and c==self.preview_cache[i]:continue
            if c not in palette:
                palette[c]=hexcolor(tuple(min(255,round(v*gain)) for v in c)) if max(c) else '#080e17'
            self.lights.itemconfigure(self.preview_items[i],fill=palette[c])
        self.preview_cache=row
    def animate(self):
        active=self.tab==0 and self.root.state()=='normal' and self.root.winfo_ismapped()
        if active:self.paint()
        self.root.after(17 if active and self.preview and self.preview['rate'] else 160,self.animate)
    def post(self,*event):
        self.events.put(event)
    def peek(self):
        if (not self.closing and self.stop is None and not self.inspecting and NOW()>=self.next_peek
                 and self.root.state()!='iconic'):
            self.inspecting=True
            self.next_peek=NOW()+4
            self.inspect_id+=1
            id_=self.inspect_id
            threading.Thread(target=read_idle,args=(lambda *ev:self.post('passive',id_,ev),self.cfg['source'],not self.row or self.tab==1),daemon=True).start()
        self.root.after(520,self.peek)
    def message(self,msg,fg=SOFT):
        self.msg.configure(text=msg,fg=fg)
    def ready(self):
        self.source.configure(state='readonly')
        self.go.configure(text='Recuperar iluminação' if PENDING.exists() else 'Iniciar sincronização',
                          bg=ACCENT,fg=BG,activebackground='#b0f9e3',activeforeground=BG,state='normal')
        self.badge.configure(text='  PAUSADO  ',fg=ALERT if self.err or PENDING.exists() else ACCENT)
        if self.err:self.message(self.err,ALERT)
        elif PENDING.exists():self.message('Há uma restauração pendente. Confira o L-Connect e recupere a iluminação.',ALERT)
        elif self.cfg['source'] in (3,4):self.message('Ao iniciar, adicione o servidor local 127.0.0.1 na porta 6743 ao plugin OpenRGB do Artemis.')
        else:self.message('Pausado. A fan mantém o efeito do L-Connect. A rotação e o LCD ficam sob controle dele.')
    def toggle(self):
        if self.stop is not None:
            self.cancel()
            return
        if self.worker and self.worker.is_alive():return
        recover=PENDING.exists()
        self.stop=threading.Event()
        self.err=None
        self.stopping=False
        self.inspect_id+=1
        self.inspecting=False
        self.pending_cfg=self.cfg
        self.row=[]
        self.set_colors([])
        self.draw_source()
        self.source.configure(state='disabled')
        self.go.configure(text='Recuperando…' if recover else 'Pausar e restaurar',bg=FIELD,fg=FG,
                          state='disabled' if recover else 'normal',activebackground=HOVER,activeforeground=FG)
        self.sender.configure(text='')
        self.badge.configure(text='  LENDO  ',fg=BLUE)
        self.message('Conectando ao serviço do L-Connect…')
        self.worker=threading.Thread(target=session_loop,args=(self.stop,self.provide,self.post,recover),daemon=False)
        self.worker.start()
    def cancel(self):
        self.stopping=True
        self.stop.set()
        self.go.configure(text='Aguarde…',state='disabled')
        self.badge.configure(text='  PAUSANDO  ',fg=ALERT)
        self.message('Aguardando a fan e recuperando o efeito anterior…')
    def finish(self):
        self.closing=True
        if self.stop is not None:self.cancel()
        else:self.root.destroy()
    def event(self,kind,*args):
        if kind=='passive':
            token,ev=args
            if token!=self.inspect_id:return
            return self.event(*ev)
        if kind=='inspected':
            self.inspecting=False
        elif kind=='sensors':
            self.display_sensors(args[0])
            if self.stop is None and not self.err:self.ready()
        elif kind=='preview':self.load_preview(args[0])
        elif kind=='input':
            self.row=args[0]
            self.draw_source()
        elif kind=='sample' and args[0]==self.cfg['source']:
            self.row=args[1]
            self.draw_source()
        elif kind=='status':
            text=args[0]
            if not self.stopping:
                self.message(text)
                waiting='Aguardando' in text or 'Lendo' in text
                self.badge.configure(text='  LENDO  ' if waiting else '  ATIVO  ',fg=BLUE if waiting else ACCENT)
        elif kind=='palette':self.set_colors(args[0])
        elif kind=='ack':
            self.batch_count=args[0]
            self.sender.configure(text='Envios  '+str(args[0])+'    /    Última confirmação  '+dec(args[1],2)+' s')
        elif kind=='note':
            if not self.err:self.message(args[0],ALERT)
        elif kind=='done':
            self.stop=None
            self.stopping=False
            self.err=args[0]
            self.next_peek=0
            self.row=[]
            self.draw_source()
            self.set_colors([])
            self.ready()
            if self.closing:
                if PENDING.exists():
                    self.closing=False
                    self.message('O efeito ficou pendente. Clique em recuperar ou feche e tente de novo ao abrir.',ALERT)
                else:
                    self.root.destroy()
                    return True
        return False
    def poll(self):
        try:
            while True:
                if self.event(*self.events.get_nowait()):return
        except queue.Empty:pass
        if self.last_sensor and NOW()-self.last_sensor>12:
            self.display_sensors({})
        self.root.after(60,self.poll)

def cli_read():
    f=Fan()
    md=metadata(f.effect())
    d=f.sensors()
    f.check_lighting()
    print('SL W_LCDG1',num(d['rpm']),'RPM | CPU',dec(d.get('cpu')),'C | MB RPM Sync',onoff(d.get('mb')))
    print('LEDs',len(md['first']),'| Quadros',md['n'],'| Taxa nominal',dec(md['rate']))
    print('Cópia de recuperação',onoff(PENDING.exists()))
    with closing(Mirror()) as m:print('Pontos ASUS e Corsair',[len(m.leds(i)) for i in (0,4,5) if i in m.ids])

def main():
    DATA.mkdir(parents=True,exist_ok=True)
    if '--diagnostico' in sys.argv:
        cli_read()
        return 0
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
    h=kernel.CreateMutexW(None,False,'Local\\SL_LCD_Sync_Artemis_v2')
    if not h or ctypes.get_last_error()==183:
        if h:kernel.CloseHandle(ctypes.c_void_p(h))
        if '--restaurar' not in sys.argv:
            ctypes.windll.user32.MessageBoxW(0,'O SL LCD Sync 2 já está aberto. Procure a janela na barra de tarefas.','SL LCD Sync 2',64)
        return 2
    try:
        logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',
                            handlers=[RotatingFileHandler(DATA/'sync.log',maxBytes=65536,backupCount=1,encoding='utf-8')])
        if '--restaurar' in sys.argv:
            return int(bool(session_loop(threading.Event(),getcfg,lambda *a:None,True)))
        root=tk.Tk()
        app=App(root)
        root.mainloop()
    finally:kernel.CloseHandle(ctypes.c_void_p(h))
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        if sys.stderr:raise
        ctypes.windll.user32.MessageBoxW(0,str(e),'SL LCD Sync 2',16)
