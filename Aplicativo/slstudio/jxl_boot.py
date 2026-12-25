"""JPEG XL sob demanda. Módulos externos somente no processo descartável."""
from pathlib import Path
import sys,io,hashlib,zipfile,tempfile,subprocess
WHEELS={
    "packaging-26.4-py3-none-any.whl": "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2",
    "pillow_jxl_plugin-1.3.8-cp314-cp314-win_amd64.whl": "6b23c83aabf4615b92ae609293d8597ca1a8d14d01ab16c703bb3a3df359796b"
}

def convert(blob):
    from PIL import Image
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='LumenJXL-') as temp:
        for name,digest in WHEELS.items():
            f=root/'bin'/name
            if f.resolve()!=f or f.stat().st_size>6_000_000:raise ValueError()
            raw=f.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError()
            with zipfile.ZipFile(io.BytesIO(raw)) as z:z.extractall(temp)
        args=[str(Path(sys.executable).with_name('python.exe')),'-I','-B',str(root/'jxl_boot.py'),
              temp,str(Path(Image.__file__).resolve().parents[1])]
        return subprocess.run(args,capture_output=True,timeout=22,input=blob,check=True,
                              creationflags=subprocess.CREATE_NO_WINDOW).stdout

if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit(2)
    sys.path[0:0]=sys.argv[1:]
    from PIL import Image
    import pillow_jxl
    pillow_jxl.JpegXLImagePlugin.DECODE_THREADS=2
    data=sys.stdin.buffer.read(128*1024*1024+1)
    if len(data)>128*1024*1024:raise SystemExit(2)
    with Image.open(io.BytesIO(data),formats=['JXL']) as picture:
        if picture.width*picture.height>89_000_000:raise SystemExit(3)
        picture.convert('RGBA').save(sys.stdout.buffer,format='PNG',compress_level=1)
