"""Opt-in bounded research use cases; no LLM or external I/O.

The request names two legal candidate moves. Both are validated before an
engine is acquired. The response is finite one-PV evidence, not an engine
preference or a strategic correctness certification.
"""
import json
import chess
from c3x_request_contracts import assistant_request
from c3x_assistant import search, policy_check
from c3x_focused_probe import execute_probe
from c3x_post_reply_probe import post_reply_probe
from c3x_adaptive_acquisition import AcquisitionPolicy, acquire
from c3x_effect_trajectory import trajectory
from c3x_policy_effect_bounds import uniform, rank_policy, coverage, event_set, effect_bounds, difference, validate_policy
from c3x_policy_sensitivity import compare_family

POLICY=AcquisitionPolicy()
SCREEN_NODES=40000
MAX_REPLIES=4

def contrast_request(raw):
    if not isinstance(raw,bytes) or len(raw)>32768:
        raise ValueError("RESEARCH_REQUEST_SIZE")
    data=json.loads(raw.decode("utf-8"))
    required={"fen","candidate_a","candidate_b"}
    if not isinstance(data,dict) or not required<=set(data) or set(data)-(required|{"history","elo"}):
        raise ValueError("RESEARCH_FIELDS")
    req,board=assistant_request(json.dumps({k:v for k,v in data.items() if k in ("fen","history","elo")}).encode())
    moves=[]
    for key in ("candidate_a","candidate_b"):
        u=data[key]
        if not isinstance(u,str) or len(u) not in (4,5):
            raise ValueError("RESEARCH_CANDIDATE")
        m=chess.Move.from_uci(u)
        if m not in board.legal_moves:
            raise ValueError("RESEARCH_ILLEGAL_CANDIDATE")
        child=board.copy(stack=True);child.push(m)
        if child.is_game_over(claim_draw=False):
            raise ValueError("RESEARCH_TERMINAL_CANDIDATE")
        moves.append(m)
    if moves[0]==moves[1]:
        raise ValueError("RESEARCH_DUPLICATE_CANDIDATE")
    return req,board,*moves

def adaptive_probe(board,child,candidate,reply,engine):
    # Explicit terminal pair detection avoids a meaningless suffix retry.
    after=child.copy(stack=True);after.push(reply)
    outcome=after.outcome(claim_draw=False)
    def forced(n):
        p=execute_probe(board,child,candidate,reply,n,engine)
        p["terminal"]=None if outcome is None else {"result":outcome.result(),"termination":outcome.termination.name}
        p["scope"]["mate_distance_origin"]="after_candidate"
        return p
    return acquire(POLICY,forced,lambda n:post_reply_probe(board,child,candidate,reply,n,engine))

def compare_branches(a,b):
    events=sorted(event_set(a["observations"])|event_set(b["observations"]))
    comparisons={}
    if set(a["policies"])!=set(b["policies"]):
        raise ValueError("RESEARCH_POLICY_SCOPE")
    for name,pa in a["policies"].items():
        pb=b["policies"][name]
        rows=[]
        for metric,sign in events:
            x=effect_bounds(pa,a["observations"],(metric,sign))
            y=effect_bounds(pb,b["observations"],(metric,sign))
            rows.append({"metric":metric,"direction":sign,"a":x,"b":y,"difference":difference(x,y)})
        comparisons[name]={"a_coverage":coverage(pa,a["observations"]),
                           "b_coverage":coverage(pb,b["observations"]),"events":rows}
    return comparisons

def policy_contrast(board,a,b,engine,human_policies=None,elo=1800):
    # A single configured human policy per candidate. Never silently replace
    # a failed model call with a differently named probability distribution.
    branches=[];calls=reported=requested=0
    for i,m in enumerate((a,b)):
        child=board.copy(stack=True);child.push(m)
        legal=sorted(x.uci() for x in child.legal_moves)
        if child.is_game_over(claim_draw=False):
            raise ValueError("RESEARCH_TERMINAL_CANDIDATE")
        screen,n=search(engine,child,SCREEN_NODES,2)
        calls+=1;reported+=n;requested+=SCREEN_NODES
        order=[r["uci"] for r in screen]
        policies={"uniform_full":uniform(legal),"engine_rank_conditional":rank_policy(order)}
        menu=list(order)
        if human_policies is not None:
            p=human_policies[i]
            human_order=policy_check(child,p)
            validate_policy(p)
            policies["human_"+str(elo)]=p
            menu=list(dict.fromkeys(menu+human_order[:2]))
        if len(menu)>MAX_REPLIES:
            raise ValueError("RESEARCH_MENU_CAP")
        branch={"uci":m.uci(),"san":board.san(m),"legal_replies":len(legal),
                "screen":screen,"policies":policies,"observations":{},"paths":[]}
        for u in menu:
            result=adaptive_probe(board,child,m,chess.Move.from_uci(u),engine)
            calls+=result["engine_calls"];reported+=result["reported_nodes"];requested+=result["requested_nodes"]
            t=trajectory(board,result["receipt"]["line"]["uci"],8)
            branch["observations"][u]=t
            branch["paths"].append({"reply":u,"acquisition":result})
        branches.append(branch)
    comparisons=compare_branches(*branches)
    ceiling=2*SCREEN_NODES+2*MAX_REPLIES*POLICY.ceiling
    if requested>ceiling:
        raise RuntimeError("RESEARCH_BUDGET")
    return {"schema":"c3x-policy-contrast-v1","fen":board.fen(en_passant="fen"),
            "branches":branches,"comparisons":comparisons,
            "sensitivity":compare_family(comparisons,list(comparisons)),
            "engine_calls":calls,"reported_nodes":reported,"requested_nodes":requested,
            "requested_ceiling":ceiling,
            "scope":{"horizon":8,"one_selected_pv_per_reply":True,"score_pov":"root_side_to_move",
                     "engine_rank_is_conditional_synthetic_policy":True,"human_policy_is_model_estimate":human_policies is not None,
                     "causal_explanation_validated":False,"learner_transfer_validated":False,
                     "requested_nodes_are_not_hard_cap":True}}
