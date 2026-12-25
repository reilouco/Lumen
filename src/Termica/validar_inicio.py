"""Sessões de ponta a ponta com dados artificiais, sem dispositivos ou permissões de administrador."""
from pathlib import Path
import concurrent.futures,sys,os,uuid,tempfile,subprocess,json,time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/'Aplicativo'))
from slstudio import native_link as link,upgrade_cpu as migration

def exercise(mode):
    with tempfile.TemporaryDirectory(prefix='sl-prova-') as case:
        path=Path(case)/'vinculo.json'
        path.write_text(json.dumps(dict(schema=1,type=24,fan='020000000001',master='020000000002',channel=3,slot=4)),encoding='ascii')
        token=uuid.uuid4().hex
        exe=ROOT/'Testes/bin/Release/net10.0-windows/win-x64/ProvasCPU.exe'
        start=time.monotonic()
        p=subprocess.Popen([str(exe),'--primeira',token,str(os.getpid()),mode,str(path)],
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        channel=link.Pipe(p.pid,'testar',token,extended=True,sensor=True,motion=True,feedback=True,
                          rx=True,detail=True,pages=True,pulse=True,curve=True,editable=True)
        channel.watch=channel.thermal=True
        logs=[]
        try:
            channel.open(seconds=7,stopped=lambda:p.poll() is not None)
            state=migration.observe(channel,logs.append,first=True)
        finally:
            if channel.handle is not None:
                try:channel.exchange(done=True)
                except (ValueError,OSError,RuntimeError):pass
                channel.close()
            buf,err=p.communicate(timeout=8)
            print('%.1f s'%(time.monotonic()-start),mode,'eventos',len(logs),p.returncode,err.decode('utf-8','replace')[:800],flush=True)
        assert p.returncode==state.result==4 and not state.cause and state.relay==(mode=='pwm')
        assert len(logs)>150 and 'R13' not in ''.join(logs) and 'Connect' not in ''.join(logs)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(exercise,('pwm','local')))
