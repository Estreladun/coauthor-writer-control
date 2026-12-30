"""Conditional one-of-K choice likelihood with analytic derivatives."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from scipy.stats import norm
from threadpoolctl import threadpool_limits
CONT=['log_word_count','jaccard']
BINARY=['hedge_present','connector_present']
def design(frame,position=True,scales=None):
 f=frame.sort_values(['query_id','candidate_position']).copy().reset_index(drop=True)
 raw=np.column_stack([np.log1p(f.word_count.to_numpy()),f.jaccard.to_numpy()])
 if scales is None:scales=(raw.mean(axis=0),raw.std(axis=0,ddof=0))
 mean,std=scales;std=np.where(std>1e-12,std,1);parts=[(raw-mean)/std,(f[['hedge_count','connector_count']].to_numpy()>0).astype(float)]
 names=CONT+BINARY
 if position:parts.append(np.column_stack([(f.candidate_position.to_numpy()==j).astype(float) for j in range(1,5)]));names=names+[f'position_{j+1}_vs_1' for j in range(1,5)]
 X=np.column_stack(parts);codes,_=__import__('pandas').factorize(f.query_id,sort=False);starts=np.r_[0,np.flatnonzero(np.diff(codes))+1]
 assert np.all(np.add.reduceat(f.selected_exact.to_numpy(),starts)==1)
 return f,X,f.selected_exact.to_numpy().astype(float),codes,starts,names,scales
def choice_parts(beta,X,codes,starts):
 z=X@beta;m=np.maximum.reduceat(z,starts);v=np.exp(z-m[codes]);den=np.add.reduceat(v,starts);p=v/den[codes]
 return z,m+np.log(den),p
def objective(beta,X,y,codes,starts,weights=None):
 if weights is None:weights=np.ones(len(starts))
 z,lse,p=choice_parts(beta,X,codes,starts);n=weights.sum()
 loss=np.sum(weights*(lse-np.add.reduceat(y*z,starts)))/n
 grad=X.T@((p-y)*weights[codes])/n
 return float(loss),grad
def fit_design(X,y,codes,starts,weights=None,initial=None):
 init=np.zeros(X.shape[1]) if initial is None else initial
 with threadpool_limits(limits=1):
  fit=minimize(objective,init,args=(X,y,codes,starts,weights),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':300})
 loss,grad=objective(fit.x,X,y,codes,starts,weights)
 return dict(beta=fit.x,loss=loss,gradient_max=float(np.max(np.abs(grad))),converged=bool(fit.success or np.max(np.abs(grad))<1e-6),iterations=int(fit.nit),message=str(fit.message))
def cluster_inference(beta,X,y,codes,starts,writer_codes):
 _,_,p=choice_parts(beta,X,codes,starts);ex=np.add.reduceat(X*p[:,None],starts,axis=0)
 hessian=X.T@(X*p[:,None])-ex.T@ex
 group_score=np.add.reduceat(X*(y-p)[:,None],starts,axis=0)
 G=int(max(writer_codes))+1;score=np.zeros((G,X.shape[1]));np.add.at(score,writer_codes,group_score)
 hinv=np.linalg.inv(hessian);cov=hinv@(score.T@score)@hinv*(G/(G-1));se=np.sqrt(np.diag(cov));pvalues=2*norm.sf(np.abs(beta/se))
 return cov,se,pvalues
def top1_by_set(prob,y,starts):
 lengths=np.diff(np.r_[starts,len(y)])
 return np.array([int(y[s+int(np.argmax(prob[s:s+k]))]) for s,k in zip(starts,lengths)])
