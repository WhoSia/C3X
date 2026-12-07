import json,unittest
from contextlib import contextmanager
import chess
from c3x_game_study import study_request,study_game,comparable_gap
from c3x_study_plan import study_plan
from c3x_analysis_application import AnalysisApplication
from c3x_harness import ChessStudyHarness
from test_c3x_assistant import Engine

PGN="[Result \"0-1\"]\n\n1. f3 e5 2. g4 Qh4# 0-1"

class PlanEngine(Engine):
    def analyse(self,b,limit,multipv=None,**kw):
        rows=super().analyse(b,limit,multipv=1 if multipv is None else multipv,**kw)
        return rows[0] if multipv is None else rows

class Sessions:
    def __init__(self):self.opens=0
    @contextmanager
    def session(self):
        self.opens+=1
        yield PlanEngine(),{"engine_name":"fixture"}

class GameStudyTests(unittest.TestCase):
    def test_side_history_and_budget(self):
        s=Sessions();h=ChessStudyHarness(AnalysisApplication(s))
        r=h.study_game(PGN,"white",1)
        self.assertEqual(r["summary"]["plies"],4)
        self.assertEqual(r["summary"]["selected_side_plies"],2)
        self.assertEqual([x["status"] for x in r["timeline"] if x["side_to_move"]=="black"],["SIDE_NOT_SELECTED"]*2)
        self.assertEqual(len(r["lessons"]),1)
        for l in r["lessons"]:
            b=chess.Board()
            for u in l["history"]:b.push_uci(u)
            self.assertEqual(b.fen(en_passant="fen"),l["fen"])
            self.assertEqual(l["detail"]["candidates"][0]["uci"],r["timeline"][l["ply"]-1]["played_uci"])
            self.assertTrue(l["evidence_id"].startswith("sha256:"))
        self.assertEqual(r["coaching"]["lesson_count"],len(r["lessons"]))
        index=r["coaching"]["lesson_index"][0]
        self.assertEqual(index["next_study"][0]["arguments"]["history"],r["lessons"][0]["history"])
        self.assertEqual(index["next_study"][0]["tool"],"study_plan")
        self.assertLessEqual(r["requested_ceiling"],220000)
        self.assertEqual(s.opens,1)
    def test_invalid_before_engine(self):
        s=Sessions();h=ChessStudyHarness(AnalysisApplication(s))
        for pgn,side,n in (("1. e4 *","both",3),(PGN,"bad",3),(PGN,"both",7)):
            with self.assertRaises(ValueError):h.study_game(pgn,side,n)
        with self.assertRaises(ValueError):h.study_plan(chess.STARTING_FEN,"e2e5")
        self.assertEqual(s.opens,0)
    def test_score_gate(self):
        a={"cp":10,"mate":None,"bound":"none","depth":8}
        self.assertEqual(comparable_gap(a,{**a,"cp":50}),40)
        self.assertIsNone(comparable_gap(a,{**a,"depth":9}))
        self.assertIsNone(comparable_gap(a,{**a,"bound":"lower"}))
    def test_plan_tree_and_terminal(self):
        h=ChessStudyHarness(AnalysisApplication(Sessions()))
        r=h.study_plan(chess.STARTING_FEN,"e2e4")
        self.assertEqual(r["engine_calls"],9)
        self.assertEqual(len(r["paths"]),4)
        for p in r["paths"]:
            self.assertEqual(len(p["line"]["uci"]),5)
            self.assertEqual(p["line"]["uci"][0],"e2e4")
        self.assertEqual(len(r["coverage"]),3)
        b=chess.Board()
        for u in ("f2f3","e7e5","g2g4"):b.push_uci(u)
        x=h.study_plan(b.fen(en_passant="fen"),"d8h4",["f2f3","e7e5","g2g4"])
        self.assertEqual(x["engine_calls"],0)
        self.assertTrue(x["paths"][0]["terminal"])
        self.assertEqual(x["paths"][0]["result"],"0-1")
if __name__=="__main__":unittest.main()
