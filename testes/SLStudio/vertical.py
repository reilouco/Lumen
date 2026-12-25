"""Alinha a SL à projeção original, sem editar a fita, as memórias ou os perfis."""
from __future__ import annotations
from pathlib import Path
import contextlib,hashlib,sqlite3,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import artemis_install as a
from artemis_install import require

XML='SL40.xml'
PREVIOUS=ROOT/'SL40-inicial.xml'
OLD=(28.,55.)
LEFT='Corsair Dominator Platinum-Corsair-Dominator Platinum-DRAM'
RIGHT='Corsair Dominator Platinum (2)-Corsair-Dominator Platinum-DRAM'
STRIP='ASUS ROG STRIX B550-I GAMING (2)-ASUS-ROG STRIX B550-I GAMING-Mainboard'
REFERENCE={LEFT:(179.88888549804688,0.,90.),RIGHT:(200.13888549804688,0.,90.),
           STRIP:(0.4851888120174408,249.01779174804688,0.)}
SELECTED={(dev,prefix+str(n+1)) for dev,prefix,count in
    ((LEFT,'DRAM',12),(RIGHT,'DRAM',12),(STRIP,'Mainboard',20),(a.DEVICE,'Fan',40)) for n in range(count)}

def sha(data):
    return hashlib.sha256(data).hexdigest().upper()

def fingerprint(q):
    """Confere o conteúdo integral, exceto os dois campos que o usuário quer mover."""
    names=[row[0] for row in q.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    content={}
    for name in names:
        cur=q.execute('SELECT * FROM "'+name.replace('"','""')+'"')
        fields=[d[0] for d in cur.description]
        def row_as_tuple(row):
            if name!='Devices' or row[fields.index('Id')]!=a.DEVICE:return tuple(row)
            return tuple(v for k,v in zip(fields,row) if k not in ('X','Y'))
        # Compare as a multiset so page reordering is immaterial.
        content[name]=tuple(sorted(sha(repr(row_as_tuple(row)).encode('utf-8')) for row in cur))
    return content

def inspect(q):
    require(q.execute("PRAGMA quick_check").fetchall()==[('ok',)],'Verifique a cópia do banco.')
    require(q.execute("SELECT IsEnabled FROM Plugins WHERE lower(PluginGuid)=?",(a.GUID,)).fetchall()==[(1,)],
            'O plugin da SL foi alterado ou desativado.')
    devs={r[0]:r[1:] for r in q.execute("SELECT Id,X,Y,Rotation,Scale,IsEnabled,LayoutType FROM Devices")}
    for d,coords in REFERENCE.items():
        require(devs.get(d)==(*coords,1.,1,'Default'),'O mapa de referência mudou. A operação foi cancelada.')
    require(a.DEVICE in devs and devs[a.DEVICE][2:]==(0.,1.,1,'Default') and
            q.execute("SELECT lower(DeviceProvider) FROM Devices WHERE Id=?",(a.DEVICE,)).fetchall()==[(a.GUID,)],
            'A SL foi personalizada. Revise as coordenadas.')
    layers=[layer for layer in a.existing(q)[2]['Layers'] if layer['Id'] in a.TARGETS]
    require(len(layers)==2 and all(len(l['Leds'])==84 and
        {(v['DeviceIdentifier'],v['LedName']) for v in l['Leds']}==SELECTED for l in layers),
        'A seleção do usuário mudou. Preservando o mapa.')
    return devs[a.DEVICE][:2]

def move(q,old,new,swap=None,revert=None):
    """Só as coordenadas da SL em uma transação. Nunca modifica os perfis."""
    q.execute('PRAGMA foreign_keys=ON')
    q.execute('BEGIN IMMEDIATE')
    replaced=False
    try:
        require(inspect(q)==old,'Posição da SL diferente da verificada anteriormente.')
        kept=fingerprint(q)
        count=q.execute("""UPDATE Devices SET X=?,Y=?
            WHERE Id=? AND lower(DeviceProvider)=? AND X=? AND Y=? AND Rotation=0 AND Scale=1""",
            (*new,a.DEVICE,a.GUID,*old)).rowcount
        require(count==1 and inspect(q)==new and kept==fingerprint(q),'Houve alteração fora do mapa da SL.')
        if swap:
            swap()
            replaced=True
        q.commit()
    except BaseException:
        q.rollback()
        if replaced and revert:revert()
        raise
    return kept

def inputs():
    a.manifest(a.SRC)
    require(sha(PREVIOUS.read_bytes())==a.ORIGINAL_XML,'Cópia do XML inicial divergente.')
    require((ROOT/'Plugin'/XML).read_bytes()==(a.SRC/XML).read_bytes(),'Compile o projeto antes de aplicar.')
    old=sha((a.DEST/XML).read_bytes())==a.ORIGINAL_XML
    a.manifest(a.DEST,original=old)
    return old

def rehearse():
    initial=inputs()
    with contextlib.closing(sqlite3.connect(a.DB.as_uri()+'?mode=ro',uri=True)) as src, \
         contextlib.closing(sqlite3.connect(':memory:')) as q:
        src.backup(q)
        xy=inspect(q)
        require(xy==(OLD if initial else a.SL_POS),'O XML e as coordenadas não são os previstos.')
        target=a.SL_POS if initial else OLD
        protected=move(q,xy,target)
        require(protected==move(q,target,xy) and inspect(q)==xy,'Falha ao voltar às posições originais.')
        print('Ensaio em memória OK. Somente X e Y da SL. Ida e volta sem alterar os',
              len(protected['ProfileContainers']),'perfis nem os outros',len(protected['Devices'])-1,'dispositivos.')
        print('Layout instalado',('inicial' if initial else 'vertical'),'| posição',xy)
        return initial

def apply(*,undo=False):
    a.assert_closed()
    initial=rehearse()
    require(initial!=undo,'A versão desejada já está instalada.')
    old,new=(a.SL_POS,OLD) if undo else (OLD,a.SL_POS)
    source=PREVIOUS if undo else a.SRC/XML
    dest=a.DEST/XML
    with contextlib.closing(sqlite3.connect(a.DB.as_uri()+'?mode=rw',uri=True,timeout=3)) as q:
        a.assert_closed()
        folder=a.backup(q)
        original=dest.read_bytes()
        (folder/XML).write_bytes(original)
        require(sha((folder/XML).read_bytes())==(a.ORIGINAL_XML if initial else a.FILES[XML]),'Cópia do layout inválida.')
        with contextlib.closing(sqlite3.connect((folder/'artemis.db').as_uri()+'?mode=ro',uri=True)) as saved:
            baseline=fingerprint(saved)
            require(inspect(saved)==old and baseline==fingerprint(q),'Banco mudou durante o backup.')
        # As duas pastas ficam na mesma unidade. A troca do XML é atômica.
        stage=folder/'SL40.novo'
        rescue=folder/'SL40.reserva'
        stage.write_bytes(source.read_bytes())
        rescue.write_bytes(original)
        require(sha(stage.read_bytes())==(a.ORIGINAL_XML if undo else a.FILES[XML])
                and rescue.read_bytes()==original and folder.drive==dest.drive,'Erro de preparação.')
        def restore():
            rescue.replace(dest)
            a.manifest(a.DEST,original=initial)
        def swap():
            require(inputs()==initial and baseline==fingerprint(q),'Arquivos diferentes da cópia de segurança.')
            a.assert_closed()
            stage.replace(dest)
            try:a.manifest(a.DEST,original=undo)
            except BaseException:
                restore()
                raise
        move(q,old,new,swap,restore)
        require(inspect(q)==new and fingerprint(q)==baseline and inputs()==undo,
                'Revisar instalação antes de reabrir o Artemis.')
        print('Posição final da SL',new,'| XML',sha(dest.read_bytes()))
        print('Fita, pentes, perfis, demais dispositivos, configurações e binários preservados.')

if __name__=='__main__':
    args=sys.argv[1:]
    if args in ([],['--verificar']):rehearse()
    elif args==['--aplicar']:apply()
    elif args==['--desfazer']:apply(undo=True)
    else:raise SystemExit(2)

