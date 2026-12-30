from pathlib import Path
import pandas as pd,numpy as np,json
R=Path(__file__).resolve().parents[1];c=pd.read_csv(R/'data/processed/candidates.csv');q=pd.read_csv(R/'data/processed/requests.csv');c=c[c.query_id.isin(q.loc[q.analysis_eligible==1,'query_id'])].copy();c['candidate_id']=c.query_id+'_'+c.candidate_position.astype(str)
groups=[('hedge',c[c.hedge_count>0]),('connector_only',c[(c.hedge_count==0)&(c.connector_count>0)]),('neither',c[(c.hedge_count==0)&(c.connector_count==0)])];out=[]
for label,frame in groups:
 x=frame.sample(n=50,random_state=20261117).copy();x['audit_stratum']=label;out.append(x)
a=pd.concat(out,ignore_index=True);a['audit_id']=np.arange(1,151);a=a.merge(q[['query_id','context_text']],on='query_id',how='left');a['context_excerpt']=a.context_text.fillna('').str[-240:]
cols=['audit_id','candidate_id','audit_stratum','text','hedge_matches','connector_matches','context_excerpt'];a[cols].to_csv(R/'results/audit/language_audit_blinded.csv',index=False,encoding='utf-8-sig')
for low,high in [(1,50),(51,100),(101,150)]:
 part=a[a.audit_id.between(low,high)];(R/f'results/audit/review_batch_{low}.json').write_text(json.dumps(part[cols].fillna('').to_dict('records'),ensure_ascii=False,indent=2))
print('AUDIT_SAMPLE',len(a),a.audit_stratum.value_counts().to_dict())
