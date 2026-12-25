"""Escolha da saída no Lumen de uso diário. Nenhuma decisão controla RPM."""
from dataclasses import dataclass
import time
from slguard.telemetry import MAX_READ

@dataclass(frozen=True)
class Alert:
    badge: str
    summary: str
    advice: str
    urgent: bool=False

def cooling_alert(hw,now=None):
    """Avalia somente a última consulta, independentemente da origem RGB.

    O rádio é necessário ao motor apenas no cabo original. Depois da troca,
    a presença ou ausência do dongle não comprova o estado do CPU_FAN.
    """
    if hw.board=='Verificar cabo':
        return Alert('Confira a ligação','A ligação mudou. Confira a SL e o CPU_FAN.',
                     'Os sinais de PWM e FG diferem do cadastro. Confira a ligação e as RPM reais na UEFI.')
    if hw.board=='indisponível':
        return Alert('Sem leitura da SL','Não foi possível consultar a SL. Confira a refrigeração.',
                     'O Lumen perdeu a leitura local. Confira o giro da fan e a temperatura da CPU.')
    if hw.board!='2 fios':return None
    if not 0<=(time.monotonic() if now is None else now)-hw.updated<MAX_READ:
        return Alert('RPM sem atualização','Leitura expirada. Confira o giro da SL.',
                     'O L-Connect não forneceu uma consulta recente. Verifique a fan da CPU e a temperatura.')
    if hw.devices[:2]!=(1,1):
        return Alert('Confira o dongle','Rádio indisponível. Confira o giro da fan da CPU.',
                     'Com dois fios, a SL depende do dongle. Confira o giro e a conexão do rádio. Não há confirmação de 100%.')
    if hw.services is not True:
        return Alert('Confira o L-Connect','Serviços do L-Connect indisponíveis. Confira a SL.',
                     'Confira o giro da fan e os serviços do L-Connect. Com dois fios, a placa não regula a SL diretamente.')
    rpm=hw.vals.rpm
    if type(rpm) is int and rpm==0:
        return Alert('Retorno de 0 RPM','O receptor informou 0 RPM. Confira a hélice agora.',
                     'O receptor informou 0 RPM. Confira o giro da fan da CPU imediatamente. Se a hélice parou, desligue o PC.',urgent=True)
    if type(rpm) is not int or not 0<rpm<=2250:
        return Alert('RPM sem confirmação','Retorno da SL inválido. Confira a fan da CPU.',
                     'O L-Connect está ativo, mas não confirmou o giro da SL. Verifique a fan da CPU e o dongle.')
    if hw.warning:
        return Alert('Confira o controle','O L-Connect informou uma mudança. Confira a SL.',hw.warning)
    reading=hw.feedback
    if reading is not None:
        if reading.stale:
            return Alert('Leitura antiga da CPU','Dados do L-Connect vencidos ou sem horário válido.',
                         'Os dados gerais do L-Connect estão desatualizados ou sem horário válido. Confira a temperatura da CPU e o giro da SL.')
        if reading.cpu_missing:
            return Alert('CPU sem temperatura','Sem temperatura válida da CPU. Confira o giro.',
                         'O L-Connect não informou uma temperatura válida da CPU. Verifique a leitura da CPU e a rotação da SL. Não há confirmação de 100%.')
        if reading.sync_unknown:
            return Alert('Origem do giro incerta','Sem confirmação do modo de controle da SL.',
                         'Não foi possível ler MB RPM Sync. Confira o giro da fan e o modo de controle no L-Connect.')
        if reading.delayed:
            return Alert('Confira a resposta da SL','O PWM informado continua abaixo do alvo. Confira o giro.',
                         'A SL ainda informa PWM abaixo do solicitado pelo L-Connect. Confira a temperatura da CPU, o giro da fan e o dongle.')
    return None

@dataclass(frozen=True)
class Route:
    mode: int
    title: str
    detail: str
    button: str
    lights: bool=False
    lcd: bool=False
    show_lcd: bool=False
    def report(self):
        return {'saida':self.title, 'comandos_de_motor':False, 'escreve_bios':False,
                'leds_externos_candidatos':('40 individuais' if self.mode else '2 zonas') if self.lights else 'prévia',
                'lcd_usb_candidato':self.lcd, 'lcd_exige_dongle':False, 'nota':self.detail}

def route(hw,now=None):
    """Informa candidatos. Os dois canais revalidam os requisitos antes de escrever."""
    board=hw.board
    m=int(board in ('4+2 pendente','4+2 validado'))
    if board in ('consultando','indisponível') or (hw.updated and
            not 0<=(time.monotonic() if now is None else now)-hw.updated<=4.):
        return Route(m,'Prévia · verificando conexões','Aguardando uma leitura atual dos dispositivos. A rotação fica fora do Lumen.','Aguardando conexões')
    if board=='4+2 pendente':
        return Route(1,'Prévia · instalação 4+2','Na aba Proteção, registre o teste do CPU_FAN na UEFI sem o dongle. O Lumen não controla a rotação.','Aguardando verificação na UEFI')
    if board not in ('2 fios','4+2 validado'):
        return Route(m,'Prévia · ligação diferente','Confira o cabo e a rotação antes de iniciar. O Lumen não assume o motor.','Verifique a instalação')
    if not m:
        if hw.services is not True:
            return Route(0,'Prévia · cabo original','Confira a refrigeração da CPU. Para ativar o Núcleo após formatar, use Configurar a SL em Lumen · Conexões.','Confira o controle da fan')
        if hw.devices[:2]!=(1,1):
            return Route(0,'Prévia · verifique o dongle','Confira a fan da CPU. O L-Connect precisa de um único dongle L-Wireless para regular o giro com o cabo original.','Confira o dongle e o giro')
        if getattr(getattr(hw,'feedback',None),'relay',False):
            return Route(0,'2 zonas · CPU_FAN via dongle','O L-Connect repassa o PWM da placa e recebe as cores de duas zonas. O Núcleo SL oferece 40 endereços.','Iniciar iluminação',True)
        return Route(0,'2 zonas · L-Connect','O L-Connect repete uma cor nos 24 LEDs internos e outra nos 16 externos. A média inclui os pontos pretos dos dois lados.','Iniciar iluminação',True)
    lcd=hw.devices[2]==1 and hw.services is False
    if hw.devices[:2]==(0,0):
        return Route(1,'LCD e prévia · sem dongle','Sem o dongle, as barras não recebem cores. O USB próprio do LCD pode exibir os 40 pontos do Artemis no contorno da imagem.','Ver opções do LCD',lcd=lcd,show_lcd=True)
    if hw.devices[:2]!=(1,1):
        return Route(1,'Prévia · rádio indisponível','Para as barras é necessário um único dongle pareado. O LCD tem USB próprio.','Ver opções do LCD',lcd=lcd,show_lcd=True)
    if hw.services is not False:
        return Route(1,'Prévia · 4+2 registrado','O L-Connect ainda pode estar usando o rádio. Confirme a curva na UEFI e libere o dispositivo antes de usar a saída direta.','Aguardando liberação do rádio')
    return Route(1,'40 LEDs · dongle L-Wireless','Saída experimental só para as cores. O PWM fica com a placa. O LCD é independente e tem USB próprio.','Iniciar iluminação',True,lcd)
