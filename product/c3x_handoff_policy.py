"""Paired partial identification for skill-conditioned policy handoffs.

At own decision nodes, choose the fixed senior move with probability 1-rate
and the junior policy with probability rate. Other nodes retain their fixed
conditional policy. Both worlds share the same history-specific leaf event.
Missing children are unresolved frontiers, not observed failures.
"""
from dataclasses import dataclass
from math import fsum, isfinite

from c3x_recursive_policy_bounds import Branch, Leaf
from c3x_policy_effect_bounds import validate_policy


@dataclass(frozen=True)
class Handoff:
    senior: str
    junior: dict
    children: dict


def handoff_bounds(root, rate, *, max_depth=8, max_nodes=4096):
    if type(rate) not in (float, int) or not isfinite(rate) or not 0 <= rate <= 1:
        raise ValueError("HANDOFF_RATE")
    if type(max_depth) is not int or max_depth < 0 or type(max_nodes) is not int or max_nodes < 1:
        raise ValueError("HANDOFF_LIMIT")
    leaves = []
    count = 0

    def policy(p):
        validate_policy(p)
        # Correct only the numerical mass drift already accepted by validation.
        total = fsum(p.values())
        return {u: v/total for u, v in p.items()}

    def visit(node, depth, senior_mass, mixed_mass):
        nonlocal count
        count += 1
        if count > max_nodes or depth > max_depth:
            raise ValueError("HANDOFF_LIMIT")
        if isinstance(node, Leaf):
            if node.event is not None and type(node.event) is not bool:
                raise ValueError("HANDOFF_EVENT")
            leaves.append((senior_mass, mixed_mass, node.event))
            return
        if isinstance(node, Handoff):
            p = policy(node.junior)
            if node.senior not in p:
                raise ValueError("HANDOFF_SENIOR_SCOPE")
            a = {u: float(u == node.senior) for u in p}
            b = {u: (1-rate)*a[u] + rate*p[u] for u in p}
        elif isinstance(node, Branch):
            a = b = policy(node.probabilities)
        else:
            raise ValueError("HANDOFF_NODE")
        if not set(node.children) <= set(a):
            raise ValueError("HANDOFF_CHILD_SCOPE")
        for u in a:
            visit(node.children.get(u, Leaf(None)), depth+1,
                  senior_mass*a[u], mixed_mass*b[u])

    visit(root, 0, 1., 1.)
    if any(abs(fsum(r[i] for r in leaves)-1) > 1e-5 for i in (0, 1)):
        raise ValueError("HANDOFF_MASS")

    def marginal(i):
        hit = fsum(r[i] for r in leaves if r[2] is True)
        unknown = fsum(r[i] for r in leaves if r[2] is None)
        return {"lower": min(1., hit), "upper": min(1., hit+unknown), "unknown_mass": min(1., unknown)}

    fixed = fsum(b-a for a,b,e in leaves if e is True)
    unknown = [b-a for a,b,e in leaves if e is None]
    lo = fixed + fsum(min(0., d) for d in unknown)
    hi = fixed + fsum(max(0., d) for d in unknown)
    return {"rate": rate, "senior": marginal(0), "mixed": marginal(1),
            "mixed_minus_senior": {"lower": max(-1., lo), "upper": min(1., hi)},
            "visited_nodes": count, "leaf_count": len(leaves),
            "scope": "shared fixed finite tree and event; not measured human learning or minimax"}
