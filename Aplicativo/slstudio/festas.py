"""Datas locais e cenas do calendário. Não grava eventos em segundo plano."""
from __future__ import annotations
from datetime import datetime,date,timedelta
from dataclasses import dataclass
from functools import lru_cache
import re
from . import idioma

BIRTH='f_aniv'
NEWYEAR='f_virada'
XMAS='f_natal'
@dataclass(frozen=True)
class Holiday:
    title:str
    date:str
    greeting:tuple
    detail:str
    tones:tuple
    art:int
    def wish(self):return idioma.local(*self.greeting)

# Ordem também usada pelos modelos persistidos do LCD. Acrescentar ao final.
DAYS={
    XMAS:Holiday('Natal','25/12',('Feliz Natal','Merry Christmas','Joyeux Noël'),
        'Um pinheiro iluminado, neve e presentes. As luzes acendem em guirlandas.',
        ('#e60831','#00ae55','#ffbc39','#fff3ce'),0),
    NEWYEAR:Holiday('Ano-Novo','01/01',('Feliz Ano-Novo','Happy New Year','Bonne année'),
        'Brinde, fogos dourados e contagem regressiva no último minuto da véspera.',
        ('#ffab19','#ffc966','#fff2bc','#467cf8'),1),
    BIRTH:Holiday('Aniversário','',('Parabéns!','Happy Birthday','Joyeux anniversaire'),
        'Bolo, velas e chuva de confete com nome, idade e retrato opcionais.',
        ('#ff447f','#ffbb30','#41e7fa','#af65ff'),8),
    'f_folia':Holiday('Carnaval','',('Carnaval','Carnival','Carnaval'),
        'Máscara de plumas, serpentinas e ondas de cor pelo gabinete.',
        ('#fa1689','#23eedc','#ffbe27','#9b28ff'),2),
    'f_coelho':Holiday('Páscoa','',('Feliz Páscoa','Happy Easter','Joyeuses Pâques'),
        'Coelhinho, ovos coloridos e pétalas em tons de primavera.',
        ('#ff9fc9','#65e8c1','#ffcf69','#b395ff'),3),
    'f_amor':Holiday('Dia dos Namorados','14/02',('Feliz Dia dos Namorados','Happy Valentine’s Day','Saint-Valentin'),
        'Rosas, corações e um pulso duplo de luz em vermelho e rosa.',
        ('#e40936','#ff3464','#ff989b','#f4bd6c'),4),
    'f_arraia':Holiday('Festa Junina','24/06',('São João','Festa Junina','Saint-Jean'),
        'Bandeirinhas ao vento, chapéu de palha e faíscas de fogueira.',
        ('#ff530a','#ffb605','#19c5d5','#fc3062'),5),
    'f_bruxa':Holiday('Halloween','31/10',('Halloween','Halloween','Halloween'),
        'Uma abóbora à luz de velas, morcegos e filetes de névoa roxa.',
        ('#ff5707','#ffab08','#7b18ea','#73d62b'),6),
    'f_trevo':Holiday('São Patrício','17/03',('São Patrício','St. Patrick’s Day','Saint-Patrick'),
        'Trevos, moedas de ouro e um arco de luz esmeralda.',
        ('#079e36','#0bf77c','#fcae13','#fff59b'),7),
}
MOVING=('f_folia','f_coelho')
PARTY_COLORS=(DAYS[BIRTH].tones,('#ffa107','#ffdc78','#faedd0','#448eff'),
              ('#8d5cff','#20bae6','#fb3797','#5cffe7'),('#ff7099','#ffb391','#ffedb6','#ff3b4e'))
PARTY_NAMES=('Confete colorido','Dourado e azul','Neon e violeta','Rosa e pêssego')
def face(uid):return BIRTH if uid.startswith('aniv_') else uid
def guests(book):return [BIRTH]+[k for k in book if k.startswith('aniv_')]
def default(uid):
    key=face(uid)
    return dict(on=False,day=DAYS[key].date,second='',eve=key in (NEWYEAR,XMAS),
                moving=key in MOVING,full=False,amount=85,who='',year=0,note='',photo='',
                zoom=100,x=50,y=50,round=False,color=0,pet=False)
def get(book,uid):
    if uid in book:return book[uid]
    return default(uid)
def display_name(uid,entry):
    if face(uid)!=BIRTH:return idioma.tr(DAYS[face(uid)].title)
    return idioma.verbatim(entry['who']) or idioma.tr('Aniversário')

def canonical(text):
    if not text:return ''
    if type(text) is str and re.fullmatch(r'[0-9]{1,2}/[0-9]{1,2}',text):
        d,m=map(int,text.split('/'))
        try:return date(2000,m,d).strftime('%d/%m')
        except ValueError:pass
    raise ValueError('Use uma data válida no formato DD/MM.')
def check(uid,raw):
    from .options import demand,number,name,merge
    demand(type(uid) is str and (uid in DAYS or re.fullmatch('aniv_[0-9a-f]{32}',uid)),'Ocasião inválida.')
    d=merge(default(uid),raw)
    key=face(uid)
    for k in ('day','second'):d[k]=canonical(d[k])
    if d['moving']:
        demand(key in MOVING,'Esta festa usa uma data fixa.')
        d['day']=''
    if d['eve']:d['second']=''
    demand((not d['on'] and not d['second'] and not d['eve']) or d['day'] or d['moving'],
           'Informe o dia da festa antes de agendar.')
    demand(not d['second'] or d['second']!=d['day'],'As duas datas precisam ser diferentes.')
    number(d['amount'],1,100)
    number(d['color'],0,len(PARTY_COLORS)-1)
    name(d['who'],24,True)
    name(d['note'],42,True)
    number(d['zoom'],100,300)
    number(d['x'],0,100);number(d['y'],0,100)
    if d['year']:
        demand(key==BIRTH and 1800<=d['year']<=date.today().year,'Confira o ano de nascimento.')
        if d['day']=='29/02':
            try:date(d['year'],2,29)
            except ValueError:raise ValueError('O ano de nascimento precisa ser bissexto para 29/02.') from None
    demand(not d['pet'] or key==BIRTH,'O retrato pertence a um aniversário.')
    if d['photo']:
        from .retrato import decode
        demand(key==BIRTH,'O retrato pertence a um aniversário.')
        decode(d['photo'])
    return d

def validate(data):
    from .options import demand
    demand(type(data) is dict and len(data)<=len(DAYS)+15,'Guarde até 16 aniversários.')
    valid={k:check(k,v) for k,v in data.items()}
    demand(len(guests(valid))<=16,'Guarde até 16 aniversários.')
    return valid

@lru_cache(maxsize=10)
def easter(y):
    # Calendário gregoriano. Conferido com https://aa.usno.navy.mil/faq/easter
    a=y%19;b,c=divmod(y,100);d,e=divmod(b,4)
    h=(19*a+b-d-(b-(b+8)//25+1)//3+15)%30
    j,k=divmod(c,4)
    l=(32+2*e+2*j-h-k)%7
    m=(a+11*h+22*l)//451
    month,day=divmod(h+l-7*m+114,31)
    return date(y,month,day+1)
@lru_cache(maxsize=180)
def fixed(text,y):
    if not text or y<1 or y>9999:return None
    d,m=map(int,text.split('/'))
    try:return date(y,m,d)
    except ValueError:return None

def dates(key,entry,y):
    """Datas referentes ao ano da ocasião principal, inclusive a véspera em dezembro."""
    return _pair(key,entry['day'],entry['second'],entry['moving'],entry['eve'],y)
@lru_cache(maxsize=210)
def _pair(key,day,other,moving,eve,y):
    main=easter(y)-timedelta(days=47 if key=='f_folia' else 0) if moving else fixed(day,y)
    if eve:return main,main-timedelta(days=1) if main and main>date.min else None
    second=fixed(other,y)
    if main and second:
        # Duas datas independentes. Uma segunda data no fim de dezembro pode
        # celebrar um aniversário de janeiro do ano seguinte.
        if (second-main).days>182:second=fixed(other,y-1)
        elif (main-second).days>182:second=fixed(other,y+1)
    return main,second

def occasions(key,d,day):
    return [dates(key,d,y) for y in range(day.year-1,day.year+10) if 1<=y<=9999]
def matches(key,d,day):
    for y in range(max(1,day.year-1),min(9999,day.year+1)+1):
        main,second=dates(key,d,y)
        if main==day:return main,True
        if second==day:return main,False
    return None
def upcoming(key,d,day):
    pairs=occasions(key,d,day)
    return min((v for pair in pairs for v in pair if v and v>=day),default=None)
def new_year(day):
    return min(9999,day.year+int(day.month==12))

def edition(key,d,day):
    """A idade é a da data festejada. Em 31/12 o brinde já aponta para o próximo ano."""
    if key==NEWYEAR and day.month in (1,12):return new_year(day)
    hit=matches(key,d,day)
    if hit and hit[0]:return hit[0].year
    return day.year
def age(key,d,day):
    if not d['year']:return None
    years=edition(key,d,day)-d['year']
    if not matches(key,d,day) and d['day']:
        target=fixed(d['day'],day.year)
        if target and target>day:years-=1
    return years if 0<=years<200 else None
def midnight(d,now):
    if now.hour!=23 or now.minute!=59 or now.date()==date.max:return 0
    day=now.date()+timedelta(days=1)
    return 60-now.second if (fixed(d['day'],day.year)==day or day.month==day.day==1) else 0

def scheduled(book,day,full):
    # A data principal vence uma data extra. Entre as principais,
    # aniversários precedem as festas. Empates mantêm a ordem de cadastro.
    candidates=[]
    for uid,d in book.items():
        if not d['on'] or full and not d['full']:continue
        k=face(uid);hit=matches(k,d,day)
        if hit:candidates.append((int(hit[1]),int(k==BIRTH),uid))
    return max(candidates,key=lambda x:x[:2])[2] if candidates else ''

def make_action(uid,record,now,seconds=0,manual=False):
    from . import rituais as rr
    from .gatilhos import Action
    key=face(uid)
    title=str(idioma.tr(DAYS[key].title))
    if key==BIRTH and record['who']:title+=' · '+record['who']
    r=rr.seed(310+tuple(DAYS).index(key),'birthday' if key==BIRTH else 'date',title,
              scene=key,priority=78,effect='Sem efeito',seconds=0,amount=record['amount'],
              holiday=uid,details=record)
    return Action(r,now,now+seconds if seconds else 0.,manual)

class Calendar:
    """Somente o vencedor corrente. Não altera cenas, regras ou vínculos armazenados."""
    def __init__(self):
        self.book={};self.selected=self.manual=None
        self.skip=None;self.lookup=None;self.cached=''
    def configure(self,cfg):
        book=cfg.get('festas',{})
        if not cfg['enabled'] or book!=self.book:
            self.lookup=None;self.selected=None
        self.book=book
        if not cfg['enabled']:self.manual=None
    def start(self,uid,entry,now,seconds=0):
        self.manual=make_action(uid,check(uid,entry),now,seconds,True)
        self.selected=None
    def cancel(self,pause=False):
        if pause:self.skip=date.today()
        self.manual=self.selected=None
        self.lookup=None
    def resume(self):
        self.skip=None;self.lookup=None
    def choose(self,moment,other,allow=True):
        if self.manual and not self.manual.alive(moment.now):self.manual=None
        if moment.quiet or not allow:
            self.selected=None
            return None
        if self.manual:
            self.selected=self.manual
            return self.manual
        key=(moment.local.date(),moment.playing)
        if key!=self.lookup:
            self.lookup=key
            self.cached=scheduled(self.book,*key)
        if not self.cached or self.skip==key[0] or other and (other.demo or other.rule['priority']>78):
            self.selected=None
            return None
        if not self.selected or self.selected.demo or self.selected.rule['holiday']!=self.cached:
            self.selected=make_action(self.cached,self.book[self.cached],moment.now)
        return self.selected
def details(cfg,key,action=None):
    if action and action.rule.get('holiday') and action.rule['scene']==key:return action.rule['details']
    return get(cfg.get('festas',{}),key)
