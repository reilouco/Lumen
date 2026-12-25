"""Revisão do SL Studio. Só dados temporários, janelas ocultas e canais simulados."""
from dataclasses import replace
from pathlib import Path
from contextlib import closing
from types import SimpleNamespace as NS
from unittest.mock import Mock, PropertyMock, patch
import ctypes
import json
import sys
import tempfile
import threading
import tkinter as tk
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slguard import local,xpert
from slstudio import app,assets,daily,display,fan_status,library,media,native_link as link
from slstudio import profiles,resident,shelf,state


def table(values=(989,)*11,pwm=(0,)*11,changed=0,tuned=1):
    def row(name,items):
        return '<'+name+'>'+''.join(f'<rpm_{i}>{v}</rpm_{i}>' for i,v in enumerate(items))+'</'+name+'>'
    return (f'<root><hastune>{tuned}</hastune><haschangefan>{changed}</haschangefan>'
            '<fan key="0"><name>CPU Fan</name>'+row('rpmtable',values)+row('pwmrpmtable',pwm)+
            '</fan><fan key="1"><name>Chassis Fan 1</name></fan></root>').encode()


def report(**kw):
    return replace(link.Report(3,44,0,0,10000,4500,864,118,46,1,1,303,10,2,
                               bytes(120),header=118,submitted=1),**kw)


class Temporary(unittest.TestCase):
    def setUp(self):
        self.home=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()


class FanXpert(Temporary):
    def test_flat_table_is_not_a_live_reading(self):
        root=self.home/'ASUS'/'DIP'/'FanXpert'
        root.mkdir(parents=True)
        file=root/'FanCalibrationData.xml'
        file.write_bytes(table())
        t=xpert.calibration(self.home)
        self.assertEqual(t.status,'plana')
        self.assertEqual(t.values,(989,)*11)
        self.assertTrue(t.modified)
        self.assertIn('zerada',fan_status.details(t))
        self.assertIn('989',t.summary)
        self.assertEqual(file.read_bytes(),table())
    def test_variable_and_zero(self):
        self.assertEqual(xpert.parse_calibration(table(range(0,1100,100))).status,'variável')
        self.assertEqual(xpert.parse_calibration(table([0]*11)).status,'sem leitura')
    def test_pending_supersedes_stored_points(self):
        for xml in (table(changed=1),table(tuned=0)):
            self.assertEqual(xpert.parse_calibration(xml).status,'pendente')
    def test_reject_ambiguous_malformed_or_oversize(self):
        for bad in (b'<!DOCTYPE root>'+table(),table()+b'\0',b'a'*(xpert.LIMIT+1),
                    table().replace(b'key="1"',b'key="0"'),table().replace(b'CPU Fan',b'Chassis Fan'),
                    table([23]*10),table([65535]*11),table().replace(b'rpm_10',b'rpm_1')):
            with self.subTest(xml=bad[:12]),self.assertRaises(ValueError):xpert.parse_calibration(bad)
    def test_missing_and_unreadable_are_optional(self):
        self.assertEqual(xpert.calibration(self.home).status,'indisponível')
        root=self.home/'ASUS'/'DIP'/'FanXpert'
        root.mkdir(parents=True)
        (root/'FanCalibrationData.xml').write_bytes(b'<root')
        self.assertEqual(xpert.calibration(self.home).status,'indisponível')


class Protection(unittest.TestCase):
    def setUp(self):
        self.tick=self.enterContext(patch.object(link,'tick_ms',return_value=10250))
    def test_command_is_distinct_from_board_and_rpm(self):
        self.assertEqual(fan_status.view(report()).fields,('46%','46%','46%','864'))
        limited=fan_status.view(report(header=51,pct=40,pwm=102))
        self.assertEqual(limited.fields,('20%','40%','40%','864'))
        self.assertIn('mínimo',limited.note)
        self.assertIn('Máximo',fan_status.view(report(pct=100,pwm=255)).note)
        self.assertIn('Aguardando',fan_status.view(report(pwm=255)).note)
    def test_link_stale_lost_or_wrong_mode_hides_rpm(self):
        for r in (None,report(when=9000),report(when=10300),report(phase=5),report(phase=8),
                  report(result=3),report(mode=1),report(flags=0)):
            self.assertEqual(fan_status.view(r).fields,fan_status.EMPTY)
    def test_not_ready_is_marked(self):
        self.assertTrue(fan_status.view(report(phase=4,temp=0)).stale)
        self.assertTrue(fan_status.view(report(header=0)).stale)
    def test_hidden_panel_at_multiple_scales(self):
        root=tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        for ratio in (1,1.25,1.8):
            with self.subTest(scale=ratio):
                a=app.App.__new__(app.App)
                a.root=root
                a.ratio=ratio
                a.pages=[None]*3+[tk.Frame(root,bg=app.CARD)]
                a.control=NS(connected=True,driver=NS(latest=report()))
                a.build_protection()
                a.fan_table=xpert.parse_calibration(table())
                app.set_text(a.table_note,a.fan_table.summary,app.WARM)
                a.show_relay()
                self.assertEqual(a.relay_values[3]['text'],'864')
                self.assertTrue(a.relay_visible)
                for r in (report(),report(pct=100,pwm=255,rpm=2200,flags=33),report(phase=4,flags=33),
                          report(phase=4,header=0),report(phase=4),report(when=500)):
                    a.control.driver.latest=r
                    a.show_relay()
                    root.update_idletasks()
                    for w in a.relay_panel.winfo_children():
                        if isinstance(w,(tk.Label,tk.Button)):
                            self.assertLessEqual(w.winfo_reqwidth(),int(w.place_info()['width']),str(w['text']))
                            self.assertLessEqual(w.winfo_reqheight(),int(w.place_info()['height']),str(w['text']))
                self.assertEqual(a.relay_values[3]['text'],'—')
                a.control.connected=False
                a.show_relay()
                self.assertFalse(a.relay_visible)
                self.assertFalse(a.relay_panel.place_info())
                a.pages[3].destroy()


class RecoveryRecord(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(link,'tick_ms',return_value=10250))
        self.output=NS(worker=object(),active=lambda:True,stop_event=threading.Event(),
                       sent=27,replies=27,missed=0)
        self.track=resident.Transfers()
    def see(self,s,**changes):
        item=report(**changes)
        self.track.see(item,self.output,s,link.PHASE[item.phase])
        return item
    def test_double_radio_gap_followed_by_pwm_confirmation(self):
        # Horários da ocorrência registrada. Valores de PWM sintéticos.
        self.see(0)
        self.see(32.15,phase=5,header=0,pct=0,pwm=0,rpm=0,temp=0,gap=7)
        self.output.active=lambda:False
        self.see(32.84,phase=1,header=0,temp=0,gap=7)
        self.assertEqual(self.track.reason,'Sinal do rádio perdido')
        self.see(33.19,phase=4,pct=100,flags=32,gap=7)
        self.see(36.68,phase=5,gap=7)
        missing=self.see(38.81,phase=4,gap=4,pct=100,header=0)
        self.assertIn('Sem PWM',fan_status.view(missing).note)
        returned=self.see(39.84,phase=4,gap=4,pct=100,header=60,pwm=255,rpm=1900,flags=33)
        self.assertTrue(self.track.events[-1]['pwm_presente'])
        self.assertEqual(self.track.events[-1]['estado'],'Revalidação dos sinais')
        self.assertIn('Máximo confirmado',fan_status.view(returned).note)
        self.see(48.93,phase=3,gap=4,pct=100,pwm=255,header=60,rpm=1900,flags=33)
        self.assertIsNone(self.track.last_recheck)
        driver=NS(transfers=self.track,board_min=60,board_max=139)
        self.assertIn('aguarda confirmação',fan_status.details(xpert.Calibration(),driver))
        self.see(53.93,phase=3,gap=4,pct=40,pwm=255,header=60)
        self.assertIsNone(self.track.last_recheck)
        self.see(54.45,phase=3,gap=4,pct=40,pwm=102,header=60)
        done=self.track.summary()['ultimo_repasse_recuperado']
        self.assertEqual(done,dict(inicio_s=32.15,motivo='Sinal do rádio perdido',maximo_confirmado=True,
                                   curva_s=48.93,repasse_s=54.45,ultimo_aviso_no_inicio='Relógio do rádio',
                                   antes=dict(pwm_placa=118,comando_pct=46,retorno_pwm=118,rpm=864),
                                   depois=dict(pwm_placa=60,comando_pct=40,retorno_pwm=102,rpm=864)))
        self.assertIsNone(self.track.recheck)
        self.assertIn('22,3 s',fan_status.details(xpert.Calibration(),driver))
    def test_recovery_log_is_bounded_and_contains_no_screen_or_device_id(self):
        self.see(0)
        for i in range(10):
            self.see(i*20+1,phase=5,header=0)
            self.see(i*20+2,phase=1,header=0)
            self.see(i*20+15)
        log=self.track.summary()
        self.assertEqual(log['verificacoes_de_repasse'],10)
        self.assertEqual(len(log['repasses_recentes']),6)
        self.assertEqual(set(log['repasses_recentes'][-1]['antes']),{'pwm_placa','comando_pct','retorno_pwm','rpm'})
        self.assertEqual(len(log['eventos']),12)
    def test_initial_sync_and_previous_gap_do_not_count_as_new_event(self):
        self.see(0,phase=1,gap=7)
        self.see(.5,phase=4,gap=7,pct=100)
        self.see(10.5,gap=7)
        self.assertIsNone(self.track.last_recheck)
        self.assertIsNone(self.track.recheck)
    def test_header_return_does_not_require_change_in_full_flag(self):
        self.see(0)
        self.see(1,phase=4,header=0,pct=100,flags=33)
        self.see(1.5,phase=4,header=180,pct=100,flags=33)
        self.assertEqual(self.track.events[-1]['estado'],'Revalidação dos sinais')
        self.assertEqual(self.track.recheck['motivo'],'Sinal do CPU_FAN ausente')
        self.see(11.9,phase=3,header=180,pct=71,pwm=180)
        self.assertEqual(self.track.last_recheck['repasse_s'],11.9)
    def test_no_relay_claim_if_client_stale_or_no_motherboard(self):
        self.see(0)
        self.see(.45,phase=4,header=0)
        self.see(11,when=1)
        self.see(12,flags=0,header=0,pct=60)
        self.assertIsNone(self.track.last_recheck)


class Storage(Temporary):
    def test_interrupted_replace_preserves_original_and_sibling(self):
        path=self.home/'pref.json'
        sibling=path.with_suffix('.partial')
        sibling.write_bytes(b'other')
        local.atomic(path,{'ok':1})
        original=path.read_bytes()
        with patch.object(Path,'replace',side_effect=PermissionError),self.assertRaises(PermissionError):
            local.atomic(path,{'ok':2})
        self.assertEqual(path.read_bytes(),original)
        self.assertEqual(sibling.read_bytes(),b'other')
        self.assertEqual(set(self.home.iterdir()),{sibling,path})
    def test_concurrent_writes_never_share_file(self):
        path=self.home/'pref.json'
        barrier=threading.Barrier(2,timeout=3)
        seen=[]
        native=tempfile.mkstemp
        errors=[]
        def create(**kw):
            fd,name=native(**kw)
            seen.append(name)
            barrier.wait()
            return fd,name
        def save(n):
            try:local.atomic(path,{'o':n})
            except Exception as exc:errors.append(exc)
        with patch.object(tempfile,'mkstemp',create):
            workers=[threading.Thread(target=save,args=(i,)) for i in range(2)]
            for w in workers:w.start()
            for w in workers:w.join(4)
        self.assertFalse(errors)
        self.assertEqual(len(set(seen)),2)
        self.assertIn(local.read_config(path,50)['o'],(0,1))
        self.assertEqual(list(self.home.iterdir()),[path])
    def test_windows_sharing_violation_has_a_strict_limit(self):
        path=self.home/'pref.json'
        local.atomic(path,{'ok':1})
        original=path.read_bytes()
        with patch.object(Path,'replace',side_effect=ctypes.WinError(32)) as replace_mock,patch.object(local.time,'sleep') as delay:
            with self.assertRaises(PermissionError):local.atomic(path,{'ok':2})
            self.assertEqual(replace_mock.call_count,3)
            self.assertEqual(delay.call_count,2)
        self.assertEqual(path.read_bytes(),original)
        self.assertEqual(list(self.home.iterdir()),[path])
    def test_windows_recovers_from_a_single_shared_read(self):
        path=self.home/'pref.json'
        native=Path.replace
        attempts=[]
        def busy(temporary,target):
            attempts.append(temporary)
            if len(attempts)==1:raise ctypes.WinError(32)
            return native(temporary,target)
        with patch.object(Path,'replace',busy):
            local.atomic(path,{'value':1})
        self.assertEqual(len(attempts),2)
        self.assertEqual(local.read_config(path,60),{'value':1})
    def test_bounded_duplicate_or_deep_json(self):
        p=self.home/'preferences.json'
        for data in (b'{"scene":{"a":1,"a":2}}',b'{}'+b' '*16384,b'['*2000+b']'*2000,b'null'):
            p.write_bytes(data)
            with self.assertRaises(ValueError):state.Preferences.load(p)
            self.assertEqual(p.read_bytes(),data)
    def test_preserve_ambiguous_collection(self):
        c=library.Catalog(self.home)
        pid='3c4d34c5-d2f7-4e00-a3ae-0dd884b7f9bc'
        c.bind(pid,c.base)
        row=c.path.read_bytes()
        data=json.loads(row)
        data['links'][pid.upper()]=data['links'][pid]
        for malformed in (json.dumps(data).encode(),row.replace(b'"links":',b'"links":{}, "links":')):
            c.path.write_bytes(malformed)
            bad=library.Catalog(self.home)
            self.assertFalse(bad.loaded)
            with self.assertRaises(ValueError):bad.save()
            self.assertEqual(c.path.read_bytes(),malformed)
    def test_edited_asset_refused_when_opening(self):
        c=library.Catalog(self.home)
        key='5'*32
        path=self.home/(key+'.mp4')
        path.write_bytes(b'local')
        c.add(library.Card(key,'Título','Teste','video',assets.checksum(path),'f'*64))
        self.assertEqual(c.checked_media(path),path)
        path.write_bytes(b'outro')
        with self.assertRaises(ValueError):c.checked_media(path)
        with self.assertRaises(ValueError):assets.checksum(path,4)
        other=self.home/'fora.mp4'
        other.write_bytes(b'outro')
        with self.assertRaises(ValueError):c.checked_media(other)
    def test_finished_items_kept_at_shutdown_without_new_window(self):
        page=shelf.Shelf.__new__(shelf.Shelf)
        page.daily=d=NS(watch=Mock(),tray=Mock(),page=page,files=library.Importer(self.home))
        page.a=NS(exit_after=True,warn=Mock())
        page.imported=[]
        page.c=library.Catalog(self.home)
        page.close=Mock()
        key='d'*32
        path=self.home/(key+'.mp4')
        path.write_bytes(b'local')
        d.files.queue.put(library.Card(key,'Foto','Painel','image',assets.checksum(path),'a'*64))
        d.files.queue.put((1,0,['cancelado'],True))
        daily.Daily.close(d)
        self.assertIn(key,library.Catalog(self.home).cards)
        page.a.warn.assert_not_called()
        page.close.assert_called_once()
    def test_cancel_does_not_remove_existing_file(self):
        source=self.home/'source.mp4'
        source.write_bytes(b'preservar')
        with patch.object(library,'uuid4',return_value=NS(hex='0'*32)):
            other=self.home/('0'*32+'.mp4')
            other.write_bytes(b'anterior')
            with self.assertRaises(ValueError):library.Importer(self.home).prepare(source,'Tema',0,0)
        self.assertEqual(other.read_bytes(),b'anterior')
        self.assertEqual(source.read_bytes(),b'preservar')


class Rendering(unittest.TestCase):
    def setUp(self):
        self.r=media.Renderer.__new__(media.Renderer)
        self.r.values_only=Mock(return_value=media.Values(temp=52))
        self.r.get_state=Mock(return_value=(('rgb',),media.Values(temp=54)))
    def test_skip_unused_sources_without_ring(self):
        for face in (0,4,6):
            cfg=media.Screen(face=face,ring=False)
            self.assertEqual(self.r.inputs(cfg),(None,None))
            if face in (0,4):
                self.assertEqual(media.face(cfg,None,None).size,(400,400))
        self.r.values_only.assert_not_called()
        self.r.get_state.assert_not_called()
    def test_panels_request_only_measurements(self):
        for face in (1,2,7,10):
            cfg=media.Screen(face=face,ring=False)
            px,values=self.r.inputs(cfg)
            self.assertIsNone(px)
            self.assertEqual(values.temp,52)
            self.assertEqual(media.face(cfg,values,None).size,(400,400))
        self.r.get_state.assert_not_called()
        self.assertEqual(self.r.values_only.call_count,4)
    def test_artemis_ring_and_ambient_retain_pixel_access(self):
        for face,ring in ((0,True),(3,False),(5,False),(6,True),(7,True)):
            pixels,values=self.r.inputs(media.Screen(face=face,ring=ring))
            self.assertEqual(pixels,('rgb',))
            self.assertEqual(values.temp,54)
        self.r.values_only.assert_not_called()
    def test_timeouts_block_bad_media_until_explicit_retry(self):
        config=media.Screen(face=4,ring=False,file='teste.mp4')
        failed=threading.Event()
        healthy=threading.Event()
        stages=[failed,healthy]
        def checked(file):
            stages.pop(0).set()
            raise ValueError('arquivo substituído')
        with closing(media.Renderer(Mock(),lambda:config,checked_media=checked)) as r:
            self.assertTrue(failed.wait(1))
            self.assertFalse(healthy.wait(.07))
            r.notify(restart=True)
            self.assertTrue(healthy.wait(1))
        self.assertFalse(r.worker.is_alive())


class Timers(unittest.TestCase):
    def test_blocked_reader_terminated_once(self):
        released=threading.Event()
        stopped=Mock(side_effect=released.set)
        proc=NS(poll=lambda:None,stdout=NS(read=lambda n:released.wait(1) and b''),terminate=stopped)
        with closing(media.ReadDeadline(proc,.05)) as guard:
            with self.assertRaisesRegex(ValueError,'parou de responder'):guard.read(1)
            with self.assertRaisesRegex(ValueError,'indisponível'):guard.read(1)
        guard.worker.join(.5)
        self.assertFalse(guard.worker.is_alive())
        stopped.assert_called_once()
    def test_idle_deadline_can_be_rearmed(self):
        released=threading.Event()
        proc=NS(poll=lambda:None,stdout=NS(read=lambda n:b'ok'),terminate=released.set)
        with closing(media.ReadDeadline(proc,.05)) as guard:
            self.assertEqual(guard.read(2),b'ok')
            self.assertFalse(released.wait(.1))
            proc.stdout.read=lambda n:released.wait(1) and b''
            with self.assertRaisesRegex(ValueError,'parou de responder'):guard.read(1)
    def test_close_cancels_waiter(self):
        proc=Mock()
        proc.stdout.read.return_value=b'frame'
        with closing(media.ReadDeadline(proc)) as guard:
            self.assertEqual(guard.read(5),b'frame')
        guard.worker.join(.5)
        self.assertFalse(guard.worker.is_alive())
        proc.terminate.assert_not_called()
    def test_response_at_timeout_or_replacement_does_not_abort(self):
        for replacement in (None,5):
            p=Mock()
            type(p).pending=PropertyMock(side_effect=[1,replacement])
            done=Mock()
            done.wait.side_effect=[False,True]
            done.is_set.return_value=False
            with patch.object(display.time,'monotonic',return_value=3):
                display.LCD.watch(None,p,done)
            p.abort.assert_not_called()
    def test_actual_lcd_timeout_aborts(self):
        p=Mock(pending=1.)
        done=Mock()
        done.wait.return_value=done.is_set.return_value=False
        with patch.object(display.time,'monotonic',return_value=3):
            display.LCD.watch(None,p,done)
        p.abort.assert_called_once()
    def test_stop_on_already_exited_process(self):
        i=library.Importer(Path('.'))
        p=i.process=Mock()
        p.poll.return_value=None
        p.terminate.side_effect=ProcessLookupError
        i.stop()
        self.assertTrue(i.stop_event.is_set())


class Channels(Temporary):
    def test_server_address_size_and_loopback(self):
        f=self.home/'address.txt'
        with patch.object(profiles,'PORT_FILE',f),closing(profiles.ProfileReader()) as r,patch.object(r,'_read') as connect:
            for endpoint in ('https://localhost:9696/','http://[::1]:8080/?test=1',
                    'http://localhost:9696/#ignore','http://user@localhost:80/',
                    'http://localhost:80/profiles','http://localhost:9696/'+' '*1024):
                f.write_text(endpoint,encoding='utf-8')
                with self.assertRaises(ValueError):r.read()
            connect.assert_not_called()
            for host in ('127.0.0.1','[::1]','localhost'):
                connect.return_value=b'[]'
                f.write_text('http://'+host+':9696/',encoding='utf-8-sig')
                self.assertEqual(r.read(),())
    def test_repeated_profile_field(self):
        with self.assertRaisesRegex(ValueError,'repetida'):
            profiles.parse_profiles(b'[{"IsActive": false,"IsActive":true}]')
    def test_final_reply_error_still_closes_handles(self):
        pipe=Mock()
        pipe.exchange.side_effect=ValueError('protocolo')
        screen=NS(stop=Mock(),worker=None)
        a=NS(src=None,pref=state.Preferences(),daily=NS(video_profile=lambda:False),lcd=screen)
        with patch.object(link,'Action') as action:
            driver=resident.ResidentOutput(a,'simular',pipe=pipe)
            driver.exchange=Mock()
            with self.assertRaisesRegex(ValueError,'protocolo'):driver.deliver(2,False)
            action.return_value.close.assert_called_once()
            screen.stop.assert_called_once()
            pipe.close.assert_called_once()
    def test_keep_first_failure_across_cleanup(self):
        pipe=Mock()
        pipe.exchange.side_effect=OSError()
        pipe.close.side_effect=OSError()
        screen=NS(stop=Mock(),worker=None)
        a=NS(src=None,pref=state.Preferences(),daily=NS(video_profile=lambda:False),lcd=screen)
        with patch.object(link,'Action') as action:
            driver=resident.ResidentOutput(a,'simular',pipe=pipe)
            driver.exchange=Mock(side_effect=RuntimeError('primeira falha'))
            with self.assertRaisesRegex(RuntimeError,'primeira falha'):driver.deliver(2,False)
            action.return_value.close.assert_called_once()
    def test_incomplete_action_never_confirms_old_success(self):
        a=NS(src=None,pref=state.Preferences(),daily=NS(video_profile=lambda:False),lcd=NS(stop=Mock(),worker=None))
        with patch.object(link,'Action') as action,patch.object(resident,'atomic') as log:
            action.return_value.result.side_effect=OSError('resultado ausente')
            driver=resident.ResidentOutput(a,'ativar')
            driver.exchange=Mock()
            driver.result=4
            with self.assertRaisesRegex(OSError,'resultado ausente'):driver.deliver(2,False)
            action.return_value.close.assert_called_once()
            self.assertIsNone(driver.result)
            self.assertEqual(log.call_args.args[1]['erro_de_sessao'],'OSError')


if __name__=='__main__':unittest.main()

