import unittest
from c3x_034_r72_candidate_admission import classify,quiet
import chess

def r(uci,cp,quiet=True,bound="none"):
    return {"uci":uci,"cp":cp,"quiet":quiet,"bound":bound}

class CandidateAdmission(unittest.TestCase):
    def test_inclusive_boundary_and_tie(self):
        for gap in (0,50):
            self.assertTrue(classify([r("a2a3",0),r("b2b3",gap)])["admitted"])
        self.assertFalse(classify([r("a2a3",0),r("b2b3",51)])["admitted"])
    def test_mate_bound_and_nonquiet(self):
        self.assertEqual(classify([r("a2a3",None,False),r("b2b3",0)])["reasons"],["NONQUIET","NONFINITE_OR_BOUND"])
        self.assertFalse(classify([r("a2a3",0,bound="lower"),r("b2b3",0)])["admitted"])
    def test_duplicate_pair(self):
        with self.assertRaises(ValueError):classify([r("a2a3",0),r("a2a3",0)])
    def test_actual_capture_and_quiet(self):
        b=chess.Board()
        self.assertTrue(quiet(b,chess.Move.from_uci("e2e4")))
        for san in ("e4","d5"):b.push_san(san)
        self.assertFalse(quiet(b,chess.Move.from_uci("e4d5")))

if __name__=="__main__":unittest.main()
