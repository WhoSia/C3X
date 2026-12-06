import unittest
import chess
from native_c3x_specificity_experiment import shared_menu,random_foil

class SpecificityExperimentTests(unittest.TestCase):
    def test_shared_menu_only_common(self):
        legal=[{"a","b","c","d"},{"a","b","d","e"},{"b","c","d"}]
        ranks=[["a","b","c"],["e","b"],["d","b"]]
        self.assertEqual(shared_menu(legal,ranks,"seed"),["b","d"])
    def test_random_foil_excludes_and_repeats(self):
        b=chess.Board()
        a=random_foil(b,{"e2e4","d2d4"},"fixed")
        self.assertIn(chess.Move.from_uci(a),b.legal_moves)
        self.assertNotIn(a,{"e2e4","d2d4"})
        self.assertEqual(a,random_foil(b,{"d2d4","e2e4"},"fixed"))
        self.assertIsNone(random_foil(b,{m.uci() for m in b.legal_moves},"fixed"))

if __name__=="__main__":unittest.main()
