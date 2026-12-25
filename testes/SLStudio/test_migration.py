"""Cenários de troca. Não acessa nem a API do L-Connect nem o USB."""
from pathlib import Path
import tempfile,unittest,sys,time
from unittest.mock import patch,Mock
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Aplicativo'))
from slguard.board import save_report,invalidate_report
from slguard.xpert import Xpert
from slstudio import state as st,check,display

class Migration(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/'placa.json'
        self.hw=dict(tx=0,rx=0,lcd=1)
        self.live=False
        self.fan=Mock()
        self.fan.sensors.return_value=dict(pwm=False,fg=False,rpm=1140,cpu=53.)
        self.open=Mock(return_value=self.fan)
        self.profile=Xpert('ativo','2.03.43',kind='máximo salvo')
        stats=Mock()
        stats.read.return_value=12,34
        power=Mock(mode=0)
        power.busy.return_value=False
        self.observe=st.Observe(power,start=False)
        self.enterContext(patch.object(check.handover,'inspect',return_value=Mock(summary=lambda:{})))
        self.enterContext(patch.multiple(check,collection=lambda:{},after_install=lambda _:{},
                                         nucleus=lambda:dict(registrado=False,iniciado=False)))
        self.enterContext(patch.multiple(st.old,Fan=self.open,actions=Mock(side_effect=ValueError())))
        self.enterContext(patch.multiple(st,REGISTER=self.file,ResourceReader=self.open,ambilight_locked=lambda:False,
                          service_state=lambda _: 'ativo' if self.live else 'ausente',
                          LocalCounters=lambda:stats,present_devices=lambda:self.hw,
                          inspect_xpert=lambda:self.profile))
    def poll(self):
        self.observe.stop.clear()
        with patch.object(self.observe.stop,'wait',side_effect=lambda _:self.observe.stop.set()):
            self.observe.worker()
        self.assertNotEqual(self.observe.last.board,'indisponível')
        return self.observe.last
    def board(self):
        save_report(self.file,(1900,1450,1890,1850,54.))
    def test_dongleless_telemetry_does_not_import_cached_rpm(self):
        self.board()
        for self.live in (False,True):
            s=self.poll()
            self.assertTrue(s.board_only)
            self.assertEqual(s.xpert,self.profile)
            self.assertEqual(self.observe.values(),st.Values(12,34))
        self.open.assert_not_called()
    def test_loss_of_one_interface_clears_previous_result(self):
        self.live=True
        self.hw.update(tx=1,rx=1)
        self.assertEqual(self.poll().vals.rpm,1140)
        self.hw.update(rx=0)
        self.assertIsNone(self.poll().vals.rpm)
        self.assertIsNone(self.observe.values().temp)
        self.open.assert_called_once()
    def test_ambiguous_signals_cannot_be_used_as_new_rpm(self):
        self.board()
        self.hw.update(tx=1,rx=1)
        self.live=True
        for wire,fg in [(False,False),(1,True),(True,False),(True,None)]:
            self.fan.sensors.return_value.update(pwm=wire,fg=fg)
            s=self.poll()
            self.assertEqual(s.board,'Verificar cabo')
            self.assertIsNone(s.vals.rpm)
        self.fan.sensors.return_value.update(pwm=True,fg=True)
        s=self.poll()
        self.assertEqual(s.board,'4+2 validado')
        self.assertEqual(s.vals.rpm,1140)
    def test_change_during_query_drops_stale_data(self):
        self.live=True
        self.hw.update(tx=1,rx=1)
        def unplug():
            self.hw.update(tx=0,rx=0)
            return dict(rpm=1140,pwm=False,fg=False,cpu=53.)
        self.fan.sensors.side_effect=unplug
        result=self.poll()
        self.assertEqual(result.devices,(0,0,1))
        self.assertEqual(result.vals,st.Values(12,34))
        self.assertTrue(result.warning)
        self.assertIsNone(self.observe.values().rpm)
    def test_report_motherboard_sync_when_receiver_present(self):
        self.live=True
        self.hw.update(tx=1,rx=1)
        self.board()
        self.fan.sensors.return_value.update(pwm=True,fg=True,mb=False)
        self.assertIn('desligado',self.poll().warning)
        self.fan.sensors.return_value.update(mb=True)
        self.assertEqual(self.poll().warning,'')
    def test_false_sync_during_diagnostic(self):
        self.board()
        self.hw.update(tx=1,rx=1)
        with patch.multiple(check,REGISTER=self.file,active_frame=lambda:{},present_devices=lambda:self.hw,
                lights=lambda:dict(sinal_PWM=True,sinal_FG=True,SL_RPM=1234,sincronizar_RPM=False),
                inventory=lambda:(1,False),ffmpeg=lambda:None,service_state=lambda _:'ativo',evidence=lambda:{},
                inspect_xpert=lambda:self.profile),patch.object(check.Preferences,'load',return_value=None):
            data=check.diagnostic()
            self.assertIn('desligado',data['L-Connect']['aviso_de_rotação'])
            self.assertFalse(data['saídas_do_Studio']['rotação_da_placa_confirmada_no_Windows'])
    def test_lose_dongle_during_diagnostic(self):
        self.hw.update(tx=1,rx=1)
        def unplug():
            self.hw.update(rx=0)
            return dict(sinal_PWM=False,sinal_FG=False,SL_RPM=1234,sincronizar_RPM=False)
        with patch.multiple(check,REGISTER=self.file,active_frame=lambda:{},present_devices=lambda:dict(self.hw),
                lights=unplug,inventory=lambda:(1,False),ffmpeg=lambda:None,service_state=lambda _:'ativo',evidence=lambda:{},
                inspect_xpert=lambda:self.profile),patch.object(check.Preferences,'load',return_value=None):
            data=check.diagnostic()
            self.assertNotIn('SL_RPM',data['L-Connect'])
            self.assertIn('inconclusivo',data['L-Connect'])
            self.assertEqual(data['saídas_do_Studio']['leds_externos_candidatos'],'prévia')
    def test_native_confirmation_label_respects_alerts(self):
        self.hw.update(tx=1,rx=1)
        row=dict(sinal_PWM=False,sinal_FG=False,SL_RPM=1114,sincronizar_RPM=False,
                 efeito_coincide=True,animação_local={'efeito':'Rastro'})
        with patch.multiple(check,REGISTER=self.file,active_frame=lambda:{},present_devices=lambda:dict(self.hw),
                lights=lambda:dict(row),inventory=lambda:(1,False),ffmpeg=lambda:None,service_state=lambda _:'ativo',
                evidence=lambda:{},inspect_xpert=lambda:self.profile),patch.object(check.Preferences,'load',return_value=None):
            data=check.diagnostic()['saídas_do_Studio']
            self.assertEqual(data['saida'],'Rastro · L-Connect')
            self.assertFalse(data['comandos_de_motor'])
            row['SL_RPM']=0
            self.assertEqual(check.diagnostic()['saídas_do_Studio']['leds_externos_candidatos'],'prévia')
    def test_idle_previous_check_cannot_admit_lcd_after_invalid_reading(self):
        self.board()
        self.assertTrue(self.poll().board_only)
        invalidate_report(self.file)
        self.assertEqual(self.poll().board,'4+2 pendente')
        self.assertFalse(self.observe.last.board_only)
        motor=Mock(mode=0)
        with patch.object(display,'REGISTER',self.file),patch.object(display,'inventory',side_effect=AssertionError):
            with self.assertRaises(ValueError):display.ready(motor)
    def test_diagnostic_without_dongle_never_asks_lconnect_for_cached_values(self):
        with patch.multiple(check,active_frame=lambda:{},present_devices=lambda:self.hw,
                lights=Mock(side_effect=AssertionError),inventory=lambda:(1,False),ffmpeg=lambda:None,
                service_state=lambda _:'ativo',evidence=lambda:{},inspect_xpert=lambda:self.profile),\
                patch.object(check.Preferences,'load',return_value=None):
            data=check.diagnostic()
            check.lights.assert_not_called()
            self.assertNotIn('L-Connect',data)
            self.assertFalse(data['perfil_salvo_no_Windows']['RPM_medidas'])

if __name__=='__main__':unittest.main()
