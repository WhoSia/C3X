import unittest

import silent_refutations as S


class SilentRefutationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = S.load()
        cls.reask = S.load(S.REASK)["rows"]
        cls.rows = cls.doc["rows"]
        cls.got = S.counts(cls.rows, cls.reask)

    def test_the_rows_reproduce_the_after_reading_column(self):
        c = self.got
        self.assertEqual((c["rows"], c["after_reading"], c["old"], c["others"]), (120, 113, 18, 95))
        self.assertEqual(c["answered"], 53)
        self.assertEqual(c["kinds"], {"NEXT": 39, "None": 36, "TAKES": 13, "THREAT": 25})
        self.assertEqual((c["silent"], c["silent_none"], c["silent_takes"]), (42, 33, 9))

    def test_the_second_engine_confirmations_of_the_report(self):
        self.assertEqual(self.got["second_17_1"], {"THREAT_NEXT": [51, 61], "TAKES": [10, 13]})

    def test_what_the_42_are(self):
        c = self.got
        self.assertEqual(c["x_kind"], {"QUIET_PIECE": 18, "CAPTURE": 14, "PAWN": 6, "KING": 3, "CHECK": 1})
        self.assertEqual((c["ending_no_queens"], c["trade"]), (17, 7))
        self.assertEqual(c["tried"], {"threat": 24, "next": 22, "none": 2})

    def test_asked_again_in_17_1(self):
        c = self.got["in_17_1"]
        self.assertEqual(c["ALL"], {"kind17": {"MISTAKE": 41, "INACCURACY": 1},
                                    "purpose": {"None": 28, "NEXT": 5, "THREAT": 6, "TAKES": 3}})
        self.assertEqual(c["SAME_X"], {"kind17": {"MISTAKE": 24},
                                       "purpose": {"None": 17, "THREAT": 2, "TAKES": 3, "NEXT": 2}})
        self.assertEqual(c["OTHER_X"], {"kind17": {"MISTAKE": 17, "INACCURACY": 1},
                                        "purpose": {"None": 11, "NEXT": 3, "THREAT": 4}})

    def test_every_reask_row_belongs_to_a_silent_refutation(self):
        sil = S.silent(S.after_reading(self.rows))
        self.assertEqual(len(sil), len(self.reask))
        for r, a in zip(sil, self.reask):
            self.assertEqual(a["sf16_kind"], r["ask"]["purpose"]["kind"])
            self.assertFalse(r["ask"]["old"])
            self.assertIn(r["ask"]["purpose"]["kind"], (None, "TAKES"))


if __name__ == "__main__":
    unittest.main()
