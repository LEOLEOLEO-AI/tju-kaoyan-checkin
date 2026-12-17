"""线性规划在绝对 κ（κ/√N 固定）下的前沿，与复本方程同一 κ 直接对照，避开按各实例 κ_max 归一的有限规模问题。"""
import sys
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, identity, hstack, vstack
N, reps = int(sys.argv[1]), int(sys.argv[2])
kap = [float(k) for k in sys.argv[3].split(',')]
rng = np.random.default_rng(N + 7)
def frontier(X, g, kappa):
    """变量 [w0 (N), D (N)]；max g·D。"""
    P, N = X.shape
    Xs = csr_matrix(X); I = identity(N, format="csr"); Z = csr_matrix((P, N))
    # -X w0 ≤ -κ ; w0 + D ≤ 1 ; -(w0 + D) ≤ 1
    A_ub = vstack([hstack([-Xs, Z]), hstack([I, I]), hstack([-I, -I])])
    b_ub = np.concatenate([-kappa * np.ones(P), np.ones(N), np.ones(N)])
    A_eq = hstack([csr_matrix((P, N)), Xs])
    c = np.concatenate([np.zeros(N), -g])
    r = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.zeros(P),
                bounds=[(-1, 1)] * N + [(None, None)] * N, method="highs")
    assert r.status == 0, r.message
    return -r.fun / N
acc = {k: [] for k in kap}
for _ in range(reps):
    P = N // 4
    X = rng.choice([-1.0, 1.0], size=(P, N)); g = rng.choice([-1.0, 1.0], size=N)
    for k in kap:
        try:
            acc[k].append(frontier(X, g, k * np.sqrt(N)))
        except AssertionError:
            acc[k].append(float('nan'))
print(f"α=0.25 N={N} " + "  ".join(f"κ={k}:{np.nanmean(acc[k]):.4f}±{np.nanstd(acc[k]):.4f}(不可行{int(np.isnan(acc[k]).sum())})" for k in kap), flush=True)
