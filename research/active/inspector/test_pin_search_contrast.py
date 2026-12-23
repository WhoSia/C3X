import unittest
from pin_search_contrast import summarize


class PinSearch(unittest.TestCase):
    def test_strata_and_sign(self):
        d=summarize([dict(immobile=True,static=-4,search=-20,placebo=10),
                     dict(immobile=False,static=3,search=-1,placebo=-2)])
        self.assertEqual(d["all"]["sign_agreement"],.5)
        self.assertEqual(d["all"]["search_placebo_abs_cp"],6)
        self.assertEqual(d["immobile"]["n"],1)

    def test_empty(self):
        self.assertEqual(summarize([])["all"],{"n":0})
