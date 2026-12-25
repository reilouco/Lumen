"""Um aviso por incidente. Só observa a amostra já disponível no Lumen."""
from __future__ import annotations

from dataclasses import dataclass
from .routing import Alert,cooling_alert

# O logon pode acabar antes de inicializarem os serviços do L-Connect.
LOGON_GRACE=20.
CONFIRM=2.
RECOVER=8.


@dataclass(frozen=True)
class Notice:
    alert:Alert | None
    announce:bool=False


class CoolingNotices:
    """Não interpreta uma consulta recente como prova de rádio ou PWM funcionais."""
    def __init__(self,now):
        self.grace=now+LOGON_GRACE
        self.fault=None
        self.clear=None
        self.active=None
        self.zero_sent=False

    def reset(self):
        self.fault=self.clear=None
        self.zero_sent=False
        if self.active is not None:
            self.active=None
            return Notice(None)

    def update(self,hw,now,*,simulation=False,resident=False,service_issue=None):
        # O 4+2 não depende de retorno pelo rádio. Falta de dados dele
        # não significa que houve 0 RPM no conector da placa.
        if simulation or hw.board in ('4+2 pendente','4+2 validado'):
            return self.reset()
        if resident:issue=service_issue
        elif hw.board=='consultando':
            if now<self.grace:return None
            issue=Alert('Sem leitura da SL','A primeira leitura da SL não chegou.',
                        'O Lumen não recebeu dados da SL. Confira a refrigeração da CPU e a ligação da fan.')
        else:
            issue=cooling_alert(hw,now)
        if issue is None:
            self.grace=now
            self.fault=None
            if self.active is None:return None
            # A tela redesenha o mesmo valor várias vezes. Só dados novos
            # e válidos ao longo do intervalo podem rearmar o aviso.
            if self.clear is None:self.clear=hw.updated
            if hw.updated-self.clear>=RECOVER:return self.reset()
            return None
        self.clear=None
        zero=issue.urgent
        if self.fault is None:self.fault=now
        if not zero and self.active is None and (now<self.grace or now-self.fault<CONFIRM):
            return None
        if self.active==issue:return None
        announce=self.active is None or (zero and not self.zero_sent)
        self.active=issue
        self.zero_sent |= zero
        return Notice(issue,announce)

