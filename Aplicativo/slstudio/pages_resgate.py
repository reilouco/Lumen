"""Cópias locais, restauração seletiva e acesso ao reparador independente."""
from .widgets import *
from . import arquivo as ar,restauro as rs,vault
import os

class RescuePages:
    def _folder(self):
        p=ar.directory(self.c.archive.home)
        os.startfile(str(p))
    def _review(self):
        c=self.c
        if not c.path.exists() and not c.readonly:c.save()
        if self.s.enabled:
            if self.a.resume_preferences and c.archive.live:
                self.d.director.to_save(self.a.pref).save()
            self.d.director.write(time.monotonic())
            self.remember()
        self.s.life.growth.flush()
        snapshot=c._candidate(c.document())
        def ready(n):
            self.open('recuperacao')
            self.say(f'Arquivos conferidos · {n}. Versões iguais ocupam uma só cópia.')
        self.work('Conferindo os arquivos e as mídias…',lambda stop,p:rs.checkpoint(snapshot,stop),ready)
    def _recover_version(self,key,version):
        c=self.c
        if not version:raise ValueError('Este grupo ainda não tem uma cópia disponível.')
        value=rs.select(c,key,version)
        revision=c.revision
        details={ar.COL:'Substitui os ajustes visuais, perfis, vínculos e programação. Mídias pessoais são mantidas.',
                 ar.PREF:'Restaura a calibração de cor e o brilho do LCD. A origem do sinal fica como está.',
                 ar.LIFE:'Restaura a experiência e as conquistas. O nome e a skin atuais permanecem.'}
        if not self.yes('Recuperar “'+ar.NAMES[key]+'” de '+ar.tag(version.stamp)+'?\n\n'+
                        rs.describe(key,value)+'\n\n'+details[key]):return
        if key==ar.COL:
            op.demand(not c.readonly,'O arquivo atual está protegido. Verifique a pasta e reabra o Lumen.')
            op.demand(not self.d.files.busy(),'Aguarde a importação de mídias.')
            snapshot=c._candidate(c.document())
            def finish(trial):
                self.restore_result((trial,None),revision,section='recuperacao')
            self.work('Conferindo os vínculos e as mídias…',lambda stop,p:rs.restore_collection(snapshot,version,stop),finish)
            return
        if key==ar.PREF:
            previous=self.a.pref
            try:self.apply_tune(value.tune,value.lcd_light)
            except Exception:
                self.apply_tune(previous.tune,previous.lcd_light)
                raise
        else:
            life=self.s.life
            life.growth=rs.restore_life(c,version,life.growth)
            life.next=0.
        self.open('recuperacao')
        self.say(ar.NAMES[key]+' · Versão recuperada.')
    def page_recuperacao(self,key):
        x,y=self.columns()
        a=self.c.archive
        try:
            docs=[v for k in rs.GROUPS for v in a.versions(k)]
            latest=max((v.stamp for v in docs),default=0)
        except OSError:
            docs=[];latest=0
            a.note('pasta','Não foi possível ler o histórico. Confira o acesso à pasta de backup.')
        p=self.panel(x,'Backup automático','Neste computador')
        self.label(p,'Última cópia   ·   '+ar.tag(latest) if latest else 'Aguardando a primeira cópia',14,GREEN if latest else WARM,True)
        self.hint(p,'O Lumen salva uma versão quando os dados mudam. Ao abrir, tenta recuperar arquivos danificados usando o histórico verificado.',365)
        self.label(p,'Até 3 versões válidas por arquivo',15,TEXT,True,top=3,bottom=3)
        self.buttons(p,('Conferir e salvar',self._review,True),('Abrir pasta',self._folder),compact=True)
        self.hint(p,'As versões repetidas não ocupam espaço extra. Ao salvar a quarta, o Lumen remove a mais antiga. Os pacotes .slpack exportados ficam de fora.',365,tone=FAINT)
        p=self.panel(y,'Recuperar uma versão','Histórico local')
        def details():
            v=version.get()
            if v:
                try:line=rs.describe(kind.get(),rs.select(self.c,kind.get(),v))
                except ValueError as exc:line=str(exc)
            else:line='A primeira cópia aparece após a gravação desse arquivo.'
            set_text(summary,line)
        def reload():
            rows,failed=rs.versions(self.c,kind.get())
            version.options(rows)
            set_text(position,f'Versões válidas   ·   {len(rows)} de {a.limit}')
            details()
            if failed:self.say(f'Cópias com erro excluídas da lista · {failed}',WARM)
        kind=self.choose(p,'Dados',[(k,'Cor e brilho' if k==ar.PREF else ar.NAMES[k]) for k in rs.SELECT],ar.COL,reload)
        position=self.label(p,'Versões válidas',13,GREEN,True,top=3,bottom=3)
        version=self.choose(p,'',[],None,details)
        summary=self.hint(p,'',365)
        self.btn(p,'Restaurar esta versão…',lambda:self._recover_version(kind.get(),version.get()),True)
        self.hint(p,'Os arquivos de sessão, o Núcleo da fan e o Windows ficam como estão.',365,tone=FAINT)
        kit=self.panel(y,'Arquivos do programa','Reparo independente')
        status=self.hint(kit,'Se o aplicativo não abrir, procure “Restaurar Lumen” no menu Iniciar do Windows.',365)
        def check():
            self.work('Conferindo o programa e a cópia de reparo…',lambda stop,p:rs.audit(a),
                      lambda msg:(set_text(status,msg),self.say(msg)))
        def setup():
            if not self.yes('Abrir o restaurador e sair do Lumen? O LCD e os perfis podem pausar. O Núcleo continuará ativo. Você poderá conferir os arquivos antes de decidir o que reparar.'):return
            rs.launch(a)
            self.top.after(80,self.a.on_close)
        self.buttons(kit,('Verificar arquivos',check),('Abrir restaurador…',setup),compact=True)
        loc=self.panel(x,'Armazenamento local')
        count='1 versão' if len(docs)==1 else f'{len(docs)} versões'
        self.hint(loc,f'Histórico total · {count} nos seis grupos. Recuperação automática de listas, janela e datas de eventos.',365)
        try:
            from .reserva_midia import files
            kit_path=ar.regular(a.home/'Programa-MSI'/'Lumen.zip')
            isolated=ar.regular(a.bad)
            rows=[('Histórico',sum(v.path.stat().st_size for v in docs)),
                  ('Mídias',sum(v.stat().st_size for v in files(a))),
                  ('Isolados',sum(v.stat().st_size for v in isolated.glob('*') if v.is_file() and not v.is_symlink())),
                  ('Programa',kit_path.stat().st_size if kit_path.is_file() else 0)]
            def size(n):
                if n<1024:return f'{n} B'
                if n<ar.MIB:return f'{n/1024:.1f} KiB'.replace('.',',')
                return f'{n/ar.MIB:.1f} MiB'.replace('.',',')
            for label,n in rows:
                lc,rc=self.split(loc,(2,1))
                self.label(lc,label,13,SOFT)
                self.label(rc,size(n),13,GREEN if n else FAINT,True,anchor='e')
        except OSError:self.hint(loc,'Não foi possível calcular todos os tamanhos.',tone=WARM)
        self.hint(loc,'Até 256 MiB para cópias de mídia. Até 3 arquivos danificados, com 32 MiB no total. Uma cópia do programa fica separada.',365,tone=FAINT)
        self.btn(loc,'Exportar ou importar .slpack',lambda:self.open('backup'))
        if a.notes:
            note=self.panel(x,'Nesta sessão')
            for message in a.notes:self.hint(note,message,370,tone=WARM)
            self.say(a.notes[-1],WARM)
        reload()
