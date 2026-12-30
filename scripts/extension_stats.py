from pathlib import Path
import os,json,warnings
import numpy as np,pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
R=Path(__file__).resolve().parents[1];E=R/'extensions';T=E/'results/tables';A=E/'results/audit';SEED=20261118;B=1000
def save(df,name):df.to_csv(T/name,index=False,encoding='utf-8-sig')
class WriterBootstrap:
 def __init__(self,writers,B=B,seed=SEED):
  self.writers=sorted(set(writers));self.codes={w:i for i,w in enumerate(self.writers)};self.G=len(self.writers)
  self.W=np.random.default_rng(seed).multinomial(self.G,np.full(self.G,1/self.G),size=B)
 def ratio(self,frame,numerator,denominator=None):
  ix=frame.writer_id.map(self.codes).to_numpy();num=np.asarray(numerator,float);den=np.ones(len(frame)) if denominator is None else np.asarray(denominator,float)
  N=np.bincount(ix,weights=num,minlength=self.G);D=np.bincount(ix,weights=den,minlength=self.G);db=self.W@D
  boot=np.divide(self.W@N,db,out=np.full(len(db),np.nan),where=db>0)
  lo,hi=np.nanquantile(boot,[.025,.975])
  return dict(estimate=float(num.sum()/den.sum()),ci_low=float(lo),ci_high=float(hi),records=len(frame),writers=frame.writer_id.nunique(),bootstrap_valid=int(np.isfinite(boot).sum())),boot
def run():
 ins=pd.read_csv(E/'data/insertions.csv');marks=pd.read_csv(E/'data/markers.csv');boot=WriterBootstrap(ins.writer_id)
 fate=[]
 for cat in ['all','some','none']:
  st,_=boot.ratio(ins,(ins.fate_final==cat).astype(int));fate.append(dict(fate=cat,count=int((ins.fate_final==cat).sum()),**st))
 save(pd.DataFrame(fate),'retention_final_fates.csv')
 overall=[]
 for name,values,den in [('original_letter_retention_mean',ins.retention_fraction_final,None),('original_letter_retention_character_weighted',ins.remaining_letters,ins.original_letters),('user_edit_any',ins.user_edited_final,None)]:
  st,_=boot.ratio(ins,values,den);overall.append(dict(metric=name,**st))
 save(pd.DataFrame(overall),'retention_final_overall.csv')
 windows=[];stage_rows=[]
 for h in [30,60,120]:
  f=ins[ins[f'eligible_{h}']==1]
  metrics=[('any_original_letter_loss',f[f'loss_{h}']),('any_user_edit',f[f'user_edit_{h}']),('mean_original_letter_retention',f[f'retention_fraction_{h}'])]
  for name,values in metrics:
   st,_=boot.ratio(f,values);windows.append(dict(horizon_seconds=h,metric=name,**st))
  for stage in ['Early','Middle','Late']:
   g=f[f.stage==stage]
   for metric,column in [('letter_loss',f'loss_{h}'),('user_edit',f'user_edit_{h}')]:
    st,_=boot.ratio(g,g[column]);stage_rows.append(dict(horizon_seconds=h,stage=stage,metric=metric,events=int(g[column].sum()),**st))
 save(pd.DataFrame(windows),'retention_fixed_windows.csv');save(pd.DataFrame(stage_rows),'retention_by_stage.csv')
 setf=ins.groupby(['query_id','writer_id'],as_index=False)[['original_letters','remaining_letters']].sum()
 setf['fate']=np.where(setf.remaining_letters==setf.original_letters,'all',np.where(setf.remaining_letters==0,'none','some'))
 save(setf,'retention_per_selected_set.csv');save(setf.groupby('fate').size().rename('sets').reset_index(),'retention_set_fates.csv')
 # Compare marker endpoints in the SAME >=60s insertion cohort.
 marker_rows=[]
 for family in ['hedge','connector']:
  m=marks[(marks.family==family)&marks.intact_60.notna()]
  for endpoint in ['60','final']:
   st,_=boot.ratio(m,m['intact_'+endpoint]);marker_rows.append(dict(family=family,endpoint=endpoint,intact=int(m['intact_'+endpoint].sum()),**st))
 save(pd.DataFrame(marker_rows),'marker_retention_same_cohort.csv')
 # Right-censored KM; resample entire writers for interval estimation.
 d=ins[ins.original_letters>0];tm=d.survival_time.to_numpy();event=d.survival_event.to_numpy();wi=d.writer_id.map(boot.codes).to_numpy()
 ets=np.unique(tm[(event==1)&(tm<=180)]);risk=[];nume=[]
 for t in ets:
  risk.append(np.bincount(wi,weights=tm>=t,minlength=boot.G));nume.append(np.bincount(wi,weights=(tm==t)&(event==1),minlength=boot.G))
 risk=np.asarray(risk);nume=np.asarray(nume);point=np.cumprod(1-nume.sum(axis=1)/risk.sum(axis=1))
 rb=boot.W@risk.T;eb=boot.W@nume.T;frac=np.divide(eb,rb,out=np.zeros_like(eb),where=rb>0);sb=np.cumprod(1-frac,axis=1)
 grid=np.unique(np.r_[0,ets,30,60,120,180]);curve=[]
 for t in grid:
  j=np.searchsorted(ets,t,side='right')-1;surv=point[j] if j>=0 else 1.;bs=sb[:,j] if j>=0 else np.ones(B);lo,hi=np.quantile(bs,[.025,.975])
  curve.append(dict(seconds=t,survival=surv,ci_low=lo,ci_high=hi,at_risk=int((tm>=t).sum()),cumulative_events=int(((tm<=t)&(event==1)).sum())))
 save(pd.DataFrame(curve),'retention_km.csv')
 from statsmodels.duration.survfunc import SurvfuncRight
 ref=SurvfuncRight(tm,event)
 for row in curve:
  j=np.searchsorted(ref.surv_times,row['seconds'],side='right')-1;expected=ref.surv_prob[j] if j>=0 else 1.;assert abs(row['survival']-expected)<1e-12
 (A/'km_reference_check.json').write_text(json.dumps(dict(status='passed',max_difference_below=1e-12,reference='statsmodels.SurvfuncRight'),indent=2))
 # Prespecified language association only when event information is adequate.
 d=ins[ins.eligible_60==1].copy();gee_status=dict(eligible=len(d),events=int(d.loss_60.sum()),writers=d.writer_id.nunique())
 if d.loss_60.sum()>=100 and d.writer_id.nunique()>=20:
  for raw,name in [('word_count','log_words'),('context_words','log_context'),('elapsed_seconds','log_elapsed')]:
   values=np.log1p(d[raw]);d['z_'+name]=(values-values.mean())/values.std(ddof=0)
  d['outcome']=d.loss_60.astype(int)
  formula='outcome ~ z_log_words + z_log_context + z_log_elapsed + hedge_present + connector_present + C(prompt_code) + C(generation_condition)'
  with warnings.catch_warnings(record=True) as ws:
   warnings.simplefilter('always');res=sm.GEE.from_formula(formula,groups='writer_id',data=d,family=sm.families.Binomial(),cov_struct=sm.cov_struct.Independence()).fit(maxiter=200)
  ci=res.conf_int();g=pd.DataFrame([dict(feature=f,coefficient=res.params[f],odds_ratio=np.exp(res.params[f]),ci_low=np.exp(ci.loc[f,0]),ci_high=np.exp(ci.loc[f,1]),p_value=res.pvalues[f],converged=bool(res.converged)) for f in res.params.index]);g['p_holm_language']=np.nan;ix=g.feature.isin(['hedge_present','connector_present']);g.loc[ix,'p_holm_language']=multipletests(g.loc[ix,'p_value'],method='holm')[1];save(g,'retention_gee_60.csv');(A/'retention_gee_60_summary.txt').write_text(str(res.summary())+'\n'+formula+'\n'+str([str(w.message) for w in ws]));gee_status.update(status='fitted',converged=bool(res.converged))
 else:gee_status.update(status='descriptive_only',reason='fewer than 100 events or 20 writers')
 (A/'retention_gee_status.json').write_text(json.dumps(gee_status,indent=2))
 # Paired stage analyses preserve both levels of averaging.
 q=pd.read_csv(R/'data/processed/requests.csv');q=q[q.analysis_eligible==1]
 bywriter=q.groupby(['writer_id','stage']).label.mean().unstack()
 paired=bywriter.dropna(subset=['Early','Late']).reset_index();paired['difference']=paired.Late-paired.Early
 st,_=boot.ratio(paired,paired.difference);contrasts=[dict(analysis='paired_writer',paired_sessions=None,**st)]
 save(paired,'paired_stage_writers.csv')
 bysession=q.groupby(['session_id','writer_id','stage']).label.mean().unstack().dropna(subset=['Early','Late']).reset_index();bysession['difference']=bysession.Late-bysession.Early
 pw=bysession.groupby('writer_id',as_index=False).difference.mean();st,_=boot.ratio(pw,pw.difference);contrasts.append(dict(analysis='paired_session_then_writer',paired_sessions=len(bysession),**st))
 pooled=pd.read_csv(R/'results/tables/stage_contrast.csv').iloc[0];contrasts.append(dict(analysis='original_pooled',paired_sessions=None,estimate=pooled.difference,ci_low=pooled.ci_low,ci_high=pooled.ci_high,records=len(q),writers=q.writer_id.nunique(),bootstrap_valid=1000))
 save(bysession,'paired_stage_sessions.csv');save(pd.DataFrame(contrasts),'paired_stage_contrasts.csv')
 summary=dict(insertions=len(ins),fixed_60_eligible=int((ins.eligible_60==1).sum()),fates={r['fate']:r['count'] for r in fate},markers=len(marks),marker_60_cohort=len(marks[marks.intact_60.notna()]),retention_gee=gee_status,paired_contrasts=contrasts)
 (E/'checkpoints/retention_analysis_complete.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':run()
