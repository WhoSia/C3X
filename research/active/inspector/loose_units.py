"""Does losing its defender lower a piece's value, and which units carry that?

Preregistered 2026-12-23 (Claude) before any evaluation on these positions.
Target: Circuits. Learner sentence at stake: "an attacked piece is worth less
to the network once its last defender steps away", as a tested effect of the
defence and not only as something that goes with loose pieces.

CONCEPT_PRICES_20261223 priced attacked undefended pieces at -100 to -190 cp,
by comparing different positions. Here one position is changed: a defender D
(knight, bishop, rook, queen) of a piece P (the same four types) makes a quiet
move, and only the defence of P may change. With V(P | D) = E(with P) - E(without P),
owner's view, layer stack of the full board,
    I = V(P | D defends P) - V(P | D does not).
What D is worth on its two squares cancels. The feature transformer is linear
in the pieces, so I is zero in the accumulators and in the piece-square output
and arises only from the products of accumulator halves onwards.

Cases. rozim/ChessData aaadf90e, PgnMentor. Cohort 1 Polugaevsky, Portisch,
Gligoric, Hort; cohort 2 Timman, Ljubojevic, Uhlmann, Andersson without games
of cohort 1 (none read by a concept study before). Standard start, >= 40
plies, one position per game, before ply 16 + h mod (plies - 16), order of
SHA-256(SEED | moves), first 6000 games. P has no defender but D in one world
and none in the other. D moves by a pseudo-legal quiet move; its king distance
to P changes by at most 1. The real position is one of the two worlds. The
attackers of P are the same set in both. All four boards are valid and the
mover is not in check. One case per kind and position, chosen by hash:
  ATTACKED    P is attacked by the enemy
  UNATTACKED  P is not attacked: defence without a threat
  FAKE        P attacked, D defends it from neither square; order by hash

Gates (failure -> HOLD): G1 network SHA-256; G2 the evaluation equals the
audited one (nnue_transformer, nnue_stacks) on 200 boards; G3 the interaction
in the accumulators is exactly 0 in every case and at most 2 raw units in the
piece-square part (rounding); G4 the 99% interval of FAKE contains 0 in both
cohorts; G5 at least 200 ATTACKED and 200 UNATTACKED cases per cohort.

Price. Mean I of the cases where the real position is defended and of those
where it is undefended, averaged with equal weight, so that a preference for
real positions cancels; 99% interval, 5000 case draws within each half.
  CAUSAL_PRICE  ATTACKED low end > 0 and mean >= 5 cp in both cohorts
  NEEDS_ATTACK  additionally ATTACKED minus UNATTACKED has low end > 0 in both
  otherwise NOT_SHOWN.

Units. The 1536 products x_j, named by the perspective of P's owner or
opponent and the index 0-767. Removing the interaction of a set S replaces, in
the board with P and the defender, x_S by x_S(P, other) + x_S(no P, defender)
- x_S(no P, other); everything downstream is recomputed. Share(S) = 1 -
mean I without S / mean I. Units are ranked by the mean loss of I when each is
removed alone, on ATTACKED cases of cohort 1 only, and judged on cohort 2.
Control: 200 random sets of the same size matched by dose (each unit replaced
by one of the 20 units nearest in mean absolute interaction outside S).
  CONCENTRATED  the first 32 units (2%) remove >= 50% on cohort 2, more than
                95% of the matched sets
  DISTRIBUTED   the first 128 remove < 50%
  otherwise INTERMEDIATE. HOLD if CAUSAL_PRICE fails.
Descriptive: share of all 1536 (the rest arises later), what the same units
remove from UNATTACKED, single piece types, share of positions with an
attacked undefended piece.

Scope: static network, no search, no advice. Units are carriers of this
interaction, not "loose-piece neurons"; that needs other concepts as well.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "product"), str(ROOT / "research/active/dynamics"), str(ROOT / "research/active/rule_state")]
import nnue_transformer as T
from harness.c3x_rule_oracle import Board
from inspector import NETWORK, require
from nnue_stacks import forward

SEED, GAMES, DRAWS, LEAST, SIZES = "C3X-loose-units-20261223", 6000, 5000, 200, (8, 32, 128, 512, 1536)
COHORTS = {"1": ("Polugaevsky", "Portisch", "Gligoric", "Hort"), "2": ("Timman", "Ljubojevic", "Uhlmann", "Andersson")}
KINDS = ("ATTACKED", "UNATTACKED", "FAKE")
CP = 100 / 328 / 16384
sha = lambda *x: int(hashlib.sha256("|".join(map(str, x)).encode()).hexdigest(), 16)


def worlds(board, key):
    """{kind: case}. A case holds four FENs: (P, defender), (P, other), and both without P."""
    import chess
    base = chess.Board(board.fen())
    base.castling_rights, base.ep_square = 0, None
    minor = [s for s, p in base.piece_map().items() if p.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)]
    pool = {k: [] for k in KINDS}

    def fine(b):
        return b.is_valid() and not b.is_check()
    if not fine(base):
        return {}
    for d in sorted(minor):
        colour, piece = base.color_at(d), base.piece_at(d)
        for to in base.attacks(d) - chess.SquareSet(base.occupied):
            moved = base.copy(stack=False)
            moved.remove_piece_at(d); moved.set_piece_at(to, piece)
            if not fine(moved):
                continue
            for p in sorted(minor):
                if p == d or base.color_at(p) != colour or abs(chess.square_distance(p, d) - chess.square_distance(p, to)) > 1:
                    continue
                g0, g1 = set(base.attackers(colour, p)), set(moved.attackers(colour, p))
                a0, a1 = set(base.attackers(not colour, p)), set(moved.attackers(not colour, p))
                if a0 != a1 or (g0, g1) not in (({d}, set()), (set(), {to}), (set(), set())):
                    continue
                kind = ("ATTACKED" if a0 else "UNATTACKED") if g0 or g1 else "FAKE" if a0 else None
                if kind:
                    pool[kind].append((d, to, p, bool(g0)))
    out = {}
    for kind, found in pool.items():
        for d, to, p, real_defended in sorted(found, key=lambda x: sha(SEED, key, kind, *x)):
            pair = [base.copy(stack=False), base.copy(stack=False)]
            pair[1].remove_piece_at(d); pair[1].set_piece_at(to, base.piece_at(d))
            first = real_defended if kind != "FAKE" else sha(SEED, key, "order") % 2 == 0
            pair = pair if first else pair[::-1]
            bare = [b.copy(stack=False) for b in pair]
            for b in bare:
                b.remove_piece_at(p)
            if all(map(fine, bare)):
                out[kind] = {"game": key[:16], "kind": kind, "real_first": first, "piece": base.piece_at(p).symbol().upper(), "owner_moves": base.color_at(p) == base.turn,
                             "stack": (len(base.piece_map()) - 1) // 4, "fens": [b.fen() for b in (*pair, *bare)]}
                break
    return out


class Net:
    def __init__(self, raw):
        _, self.bias, self.w, self.psqt, self.stacks = T.parameters(raw)

    def inputs(self, case):
        """Products x [4, 2, 768] (mover, other), psqt [4], accumulator interaction."""
        xs, ps, accs = [], [], []
        for fen in case["fens"]:
            b, half, score = Board.parse(fen), [], []
            for side in (b.turn, -b.turn):
                ids = T.indices(b, side)
                acc = self.bias.astype(np.int64) + self.w[ids].sum(0, dtype=np.int64)
                accs.append(acc)
                a = np.clip(acc.astype(np.int16).astype(np.int64), 0, 127)
                half.append(a[:768] * a[768:] // 128); score.append(int(self.psqt[ids, case["stack"]].sum(dtype=np.int64)))
            xs.append(half); ps.append(int(np.sign(score[0] - score[1])) * (abs(score[0] - score[1]) // 2))
        a = np.array(accs).reshape(4, 2, 1536)
        return np.array(xs), np.array(ps), int(np.abs(a[0] - a[1] - a[2] + a[3]).max())

    def fc0(self, x, stack):
        b, w = self.stacks[stack][0]
        return b + x.reshape(len(x), -1) @ w.T

    def tail(self, fc0, stack):
        """Positional raw output of rows of first-layer sums."""
        _, (b1, w1), (b2, w2) = self.stacks[stack]
        part = fc0[:, :15]
        mixed = np.concatenate([np.minimum(127, (part * part) >> 19), np.clip(part >> 6, 0, 127)], 1)
        ac1 = np.clip((b1 + mixed @ w1.T) >> 6, 0, 127)
        skip = fc0[:, 15] * 9600
        return (b2 + ac1 @ w2.T)[:, 0] + np.sign(skip) * (np.abs(skip) // 8128)


SIGN = np.array([1, -1, -1, 1])


class Case:
    """One case prepared for removing the interaction of sets of units."""
    def __init__(self, net, case):
        x, psqt, self.acc = net.inputs(case)
        self.net, self.stack, self.info = net, case["stack"], case
        self.view = 1 if case["owner_moves"] else -1
        self.psqt = int(psqt @ SIGN)
        self.fc0 = net.fc0(x, self.stack)
        self.base = net.tail(self.fc0, self.stack)
        inter = np.tensordot(SIGN, x, 1)
        # Units are named from P's owner: row 0 owner, row 1 opponent.
        self.inter = inter[self.order].reshape(-1).astype(np.int16)
        self.full = self.view * (1000 * self.psqt + 1048 * int(self.base @ SIGN)) * CP

    @property
    def order(self):
        return [0, 1] if self.info["owner_moves"] else [1, 0]

    @property
    def w(self):
        """First-layer weights from the owner's view; built on use, a copy per case exhausted the memory."""
        return self.net.stacks[self.stack][0][1].reshape(16, 2, 768)[:, self.order].reshape(16, -1)

    def without(self, sets):
        """I after removing the interaction of each set of unit ids."""
        w, inter = self.w, self.inter.astype(np.int64)
        first = np.stack([self.fc0[0] - w[:, s] @ inter[s] for s in sets])
        rest = int(self.base[1:] @ SIGN[1:])
        return self.view * (1000 * self.psqt + 1048 * (self.net.tail(first, self.stack) + rest)) * CP

    def alone(self):
        first = self.fc0[0][None] - (self.w * self.inter.astype(np.int64)).T
        rest = int(self.base[1:] @ SIGN[1:])
        return self.full - self.view * (1000 * self.psqt + 1048 * (self.net.tail(first, self.stack) + rest)) * CP


def balanced(values, first):
    """Mean of the two halves (real position defended, real position not)."""
    values, first = np.asarray(values, float), np.asarray(first, bool)
    return (values[first].mean(0) + values[~first].mean(0)) / 2


def draws_of(values, first, n, seed):
    values, first, rng = np.asarray(values, float), np.asarray(first, bool), np.random.default_rng(seed)
    a, b = values[first], values[~first]
    return np.array([(a[rng.integers(len(a), size=len(a))].mean() + b[rng.integers(len(b), size=len(b))].mean()) / 2 for _ in range(n)])


def summary(mean, boot):
    low, high = np.percentile(boot, [.5, 99.5])
    return {"cp": float(mean), "low": float(low), "high": float(high)}


def price(cases, draws=DRAWS):
    """{cohort: {kind: estimate, CONTRAST}} and the verdict."""
    out = {}
    for c, kinds in cases.items():
        rows, boots = {}, {}
        for i, k in enumerate(KINDS):
            v, f = [x.full for x in kinds[k]], [x.info["real_first"] for x in kinds[k]]
            boots[k] = draws_of(v, f, draws, i)
            rows[k] = {**summary(balanced(v, f), boots[k]), "cases": len(v), "real_first": sum(f), "mean_when_real_first": float(np.mean([a for a, b in zip(v, f) if b])),
                       "mean_when_not": float(np.mean([a for a, b in zip(v, f) if not b])), "share_positive": float(np.mean(np.array(v) > 0))}
        rows["CONTRAST"] = summary(rows["ATTACKED"]["cp"] - rows["UNATTACKED"]["cp"], boots["ATTACKED"] - boots["UNATTACKED"])
        out[c] = rows
    causal = all(r["ATTACKED"]["low"] > 0 and r["ATTACKED"]["cp"] >= 5 for r in out.values())
    return out, "NOT_SHOWN" if not causal else "NEEDS_ATTACK" if all(r["CONTRAST"]["low"] > 0 for r in out.values()) else "CAUSAL_PRICE"


def matched(units, dose, rng):
    """Random units with similar dose, none of them in the set."""
    chosen, taken = [], np.zeros(len(dose), bool)
    taken[units] = True
    for u in units:
        free = np.flatnonzero(~taken)
        near = free[np.argsort(np.abs(dose[free] - dose[u]), kind="stable")[:20]]
        pick = int(rng.choice(near)); taken[pick] = True; chosen.append(pick)
    return np.array(chosen)


def units(train, test, spare, controls=200):
    first = lambda cs: [c.info["real_first"] for c in cs]
    gain = balanced(np.array([c.alone() for c in train]), first(train))
    dose = np.mean([np.abs(c.inter) for c in train], axis=0)
    order, rng = np.argsort(-gain, kind="stable"), np.random.default_rng(1)
    sizes = [k for k in SIZES if k <= len(order)]
    sets = [order[:k] for k in sizes]
    whole = balanced([c.full for c in test], first(test))
    left = balanced(np.array([c.without(sets) for c in test]), first(test))
    other = balanced(np.array([c.without(sets) for c in spare]), first(spare))
    result = {str(k): {"share": float(1 - x / whole), "cp_removed": float(whole - x), "cp_removed_unattacked": float(balanced([c.full for c in spare], first(spare)) - y)} for k, x, y in zip(sizes, left, other)}
    for k in (8, 32, 128):
        fakes = [matched(order[:k], dose, rng) for _ in range(controls)]
        shares = 1 - balanced(np.array([c.without(fakes) for c in test]), first(test)) / whole
        result[str(k)]["matched_mean"], result[str(k)]["matched_95"] = float(shares.mean()), float(np.percentile(shares, 95))
    a = result["32"]
    status = "CONCENTRATED" if a["share"] >= .5 and a["share"] > a["matched_95"] else "DISTRIBUTED" if result["128"]["share"] < .5 else "INTERMEDIATE"
    return {"status": status, "sizes": result, "first_units": [{"view": "owner" if u < 768 else "opponent", "unit": int(u % 768), "cp_alone": float(gain[u])} for u in order[:16]]}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", type=Path, help="folder with the PgnMentor files")
    p.add_argument("net", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    import chess
    import chess.pgn
    raw = a.net.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == NETWORK, "NETWORK_SHA")
    net, seen, cases, found_loose, positions = Net(raw), set(), {}, {}, {}
    for cohort, names in COHORTS.items():
        games = {}
        for name in names:
            with (a.source / f"{name}.pgn").open(encoding="latin-1") as f:
                while (g := chess.pgn.read_game(f)) is not None:
                    moves = [m.uci() for m in g.mainline_moves()]
                    if not g.errors and "FEN" not in g.headers and len(moves) >= 40 and " ".join(moves) not in seen:
                        games[" ".join(moves)] = moves
        seen |= set(games)
        cases[cohort], found_loose[cohort], positions[cohort] = {k: [] for k in KINDS}, 0, 0
        for h, moves in sorted((sha(SEED, t), m) for t, m in games.items())[:GAMES]:
            board = chess.Board()
            for m in moves[:16 + h % (len(moves) - 16)]:
                board.push_uci(m)
            positions[cohort] += 1
            found_loose[cohort] += any(p.piece_type not in (chess.PAWN, chess.KING) and board.is_attacked_by(not p.color, s) and not board.is_attacked_by(p.color, s) for s, p in board.piece_map().items())
            for kind, case in worlds(board, f"{h:064x}").items():
                cases[cohort][kind].append(Case(net, case))
        print(cohort, {k: len(v) for k, v in cases[cohort].items()}, flush=True)
    flat = [c for kinds in cases.values() for cs in kinds.values() for c in cs]
    wrong = checked = 0
    for c in flat[:: max(1, len(flat) // 200)][:200]:
        b = Board.parse(c.info["fens"][0])
        t = T.transform(b, net.bias, net.w, net.psqt)
        wrong += t["bucket"] != c.info["stack"] or forward(net.stacks[t["bucket"]], t["transform"])["scalar"][2] != int(c.base[0]); checked += 1
    estimates, verdict = price(cases)
    gates = {"G1": {"pass": True}, "G2": {"checked": checked, "wrong": wrong, "pass": checked == 200 and not wrong},
             "G3": {"accumulator": max(c.acc for c in flat), "psqt": max(abs(c.psqt) for c in flat)},
             "G4": {"pass": all(e["FAKE"]["low"] < 0 < e["FAKE"]["high"] for e in estimates.values())},
             "G5": {"pass": all(len(v[k]) >= LEAST for v in cases.values() for k in KINDS[:2])}}
    gates["G3"]["pass"] = gates["G3"]["accumulator"] == 0 and gates["G3"]["psqt"] <= 2
    ok = all(g["pass"] for g in gates.values())
    carriers = units(cases["1"]["ATTACKED"], cases["2"]["ATTACKED"], cases["2"]["UNATTACKED"])
    if not ok:
        verdict = "HOLD"
    if verdict in ("HOLD", "NOT_SHOWN"):
        carriers["status"] = "HOLD"
    by_piece = {c: {t: {"cases": len(v), "cp": float(np.mean(v)) if v else None} for t in "NBRQ" for v in [[x.full for x in kinds["ATTACKED"] if x.info["piece"] == t]]} for c, kinds in cases.items()}
    result = {"schema": "c3x-loose-units-v1", "gates": gates, "price": verdict, "estimates": estimates, "units": carriers, "by_piece": by_piece,
              "loose_piece_on_board": {c: found_loose[c] / positions[c] for c in positions}, "positions": positions}
    with a.output.open("x", encoding="utf-8") as f:
        json.dump({**result, "rows": [{**c.info, "cohort": k, "I": c.full} for k, kinds in cases.items() for cs in kinds.values() for c in cs]}, f)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
