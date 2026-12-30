from pathlib import Path
import os,json,base64,platform,importlib.metadata
R=Path(__file__).resolve().parents[1];os.environ.setdefault('MPLCONFIGDIR',str(R/'runtime/matplotlib'))
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from plotly.offline import get_plotlyjs
F=R/'results/figures';F.mkdir(exist_ok=True);T=R/'results/tables'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#263449','text.color':'#17283c','axes.titleweight':'bold','savefig.facecolor':'white'})
TEAL='#087f8c';BLUE='#4169b1';GRAY='#7e8d9d'
def finish(fig,name):
 fig.savefig(F/(name+'.png'),dpi=180,bbox_inches='tight');fig.savefig(F/(name+'.svg'),bbox_inches='tight');plt.close(fig)
def main():
 summary=json.loads((R/'results/summary.json').read_text());s=pd.read_csv(R/'data/processed/sessions.csv');allq=pd.read_csv(R/'data/processed/requests.csv');q=allq[allq.analysis_eligible==1].copy();c=pd.read_csv(R/'data/processed/candidates.csv');writer=pd.read_csv(T/'writer_acceptance.csv');st=pd.read_csv(T/'stage_acceptance.csv');g=pd.read_csv(T/'gee_primary_coefficients.csv');models=pd.read_csv(T/'model_performance.csv');inc=pd.read_csv(T/'language_increment.csv');aliases=dict(zip(writer.writer_id,writer.writer_alias))
 fig,ax=plt.subplots(figsize=(11,7));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off');ax.set_title('From raw logs to analyzed suggestion displays',loc='left',pad=20,fontsize=17)
 def box(x,y,text,sub,color=TEAL):
  ax.add_patch(FancyBboxPatch((x-.2,y-.065),.4,.13,boxstyle='round,pad=0.015',fc='#eef5f8',ec=color,lw=1.2));ax.text(x,y+.018,text,ha='center',va='center',weight='bold',fontsize=13);ax.text(x,y-.026,sub,ha='center',va='center',fontsize=9,color='#526479')
 left=[('1,447 raw log files','2 files absent from official index'),('1,445 indexed sessions','830 creative sessions outside scope'),('615 argumentative sessions','31 sessions have no displayed sets'),('584 sessions with displays','47 identifiable writer IDs')]
 for i,(title,sub) in enumerate(left):
  y=.85-i*.22;box(.24,y,title,sub)
  if i:ax.annotate('',xy=(.24,y+.08),xytext=(.24,y+.14),arrowprops=dict(arrowstyle='->',color=GRAY,lw=1.5))
 for y,title,sub in [(.8,'6,348 displayed sets','GET keypresses are not separate displays'),(.49,'6,345 resolved sets','3 unresolved final displays excluded'),(.18,'4,645 selected / 1,700 unselected','At least one candidate selected per set')]:box(.76,y,title,sub,BLUE)
 for y in [.49,.18]:ax.annotate('',xy=(.76,y+.08),xytext=(.76,y+.23),arrowprops=dict(arrowstyle='->',color=GRAY,lw=1.5))
 ax.annotate('',xy=(.54,.8),xytext=(.46,.41),arrowprops=dict(arrowstyle='->',color=GRAY,connectionstyle='angle,angleA=0,angleB=-90,rad=8'))
 ax.text(.5,-.03,'All 615 session-level display and selection counts match the supplied metadata.',ha='center',fontsize=10,color='#526479');finish(fig,'01_data_flow')
 fig,ax=plt.subplots(figsize=(8.4,5.2));x=np.arange(3);ax.errorbar(x,st.acceptance_rate*100,yerr=np.array([st.acceptance_rate-st.ci_low,st.ci_high-st.acceptance_rate])*100,fmt='o-',color=TEAL,capsize=6,lw=2,ms=8)
 for i,row in st.iterrows():ax.text(i+.09,row.acceptance_rate*100+1.1,f'{row.acceptance_rate:.1%}\nn = {row.rounds:,}',ha='left',fontsize=10)
 ax.set(xticks=x,xticklabels=st.stage,xlim=(-.25,2.6),ylim=(58,84),ylabel='Selected sets (%)',xlabel='Thirds of elapsed session time');ax.set_title('Selection declines across the writing session',loc='left',pad=15);ax.grid(axis='y',alpha=.15);fig.text(.12,-.005,'95% intervals: writer-cluster bootstrap (1,000 resamples). Time stages are retrospective.',fontsize=9,color=GRAY);finish(fig,'02_stage_acceptance')
 fig,axes=plt.subplots(1,2,figsize=(11,4.5));axes[0].hist(writer.acceptance_rate*100,bins=np.arange(0,110,10),color=TEAL,edgecolor='white');axes[0].set(xlabel='Individual writer selection rate (%)',ylabel='Number of writers',xlim=(0,100),title='Variation across 47 writer IDs');axes[1].scatter(writer['rounds'],writer.acceptance_rate*100,s=45,alpha=.8,c=BLUE);axes[1].set(xlabel='Analyzed sets per writer',ylabel='Selection rate (%)',ylim=(0,105),title='Unequal contributions to the dataset');fig.tight_layout();finish(fig,'03_writer_variation')
 names={'z_log_context_words':'Context length (log)','z_log_suggestion_words':'Suggestion length (log)','z_log_query_index':'Display index (log)','z_log_elapsed_seconds':'Elapsed time (log)','z_candidate_count':'Number of candidates','z_jaccard':'Context lexical overlap','z_hedge_fraction':'Hedge-marker candidate fraction','z_connector_fraction':'Connector-marker candidate fraction'}
 z=g[g.feature.isin(names)].copy().iloc[::-1];fig,ax=plt.subplots(figsize=(10.5,5.5));ys=np.arange(len(z))
 for y,(_,row) in zip(ys,z.iterrows()):
  col=TEAL if 'fraction' in row.feature else BLUE;ax.errorbar(row.odds_ratio,y,xerr=[[row.odds_ratio-row.ci_low],[row.ci_high-row.odds_ratio]],fmt='o',color=col,capsize=4);ax.text(2.35,y,f'{row.odds_ratio:.2f} [{row.ci_low:.2f}, {row.ci_high:.2f}]',va='center',fontsize=9)
 ax.axvline(1,c=GRAY,ls='--');ax.set(xscale='log',xlim=(.35,4.1),yticks=ys,yticklabels=[names[x] for x in z.feature],xlabel='Adjusted odds ratio per 1 SD increase (95% robust CI)');ax.set_title('Language-marker fractions show no clear adjusted association',loc='left',pad=16);ax.grid(axis='x',alpha=.15);fig.text(.22,-.005,'Binomial GEE; writer-cluster robust covariance; topic and generation condition controlled.',fontsize=9,color=GRAY);finish(fig,'04_feature_associations')
 labels=[('Majority baseline' if r.model=='Dummy' else ('LogReg' if r.model=='LogisticRegression' else 'Random forest')+' / '+r.feature_group) for r in models.itertuples()];fig,axes=plt.subplots(1,3,figsize=(13.2,5.8),sharey=True)
 for ax,key,title in zip(axes,['macro_f1','balanced_accuracy','auroc'],['Macro-F1','Balanced accuracy','AUROC']):
  y=np.arange(len(models));ax.errorbar(models[key],y,xerr=np.array([models[key]-models[key+'_ci_low'],models[key+'_ci_high']-models[key]]),fmt='o',color=TEAL,capsize=3);ax.set(title=title,xlim=(.38,.72),yticks=y,yticklabels=labels);ax.grid(axis='x',alpha=.15)
 axes[0].invert_yaxis();fig.suptitle('Writer-grouped validation: text features help, marker features do not',x=.02,ha='left',fontsize=15,weight='bold');fig.tight_layout(rect=(0,.06,1,.95));fig.text(.22,.005,'A: context/process. B: A + candidate count, length, overlap. C: B + marker fractions.\nIntervals resample writers in fixed out-of-fold predictions; no model retraining in bootstrap.',fontsize=9,color=GRAY);finish(fig,'05_prediction_comparison')
 d=inc[inc.metric.isin(['macro_f1','auroc'])].copy();fig,ax=plt.subplots(figsize=(8.5,4.7));labs=[]
 for i,row in enumerate(d.itertuples()):ax.errorbar(row.difference,i,xerr=[[row.difference-row.ci_low],[row.ci_high-row.difference]],fmt='o',capsize=4,color=TEAL);labs.append(('LogReg' if row.model=='LogisticRegression' else 'Random forest')+' / '+row.metric)
 ax.axvline(0,c=GRAY,ls='--');ax.set(yticks=range(len(d)),yticklabels=labs,xlabel='Performance difference: C minus B');ax.set_title('Adding marker fractions does not improve prediction',loc='left',pad=15);ax.grid(axis='x',alpha=.15);fig.tight_layout();finish(fig,'06_language_increment')
 pilot=json.loads((R/'checkpoints/pilot_sessions.json').read_text());sid=next(x for x in pilot if int(s.loc[s.session_id==x,'displayed_rounds'].iloc[0])>=5);ev=pd.read_csv(R/'data/processed/timeline_events.csv');e=ev[ev.session_id==sid];mapping={'suggestion-get':0,'suggestion-open':1,'suggestion-select':2,'suggestion-close':3,'text-insert':4};fig,ax=plt.subplots(figsize=(11,4.1));duration=s.loc[s.session_id==sid,'duration_seconds'].iloc[0]/60
 for name,y in mapping.items():
  z=e[e.event_name==name];ax.scatter(z.elapsed_seconds/60,np.full(len(z),y),s=22,c=TEAL if y==2 else BLUE,alpha=.8)
 for x0 in [duration/3,2*duration/3]:ax.axvline(x0,c=GRAY,ls=':',lw=1)
 ax.set(yticks=list(mapping.values()),yticklabels=['GET keypress','Candidates displayed','Candidate selected','Menu closed','AI text inserted'],xlabel='Elapsed minutes',ylim=(-.6,4.6));ax.set_title('A recorded collaboration session: request, selection and insertion',loc='left',pad=15);fig.text(.14,-.005,f'Deterministic pilot example: {aliases[s.loc[s.session_id==sid,"writer_id"].iloc[0]]}; session {sid[:8]}. Hover events omitted.',fontsize=9,color=GRAY);fig.tight_layout();finish(fig,'07_session_timeline')
 captions=[('01_data_flow','Dataset selection and display-level exclusions. Zero-display sessions remain in the session table.'),('02_stage_acceptance','Request-weighted selected-set rates by elapsed-time thirds; writer-cluster bootstrap 95% CIs.'),('03_writer_variation','Observed writer rates and contribution sizes; each point is one writer ID.'),('04_feature_associations','Adjusted GEE odds ratios per 1 SD; lexical proxies do not measure academic writing quality.'),('05_prediction_comparison','Pooled OOF metrics under the same five writer-grouped folds; conditional cluster-bootstrap intervals.'),('06_language_increment','Paired C-B differences under the same writer resamples; zero indicates no performance change.'),('07_session_timeline','Actual events from a seeded pilot session, rather than a simulated writing process.')]
 (F/'captions.md').write_text('\n\n'.join('**'+n+'**\n\n'+t for n,t in captions))
 ss=s[s.session_id.isin(q.session_id)].sort_values(['writer_id','prompt_code','session_id']);sessions=[];sidmap={}
 for i,row in enumerate(ss.itertuples()):sidmap[row.session_id]=i;sessions.append(dict(id=row.session_id,writer=aliases[row.writer_id],topic=row.prompt_code,condition=row.generation_condition,duration=round(row.duration_seconds,2)))
 candmap={qid:[[str(x.text),int(x.selected_exact)] for x in frame.itertuples()] for qid,frame in c.groupby('query_id')};queries=[]
 for row in q.itertuples():
  queries.append([sidmap[row.session_id],int(row.query_index),round(row.elapsed_seconds,3),['Early','Middle','Late'].index(row.stage),int(row.label),int(row.candidate_count),round(row.hedge_fraction,4),round(row.connector_fraction,4),round(row.jaccard,4),int(row.context_words),round(row.suggestion_words,2),str(row.context_text)[-400:] if pd.notna(row.context_text) else '',candmap.get(row.query_id,[]),str(row.selected_match),int(row.select_count)])
 events=[[sidmap[x.session_id],round(x.elapsed_seconds,3),x.event_name,x.event_source] for x in ev.itertuples() if x.session_id in sidmap and x.event_name in mapping]
 payload=dict(summary=summary,sessions=sessions,queries=queries,events=events,stages=st.to_dict('records'),models=models.to_dict('records'),increments=inc.to_dict('records'),language=g[g.feature.str.contains('hedge|connector')].fillna('').to_dict('records'))
 (R/'reports/dashboard_data.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')))
 template=(R/'sources/dashboard_template.html').read_text();safejson=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
 html=template.replace('__PLOTLY_JS__',get_plotlyjs()).replace('__EXPERIMENT_DATA__',safejson)
 for name in ['01_data_flow','04_feature_associations','05_prediction_comparison','06_language_increment']:
  html=html.replace('__IMAGE_'+name+'__','data:image/svg+xml;base64,'+base64.b64encode((F/(name+'.svg')).read_bytes()).decode())
 (R/'reports/实验结果可视化.html').write_text(html,encoding='utf-8')
 versions={p:importlib.metadata.version(p) for p in ['numpy','pandas','scipy','scikit-learn','statsmodels','matplotlib','seaborn','plotly','requests','playwright']};versions['python']=platform.python_version();(R/'runtime/versions.json').write_text(json.dumps(versions,indent=2));(R/'requirements.txt').write_text('\n'.join(f'{k}=={v}' for k,v in versions.items() if k!='python')+'\n')
 (R/'checkpoints/visualization_complete.json').write_text(json.dumps(dict(figures=7,html_bytes=len(html.encode()),timeline_example=sid),indent=2));print('RENDERED',7,'figures; HTML bytes',len(html.encode()),flush=True)
if __name__=='__main__':main()

