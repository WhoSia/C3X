import unittest
from c3x_contrast_profiles import contrast_profiles

def p(reply,d=None,short=False,same=True):
    effects=[] if d is None else [{"metric":"own.center_attacks","direction":d,"same_material_balance":same}]
    return {"reply":reply,"contrast":{"status":"SHORT" if short else "COMPLETE","effects":effects}}

class ContrastProfilesTests(unittest.TestCase):
    def test_unanimous_sample_only(self):
        r=contrast_profiles([p("a",1),p("b",1)])["profiles"][0]
        self.assertEqual(r["status"],"UNANIMOUS_OBSERVED")
        self.assertEqual(r["support"],["a","b"])
    def test_opposite_neutral_and_censored(self):
        r=contrast_profiles([p("a",1),p("b",-1),p("c"),p("d",short=True),p("e",1,same=False)])
        row=next(x for x in r["profiles"] if x["direction"]==1)
        self.assertEqual(row["status"],"MIXED_DIRECTION")
        self.assertEqual(row["support"],["a","e"])
        self.assertEqual(row["opposite"],["b"])
        self.assertEqual(row["neutral_or_inconsistent"],["c"])
        self.assertEqual(row["short"],["d"])
        self.assertEqual(row["same_material_support"],["a"])
    def test_short_prevents_unanimity(self):
        r=contrast_profiles([p("a",1),p("b",1),p("c",short=True)])
        self.assertEqual(r["profiles"][0]["status"],"PARTIAL_OBSERVED")
    def test_duplicates_and_invalid_short(self):
        for pairs in ([p("a"),p("a")],[p("a",1,short=True)]):
            with self.assertRaises(ValueError):contrast_profiles(pairs)

if __name__=="__main__":unittest.main()
