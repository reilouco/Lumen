"""Conexão e opções deste computador. As prévias nunca procuram outra conta."""
from dataclasses import replace
from .widgets import set_text,SOFT,GREEN,WARM
from . import casa_artemis,idioma

MESSAGES={
    'stored':'O Windows não abriu os dados salvos. Reconfigure a conta neste PC.',
    'pending':'Confirmando o perfil no Artemis…',
    'condition':'A condição do perfil não foi atendida. O Artemis manteve a escolha anterior.',
    'restore':'Confira os perfis ativos no Artemis. A restauração não foi confirmada.',
    'ok':'Perfil confirmado pelo Artemis.',
    'scene':'Cena enviada. A lista acompanha a confirmação do visor.',
    'resume':'Programação retomada.',
    'expired':'O pedido expirou. Escolha de novo.',
    'stale':'A lista mudou. Confira a nova opção.',
    'conflict':'Há perfis concorrentes. Confira as categorias.',
    'busy':'Aguarde a troca de perfil em andamento.',
    'blocked':'O visor está reservado para outra ação.',
    'error':'Troca indisponível. Confira o Artemis e o LCD.',
    'network':'Servidor indisponível. Confira o endereço e a porta.',
    'removed':'Entidades removidas.',
    'remove_failed':'O servidor não confirmou a remoção.',
}
CONNECTIONS={
    'starting':'Iniciando conexão…','connecting':'Conectando…','online':'Conectado ao MQTT',
    'network':'Sem conexão. Nova tentativa automática.',
    'tls':'Confira o certificado TLS e o endereço.',
    'acl':'A conta não pode assinar os tópicos de comando.',
    'access':'Conexão recusada. Confira o usuário e a senha.',
    'library':'Restaure o Lumen para recuperar a biblioteca MQTT.',
    'stopped':'Desconectado','stopping':'Encerrando…'
}
class HomeAssistantPages:
    def page_casa(self,key=None):
        controller=self.s.home
        config=controller.cfg
        left,right=self.columns((10,11))
        broker=self.panel(left,'Servidor MQTT','Conexão direta',14)
        address,port=self.split(broker,(7,3),gap=8)
        server=self.entry(address,'Endereço ou IP',config.host)
        number=self.entry(port,'Porta',str(config.port))
        def secure():
            old='1883' if tls.get() else '8883'
            if number.get()==old:number.set('8883' if tls.get() else '1883')
            update_tls()
        tls=self.check(broker,'Usar TLS e validar o certificado',config.tls,secure)
        safety=self.hint(broker,'',329)
        def update_tls():
            if tls.get():set_text(safety,'Usa os certificados confiáveis do Windows.',SOFT)
            else:set_text(safety,'Sem TLS. Use apenas em uma rede de confiança.',WARM)
        update_tls()
        account=self.entry(broker,'Usuário MQTT',config.username)
        secret=self.entry(broker,'Senha MQTT')
        secret.widget.configure(show='●',exportselection=False)
        self.disposers.append(lambda:secret.set(''))
        if config.password:self.hint(broker,'Deixe em branco para conservar a senha deste servidor.',329)
        device=self.entry(broker,'Nome do PC no Home Assistant',config.label)
        prefix=self.entry(broker,'Prefixo de descoberta',config.prefix)
        self.hint(broker,'A conexão fica protegida pelo Windows e fora das exportações. O Lumen reconecta ao iniciar.',330)
        choices={}
        def save():
            old=controller.cfg
            try:p=int(number.get())
            except ValueError:raise ValueError('A porta deve estar entre 1 e 65535.') from None
            disabled=set(old.excluded)-choices.keys()
            disabled.update(uid for uid,var in choices.items() if not var.get())
            cfg=replace(old,enabled=True,label=device.get().strip(),host=server.get().strip(),
                        port=p,tls=tls.get(),username=account.get().strip(),prefix=prefix.get().strip(),
                        excluded=tuple(sorted(disabled)))
            same=cfg.identity==old.identity
            if old.password and not secret.get() and not same and cfg.username:
                raise ValueError('Para mudar de servidor ou usuário, digite a senha novamente.')
            if old.enabled and (old.prefix!=cfg.prefix or old.host!=cfg.host) and not self.yes(
                 'A conexão anterior ficará indisponível. Para excluir as entidades antigas, remova-as antes de mudar de servidor ou prefixo. Continuar?'):return
            cfg=replace(cfg,password=secret.get() or (old.password if same else '')).check()
            controller.configure(cfg)
            secret.set('')
            self.open('casa')
            self.say('Conexão salva neste PC.')
        def off(erase=False):
            if not controller.cfg.enabled:return
            if erase and not self.yes('Remover as entidades deste Lumen do Home Assistant e desconectar? As cenas e os perfis locais serão preservados.'):return
            controller.configure(replace(controller.cfg,enabled=False),forget=erase)
            secret.set('')
            self.say('Encerrando…')
        self.btn(broker,'Salvar e conectar',save,True,compact=True)
        self.buttons(broker,('Desconectar',off),('Remover do HA',lambda:off(True)),compact=True)
        panel=self.panel(right,'','Home Assistant',14)
        state=self.label(panel,'',19,GREEN,True,wrap=370,bottom=3)
        info=self.hint(panel,'',370)
        self.line(panel,top=1,bottom=6)
        profile=self.choose(panel,'Perfil do Artemis',[])
        def apply_profile():controller.local('profile',profile.get())
        self.btn(panel,'Aplicar perfil',apply_profile,compact=True)
        scene=self.choose(panel,'Cena do LCD',[])
        def apply_scene():controller.local('scene',scene.get())
        self.buttons(panel,('Exibir cena',apply_scene),('Retomar agenda',lambda:controller.local('resume','resume')),compact=True)
        self.hint(panel,'A troca do LCD vale até mudar o perfil ou retomar a programação. Seus vínculos ficam salvos.',365,top=4)
        note=self.hint(panel,'',368,top=0,bottom=0)
        groups=self.panel(right,'Categorias de perfis',pad=14)
        self.hint(groups,'Novos perfis entram automaticamente. As regras de jogos e alertas ficam separadas. Para alterar a lista, salve a conexão.',369)
        available={}
        for p in self.d.watch.state.items:
            if not p.category_id or casa_artemis.reserved(p):continue
            if p.category_id not in available:available[p.category_id]=[p.category,0,p.category_suspended]
            if not p.missing:available[p.category_id][1]+=1
        for uid,(title,n,paused) in available.items():
            caption=idioma.join(idioma.verbatim(title),'   ·   ',str(n))
            if paused:caption=idioma.join(caption,'   /   ','Categoria suspensa no Artemis')
            choices[uid]=self.check(groups,caption,uid not in config.excluded)
        if not available:self.hint(groups,'Abra o Artemis e volte a esta página para escolher as categorias.',368)
        state_cache={}
        def refresh():
            link=controller.link
            code='stopped' if not link else 'stopping' if link._stop.is_set() else link.status
            tone=GREEN if code=='online' else SOFT if code in ('starting','connecting','stopped') else WARM
            set_text(state,CONNECTIONS.get(code,CONNECTIONS['network']),tone)
            view=controller.view
            if controller.cfg.enabled and view:
                np=len(view.profiles.labels) if view.profiles else 0
                status=idioma.join(str(np),'  ', 'perfis', '    ·    ',str(len(view.scenes.labels)), '  ', 'cenas', '    ·    ',view.status)
                set_text(info,status,SOFT)
            else:set_text(info,'Use a conta do servidor MQTT integrado ao Home Assistant.',SOFT)
            for pick,names,value in ((profile,view.profiles if view else None,view.profile if view else ''),
                                     (scene,view.scenes if view else None,view.scene if view else '')):
                if not controller.cfg.enabled:names=None
                prev=state_cache.get(pick)
                if not prev or prev[0] is not names or prev[1]!=value:
                    options=[(k,idioma.verbatim(v)) for k,v in names.labels.items()] if names else []
                    pick.options(options,names.keys.get(value,'') if names else '')
                    if not value:pick.widget.set('')
                    state_cache[pick]=(names,value)
            result=controller.last
            set_text(note,MESSAGES.get(result,''),GREEN if result in ('ok','scene','resume','removed') else WARM)
        self.casa_form=dict(save=save,off=off,server=server,port=number,account=account,secret=secret,label=device,
                       prefix=prefix,tls=tls,profile=profile,scene=scene,choices=choices,refresh=refresh)
        self.every(490,refresh)
