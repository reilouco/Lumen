"""Reutiliza a sessão transacional do SL LCD Sync 2, sem carregar a interface."""
from __future__ import annotations
from .locking import exclusive,singleton
from pathlib import Path
import math, runpy, struct
from .rgbcodec import Scene,WIDTH
from slguard.local import REGISTER, get_binding
from slguard.protocol import Binding, require
from slguard.windows import present_devices, service_state
import types

from .color import zones, verify, spread, distance
old=types.SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().parents[1]/'SL LCD Sync 2.pyw'),run_name='sl_studio_sync'))



MOTOR_LOCK='SL-LCD-Controle-JMR-1'
SERVICES=('LConnectService','LConnectServiceWatcher')
LIGHT_FIELDS=frozenset(('MacStr','FanCount','LedNum','SLV3Mode','Scope','TLV2Mode','SLINFWMode',
                       'H2Mode','CLMode','SLV4Mode','Speed','Direction','Brightness','Color','MergeMode'))
# Speed indica a velocidade da animação. O destino é sempre FanLightingSetting.
def verify_command(body,mac):
    require(type(body)==dict and body.keys()==LIGHT_FIELDS and body['MacStr']==mac and
            all(type(body[k]) is int and 0<=body[k]<=255 for k in LIGHT_FIELDS-{'MacStr','Color'}) and
            body['FanCount']==1 and body['LedNum']==40 and body['Scope'] in (0,1,2) and
            body['SLV3Mode'] in range(1,26) and type(body['Color']) is list and 1<=len(body['Color'])<=4,
            'O comando não é uma cena individual da SL de 40 LEDs.')
    for c in body['Color']:
        require(type(c)==dict and {'R','G','B','A'}<=c.keys() and
                c.keys()<={'R','G','B','A','ColorContext','ScA','ScR','ScG','ScB'} and
                c.get('ColorContext') is None and
                all(type(c[k]) is int and 0<=c[k]<=255 for k in ('R','G','B','A')) and
                all(type(c[k]) in (float,int) and math.isfinite(c[k]) and 0<=c[k]<=1.001
                    for k in c if k.startswith('Sc')), 'Cor da cena incompatível.')

def check_services():
    require(not REGISTER.exists(),'A instalação 4+2 foi registrada. A saída do cabo antigo está bloqueada.')
    require(all(service_state(n)=='ativo' for n in SERVICES),
            'O modo de duas zonas requer os dois serviços do L-Connect ativos.')

class PeriodicFan(old.Fan):
    """Só as leituras sem parâmetros usam a sessão persistente do worker."""
    reads=None
    def request(self,params,data=None):
        if self.reads is not None and type(data) is dict and not data:
            return self.reads.fan(params,self.key)
        return super().request(params,data)

class LightingOnlyFan(PeriodicFan):
    """Leituras do perfil e uma única operação de escrita, inclusive ao restaurar."""
    LIGHT_ACK_STEPS=(.075,.115,.15,.17,.19,.20,.25)
    @staticmethod
    def validate_group(row):
        require(Binding.from_lc(row)==get_binding(),'O par receptor e dongle mudou. Confira a SL.')
        require(all(row.get(k) is False for k in ('IsPWMLineOn','IsFGOn','IsSyncLineOn','IsSyncMbLight')),
                'A ligação ou a sincronização mudou. Confira o cabo e a placa.')
        require(type(row['Speeds'][0])==int and 0<row['Speeds'][0]<=2250,
                'Confira o giro da fan da CPU antes de iniciar a iluminação.')

    def validate_route(self):
        check_services()
        device=present_devices()
        require(device['tx']==device['rx']==1,'Confira o dongle do L-Connect e o giro da fan da CPU.')
        row=self.status()
        self.validate_group(row)
        mb=self.request({'action':'GetMotherboardRPMSync'}, {})
        from .feedback import relay_pwm
        require(mb is False or (mb is True and relay_pwm(row) is not None),
                'A origem do giro está incerta. Confira o CPU_FAN e o MB RPM Sync.')
        self.check_lighting()
        return row

    def request(self,params,data=None):
        require(type(params) is dict, 'Chamada incompatível.')
        if params.get('action')=='Device':
            require(params.keys()=={'action','type','devicePath'} and params['devicePath']==self.key,
                    'Destino de iluminação inesperado.')
            if params['type']=='FanLightingSetting':
                verify_command(data,self.mac)
                self.validate_route()
                require(not old.LEGACY.exists() and not REGISTER.exists(),'A conexão da luz mudou.')
            else:
                require(params['type']=='FanGroupStatus' and data=={},'Apenas leitura da SL ou configuração da luz.')
        else:
            require(params.keys()=={'action'} and params['action'] in
                    ('SyncControllerList','SystemResource','GetMotherboardRPMSync','GetThermalAlertSettings')
                    and (data is None or data=={}),'Apenas consultas do L-Connect são aceitas.')
        return super().request(params,data)

def commands(base, pair):
    if len(pair)!=2:raise ValueError('São necessárias duas zonas.')
    return [old.intended(base,scope,3,[color],7,False) for scope,color in zip((1,0),pair)]

def levels(base):
    levels=tuple(next((a for a in base if a['Scope']==scope),base[-1])['Brightness'] for scope in (1,0))
    if any(type(x)!=int or not 0<=x<=255 for x in levels):raise ValueError('Brilho incompatível.')
    return levels

def predicted(pair,brightness):
    """Mesma limitação de branco e escala do serviço. A confirmação continua vindo do rádio."""
    # O modo fixo da SL v1.5.0.146 usa (canal * brilho) >> 8.
    # A paleta R255 no nível 64 produz R63 no arquivo do L-Connect.
    return spread(tuple(tuple((v*b)>>8 for v in old.clamp(color)) for color,b in zip(pair,brightness,strict=True)))

def active_points(pixels):
    """IDs do mapa iluminados neste quadro. Não infere a seleção do editor."""
    return [i for i,c in enumerate(pixels,1) if any(c)]

def distribution(pixels,pair,brightness,view,shown):
    """Texto curto para o painel visível. Não consulta o serviço nem o rádio."""
    if view==2:
        return f'Última confirmação    ·    {sum(map(any,shown))}/40 pontos com cor'
    if not pixels or pair is None:return None
    n=sum(map(any,pixels))
    if not 0<n<40:return None
    m=sum(map(any,shown if view==1 else predicted(pair,brightness or (64,64))))
    return f'Origem  {n}/40    ·    2 zonas  {m}/40 previstos'+(' a 25%' if not brightness else '')

def static_pixels(ef):
    # Um único quadro RGB em vez de uma matriz de tuplas para a animação inteira.
    scene,raw=Scene.read_pixels(ef)
    first=raw[:WIDTH]
    if raw!=first*scene.count:raise RuntimeError('A SL ainda está reproduzindo outra animação.')
    return tuple(struct.iter_unpack('BBB',first))

def actual(ef):
    pixels=verify(static_pixels(ef))
    if spread(zones(pixels))!=pixels:raise RuntimeError('O receptor aplicou uma distribuição de cores diferente.')
    return pixels

def compare_effect(ef,cmds):
    colors=actual(ef)
    expected=tuple(tuple(round(v*c['Brightness']/255) for v in old.rgb(c['Color'][0])) for c in cmds)
    if distance(zones(colors),expected)>2:raise RuntimeError('O brilho recebido não confere com os parâmetros das duas zonas.')
    return colors
