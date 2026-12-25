"""Memória do K580PRO V10.0.6. Edições manuais e troca autorizada do mapa de cores."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import time
from .vata_mapa import BY_ID,expand
from .vata_usb import Snapshot,ensure,validate_page
from . import arquivo as ar

ALL=('Fixa','Respiração','Arco-íris','Clarão','Gotas','Roda','Ondas','Estrelas','Sombra',
     'Serpente','Fluxo neon','Reação','Senoide','Varredura','Moinho','Cascata','Flores','Tempestade')
EFFECTS={i:name for i,name in enumerate(ALL,1) if not (0x2a0b0>>(i-1))&1}
EFFECTS.update({21:'Mapa gravado',0:'Sem luz'})
SLEEP={0:'Nunca',2:'1 min',3:'1 min 30 s',4:'2 min',6:'3 min',8:'4 min',10:'5 min',20:'10 min',30:'15 min',40:'20 min'}
MEDIA={'Mudo':0xe2,'Volume +':0xe9,'Volume −':0xea,'Anterior':0xb6,'Reproduzir ou pausar':0xcd,
       'Próxima':0xb5,'Parar':0xb7,'Brilho +':0x6f,'Brilho −':0x70,'Calculadora':0x192,'Pesquisar':0x221,'Página inicial':0x223,'E-mail':0x18a,'Meu computador':0x194,'Favoritos':0x22a,'Player de mídia':0x183}
CODES={k:x.code for k,x in BY_ID.items() if k not in ('FN','REC','Audio') and x.code<0x01000000}
CODES.update({'F'+str(i):0x68+i-13 for i in range(13,25)})
CODES.update({k:v|0x02000000 for k,v in MEDIA.items()})
COMMANDS={'Fechar janela':0x0004003d,'Bloquear computador':0x0008000f,
 'Executar':0x00080015,'Mostrar área de trabalho':0x00080007,'Ampliar':0x0001002e,
 'Reduzir':0x0001002d,'Gerenciador de tarefas':0x00030029,'Desfazer':0x0001001d,
 'Salvar':0x00010016,'Bloqueio do Windows':0x07000001,'Iluminação':0x0700000b,
 'Função Fn1':0x0d000000}
# As funções abaixo vieram da comparação antes/depois no próprio 580RGB-PRO.
COMMANDS.update({'Função Fn2':0x0d010000,'Bloqueio do teclado':0x07000002,'Desativar tecla':0})
MOUSE={name:0x01000100|(n<<16) for n,name in enumerate(('Clique esquerdo','Clique direito','Clique central','Voltar','Avançar'),1)}
CODES.update(COMMANDS);CODES.update(MOUSE)
TRIGGERS=(0x0d000000,0x0d010000)
STAMP=bytes((90,165))
NATIVE_COLORS={k:'Cor '+str(k+1) for k in range(7)}
NATIVE_COLORS[7]='Multicor'
DEFAULT_FN={'Esc':0x07000004,'F1':0x02000070,'F2':0x0200006f,'F3':0x0004002b,'F4':0x0008000b,
 'F5':0x00080007,'F6':0x02000221,'F7':0x020000b6,'F8':0x020000cd,'F9':0x020000b5,
 'F10':0x020000e2,'F11':0x020000ea,'F12':0x020000e9,'PrtSc':0x0700000b,'Scroll':0x08040001,
 'Pause':0x08000001,'1':0x07000005,'2':0x07000006,'3':0x07000007,'4':0x07000008,
 'Ins':0x08000000,'Home':0x08070000,'Del':0x08020000,'Caps':0x07000012,'G':0x0700000a,
 'RShift':0x07000011,'LWin':0x07000001,'Up':0x08030100,'Left':0x08040200,'Down':0x08030200,
 'Right':0x08040100,'FN':0x0d000000,'REC':0x0700001a,**{'G'+str(i):57+i for i in range(1,6)}}
FIXED=frozenset(('FN','Esc','REC','Audio'))
RESERVED=FIXED|{'1','2','3','4','Home','Ins','Del','Pause','PrtSc','Scroll','Up','Down','Left','Right','LWin'}
LAYERS={'base':'Normal','fn':'Fn1','fn2':'Fn2','tap':'Tap'}
DEFAULT_TAP={k:BY_ID[v].code for k,v in zip(('W','A','S','D','Up','Left','Down','Right'),('Up','Left','Down','Right','W','A','S','D'))}
PARTS={'base':(3,0),'fn':(3,1),'fn2':(3,2),'tap':(3,3),'settings':(4,0),'colors':(6,0)}
def at(blob,key):
    p=BY_ID[key].slot*4
    return int.from_bytes(blob[p:p+4],'big')
def description(value,layer='base'):
    if not value:return 'Tecla desativada' if layer=='base' else 'Sem função extra'
    for title,code in CODES.items():
        if value==code:return title
    if value>>24==0 and value&255 and (value&255) in CODES.values():
        return ' + '.join([name for bit,name in enumerate(('Ctrl','Shift','Alt','Win','RCtrl','RShift','RAlt','RWin')) if value&(1<<(bit+16))]+[description(value&255)])
    if value&0xffff00ff==0x07000003:return 'Macro interna G'+str(1+((value>>8)&255))
    if value==0x07000019:return 'REC'
    if value==0x07000004:return 'Restaurar pelo teclado'
    return 'Função interna'
def original(layer,key):
    if layer=='base':return BY_ID[key].code
    if layer=='fn':return DEFAULT_FN.get(key,0)
    if layer=='tap':return DEFAULT_TAP.get(key,0)
    return 0
def combo(key,mods=0):
    ensure(key in CODES and type(mods) is int and 0<=mods<=255,'Destino inválido.')
    code=CODES[key]
    ensure(not mods or code<256,'Use modificadores apenas com uma tecla comum.')
    return code|(mods<<16)
def allowed(v,layer,key):
    return (v==original(layer,key) or v in CODES.values() or (not v and layer!='base') or
            v&0xff00ff00==0 and v&255 in CODES.values())
def validate_changes(part,before,after):
    ensure(part in PARTS and type(after) is bytes and len(before)==len(after),'Página inválida.')
    if part in LAYERS:
        valid=set()
        for key in BY_ID:
            if key in (FIXED if part!='fn' else RESERVED):continue
            val=at(after,key)
            if val!=at(before,key):
                ensure(allowed(val,part,key) and allowed(at(before,key),part,key),
                       'Função especial protegida. A matriz não foi alterada.')
                valid.add(BY_ID[key].slot)
        # No rádio há exatamente 126 funções, sem os 8 bytes finais do USB.
        ensure(len(before) in (504,512),'Tamanho de matriz inválido.')
        if len(before)==512:
            ensure(before[510:] in (STAMP,bytes(2)) and after[510:] in (STAMP,bytes(2)),'Assinatura da matriz desconhecida.')
        ensure(all(i//4 in valid or v==before[i] for i,v in enumerate(after[:510])),'Posição protegida.')
        if before[510:]!=after[510:]:ensure(valid,'Mudança de marcador sem teclas.')
        if after[510:]==bytes(2) and before!=after:
            ensure(all(at(after,k)==original(part,k) for k in BY_ID),'Há outras personalizações nessa camada.')
    if part=='settings':
        validate_page(before);validate_page(after)
        mode=after[10]
        positions={3,9,10,11,22,24}
        ensure(after[22] in (0,*range(10,128)) or after[22]==before[22])
        ensure(after[3]==before[3] or 0<=after[3]<=4)
        ensure(after[24]==before[24] or after[24] in SLEEP)
        if before[9:12]!=after[9:12]:
            ensure(mode in EFFECTS and after[9]==int(mode==21))
            ensure(after[11]==before[11] or mode==21 and after[11]==32)
        for k in EFFECTS:
            if k==0:continue
            i=58+2*(18 if k==21 else k-1)
            positions.update((i,i+1))
            ensure(after[i]==before[i] or after[i]<=4)
            ensure(after[i+1]==before[i+1] or (after[i+1]>>4)<=4 and (after[i+1]&15)<=7 and ((after[i+1]&15)==(before[i+1]&15) or k not in (3,15,21)))
        ensure(all(i in positions or v==before[i] for i,v in enumerate(after)),'Campo protegido.')
    if part=='colors':
        from .vata_mapa import unpack
        ensure(expand(unpack(after),True,before)==after,'LED fora do mapa.')
@dataclass(frozen=True)
class Request:
    title:str
    # (região, valor visto na tela, valor confirmado)
    changes:tuple
def remap(state,layer,changes):
    ensure(layer in LAYERS)
    before=getattr(state,layer);new=bytearray(before)
    for key,code in changes.items():
        i=BY_ID[key].slot*4
        new[i:i+4]=code.to_bytes(4,'big')
    if new!=before and len(before)==512:
        # Os padrões de fábrica deste teclado chegam sem o marcador de edição.
        new[510:]=STAMP
    validate_changes(layer,before,bytes(new))
    return Request('Funções das teclas',((layer,before,bytes(new)),))
def assign(state,layer,changes):
    # No utilitário original, selecionar Fn2 em uma só camada sobrescreve também
    # a tecla normal. Aqui o único caminho para designar o modificador é Normal.
    rows={layer:dict(changes)}
    for k,code in changes.items():
        prev=at(getattr(state,layer),k)
        if code==prev:continue
        if code in TRIGGERS or prev in TRIGGERS:
            ensure(layer=='base' and k not in RESERVED,'Defina ou remova a tecla de função na camada Normal.')
            for page in ('fn','fn2'):
                old=at(getattr(state,page),k)
                ensure(old in (original(page,k),prev),'Essa tecla já tem uma segunda função. Confira a camada '+LAYERS[page]+'.')
                rows.setdefault(page,{})[k]=code if code in TRIGGERS else original(page,k)
    return Request('Funções das teclas',tuple(remap(state,p,data).changes[0] for p,data in rows.items()))
def native(state,*,mode=None,level=None,speed=None,color=None,sleep=None,debounce=None,tap=None,grid=None):
    before=state.settings
    page=bytearray(before)
    if sleep is not None:
        ensure(sleep in SLEEP);page[24]=sleep
    if debounce is not None:
        ensure(1<=debounce<=5);page[3]=debounce-1
    if tap is not None:
        ensure(tap==0 or 10<=tap<=127);page[22]=tap
    changes=[]
    if grid is not None:
        mode=21
        changes.append(('colors',state.colors,expand(grid,True,state.colors)))
    if mode is not None:
        ensure(mode in EFFECTS)
        page[9]=int(mode==21);page[10]=mode
        if mode==21:page[11]=32
        if mode:
            slot=58+2*(18 if mode==21 else mode-1)
            if level is not None:
                ensure(0<=level<=4);page[slot]=level
            if color is not None and mode not in (3,15,21):
                ensure(color in NATIVE_COLORS);page[slot+1]=(page[slot+1]&240)|color
            if speed is not None and mode not in (1,21):
                ensure(0<=speed<=4);page[slot+1]=speed<<4|page[slot+1]&15
    changes.append(('settings',before,bytes(page)))
    for row in changes:validate_changes(*row)
    return Request('Memória do teclado',tuple(changes))

# A permissão fica neste PC, separada dos perfis importados. Uma cópia nova do
# aplicativo e um teclado cujo mapa foi alterado fora dele não ganham permissão.
PROFILE_TITLE='Troca de perfil'
SLOT_ERROR='A memória mudou. Confira o mapa e reative a troca de perfis.'
def active_grid(state):
    if state and state.settings[9:12]==bytes((1,21,32)) and state.settings[94]==4:
        return state.grid
    return None
def _permission(root):return Path(root)/'Teclado'/'K580-1006-perfis.json'
def permitted_maps(root):
    try:
        data=ar.parse(ar.read(_permission(root),1024))
        hashes=data.get('colors')
        if (data.get('v')==1 and type(hashes) is list and 0<len(hashes)<=2 and
            all(type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h) for h in hashes) and
            data.get('sha256')==ar.sha(ar.pack(hashes))):
            return tuple(hashes)
    except (OSError,ValueError,TypeError,AttributeError):pass
    return ()
def _permit(root,*maps):
    hashes=list(dict.fromkeys(ar.sha(data) for data in maps))
    ar.durable(_permission(root),ar.pack(dict(v=1,colors=hashes,sha256=ar.sha(ar.pack(hashes)))))
    ensure(permitted_maps(root)==tuple(hashes),'Falha ao salvar a opção de perfis neste PC.')
def enable_profiles(root,state):
    if state is None:_permit(root);return
    ensure(active_grid(state) is not None,'Ative Mapa gravado com brilho 4/4 antes de usar a troca de perfis.')
    _permit(root,state.colors)
def profile_request(root,state,grid):
    ensure(active_grid(state) is not None and ar.sha(state.colors) in permitted_maps(root),SLOT_ERROR)
    # Só os 104 índices de LED. Nenhum campo de ajuste, camada ou macro.
    row=('colors',state.colors,expand(grid,True,state.colors))
    validate_changes(*row)
    return Request(PROFILE_TITLE,(row,))

# Histórico por operação. A cópia não contém digitação, comandos de macro ou executáveis.
def _file(root):return Path(root)/'Teclado'/'K580-1006.json'
def history(root):
    p=_file(root)
    if not p.exists():return []
    record=ar.parse(ar.read(p,50000))
    rows=record['items']
    ensure(type(rows) is list and len(rows)<=3 and record['sha256']==ar.sha(ar.pack({'items':rows})),
           'Confira a integridade da cópia do teclado.')
    return rows
def undo(root,index,state):
    row=history(root)[index];changes=[]
    for part,old,new in reversed(row['changes']):
        source=bytes.fromhex(new);target=bytes.fromhex(old)
        actual=getattr(state,part)
        # Reverter só as diferenças desta edição. Preservar alterações posteriores em outras teclas.
        if part in LAYERS and len(source)==len(target) and {len(source),len(actual)}=={504,512}:
            # Ao mudar de transporte, restaurar as teclas sem inventar bytes
            # auxiliares. O marcador USB é calculado abaixo quando necessário.
            source=source[:504]+actual[504:]
            target=target[:504]+actual[504:]
        ensure(len(source)==len(target)==len(actual))
        output=bytearray(actual)
        ranges=range(0,len(output),4) if part in LAYERS else range(len(output))
        size=4 if part in LAYERS else 1
        for i in ranges:
            sl=slice(i,i+size)
            if source[sl]!=target[sl]:
                ensure(actual[sl] in (source[sl],target[sl]),'O mesmo campo mudou desde a gravação. Releia o teclado.')
                output[sl]=target[sl]
        if part in LAYERS and output[510:]==bytes(2) and any(at(output,k)!=original(part,k) for k in BY_ID):
            output[510:]=STAMP
        validate_changes(part,actual,bytes(output))
        changes.append((part,actual,bytes(output)))
    return Request('Desfazer gravação',tuple(changes))
def save(root,request,rows):
    data={'title':request.title,'when':time.strftime('%d/%m/%Y · %H:%M:%S'),
          'changes':[[p,b.hex(),a.hex()] for p,b,a in rows]}
    previous=history(root)
    if request.title==PROFILE_TITLE:
        # Reservar espaço para edições manuais mesmo com muitas trocas de jogo.
        previous=[row for row in previous if row.get('title')!=PROFILE_TITLE]
    items=[data,*previous[:2]]
    ar.durable(_file(root),ar.pack({'items':items,'sha256':ar.sha(ar.pack({'items':items}))}))
    ensure(history(root)==items,'Não foi possível verificar a cópia do teclado.')
def transaction(request,root,state,read,write,*,ready=None):
    ensure(type(request) is Request and isinstance(state,Snapshot) and bool(request.changes))
    rows=[]
    for part,old,new in request.changes:
        ensure(getattr(state,part)==old,'O teclado mudou. Leia a configuração novamente.')
        validate_changes(part,old,new)
        if old!=new:rows.append((part,old,new))
    if not rows:return 'O teclado já usa esses valores.'
    ensure(len({p for p,_,_ in rows})==len(rows))
    for p,b,a in rows:ensure(read(*PARTS[p])==b,'O teclado mudou antes da cópia.')
    if ready and not ready():return None
    save(root,request,rows)
    attempted=[]
    try:
        for p,b,a in rows:
            ensure(read(*PARTS[p])==b,'O teclado mudou durante a edição.')
            if ready:
                # Só a operação automática, limitada à página de cores, pode
                # ficar obsoleta enquanto se confere a memória pelo rádio.
                ensure(len(rows)==1 and p=='colors' and request.title==PROFILE_TITLE)
                if not ready():return None
                ensure(ar.sha(b) in permitted_maps(root),SLOT_ERROR)
                _permit(root,b,a)
            attempted.append((p,b,a))
            write(*PARTS[p],a)
            ensure(read(*PARTS[p])==a,'O teclado não confirmou a alteração.')
        for p,b,a in rows:ensure(read(*PARTS[p])==a,'Falha ao conferir a gravação.')
    except Exception as e:
        uncertain=False
        for p,b,a in reversed(attempted):
            try:
                current=read(*PARTS[p])
                # Só para cores com uma página parcial composta unicamente
                # dos valores antigo e novo. Nunca sobrescrever outra edição.
                partial=(ready is not None and p=='colors' and len(current)==len(b) and current!=b
                         and all(c in (v,w) for c,v,w in zip(current,b,a)))
                if current==a or partial:write(*PARTS[p],b)
                if read(*PARTS[p])!=b:uncertain=True
            except Exception:uncertain=True
        if uncertain:raise ValueError('Gravação não confirmada. Reconecte o teclado e confira a última cópia antes de continuar.') from e
        raise ValueError('Gravação interrompida. Os valores anteriores foram conferidos.') from e
    return 'Gravado e conferido no K580PRO.'
