"""Vincula os binários da R15 à imagem local. Os antigos mantêm identidades separadas."""
import json,re,sys,shutil
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from origem import NEW,digest,copy,check
targets=(
    ('Nucleo','NucleoSL-R15','NucleoSL.exe','slstudio/native_link.py','CPU_DIGEST'),
    ('Supervisor','slguard/bin','ProtecaoSL.exe','slguard/broker.py','DIGEST'),
    ('Leitor','slstudio/bin/Cpu','LeitorCpuSL.exe','slstudio/ryzen_pipe.py','DIGEST'))
if __name__=='__main__':
    hashes={}
    for source,sub,app,link,constant in targets:
        folder=D/'dist'/source
        # A publicação incremental do SDK pode omitir cópias nativas inalteradas.
        for dll,expected in {'libMonoPosixHelper.dll':'b16f77c155a36559a44da32e17e0bf63d899db0bb48c6590bc8eba7bb0ff87a8',
                             'MonoPosixHelper.dll':'a57141b26d6ea3326b165bdcb15ca2bcd34737370f52358e12ffc8df41b92c62'}.items():
            native=D/source/'bin/Release/net10.0-windows/win-x64'/dll
            check(digest(native)==expected,native)
            copy(native,folder/dll)
        check(set(p.name for p in folder.iterdir())=={app,'libMonoPosixHelper.dll','MonoPosixHelper.dll'},folder)
        dest=NEW/sub/app
        binary=folder/app
        check(binary.is_file() and binary.resolve()==binary and binary.stat().st_size>1000000,binary)
        if sub=='slguard/bin' and not (D/'originais_bin'/app).exists():
            copy(dest,D/'originais_bin'/app)
        dest.parent.mkdir(parents=True,exist_ok=True)
        check(dest.resolve()==dest and dest.is_relative_to(NEW),dest)
        if not dest.exists() or digest(dest)!=digest(binary):
            shutil.copyfile(binary,dest)
        check(digest(dest)==digest(binary),dest)
        hashes[app]=h=digest(dest)
        file=NEW/link
        text=file.read_text('utf8')
        if app=='LeitorCpuSL.exe':
            text=text.replace("'Ryzen' / 'LeitorRyzenSL.exe'","'Cpu' / 'LeitorCpuSL.exe'").replace('LeitorRyzenSL','LeitorCpuSL')
        text,n=re.subn('(?m)^('+constant+r"\s*=\s*')[a-fA-F0-9]{64}(')$",
                        lambda m:m[1]+(h if constant=='CPU_DIGEST' else h.upper())+m[2],text)
        check(n==1,file)
        compile(text,str(file),'exec')
        file.write_text(text,'utf8')
        print(app,h)
    (D/'publicados.json').write_text(json.dumps(hashes,indent=2)+'\n','utf8')
