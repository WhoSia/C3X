"""Exact mass accounting for a finite conditional policy tree.

This module handles multiple downstream choices without pretending that a
single PV represents their distribution. Unexpanded frontier mass is unknown.
Internal nodes use conditional probabilities, never global path weights.
"""
from dataclasses import dataclass
import math
from c3x_policy_effect_bounds import validate_policy

@dataclass(frozen=True)
class Leaf:
    # True/False means observed event; None means unresolved/short/frontier.
    event: bool | None

@dataclass(frozen=True)
class Branch:
    probabilities: dict
    children: dict

def tree_bounds(root, *, max_depth=8, max_nodes=4096):
    if type(max_depth) is not int or max_depth<0 or type(max_nodes) is not int or max_nodes<1:
        raise ValueError("TREE_LIMIT")
    count=0
    def visit(node,depth):
        nonlocal count
        count+=1
        if count>max_nodes or depth>max_depth:
            raise ValueError("TREE_LIMIT")
        if isinstance(node,Leaf):
            if node.event is True:return (1.,0.,0.)
            if node.event is False:return (0.,1.,0.)
            if node.event is None:return (0.,0.,1.)
            raise ValueError("TREE_EVENT")
        if not isinstance(node,Branch):raise ValueError("TREE_NODE")
        validate_policy(node.probabilities)
        if not set(node.children)<=set(node.probabilities):
            raise ValueError("TREE_SCOPE")
        terms=[[],[],[]]
        for move,p in node.probabilities.items():
            if move in node.children:
                vals=visit(node.children[move],depth+1)
            else:
                vals=(0.,0.,1.)
            for j,v in enumerate(vals):terms[j].append(p*v)
        return tuple(math.fsum(t) for t in terms)
    h,m,u=visit(root,0)
    if abs(h+m+u-1)>1e-5:raise ValueError("TREE_MASS")
    return {"lower":min(1,h),"upper":min(1,h+u),"observed_hit_mass":h,
            "observed_absent_mass":m,"unresolved_mass":u,"visited_nodes":count,
            "scope":"finite specified conditional policy tree; no claim beyond observed event leaves"}
