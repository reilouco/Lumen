"""Um lote não reutiliza amostras do lote anterior, inclusive se o serviço atrasar."""
from pathlib import Path
from types import SimpleNamespace as NS
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'outputs'))
from slstudio import resident
from slstudio.color import Tune

class Order(unittest.TestCase):
    def setUp(self):
        self.input=NS(age=1,pid=777,data=bytes(120))
        self.source=NS(index=0,status=lambda:(self.input,60,''))
        self.tune=Tune()
        self.profile=1
        self.window=resident.Frames()
    def take(self,now,index,gate=None):
        self.input.data=bytes([round((index%64)*255/64),round((index//64)*255/64),0])*40
        return self.window.take(now,self.source,lambda:(self.tune,1),lambda:self.profile,gate)
    def test_isolated_batches(self):
        w=self.window
        self.assertEqual(self.take(10.,0),bytes(120))
        history=[]
        for i in range(1,65):
            chunk=self.take(10.100+(i-1)/32,i)
            if chunk:
                self.assertEqual(len(chunk),960)
                self.assertFalse(w.window)
                history.extend(chunk[k]+64*chunk[k+1] for k in range(0,len(chunk),120))
        self.assertEqual(history,list(range(1,65)))
    def test_steady_animation_stays_live_and_solid_color_goes_quiet(self):
        self.take(10.,0)
        first=[]
        for i in range(32):
            data=self.take(10.11+i/32,1+(i%8))
            if data is not None:first.append(data)
        self.assertEqual(len(first),4)
        self.assertEqual(len(set(first)),1)
        self.assertEqual(len(first[-1]),960)
        rest=[self.take(11.11+i/32,8) for i in range(64)]
        self.assertEqual([len(x) for x in rest if x is not None],[120])
    def test_clock_uses_existing_feedback_and_ignores_stale_stamps(self):
        for trial,slow in [(False,.440),(True,.295)]:
            c=resident.Cadence(trial)
            r=NS(ready=True,paused=False,when=8000,age=.023)
            c.observe(8.023,r,None)
            self.assertAlmostEqual(c.period,slow)
            self.assertTrue(c.allows(8.+slow-.089))
            self.assertFalse(c.allows(8.+slow-.160))
            self.assertFalse(c.allows(8.+slow-.008))
            c.observe(8.+slow-.089,r,bytes(960))
            self.assertAlmostEqual(c.ahead(8.+slow+.161),.089)
            r.when+=round(1000*slow);r.age=.161
            c.observe(8.+slow+.161,r,None)
            self.assertAlmostEqual(c.period,.25)
            c.observe(8.+slow+.161,r,bytes(120))
            self.assertAlmostEqual(c.period,slow)
            r.ready=False
            c.observe(9.,r,None)
            self.assertIsNone(c.at)
            self.assertIsNone(c.burst)
    def test_no_old_samples_across_a_profile_change_or_long_gap(self):
        c=resident.Cadence()
        self.take(15.,0,c)
        for k in range(6):self.take(15.1+k/32,k+1,c)
        self.profile=2
        a=self.take(15.4,34,c)
        self.assertEqual(len(a),120)
        self.assertEqual(a[0],34)
        for k in range(6):self.take(15.5+k/32,k+35,c)
        self.take(16.,61,c)
        self.assertEqual([x[0] for x in self.window.window],[61])
if __name__=='__main__':unittest.main()
