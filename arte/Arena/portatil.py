"""Cópia autônoma da galeria. Contém somente a página, os vídeos e as capas."""
from colecao import *
from montar import single,TRAILER,ALBUM
from zipfile import ZipFile,ZIP_STORED,ZIP_DEFLATED
import tempfile,os,re,shutil
ARCHIVE=OUT/'Arena SL - Coleção portátil.zip'
def pack():
    from urllib.parse import unquote
    verify(OUT.resolve()==OUT and not ARCHIVE.exists() and not ARCHIVE.is_symlink(),'destino')
    text=(OUT/ALBUM).read_text('utf-8')
    text=re.sub('<a href="Galeria%20LCD.html".*?</a>','',text)
    text=re.sub('<aside id="manual">.*?</aside>','''<aside id="manual">
 <p>Para repetir um vídeo, clique na capa. Para assistir aos dez, clique na primeira e ative <b>Ver em sequência</b>.<br>Os arquivos em <b>Jogos</b> estão prontos para o LCD. No SL Studio, as mesmas cenas estão na <b>Biblioteca</b>, em <b>Coleção → Jogos</b>.</p>
</aside>''',text,flags=re.S)
    text=single(text,"const route=id=>'slstudio/galeria/'+id;","const route=id=>'Jogos/'+files[id];")
    clips=entries()
    files={f['id']:f"{n:02d} - {f['title']}" for n,f in enumerate(clips,1)}
    text=single(text,"const route=id=>","const files="+json.dumps(files,ensure_ascii=False)+";\nconst route=id=>")
    text=single(text,'pasta do SL Studio','mesma pasta que a coleção extraída')
    verify('Guia%' not in text and 'Galeria%' not in text and 'slstudio/galeria/' not in text,'Referência externa')
    playlist=['#EXTM3U']
    with tempfile.TemporaryDirectory(dir=HERE,prefix='arquivo-local-') as tmp:
        verify(Path(tmp).resolve().parent==HERE,'pasta')
        archive=Path(tmp)/ARCHIVE.name
        with ZipFile(archive,'x',compression=ZIP_STORED) as bundle:
            bundle.writestr(ALBUM,text.encode('utf-8'),compress_type=ZIP_DEFLATED)
            bundle.write(OUT/TRAILER,TRAILER)
            for f in clips:
                key=f['id']
                for s in ['.mp4','.png']:
                    bundle.write(OUT/'slstudio/galeria'/(key+s),'Jogos/'+files[key]+s)
                playlist.extend((f"#EXTINF:{f['seconds']},{f['title']}",'Jogos/'+files[key]+'.mp4'))
            bundle.writestr('Reproduzir tudo.m3u8',('\n'.join(playlist)+'\n').encode('utf-8'))
        with ZipFile(archive) as check:
            verify(check.testzip() is None,'integridade')
            names=set(check.namelist())
            verify(len(names)==23 and all(s in names for s in playlist if not s.startswith('#')),'lista')
            verify(all(x.startswith('#') or unquote(x) in names for x in re.findall(r'href="([^"]+)"',text)),'links')
            for k,stem in files.items():
                verify(hashlib.sha256(check.read('Jogos/'+stem+'.mp4')).hexdigest()==digest(MOV/(k+'.mp4')),k)
        verify(not ARCHIVE.exists(),'Arquivo já existente')
        archive.rename(ARCHIVE)
    print(ARCHIVE.name,ARCHIVE.stat().st_size,'bytes',len(names),'itens')
    write(HERE/'portatil.json',dict(arquivo=ARCHIVE.name,sha=digest(ARCHIVE),itens=sorted(names)))
if __name__=='__main__':pack()
