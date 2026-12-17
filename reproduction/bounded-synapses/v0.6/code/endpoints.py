"""Gaussian scalar endpoint calculations, extracted from the numerical study."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from scipy.special import ndtr

SQRT2PI = math.sqrt(2.0 * math.pi)


def phi(x):
    return math.exp(-0.5 * x * x) / SQRT2PI


def moments_positive(ell):
    """E(Z-ell)+, E(Z-ell)+^2, E Z(Z-ell)+."""
    tail = float(ndtr(-ell))
    den = phi(ell)
    return den - ell * tail, (1 + ell * ell) * tail - ell * den, tail


def box_profile(tau):
    """q=sqrt(E clip(Z/tau)^2), R=E Z clip(Z/tau)."""
    if tau == 0:
        return 1.0, math.sqrt(2 / math.pi)
    tail = float(ndtr(-tau))
    inside = math.erf(tau / math.sqrt(2))
    q2 = (inside - 2 * tau * phi(tau)) / tau**2 + 2 * tail
    return math.sqrt(max(0.0, q2)), inside / tau


def margin_value(tau, alpha):
    q, corr = box_profile(tau)
    target = corr**2 / (alpha * q**2)
    lower, upper = -1.0, 1.0
    while moments_positive(lower)[1] < target:
        lower *= 2
    while moments_positive(upper)[1] > target:
        upper *= 2
    ell = brentq(lambda x: moments_positive(x)[1] - target,
                 lower, upper, xtol=2e-13)
    return q * ell, ell, q, corr


def kmax(alpha, upper=12.0):
    """Original two-scalar saddle reduced using exact inner KKT equation."""
    def outer(t):
        _, ell, _, corr = margin_value(t, alpha)
        return float(ndtr(-ell)) - t * corr / alpha
    while outer(upper) > 0:
        upper *= 2
    tau = brentq(outer, 1e-8, upper, xtol=2e-13)
    val, ell, q, corr = margin_value(tau, alpha)
    m1, m2, _ = moments_positive(ell)
    return {"value": -val, "tau": tau, "ell": ell,
            "q": q, "R": corr, "scaled_dual_norm": math.sqrt(m2) / m1,
            "inner_kkt_residual": abs(m2 - corr**2 / (alpha * q**2)),
            "outer_kkt_residual": abs(outer(tau)),
            "tau_zero_value": margin_value(0.0, alpha)[0],
            "tau_infinite_value": 0.0, "search_upper": upper}


def shifted_moments(s, theta):
    """For A=1+sZ: P(|A|<=theta), E[A^2;inside], E[|A|;outside]."""
    if s == 0:
        return (1.0, 1.0, 0.0) if theta >= 1 else (0.0, 0.0, 1.0)
    lo, hi = (-theta - 1) / s, (theta - 1) / s
    prob = float(ndtr(hi) - ndtr(lo))
    pl, ph = phi(lo), phi(hi)
    second = (1 + s * s) * prob + 2 * s * (pl - ph) + s * s * (lo * pl - hi * ph)
    tail_abs = float(ndtr(-hi) - ndtr(lo)) + s * (ph + pl)
    return prob, max(0.0, second), tail_abs


def zero_inner(r, alpha):
    """Exact maximization over q; theta*q=alpha*r at an interior solution."""
    if r == 0:
        return {"value": 1.0, "q": 1.0, "theta": 0.0,
                "inside_probability": 0.0, "derivative": -alpha}
    s = math.sqrt(alpha) * r
    target = (alpha * r)**2

    def eq(theta):
        prob, second, _ = shifted_moments(s, theta)
        return second + theta**2 * (1 - prob) - target

    upper = max(1.0, 2 * alpha * r)
    while eq(upper) <= 0:
        upper *= 2
    theta = brentq(eq, 0.0, upper, xtol=2e-13)
    prob, second, tail_abs = shifted_moments(s, theta)
    q = math.sqrt(second / theta**2 + 1 - prob)
    value = tail_abs - theta * (1 - prob)
    return {"value": value, "q": q, "theta": theta,
            "inside_probability": prob,
            "derivative": alpha * r / theta * (prob - alpha),
            "inner_kkt_residual": abs(theta * q - alpha * r)}


def fzero(alpha):
    """F(0)=2*min_r max_q[...] for independent sign targets, Gaussian X."""
    if alpha == 0:
        return {"value": 2.0, "r": 0.0, "q": 1.0, "theta": 0.0}
    upper = 1.0
    while zero_inner(upper, alpha)["derivative"] <= 0:
        upper *= 2
        if upper > 1e6:
            raise RuntimeError("Could not bracket the coercive scalar minimum")
    r = brentq(lambda x: zero_inner(x, alpha)["derivative"],
               1e-7, upper, xtol=2e-11)
    result = zero_inner(r, alpha)
    result["value"] *= 2
    result.update(r=r, bracket_upper=upper,
                  outer_kkt_residual=abs(result["inside_probability"] - alpha))
    return result



if __name__ == "__main__":
    expected = json.loads((Path(__file__).resolve().parents[1]/"data/endpoints.json").read_text())
    for key,row in expected.items():
        a = float(key)
        for name,fn in [("kmax",kmax),("Fzero",fzero)]:
            val = fn(a)["value"]
            if not math.isclose(val, row[name]["value"], rel_tol=0, abs_tol=1e-10):
                raise ValueError((a,name,val))
            print(a,name,val)
