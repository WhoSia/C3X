import unittest
import chess
from c3x_specificity_cohort import select, game_records

def row(i,event="x",rank=None):
    return {"game_hash":str(i),"fen4":str(i),"event":event,
            "rank":str(i) if rank is None else rank,"ordinal":i}

class CohortTests(unittest.TestCase):
    def test_determinism_event_cap_and_duplicates(self):
        rows=[row(1),row(2),row(3),row(4,"y"),row(5,"z"),row(1)]
        a=select(rows,4)
        self.assertEqual(a,select(list(reversed(rows)),4))
        self.assertEqual([r["ordinal"] for r in a],[1,2,4,5])
        with self.assertRaises(ValueError):select(rows,5)
    def test_reject_unfinished_or_out_of_period(self):
        template='[Event "Test"]\n[Date "%s"]\n[Result "%s"]\n\n1. e4 e5 %s\n'
        self.assertEqual(list(game_records(template%("2026.11.25","*","*"))),[])
        self.assertEqual(list(game_records(template%("2026.11.23","1-0","1-0"))),[])
    def test_position_dedup(self):
        a,b,c=row(1,"a"),row(2,"b"),row(3,"c")
        b["fen4"]=a["fen4"]
        self.assertEqual([r["ordinal"] for r in select([a,b,c],2)],[1,3])

if __name__=="__main__":unittest.main()
