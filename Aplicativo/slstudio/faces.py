"""Identificadores estáveis dos painéis locais. Os doze índices antigos são preservados."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Face:
    title:str
    theme:str
    detail:str
    needs:str=''
    fps:int=10

MODELS={
 # Não reordenar. O editor antigo persiste o índice.
 'reator':Face('Reator duplo','Futurista','Temperaturas da CPU e GPU','gpu',12),
 'hangar':Face('Turbina vetorial','Futurista','RPM e comando da fan','',15),
 'radar':Face('Sonar','Futurista','Uso da CPU e RAM','',12),
 'hiper':Face('Hiperespaço','Futurista','GPU em uso e temperatura','gpu',12),
 'satelites':Face('Sistema orbital','Futurista','Uso de CPU, GPU e RAM','gpu',10),
 'espectro':Face('Espectro SL','Futurista','Artemis e os 40 LEDs','rgb',15),
 'vidas':Face('Pontos de vida','Geek e arcade','Memória livre e uso','mem',8),
 'blocos':Face('Quebra-blocos','Geek e arcade','Carga de CPU e GPU','gpu',12),
 'mascote':Face('Companheiro','Geek e arcade','CPU e relógio','',8),
 'console':Face('Terminal verde','Geek e arcade','Sessão, processos e RAM','sys',6),
 'duelo':Face('Duelo térmico','Geek e arcade','Temperaturas da CPU e GPU','gpu',8),
 'tesouro':Face('Baú de moedas','Geek e arcade','Espaço livre do sistema','disk',8),
 'cronografo':Face('Cronógrafo','Relógios','Hora, minuto, segundo e dia','',12),
 'solar':Face('Sol e Lua','Relógios','Hora local e fase do dia','',8),
 'ponteiros':Face('Meridiano','Relógios','Mostrador de 24 horas','',8),
 'romano':Face('Tempo romano','Relógios','Hora local analógica','',10),
 'nixie':Face('Válvulas','Relógios','Horas e segundos','',8),
 'pendulo':Face('Pêndulo','Relógios','Hora e dia da semana','',15),
 'nautica':Face('Rosa dos ventos','Antiguidade','RPM e comando da fan','',10),
 'ampulheta':Face('Ampulheta','Antiguidade','RAM em uso','mem',10),
 'lotus':Face('Lótus','Antiguidade','Temperatura da GPU','gpu',10),
 'mosaico':Face('Mosaico','Antiguidade','Disco do sistema em uso','disk',8),
 'escaravelho':Face('Escaravelho','Antiguidade','Uso e temperatura da GPU','gpu',10),
 'papiro':Face('Calendário solar','Antiguidade','Data, semana e hora local','',6),
 'mare':Face('Maré','Minimalista','Memória usada e total','mem',12),
 'dupla':Face('Contraste','Minimalista','Carga de CPU e GPU','gpu',10),
 'disco':Face('Espaço livre','Minimalista','Disco livre e capacidade','disk',8),
 'sessao':Face('Desde o início','Minimalista','Tempo ligado e processos','sys',8),
 'gota':Face('Duas vias','Minimalista','Recebimento e envio','net',10),
 'neve':Face('Brisa','Minimalista','Rotação e hora local','',10),
 'tacometro':Face('Linha vermelha','Instrumentos','RPM e temperatura da CPU','',12),
 'banda':Face('Banda larga','Instrumentos','Tráfego da rede local','net',10),
 'sistema':Face('Sala de controle','Instrumentos','Temperaturas, cargas e RAM','gpu',8),
 'grafico':Face('Último minuto','Instrumentos','Histórico de uso CPU e GPU','gpu',6),
 'deco':Face('Art déco','Instrumentos','Calor e uso da CPU','',10),
 'paleta':Face('Paleta do jogo','Instrumentos','Dados personalizáveis','rgb',12),
 'fluidez':Face('Fluidez do jogo','Instrumentos','FPS e tempo de quadro em 30 s','times',5),
 'musica':Face('Música','Som','Seis visuais com a saída de áudio','rgb',15),
 'polar':Face('Aurora polar','Ambilight','Céu e reflexos por região do Artemis','rgb',15),
 'planeta':Face('Planeta vivo','Ambilight','Atmosfera e nuvens com as cores da tela','rgb',15),
 'singularidade':Face('Horizonte de eventos','Ambilight','Buraco negro e disco incandescente','rgb',15),
 'brasa':Face('Brasas','Ambilight','Chamas que reagem aos dois lados da SL','rgb',15),
    'lumi':Face('Mascote','Vida','Chibi com skins, humor e conquistas','rgb',12),
 'spotify':Face('Spotify','Som','Capa, faixa, artista e tempo de reprodução','',15),
 'recado':Face('Celebrações','Vida','Mensagens e datas da página Eventos','',12),
}
from .festas import DAYS as HOLIDAYS
MODELS.update({k:Face(v.title,'Festas e datas',v.detail,'festas',15) for k,v in HOLIDAYS.items()})
# Manter as posições antigas, inclusive as nove datas.
MODELS['glitch']=Face('Glitch','Futurista','Cortes de cor e interferência digital','glitch',15)
NATIVE=12
KEYS=tuple(MODELS)
PALETTE=NATIVE+KEYS.index('paleta')
MUSIC=NATIVE+KEYS.index('musica')
def model(face):
    return MODELS[KEYS[face-NATIVE]] if NATIVE<=face<NATIVE+len(KEYS) else None
def wants_gpu(face):
    return face in (10,11) or bool((item:=model(face)) and item.needs=='gpu')
