"""Não abre portas nem altera serviços. Apenas cenários locais de migração."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import tempfile,unittest,sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slguard import followup,handover as h
from slguard.board import Report,save_report
from slguard.xpert import Xpert

ON=h.Service('ativo','automático')
GONE=h.Service('ausente','ausente')
STOP=h.Service('parado','desativado')
USB=dict(tx=1,rx=1,lcd=1)

def sample(**changes):
    report=Report(True,(1890,1450,1900,1897,47.),receipt='simulado')
    readings=tuple(followup.Reading(c,r) for c,r in ((45,1215),(43,1180),(49,1320)))+(None,)
    opts=dict(registered=True,report=report,notes=followup.Notes(report.receipt,readings,'exemplo'),
              units=(GONE,GONE,STOP),usb=dict(tx=0,rx=0,lcd=1),
              xpert=Xpert('parado'),controllers=set())
    opts.update(changes)
    return h.assess(**opts)

def original(**more):
    opts=dict(registered=False,report=Report(),notes=followup.Notes(''),units=(ON,ON,ON),
              usb=USB,xpert=Xpert('ativo',kind='máximo salvo'))
    opts.update(more)
    return sample(**opts)

class Handover(unittest.TestCase):
    def test_existing(self):
        self.assertEqual(original().code,'original')
        self.assertEqual(original(usb=dict(tx=0,rx=0,lcd=1)).code,'original_sem_retorno')
        self.assertEqual(original(units=(ON,STOP,ON)).code,'original_sem_retorno')
        self.assertEqual(original(observation=dict(rpm=0)).code,'zero')
        self.assertEqual(original(observation=dict(rpm=False)).code,'giro')
        self.assertEqual(original(observation=dict(rpm=1200,wire=True,fg=True)).code,'cabo')
    def test_native_ownership(self):
        self.assertEqual(original(core=ON,units=(GONE,GONE,STOP)).code,'nucleo')
        self.assertEqual(sample(core=ON).code,'nucleo_placa')
        self.assertEqual(sample(core=replace(STOP,start='automático')).code,'nucleo_placa')
        self.assertEqual(sample(core=STOP).code,'sem_indicios')
    def test_unconfirmed(self):
        self.assertEqual(sample(report=Report()).code,'pendente')
        self.assertEqual(sample(notes=followup.Notes('outro')).code,'pendente')
        self.assertEqual(sample(notes=followup.Notes('simulado')).code,'medir')
    def test_windows(self):
        self.assertEqual(sample(units=(ON,ON,ON)).code,'lconnect')
        self.assertEqual(sample(controllers={'L-Connect-Service-Watcher.exe'}).code,'lconnect')
        self.assertEqual(sample(units=(GONE,ON,STOP)).code,'lconnect')
        self.assertEqual(sample(units=(STOP,STOP,ON),xpert=Xpert('ativo',kind='máximo salvo')).code,'asus_maximo')
        self.assertEqual(sample(units=(STOP,STOP,ON),xpert=Xpert('ativo',kind='curva compatível')).code,'asus')
        self.assertEqual(sample(controllers={'FanControl.exe'}).code,'outro')
    def test_service_restart(self):
        self.assertEqual(sample(units=(GONE,GONE,replace(STOP,start='automático'))).code,'retorno')
        self.assertEqual(sample(units=(GONE,GONE,replace(STOP,start='sob demanda'))).code,'demanda')
        self.assertEqual(sample(units=(GONE,GONE,replace(STOP,start='ausente'))).code,'incerto')
        self.assertEqual(sample(controllers=None).code,'incerto')
    def test_no_authorization(self):
        for usb in (USB,dict(tx=0,rx=0,lcd=1)):
            data=sample(usb=usb)
            self.assertEqual(data.code,'sem_indicios')
            self.assertFalse(data.summary()['BIOS_exclusiva_comprovada'])
            self.assertFalse(data.summary()['gravação'])
    def test_measurements(self):
        for pair,status in [((54,0),'historico_alerta'),((45,1899),'rever'),((47,1120),'sem_variacao')]:
            rows=(followup.Reading(44,1180),followup.Reading(42,1200),followup.Reading(*pair),None)
            self.assertEqual(sample(notes=followup.Notes('simulado',rows,'manual')).code,status)
    def test_prior_measurements_do_not_override_newer_signal(self):
        with tempfile.TemporaryDirectory() as td,patch('slguard.windows.present_devices',return_value=USB),patch('slguard.windows.other_controllers',return_value=set()),patch('slguard.windows.service_state',side_effect=lambda n:'ausente' if n==h.CORE else 'ativo'),patch.object(h,'start_type',side_effect=lambda n:'ausente' if n==h.CORE else 'automático'),patch.object(h,'inspect_xpert',return_value=Xpert('ativo')):
            p=Path(td)/'placa.json'
            old=dict(started=1,wire=True,fg=True,rpm=0)
            self.assertEqual(h.inspect(p,observation=old,now=lambda:8).code,'original')
            self.assertEqual(h.inspect(p,observation=old,now=lambda:1.5).code,'zero')
            self.assertFalse(p.exists())
            def changed():
                yield 0
                save_report(p)
                yield 1
            self.assertEqual(h.inspect(p,now=changed().__next__).code,'inconclusivo')

if __name__=='__main__':unittest.main()

