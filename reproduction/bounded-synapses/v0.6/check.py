"""Verify stored data with Python 3.9+ or add --solve-s1 to rerun 60 LPs."""
import csv
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import statistics
import sys

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"

def require(ok, description):
    if not ok:
        raise ValueError(description)

def table(name):
    with (DATA/name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def same(x, y, tol=1e-11):
    require(math.isclose(float(x), float(y), abs_tol=tol, rel_tol=0), (x,y))

def check():
    for line in (BASE/"SHA256SUMS").read_text().splitlines():
        sha, path = line.split("  ", 1)
        require(hashlib.sha256((BASE/path).read_bytes()).hexdigest()==sha, path)
    records = table("instance_summary.csv")
    group = lambda r: (r["ensemble"],float(r["alpha"]),int(r["n"]))
    cells = defaultdict(list)
    for r in records:
        require(r["complete"]=="True", r["id"])
        same(float(r["kplateau"])/float(r["kmax"]), r["fplateau"])
        cells[group(r)].append(float(r["fplateau"]))
    refs = table("cell_summary.csv")
    ids = {r["id"] for r in records}
    require(len(ids)==len(records)==144 and len(cells)==len(refs)==18, "case coverage")
    for r in refs:
        vals = cells[group(r)]
        require(len(vals)==8, "denominator")
        for key,fn in [("mean",statistics.mean),("sd",statistics.stdev),("median",statistics.median),("min",min),("max",max)]:
            same(fn(vals),r[key])
    checks = table("certificate_residuals.csv")
    require(len(checks)==468 and {r["id"] for r in checks}==ids, "certificate coverage")
    require(all(r["passed"]=="True" for r in checks), "recorded audit")
    print("144 instances, 18 cell summaries, 468 stored audit rows")
    fig2 = table("fig2_replay.csv")
    require(len(fig2)==6 and all(r["status"]=="0" for r in fig2), "Fig. 2")
    for ref in table("fig2_summary.csv"):
        gains = [float(r["gain"]) for r in fig2 if float(r["kappa"])==float(ref["kappa"])]
        require(len(gains)==2,"replicates")
        for key,fn in [("mean",statistics.mean),("population_sd",statistics.pstdev)]:
            same(fn(gains),ref["replayed_"+key])
            same(round(fn(gains),4),ref["historical_"+key+"_4dp"])
    print("Fig. 2 low load, three means and population SDs")
    rows = table("table_s1.csv")
    reference = json.loads((DATA/"s1_reference.json").read_text())
    seen = set()
    for r in rows:
        a,rep,k = r["alpha"],int(r["rep"]),float(r["kappa"])
        ref = {float(x):v for x,v in reference[a].items()}
        same(round(float(r["F"]),5),ref[k][rep])
        same(float(r["F0"])-float(r["F"]),r["loss"])
        first = (a,rep) not in seen and float(r["loss"])>1e-5
        require(str(first)==r["first_departure"], r)
        if first:
            seen.add((a,rep))
    require(len(rows)==60 and len(seen)==10,"S1")
    print("S1, 60 gains and 10 first departures")
    if "--solve-s1" in sys.argv:
        sys.path.insert(0,str(BASE/"code"))
        from lp_alpha import solve_instances
        for a,ref in reference.items():
            actual = solve_instances(float(a),400,len(next(iter(ref.values()))),[float(x) for x in ref])
            for key,values in ref.items():
                require([round(v,5) for v in actual[float(key)]]==values,(a,key))
        print("S1 solved again and rounded to five places")
    frontier = table("frontier.csv")
    require(len({r["instance_id"] for r in frontier})==18, "frontier coverage")
    for r in frontier:
        same(float(r["f_instance"])*float(r["kmax_instance"]),r["kappa"],1e-8)
    print(len(frontier), "directional comparisons in 18 instances")

if __name__ == "__main__":
    check()
