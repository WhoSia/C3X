"""Independent feature-set delta accumulator for SF16 reference analysis.

Models signed SIMD lane arithmetic, not native cache scheduling. Parameter
arrays are fixed for the lifetime of the model. No network acquisition here.
"""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class State:
    owner: object
    active: tuple
    lanes: np.ndarray
    psqt: np.ndarray


class AccumulatorModel:
    def __init__(self, bias, weights, psqt):
        if (bias.ndim != 1 or weights.ndim != 2 or psqt.ndim != 2 or
                weights.shape[1] != len(bias) or psqt.shape != (len(weights), 8) or
                bias.dtype != np.int16 or weights.dtype != np.int16 or psqt.dtype != np.int32):
            raise ValueError('ACCUMULATOR_PARAMETERS')
        self.bias, self.weights, self.psqt = bias, weights, psqt
        self._owner = object()

    def _indices(self, active):
        raw = tuple(active)
        if (any(type(i) is not int or not 0 <= i < len(self.weights) for i in raw) or
                len(set(raw)) != len(raw)):
            raise ValueError('ACCUMULATOR_INDICES')
        return tuple(sorted(raw))

    def _sum(self, matrix, ids):
        return matrix[list(ids)].sum(axis=0, dtype=np.int64)

    def _state(self, ids, lanes, psqt):
        a, p = lanes.astype(np.int16), psqt.astype(np.int32)
        a.setflags(write=False); p.setflags(write=False)
        return State(self._owner, ids, a, p)

    def refresh(self, active):
        ids = self._indices(active)
        return self._state(ids, self.bias.astype(np.int64)+self._sum(self.weights, ids),
                           self._sum(self.psqt, ids))

    def advance(self, previous, active, *, own_king_moved=False):
        if not isinstance(previous, State) or previous.owner is not self._owner:
            raise ValueError('ACCUMULATOR_MODEL_IDENTITY')
        if type(own_king_moved) is not bool:
            raise ValueError('ACCUMULATOR_REFRESH_FLAG')
        ids = self._indices(active)
        removed = tuple(sorted(set(previous.active)-set(ids)))
        added = tuple(sorted(set(ids)-set(previous.active)))
        if own_king_moved:
            state, mode = self.refresh(ids), 'KING_REFRESH'
        else:
            state = self._state(ids, previous.lanes.astype(np.int64)-self._sum(self.weights,removed)+self._sum(self.weights,added),
                                previous.psqt.astype(np.int64)-self._sum(self.psqt,removed)+self._sum(self.psqt,added))
            mode = 'FEATURE_DELTA'
        return state, {'mode':mode,'removed':removed,'added':added}


def readout(own, other, bucket):
    if (own.owner is not other.owner or own.lanes.shape != (1536,) or
            other.lanes.shape != (1536,) or type(bucket) is not int or not 0 <= bucket < 8):
        raise ValueError('ACCUMULATOR_READOUT')
    parts = []
    for state in (own,other):
        a = np.clip(state.lanes.astype(np.int64),0,127)
        parts.append(a[:768]*a[768:]//128)
    gap = int(own.psqt[bucket])-int(other.psqt[bucket])
    if not -2**31 <= gap < 2**31:
        raise ValueError('ACCUMULATOR_PSQT_GAP')
    return {'bucket':bucket,'transform':np.concatenate(parts).tolist(),
            'psqt':(1 if gap >= 0 else -1)*(abs(gap)//2)}


def audit_edge(model, root, child, indices):
    """Replay a legal root/child edge via the existing HalfKA index provider.

    Compare both accumulators and all eight PSQT lanes with full refresh;
    caller supplies board objects and exact index provider. No cache timing.

    Evidence scope: INTERNAL CONSISTENCY ONLY. Delta and refresh read the same
    index provider and wrap mod 2**16, so they agree for any index function,
    including wrong ones (Claude audit 2026-12-16: four index mutants passed
    2536/2536 edges). Index correctness evidence lives in
    test_nnue_index_cpp.py; native correctness only in NATIVE_PARITY.
    """
    states, evidence = {}, {}
    for perspective, king in ((1,'K'),(-1,'k')):
        old = model.refresh(indices(root,perspective))
        active = indices(child,perspective)
        current, trace = model.advance(old,active,own_king_moved=root.b.index(king)!=child.b.index(king))
        reference = model.refresh(active)
        if not (np.array_equal(current.lanes,reference.lanes) and np.array_equal(current.psqt,reference.psqt)):
            raise ValueError('ACCUMULATOR_DELTA_PARITY')
        states[perspective] = current
        evidence[str(perspective)] = trace
    own = states[child.turn]; other = states[-child.turn]
    bucket = (len(own.active)-1)//4
    return readout(own,other,bucket), evidence
