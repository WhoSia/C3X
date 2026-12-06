import unittest
from c3x_mass_scheduler import mass_schedule

class MassSchedulerTests(unittest.TestCase):
    def test_global_and_balanced(self):
        b={"A":{"available":["a","b"],"policies":{"p":{"a":.55,"b":.4,"c":.05}}},
           "B":{"available":["d","e"],"policies":{"p":{"d":.35,"e":.25,"f":.4}}}}
        self.assertEqual([(r["branch"],r["reply"]) for r in mass_schedule(b,{"p":1},2)],
                         [("A","a"),("A","b")])
        self.assertEqual([(r["branch"],r["reply"]) for r in mass_schedule(b,{"p":1},2,balanced=True)],
                         [("A","a"),("B","d")])
    def test_mixture_and_scope(self):
        b={"A":{"available":["a","b"],"policies":{"p":{"a":.8,"b":.2},"q":{"a":.1,"b":.9}}}}
        self.assertEqual(mass_schedule(b,{"p":.5,"q":.5},1)[0]["reply"],"b")
        self.assertEqual(mass_schedule(b,{"p":1},0),[])
        b["A"]["available"].append("x")
        with self.assertRaises(ValueError):mass_schedule(b,{"p":1},1)
    def test_budget_exceed_pool_is_bounded(self):
        b={"A":{"available":["a"],"policies":{"p":{"a":1}}}}
        self.assertEqual(len(mass_schedule(b,{"p":1},3)),1)

if __name__=="__main__":unittest.main()
