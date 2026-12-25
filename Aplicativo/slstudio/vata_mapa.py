"""K580RGB-PRO ANSI. Posição física, endereço RGB e tecla são três coisas diferentes."""
from __future__ import annotations
from typing import NamedTuple

class Key(NamedTuple):
    id:str
    slot:int
    led:str
    x:int
    y:int
    w:int
    h:int
    code:int
    @property
    def title(self):return SHORT.get(self.id,self.id)
    @property
    def center(self):return ((self.x+self.w*.5)/WIDTH,(self.y+self.h*.5)/HEIGHT)

# Coordenadas em quartos de tecla. A coluna de navegação começa em 15,5 u.
WIDTH=90
HEIGHT=25
SHORT={'Backspace':'←','LShift':'Shift','RShift':'Shift','PrtSc':'Prt','Scroll':'Scr',
       'Pause':'Pse','Caps':'Caps','LWin':'Win','LAlt':'Alt','RAlt':'Alt','LCtrl':'Ctrl',
       'RCtrl':'Ctrl','App':'≡','PgUp':'Pg↑','PgDn':'Pg↓','Home':'Hm','Up':'↑','Left':'←',
       'Down':'↓','Right':'→','NEnter':'↵','Num':'Num','Audio':'♫','Prev':'◀◀','Play':'▶','Next':'▶▶'}
SHORT.update({'N'+k:k for k in '0123456789-+./*'})
def _build():
    out=[]
    def group(x,row,names,slots,ids,codes):
        y=row*4+(row>0)
        for k,slot,led,code in zip(names.split(),slots,ids.split() if isinstance(ids,str) else ids,codes,strict=True):
            width={'Tab':6,'Backspace':8,'Caps':7,'Enter':9,'LShift':9,'RShift':11,'Space':25,
                   'N0':8,'\\':6,'LCtrl':5,'LWin':5,'LAlt':5,'RAlt':5,'FN':5,'App':5,'RCtrl':5}.get(k,4)
            height=8 if k in ('N+','NEnter') else 4
            out.append(Key(k,slot,'Keyboard_'+led,x,y,width,height,code))
            x+=width
    group(0,0,'Esc',[0],'Escape',[0x29])
    for n,x in enumerate((8,26,44)):
        keys=['F'+str(i+1) for i in range(4*n,4*n+4)]
        group(x,0,' '.join(keys),[12+n*24+6*i for i in range(4)],keys,range(58+n*4,62+n*4))
    group(62,0,'PrtSc Scroll Pause',[84,90,96],'PrintScreen ScrollLock PauseBreak',[70,71,72])
    group(0,1,'~ 1 2 3 4 5 6 7 8 9 0 - = Backspace',range(1,80,6),
          'GraveAccentAndTilde 1 2 3 4 5 6 7 8 9 0 MinusAndUnderscore EqualsAndPlus Backspace',[53,*range(30,40),45,46,42])
    group(62,1,'Ins Home PgUp',[85,91,97],'Insert Home PageUp',[73,74,75])
    group(74,1,'Num N/ N* N-',[103,109,115,121],'NumLock NumSlash NumAsterisk NumMinus',[83,84,85,86])
    def letters(s):return [ord(c)-61 for c in s]
    group(0,2,'Tab Q W E R T Y U I O P [ ] \\',range(2,81,6),
          'Tab Q W E R T Y U I O P BracketLeft BracketRight Backslash',[43,*letters('QWERTYUIOP'),47,48,49])
    group(62,2,'Del End PgDn',[86,92,98],'Delete End PageDown',[76,77,78])
    group(74,2,'N7 N8 N9 N+',[104,110,116,122],'Num7 Num8 Num9 NumPlus',[95,96,97,87])
    group(0,3,"Caps A S D F G H J K L ; ' Enter",[*range(3,70,6),81],
          'CapsLock A S D F G H J K L SemicolonAndColon ApostropheAndDoubleQuote Enter',[57,*letters('ASDFGHJKL'),51,52,40])
    group(74,3,'N4 N5 N6',[105,111,117],'Num4 Num5 Num6',[92,93,94])
    group(0,4,'LShift Z X C V B N M , . / RShift',[*range(4,65,6),82],
          'LeftShift Z X C V B N M CommaAndLessThan PeriodAndBiggerThan SlashAndQuestionMark RightShift',
          [2<<16,*letters('ZXCVBNM'),54,55,56,32<<16])
    group(66,4,'Up',[94],'ArrowUp',[82])
    group(74,4,'N1 N2 N3 NEnter',[106,112,118,124],'Num1 Num2 Num3 NumEnter',[89,90,91,88])
    group(0,5,'LCtrl LWin LAlt Space RAlt FN App RCtrl',[5,11,17,35,53,59,65,83],
          'LeftCtrl LeftGui LeftAlt Space RightAlt Function Application RightCtrl',
          [1<<16,8<<16,4<<16,44,64<<16,0x0d000000,101,16<<16])
    group(62,5,'Left Down Right',[89,95,101],'ArrowLeft ArrowDown ArrowRight',[80,81,79])
    group(74,5,'N0 N.',[107,119],'Num0 NumPeriodAndDelete',[98,99])
    out.append(out.pop(90))  # Enter numérico é a tecla 104.
    return tuple(out)
KEYS=_build()
# Controles superiores: funções próprias, sem declarar LEDs inexistentes no Artemis.
EXTRA=tuple(Key(name,slot,'',pos,-5,5,4,code) for name,slot,pos,code in zip(
    ('G1','G2','G3','G4','G5','REC','Audio','Prev','Play','Next'),
    (6,23,29,41,47,71,77,88,113,125),(0,6,12,18,24,31,53,60,66,72),
    (0x07000003,0x07000103,0x07000203,0x07000303,0x07000403,0x07000019,0x07000014,0x020000b6,0x020000cd,0x020000b5)))
BY_ID={k.id:k for k in KEYS+EXTRA}
SLOTS=tuple(k.slot for k in KEYS)
INDEX={k.id:i for i,k in enumerate(KEYS)}
ZERO=bytes(312)
GROUPS={
 'WASD':('W','A','S','D'),
 'Setas':('Left','Up','Down','Right'),
 'Ações':('Q','E','R','F','G','X','C','V','Tab','Space','LShift','LCtrl'),
 'Números':tuple('1234567890'),
 'Funções':tuple('F'+str(i) for i in range(1,13)),
 'Numérico':tuple(k.id for k in KEYS if k.x>=74),
 'Navegação':tuple(k.id for k in KEYS if 62<=k.x<74),
 'Letras':tuple(k.id for k in KEYS if len(k.id)==1 and k.id.isalpha()),
 'Todas':tuple(k.id for k in KEYS)}
def expand(frame,planar=False,base=None):
    if not isinstance(frame,bytes) or len(frame)!=312:raise ValueError('Esperadas 104 cores RGB.')
    buf=bytearray(base or bytes(378))
    if len(buf)!=378:raise ValueError('Mapa de LEDs inválido.')
    if planar:
        for i,k in enumerate(SLOTS):buf[k::126]=frame[3*i:3*i+3]
    else:
        for i,k in enumerate(SLOTS):buf[3*k:3*k+3]=frame[3*i:3*i+3]
    return bytes(buf)
def unpack(planar):
    if len(planar)!=378:raise ValueError('Mapa de LEDs incompleto.')
    return b''.join(planar[k::126] for k in SLOTS)
