import unittest
from c3x_matched_effects import paired_effects,summarize_pairs,score_gap

def path(last=(2,2),material=(0,0),complete=True,root=0):
    return {"horizon":8,"complete":complete,"checkpoints":[
        {"ply":0,"values":{"own.center_attacks":root,"material_balance":0}},
        {"ply":6,"values":{"own.center_attacks":last[0],"material_balance":material[0]}},
        {"ply":8,"values":{"own.center_attacks":last[1],"material_balance":material[1]}}]}

class MatchedEffectsTests(unittest.TestCase):
    def test_effect_direction_and_parity(self):
        r=paired_effects(path((3,3)),path((1,2)))
        self.assertEqual(r["effects"],[{"metric":"own.center_attacks","direction":1,"deltas":[2,1],"same_material_balance":True}])
        self.assertEqual(paired_effects(path((3,1)),path((1,2)))["effects"],[])
    def test_short_and_root_mismatch(self):
        self.assertEqual(paired_effects(path(complete=False),path())["status"],"SHORT")
        with self.assertRaises(ValueError):paired_effects(path(),path(root=1))
    def test_recurrence_and_material(self):
        c=paired_effects(path((3,3),(100,100)),path((1,2)))
        self.assertFalse(c["effects"][0]["same_material_balance"])
        self.assertEqual(len(summarize_pairs([{"reply":"a","contrast":c},{"reply":"b","contrast":c}])["recurring"]),2)
        with self.assertRaises(ValueError):summarize_pairs([{"reply":"a","contrast":c}]*2)
    def test_score_bound(self):
        a={"cp":80,"mate":None,"bound":"none"}
        b={"cp":30,"mate":None,"bound":"none"}
        self.assertEqual(score_gap(a,b),50)
        self.assertIsNone(score_gap(a,{**b,"bound":"upper"}))

if __name__=="__main__":unittest.main()
