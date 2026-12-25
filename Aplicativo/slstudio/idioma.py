"""Idioma da apresentação. O modelo, os IDs do Artemis e o protocolo permanecem canônicos."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import ctypes,json,os,re

SUPPORTED=('pt','en','fr')
CHOICES=('auto',*SUPPORTED)
NATIVE={'pt':'Português','en':'English','fr':'Français'}
PREF='auto'
FILE=Path(__file__).with_name('idiomas.json')
EDGE=' \r\n\t·•→◀▶◆─—↗✓○●▲▼|/+-−…:»›‹«°×{}[]()“”‘’.,!?*%"\'#\\≤≥'
WORDS=re.compile(r'[^\W\d_]+',re.UNICODE)
SPACES=re.compile(r'\s+')
SPLIT=re.compile(r'(\s*[·•│\n→↗›|]\s*|\s+[/—–•·+]\s+|\s{2,}|\s*:\s+|\s*\(\s*|\s*\)\s*)')
FIELD=re.compile(r'{([#~@])}')
DIGITS=r'([+\-−]?[0-9][0-9.,\u00a0\u202f]*)'
DECIMAL=re.compile(r'(?<![\w,])(\d+),(\d{1,3})(?=\s*(?:$|ms\b|s\b|°|%|Hz\b|fps\b|[KMGT]i?B\b|×|·|/))')
DATE=re.compile(r'(?<![\w/])(\d\d)/(\d\d)/(\d{4})(?![\w/])')
OF=re.compile(r'(?<=\d) de (?=\d)')
PATH=re.compile(r'^(?:[a-zA-Z]:[\\/]|\\\\|https?://|file:|[^\s]+@[\w.]+\.)')
audit=None

def system_id():
    """Idioma de interface da conta atual. A região de números e datas é independente."""
    try:
        lang=ctypes.windll.kernel32.GetUserDefaultUILanguage
        lang.restype=ctypes.c_ushort
        return lang()
    except (AttributeError,OSError):return None

def recognize(value):
    if type(value) is int:return {0x16:'pt',0x09:'en',0x0c:'fr'}.get(value & 0x3ff,'en')
    if isinstance(value,str):
        name=re.split(r'[-_.@]',value.strip().lower(),maxsplit=1)[0]
        if name in SUPPORTED:return name
    return 'en'

def resolve(preference='auto',system=None):
    if preference in SUPPORTED:return preference
    return recognize(system_id() if system is None else system)

CURRENT=resolve()

def options():
    auto={'pt':'Automático','en':'Automatic','fr':'Automatique'}[CURRENT]
    return [('auto',verbatim(auto+'  ·  '+NATIVE[resolve()]))]+[(k,verbatim(v)) for k,v in NATIVE.items()]

def use(value):
    global CURRENT,PREF
    if value not in CHOICES:raise ValueError('Idioma inválido.')
    lang=resolve(value)
    changed=lang!=CURRENT
    # Ler o catálogo uma vez no momento da troca, nunca ao produzir cada quadro.
    if lang!='pt':table(lang)
    PREF=value;CURRENT=lang
    return changed

def startup():
    """Aplica o idioma antes de criar a primeira janela, sem fazer gravações."""
    try:
        p=Path(os.environ['LOCALAPPDATA'])/'SLStudio'/'Biblioteca'/'colecao.json'
        if p.is_file() and p.stat().st_size<=32*1024*1024:
            data=json.loads(p.read_bytes())
            mode=data['studio']['general'].get('language','auto')
            if mode in CHOICES:return use(mode)
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):pass
    return use('auto')

def key(text):
    return SPACES.sub(' ',text).strip(EDGE)

class Visible(str):
    """Nome digitado pelo usuário ou valor já preparado para exibição."""
    __slots__=()

def verbatim(text):
    return Visible(text) if isinstance(text,str) and not isinstance(text,Visible) else text

def join(*parts):
    """Une texto da interface e campos literais sem passar os nomes de novo pelo catálogo."""
    return verbatim(''.join(tr(v) for v in parts))

@lru_cache(maxsize=1)
def catalog():
    return json.loads(FILE.read_text(encoding='utf-8'))

@lru_cache(maxsize=2)
def table(lang):
    data=catalog()
    pos=SUPPORTED.index(lang)-1
    book={};fallback={};pieces={};templates={}
    parts=set(data['parts'])
    for source,pair in data['strings'].items():
        name=key(source)
        target=pair[pos]
        if not name or not target:continue
        book[name]=target
        if name.isupper():fallback.setdefault(name.casefold(),target)
        else:fallback[name.casefold()]=target
        start=WORDS.match(name)
        if name in parts and start:
            initial=start[0].casefold()
            pieces.setdefault(initial,[]).append((name,target))
    for values in pieces.values():values.sort(key=lambda i:(-len(i[0]),i[0].isupper()))
    for src,pair in data.get('models',{}).items():
        fields=FIELD.split(src)
        types=fields[1::2]
        pattern=''.join((DIGITS if val=='#' else r'([^\n]{0,512}?)') if i%2 else
                        re.escape(val).replace(r'\ ',r'\s') for i,val in enumerate(fields))
        initial='#' if src.startswith('{#}') else src[0]
        templates.setdefault(initial,[]).append((re.compile(pattern).fullmatch,types,pair[pos]))
    return book,fallback,pieces,templates

def _case(src,dst):
    if src.isupper():return dst.upper()
    if src.islower() and dst and not dst.isupper():return dst[0].lower()+dst[1:]
    if src.istitle() and dst:return dst[0].upper()+dst[1:]
    return dst

def direct(raw,lang):
    src=raw.strip(EDGE)
    if not src:return None
    book,folded,_,_=table(lang)
    name=SPACES.sub(' ',src)
    target=book.get(name)
    if target is None:
        alt=folded.get(name.casefold())
        if alt is None:return None
        target=_case(name,alt)
    i=raw.index(src)
    lead,tail=raw[:i],raw[i+len(src):]
    if lang=='fr' and tail.startswith(('?','!')):tail='\u00a0'+tail
    return lead+target+tail

def model(raw,lang):
    """A frase inteira decide a ordem. # número, @ nome preservado, ~ outra legenda."""
    value=raw.strip()
    if not value or len(value)>1800:return None
    index='#' if value[0].isdecimal() else value[0]
    for match,types,title in table(lang)[3].get(index,()):
        m=match(value)
        if m is None:continue
        values=[render(lang,v) if typ=='~' and v else v for typ,v in zip(types,m.groups())]
        start=raw.index(value)
        return raw[:start]+title.format(*values)+raw[start+len(value):]
    return None

def fragments(raw,lang):
    # Somente fragmentos marcados no catálogo. Nomes de arquivo e atalhos permanecem literais.
    if '://' in raw or ':\\' in raw:return raw
    parts=table(lang)[2]
    i=0;out=[]
    for token in WORDS.finditer(raw):
        a,b=token.span()
        if a<i or a and (raw[a-1].isalnum() or raw[a-1] in '_.\\'):continue
        alt=None
        for src,target in parts.get(token.group().casefold(),()):
            end=a+len(src)
            if end>len(raw) or end<len(raw) and (raw[end].isalnum() or raw[end] in '_\\'):continue
            chunk=raw[a:end]
            if chunk!=src and chunk.casefold()!=src.casefold():continue
            if alt and len(src)<alt[0]-a:break
            if chunk==src:
                alt=(end,target)
                break
            if not alt:alt=(end,_case(chunk,target))
        if alt:
            out.extend((raw[i:a],alt[1]))
            i=alt[0]
    return ''.join(out)+raw[i:] if out else raw

def numbers(text,lang):
    if lang=='en':
        if ',' in text:text=DECIMAL.sub(r'\1.\2',text)
        if '/' in text:text=DATE.sub(r'\2/\1/\3',text)
        if ' de ' in text:text=OF.sub(' of ',text)
    return text

@lru_cache(maxsize=4096)
def render(lang,source):
    if PATH.match(source.lstrip()):return verbatim(source)
    translated=direct(source,lang)
    if translated is not None:return Visible(translated)
    translated=model(source,lang)
    if translated is not None:return Visible(numbers(translated,lang))
    if '\n' in source:return Visible('\n'.join(render(lang,v) if v else '' for v in source.split('\n')))
    items=SPLIT.split(source)
    for i in range(0,len(items),2):
        part=items[i]
        if part and part!=source and WORDS.search(part):
            single=direct(part,lang) or model(part,lang)
            items[i]=single if single is not None else fragments(part,lang)
        elif part==source:items[i]=fragments(part,lang)
    result=numbers(''.join(items),lang)
    if audit is not None:audit(source,result)
    return Visible(result)

def tr(source):
    lang=CURRENT
    if lang=='pt' or not isinstance(source,str) or not source or isinstance(source,Visible):return source
    if not WORDS.search(source) and ',' not in source and '/' not in source:return source
    return render(lang,source)

def searchable(*terms):
    """Pesquisa o nome original e o exibido, sem alterar a chave de seleção."""
    raw=' '.join(terms)
    if CURRENT=='pt':return raw
    return raw+' '+' '.join(tr(s) for s in terms)

def clockname(index,values):
    return values[CURRENT][index]

_WEEK={'pt':'SEG TER QUA QUI SEX SÁB DOM'.split(),
       'en':'MON TUE WED THU FRI SAT SUN'.split(),
       'fr':'LUN MAR MER JEU VEN SAM DIM'.split()}
_MONTH={'pt':'JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ'.split(),
        'en':'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(),
        'fr':'JAN FÉV MAR AVR MAI JUN JUI AOÛ SEP OCT NOV DÉC'.split()}

def local(pt,en,fr):
    return verbatim(pt if CURRENT=='pt' else fr if CURRENT=='fr' else en)

def weekday(now):
    return verbatim(clockname(now.weekday(),_WEEK))

def month(now):
    return verbatim(clockname(now.month-1,_MONTH))

def calendar(now,gap='  '):
    return verbatim(gap.join((weekday(now),f'{now.day:02}',month(now))))

def url(path):
    support={'Ambilight da SL.html':'ambilight','Guia SL LCD Controle.html':'placa'}.get(path.name)
    if path.name=='Guia.html' and path.parent.name=='NucleoSL':support='nucleo'
    if support:
        suffix='' if CURRENT=='pt' else '.'+CURRENT
        root=path.parent.parent if path.parent.name=='NucleoSL' else path.parent
        page=root/'slstudio'/(support+suffix+'.html')
        if page.is_file() and (CURRENT!='pt' or support=='ambilight' or not path.is_file()):return page
    if CURRENT=='pt':return path
    candidate=path.with_name(path.stem+'.'+CURRENT+path.suffix)
    return candidate if candidate.is_file() else path
