"""Full-optimal-face plateau experiment, frozen protocol and immutable attempts."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import warnings
import numpy as np
import scipy
from scipy.optimize import linprog, OptimizeWarning
from scipy.sparse import csr_matrix, hstack, vstack

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'large_plateau_revision'
TOL=2e-6
SEED=2026112104

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(a): return hashlib.sha256(np.asarray(a,dtype='<f8',order='C').tobytes()).hexdigest()
def write_json(path,obj):
    with path.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
def generation(kind,n,p,rep):
    seed=[SEED,{'binary':1,'mixed':3}[kind],n,p,rep]
    rng=np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))
    X=(rng.choice([-1.,1.],size=(p,n)) if kind=='binary' else rng.standard_normal((p,n)))/np.sqrt(n)
    g=rng.choice([-1.,1.],size=n)
    return X,g,seed

def model(name,X,g,F0=None):
    p,n=X.shape;xs=csr_matrix(X)
    if name=='margin':
        return np.r_[np.zeros(n),-1.],hstack([-xs,csr_matrix(np.ones((p,1)))],format='csr'),np.zeros(p),None,None,[(-1.,1.)]*n+[(None,None)]
    if name=='direction':
        return -2*g/n,None,None,xs,np.zeros(p),[(-1.,1.)]*n
    z=csr_matrix((p,n)); z1=csr_matrix((p,1))
    A=hstack([-xs,z,csr_matrix(np.ones((p,1)))],format='csr')
    E=vstack([hstack([-xs,xs,z1]),csr_matrix(np.r_[-g,g,0.]/n).reshape((1,2*n+1))],format='csr')
    return np.r_[np.zeros(2*n),-1.],A,np.zeros(p),E,np.r_[np.zeros(p),F0],[(-1.,1.)]*(2*n)+[(None,None)]

def certificate(c,A,b,E,e,bounds,r):
    x=r.x; bounds=np.asarray(bounds,float)
    lo=np.nan_to_num(bounds[:,0],nan=-np.inf);hi=np.nan_to_num(bounds[:,1],nan=np.inf)
    lm=r.lower.marginals;um=r.upper.marginals
    station=c-lm-um
    primal=max(0.,float(np.max(lo-x)),float(np.max(x-hi)))
    dval=float(lo[np.isfinite(lo)]@lm[np.isfinite(lo)]+hi[np.isfinite(hi)]@um[np.isfinite(hi)])
    sign=max(0.,float(np.max(-lm)),float(np.max(um)))
    comp=max(float(np.max(np.abs((x[np.isfinite(lo)]-lo[np.isfinite(lo)])*lm[np.isfinite(lo)]))),float(np.max(np.abs((hi[np.isfinite(hi)]-x[np.isfinite(hi)])*um[np.isfinite(hi)]))))
    if A is not None:
        yy=r.ineqlin.marginals;slack=b-A@x
        primal=max(primal,float(np.max(-slack)));station-=A.T@yy;dval+=float(b@yy)
        sign=max(sign,float(np.max(yy)));comp=max(comp,float(np.max(np.abs(slack*yy))))
    if E is not None:
        yy=r.eqlin.marginals;primal=max(primal,float(np.max(np.abs(E@x-e))));station-=E.T@yy;dval+=float(e@yy)
    obj=float(c@x)
    out={'objective':obj,'dual_objective':dval,'primal_residual':primal,'stationarity_residual':float(np.max(np.abs(station))),
         'dual_gap':abs(obj-dval),'dual_sign_residual':sign,'complementarity_residual':comp}
    out['certified']=max(out[k] for k in ('primal_residual','stationarity_residual','dual_gap','dual_sign_residual','complementarity_residual'))<=TOL
    return out

def solve_saved(case,name,X,g,F0=None,methods=('highs-ipm','highs-ds'),time_limit=600):
    c,A,b,E,e,bounds=model(name,X,g,F0)
    records=[]
    for method in methods:
        idx=len(list(case.glob(f'{name}_*.json')))+1
        stem=f'{name}_{idx:03d}'
        started=time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',OptimizeWarning)
            r=linprog(c,A_ub=A,b_ub=b,A_eq=E,b_eq=e,bounds=bounds,method=method,options={
                'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9,
                'ipm_optimality_tolerance':1e-11,'time_limit':time_limit,'threads':1})
        rec={'name':name,'method':method,'status':int(r.status),'message':str(r.message),'seconds':time.perf_counter()-started,
             'nit':int(r.nit or 0),'time_limit':time_limit,'certified':False,'generated_utc':datetime.now(timezone.utc).isoformat()}
        if r.x is not None:
            arrays={'x':r.x,'lower':r.lower.marginals,'upper':r.upper.marginals,'inequality':r.ineqlin.marginals,'equality':r.eqlin.marginals}
            if all(v is not None for v in arrays.values()):
                np.savez_compressed(case/(stem+'.npz'),**arrays)
                rec['certificate_file']=(case/(stem+'.npz')).relative_to(ROOT).as_posix()
                rec['certificate_sha256']=sha(case/(stem+'.npz'))
                if r.success:rec.update(certificate(c,A,b,E,e,bounds,r))
        write_json(case/(stem+'.json'),rec);records.append(rec)
        print(json.dumps({'case':case.name,'solve':name,'method':method,'seconds':round(rec['seconds'],2),'certified':rec['certified'],'status':rec['status']}),flush=True)
        if rec['certified']:return r,records
    return None,records

def run_case(params):
    kind,n,p,rep=params;key=f'{kind}_{n}_{p}_{rep}'
    case=DATA/'cases'/key;case.mkdir(parents=True,exist_ok=True)
    result_files=sorted(case.glob('result_*.json'))
    if result_files:
        result=json.loads(result_files[-1].read_text(encoding='utf-8'))
        if result['complete']:return result
    result={'id':key,'ensemble':kind,'n':n,'p':p,'alpha':p/n,'rep':rep,'complete':False,'solves':{},'generated_utc':datetime.now(timezone.utc).isoformat(),
            'protocol_sha256':sha(ROOT/'evidence'/'large_plateau_protocol.md'),'code_sha256':sha(Path(__file__))}
    started=time.perf_counter()
    try:
        X,g,seed=generation(*params);result.update(seed=seed,X_sha256=digest(X),g_sha256=digest(g))
        wm,records=solve_saved(case,'margin',X,g);result['solves']['margin']=records
        d,records=solve_saved(case,'direction',X,g);result['solves']['direction']=records
        if wm is not None and d is not None:
            F0=float(2*g@d.x/n);result.update(kmax=float(wm.x[-1]),Fzero=F0)
            pf,records=solve_saved(case,'plateau',X,g,F0);result['solves']['plateau']=records
            if pf is not None:
                result.update(kplateau=float(pf.x[-1]),fplateau=float(pf.x[-1]/wm.x[-1]),
                    face_multiplier=float(pf.eqlin.marginals[-1]),
                    face_gap_amplification=abs(float(pf.eqlin.marginals[-1]))*result['solves']['direction'][-1]['dual_gap'])
                result['complete']=True
                if (kind,n,p,rep) in [('binary',512,128,0),('mixed',512,256,0)]:
                    cross,cr=solve_saved(case,'plateau',X,g,F0,methods=('highs-ds',))
                    result['solves']['algorithm_crosscheck']=cr
                    result['algorithm_crosscheck_gap']=None if cross is None else abs(float(cross.x[-1])-result['kplateau'])
                    result['complete']=cross is not None and result['algorithm_crosscheck_gap']<=TOL
    except Exception as exc: result['exception']=repr(exc)
    result['seconds']=time.perf_counter()-started
    write_json(case/f'result_{len(result_files)+1:03d}.json',result)
    print(json.dumps({'finished':key,'complete':result['complete'],'ratio':result.get('fplateau'),'seconds':round(result['seconds'],2)}),flush=True)
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=8);ap.add_argument('--limit',type=int,default=0)
    ap.add_argument('--n',type=int);ap.add_argument('--kind',choices=['binary','mixed']);args=ap.parse_args()
    DATA.mkdir(parents=True,exist_ok=True)
    todo=[(kind,n,int(n*a),rep) for n in (512,1024,1600) for a in (.25,.5,.75) for kind in ('binary','mixed') for rep in range(8)
          if (args.n is None or n==args.n) and (args.kind is None or kind==args.kind)]
    if args.limit:todo=todo[:args.limit]
    runlog={'utc':datetime.now(timezone.utc).isoformat(),'workers':args.workers,'requested_cases':len(todo),'numpy':np.__version__,'scipy':scipy.__version__,
            'protocol_sha256':sha(ROOT/'evidence'/'large_plateau_protocol.md'),'script_sha256':sha(Path(__file__))}
    write_json(DATA/f'run_{time.time_ns()}.json',runlog)
    if args.workers==1:results=[run_case(t) for t in todo]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(run_case,t) for t in todo]
            results=[]
            for future in as_completed(futures):results.append(future.result())
    print(json.dumps({'planned':len(todo),'complete':sum(x['complete'] for x in results)}),flush=True)
    return 0 if all(x['complete'] for x in results) else 1

if __name__=='__main__':raise SystemExit(main())
