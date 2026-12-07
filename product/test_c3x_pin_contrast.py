import unittest
import chess
from c3x_pin_contrast import contrasts
class PinContrastTests(unittest.TestCase):
    def test_new_pin_and_legal_knight_control(self):
        b=chess.Board("4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        rows=contrasts(b)
        r=next(x for x in rows if x["pin"]=="c4b5" and x["control"]=="c4d3")
        self.assertEqual(r["target"],"d7")
        self.assertGreater(r["target_legal_loss"],0)
        self.assertEqual(b.fen(),"4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        for x in rows:
            self.assertEqual(x["pin"][:2],x["control"][:2])
            self.assertNotEqual(x["pin"],x["control"])
    def test_initial_no_pins(self):
        self.assertEqual(contrasts(chess.Board()),[])
if __name__=="__main__":unittest.main()
