import unittest
import chess
from c3x_pin_reply_identity import reply_identity
class PinReplyTests(unittest.TestCase):
    def test_legal_sets_and_release(self):
        b=chess.Board("4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        x=reply_identity(b,"c4b5","c4d3","d7")
        self.assertTrue(x["target_moves_lost"])
        self.assertTrue(x["pin_released_after_reply"])
        self.assertEqual(x["other_count_delta"],len(x["other_moves_gained"])-len(x["other_moves_lost"]))
        self.assertEqual(x["other_symmetric_difference"],len(x["other_moves_gained"])+len(x["other_moves_lost"]))
        self.assertEqual(b.fen(),"4k3/3n4/8/8/2B5/8/8/4K3 w - - 0 1")
        with self.assertRaises(ValueError):reply_identity(b,"c4d3","c4b5","d7")
if __name__=="__main__":unittest.main()
