"""Regras visuais. A configuração contém dados, sem código ou comandos a executar."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime
import re
from uuid import UUID,uuid4
from . import aurora

AMBILIGHT_ID=f'{11:032x}'
SKIES=('polar','planeta','singularidade','brasa')
SCENES=(*SKIES,'lumi','spotify','recado')
SKY_NAMES=('Aurora polar','Planeta vivo','Horizonte de eventos','Brasas')
PERSONAS=('Curioso','Sereno','Brincalhão','Noturno')
COSTUMES=('Automático','Sem acessório','Cachecol','Coroa','Asas','Órbita')
SPOTIFY_STYLES=('Vinil','Capa','Espectro')
POLICIES=('Sempre','Fora da tela cheia','Só em tela cheia')
DAYS=('Todos os dias','Segunda a sexta','Sábado e domingo','Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo')
LIGHT_NAMES=(*aurora.PALETTES,*aurora.DYNAMIC)
LABELS={
    'start':'Ao iniciar o Lumen','bye':'Ao sair pela bandeja','resume':'Retomar ou desbloquear','return':'Voltar após inatividade',
    'idle':'PC em repouso','game':'Tela cheia ativa','endgame':'Sair da tela cheia',
    'profile':'Perfil do Artemis ativo','leave':'Sair de um perfil do Artemis',
    'focus':'Programa em primeiro plano','blur':'Sair do primeiro plano',
    'running':'Programa aberto','quit':'Programa encerrado',
    'time':'Hora marcada','window':'Faixa de horário','date':'Data comemorativa',
    'birthday':'Aniversário','christmas':'Natal','year':'Ano Novo',
    'play':'Spotify tocando','song':'Nova faixa no Spotify','pause':'Pausar o Spotify',
    'volume':'Alterar volume com Spotify','device':'Trocar saída com Spotify',
    'level':'Novo nível da criatura','medal':'Nova conquista','rare':'Visita rara',
    'load':'Uso da CPU acima de','gload':'Uso da GPU acima de',
    'cpu':'Temperatura da CPU acima de','gpu':'Temperatura da GPU acima de',
    'signal':'Sinal local','manual':'Ao acionar manualmente'}
PERSIST=('idle','game','profile','focus','running','window','play','load','gload','cpu','gpu')
SPOTIFY=('play','song','pause','volume','device')
SENSORS=('load','gload','cpu','gpu')
APPS=('focus','blur','running','quit')
FESTIVE=('start','bye','resume','christmas','year','date','birthday','level','medal','rare')
SIGNAL=re.compile(r'[a-zA-Z0-9._-]{1,36}')
DEFAULT=dict(id='',name='Minha regra',enabled=True,when='start',arg='',value=5,minute=1080,
             end=1350,days=DAYS[0],scope=POLICIES[0],require='',delay=0,
             seconds=7,priority=50,cooldown=10,scene='recado',message='',
             effect='Aurora',amount=55,palette='Boreal',colors=list(aurora.PALETTES['Boreal']))
def make(when,name,**extra):
    return {**deepcopy(DEFAULT),'id':uuid4().hex,'name':name,'when':when,**extra}
def seed(k,when,name,**extra):
    return {**deepcopy(DEFAULT),'id':f'{k:032x}','name':name,'when':when,**extra}
def presets():
    return [
        seed(1,'start','Boas-vindas',scene='lumi',palette='Criatura',seconds=6,priority=28,amount=48,scope=POLICIES[1]),
        seed(2,'christmas','Natal',palette='Natal',effect='Vaga-lumes',seconds=12,priority=75,scope=POLICIES[1]),
        seed(3,'year','Ano Novo',palette='Ouro',effect='Confete',seconds=12,priority=75,scope=POLICIES[1]),
        seed(4,'song','Nova faixa',scene='spotify',palette='Capa do Spotify',effect='Vinil',priority=38,
             amount=48,seconds=10,cooldown=1,scope=POLICIES[1]),
        seed(5,'volume','Volume do Spotify',palette='Capa do Spotify',effect='Onda',priority=53,
             seconds=3,cooldown=0,amount=38,scope=POLICIES[1]),
        seed(6,'device','Saída do Spotify',palette='Capa do Spotify',effect='Órbita',priority=54,
             seconds=5,cooldown=0,amount=45,scope=POLICIES[1]),
        seed(7,'level','Evolução',scene='lumi',effect='Confete',palette='Ouro',seconds=9,priority=62,scope=POLICIES[1]),
        seed(8,'medal','Conquista',effect='Vaga-lumes',palette='Jade',seconds=7,priority=56,scope=POLICIES[1]),
        seed(9,'idle','Hora da soneca',value=10,scene='lumi',effect='Fôlego',palette='Noite',amount=26,seconds=0,
             priority=12,scope=POLICIES[1]),
        seed(10,'rare','Estrela cadente',effect='Órbita',palette='Cosmos',priority=32,seconds=8,scope=POLICIES[1]),
        seed(11,'game','Paisagem no jogo',scene='polar',effect='Sem efeito',seconds=0,priority=37,
             enabled=False,delay=1,cooldown=0),
        seed(12,'play','Enquanto toca',scene='spotify',effect='Vinil',palette='Capa do Spotify',amount=52,
             seconds=0,priority=23,enabled=False,scope=POLICIES[1],cooldown=0),
        seed(13,'return','Que bom que voltou',scene='lumi',effect='Amanhecer',value=10,seconds=6,
             priority=29,scope=POLICIES[1],enabled=False,palette='Solar'),
        seed(14,'bye','Até logo',scene='lumi',effect='Fôlego',palette='Noite',seconds=3,priority=95,enabled=False)]
_ORIGINALS={item['id']:item['name'] for item in presets()}
def title(item):
    from . import idioma
    text=item['name']
    return idioma.tr(text) if _ORIGINALS.get(item['id'])==text else idioma.verbatim(text)

def fresh():
    return dict(enabled=True,lights=True,intensity=100,spotify=True,style=SPOTIFY_STYLES[0],audio=True,
                cover=True,progress=True,artist=True,level=True,creature=True,nickname='Luna',skin='Lobo',persona='Curioso',
                costume='Automático',tint='#61e1d5',night=1320,morning=450,rest=8,expansion='Na tela cheia',
                depth=22,sky='singularidade',rate=100,gravity=22,automatic=True,
                sync_music=False,sync_buddy=False,rules=presets())
EXPANSIONS=('Só nas paisagens','Na tela cheia','Em todas as cenas')
def guid(key):
    try:return bool(key) and str(UUID(key))==key
    except (ValueError,TypeError,AttributeError):return False
def check_rule(raw,clients):
    from .options import merge,demand,name,number,rgb,APP
    r=merge(DEFAULT,raw)
    demand(re.fullmatch('[a-f0-9]{32}',r['id']),'Identificador de regra inválido.')
    name(r['name'],38);name(r['message'],46,True);name(r['arg'],164,True)
    k=r['when']
    demand(k in LABELS and r['days'] in DAYS and r['scope'] in POLICIES,'Gatilho ou horário desconhecido.')
    demand(not r['require'] or guid(r['require']),'Perfil de condição inválido.')
    demand(not r['scene'] or r['scene'] in clients,'Uma regra usa uma cena ausente. Ajuste essa regra primeiro.')
    demand(r['effect'] in aurora.EFFECTS and r['palette'] in LIGHT_NAMES,'Luz ou paleta desconhecida.')
    demand(len(r['colors'])==3,'Escolha três cores.')
    for c in r['colors']:rgb(c)
    demand(r['scene'] or (r['effect']!=aurora.EFFECTS[0] and r['amount']>0),'Escolha uma cena do LCD ou um efeito de luz.')
    for tag,a,b in (('seconds',0,3600),('priority',1,100),('cooldown',0,86400),('delay',0,300),
                    ('minute',0,1439),('end',0,1439),('amount',0,100),('value',1,1440)):
        number(r[tag],a,b)
    demand(r['seconds'] or k in PERSIST,'Defina a duração de um evento pontual.')
    demand(not r['delay'] or k in PERSIST,'A espera inicial exige uma condição contínua.')
    if k=='bye':number(r['seconds'],1,5)
    if k=='window':demand(r['minute']!=r['end'],'O horário inicial deve ser diferente do final.')
    if k in ('profile','leave'):demand(guid(r['arg']),'Escolha um perfil do Artemis.')
    if k in APPS:
        demand(APP.fullmatch(r['arg']),'Informe só o nome do programa, como jogo.exe.')
        r['arg']=r['arg'].casefold()
    if k=='signal':demand(SIGNAL.fullmatch(r['arg']),'Use um sinal de até 36 letras, números, pontos, traços ou _.')
    if k in ('date','birthday'):
        try:
            d=datetime.strptime(r['arg']+'/2000','%d/%m/%Y')
            r['arg']=d.strftime('%d/%m')
        except ValueError:raise ValueError('Informe uma data válida, como 26/08.') from None
    if k in SENSORS:number(r['value'],1,100 if k in ('load','gload') else 120)
    return r
def validate(raw,clients):
    from .options import merge,demand,name,number,rgb
    template=fresh()
    if type(raw) is dict and 'festas' in raw:template['festas']={}
    p=merge(template,raw)
    if 'festas' in p:
        from . import festas
        p['festas']=festas.validate(p['festas'])
    from .luna import NAMES
    if 'skin' not in raw and p['nickname']=='Lumi':p['nickname']='Luna'
    demand(p['skin'] in NAMES,'A skin do mascote não está disponível.')
    name(p['nickname'],48);rgb(p['tint'])
    demand(p['style'] in SPOTIFY_STYLES and p['expansion'] in EXPANSIONS and p['sky'] in SKIES
           and p['persona'] in PERSONAS and p['costume'] in COSTUMES,'Estilo desconhecido.')
    for tag,a,b in (('intensity',0,100),('depth',0,60),('rate',35,180),('gravity',0,100),('night',0,1439),('morning',0,1439),
                    ('rest',1,180)):
        number(p[tag],a,b)
    demand(p['night']!=p['morning'],'Escolha horários diferentes para dormir e acordar.')
    demand(len(p['rules'])<=100,'Use até 100 regras.')
    p['rules']=[check_rule(x,clients) for x in p['rules']]
    demand(len({q['id'] for q in p['rules']})==len(p['rules']),'Regra duplicada.')
    return p
