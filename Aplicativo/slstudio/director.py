"""Resolução de cenas e relógio das listas. Sem widgets, portas ou captura de tela."""
from __future__ import annotations
from dataclasses import dataclass,replace
import random,time,hashlib,json
from . import options as op,program
from . import arquivo as ar,idioma,rituais

@dataclass(frozen=True)
class Decision:
    tag:str
    owner:object
    choice:object
    playlist:str=''
    reason:str=''
    look_tag:str=''
    event:object=None
    only_lcd:bool=False
    @property
    def key(self):
        return self.tag,self.owner.id if self.owner else '',self.choice,self.playlist,self.look_tag,self.event,self.only_lcd

def _media(rule):
    return rule and (rule['playlist'] or rule['scene'])

REST='@repouso'
def special(c):
    """Identidades locais, sem inventar perfis do Artemis."""
    return {REST:'Repouso programado',**{'@'+r['id']:r['name'] for r in c.studio['life']['rules']}}

def lcd_name(c,tag,inherit=False):
    """Conteúdo próprio ou herdado do perfil, sem ativar o perfil nem avançar listas."""
    if tag.startswith('@'):
        if tag==REST:
            g=c.studio['general']
            key=g['quiet_scene']
            if key=='lumi' and g['quiet_nap']:return idioma.join(idioma.verbatim(c.studio['life']['nickname']),' dormindo')
        else:key=next((r['scene'] for r in c.studio['life']['rules'] if '@'+r['id']==tag),'')
        return c.cards[key].caption if key else 'Manter cena'
    pid,sep,_=tag.partition('|')
    rules=c.studio['rules']
    if not inherit and _media(rules.get(tag)):rule=rules[tag]
    elif sep and _media(rules.get(pid)):rule=rules[pid]
    elif pid in c.links:return c.cards[c.links[pid].card].caption
    elif pid!='base' and _media(rules.get('base')):rule=rules['base']
    else:return 'Sequência geral' if c.cycling else c.cards[c.base.card].caption
    return idioma.join('Lista · ',idioma.verbatim(rule['playlist'])) if rule['playlist'] else c.cards[rule['scene']].caption

def lcd_edit(c,tag,card,*,nap=None):
    """Alterar só a origem da cena. Os vínculos anteriores continuam disponíveis em Herdar."""
    if not isinstance(tag,str) or tag.startswith('@'):
        return lcd_many(c,(tag,) if isinstance(tag,str) else tag,card,nap=nap)
    op.scope(tag)
    op.demand(c.cards.get(card.id)==card,'A cena foi alterada. Selecione novamente.')
    if card.kind!='sensor':card.checked(c.root)
    if tag=='base':
        # A Galeria e os controles clássicos compartilham um único padrão.
        values=dict(base=replace(c.base,card=card.id),cycling=False)
        old=c.studio['rules'].get(tag)
        if _media(old):
            values['studio']=op.tweak(c.studio,'rules',tag,dict(old,scene='',playlist=''))
        return values
    return _set_scenes(c,(tag,),card)

def lcd_many(c,tags,card,*,nap=None):
    """Salvar uma seleção inteira numa única versão da biblioteca."""
    tags=tuple(dict.fromkeys(tags))
    op.demand(tags,'Marque pelo menos um destino.')
    local=special(c)
    profiles=[]
    for tag in tags:
        if tag.startswith('@'):
            op.demand(tag in local,'Essa situação mudou. Confira os destinos.')
            continue
        op.scope(tag)
        op.demand(tag!='base' and '|' not in tag,'Escolha só perfis do Artemis.')
        profiles.append(tag)
    op.demand(c.cards.get(card.id)==card,'A cena foi alterada. Selecione novamente.')
    if card.kind!='sensor':card.checked(c.root)
    updates=_set_scenes(c,profiles,card)
    studio=updates['studio']
    if REST in tags:
        general=studio['general']=dict(studio['general'],quiet_scene=card.id)
        if card.id=='lumi' and nap is not None:general['quiet_nap']=nap
    if any(t.startswith('@') and t!=REST for t in tags):
        events=studio['life']
        rules=[dict(r,scene=card.id) if '@'+r['id'] in tags else r for r in events['rules']]
        studio['life']=dict(events,rules=rules)
    return updates

def _set_scenes(c,tags,card):
    table=dict(c.studio['rules'])
    for tag in tags:
        before=op.pick(c.studio,'rules',tag,op.RULE)
        table[tag]=dict(before,scene=card.id,playlist='')
    return dict(studio=dict(c.studio,rules=table))

def media_rule(c,tag):
    if tag.startswith('@'):return {}
    rules=c.studio['rules']
    pid=tag.partition('|')[0]
    for key in dict.fromkeys((tag,pid)):
        if _media(rules.get(key)):return rules[key]
    return {} if pid in c.links else rules.get('base',{})

def gallery_edit(c,tags,card,*,nap=None,only=None,music=None,playlist=None):
    '''Atualiza os destinos de uma vez. Uma lista nunca substitui um evento.'''
    keys=(tags,) if isinstance(tags,str) else tuple(tags)
    if playlist is not None:
        op.demand(keys and all(not k.startswith('@') for k in keys),'Sequências só podem ser usadas no padrão ou nos perfis.')
        spec=c.studio['lists'].get(playlist)
        op.demand(spec and spec['items'],'A sequência mudou. Escolha novamente.')
        for name,_ in spec['items']:
            item=c.cards[name]
            if item.kind!='sensor':item.checked(c.root)
        for k in keys:op.scope(k)
        rules=dict(c.studio['rules'])
        for k in keys:rules[k]=dict(op.pick(c.studio,'rules',k,op.RULE),scene='',playlist=playlist)
        changes=dict(studio=dict(c.studio,rules=rules))
    else:changes=lcd_edit(c,tags,card,nap=nap)
    if only is None and music is None and not any(media_rule(c,k).get('only_lcd') for k in keys):return changes
    studio=changes.get('studio',c.studio)
    table=dict(studio['rules'])
    for k in keys:
        if k.startswith('@'):continue
        row=dict(table.get(k,op.RULE))
        solo=media_rule(c,k).get('only_lcd',False) if only is None else only
        if solo:row['only_lcd']=True
        else:row.pop('only_lcd',None)
        if music is not None and not playlist and card.id=='musica':
            op.demand(not music or music in studio['named_music'],'Preset musical ausente.')
            row['score']=music
        if k=='base' and row==op.RULE and k not in table:continue
        table[k]=row
    if table!=studio['rules']:changes['studio']=dict(studio,rules=table)
    return changes

def destination(c,snapshot,exe,tag):
    """Distinguir a origem da mídia do perfil que fornece o estilo ou a calibração."""
    decision=resolve(c,snapshot,exe)
    pid=decision.owner.id if decision.owner else 'base'
    exact=pid+'|'+exe.casefold()
    media_tag=exact if exe and _media(c.studio['rules'].get(exact)) else pid
    return media_tag in ((tag,) if isinstance(tag,str) else tag),decision

def will_display(c,profiles,exe,tag):
    '''Calcula a prioridade depois do vínculo sem alterar a coleção.'''
    from types import SimpleNamespace
    rules=dict(c.studio['rules'])
    rules[tag]=dict(rules.get(tag,op.RULE),scene=c.base.card,playlist='')
    draft=SimpleNamespace(studio=dict(c.studio,rules=rules),cards=c.cards,
                          base=c.base,links=c.links,cycling=c.cycling,follow=c.follow)
    return destination(draft,profiles,exe,tag)[0]

def resolve(c,profiles,exe=''):
    """O primeiro vínculo de mídia conserva a prioridade do Artemis.
    Uma calibração sem mídia pode acompanhar um perfil transparente.
    """
    s=c.studio
    exe=exe.casefold()
    ids=op.all_tags(s)
    def tag_for(pid):
        return pid+'|'+exe if exe and pid+'|'+exe in ids else pid
    active=[p for p in profiles.items if p.active] if c.follow and profiles.valid else []
    # O primeiro ajuste de luz e a primeira escolha do LCD são independentes.
    # Um jogo com calibração própria pode herdar o conteúdo de outro perfil.
    def first_tag(group):
        table=s[group]
        for p in active:
            exact=tag_for(p.id)
            if exact in table or p.id in table:return exact
            if p.id in c.links or _media(s['rules'].get(exact)) or _media(s['rules'].get(p.id)):break
        return ''
    default=tag_for('base')
    best=None
    for p in active:
        tag=tag_for(p.id)
        if (p.id in c.links or _media(s['rules'].get(tag)) or _media(s['rules'].get(p.id))):
            best=p
            break
    pid=best.id if best else 'base'
    tag=tag_for(pid)
    if not best:
        tag=next((tag_for(p.id) for p in active if tag_for(p.id) in ids),default)
        pid=tag.partition('|')[0]
    rule=s['rules'].get(tag)
    if not _media(rule):rule=s['rules'].get(pid)
    base=c.links.get(pid,c.base) if best else c.base
    if not _media(rule) and not best:
        fallback=s['rules'].get(default)
        rule=fallback if _media(fallback) else s['rules'].get('base')
    scene=rule.get('scene') if rule else ''
    queue=rule.get('playlist') if rule else ''
    if scene:base=replace(base,card=scene)
    who='Perfil '+best.name if best else 'Programação geral'
    look=first_tag('looks') or (tag if tag in s['looks'] or pid in s['looks'] else default)
    display=first_tag('rules') or tag
    if '|' in tag or '|' in display:who+='  ·  '+exe
    if queue:who+='  →  Lista '+queue
    elif best or scene:who+='  →  '+c.cards[base.card].name
    elif c.cycling:who+='  →  Sequência'
    else:who+='  →  '+c.cards[base.card].name
    # A opção acompanha a mídia efetiva. Uma calibragem de cor ou brilho
    # de prioridade maior pode fornecer o estilo sem fornecer a imagem.
    solo=bool(rule and rule.get('only_lcd')) if _media(rule) or not best else False
    return Decision(display,best,base,queue,who,look,only_lcd=solo)

def signature(spec):
    return hashlib.sha256(json.dumps(spec,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

class Playlist:
    def __init__(self,spec,checkpoint=None,rng=None):
        self.items=spec['items']
        self.shuffle=spec['shuffle']
        self.remember=spec['remember']
        self.id=signature(spec)
        self.rng=rng or random
        self.period=sum(t for k,t in self.items)
        self.order=list(range(len(self.items)))
        self.saved=0.
        self.since=None
        self.index=0
        if self.shuffle:self.randomize(None)
        if self.remember and isinstance(checkpoint,dict) and checkpoint.get('id')==self.id:
            try:
                order=checkpoint['order'];pos=checkpoint['index'];t=checkpoint['elapsed']
                if (type(pos) is int and pos in range(len(self.order)) and type(order) is list and
                        all(type(k) is int for k in order) and sorted(order)==list(range(len(self.items))) and
                        type(t) in (float,int) and 0<=t<=self.items[order[pos]][1]):
                    self.order=order[:];self.index=pos;self.saved=float(t)
            except (KeyError,ValueError,TypeError,IndexError):pass
    def randomize(self,last):
        self.rng.shuffle(self.order)
        # Evita repetir na virada, inclusive se houver duas durações da mesma mídia.
        for n in range(len(self.order)):
            available=next((m for m in range(n,len(self.order)) if self.items[self.order[m]][0]!=last),n)
            self.order[n],self.order[available]=self.order[available],self.order[n]
            last=self.items[self.order[n]][0]
    @property
    def current(self):return self.items[self.order[self.index]][0]
    @property
    def length(self):return self.items[self.order[self.index]][1]
    def elapsed(self,now):
        return self.saved+(0 if self.since is None else max(0,now-self.since))
    def advance(self,now,playing,step=0):
        before=self.index
        elapsed=self.elapsed(now)
        changed=False
        if step:
            self.index=(self.index+step)%len(self.items)
            elapsed=0.
        elif elapsed>=self.length:
            # Ao acordar de uma suspensão, avançar no máximo uma volta inteira.
            elapsed%=self.period
            while elapsed>=self.length:
                elapsed-=self.length
                last=self.current
                self.index=(self.index+1)%len(self.items)
                if self.index==0 and self.shuffle:self.randomize(last)
                changed=True
        self.saved=elapsed
        self.since=now if playing else None
        return changed or self.index!=before
    def snap(self,now):
        return dict(id=self.id,index=self.index,order=self.order[:],elapsed=round(min(self.length,self.elapsed(now)),3))

class Director:
    def __init__(self,daily):
        self.d=daily
        self.active=None
        self.running=None
        self.queues={}
        self.pending=None
        self.checkpoint=None
        self.hold=None
        self.exe=''
        self.full=0
        self.end_off=0.
        self.filename=None
        self.last_program=None
        self.message=''
        self.event=None
        self.rest=None
        self.sleep_manual=None
        self.manual_pid=''
        self.manual_only=False
        self.hold_only=False
        self.remote=None
        self.before_event=None
        self.temporary=None
        self.app_manual=None
        self.was_on=False
    @property
    def application(self):
        return self.d.catalog.studio.get('applications',{}).get(self.exe.casefold(),{}) if self.exe else {}
    @property
    def app_led(self):return self.application.get('led','')
    @property
    def app_lcd(self):return self.application.get('lcd','')
    def only_lcd(self):
        if self.d.manual:return self.manual_only
        return bool(self.active and self.active.only_lcd)
    def to_save(self,pref):
        # A seleção geral e a retomada continuam sendo as do usuário mesmo
        # se Sair ou Salvar coincidir com um evento ou um teste de cena.
        if self.before_event and self.temporary==pref.scene:
            return replace(pref,scene=self.before_event[0],keep=self.before_event[1])
        return pref
    def user_selected(self):
        # A seleção feita na biblioteca deve durar até mudar o perfil, inclusive
        # quando o clique coincide com o último quadro de uma celebração.
        self.sleep_manual=None
        self.app_manual=None
        self.remote=None
        first=self.d.watch.state.first() if self.d.catalog.follow else None
        self.manual_pid=first.id if first else ''
        if self.event or (self.active and self.active.event):
            self.event=None;self.before_event=self.temporary=None
            self.d.app.plus.life.cancel()
        # Distinguir o fim da escolha manual de uma nova troca do Artemis.
        if self.hold or self.active or self.wanted():
            self.active=resolve(self.d.catalog,self.d.watch.state,self.exe)
            self.pending=None
        self.hold=None
    def wanted(self):
        s=self.d.catalog.studio
        return bool(self.app_lcd or self.rest or self.event or self.remote or self.hold or self.active or s['rules'] or s['looks'] or s['general']['enter']!=650 or
                    s['general']['leave']!=650 or self.pending)
    def links(self):
        s=self.d.catalog.studio
        return bool(self.app_lcd or self.rest or self.event or self.remote or self.hold or self.active or s['rules'])
    def remote_context(self,snapshot):
        return tuple(p.id for p in snapshot.items if p.active) if self.d.catalog.follow else ()
    def from_home(self,key,now):
        """Troca só o visor na sessão atual. Preserva a calibração, a festa e os vínculos."""
        d=self.d
        card=d.catalog.cards[key]
        if card.kind!='sensor':card.checked(d.catalog.root)
        if not d.native_lcd() or self.rest:return False
        self.sleep_manual=self.hold=None
        d.pending_lcd=d.pending_start=None
        self.remote=(key,self.remote_context(d.watch.state),self.event.key if self.event else None)
        self.activate(now)
        return d.choice.card==key
    def schedule(self,card,seconds,now=None,*,only_lcd=False):
        d=self.d
        if now is None:now=time.monotonic()
        op.demand(card in d.catalog.cards,'Escolha uma cena válida.')
        op.demand(seconds>=-1 and (seconds or self.full),'Para aplicar a cena até o fim da partida, abra o jogo primeiro.')
        self.remote=None
        self.hold_only=only_lcd
        self.hold=(card,now+seconds if seconds>0 else seconds,self.full if not seconds else 0)
        self.end_off=0.
        self.pending=None
        self.activate(now)
    def resume(self):
        self.remote=None
        self.hold=None
        self.activate(time.monotonic())
    def activate(self,now):
        d=self.d
        native=d.native_lcd()
        if native:d.usb_scene=d.app.pref.scene
        d.read_selection(True,now=now)
        if native and not d.usb_scene or not (d.live.busy() or d.app.lcd.active() or d.app.clip.busy() or d.app.on_fan.busy()):
            d.preview(d.catalog.cards[d.choice.card])
    def until(self,now):
        if not self.hold:return ''
        card,end,game=self.hold
        if end<0:return 'Cena aplicada  ·  até voltar ao automático'
        if end:return 'Temporária  ·  '+program.duration(max(0,end-now))
        return 'Até sair do jogo'
    def expired(self,now):
        if not self.hold:return False
        card,end,game=self.hold
        if card not in self.d.catalog.cards:return True
        if end:return end>0 and now>=end
        if self.full==game:self.end_off=0.
        elif not self.end_off:self.end_off=now+max(4.,self.d.catalog.studio['general']['leave']/1000)
        return bool(self.end_off and now>=self.end_off)
    def restore(self):
        if self.checkpoint is not None:return
        self.filename=self.d.catalog.root/'retomada-listas.json'
        try:
            op.demand(self.filename.resolve()==self.filename)
            self.checkpoint=ar.auxiliary(self.filename.parent,ar.LISTS)
        except Exception:self.checkpoint={}
    def write(self,now):
        if not self.queues or not self.d.enabled:return
        self.restore()
        lists=self.d.catalog.studio['lists']
        data={k:v for k,v in self.checkpoint.items() if k in lists and lists[k]['remember']}
        for name,(spec,q) in self.queues.items():
            if q.remember and name in lists and lists[name]==spec:
                data[name]=q.snap(now)
        if data==self.checkpoint:return
        try:
            op.demand(self.filename.resolve()==self.filename)
            ar.save_aux(self.filename.parent,ar.LISTS,data)
            self.checkpoint=data
        except Exception:self.message='Não foi possível guardar a posição da lista.'
    def settle(self,c,snapshot,now,instant):
        if self.expired(now):
            self.hold=None;instant=True
        action=self.rest or self.event
        # A regra é temporária. Mudanças do perfil, da agenda ou de um
        # comando do Home Assistant continuam sendo avaliadas ao perder o foco.
        foreground=self.app_lcd
        if foreground and not self.rest and foreground in c.cards:
            selected=resolve(c,snapshot,self.exe)
            self.pending=None
            return replace(selected,choice=replace(selected.choice,card=foreground),playlist='',
                           reason='Aplicativo · '+self.exe,event=('exe',self.exe,foreground),only_lcd=True),instant
        if self.remote:
            key,context,previous=self.remote
            if key not in c.cards or (snapshot.valid and self.remote_context(snapshot)!=context):
                self.remote=None
            elif not self.rest and (not action or not action.alive(now) or action.key==previous):
                selected=resolve(c,snapshot,self.exe)
                self.pending=None
                return replace(selected,choice=replace(selected.choice,card=key),playlist='',
                               reason='Home Assistant',event=('mqtt',key),only_lcd=False),instant
        if (action and action.alive(now) and (self.rest or action.demo or not self.hold)
                and action.rule['scene'] in c.cards):
            selected=resolve(c,snapshot,self.exe)
            choice=replace(selected.choice,card=action.rule['scene'])
            self.pending=None
            why=action.rule['name'] if self.rest else 'Evento · '+action.rule['name']
            return replace(selected,choice=choice,playlist='',reason=why,
                           event=action.key,only_lcd=False),instant
        if self.active and self.active.event:instant=True
        if self.hold:
            choice=replace(c.base,card=self.hold[0])
            selected=resolve(c,snapshot,self.exe)
            return Decision(selected.tag,None,choice,'',self.until(now),selected.look_tag,only_lcd=self.hold_only),instant
        fresh=resolve(c,snapshot,self.exe)
        previous=self.active
        # Dois perfis sem cena própria podem resolver para o mesmo padrão.
        # A escolha "Só agora" termina na troca real, com o mesmo atraso
        # configurado e sem confundir uma queda do Artemis com novo perfil.
        first=snapshot.first() if self.d.manual and c.follow else None
        uid=first.id if first else ''
        changed=bool(self.d.manual and c.follow and snapshot.valid and uid!=self.manual_pid)
        if instant or previous is None or (previous.key==fresh.key and not changed):
            self.pending=None
            return fresh,instant
        token=(fresh.key,uid) if changed else fresh.key
        if self.pending!=token:
            self.pending=token
            opt=c.studio['general']
            before,after=previous.owner,fresh.owner
            if before and after and before.id!=after.id:
                # Uma sobreposição de prioridade maior é uma entrada, mesmo sobre o papel de parede.
                positions={p.id:i for i,p in enumerate(snapshot.items)}
                exit_profile=positions.get(before.id,-1)<positions.get(after.id,-1)
            elif before is None and after is not None:exit_profile=False
            else:
                def leaves(tag,next_tag):
                    return tag not in ('','base') and tag!=next_tag and not next_tag.startswith(tag+'|')
                exit_profile=bool(before and not after or leaves(previous.tag,fresh.tag) or leaves(previous.look_tag,fresh.look_tag))
            self.deadline=now+opt['leave' if exit_profile else 'enter']/1000
        if now>=self.deadline or previous.choice.card not in c.cards or (
                previous.playlist and previous.playlist not in c.studio['lists']):
            self.pending=None
            return fresh,True
        return previous,False
    def manual_context(self,c,snapshot):
        first=snapshot.first() if c.follow and snapshot.valid else None
        return first.id if first else '',resolve(c,snapshot,self.exe).key
    def select(self,snapshot,now,instant=False,step=0,restart=False):
        d=self.d;c=d.catalog
        decision,forced=self.settle(c,snapshot,now,instant)
        replace_view=forced or not self.active or self.active.key!=decision.key
        if not replace_view and d.manual:return
        # A rotina é temporária. Uma escolha manual ainda vale na volta
        # se o perfil não mudou. A regra de repouso nunca substitui um vínculo.
        manual=None
        app_active=bool(self.app_lcd and not self.rest)
        temporary=bool(self.rest or self.event and self.event.alive(now) and self.event.rule.get('holiday'))
        if app_active and d.manual:self.app_manual=d.manual
        if not app_active and self.app_manual:
            if not (self.hold or self.rest or decision.event) and self.app_manual.card in c.cards:
                manual=self.app_manual
                first=snapshot.first() if c.follow and snapshot.valid else None
                self.manual_pid=first.id if first else ''
                replace_view=True
            # Uma festa pode começar enquanto o aplicativo está na frente.
            # Só consumir a escolha anterior ao sair das duas sobreposições.
            if not (temporary and decision.event):self.app_manual=None
        if temporary and d.manual and not app_active:
            self.sleep_manual=(self.manual_context(c,snapshot),d.manual)
        if not temporary and not app_active and self.sleep_manual:
            context,old=self.sleep_manual
            self.sleep_manual=None
            if (not self.hold and not decision.event and old.card in c.cards
                    and context==self.manual_context(c,snapshot)):
                manual=old
                replace_view=True
        if replace_view:
            d.manual=None
            d.course.configure(c.slots if c.cycling else (),c.base.card,restart=restart)
        playing=bool(d.usb_scene is not None or d.live.busy())
        name=decision.playlist if not manual else ''
        timed=not (manual or name or decision.owner or self.hold or decision.event or decision.choice.card!=c.base.card)
        changed=d.course.advance(now,playing and timed,step if timed else 0)
        queue=None
        if name:
            spec=c.studio['lists'][name]
            if name not in self.queues or self.queues[name][0]!=spec or restart:
                self.restore()
                self.queues[name]=(spec,Playlist(spec,None if restart else self.checkpoint.get(name)))
                changed=True
            queue=self.queues[name][1]
        if self.running and self.running is not queue:
            self.running.advance(now,False)
            self.write(now)
        if queue:
            changed=queue.advance(now,playing,step) or changed
        self.running=queue
        if not (changed or replace_view or self.was_on!=playing or step):return
        self.was_on=playing
        choice=manual or decision.choice
        offset=0.
        if queue:
            choice=replace(choice,card=queue.current)
            offset=queue.elapsed(now)
        elif timed:
            choice=replace(choice,card=d.course.current)
            offset=d.course.elapsed(now)
        card=c.cards[choice.card]
        if d.native_lcd() and card.kind!='sensor' and card.id!=d.choice.card:
            try:card.checked(c.root)
            except Exception:
                d.status='Mídia indisponível. Confira a biblioteca.'
                return
        if decision.event:
            if self.before_event is None:
                self.before_event=(d.app.pref.scene,d.app.pref.keep)
        else:self.before_event=self.temporary=None
        if manual:d.manual=manual
        d.owner=decision.owner
        self.active=decision
        d.initialized=True
        if not playing:d.playhead=None
        elif changed or replace_view or not d.playhead:d.playhead=(card.scene(c.root),now-offset)
        d.apply_choice(choice)
        if decision.event:self.temporary=card.scene(c.root)
        d.status=self.message
    def close(self):self.write(time.monotonic())
