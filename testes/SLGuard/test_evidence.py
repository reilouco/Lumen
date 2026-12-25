from pathlib import Path
import copy,csv,json,sys,unittest
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'outputs'))
from slguard.evidence import audit,load_trace,original_trace,graph_rows
from slguard.policy import curve
from slguard.preview import simulate

class Trace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        j=here.parent/'metrics'/'prova-sl-193416.jsonl'
        cls.logging=[json.loads(line) for line in j.read_text(encoding="utf-8-sig").splitlines() if line.startswith('{')]
        cls.meta=cls.logging[-1]
        cls.rows=load_trace(here.parent/'estado-slguard'/'sessoes',cls.meta)
    def test_origins(self):
        events=[e for e in self.logging if e['kind']=='radio']
        self.assertEqual(len(events),57)
        self.assertEqual(len(events),len(self.rows))
        for row,raw in zip(self.rows,events):
            for key,v in row.items():
                self.assertEqual(v,'' if raw[key] is None else str(raw[key]))
        self.assertFalse(self.meta['confirmed'])
        self.assertTrue(self.meta['restored'])
        self.assertTrue(any(x.get('returned') is True for x in self.logging))
        self.assertEqual(sum(e['kind']=='volta' and e['mb'] is False for e in self.logging),3)
    def test_replay(self):
        e=audit(self.rows,'prova')
        self.assertTrue(e.ok)
        self.assertEqual((e.high,e.reduced,e.emergency),(3,2,10))
        self.assertEqual((e.rpm_start,e.rpm_peak,e.pwm_min,e.rpm_last,e.tmax),(1066,1898,81,1895,48.375))
        self.assertAlmostEqual(e.echoed-e.dropout,.969,4)
        self.assertEqual(self.rows[18]['pedido'],'98')
        self.assertEqual(self.rows[17]['pedido'],'100')
        self.assertEqual(self.rows[18]['pwm_lido'],'255')
    def test_graph(self):
        readings=graph_rows(self.rows)
        self.assertEqual(readings[-1],(17.703,1895,100,100))
        bad=list(self.rows)
        bad[1]=dict(bad[1],segundos='NaN')
        with self.assertRaises(ValueError):graph_rows(bad)
    def test_legacy_requires_two_agreeing_logs(self):
        j=here.parent/'metrics'/'prova-sl-193416.jsonl'
        self.assertTrue(original_trace(j,self.meta,self.rows))
        self.assertFalse(original_trace(j,dict(self.meta,supervisor=False),self.rows))
        self.assertFalse(original_trace(j,dict(self.meta,alert='erro'),self.rows))
        self.assertFalse(original_trace(j,self.meta,self.rows[:-1]))
        changed=list(self.rows)
        changed[0]=dict(changed[0],rpm='1200')
        self.assertFalse(original_trace(j,self.meta,changed))
    def test_real_partial_profile_remains_unconfirmed(self):
        j=here.parent/'metrics'/'perfil-sl-195549.jsonl'
        logs=[json.loads(line) for line in j.read_text('utf-8-sig').splitlines() if line.startswith('{')]
        meta=logs[-1]
        self.assertFalse(meta['confirmed'])
        self.assertTrue(meta['restored'] and meta['supervisor'])
        self.assertIn('1609 ms',meta['details'])
        rows=load_trace(here.parent/'estado-slguard'/'sessoes',meta)
        self.assertEqual(len(rows),47)
        self.assertFalse(audit(rows,'perfil').ok)
        self.assertEqual(graph_rows(rows)[-1],(13.625,1626,76,199*100/255))
    def test_rejects_bad_readback(self):
        for indexes,key,value in [([17,18],'rpm','1600'),([36,37],'rpm','1890'),
                                (range(41,57),'rpm','1000'),([56],'pwm_lido','210'),
                                ([4],'cpu_idade_ms','1805'),([12],'pedido','55'),
                                ([48],'segundos','0'),([50],'pedido','98'),
                                (range(38,57),'estado','Curva ativa'),([5],'tctl','66'),
                                (range(41,50),'pwm_lido','204')]:
            w=copy.deepcopy(self.rows)
            for i in indexes:w[i][key]=value
            try:e=audit(w,'prova')
            except ValueError:continue
            self.assertFalse(e.ok,(indexes,key,value,e))
    def test_csv_profile(self):
        with (here.parents[1]/'outputs'/'SL LCD - Curva PWM.csv').open(encoding='utf-8-sig') as f:
            q=list(csv.reader(f,delimiter=';'))
            self.assertEqual(len(q),4)
            self.assertTrue(all(int(p[1])==curve(int(p[0])) for p in q[1:]))
    def test_simulations(self):
        for case in ('calor','sensor','rpm','radio','suspensao','painel'):
            trace=simulate(case)
            self.assertEqual(trace[-1]['pwm'],100)
            self.assertEqual(trace[-1]['recebido'],case!='radio')
            self.assertLess(min(x['pwm'] for x in trace),70)
            self.assertEqual(trace[-1]['alarme'],case!='calor')

if __name__=='__main__':unittest.main()
