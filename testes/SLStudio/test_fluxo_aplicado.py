"""Repetir cenários observados em memória sem abrir o serviço, o sensor ou o USB."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch,Mock
import sys,time,unittest,threading
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import resident,native_link as link,display,autonomia,rgbstream
from slstudio.state import Preferences
from slstudio.session_stats import Transfers

def received(**values):
    return replace(link.Report(3,44,0,0,10000,4500,846,102,40,1,1,303,10,2,
                   bytes(111)+bytes([32,0,0])*3,header=99,submitted=1),**values)

class Recovery(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(link,'tick_ms',return_value=10250))
        self.enterContext(patch.object(resident,'REGISTER',NS(exists=lambda:False)))
        self.atomic=self.enterContext(patch.object(resident,'atomic'))
        screen=self.screen=NS(active=lambda:True,worker=object(),stop=Mock(),sent=1,replies=1,missed=0)
        src=NS(src=None,pref=Preferences(),lcd=screen,daily=NS(video_profile=lambda:False))
        o=self.o=resident.ResidentOutput(src,'servico')
        o.started=time.monotonic()
        o.session_pid=200
        o.screen_started=True
        o.observe(received())
        self.gap=received(phase=4,temp=0,flags=32,pct=100,gap=3,when=10050)
    def test_silence_only_during_fresh_verified_interval(self):
        o=self.o
        o.observe(self.gap)
        self.assertTrue(o.holding_screen())
        self.assertTrue(o.state.alarm)
        self.assertFalse(o.screen_ready())
        o.observe(replace(self.gap,when=10100,temp=4560,rpm=1900,pwm=255,flags=33))
        self.assertTrue(o.holding_screen())
        self.assertEqual(o.screen_pauses,1)
        self.screen.stop.assert_not_called()
        o.observe(received(when=10180))
        self.assertFalse(o.holding_screen())
        self.assertFalse(o.state.alarm)
        self.assertFalse(o.screen_wait)
        self.screen.stop.assert_not_called()
    def test_bounded_and_expires_on_loss_or_heat(self):
        o=self.o
        o.observe(self.gap)
        for args in [dict(phase=5),dict(header=0),dict(temp=6500),dict(when=8900),dict(rpm=500),
                     dict(pct=98),dict(mode=1),dict(wake=1),dict(gap=2),dict(gap=9)]:
            o.latest=replace(self.gap,**args)
            self.assertFalse(o.holding_screen())
        o.latest=self.gap
        o.screen_wait-=14.5
        o.observe(replace(self.gap,when=10080))
        self.screen.stop.assert_called_once()
        self.assertFalse(o.holding_screen())
    def test_usb_suspends_without_a_write(self):
        steps=[]
        motor=NS(holding_screen=lambda:len(steps)<1,screen_ready=lambda:True,state=NS(alarm=False))
        lcd=display.LCD(NS(snapshot=(object(),time.monotonic(),1,'')),motor)
        channel=Mock(pending=False,applied=None,last=0.)
        def push(im,first):
            steps.append('frame')
            lcd.stop_event.set()
            return 1,1024,1,0
        channel.cache.side_effect=push
        def wait(duration):
            if duration==.2:steps.append('idle')
            else:self.assertTrue(lcd.stop_event.is_set())
        lcd.stop_event.wait=wait
        with patch.object(display,'ready',return_value=None),patch.object(display,'Pipe') as cls,\
             patch.object(display,'lcd_instance',return_value=1),patch.object(display,'check_idle') as idle,\
             patch.object(display,'REGISTER',NS(exists=lambda:False)):
            cls.return_value.__enter__.return_value=cls.return_value
            cls.return_value.cache=channel.cache
            cls.return_value.pending=None
            lcd.run(False)
            cls.assert_called_once()
            idle.assert_called_once()
        self.assertEqual(steps,['idle','frame'])
        self.assertEqual(lcd.replies,1)
    def test_no_old_rate_on_freeze(self):
        m=Transfers()
        m.usb_rate=32
        m.rate=8
        m.rate_stamp=4.
        self.assertIsNotNone(m.rates(4.1))
        m.see(received(),self.screen,4.2,'Curva')
        self.assertIsNone(m.rates(4.3))

class History(unittest.TestCase):
    def test_no_new_approval_from_history(self):
        record=dict(edicao=link.UPDATE_DIGEST,simulado=False,resultado=4,saida=4,motivo=0,novo_aprovado=True,
                    servico_ativo=True,volta_ao_maximo=True,pausa_rgb=False,inicio='2026-12-21T15:53:02+0100',
                    pico_c=44.75,rpm_maxima=1902,retornos_cpu_fan=45,leituras_recuperadas=0,
                    cenas_com_lados_distintos=19,medicao=dict(intervalo_s=8.25,submetidos=256,
                    quadros_em_lotes_com_eco=112,quadros_por_s_enviados=31.03,quadros_por_s_com_eco=13.58))
        with patch.object(link,'service',side_effect=AssertionError),patch.object(link,'proven',side_effect=AssertionError):
            at,rows,_=autonomia.upgrade_summary(record)
            self.assertEqual((rows[5].status,rows[6].status),('31,03 q/s','13,58 q/s'))
            for vals in (dict(edicao=''),dict(pico_c=float('nan')),dict(simulado=True),dict(retornos_cpu_fan=0),
                         dict(novo_aprovado=False),dict(medicao=dict(record['medicao'],quadros_por_s_com_eco=31.03))):
                with self.assertRaises(ValueError):autonomia.upgrade_summary(dict(record,**vals))

class Leitor(unittest.TestCase):
    def test_historia_valida_apenas_da_edicao_correta(self):
        record=dict(edicao=link.SENSOR_DIGEST,simulado=False,resultado=4,saida=4,motivo=0,novo_aprovado=True,
                    servico_ativo=True,volta_ao_maximo=True,inicio='2026-12-21T16:09:35+0100',
                    pico_c=44.88,rpm_maxima=1905,retornos_cpu_fan=33,leitor_dedicado=True,
                    amostras_antes_da_troca=115,comparacoes=3,maior_diferenca_c=.13,intervalo_maximo_ms=313,pid_atual=212)
        with patch.object(link,'service',side_effect=AssertionError),patch.object(link,'proven',side_effect=AssertionError):
            at,rows,_=autonomia.sensor_summary(record)
            self.assertEqual(len(rows),8)
            self.assertEqual((rows[1].status,rows[4].status),('0,13 °C','313 ms'))
            for vals in (dict(edicao=''),dict(pico_c=float('nan')),dict(simulado=True),dict(retornos_cpu_fan=0),
                         dict(novo_aprovado=False),dict(comparacoes=2),dict(resultado=2),dict(pid_atual=False),
                         dict(maior_diferenca_c=3),dict(intervalo_maximo_ms=901),dict(leitor_dedicado=False)):
                with self.assertRaises(ValueError):autonomia.sensor_summary(dict(record,**vals))
    def test_retorno_do_leitor_sem_escrita(self):
        raw=link.HEAD.pack(b'SLR3',11,96,1,0,500,4500,0,0,0,0,0,312,110,0)[:48]+bytes([3,5])+bytes(134)
        r=link.unpack(raw,1,extended=True,sensor=True)
        self.assertEqual((r.focused,r.pairs,r.pair_error,r.header,r.delay,r.updates),(True,3,5,0,312,110))
        for bad in (raw[:48]+bytes([4])+raw[49:],raw[:49]+bytes([251])+raw[50:],raw[:51]+bytes([224])+raw[52:]):
            with self.assertRaises((ValueError,RuntimeError)):link.unpack(bad,1,extended=True,sensor=True)

if __name__=='__main__':unittest.main()
