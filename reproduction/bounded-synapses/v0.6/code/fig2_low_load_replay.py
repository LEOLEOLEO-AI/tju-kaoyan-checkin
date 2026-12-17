"""Replay the original N=3200 LP objective with the recovered two-instance design."""
import argparse
import ast
import hashlib
import json
import platform
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import time
import warnings

import numpy as np
import scipy
from scipy.optimize import OptimizeWarning
from scipy.optimize import linprog as scipy_linprog
from scipy.sparse import csr_matrix, hstack, identity, vstack

SIZE, PATTERNS, SEED = 3200, 800, 3207
MARGINS = (1.0, 1.2, 1.25)


def hash_array(array):
    return hashlib.sha256(np.asarray(array, dtype="<f8", order="C").tobytes()).hexdigest()


def solve(source, instance, margin):
    rng = np.random.default_rng(SEED)
    for _ in range(instance + 1):
        X = rng.choice([-1.0, 1.0], size=(PATTERNS, SIZE))
        g = rng.choice([-1.0, 1.0], size=SIZE)
    capture = {}
    def linprog(c, **kwargs):
        kwargs["method"] = "highs-ipm"
        kwargs["options"] = {"ipm_optimality_tolerance": 1e-9, "run_crossover": "off",
                             "threads": 1, "time_limit": 900}
        started = time.perf_counter()
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=OptimizeWarning, message="Unrecognized options detected.*")
            r = scipy_linprog(c, **kwargs)
        capture.update(status=int(r.status), message=str(r.message), iterations=int(r.nit),
                       crossover_iterations=int(r.crossover_nit), seconds=time.perf_counter()-started)
        if not r.success:
            return r
        # With crossover disabled, SciPy may expose zero bound marginals.
        # The original constraints imply |w0| <= 1 and |D| <= 2, so use the
        # support of those boxes to form a lower bound from the row marginals.
        y = np.minimum(r.ineqlin.marginals, 0.0)
        z = r.eqlin.marginals
        reduced = c - kwargs["A_ub"].T @ y - kwargs["A_eq"].T @ z
        dual_lower = (kwargs["b_ub"] @ y + kwargs["b_eq"] @ z
                      - np.abs(reduced[:SIZE]).sum() - 2 * np.abs(reduced[SIZE:]).sum())
        capture.update(primal_equality_residual=float(np.max(np.abs(r.eqlin.residual))),
                       primal_inequality_violation=float(max(0, -np.min(r.ineqlin.residual))),
                       max_delta_reduced_cost=float(np.max(np.abs(reduced[SIZE:]))),
                       primal_minus_dual_lower_bound_per_synapse=float((r.fun-dual_lower)/SIZE))
        return r

    tree = ast.parse(source.read_text(encoding="utf-8"))
    function, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name=="frontier"]
    namespace = dict(csr_matrix=csr_matrix, identity=identity, hstack=hstack, vstack=vstack,
                     np=np, linprog=linprog)
    exec(compile(ast.Module(body=[function],type_ignores=[]),str(source),"exec"),namespace)
    try:
        gain = float(namespace["frontier"](X,g,margin*np.sqrt(SIZE)))
    except AssertionError:
        gain = None
    return dict(instance=instance+1, n=SIZE, p=PATTERNS, alpha=.25, seed=SEED,
                kappa=margin, gain=gain, X_sha256=hash_array(X), g_sha256=hash_array(g), **capture)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,help="Frozen original lp_absolute.py")
    parser.add_argument("out",type=Path,help="Output directory for checkpoints and final JSON")
    parser.add_argument("--workers",type=int,default=6)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    records=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs=[pool.submit(solve,args.source.resolve(),i,m) for i in range(2) for m in MARGINS]
        for job in as_completed(jobs):
            row=job.result()
            records.append(row)
            path=args.out/f"instance_{row['instance']}_margin_{row['kappa']}.json"
            path.write_text(json.dumps(row,indent=2)+"\n",encoding="utf-8",newline="\n")
            print(row["instance"],row["kappa"],row["gain"],row["status"],round(row["seconds"],1),flush=True)
    ordered=sorted(records,key=lambda x:(x["instance"],x["kappa"]))
    report=dict(records=ordered, method="scipy.optimize.linprog highs-ipm, crossover off",
                python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                original_script_sha256=hashlib.sha256(args.source.read_bytes()).hexdigest())
    (args.out/"fig2_low_load_replay.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8",newline="\n")
    return int(any(row["status"]!=0 for row in ordered))


if __name__ == "__main__":
    raise SystemExit(main())
