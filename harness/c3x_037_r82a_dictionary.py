"""R82A: exposed, family-separated NNUE contrast reconstruction diagnostic.

No model-selection or concept/causal claims; no inference on fresh cohorts.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import defaultdict
import numpy as np
from sklearn.decomposition import PCA, DictionaryLearning

EXPECTED_R81 = "5f5432a17842efe9a6632a28dd5ed191065f607ff600b6429a39510492418a5a"
DIMS = {"transform": 1536, "fc0": 16, "mixed0": 30, "fc1": 32, "ac1": 32}
SEED = 82037

def require(condition, message):
    if not condition:
        raise ValueError(message)

def family_key(value):
    return hashlib.sha256(("C3X-R82A|" + value).encode()).hexdigest()

def extract(records):
    """No cross-bucket hidden identities. Preserve pair orientation and source."""
    groups = defaultdict(list)
    missing = cross_bucket = 0
    seen = set()
    for r in records:
        case, family = r["case"], r["family"]
        require(isinstance(family, str) and bool(family) and case not in seen, "source identity")
        seen.add(case)
        children = r["children"]
        require(len(children) == 2 and [c["uci"] for c in children] == r["pair"]
                and len(set(r["pair"])) == 2, "pair identity")
        a, b = [c["activation"] for c in children]
        if a is None or b is None:
            missing += 1
            continue
        bucket_a, bucket_b = a["meta"][0], b["meta"][0]
        require(0 <= bucket_a < 8 and 0 <= bucket_b < 8, "bucket")
        cross_bucket += bucket_a != bucket_b
        for layer, dim in DIMS.items():
            for v in (a, b):
                require(len(v[layer]) == dim and all(type(x) is int for x in v[layer]), "activation dimension/type")
            if layer != "transform" and bucket_a != bucket_b:
                continue
            key = layer if layer == "transform" else f"{layer}:bucket{bucket_a}"
            delta = np.asarray(a[layer], dtype=np.float64) - np.asarray(b[layer], dtype=np.float64)
            groups[key].append((case, family, delta))
    return groups, missing, cross_bucket

def split_families(records):
    families = sorted({r["family"] for r in records}, key=family_key)
    require(len(families) >= 2, "insufficient families")
    n = max(1, len(families) // 4)
    return set(families[n:]), set(families[:n])

def normalize_atoms(atoms):
    norms = np.linalg.norm(atoms, axis=1)
    require(np.all(norms > 1e-12), "zero dictionary atom")
    return atoms / norms[:, None]

def omp(x, atoms, budget):
    """At most budget distinct atoms, deterministic tie handling, least squares."""
    coeff = np.zeros((len(x), len(atoms)))
    for j, row in enumerate(x):
        residual = row.copy()
        active = []
        for _ in range(budget):
            scores = np.abs(atoms @ residual)
            scores[active] = -np.inf
            k = int(np.argmax(scores))
            if scores[k] <= 1e-10:
                break
            active.append(k)
            basis = atoms[active].T
            vals = np.linalg.lstsq(basis, row, rcond=None)[0]
            residual = row - basis @ vals
        if active:
            coeff[j, active] = vals
    return coeff

def assess(x, cases, atoms, budget):
    coef = omp(x, atoms, budget)
    require(np.all(np.count_nonzero(np.abs(coef) > 1e-10, axis=1) <= budget), "budget")
    residual = x - coef @ atoms
    denom = float(np.sum(x*x))
    use = np.abs(coef) > 1e-10
    support = [len({case for case, present in zip(cases, use[:,i], strict=True) if present})
               for i in range(len(atoms))]
    return {"relative_squared_error": float(np.sum(residual*residual)/denom) if denom else None,
            "mean_nonzero": float(np.mean(use.sum(axis=1))),
            "distinct_case_support": support, "recurring_atoms": sum(v >= 2 for v in support)}

def fit_group(rows, train_families, test_families):
    train = [r for r in rows if r[1] in train_families]
    test = [r for r in rows if r[1] in test_families]
    require(len(train)+len(test)==len(rows), "partition coverage")
    base = {"train_pairs":len(train), "test_pairs":len(test),
            "train_families":len({r[1] for r in train}), "test_families":len({r[1] for r in test})}
    if len(train)<12 or len(test)<4 or base["train_families"]<3 or base["test_families"]<2:
        return {**base, "status":"HOLD_SUPPORT"}
    x = np.stack([r[2] for r in train])
    y = np.stack([r[2] for r in test])
    augmented = np.concatenate((x, -x))
    rank = np.linalg.matrix_rank(augmented)
    width = min(8, int(rank))
    if width < 2:
        return {**base, "status":"HOLD_RANK", "rank":int(rank)}
    budget = min(2, width)
    pca = PCA(n_components=width, svd_solver="full").fit(augmented).components_
    rng = np.random.default_rng(SEED)
    random = np.linalg.qr(rng.normal(size=(x.shape[1],width)))[0].T
    # Scalar normalization is fit on train only; preserves relative coordinates.
    scale = float(np.sqrt(np.mean(augmented**2)))
    model = DictionaryLearning(n_components=width, alpha=0.1, max_iter=100,
                               fit_algorithm="cd", random_state=SEED, n_jobs=1)
    learned = model.fit(augmented/scale).components_
    results = {}
    for name, atoms in (("PCA",pca), ("RANDOM_ORTHOGONAL",random), ("LEARNED",learned)):
        if np.any(np.linalg.norm(atoms,axis=1)<=1e-12):
            results[name]={"status":"HOLD_ZERO_ATOM"}
            continue
        results[name]=assess(y,[r[0] for r in test],normalize_atoms(atoms),budget)
    return {**base,"status":"EXPOSED_DIAGNOSTIC","rank":int(rank),"width":width,
            "coefficient_budget":budget,"dictionary_iterations":int(model.n_iter_),"methods":results}

def run(source, output):
    raw = Path(source).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==EXPECTED_R81,"R81 SHA")
    report=json.loads(raw)
    records=report["records"]
    require(len(records)==64 and report["eligible_pairs"]==61,"R81 scope")
    groups,missing,cross=extract(records)
    require(missing==3 and cross==2,"R81 pair census")
    train,test=split_families(records)
    result={"schema":"c3x-r82a-exposed-dictionary-v1","source_sha256":EXPECTED_R81,
            "scope":"EXPOSED_R81_ONLY; reconstruction not concept or behavioral evidence",
            "missing_pairs":missing,"cross_bucket_pairs":cross,"train_families":sorted(train),
            "test_families":sorted(test),"groups":{k:fit_group(v,train,test) for k,v in sorted(groups.items())}}
    p=Path(output);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("R82A_FINAL",json.dumps(result,sort_keys=True),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("output")
    a=p.parse_args();run(a.source,a.output)
