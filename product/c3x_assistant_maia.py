"""Optional pinned Maia3 CPU policy for the interactive assistant."""
import hashlib
from pathlib import Path
from threading import Lock
from c3x_human_contrast import full_policy
MODEL_SHA="ba14208b2992d85502f5fb501934abf6aaaeb355e9f3fdf90e326911f562524f"
class MaiaPolicy:
    def __init__(self,checkpoint):
        p=Path(checkpoint).expanduser().resolve()
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=MODEL_SHA:
            raise ValueError("ASSISTANT_MAIA_CHECKPOINT_IDENTITY")
        from maia3.uci import Maia3UCIEngine,parse_args
        import torch
        torch.set_num_threads(1)
        self._model=Maia3UCIEngine(parse_args(["--model","maia3-5m","--checkpoint-path",str(p),"--device","cpu","--no-use-amp","--use-uci-history","--temperature","0"]))
        self._model.ensure_model_loaded()
        self._lock=Lock()
    def __call__(self,b,elo):
        if elo not in (1200,1800,2400):raise ValueError("ASSISTANT_ELO")
        with self._lock:
            cmd="position fen "+b.root().fen()
            if b.move_stack:cmd+=" moves "+" ".join(m.uci() for m in b.move_stack)
            m=self._model;m.cmd_position(cmd)
            if m.board.fen()!=b.fen() or list(m.board.move_stack)!=list(b.move_stack):raise ValueError("ASSISTANT_MAIA_HISTORY")
            m.multipv=b.legal_moves.count();m.self_elo=m.oppo_elo=elo
            _,items=m.score_moves()
            return full_policy(b,items)
