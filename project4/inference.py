import numpy as np
from scipy.linalg import null_space
from scipy.optimize import nnls

from sklearn.linear_model import BayesianRidge, Lasso

ALGORITHMS = ('LS','NNLS','Ridge','Lasso','Bayesian')

def infer(A,y,known,method='NNLS',alpha=0.01):
    if method not in ALGORITHMS:
        raise ValueError('Unknown inference method')
    A=np.asarray(A,float); b=np.array(y,float)
    for i,x in known.items(): b-=A[:,i]*x
    U=[i for i in range(A.shape[1]) if i not in known]
    B=A[:,U]
    if not U:return dict(U=[],b=b.tolist(),rank=0,nullity=0,unique=[],est=[],residual=float(np.linalg.norm(b)),groups=[])
    Z=null_space(B)
    unique=np.linalg.norm(Z,axis=1)<1e-9
    if method=='NNLS': x=nnls(B,b,maxiter=100*len(U))[0]
    elif method=='LS':x=np.linalg.lstsq(B,b,rcond=None)[0]
    elif method=='Ridge':
        x=np.linalg.solve(B.T@B+alpha*np.eye(len(U)),B.T@b)
    elif method=='Lasso':
        x=Lasso(alpha=alpha,fit_intercept=False,max_iter=50000,tol=1e-7).fit(B,b).coef_
    elif method=='Bayesian':
        x=BayesianRidge(fit_intercept=False).fit(B,b).coef_
    cols={}
    for j,col in enumerate(B.T):cols.setdefault(tuple(col),[]).append(j)
    groups=[]
    for js in cols.values():
        if len(js)>1:
            groups.append(dict(ids=[U[j]+1 for j in js],total=float(x[js].sum()) if np.linalg.norm(Z[js].sum(axis=0))<1e-9 else None))
    return dict(U=U,b=b.tolist(),rank=len(U)-Z.shape[1],nullity=Z.shape[1],unique=unique.tolist(),
                est=x.tolist(),residual=float(np.linalg.norm(B@x-b)),groups=groups)

def evaluate(r,truth):
    ref=np.array(truth)[r['U']];e=np.abs(r['est']-ref)
    percentages=[float(100*err/abs(t)) if t else None for err,t in zip(e,ref)]
    valid=[p for p in percentages if p is not None]
    return dict(ape=percentages,mape=float(np.mean(valid)) if valid else None,
      errors=e.tolist(),mae=float(e.mean()) if e.size else 0,
      rmse=float(np.sqrt(np.mean(e**2))) if e.size else 0,
      nre=float(np.linalg.norm(e)/np.linalg.norm(ref)) if np.linalg.norm(ref) else None)
