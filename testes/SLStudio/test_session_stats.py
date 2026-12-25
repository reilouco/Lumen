"""Respostas locais simuladas, sem abrir a SL nem o canal do serviço."""
from pathlib import Path
from types import SimpleNamespace as NS
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio.session_stats import Transfers,StaticDelivery


def status(**changes):
    return NS(**(dict(phase=3,ready=True,temp=4500,header=110,relay=True,paused=False,wake=0,frames=1,when=8000,
                 pixels=bytes(120),still=True)|changes))

def lcd(**changes):
    return NS(**(dict(worker=object(),active=lambda:True,stop_event=NS(is_set=lambda:False),
                      sent=5,replies=4,missed=1)|changes))

class TestReply(unittest.TestCase):
    def test_once_on_lost_static(self):
        rr=StaticDelivery()
        wanted=bytes([40])*120
        rr.track(0,wanted)
        for t in (0,.4,2):
            self.assertIsNone(rr.repair(t,True,wanted,(1,),status()))
        self.assertEqual(rr.repair(2.4,True,wanted,(1,),status()),wanted)
        self.assertIsNone(rr.repair(20,True,wanted,(1,),status()))

    def test_no_retry_on_fresh_selection_or_suspended_contact(self):
        for r,frame in [(status(paused=True),bytes(120)),(status(ready=False),bytes(120)),
                        (status(),bytes(120)),(status(),bytes([1])*120)]:
            rr=StaticDelivery()
            rr.track(0,bytes(120))
            self.assertIsNone(rr.repair(2.5,True,frame,(1,),r))
            self.assertIsNone(rr.repair(2.8,True,bytes(120),(1,),status(pixels=b'x'*120)))
        rr.track(0,bytes(960))
        self.assertIsNone(rr.repair(8.,True,bytes(120),(1,),status()))

    def test_loss_reason_frozen_only_during_recovery(self):
        for hdr,temp,msg in [(0,4900,'Sinal do CPU_FAN ausente'),(110,0,'Temperatura indisponível'),
                             (0,0,'Temperatura e PWM ausentes'),(110,4500,'Revalidação dos sinais')]:
            t=Transfers()
            disp=lcd()
            t.see(status(),disp,1.,'Curva')
            t.see(status(phase=4,ready=False,header=hdr,temp=temp),disp,2.,'Sensor ausente')
            disp.active=lambda:False
            t.see(status(phase=4,ready=False),disp,2.4,'Sensor ausente')
            self.assertEqual(t.reason,msg)
            t.see(status(),disp,13.,'Curva')
            self.assertIsNone(t.hold)

    def test_submitted_and_confirmed_are_never_conflated(self):
        t=Transfers()
        screen=lcd()
        for i in range(17):
            t.see(status(when=10500+i*250,updates=91+i,submitted=(248+8*i)%256,recovered=(15+i//10)%16,
                         gap=0,frames=8*(i//4),still=False),screen,i/4,'Curva')
        self.assertEqual(t.rates(5.),'Envio 32,0 q/s   ·   Lotes confirmados 8,0 q/s')
        self.assertEqual(t.total_recovered,1)
        self.assertIsNone(t.rates(10.))
        t.see(status(when=14950,updates=1,submitted=0,recovered=0,gap=5),screen,6.,'Curva')
        self.assertIsNone(t.rates(6.))
        self.assertEqual(t.summary()['ultima_ocorrencia'],'Tempo do rádio esgotado')

    def test_lcd_interruption_is_bounded_and_rates_are_not_optical(self):
        tr=Transfers()
        screen=lcd()
        for i in range(10):
            tr.see(status(when=i*500,frames=8*i,still=False),screen,i/2,'Curva')
        self.assertTrue(tr.changes(10.))
        self.assertFalse(tr.changes(30.))
        self.assertEqual(tr.rate,16.)
        tr.see(status(phase=4,ready=False),screen,5.,'Sensor ausente')
        screen.active=lambda:False
        tr.see(status(phase=4,ready=False),screen,5.2,'Sensor ausente')
        self.assertFalse(tr.changes(12.))
        self.assertTrue(tr.changes(16.))
        screen=lcd(sent=3,replies=3,missed=0)
        tr.see(status(),screen,10.,'Curva')
        x=tr.summary()
        self.assertEqual([x[k] for k in ('aberturas_lcd','quadros_usb_sessao','respostas_usb_sessao','falhas_usb_sessao')],[2,8,7,1])
        self.assertEqual(x['ultima_pausa_lcd'],'Revalidação dos sinais')
        for i in range(30):
            tr.see(status(paused=bool(i%2)),screen,12+i,'Curva')
        self.assertEqual(len(tr.summary()['eventos']),12)

if __name__=='__main__':unittest.main()
