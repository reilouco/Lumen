"""Painel local. Não abre dispositivos, arquivos de log do sistema nem inicia leituras."""
from __future__ import annotations

from . import ui_local as tk
from .app import BG, CARD, ENTRY, PANE, EDGE, TEXT, GREEN, VIOLET, WARM, SOFT, FAINT, set_text
from .history import SPAN,SOURCES,percent,local_time


def temp(t):
    return '—' if t is None else f'{t:.1f} °C'.replace('.',',')

def speed(v):
    return '—' if v is None else f'{v:,}'.replace(',','.')+' RPM'

def peak(rows,key):
    return max((getattr(row,key) for row in rows if getattr(row,key) is not None),default=None)

class HistoryPanel:
    def __init__(self,a):
        self.app=a
        self.store=a.observe.history
        self.open=False
        self.prior=False
        self.pointer=None
        self.last=None
        self.rows=()
        self.frame=f=tk.Frame(a.pages[3],bg=CARD,bd=0)
        a.txt(f,'Últimas leituras',23,6,286,35,18,TEXT,True)
        a.btn(f,'‹  Voltar à proteção',self.hide,385,8,160,31)
        self.tabs=[a.btn(f,t,lambda n=i:self.choose(n),23+264*i,49,258,32)
                   for i,t in enumerate(('Sessão atual','Última interrupção'))]
        self.bar=a.txt(f,'',24,88,521,22,13,SOFT)
        self.metric=[]
        for i,(name,col) in enumerate((('Temperatura da CPU',GREEN),('Rotação da SL',VIOLET),('Retorno PWM',TEXT))):
            box=a.box(f,23+i*176,117,170,88,PANE)
            a.txt(box,name,12,6,148,19,13,SOFT)
            val=a.txt(box,'—',12,25,148,32,22,col,True)
            extra=a.txt(box,'',12,58,150,22,13,SOFT)
            self.metric.append((val,extra))
        self.graph=cv=a.place(tk.Canvas(f,bg=PANE,bd=0,highlightthickness=0),23,214,522,141)
        cv.bind('<Motion>',self.hover)
        cv.bind('<Leave>',self.leave)
        self.hint=a.txt(f,'',23,360,522,62,13,SOFT,False,'w',True)
        a.line(f,23,427,522)
        self.note=a.txt(f,'',23,432,313,54,13,SOFT,False,'w',True)
        self.toggle=a.btn(f,'',self.change,344,442,201,35)
    def show(self):
        self.app.place(self.frame,0,0,568,497)
        self.frame.lift()
        self.open=True
        self.choose(0)
    def hide(self):
        self.open=False
        self.frame.place_forget()
    def choose(self,i):
        self.prior=bool(i)
        self.pointer=None
        self.last=None
        self.render()
    def change(self):
        enabled=self.store.enabled
        if enabled and not self.app.ask('Apagar as duas sessões do histórico e parar de guardar leituras? '
                                            'As leituras ao vivo e o controle de rotação continuam como estão.'):return
        if not enabled and self.store.error and not self.app.ask(
                'Substituir o histórico local ilegível e reativar as leituras recentes?'):return
        self.store.enable(not enabled)
        self.choose(0)
    def render(self):
        # Sem temporizador adicional. Desenha uma vez por leitura, só se estiver aberto.
        store=self.store
        key=(store.revision,store.error,self.prior)
        if key==self.last:return
        self.last=key
        enabled,current,previous,error=store.snapshot()
        self.rows=previous if self.prior else current
        for i,b in enumerate(self.tabs):
            active=bool(i)==self.prior
            b.configure(bg=GREEN if active else ENTRY,fg=BG if active else TEXT)
        set_text(self.toggle,'Desligar e apagar' if enabled else 'Ativar histórico local')
        note=('Só neste PC  ·  até 2 min por sessão\nO Lumen reutiliza as leituras em memória.'
              if enabled else 'Histórico desligado. O Lumen não grava novas leituras.')
        set_text(self.note,note)
        if error:message=error
        elif not enabled:message='A leitura ao vivo continua disponível na barra inferior.'
        elif self.prior and not previous:
            message='Não há uma sessão interrompida salva. Um encerramento normal descarta os dados da sessão atual.'
        elif self.prior:
            message=('A sessão terminou sem registro de saída. Os últimos segundos podem faltar. '
                     'Não há medição do giro durante um travamento.')
        elif self.rows and self.rows[-1].source in (6,7,9,10,12) and self.rows[-1].temp is not None:
            message=('O Núcleo lê a CPU mesmo durante a reconexão. '
                     'O giro fica em branco até o receptor voltar a confirmar os dados.')
        elif self.rows and self.rows[-1].source>=5:
            message=('Dados já recebidos do Núcleo. Passe o mouse para ver o estado de cada instante. '
                     'Os traços indicam leituras ausentes.')
        elif self.rows and self.rows[-1].source in (3,4):
            message=('No 4+2, o receptor informa o giro quando o rádio está ativo. A tela não mede o PWM do CPU_FAN. '
                     'Confira a curva na UEFI.')
        else:
            message=('Passe o mouse sobre as linhas para ver uma amostra. Os traços indicam dados ausentes. '
                     'O retorno PWM vem do serviço e não comprova o giro durante uma falha.')
        set_text(self.hint,message,WARM if error or (self.prior and previous) else SOFT)
        self.draw(enabled)
    def draw(self,enabled):
        cv=self.graph
        cv.delete('all')
        q=self.app.q
        self.index=None
        if not self.rows:
            for val,extra in self.metric:set_text(val,'—');set_text(extra,'')
            set_text(self.bar,'Histórico local' if enabled else 'Nenhuma leitura salva.')
            msg=('Histórico desligado' if not enabled else
                 'Sem interrupção registrada' if self.prior else 'Aguardando a primeira leitura…')
            cv.create_text(q(261),q(70),text=msg,font=self.app.font(15,True),fill=SOFT)
            return
        end=self.rows[-1].at
        begin=end-SPAN*1000
        self.x=[q(63+444*(p.at-begin)/(SPAN*1000)) for p in self.rows]
        self.peaks=(temp(peak(self.rows,'temp')),speed(peak(self.rows,'rpm')))
        for x,label in ((63,'−2 min'),(285,'−1 min'),(507,local_time(self.rows[-1]))):
            cv.create_line(q(x),q(12),q(x),q(113),fill=EDGE)
            cv.create_text(q(x),q(126),text=label,font=self.app.font(12),
                           anchor='e' if x==507 else 'center',fill=SOFT)
        for key,label,top,baseline,floor,step,col in (('temp','°C',12,57,15,5,GREEN),
                                                       ('rpm','RPM',68,112,400,100,VIOLET)):
            values=[getattr(p,key) for p in self.rows if getattr(p,key) is not None]
            lo=max(0,(min(values,default=step)//step-1)*step)
            hi=max(lo+floor,(max(values,default=floor)//step+1)*step)
            cv.create_text(q(13),q((top+baseline)/2),text=label,anchor='w',font=self.app.font(12,True),fill=col)
            if values:
                for y,value in ((top,hi),(baseline,lo)):
                    cv.create_text(q(52),q(y),text=str(int(value)),anchor='e',font=self.app.font(11),fill=SOFT)
            cv.create_line(q(63),q(baseline),q(507),q(baseline),fill=EDGE)
            cv.create_line(q(63),q((baseline+top)/2),q(507),q((baseline+top)/2),fill=EDGE,dash=(3,5))
            last=None
            for i,p in enumerate(self.rows):
                v=getattr(p,key)
                if v is None:
                    last=None
                    continue
                x=self.x[i]
                y=q(baseline-(baseline-top)*(v-lo)/(hi-lo))
                if last and p.at-last[0].at<=5000 and p.source==last[0].source:
                    cv.create_line(last[1],last[2],x,y,width=max(1,q(2)),fill=col)
                else:
                    radius=max(1,q(2))
                    cv.create_oval(x-radius,y-radius,x+radius,y+radius,fill=col,outline='')
                last=(p,x,y)
        self.select_position()
    def hover(self,event):
        self.pointer=event.x
        self.select_position()
    def leave(self,_):
        self.pointer=None
        self.inspect(-1)
    def select_position(self):
        if not self.rows:return
        x=self.pointer
        if x is None:return self.inspect(-1)
        nearest=min(range(len(self.rows)),key=lambda i:abs(self.x[i]-x))
        if abs(self.x[nearest]-x)<=self.app.q(444*2.5/SPAN):return self.inspect(nearest)
        # O ponto mais próximo pode ter dezenas de segundos de diferença.
        # Não prolongue a última amostra para dentro de um intervalo sem dados.
        if self.index=='gap':return
        self.index='gap'
        self.graph.delete('cursor')
        set_text(self.bar,'Sem leitura neste trecho',FAINT)
        for (val,extra),hint in zip(self.metric,('Pico   '+self.peaks[0],'Pico   '+self.peaks[1],'Alvo   —')):
            set_text(val,'—')
            set_text(extra,hint)
    def inspect(self,i):
        if not self.rows or self.index==i:return
        self.index=i
        p=self.rows[i]
        label=f'{local_time(p,True)}    ·    {SOURCES[p.source]}'
        if p.gap:label+='    ·    dados parciais' if p.source else '    ·    sem leitura'
        set_text(self.bar,label,WARM if p.gap else SOFT)
        vals=(temp(p.temp),speed(p.rpm),percent(p.echo))
        extras=('Pico   '+self.peaks[0],'Pico   '+self.peaks[1],'Alvo   '+percent(p.target))
        for (val,extra),number,hint in zip(self.metric,vals,extras):
            set_text(val,number)
            set_text(extra,hint)
        self.graph.delete('cursor')
        x=self.x[i]
        self.graph.create_line(x,self.app.q(10),x,self.app.q(114),fill=FAINT,tags='cursor')
