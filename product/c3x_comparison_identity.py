"""Immutable comparison identity and evidence assembly for C3X product.

Identity is a scope contract, not cryptographic authenticity of local storage.
Pure chess math remains in the existing domain modules.
"""
from dataclasses import dataclass
import chess
from c3x_explain_two_moves import verify_board_and_pair

@dataclass(frozen=True)
class ComparisonIdentity:
    fen: str
    origin_fen: str
    history: tuple[str,...]
    pair: tuple[str,str]

    @classmethod
    def from_board(cls,board,ua,ub):
        b,a,c=verify_board_and_pair(board,ua,ub)
        return cls(b.fen(en_passant="fen"),b.root().fen(en_passant="fen"),
                   tuple(m.uci() for m in b.move_stack),(a.uci(),c.uci()))

    def payload(self):
        return {"schema":"c3x-comparison-identity-v1","fen":self.fen,
                "origin_fen":self.origin_fen,"history_uci":list(self.history),"pair":list(self.pair)}

    def validate(self,board):
        if self!=ComparisonIdentity.from_board(board,*self.pair):
            raise ValueError("P18_COMPARISON_IDENTITY")
        return True

    def check_engine_report(self,report):
        if (report.get("input_fen")!=self.fen or report.get("input_history_ply_count")!=len(self.history)
            or tuple(r.get("move_uci") for r in report.get("root_candidates",[]))!=self.pair):
            raise ValueError("P18_ENGINE_SCOPE")
        return True

    def check_narrative(self,narrative):
        if tuple(r.get("uci") for r in narrative.get("roots",[]))!=self.pair:
            raise ValueError("P18_NARRATIVE_SCOPE")
        return True

    def check_plan_roots(self,roots):
        if tuple(r.get("uci") for r in roots)!=self.pair:
            raise ValueError("P18_PLAN_SCOPE")
        for r in roots:
            for receipt in r.get("local_certificates",[]):
                c=receipt.get("certificate")
                if c is None:continue
                if (c.get("root_fen")!=self.fen or c.get("history_origin_fen")!=self.origin_fen
                    or tuple(c.get("history_uci",[]))!=self.history or c.get("trace_uci",[None])[0]!=r["uci"]):
                    raise ValueError("P18_CERTIFICATE_SCOPE")
        return True

@dataclass(frozen=True)
class EvidenceReceipt:
    identity: ComparisonIdentity
    kind: str
    scope: str

    def payload(self):
        return {"schema":"c3x-evidence-receipt-v1","identity":self.identity.payload(),
                "kind":self.kind,"scope":self.scope,
                "causal_preference_proven":False,"learner_utility_validated":False}
