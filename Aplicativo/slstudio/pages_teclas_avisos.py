"""Sinais visuais com prazo fixo e retorno ao perfil que estiver valendo."""
from __future__ import annotations
from .widgets import *
from . import vata_eventos as ev
from .vata_painel import Board
from .vata_mapa import ZERO

class KeyboardAlerts:
    def page_teclas_avisos(self,key):
        cfg=self.kb_copy();settings=cfg['alerts'];alerts=self.kb.alerts
        if key not in ev.EVENTS:key='song'
        active=settings['events'][key];windows=alerts.windows;local=[None]
        p=self.panel(self.body,pad=12)
        top=self.split(p,(4,3,2),gap=8)
        def select():self.open('teclas_avisos',which.get())
        which=self.choose(top[0],'Evento',[(k,v+('   •' if settings['events'][k]['active'] else '')) for k,v in ev.EVENTS.items()],key,select)
        effect=self.choose(top[1],'Animação',list(ev.ANIM.items()),active['animation'])
        color=self.color(top[2],'Cor',active['color'])
        board=Board(self,p)
        def render():
            base=self.kb.latest or ZERO
            n=local[0];now=time.monotonic()
            if n and now>n.end:local[0]=None
            board.paint(n.draw(base,now) if n else base)
        def trial():
            local[0]=ev.Notice(key,time.monotonic(),values());render()
        def physical():
            self.kb_need()
            if self.kb.intent and (self.kb.intent.quiet or self.kb.intent.alert):raise ValueError('Aguarde o fim do repouso ou do alerta térmico.')
            alerts.send(cfg,key,time.monotonic(),preview=values())
            self.say('Animação temporária no teclado.')
        self.buttons(p,('Simular aqui',trial),('Testar no teclado',physical),('Salvar aviso',lambda:save(True),True),compact=True)
        a,b=self.columns()
        q=self.panel(a,'Neste evento','ANIMAÇÃO')
        enabled=self.check(q,'Usar animação neste evento',active['active'])
        zone=self.choose(q,'Teclas afetadas',list(ev.TARGETS),active['zone'])
        duration=self.slider(q,'Duração',active['duration']*100,500,8000,' ms')
        amount=self.slider(q,'Intensidade',active['amount'],1,100)
        self.hint(q,'A animação desaparece sozinha e revela as cores da cena atual. O ponto no menu indica um aviso habilitado.')
        q=self.panel(b,'Regras de exibição','TODOS OS AVISOS')
        main=self.check(q,'Ativar notificações luminosas',settings['enabled'])
        gaming=self.check(q,'Mostrar também em tela cheia',settings['in_game'])
        cooldown=self.slider(q,'Intervalo por evento',settings['cooldown'],0,60,' s')
        self.hint(q,'O Lumen descarta avisos sobrepostos. O alerta térmico e o repouso sem fio têm prioridade.')
        self.line(q)
        self.label(q,'Notificações do Windows',15,TEXT,True)
        state=self.hint(q,'',tone=GREEN)
        def status():
            set_text(state,windows.status,GREEN if windows.consent else FAINT)
        def enable():
            self.kb_need()
            if not self.yes('Solicitar ao Windows acesso às notificações neste PC? O leitor envia somente um sinal de chegada ao Lumen. Não lê nem grava o conteúdo dos avisos.'):return
            if key=='windows':enabled.set(True)
            settings['events']['windows']['active']=True
            main.set(True);save(False);windows.open(True);status()
        def disable():
            windows.off();settings['events']['windows']['active']=False
            if key=='windows':enabled.set(False)
            save(False);status()
        self.buttons(q,('Autorizar neste PC',enable),('Desligar',disable),compact=True)
        self.hint(q,'Opcional. Depende da permissão do Windows. Os eventos internos continuam disponíveis mesmo sem o leitor.')
        def values():
            return dict(active=enabled.get(),animation=effect.get(),color=color.get(),zone=zone.get(),
                        amount=amount.get(),duration=round(duration.get()/100))
        def save(refresh):
            settings.update(enabled=main.get(),in_game=gaming.get(),cooldown=cooldown.get())
            settings['events'][key]=values()
            self.kb_save(cfg)
            if refresh:
                self.open('teclas_avisos',key)
                if key=='windows' and settings['events'][key]['active'] and not windows.consent:self.say('Use “Autorizar neste PC” para receber avisos do Windows.',WARM)
                else:self.say('Aviso salvo.')
        self.every(80,render);self.every(550,status)
