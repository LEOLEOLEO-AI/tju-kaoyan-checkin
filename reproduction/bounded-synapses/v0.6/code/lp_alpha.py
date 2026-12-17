"""任意负载 α 下、绝对 κ（κ/√N 固定）的线性规划前沿，与复本解同一 κ 直接对照。
用法：python lp_alpha.py <alpha> <N> <reps> <k1,k2,...> [种子偏移]（并行时每个进程给不同种子偏移；每行另打印各实例值）
"""
import sys
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix, identity, hstack, vstack

def frontier(X, g, kappa):
    P, N = X.shape
    Xs = csr_matrix(X); I = identity(N, format="csr"); Z = csr_matrix((P, N))
    A_ub = vstack([hstack([-Xs, Z]), hstack([I, I]), hstack([-I, -I])])
    b_ub = np.concatenate([-kappa * np.ones(P), np.ones(N), np.ones(N)])
    A_eq = hstack([csr_matrix((P, N)), Xs])
    c = np.concatenate([np.zeros(N), -g])
    r = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.zeros(P),
                bounds=[(-1, 1)] * N + [(None, None)] * N, method="highs")
    return -r.fun / N if r.status == 0 else float('nan')


def solve_instances(alpha, size, repetitions, margins, seed_offset=0):
    seed = int(1000 * alpha) + size + 100003 * seed_offset
    rng = np.random.default_rng(seed)
    acc = {k: [] for k in margins}
    patterns = int(round(alpha * size))
    for _ in range(repetitions):
        X = rng.choice([-1.0, 1.0], size=(patterns, size))
        g = rng.choice([-1.0, 1.0], size=size)
        for margin in margins:
            acc[margin].append(frontier(X, g, margin * np.sqrt(size)))
    return acc


if __name__ == "__main__":
    alpha, size, repetitions = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    margins = [float(k) for k in sys.argv[4].split(',')]
    offset = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    acc = solve_instances(alpha, size, repetitions, margins, offset)
    for margin, values in acc.items():
        count = int(np.isfinite(values).sum())
        mean = np.nanmean(values)
        se = np.nanstd(values) / np.sqrt(max(1, count))
        print(f"kappa={margin}: mean={mean:.4f}, se={se:.4f}, available={count}")
    print({k: [round(v, 5) for v in values] for k, values in acc.items()})
