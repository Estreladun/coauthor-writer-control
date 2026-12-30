"""Cluster-aware descriptions, GEE associations and writer-grouped OOF prediction."""
from pathlib import Path
import os,json,time,warnings,hashlib
R=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(R/'runtime/matplotlib'))
import numpy as np,pandas as pd
from scipy.special import expit
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
from sklearn.model_selection import GroupKFold
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import f1_score,balanced_accuracy_score,roc_auc_score,confusion_matrix
SEED=20261117;B=1000
T=R/'results/tables';A=R/'results/audit';T.mkdir(exist_ok=True);A.mkdir(exist_ok=True)
def save(df,name):df.to_csv(T/name,index=False,encoding='utf-8-sig')
def metric(y,p):
 pred=(p>=0.5).astype(int)
 return dict(macro_f1=f1_score(y,pred,average='macro',labels=[0,1],zero_division=0),balanced_accuracy=balanced_accuracy_score(y,pred),auroc=roc_auc_score(y,p))
def main():
 began=time.time();allq=pd.read_csv(R/'data/processed/requests.csv');s=pd.read_csv(R/'data/processed/sessions.csv');q=allq.loc[allq.analysis_eligible==1].copy().reset_index(drop=True);q['label']=q.label.astype(int)
 assert s.session_id.nunique()==615
 assert s.query_count_match.eq(1).all() and s.selection_count_match.eq(1).all()
 assert s.replay_errors.sum()==0 and s.orphan_select.sum()==0
 writers=sorted(q.writer_id.unique());wid={w:i for i,w in enumerate(writers)};n=len(writers);wi=q.writer_id.map(wid).to_numpy();rng=np.random.default_rng(SEED);W=rng.multinomial(n,np.full(n,1/n),size=B)
 def cluster_rate(frame):
  g=frame.groupby('writer_id').label.agg(['sum','size']).reindex(writers,fill_value=0);num=g['sum'].to_numpy();den=g['size'].to_numpy();rates=(W@num)/(W@den)
  return float(num.sum()/den.sum()),np.quantile(rates,[.025,.975]),rates
 stage_rows=[];stageboots={}
 for stage in ['Early','Middle','Late']:
  x=q[q.stage==stage];rate,ci,boot=cluster_rate(x);stageboots[stage]=boot;stage_rows.append(dict(stage=stage,rounds=len(x),accepted=int(x.label.sum()),writers=x.writer_id.nunique(),acceptance_rate=rate,ci_low=ci[0],ci_high=ci[1],equal_writer_rate=x.groupby('writer_id').label.mean().mean()))
 save(pd.DataFrame(stage_rows),'stage_acceptance.csv')
 overall,ci,_=cluster_rate(q);contrast=stageboots['Late']-stageboots['Early'];save(pd.DataFrame([dict(contrast='Late - Early',difference=stage_rows[2]['acceptance_rate']-stage_rows[0]['acceptance_rate'],ci_low=np.quantile(contrast,.025),ci_high=np.quantile(contrast,.975))]),'stage_contrast.csv')
 writer=q.groupby('writer_id').label.agg(rounds='size',accepted='sum',acceptance_rate='mean').reset_index();writer['writer_alias']=['W'+str(i+1).zfill(2) for i in range(len(writer))];save(writer,'writer_acceptance.csv')
 topic=q.groupby('prompt_code').label.agg(rounds='size',accepted='sum',acceptance_rate='mean').reset_index();save(topic,'topic_acceptance.csv')
 cond=q.groupby('generation_condition').label.agg(rounds='size',accepted='sum',acceptance_rate='mean').reset_index();save(cond,'generation_acceptance.csv')
 save(allq.groupby(['resolution','analysis_eligible'],dropna=False).size().rename('rounds').reset_index(),'round_disposition.csv')
 save(s[['session_id','writer_id','prompt_code','displayed_rounds','metadata_num_query','selected_events','metadata_num_selected','query_count_match','selection_count_match','replay_errors','snapshot_comparisons','snapshot_mismatches','orphan_select','api_insert_confirmations']],'session_reconciliation.csv')
 save(q[['log_context_words','log_suggestion_words','log_query_index','log_elapsed_seconds','candidate_count','jaccard','hedge_fraction','connector_fraction']].describe().T.reset_index(names='feature'),'feature_descriptives.csv')
 base=['log_context_words','log_suggestion_words','log_query_index','log_elapsed_seconds','candidate_count','jaccard']
 def gee(frame,lang,name):
  data=frame.copy();numeric=base+lang;terms=[];scales=[]
  for f in numeric:
   mean=data[f].mean();std=data[f].std(ddof=0)
   if std<1e-12:continue
   data['z_'+f]=(data[f]-mean)/std;terms.append('z_'+f);scales.append(dict(feature=f,mean=mean,std=std,model=name))
  formula='label ~ '+' + '.join(terms)+' + C(prompt_code) + C(generation_condition)'
  with warnings.catch_warnings(record=True) as ws:
   warnings.simplefilter('always');result=sm.GEE.from_formula(formula,groups='writer_id',data=data,family=sm.families.Binomial(),cov_struct=sm.cov_struct.Independence()).fit(maxiter=200)
  (A/(name+'_summary.txt')).write_text(str(result.summary())+'\nFormula: '+formula+'\nWarnings: '+str([str(w.message) for w in ws]))
  ci=result.conf_int();rows=[]
  for term in result.params.index:
   rows.append(dict(model=name,feature=term,coefficient=result.params[term],odds_ratio=np.exp(result.params[term]),ci_low=np.exp(ci.loc[term,0]),ci_high=np.exp(ci.loc[term,1]),p_value=result.pvalues[term],rounds=len(data),writers=data.writer_id.nunique(),converged=bool(result.converged)))
  out=pd.DataFrame(rows);out['p_holm_language']=np.nan;ix=out.feature.isin(['z_'+f for f in lang]);out.loc[ix,'p_holm_language']=multipletests(out.loc[ix,'p_value'],method='holm')[1]
  save(out,name+'_coefficients.csv');save(pd.DataFrame(scales),name+'_scales.csv');print('GEE',name,'N',len(data),'converged',result.converged,flush=True);return out
 primary=gee(q,['hedge_fraction','connector_fraction'],'gee_primary')
 gee(q,['hedge_density','connector_density'],'gee_density')
 if q[q.candidate_count==5].writer_id.nunique()>20:gee(q[q.candidate_count==5],['hedge_fraction','connector_fraction'],'gee_five_candidates')
 edited=set(allq.loc[allq.prompt_prefix_removed==0,'session_id']);clean=q[~q.session_id.isin(edited)]
 if clean.writer_id.nunique()>20:gee(clean,['hedge_fraction','connector_fraction'],'gee_unedited_prompt')
 # Entire writer identities, rather than sessions or requests, define validation folds.
 cv=GroupKFold(n_splits=5,shuffle=True,random_state=SEED);splits=list(cv.split(q,q.label,q.writer_id));fold=np.full(len(q),-1);foldrows=[]
 for i,(tr,te) in enumerate(splits):
  assert set(q.iloc[tr].writer_id).isdisjoint(set(q.iloc[te].writer_id));assert q.iloc[te].label.nunique()==2
  fold[te]=i
  for w in q.iloc[te].writer_id.unique():foldrows.append(dict(writer_id=w,test_fold=i))
 save(pd.DataFrame(foldrows),'writer_folds.csv')
 numeric_A=['log_context_words','log_query_index','log_elapsed_seconds'];numeric_B=numeric_A+['log_suggestion_words','candidate_count','jaccard'];numeric_C=numeric_B+['hedge_fraction','connector_fraction'];cats=['prompt_code','generation_condition'];groups={'A':numeric_A,'B':numeric_B,'C':numeric_C}
 results=[];bootrows=[];foldmetrics=[];oofrows=[];bootmetrics={};cache=A/'prediction_checkpoints';cache.mkdir(exist_ok=True)
 configs=[('Dummy','Baseline',numeric_A)]+[(model,g,cols) for model in ['LogisticRegression','RandomForest'] for g,cols in groups.items()]
 fingerprint=hashlib.sha256((R/'data/processed/requests.csv').read_bytes()).hexdigest()[:12]+'_v1'
 for model,g,cols in configs:
  probs=np.full(len(q),np.nan)
  for i,(tr,te) in enumerate(splits):
   path=cache/f'{fingerprint}_{model}_{g}_{i}.csv'
   if path.exists():
    old=pd.read_csv(path);assert old.query_id.tolist()==q.iloc[te].query_id.tolist();p=old.probability.to_numpy()
   else:
    transform=ColumnTransformer([('numeric',StandardScaler(),cols),('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cats)],sparse_threshold=0)
    if model=='Dummy':clf=DummyClassifier(strategy='most_frequent')
    elif model=='LogisticRegression':clf=LogisticRegression(C=1,class_weight='balanced',max_iter=2000,random_state=SEED)
    else:clf=RandomForestClassifier(n_estimators=200,max_depth=6,min_samples_leaf=15,class_weight='balanced_subsample',random_state=SEED,n_jobs=4)
    pipeline=Pipeline([('preprocess',transform),('classifier',clf)]);pipeline.fit(q.iloc[tr],q.iloc[tr].label);p=pipeline.predict_proba(q.iloc[te])[:,1]
    pd.DataFrame(dict(query_id=q.iloc[te].query_id,probability=p)).to_csv(path,index=False)
   probs[te]=p;foldmetrics.append(dict(model=model,feature_group=g,fold=i,train_rounds=len(tr),test_rounds=len(te),train_writers=q.iloc[tr].writer_id.nunique(),test_writers=q.iloc[te].writer_id.nunique(),**metric(q.iloc[te].label.to_numpy(),p)))
  assert np.isfinite(probs).all();y=q.label.to_numpy();pred=probs>=.5
  counts=[np.bincount(wi,weights=((y==yt)&(pred==pt)),minlength=n) for yt,pt in [(1,1),(0,1),(1,0),(0,0)]];tp,fp,fn,tn=[W@v for v in counts]
  f1p=2*tp/np.maximum(2*tp+fp+fn,1);f1n=2*tn/np.maximum(2*tn+fp+fn,1);boots={'macro_f1':(f1p+f1n)/2,'balanced_accuracy':.5*(tp/np.maximum(tp+fn,1)+tn/np.maximum(tn+fp,1)),'auroc':np.array([roc_auc_score(y,probs,sample_weight=w[wi]) for w in W])}
  point=metric(y,probs);row=dict(model=model,feature_group=g,rounds=len(q),writers=n)
  for key,value in point.items():row[key]=value;row[key+'_ci_low'],row[key+'_ci_high']=np.quantile(boots[key],[.025,.975])
  results.append(row);bootmetrics[(model,g)]=boots
  for j in range(B):bootrows.append(dict(model=model,feature_group=g,bootstrap=j,**{k:v[j] for k,v in boots.items()}))
  for j in range(len(q)):oofrows.append(dict(query_id=q.iloc[j].query_id,writer_id=q.iloc[j].writer_id,fold=fold[j],label=int(y[j]),model=model,feature_group=g,probability=float(probs[j]),prediction=int(pred[j])))
  cm=confusion_matrix(y,pred,labels=[0,1]);save(pd.DataFrame([dict(model=model,feature_group=g,true_class=yt,predicted_class=pt,count=int(cm[yt,pt])) for yt in [0,1] for pt in [0,1]]),f'confusion_{model}_{g}.csv')
  save(pd.DataFrame(results),'model_performance.csv');print('MODEL',model,g,point,flush=True)
 save(pd.DataFrame(foldmetrics),'model_fold_metrics.csv');save(pd.DataFrame(oofrows),'oof_predictions.csv');save(pd.DataFrame(bootrows),'model_bootstrap_metrics.csv')
 improvements=[]
 for model in ['LogisticRegression','RandomForest']:
  for key in ['macro_f1','balanced_accuracy','auroc']:
   d=bootmetrics[(model,'C')][key]-bootmetrics[(model,'B')][key];rB=next(r for r in results if r['model']==model and r['feature_group']=='B');rC=next(r for r in results if r['model']==model and r['feature_group']=='C');improvements.append(dict(model=model,metric=key,contrast='C - B',difference=rC[key]-rB[key],ci_low=np.quantile(d,.025),ci_high=np.quantile(d,.975)))
 save(pd.DataFrame(improvements),'language_increment.csv')
 # A descriptive comparison of chosen candidates and their competitors within accepted sets.
 cand=pd.read_csv(R/'data/processed/candidates.csv');accepted_ids=set(q.loc[q.label==1,'query_id']);paired=[]
 for qid,g in cand[cand.query_id.isin(accepted_ids)].groupby('query_id'):
  chosen=g[g.selected_exact==1];other=g[g.selected_exact==0]
  if len(chosen)!=1 or other.empty:continue
  row=dict(query_id=qid,writer_id=g.iloc[0].writer_id)
  for f in ['word_count','hedge_density','connector_density','jaccard']:row[f+'_chosen_minus_other']=chosen.iloc[0][f]-other[f].mean()
  paired.append(row)
 save(pd.DataFrame(paired),'candidate_choice_descriptive.csv')
 summary=dict(seed=SEED,bootstrap_replicates=B,analyzed_sessions=int(q.session_id.nunique()),metadata_sessions=len(s),writers=n,displayed_rounds=len(allq),eligible_rounds=len(q),accepted_rounds=int(q.label.sum()),acceptance_rate=overall,acceptance_ci_low=ci[0],acceptance_ci_high=ci[1],equal_writer_acceptance=writer.acceptance_rate.mean(),excluded_rounds=len(allq)-len(q),raw_get_events=int(s.raw_get_events.sum()),reopened_rounds=int((allq.reopen_count>0).sum()),edited_prompt_sessions=len(edited),elapsed_seconds=time.time()-began)
 (R/'results/summary.json').write_text(json.dumps(summary,indent=2));(R/'checkpoints/analysis_complete.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
