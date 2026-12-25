"""Um quadro do compositor. Não carrega serviços nem acessa dispositivos."""
import time

class Selector:
    def __init__(self,source,options,clock=time.monotonic,*,map_bytes=None):
        self.map_bytes=map_bytes
        self.source=source
        self.options=options
        self.clock=clock
        self.black_since=None
        self.cached=None
        self.previous=None
    def read(self):
        f,rate,err=self.source.status()
        if not f or not 0<=f.age<=1500:raise ValueError(err or 'Origem sem dados atuais.')
        tune,black=self.options()
        if black==0 and not any(f.data):
            t=self.clock()
            if self.black_since is None:self.black_since=t
            if t-self.black_since>=3:return None
            return 'escuro'
        self.black_since=None
        # Revalidar a idade acima é obrigatório mesmo em cores estáticas.
        # A sequência muda a cada quadro. A transformação só depende do RGB e do ajuste.
        settings=getattr(self.source,'optics',None)
        sample=settings.input(f.data,self.clock()) if settings is not None and self.map_bytes is not None else f.data
        if self.cached is None or self.previous!=sample or self.cached[1]!=tune:
            pixels=tune.map(f.pixels) if self.map_bytes is None else self.map_bytes(sample,tune)
            self.cached=(pixels,tune)
            self.previous=sample
        return self.cached

