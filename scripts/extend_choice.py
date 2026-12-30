from pathlib import Path
import json,hashlib,warnings
import numpy as np,pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
from statsmodels.discrete.conditional_models import ConditionalLogit
from choice_model import design,fit_design,choice_parts,objective,cluster_inference,top1_by_set
from extension_stats import WriterBootstrap,save,SEED
R=Path(__file__).resolve().parents[1];E=R/'extensions';A=E/'results/audit';T=E/'results/tables';CB=500
def run():
 q=pd.read_csv(R/'data/processed/requests.csv');c=pd.read_csv(R/'data/processed/candidates.csv');accepted=q[(q.analysis_eligible==1)&(q.label==1)].copy()
 single=accepted[accepted.select_count==1];unique=single[single.selected_match=='unique_exact'];eligible=unique[unique.candidate_count>=2]
 f=c[c.query_id.isin(eligible.query_id)].copy();assert len(eligible)==4350 and len(f)==18300 and f.writer_id.nunique()==47
 f=f.sort_values(['query_id','candidate_position']).reset_index(drop=True);f.to_csv(E/'data/choice_candidates.csv',index=False,encoding='utf-8-sig')
 flow=pd.DataFrame([dict(step='Accepted eligible sets',sets=len(accepted)),dict(step='Exactly one selection',sets=len(single)),dict(step='Unique candidate match',sets=len(unique)),dict(step='At least two candidates',sets=len(eligible))]);save(flow,'choice_sample_flow.csv')
 bypos=f.groupby('candidate_position').selected_exact.agg(exposed='size',selected='sum').reset_index();bypos['position']=bypos.candidate_position+1;bypos['selection_rate_per_exposure']=bypos.selected/bypos.exposed;bypos['share_of_chosen']=bypos.selected/len(eligible);save(bypos,'choice_position_distribution.csv')
 writers=sorted(f.writer_id.unique());wid={w:i for i,w in enumerate(writers)};W=WriterBootstrap(writers,B=CB).W
 inputhash=hashlib.sha256((R/'data/processed/candidates.csv').read_bytes()+(R/'data/processed/requests.csv').read_bytes()).hexdigest()[:12]
 allcoefs=[];validation=[];fitinfo=[];bootstrap_records=[]
 for position,name in [(False,'Text_only'),(True,'Position_adjusted')]:
  data,X,y,codes,starts,names,scales=design(f,position)
  fit=fit_design(X,y,codes,starts);assert fit['converged'],fit;beta=fit['beta']
  groupwriters=data.iloc[starts].writer_id.map(wid).to_numpy();cov,se,pvals=cluster_inference(beta,X,y,codes,starts,groupwriters)
  robust_lo=beta-1.959963984540054*se;robust_hi=beta+1.959963984540054*se
  # Exact likelihood/score comparison on the full dataset, plus parameter check on 400 sets.
  reference=ConditionalLogit(y,X,groups=data.query_id.to_numpy());loss,grad=objective(beta,X,y,codes,starts)
  llerr=abs(reference.loglike(beta)+loss*len(starts));gerr=float(np.max(np.abs(reference.score(beta)+grad*len(starts))))
  assert llerr<1e-6 and gerr<1e-5
  cut=int(starts[400]) if len(starts)>400 else len(data);ss=starts[:400];cc=codes[:cut]
  check=fit_design(X[:cut],y[:cut],cc,ss)
  with warnings.catch_warnings(record=True):
   ref_fit=ConditionalLogit(y[:cut],X[:cut],groups=data.iloc[:cut].query_id.to_numpy()).fit(method='newton',maxiter=100,disp=False)
  pdiff=float(np.max(np.abs(check['beta']-ref_fit.params)));assert pdiff<1e-3,pdiff
  validation.append(dict(model=name,likelihood_absolute_error=llerr,score_max_absolute_error=gerr,reference_parameter_max_difference=pdiff,reference_fit_sets=400,status='passed'))
  path=E/'checkpoints'/f'choice_bootstrap_{name}_{inputhash}_v1.json';done=json.loads(path.read_text()) if path.exists() else []
  for b in range(len(done),CB):
   weights=W[b,groupwriters];res=fit_design(X,y,codes,starts,weights=weights,initial=beta);done.append(dict(bootstrap=b,converged=res['converged'],gradient_max=res['gradient_max'],beta=res['beta'].tolist()))
   if (b+1)%25==0:
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(done));tmp.replace(path);print('BOOTSTRAP',name,b+1,'/',CB,flush=True)
  bs=np.array([r['beta'] for r in done if r['converged']]);assert len(bs)>=450,len(bs);blo,bhi=np.quantile(bs,[.025,.975],axis=0)
  for k,feature in enumerate(names):
   allcoefs.append(dict(model=name,feature=feature,coefficient=beta[k],odds_ratio=np.exp(beta[k]),robust_ci_low=np.exp(robust_lo[k]),robust_ci_high=np.exp(robust_hi[k]),bootstrap_ci_low=np.exp(blo[k]),bootstrap_ci_high=np.exp(bhi[k]),p_value=pvals[k],bootstrap_success=len(bs),sets=len(starts),candidates=len(data),writers=len(writers),scale='1 SD' if feature in ['log_word_count','jaccard'] else 'indicator 1 versus 0'))
  for r in done:
   for k,feature in enumerate(names):bootstrap_records.append(dict(model=name,bootstrap=r['bootstrap'],converged=r['converged'],feature=feature,coefficient=r['beta'][k]))
  fitinfo.append(dict(model=name,converged=fit['converged'],gradient_max=fit['gradient_max'],mean_negative_loglikelihood=fit['loss'],iterations=fit['iterations'],bootstrap_success=len(bs),continuous_means=scales[0].tolist(),continuous_stds=scales[1].tolist()))
  print('CHOICE_FIT',name,fitinfo[-1],flush=True)
 coef=pd.DataFrame(allcoefs);coef['p_holm_language']=np.nan
 for name in coef.model.unique():
  ix=(coef.model==name)&coef.feature.isin(['hedge_present','connector_present']);coef.loc[ix,'p_holm_language']=multipletests(coef.loc[ix,'p_value'],method='holm')[1]
 save(coef,'choice_coefficients.csv');save(pd.DataFrame(bootstrap_records),'choice_bootstrap_coefficients.csv');(A/'choice_reference_validation.json').write_text(json.dumps(validation,indent=2));(A/'choice_fit_info.json').write_text(json.dumps(fitinfo,indent=2))
 # Conditional prediction with the existing writer fold mapping.
 folds=pd.read_csv(R/'results/tables/writer_folds.csv').set_index('writer_id').test_fold.to_dict();f['fold']=f.writer_id.map(folds)
 group_rows=[]
 for qid,g in f.groupby('query_id',sort=True):
  y=g.selected_exact.to_numpy();short=int(np.argmin(g.word_count.to_numpy()))
  group_rows.append(dict(query_id=qid,writer_id=g.iloc[0].writer_id,fold=int(g.iloc[0]['fold']),candidate_count=len(g),chosen_position=int(g.loc[g.selected_exact==1,'candidate_position'].iloc[0])+1,First_position=int(y[0]),Shortest_candidate=int(y[short]),Uniform_expected=1/len(g)))
 group=pd.DataFrame(group_rows);oof=[];cache=E/'checkpoints/choice_prediction';cache.mkdir(exist_ok=True)
 for position,name in [(False,'Text_only'),(True,'Position_adjusted')]:
  fold_acc=[]
  for k in range(5):
   train=f[f.fold!=k];test=f[f.fold==k];assert set(train.writer_id).isdisjoint(test.writer_id)
   tr,X,y,codes,starts,names,scales=design(train,position);te,XT,yT,cT,sT,_,_=design(test,position,scales=scales)
   checkpoint=cache/f'{name}_{k}_{inputhash}_v1.csv'
   if checkpoint.exists():
    old=pd.read_csv(checkpoint);assert old.query_id.tolist()==te.query_id.tolist() and old.candidate_position.tolist()==te.candidate_position.tolist();probs=old.probability.to_numpy()
   else:
    fit=fit_design(X,y,codes,starts);assert fit['converged'];probs=choice_parts(fit['beta'],XT,cT,sT)[2]
    pd.DataFrame(dict(query_id=te.query_id,candidate_position=te.candidate_position,probability=probs)).to_csv(checkpoint,index=False)
   assert np.allclose(np.add.reduceat(probs,sT),1)
   correct=top1_by_set(probs,yT,sT);fold_acc.extend([dict(query_id=te.iloc[s].query_id,correct=int(v)) for s,v in zip(sT,correct)])
   for j,row in enumerate(te.itertuples()):oof.append(dict(model=name,query_id=row.query_id,writer_id=row.writer_id,fold=k,candidate_position=row.candidate_position,selected_exact=int(yT[j]),probability=float(probs[j])))
  group=group.merge(pd.DataFrame(fold_acc).rename(columns={'correct':name}),on='query_id',validate='one_to_one')
 save(pd.DataFrame(oof),'choice_oof_predictions.csv');save(group,'choice_oof_group_metrics.csv')
 wb=WriterBootstrap(writers);metrics=[];boots={}
 for name in ['Uniform_expected','First_position','Shortest_candidate','Text_only','Position_adjusted']:
  st,bs=wb.ratio(group,group[name]);metrics.append(dict(model=name,metric='within_set_top1_accuracy',**st));boots[name]=bs
 save(pd.DataFrame(metrics),'choice_prediction_performance.csv')
 diffs=[]
 for left,right in [('Position_adjusted','First_position'),('Position_adjusted','Text_only')]:
  point=float((group[left]-group[right]).mean());bb=boots[left]-boots[right];lo,hi=np.quantile(bb,[.025,.975]);diffs.append(dict(contrast=left+' - '+right,difference=point,ci_low=lo,ci_high=hi))
 save(pd.DataFrame(diffs),'choice_prediction_contrasts.csv')
 summary=dict(sets=len(eligible),candidates=len(f),writers=len(writers),models=fitinfo,prediction_metrics=metrics,prediction_contrasts=diffs)
 (E/'checkpoints/choice_analysis_complete.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':run()
