"""Não envia dados ao PC, ao fabricante ou à fan."""
from pathlib import Path
import random,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent/'QuadroSL'))
from ciclo import Repeticao,STEP_US
from itertools import product
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import artemis,color,wire
from sessao import Sessao,TEMPO,CANCELAR

def ponto(i):
    x=bytearray(120)
    x[(i-1)*3]=64
    return bytes(x)

class Individual(unittest.TestCase):
    def capturar(self,seq):
        r=Repeticao()
        return [v.quadro for i,c in enumerate(seq) if (v:=r.amostrar(i*STEP_US,c))]
    def test_isolados(self):
        ciclo=[ponto(i) for i in range(1,41)]
        self.assertEqual(self.capturar(ciclo*6),[b''.join(ciclo)])
    def test_ponto_diferente_impede_ciclo(self):
        a,b=ponto(38),ponto(39)
        self.assertEqual(self.capturar([a,b,a,b,a,ponto(40)]),[])
        self.assertEqual(self.capturar([a,b,a,b,a,b]),[a+b])
        self.assertEqual(self.capturar([a]*800),[])
    def test_imprevisto_nao_gera_uma_volta_repetida(self):
        rng=random.Random(33)
        self.assertEqual(self.capturar([bytes(rng.choices(range(65),k=120)) for _ in range(340)]),[])
    def test_volta_com_espaco_preto_e_perda_de_sinal(self):
        p=[ponto(5),bytes(120),bytes(120)]
        self.assertEqual(self.capturar(p*5),[b''.join(p)])
        r=Repeticao()
        for i,v in enumerate(p*2):self.assertIsNone(r.amostrar(i*STEP_US,v))
        for i,v in enumerate(p):self.assertIsNone(r.amostrar((i+15)*STEP_US,v))
        r.limpar()
        self.assertIsNone(r.ciclo)
        for i,v in enumerate(p*2):self.assertIsNone(r.amostrar(i*STEP_US,v))
    def test_troca_de_perfil_e_quadro_incorreto(self):
        r=Repeticao()
        for i,v in enumerate([ponto(1),ponto(2)]*3):r.amostrar(i*STEP_US,v)
        self.assertIsNotNone(r.ciclo)
        r.amostrar(6*STEP_US,ponto(3))
        self.assertIsNone(r.ciclo)
        for x in [bytes(121),bytes([65])*120,bytearray(120),None]:
            with self.assertRaises(ValueError):r.amostrar(1,x)
        self.assertEqual(len(r.amostras),0)
    def test_60_para_32(self):
        r=Repeticao()
        achados=[]
        for i in range(240):
            v=r.amostrar(round(i*1_000_000/60),ponto((i%60)*32//60+1))
            if v:achados.append(v.tamanho)
        self.assertEqual(achados,[32])
    def test_ciclo_mais_longo(self):
        ciclo=[bytes([i%64,i//64,10])*40 for i in range(256)]
        self.assertEqual(self.capturar(ciclo*4),[b''.join(ciclo)])

class SessaoIndividual(unittest.TestCase):
    def setUp(self):
        self.s=Sessao()
        relogio=patch.object(artemis,'tick_ms',lambda:10000)
        relogio.start()
        self.addCleanup(relogio.stop)
    def frame(self,id=38,*,pid=10,tick=10000):
        data=bytes(255 if v else 0 for v in ponto(id)) if id else bytes(120)
        return artemis.Frame(pid,2,tick,1,data)
    def test_equivalencia_de_cada_canal(self):
        rng=random.Random(310)
        quadros=[bytes(rng.randrange(256) for _ in range(120)) for j in range(10)]
        quadros.extend(bytes((j+i)%256 for i in range(120)) for j in range(0,256,40))
        for swap,flip,opposite in product((False,True),repeat=3):
            for args in [(),(95,80,68,99,.63),(3,0,100,6,2.1),(0,100,100,100,2.5)]:
                t=color.Tune(*args,swap=swap,flip=flip,opposite=opposite)
                for data in quadros:
                    f=artemis.Frame(1,2,10000,40,data)
                    original=bytes((c*64+127)//255 for p in t.map(f.pixels) for c in p)
                    self.assertEqual(wire.physical_bytes(data,t),original)
        for entrada in (None,bytes(119),bytes(121),bytearray(120)):
            with self.assertRaises(ValueError):wire.physical_bytes(entrada,color.Tune())
    def test_perda_de_sinal_nao_equivale_a_preto(self):
        self.assertEqual(self.s.receber(0,self.frame(),'A').rgb,ponto(38))
        self.assertEqual(self.s.receber(100,self.frame(tick=8000),'A'),CANCELAR)
        self.assertEqual(self.s.receber(200,None,'A'),TEMPO)
        self.assertEqual(self.s.receber(300,self.frame(None),'A').rgb,bytes(120))
        self.assertEqual(self.s.receber(400,self.frame(),''),CANCELAR)
        self.assertEqual(self.s.receber(500,self.frame(),'A').acao,'F')
        self.assertEqual(self.s.receber(600,object(),'A'),CANCELAR)
        self.assertEqual(self.s.receber(700,self.frame(),'A').acao,'F')
        self.assertEqual(self.s.receber(800,artemis.Frame(1,2,10000,1,bytes(119)),'A'),CANCELAR)
    def test_estatico_emite_apenas_mudanca_e_sinal_de_vida(self):
        v=self.frame()
        with patch.object(self.s.seletor,'map_bytes',wraps=wire.physical_bytes) as converter:
            eventos=[self.s.receber(i*1000,v,'A') for i in range(1500)]
            self.assertEqual(converter.call_count,1)
        self.assertEqual([i for i,e in enumerate(eventos) if e.acao=='F'],[0,500,1000])
        self.assertIsNone(self.s.detector.ciclo)
    def test_muda_perfil_pid_e_calibracao(self):
        v=self.frame()
        self.assertEqual(self.s.receber(0,v,'A').acao,'F')
        self.assertEqual(self.s.receber(10,v,'B').acao,'S')
        self.assertEqual(self.s.receber(100,self.frame(pid=123),'B').acao,'S')
        x=self.s.receber(110,self.frame(pid=123),'B',color.Tune(swap=True))
        self.assertEqual((x.acao,x.rgb),('S',ponto(18)))
        self.assertEqual(self.s.receber(120,self.frame(pid=123),'B',color.Tune(swap=True)),TEMPO)
        self.assertEqual(self.s.receber(2000000,self.frame(pid=123),'B',color.Tune(swap=True)).acao,'S')
    def test_ciclo_so_dura_no_perfil_certo(self):
        for i in range(6):
            e=self.s.receber(i*STEP_US,self.frame(i%2+1),'tela')
        self.assertEqual(e.rgb,ponto(1)+ponto(2))
        self.assertEqual(self.s.receber(6*STEP_US,self.frame(1),'tela'),TEMPO)
        self.assertEqual(self.s.receber(7*STEP_US,self.frame(2),'outro').rgb,ponto(2))
        self.assertIsNone(self.s.detector.ciclo)
    def test_rejeita_ordem_e_clipes_invalidos(self):
        e=self.s.clipe(150,ponto(3)+ponto(8))
        self.assertEqual(e.rgb,ponto(3)+ponto(8))
        with self.assertRaises(ValueError):self.s.receber(150,self.frame(),'a')
        for d in [None,bytes(),bytes(121),bytes([65])*120,bytes(257*120)]:
            with self.assertRaises(ValueError):self.s.clipe(160,d)

if __name__=='__main__':unittest.main()
