"""Bounded two-stage evidence acquisition, independent of an LLM.

Node limits are requests, not hard limits on reported engine work.
Never join incompatible PVs or transfer a score across search roots.
"""
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class AcquisitionPolicy:
    horizon: int = 8
    first_nodes: int = 40000
    retry_nodes: int = 40000

    def __post_init__(self):
        if type(self.horizon) is not int or not 4<=self.horizon<=8 or self.horizon%2:
            raise ValueError("ACQUISITION_HORIZON")
        if any(type(n) is not int or n<=0 for n in (self.first_nodes,self.retry_nodes)):
            raise ValueError("ACQUISITION_NODES")

    @property
    def ceiling(self):
        return self.first_nodes+self.retry_nodes

def acquire(policy: AcquisitionPolicy, forced: Callable, suffix: Callable):
    """Execute first search; retry only a short nonterminal continuation.
    Both callbacks must already be bound to the same validated candidate/reply.
    """
    def checked(callback,n):
        p=callback(n)
        if p["nodes_requested"]!=n or len(p["line"]["uci"])<2 or p["engine_calls"] not in (0,1) or p["reported_nodes"]<0:
            raise ValueError("ACQUISITION_RECEIPT")
        return p
    first=checked(forced,policy.first_nodes)
    attempts=[{"method":"forced","receipt":first}]
    def size(p):return len(p["line"]["uci"])
    if size(first)<policy.horizon and first.get("terminal") is None:
        second=checked(suffix,policy.retry_nodes)
        if second["line"]["uci"][:2]!=first["line"]["uci"][:2]:
            raise ValueError("ACQUISITION_PAIR_MISMATCH")
        attempts.append({"method":"post_pair","receipt":second})
    # A full first path is always preserved. On retry prefer a longer path;
    # ties preserve first. The chosen receipt owns its own score.
    selected=max(range(len(attempts)),key=lambda i:size(attempts[i]["receipt"]))
    chosen=attempts[selected]["receipt"]
    return {"selected":selected,"method":attempts[selected]["method"],
            "complete":size(chosen)>=policy.horizon,
            "attempts":attempts,"receipt":chosen,
            "requested_nodes":sum(a["receipt"]["nodes_requested"] for a in attempts),
            "requested_ceiling":policy.ceiling,
            "reported_nodes":sum(a["receipt"]["reported_nodes"] for a in attempts),
            "engine_calls":sum(a["receipt"]["engine_calls"] for a in attempts)}
