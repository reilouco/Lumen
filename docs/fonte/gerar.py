"""Produz HTML autocontido, PDF pesquisável e sumário navegável."""
from pathlib import Path
import argparse, json, html, subprocess, sys
from livro import pages
import visuais, rotinas, suporte
D = Path(__file__).resolve().parent
def read(n):return (D/n).read_text('utf-8-sig')
def heading(p):return html.escape(p['short'])
def groups():
    t={}
    for i,p in enumerate(pages):
        t.setdefault(p['group'],[]).append((i+1,p))
    return t
def nav():
    out=''
    for k,v in groups().items():
        out+='<div><h2>'+k+'</h2>'+''.join(f'<a href="#{p["id"]}"><span>{i:02d}</span> {heading(p)}</a>' for i,p in v)+'</div>'
    return out
def toc():
    blocks=[]
    for k,v in list(groups().items())[1:]:
        blocks.append('<div><h3>'+k+'</h3>'+''.join(f'<a href="#{p["id"]}">{heading(p)}<span>{i:02d}</span></a>' for i,p in v)+'</div>')
    return '<div class="toc"><div>'+''.join(blocks[:2])+'</div><div>'+''.join(blocks[2:])+'</div></div><aside><strong>Como usar este guia</strong><p>No HTML, use Ctrl + K para buscar por assunto e Esc para limpar a busca. No PDF, use Ctrl + F ou os marcadores. As caixas de conferência também servem para impressão.</p></aside>'
def content(n,p):
    group=p['group']
    if n==1:
        return '''<section class="sheet" id="capa"><div class="content">
        <div class="coverbar"><a class="word" href="#indice"><span class="mark"></span>LUMEN</a><span>Windows x64 &nbsp; / &nbsp; 0.1.6</span></div>
        <h1>Lumen</h1><p class="lead">Manual do projeto</p>
        <p class="story">Instalação, iluminação por LED, cenas para o LCD e proteção térmica da fan.</p>
        <div class="hero">'''+p['body']+'''</div></div>
        <div class="cover-bottom"><span>Núcleo SL R15 &nbsp; · &nbsp; Dezembro 2026</span><a href="#indice">Abrir índice →</a></div>
        </section>'''
    body=toc() if n==2 else p['body']
    return f'''<section class="sheet" id="{p['id']}"><div class="content">
    <div class="running"><span>{group}</span><span>LUMEN &nbsp; / &nbsp; {n:02d}</span></div>
    <h2>{p['title']}</h2><p class="deck">{p['deck']}</p><div class="body">{body}</div></div>
    <div class="bottom"><a href="#indice">↑ Índice</a><span>0.1.6 &nbsp; / &nbsp; R15 &nbsp; · &nbsp; {n:02d} de {len(pages)}</span></div></section>'''
def build_html(tuning):
    pcs=''.join(content(i+1,p) for i,p in enumerate(pages))
    tune='@media print{' + ''.join('#'+key+'{--print-size:'+str(v)+'px}' for key,v in tuning.items())+'}'
    return '''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'">
    <meta name="description" content="Lumen 0.1.6. Manual de instalação, operação, recuperação e desenvolvimento.">
    <title>Lumen · Manual do projeto 0.1.6</title><style>'''+read('manual.css')+tune+'''</style></head>
    <body><a class="skip" href="#indice">Ir ao índice</a><nav aria-label="Consulta do manual">
    <div class="tools"><a class="brand" href="#capa">Lumen <span>0.1.6 / R15</span></a>
    <div class="rail-tools"><input id="search" type="search" autocomplete="off" placeholder="Buscar no manual" aria-label="Buscar no manual">
    <button id="print" class="tool">Imprimir</button><button id="reveal" class="tool" aria-expanded="false" aria-controls="topics">Índice</button></div>
    <div id="result" aria-live="polite"></div></div><div id="topics">'''+nav()+'''</div></nav>
    <main>'''+pcs+'''<div id="vazio" hidden><h2>Nenhuma página encontrada</h2><p>Use uma palavra como “teclado” ou “curva”. Esc limpa a busca.</p></div></main>
    <script>'''+read('busca.js')+'''</script></body></html>'''
def render(tmp, name, flag):
    subprocess.run(['node',str(D/'imprimir.cjs'),str(name),str(tmp),flag],check=True)
    return json.loads((tmp/'layout.json').read_text('utf8'))
def pdf(tmp,dest):
    import fitz,io
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import os
    fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    pdfmetrics.registerFont(TTFont('ui',str(fonts/'segoeui.ttf')))
    pdfmetrics.registerFont(TTFont('bold',str(fonts/'segoeuib.ttf')))
    doc=fitz.open(tmp/'base.pdf')
    assert len(doc)==len(pages),len(doc)
    W,H=doc[0].rect.width,doc[0].rect.height
    layer=io.BytesIO()
    c=canvas.Canvas(layer,pagesize=(W,H))
    ind=47.65
    toc=[]
    for i,p in enumerate(pages):
        if i:
            c.setStrokeColor(HexColor('#c2d3dc'));c.setLineWidth(.6)
            c.line(ind,47,W-ind,47)
            c.setFont('bold',8.55);c.setFillColor(HexColor('#006d65'))
            c.drawString(ind,30,'ÍNDICE')
            c.setFont('ui',8.55);c.setFillColor(HexColor('#54687b'))
            c.drawString(ind+47,30,'Lumen   /   0.1.6     ·     Núcleo SL R15')
            c.setFont('bold',8.55)
            c.drawRightString(W-ind,30,f'{i+1:02d}    /    {len(doc)}')
        if i<2:toc.append([1,p['short'],i+1])
        else:
            if pages[i-1]['group']!=p['group']:toc.append([1,p['group'],i+1])
            toc.append([2,p['short'],i+1])
        c.showPage()
    c.save()
    decor=fitz.open(stream=layer.getvalue(),filetype='pdf')
    for i in range(1,len(doc)):
        f=doc[i];f.show_pdf_page(f.rect,decor,i)
        f.insert_link({'kind':fitz.LINK_GOTO,'from':fitz.Rect(ind-3,H-44,ind+40,H-21),'page':1,'to':fitz.Point(0,0)})
    doc.set_toc(toc)
    doc.set_metadata(dict(title='Lumen | Manual do projeto 0.1.6',author='Projeto Lumen',subject='Windows x64, Núcleo SL R15, Artemis e K580PRO',keywords='Lumen, Artemis, fan, LCD, SL, teclado, recuperação, projeto',creator='Projeto Lumen'))
    doc.save(dest,garbage=4,deflate=True,clean=True)
    doc.close()
    with fitz.open(dest) as book:
        links=[l for p in book for l in p.get_links()]
        assert not any('file:' in l.get('uri','') or l.get('file') for l in links)
        print('PDF',len(book),'páginas,',len(links),'links,',len(book.get_toc()),'marcadores')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--saida',type=Path,default=D.parent)
    parser.add_argument('--temp',type=Path)
    parser.add_argument('--html',action='store_true')
    args=parser.parse_args()
    out=args.saida.resolve(); out.mkdir(parents=True,exist_ok=True)
    tmp=(args.temp or out/'build-manual').resolve()
    tmp.mkdir(exist_ok=True,parents=True)
    name=out/'Lumen - Consulta offline.html'
    name.write_text(build_html({}),'utf8')
    if args.html:return
    stats=render(tmp,name,'medir')
    sizes={r['id']:r['font'] for r in stats if r['id']!='capa'}
    name.write_text(build_html(sizes),'utf8')
    stats=render(tmp,name,'imprimir')
    for item in stats:
        if item['unused']<0 or item['font']<14.1:
            print('Conferir',item)
    pdf(tmp,out/'Lumen - Manual do projeto 0.1.6.pdf')
if __name__=='__main__':main()
