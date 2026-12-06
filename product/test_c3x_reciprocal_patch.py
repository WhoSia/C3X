import unittest
from c3x_reciprocal_patch import design,patch,negate,dot,metric_report,train_scale,mixed0_design

class ReciprocalPatchTests(unittest.TestCase):
    def test_donor_and_control_in_both_directions(self):
        a=[30]*32;b=a.copy();b[0]=40;b[1]=25
        w=[2,3]+[1]*30
        d=design(a,b,w,"case")
        self.assertEqual(d["selected"],[0,1])
        p=d["deltas"]
        self.assertEqual(patch(a,p["full"]),b)
        self.assertEqual(patch(b,negate(p["full"])),a)
        self.assertGreater(d["feasible_controls"],0)
        self.assertEqual(sorted(p["joint"]),sorted(p["matched"]))
        self.assertFalse({i for i,x in enumerate(p["joint"]) if x}&{i for i,x in enumerate(p["matched"]) if x})
        self.assertEqual(d,design(a,b,w,"case"))
    def test_no_feasible_control_and_no_clipping(self):
        a=[0]*32;b=[127,127]+[0]*30
        d=design(a,b,[1]*32,"no")
        self.assertNotIn("matched",d["deltas"])
        self.assertEqual(d["feasible_controls"],0)
        with self.assertRaises(ValueError):patch(a,[-1]+[0]*31)
        self.assertIsNone(design(a,a,[1]*32,"zero"))
    def test_joint_affine_but_nonlinear_metric(self):
        v={"sham":0,"single_1":200,"single_2":300,"joint":500,"full":500}
        r=metric_report(500,1000,v,100)
        self.assertEqual(r["raw_interaction"],0)
        self.assertNotAlmostEqual(r["bounded_interaction"],0)
        self.assertEqual(r["raw_recovery"]["full"],1)
        self.assertAlmostEqual(r["bounded_recovery"]["full"],1)
        with self.assertRaises(ValueError):metric_report(500,1000,{**v,"joint":501},100)
    def test_earlier_layer_and_raw_interaction(self):
        a=[60]*30;b=a.copy();b[0]=100;b[3]=25
        p=mixed0_design(a,b,"mixed")
        self.assertEqual(p["selected"],[0,3])
        self.assertEqual(patch(a,p["deltas"]["full"],30),b)
        self.assertEqual(patch(b,negate(p["deltas"]["full"]),30),a)
        self.assertIn("matched",p["deltas"])
        d={"sham":0,"single_1":20,"single_2":30,"joint":70,"full":100}
        r=metric_report(100,200,d,100,expect_affine=False)
        self.assertEqual(r["raw_interaction"],20)
        with self.assertRaises(ValueError):metric_report(100,200,d,100)
    def test_zero_denominator_and_no_fake_restoration(self):
        v={"sham":0,"single_1":20,"single_2":-20,"joint":0,"full":0}
        r=metric_report(100,100,v,1)
        self.assertIsNone(r["raw_recovery"]["full"])
        self.assertIsNone(r["bounded_recovery"]["full"])
if __name__=="__main__":unittest.main()
