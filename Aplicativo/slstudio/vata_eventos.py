"""Eventos e luzes do teclado. O leitor opcional entrega um sinal sem texto nem nome do remetente."""
from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
import math,re,subprocess,threading,time
from .vata_mapa import KEYS,BY_ID,GROUPS,ZERO
from .vata_cenas import valid,blend,_COORD,_lanes,dim,_BINS
from . import arquivo as ar,assets
ANIM={'ripple':'Onda do centro','sweep':'Varredura','edge':'Contorno','pulse':'Pulso suave','stars':'Faíscas','ring':'Órbita'}
EVENTS={'windows':'Notificação do Windows','song':'Mudança de música','start':'Início de reprodução',
        'game':'Entrada em tela cheia','return':'Volta ao desktop','profile':'Perfil do Artemis',
        'scene':'Cena do teclado','macro':'Macro acionada','plug':'Teclado reconectado',
        'notice':'Aviso do Lumen','medal':'Conquista do mascote','schedule':'Início de uma festa'}
SCOPE={'models':'Modelos de iluminação','party':'Festas e datas','events':'Eventos e cenas do LCD',
       'music':'Barras musicais do gabinete','thermal':'Alerta térmico','rest':'Repouso programado em 2,4 GHz'}
TARGETS={'Todas':GROUPS['Todas'],'WASD':GROUPS['WASD'],'Setas':GROUPS['Setas'],
         'Funções':GROUPS['Funções'],'Numérico':GROUPS['Numérico'],'Navegação':GROUPS['Navegação']}
def _points(target):
    # Uma animação configurada para WASD ou setas usa toda a área desse grupo.
    places=[(3*i,*_COORD[i]) for i,k in enumerate(KEYS) if k.id in target]
    left=min(x for _,x,y in places);top=min(y for _,x,y in places)
    width=max(x for _,x,y in places)-left;height=max(y for _,x,y in places)-top
    return tuple((p,(x-left)/width if width else .5,(y-top)/height if height else .5) for p,x,y in places)
_POINTS={name:_points(targets) for name,targets in TARGETS.items()}
def defaults():
    cfg={}
    for i,k in enumerate(EVENTS):
        cfg[k]=dict(active=k in ('macro','notice','plug'),animation=list(ANIM)[i%len(ANIM)],
           color=('#21cfff','#42e593','#67ffc9','#ff9136','#e4daff','#956aff')[i%6],
           duration=18,amount=80,zone='Todas')
    return dict(enabled=True,in_game=False,cooldown=3,events=cfg)
def validate(d):
    scope=d['scope'];valid(type(scope) is dict and scope.keys()==SCOPE.keys() and all(type(v) is bool for v in scope.values()))
    overrides=d['overrides'];valid(isinstance(overrides,dict) and len(overrides)<=256)
    for k,v in overrides.items():valid(isinstance(k,str) and 1<=len(k)<=150 and type(v) is bool)
    a=d['alerts'];valid(type(a) is dict and a.keys()==defaults().keys())
    valid(type(a['enabled']) is bool and type(a['in_game']) is bool and type(a['cooldown']) is int and 0<=a['cooldown']<=60)
    valid(type(a['events']) is dict and a['events'].keys()==EVENTS.keys())
    for name,item in a['events'].items():
        valid(type(item) is dict and set(item)=={'active','animation','color','duration','amount','zone'})
        valid(type(item['active']) is bool and item['animation'] in ANIM and item['zone'] in TARGETS)
        valid(type(item['duration']) is int and 5<=item['duration']<=80 and type(item['amount']) is int and 1<=item['amount']<=100)
        valid(type(item['color']) is str and re.fullmatch(r'#[a-fA-F0-9]{6}',item['color']))
def allow(cfg,group,title=''):
    return cfg['overrides'].get(group+'/'+title,cfg['scope'][group])
def music_pixels(mode,row,bars,kick,t,reverse):
    row=tuple(row)
    out=bytearray()
    for i,((x,y),j) in enumerate(zip(_COORD,_BINS)):
        if reverse:x=1-x
        a=bars[21-j if reverse else j]
        b=bars[int(abs(x-.5)*40)]
        phase=x*6.28-t*2;r=math.hypot((x-.5)*1.6,y-.5)
        if mode=='snow':
            dist=abs(((1-y)-(.35*t+i*.381966)%1+.5)%1-.5)
            v=(.45+kick*.55)*a*max(0.,1-3.4*dist)
        elif mode=='voice':v=(max(0,min(1,b*3-abs(x-.5)*3))*.75+kick*.24)*max(.2,1-abs(y-.5)*1.2)
        elif mode=='stream':v=a*(.5+.5*math.sin(phase*1.6+y*4))+.25*kick
        elif mode=='flower':v=(.65*a+.35*kick)*(.58+.42*math.cos(5*math.atan2(y-.5,x-.5)+3*t-7*r))
        elif mode=='pearl':v=a*max(0,math.cos(.7*i+11*y-t*(4+j%3)))**6+kick*.35
        elif mode=='moon':v=(a+.25*kick)*max(.07,1-2.7*abs(r-(.19+.27*math.sin(t*2)+.18*b)))
        elif mode=='mountain':v=min(1.,max(0.,(.85*b+.16*a+.11*math.sin(phase*3)+y-.91)*4.5))
        else:v=a*max(0.,1.-((t*(.9+.09*(j%4))+j*.67-y)%1)*1.9)+kick*.16
        out.extend(row[j].translate(dim(min(100,int(4+v*96)))))
    return bytes(out)
@dataclass(frozen=True)
class Notice:
    name:str
    start:float
    params:dict
    preview:bool=False
    @property
    def end(self):return self.start+self.params['duration']*.1
    def draw(self,base,now):
        if now>=self.end or now<=self.start:return base
        p=self.params;u=(now-self.start)/(self.end-self.start)
        fade=min(1,u*7,(1-u)*7)*p['amount']*.01
        col=bytes.fromhex(p['color'][1:]);effect=p['animation']
        out=bytearray(base or ZERO)
        for j,x,y in _POINTS[p['zone']]:
            r=math.hypot((x-.5)*1.6,y-.5)
            if effect=='sweep':amount=max(0,1-abs(x-1.42*u+.21)*3.8)
            elif effect=='ripple':amount=max(0,1-abs(r-u*1.25+.12)*3.6)
            elif effect=='pulse':amount=.42+.58*math.sin(2*math.pi*u)**2
            elif effect=='stars':amount=max(0.,math.cos(j*.777+u*7.))**5
            elif effect=='ring':amount=max(0.,math.cos(math.atan2(y-.5,x-.5)-u*math.tau))**3
            else:amount=(.7+.3*math.sin(x*5-u*6)) if x<.07 or x>.92 or y<.15 or y>.85 else 0
            if amount:out[j:j+3]=blend(out[j:j+3],col,amount*fade)
        return bytes(out)
class Windows:
    # A opção local nunca vem de um perfil importado. Sem pedido de permissão no login.
    def __init__(self,root):
        self.path=Path(root)/'Teclado'/'Avisos-Windows.json';self.proc=None;self.status='Desligado'
        self.reader=None;self.guard=threading.Lock()
        self.signal=threading.Event();self.next_try=0.;self.retry=0;self.requesting=False
        self.consent=False
        try:self.consent=ar.parse(ar.read(self.path,256))=={'permitir':True}
        except Exception:pass
    def _listen(self,proc):
        try:
            while self.proc is proc:
                code=proc.stdout.read(1)
                with self.guard:
                    if self.proc is not proc:break
                    if code==b'Y':
                        if self.requesting:
                            ar.durable(self.path,ar.pack({'permitir':True}))
                            self.consent=True
                        self.status='Windows conectado';self.requesting=False;self.retry=0;self.next_try=0
                    elif code==b'N' and self.consent and not self.requesting:self.signal.set()
                    elif code in (b'D',b'E'):
                        self.status='Permissão ausente no Windows' if code==b'D' else 'Leitor indisponível neste Windows'
                        self.requesting=False;self.next_try=float('inf')
                        if code==b'D':
                            if self.consent:ar.durable(self.path,ar.pack({'permitir':False}))
                            self.consent=False;self.signal.clear()
                        break
                    else:break
        except Exception:
            if self.proc is proc:
                self.status='Não foi possível iniciar os avisos.';self.next_try=float('inf')
        finally:
            proc.stdout.close()
            if self.proc is proc and self.next_try!=float('inf'):
                self.status='Leitor de avisos em pausa'
    def open(self,request=False):
        self.stop()
        path=Path(__file__).with_name('AvisosK580.exe')
        if not (request or self.consent):return
        if path.resolve()!=path or assets.checksum(path,1500000)!='6c43292c602da5b596086d2aa0e2ca09f0ac3cce524c49373cbc3a8f6d507995':
            raise ValueError('Leitor de avisos ausente ou alterado.')
        self.requesting=request
        if request:self.next_try=0.
        self.status='Aguardando o Windows…'
        flags=subprocess.CREATE_NO_WINDOW
        proc=self.proc=subprocess.Popen([str(path),'--enable' if request else '--listen'],
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=flags)
        self.reader=threading.Thread(target=self._listen,args=(proc,),daemon=True,name='Lumen · Sinal de aviso')
        self.reader.start()
    def tick(self,now,wanted):
        if self.proc and self.proc.poll() is not None and not (self.reader and self.reader.is_alive()):
            self.stop();self.retry+=1;self.next_try=max(self.next_try,now+min(300,10*self.retry))
        if wanted and self.consent and not self.proc and now>=self.next_try:
            self.next_try=now+45
            try:self.open()
            except Exception:self.status='Confira o leitor de avisos.'
        elif not wanted and self.proc and not self.requesting:self.stop()
        if self.signal.is_set():
            self.signal.clear();return True
        return False
    def off(self):
        self.stop();self.status='Desligado';self.consent=False;self.next_try=0
        ar.durable(self.path,ar.pack({'permitir':False}))
    def stop(self):
        with self.guard:
            p=self.proc;self.proc=None;self.reader=None;self.requesting=False;self.signal.clear()
        if p:
            try:p.stdin.close()
            except OSError:pass
            try:p.wait(.35)
            except subprocess.TimeoutExpired:
                try:p.terminate()
                except OSError:pass
class Events:
    def __init__(self,root):
        self.windows=Windows(root)
        self.last={};self.seen=None;self.notice=None;self.blocked=False;self.arrived=False
    def send(self,cfg,key,now,preview=None):
        if not cfg:return False
        config=cfg['alerts'];p=preview or config['events'][key]
        if preview is None:
            if not p['active'] or not config['enabled'] or self.blocked or now-self.last.get(key,-1e6)<config['cooldown']:return False
            if self.notice and self.notice.end>now:return False
            self.last[key]=now
        self.notice=Notice(key,now,p,preview is not None)
        return True
    def step(self,controller,now,full,active,muted,alert):
        cfg=controller.config;settings=cfg['alerts'];s=controller.s;item=s.life.player.item
        # Ao entrar no jogo também retirar um aviso que começou no desktop.
        exclusive=getattr(controller,'why','') in ('Aplicativo','Temporária')
        self.blocked=bool(muted or alert or exclusive or full and not settings['in_game'])
        if self.notice and (self.blocked or not self.notice.preview and
                (not settings['enabled'] or not settings['events'][self.notice.name]['active'])):
            self.notice=None
        selected=s.life.current.action
        state=(active,full,item.playing,item.since,controller.title,bool(s.notice),controller.attached,
               selected.rule.get('when') if selected else None,bool(selected and selected.rule.get('holiday')))
        wanted=settings['enabled'] and settings['events']['windows']['active']
        if self.windows.tick(now,wanted):self.send(cfg,'windows',now)
        if self.seen is not None:
            old=self.seen
            if state[1]!=old[1]:self.send(cfg,'game' if full else 'return',now)
            if state[2] and not old[2]:self.send(cfg,'start',now)
            elif state[2] and state[3]!=old[3]:self.send(cfg,'song',now)
            if state[8] and not old[8]:self.send(cfg,'schedule',now)
            if state[7]=='medal' and old[7]!='medal':self.send(cfg,'medal',now)
            if state[5] and not old[5]:self.send(cfg,'notice',now)
            if state[6] and not old[6] and self.arrived:self.send(cfg,'plug',now)
            if state[0]!=old[0]:self.send(cfg,'profile',now)
            if state[4]!=old[4]:self.send(cfg,'scene',now)
        self.seen=state
        self.arrived|=controller.attached
        if muted or alert or self.notice and self.notice.end<=now:self.notice=None
        return self.notice
