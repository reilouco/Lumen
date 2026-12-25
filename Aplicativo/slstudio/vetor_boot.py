"""Leitor de SVG local e estático em um processo curto. Entrada e saída em memória."""
from __future__ import annotations
import gzip,hashlib,importlib.util,io,re,sys
from pathlib import Path
import xml.etree.ElementTree as ET

LIMIT=8*1024*1024
DLL='9bbd3bf155c211e9370db13610b004ad5ac45d2228388e7ea43e1b5587c095d9'

def bounded_svg(blob):
    if blob.startswith(b'\x1f\x8b'):
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:blob=stream.read(LIMIT+1)
    if not 0<len(blob)<=LIMIT:raise ValueError()
    s=blob.decode('utf-8-sig')
    if '\0' in s or re.search(r'(?i)<!ENTITY|<\?xml-stylesheet|@import',s):raise ValueError()
    # Alguns editores incluem o cabeçalho SVG 1.1 padrão. Não carregar a DTD.
    s=re.sub(r'<!DOCTYPE\s+svg\s+(?:PUBLIC|SYSTEM)\s+[^<>\[]+>','',s,flags=re.I)
    if '<!DOCTYPE' in s.upper():raise ValueError()
    root=ET.fromstring(s)
    if root.tag.split('}')[-1]!='svg':raise ValueError()
    for i,element in enumerate(root.iter()):
        tag=element.tag.split('}')[-1].lower()
        if i>=65000 or tag in ('script','foreignobject'):raise ValueError()
        for attr,value in element.attrib.items():
            name=attr.split('}')[-1].lower()
            if name in ('href','src','base'):
                if value.startswith('#'):continue
                if tag in ('image','feimage') and re.fullmatch(r'data:image/(?:jpeg|png|webp);base64,[A-Za-z0-9+/=\s]+',value):continue
                raise ValueError()
            if name.startswith('on'):raise ValueError()
    for uri in re.findall(r'(?i)url\(([^)]*)\)',s):
        if not uri.strip().strip('"\'').startswith('#'):raise ValueError()
    return s

def render(blob):
    svg=bounded_svg(blob)
    path=Path(__file__).resolve().parent/'bin'/'resvg_py.pyd'
    if path.resolve()!=path or not path.is_file() or path.stat().st_size>5_000_000:raise ValueError()
    if hashlib.sha256(path.read_bytes()).hexdigest()!=DLL:raise ValueError()
    spec=importlib.util.spec_from_file_location('resvg_py',path)
    lib=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    return lib.svg_to_bytes(svg_string=svg,width=3200,height=3200,dpi=96,font_family='Segoe UI')

if __name__=='__main__':
    try:sys.stdout.buffer.write(render(sys.stdin.buffer.read(LIMIT+1)))
    except Exception:raise SystemExit(2)
