from provar import *
def verify(root,radio_state=None):
    # Nenhum acesso ao teclado real. Troca de transportes com as mesmas
    # notificações e o mesmo controlador usados pela janela instalada.
    if radio_state is None:
        page=bytearray(state.settings)
        page[24]=6
        radio_state=replace(state,settings=bytes(page),**{layer:getattr(state,layer)[:504] for layer in m.LAYERS})
    assert radio_state.settings[24]==6
    transport=NS(path='radio',idle=0.)
    with Lab() as b,patch.object(vata,'find',side_effect=lambda:transport.path),patch.object(vata,'idle'):
        actual=prepare(b)
        s=NS(**vars(actual))
        s.enabled=True;s.full=0;s.level=100;s.notice=None
        s.music=NS(latest=None,request=Mock());s.events=NS(locked=False,dark=False,hwnd=None,
            keyboard_idle=lambda on,now:transport.idle if on else None)
        s.agenda=NS(state=NS(leds=False));s.c=NS(root=root,studio=deepcopy(actual.c.studio))
        s.direct=NS(exe='')
        cfg=s.c.studio['keyboard']
        cfg['bindings'][b.q.id]='Artemis';cfg['apps']={'jogo.exe':'Onda violeta'}
        cfg['alerts']['events']['plug']['active']=False
        cfg['alerts']['events']['song']['active']=True
        sc.validate(cfg)
        logs=[];times=[];done=[];saved=[]
        class Key:
            def __init__(self):
                self.path=transport.path;self.wireless=self.path=='radio'
                self.snapshot=radio_state if self.wireless else state
                self.live=False
            def check_link(self):assert self.wireless
            def refresh(self):self.snapshot=replace(self.snapshot)
            def display(self,frame):
                assert type(frame) is bytes and len(frame)==312
                logs.append(frame);times.append(time.monotonic());self.live=True
            def release(self):self.live=False
            def apply_profile(self,frame,folder,ready):
                assert ready() and folder==root and self.wireless
                saved.append(frame)
                self.snapshot=replace(self.snapshot,colors=km.expand(frame,True,self.snapshot.colors))
                self.live=False
                return True
            def close(self,r=True):done.append(r)
        class FakeBridge:
            valid=True
            def poll(self,now,pid):return bytes([11,23,54])*104
            def close(self):pass
        k=s.keyboard=vata.Controller(s,Key,FakeBridge)
        k.configure()
        def step(n=.75,pred=lambda:True):
            end=time.monotonic()+n
            while time.monotonic()<end:
                k.tick(time.monotonic())
                if pred():break
                k.wake.wait(.008)
                time.sleep(.005)
            assert pred(),(k.status,k.title,k.why,k.rate_note,k.alerts.seen,k.outcome)
        def verify_party():
            # A participação individual precisa valer mesmo com Jogo fixado.
            # A prévia de Natal nunca deve substituir a última gravação.
            cfg['pin']='Jogo'
            step(pred=lambda:k.title=='Jogo' and k.latest==state.grid and (not k.wireless or k.snapshot.grid==state.grid))
            before=list(saved)
            native=k.snapshot.grid
            start=time.monotonic()
            s.mix.festival=(festas.XMAS,festas.default(festas.XMAS),start,100,False,start+3)
            cfg['overrides']['party/f_natal']=True
            mark=len(logs)
            step(pred=lambda:k.title=='Natal' and k.intent.shared and len(set(logs[mark:]))>=5)
            assert k.intent.shared.kind=='party' and not k.intent.store
            assert not any(x in (white,state.grid) for x in logs[mark+1:])
            assert saved==before and k.snapshot.grid==native
            s.direct.exe='JOGO.EXE'
            step(pred=lambda:k.title=='Onda violeta' and not k.intent.shared and k.why=='Aplicativo')
            assert not k.intent.notice and not k.intent.store and saved==before
            s.direct.exe=''
            step(pred=lambda:k.title=='Natal' and k.intent.shared and k.intent.shared.kind=='party')
            s.mix.festival=None
            step(pred=lambda:k.title=='Jogo' and k.latest==state.grid)
            assert not k.intent.shared and cfg['pin']=='Jogo'
            assert saved==before and k.snapshot.grid==native
            cfg['pin']=''
            cfg['overrides'].pop('party/f_natal')
            step(pred=lambda:k.title=='Branco suave' and k.latest==white)
            assert saved==(before+[white] if k.wireless else before)
            print('Participação individual e retorno do Jogo sem gravar a festa ·',transport.path)
        try:
            s.life.current=replace(s.life.current,full=True,action=None)
            s.life.player.item=replace(s.life.player.item,state=0)
            from slstudio.ambient import DISPLAY_PROFILE
            s.d.watch.state=replace(s.d.watch.state,items=(replace(b.p,id=DISPLAY_PROFILE,active=True),replace(b.q,active=False)))
            white=bytes([38])*312
            step(pred=lambda:k.latest==white and k.art_ready and bool(logs) and logs[-1]==white)
            assert not s.music.request.called and k.title=='Branco suave'
            # O quadro ao vivo precisa ser renovado mesmo quando não muda.
            n=len(times)
            step(n=1.5,pred=lambda:len(times)>=n+4)
            gaps=[b-a for a,b in zip(times[n-1:],times[n:])]
            assert max(gaps)<.42 and all(x==white for x in logs[n:])
            print('Branco em 2,4 GHz · intervalos simulados (ms)',[round(t*1000) for t in gaps])
            with patch.object(vata,'PROFILE_STABLE',.12),patch.object(vata,'PROFILE_INTERVAL',.16):
                k.set_profiles(True)
                step(pred=lambda:k.snapshot.grid==white and k.status=='2,4 GHz · mapa gravado')
                n=len(logs)
                t=time.monotonic()
                step(n=1.6,pred=lambda:time.monotonic()>t+1.1)
                assert len(logs)==n and saved==[white]
                s.full=23;step(pred=lambda:k.title=='Jogo' and k.status=='Aguardando a troca de perfil')
                s.full=0;step(pred=lambda:k.title=='Branco suave' and k.status=='2,4 GHz · mapa gravado')
                assert saved==[white]
                s.full=23;step(pred=lambda:k.snapshot.grid==state.grid and k.title=='Jogo')
                s.full=0;step(pred=lambda:k.snapshot.grid==white and k.title=='Branco suave')
                assert saved==[white,state.grid,white] and len(logs)==n
                transport.idle=181.
                step(pred=lambda:k.sleeping)
                transport.idle=0.
                step(pred=lambda:not k.sleeping and k.latest==white)
                assert len(logs)==n and len(saved)==3
                k.show(cfg['scenes']['Jogo'])
                step(pred=lambda:k.title=='Prévia' and k.latest==state.grid)
                k.cancel();step(pred=lambda:k.latest==white)
                assert saved==[white,state.grid,white]
                # Com a função ativada, uma camada preta, uma imagem estática
                # recebida do Artemis ou um alerta não viram o mapa nativo.
                for chosen in ('Artemis','Spotify','Onda violeta','Aurora','Memória do teclado'):
                    cfg['pin']=chosen
                    step(pred=lambda:k.title==chosen and not k.intent.store)
                    if chosen=='Artemis':
                        step(pred=lambda:k.latest==bytes([11,23,54])*104 and k.art_ready)
                    if chosen=='Spotify':step(pred=lambda:s.music.request.called)
                    trigger=time.monotonic()
                    step(pred=lambda:time.monotonic()-trigger>.20)
                    assert saved==[white,state.grid,white] and k.snapshot.grid==white
                cfg['pin']=''
                step(pred=lambda:k.latest==white and k.intent.store)
                s.events.locked=True
                step(pred=lambda:k.intent.quiet and k.latest==km.ZERO and not k.intent.store)
                s.events.locked=False
                s.a.src.thermal=NS(color=lambda t:(200,0,0))
                step(pred=lambda:k.title=='Alerta térmico' and not k.intent.store and k.latest==bytes((200,0,0))*104)
                s.a.src.thermal=None
                step(pred=lambda:k.latest==white and k.intent.store)
                assert saved==[white,state.grid,white] and k.snapshot.grid==white
                verify_party()
                print('Com a gravação ativa, Artemis, música, efeitos, bloqueio, alertas e prévias não mudam a memória.')
                print('Perfis na memória · repouso, retomada, prévia e troca rápida sem gravações extras.')
                k.set_profiles(False)
            before=k.snapshot;k.submit()
            step(pred=lambda:not k.busy and k.outcome is not None and k.snapshot is not before)
            assert k.outcome[0] and s.music.latest is None
            s.music.latest=(time.monotonic(),.53,tuple(.05+.85*math.sin(1.45*i)**2 for i in range(32)))
            s.life.player.item=replace(s.life.player.item,state=2,cover=object(),since=1.)
            step(pred=lambda:k.latest is not None and k.latest!=white and k.title=='Spotify' and any(k.latest))
            assert s.music.request.called
            s.life.player.item=replace(s.life.player.item,since=2.)
            step(pred=lambda:bool(k.intent.notice and k.intent.notice.name=='song'))
            k.alerts.notice=None;s.full=1111
            step(pred=lambda:k.latest==state.grid and k.title=='Jogo')
            s.d.watch.state=replace(s.d.watch.state,items=(replace(b.q,active=True),))
            step(pred=lambda:k.title=='Artemis' and k.latest==k.art and k.art_ready)
            s.direct.exe='Jogo.exe'
            n=k.changes
            step(pred=lambda:k.title=='Onda violeta' and k.changes>=n+5)
            cfg['pin']='Aurora'
            step(pred=lambda:k.title=='Onda violeta' and k.why=='Aplicativo')
            s.direct.exe=''
            step(pred=lambda:k.title=='Aurora')
            k.show(cfg['scenes']['Jogo'])
            step(pred=lambda:k.title=='Prévia' and k.latest==state.grid)
            k.cancel()
            transport.idle=179.9
            step(pred=lambda:k.title=='Aurora' and not k.sleeping)
            transport.idle=180.
            step(pred=lambda:k.sleeping and k.title=='Repouso')
            assert k.latest==km.ZERO
            silent=k.count
            step(n=.65,pred=lambda:time.monotonic()-times[-1]>.40)
            assert k.count==silent
            transport.idle=0.
            step(pred=lambda:not k.sleeping and k.title=='Aurora' and k.count>silent)
            s.agenda.state.leds=True
            step(pred=lambda:k.title=='Repouso' and k.latest==km.ZERO)
            s.a.src.thermal=NS(color=lambda t:(200,0,0))
            step(pred=lambda:k.title=='Alerta térmico' and k.latest==bytes((200,0,0))*104)
            s.a.src.thermal=None
            s.agenda.state.leds=False;k.cancel()
            cfg['pin']='';s.full=0;s.direct.exe='';s.d.watch.state=replace(s.d.watch.state,items=(replace(b.p,active=True),))
            s.life.player.item=replace(s.life.player.item,state=1)
            step(pred=lambda:k.latest==white and k.title=='Branco suave')
            s.events.locked=True
            step(pred=lambda:k.title=='Repouso' and k.latest==km.ZERO)
            s.events.locked=False
            s.mix.active=lumen_music.Plan(flags=16,effect=2)
            s.mix.from_book=presets.magma()
            cfg['overrides']['models/Magma']=True
            step(pred=lambda:k.title=='Magma' and k.latest!=km.ZERO)
            cfg['overrides']['models/Magma']=False
            step(pred=lambda:k.latest==white)
            s.mix.festival=(festas.XMAS,festas.default(festas.XMAS),time.monotonic()-3,80,False,time.monotonic()+4)
            cfg['scope']['party']=True
            step(pred=lambda:k.intent.shared is not None and k.intent.shared.group=='party' and k.latest!=white)
            cfg['scope']['party']=False
            step(pred=lambda:k.latest==white)
            k.reconnect()
            step(pred=lambda:done and k.attached and k.latest==white)
            transport.idle=181.
            step(pred=lambda:k.sleeping)
            transport.path='usb';s.device_notice=time.monotonic()
            step(pred=lambda:k.attached and not k.wireless and k.latest==white)
            verify_party()
            s.events.locked=True;s.events.dark=True;s.agenda.state.leds=True
            step()
            assert k.title=='Branco suave' and not k.intent.quiet and not k.intent.sleep
            s.events.locked=False;s.events.dark=False;s.agenda.state.leds=False
            transport.path='radio';transport.idle=0.;s.device_notice=time.monotonic()
            step(pred=lambda:k.attached and k.wireless and k.latest==white)
            assert done==[True,False,False]
            cfg['enabled']=False;k.configure()
            step(pred=lambda:not k.attached and len(done)==4)
            print('Fluxo completo · branco, Spotify, capa, notificação, jogo, Artemis, aplicativo, prévia, repouso, alerta, Magma, Natal, reconexão, rádio em repouso → cabo ativo → rádio.',len(logs),'quadros simulados.')
        finally:
            k.close()
        assert not k.task.is_alive() and not k.alerts.windows.consent
if __name__=='__main__':
    with TemporaryDirectory() as td:verify(Path(td))
