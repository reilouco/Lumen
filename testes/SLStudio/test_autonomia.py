"""Leitura do progresso. Nenhum dispositivo, serviço ou arquivo do usuário."""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch,Mock
import sys,time,unittest,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import autonomia as aut
from slstudio.color import Tune

def trial():
    return dict(operacao='testar',versao_nucleo=aut.link.DIGEST,inicio_local='2026-12-21T11:15:40+0100',
        resultado=1,codigo_motivo=0,amostras_motor=72,cpu_maxima=46.5,menor_comando_pct=65,
        quadros_usb=130,respostas_usb=124,falhas_usb=0,cenas_confirmadas=4,
        ultima_cena_artemis=dict(cena=4,grupos=40,tempo_ms=300,com_cor=[0,0,0,3],pares_diferentes=[0,3]))

class Evidence(unittest.TestCase):
    def test_summary_never_acts_as_approval(self):
        with patch.object(aut.link,'proven',side_effect=AssertionError),patch.object(aut.link,'service',side_effect=AssertionError):
            data=trial()
            at,rows,_=aut.trial_summary(data)
            self.assertTrue('21/12/2026' in at and rows[0].ok)
            self.assertEqual([x.status for x in rows[3:7]],['40 LEDs','0/20','3/20','3/20'])
            self.assertIn('124',rows[7].detail)
            data.update(ultima_cena_artemis=None,resultado=3,codigo_motivo=10,respostas_usb=0)
            at,rows,msg=aut.trial_summary(data)
            self.assertFalse(any(x.ok for x in rows[2:]))
            self.assertEqual(rows[0].detail,aut.link.ISSUE[10])
            self.assertIn('refrigeração',msg)
    def test_bad_evidence(self):
        for k,v in [('operacao','simular'),('versao_nucleo','anterior'),('resultado',True),
                    ('codigo_motivo',1),('respostas_usb',-1),('cpu_maxima',float('nan')),('cenas_confirmadas',3)]:
            with self.assertRaises(ValueError):aut.trial_summary(dict(trial(),**{k:v}))
        for k,v in [('com_cor',[1,3]),('pares_diferentes',[0,0]),('com_cor',[0,0,0,9]),
                    ('grupos',12),('tempo_ms',None)]:
            data=trial()
            data['ultima_cena_artemis'][k]=v
            with self.assertRaises(ValueError):aut.trial_summary(data)
    def test_file_boundaries(self):
        from slguard import local
        import tempfile,json
        with tempfile.TemporaryDirectory() as temp,patch.object(local,'STATE',Path(temp)):
            path=Path(temp)/'nucleo-testar.json'
            self.assertIsNone(aut.history())
            for value in (b'{',b'{}',b'[]',b'{}'+b' '*17000):
                path.write_bytes(value)
                self.assertIsNone(aut.history())
            local.atomic(path,trial())
            self.assertTrue(aut.history())
    def test_trial_needs_new_matching_artemis_frame(self):
        from slstudio import resident,native_link as link
        src=NS(src=None,pref=NS(tune=Tune()),lcd=NS(active=lambda:False,stop=Mock()),daily=NS(video_profile=lambda:False))
        key=(0,102,Tune(direct_groups=40),'Umbrella')
        pixels=bytes(111)+bytes([64,0,0])*3
        r=link.Report(3,12,1,0,link.tick_ms(),4500,1122,178,70,4,4,300,120,2,pixels)
        for channel,report,before,data in [(0,r,3,pixels),(2,r,3,pixels),(0,replace(r,mode=2),3,pixels),
                (0,replace(r,flags=28),3,pixels),(0,r,4,pixels),(0,r,3,bytes(120))]:
            out=resident.ResidentOutput(src,'testar')
            out.started=time.monotonic()
            out.input_proofs=(((channel,*key[1:]),data,before),)
            out.observe(report)
            if channel==0 and report is r and before==3 and data==pixels:
                self.assertEqual(out.trial_rows['com_cor'],(0,0,0,3))
                self.assertEqual(out.trial_rows['pares_diferentes'],(0,3))
                self.assertEqual(set(out.trial_rows),{'cena','grupos','tempo_ms','com_cor','pares_diferentes'})
                out.observe(replace(r,phase=13,pixels=b'',flags=0))
                self.assertEqual(out.trial_rows['com_cor'],(0,0,0,3))
            else:self.assertIsNone(out.trial_rows)

class Timings(unittest.TestCase):
    def test_timing_and_invalid_windows_clock(self):
        now=200000000
        self.assertEqual(aut._login(10100,10110,now-30000000,now,now),7105)
        for args in [(200,199,now,now,now),(200,480,now,now,now),
                     (10000,10000,0,now,now),(10000,10000,now+1,now,now),
                     (10000,10000,1,now,now),(10000,10000,now,now,now+24000000)]:
            self.assertIsNone(aut._login(*args))
    def test_service_states(self):
        with patch.object(aut,'service_state') as state,patch.object(aut,'start_type') as mode,patch.object(aut,'find_processes') as proc:
            proc.return_value=[]
            for live,how,want in [('ausente','ausente','ausente'),('parado','desativado','desativado'),
                                   ('ativo','desativado','ativo'),('parado','automático','desconhecido'),
                                   ('parado','sob demanda','desconhecido'),('ausente','ausente','ausente')]:
                state.return_value=live
                mode.return_value=how
                self.assertEqual(aut.vendor(),want)
            proc.return_value=[921]
            self.assertEqual(aut.vendor(),'ativo')

class Audit(unittest.TestCase):
    def setUp(self):
        def fake(target,k,r):
            return self.enterContext(patch.object(target,k,return_value=r))
        self.verified=fake(aut.link,'verified',True)
        self.proven=fake(aut.link,'proven',True)
        self.scm=fake(aut.link,'service',2525)
        self.login=fake(aut,'login_tick',14000)
        self.vendor=fake(aut,'vendor','desativado')
        self.type=fake(aut,'start_type','automático')
        self.reg=Mock()
        self.reg.exists.return_value=False
        self.enterContext(patch.object(aut,'REGISTER',self.reg))
        self.enterContext(patch.object(aut.link,'Pipe',side_effect=AssertionError))
        self.enterContext(patch.object(aut.link.Action,'start',side_effect=AssertionError))
        pix=bytes(111)+bytes([64,0,0])*3
        self.r=r=NS(ready=True,mode=0,first_curve=6800,when=61000,pct=70,pwm=179,rpm=1320,
                  before_studio=True,wake=2,paused=False,retained=False,scenes=142,pixels=pix)
        self.frame=NS(pid=44,age=12,data=pix)
        self.lcd=s=NS(active=lambda:True,simulation=False,stop_event=NS(is_set=lambda:False),sent=10,
                      replies=9,last_reply=time.monotonic())
        self.tune=Tune(direct_groups=40)
        self.key=(0,44,self.tune,'Umbrella')
        self.o=o=s.motor=NS(latest=r,screen=s,profile=lambda:'Umbrella',verb='servico',
            busy=lambda:True,ending=False,session_pid=2525,enabled=True,stop_event=NS(is_set=lambda:False),
            screen_started=True,screen_ready=lambda:True,input_proofs=((self.key,pix,141),),
            state=NS(count=142,pixels=tuple(struct.iter_unpack('BBB',pix))))
        self.a=a=NS(out=o,lcd=s,exit_after=False,daily=NS(catalog=NS(preparing_swap=False)),
                    pref=NS(tune=self.tune),src=NS(index=0,status=lambda:(self.frame,60.,'')))
        self.c=NS(driver=o,app=a,connected=True)
    def read(self):return aut.sample(self.c)
    def test_no_service_no_open_and_no_claim(self):
        self.c.connected=False
        self.scm.return_value=None
        self.vendor.return_value='ativo'
        self.proven.return_value=False
        f=self.read()
        self.assertEqual(f,aut.Facts(package=True,vendor='ativo',groups=40))
        self.login.assert_not_called()
        self.assertIn('Testar e restaurar',aut.assess(f)[1])
        self.verified.side_effect=ValueError
        self.assertFalse(self.read().package)
        self.scm.return_value=0
        self.assertIn('parado',aut.assess(self.read())[1])
    def test_only_direct_recent_accepted(self):
        f=self.read()
        self.assertEqual((f.rpm,f.lcd,f.pixels),(1320,9,self.r.pixels))
        rows,msg=aut.assess(f)
        self.assertTrue(all(x.ok for x in rows))
        self.assertIn('3/8 externos',rows[6].detail)
        self.assertIn('posição',msg)
        self.assertEqual(rows[4].status,'Indício')
        self.assertIn('retomada',aut.assess(replace(f,wake=1))[1])
        for before,login in [(False,14000),(True,None),(True,8800),(True,100)]:
            self.assertFalse(aut.assess(replace(f,before=before,login=login))[0][4].ok)
        self.login.side_effect=OSError
        self.assertTrue(self.read().curve)
        self.assertIsNone(self.read().login)
    def test_reversed_wiring_is_not_a_difference_between_matched_sides(self):
        from slstudio.fileiras import order
        self.a.pref.tune=tune=Tune(swap=True,opposite=True,outer_xor=3)
        half=tuple((k,0,0) for k in range(20))
        self.o.state.pixels=tuple((half+half)[k] for k in order(tune))
        self.r.pixels=bytes(n for pixel in self.o.state.pixels for n in pixel)
        self.o.input_proofs=(((0,44,tune,'Umbrella'),self.r.pixels,141),)
        self.assertNotEqual(self.r.pixels[:60],self.r.pixels[60:])
        f=self.read()
        self.assertEqual(len(f.pixels),120)
        self.assertEqual(f.pixels[:60],f.pixels[60:])
        self.assertFalse(aut.assess(f)[0][6].ok)
    def test_mismatch_and_simulation(self):
        for who,k,v in [(self.c,'connected',False),(self.o,'verb','simular'),(self.o,'session_pid',4321),
                        (self.r,'mode',2),(self.r,'pwm',100),(self.r,'ready',False),
                        (self.o,'screen_ready',lambda:False),(self.r,'first_curve',0),(self.o,'ending',True)]:
            with patch.object(who,k,v):
                f=self.read()
                self.assertFalse(f.curve or f.lcd or f.pixels)
        self.scm.side_effect=[2525,8192]
        self.assertTrue(self.read().error)
    def test_no_proof_for_other_owner_or_source(self):
        for obj,k,v in [(self.a.src,'index',2),(self.frame,'age',510),(self.frame,'pid',51),
                        (self.o,'profile',lambda:'Outro'),(self.o,'enabled',False),(self.r,'paused',True),
                        (self.r,'retained',True),(self.o.state,'count',14),(self.o,'input_proofs',()),
                        (self.o,'input_proofs',((self.key,self.r.pixels,142),)),
                        (self.o,'input_proofs',((self.key,bytes(120),141),))]:
            with patch.object(obj,k,v):self.assertFalse(self.read().pixels)
        f=self.read()
        for candidate in [replace(f,groups=4),replace(f,pixels=bytes(120)),replace(f,input=False)]:
            self.assertFalse(aut.assess(candidate)[0][6].ok)
    def test_retained_only_for_current_frame_after_mapping(self):
        from slstudio.rgbstream import mapped
        self.r.retained=self.r.still=True
        self.r.pixels=mapped(self.frame.data,self.tune)
        f=self.read()
        row=aut.assess(f)[0][6]
        self.assertTrue(f.retained)
        self.assertFalse(f.pixels or row.ok)
        self.assertEqual(row.status,'Cena mantida')
        self.frame.data=bytes(120)
        self.assertFalse(self.read().retained)
    def test_lcd_only_from_current_owner(self):
        for obj,k,v in [(self.lcd,'motor',None),(self.lcd,'simulation',True),(self.lcd,'last_reply',time.monotonic()-5),
                        (self.lcd,'active',lambda:False),(self.o,'screen_started',False),(self.lcd,'replies',0)]:
            with patch.object(obj,k,v):
                f=self.read()
                self.assertTrue(f.curve)
                self.assertFalse(f.lcd)
    def test_stops_at_swap(self):
        self.a.daily.catalog.preparing_swap=True
        self.assertTrue(self.read().changed)
        self.a.daily.catalog.preparing_swap=False
        self.reg.exists.return_value=True
        self.assertEqual(aut.assess(self.read())[0],())
        self.scm.assert_not_called()
        self.verified.assert_not_called()

if __name__=='__main__':unittest.main()
