"""Render extension figures, a results fact sheet and the offline viewer section."""
from pathlib import Path
import os,json,base64,re,textwrap
R=Path(__file__).resolve().parents[1];E=R/'extensions';F=E/'results/figures';T=E/'results/tables'
os.environ.setdefault('MPLCONFIGDIR',str(R/'runtime/matplotlib'))
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
TEAL='#087f8c';BLUE='#4169b1';ORANGE='#bd762b';GRAY='#77899c'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','text.color':'#17283c','savefig.facecolor':'white'})
def finish(fig,name):
 if name in ['13_choice_prediction','14_paired_stage_robustness']:
  fig.subplots_adjust(bottom=.25)
  for artist in fig.texts:
   if artist.get_position()[1]<.02:artist.set_position((.12,.02));artist.set_text(textwrap.fill(artist.get_text(),width=110))
 fig.savefig(F/(name+'.png'),dpi=240,bbox_inches='tight');fig.savefig(F/(name+'.svg'),bbox_inches='tight');plt.close(fig)
def mdtable(df):
 cols=list(df);return '\n'.join(['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']+['| '+' | '.join(map(str,r))+' |' for r in df.itertuples(index=False,name=None)])
def rate(x):return f'{x:.2%}'
def ci(lo,hi,pct=True):return f'[{lo:.2%}, {hi:.2%}]' if pct else f'[{lo:.3f}, {hi:.3f}]'
def run():
 fate=pd.read_csv(T/'retention_final_fates.csv');setf=pd.read_csv(T/'retention_set_fates.csv').set_index('fate')['sets'].to_dict();km=pd.read_csv(T/'retention_km.csv');win=pd.read_csv(T/'retention_fixed_windows.csv');stage=pd.read_csv(T/'retention_by_stage.csv');pos=pd.read_csv(T/'choice_position_distribution.csv');coef=pd.read_csv(T/'choice_coefficients.csv');perf=pd.read_csv(T/'choice_prediction_performance.csv');paired=pd.read_csv(T/'paired_stage_contrasts.csv');markers=pd.read_csv(T/'marker_retention_same_cohort.csv');gee=pd.read_csv(T/'retention_gee_60.csv')
 fig,ax=plt.subplots(figsize=(11.5,5.5));ax.axis('off');ax.set(xlim=(0,1),ylim=(0,1));ax.set_title('From selection to final source-letter retention',loc='left',pad=20,fontsize=16)
 def box(x,y,title,sub,w=.27,color=TEAL):
  ax.add_patch(FancyBboxPatch((x-w/2,y-.075),w,.15,boxstyle='round,pad=.01',fc='#eef5f8',ec=color));ax.text(x,y+.02,title,ha='center',va='center',weight='bold',fontsize=12);ax.text(x,y-.028,sub,ha='center',va='center',fontsize=9,color=GRAY)
 box(.16,.58,'6,345 analyzed sets','At least one selected?');box(.49,.76,'1,700 unselected','No suggestion inserted',color=GRAY);box(.49,.38,'4,645 selected sets','4,649 insertion events')
 for y in [.76,.38]:ax.annotate('',xy=(.34,y),xytext=(.31,.58),arrowprops=dict(arrowstyle='->',color=GRAY))
 fates=[('all','All source letters retained'),('some','Some source letters retained'),('none','All source letters removed')]
 for (key,label),y in zip(fates,[.78,.48,.18]):
  box(.84,y,f'{setf[key]:,} sets',label,w=.29,color=BLUE);ax.annotate('',xy=(.68,y),xytext=(.64,.38),arrowprops=dict(arrowstyle='->',color=GRAY))
 fig.text(.1,.01,'Final fate is aggregated within selected sets. Retention concerns original Latin letters, not meaning or writing quality.',fontsize=9,color=GRAY);finish(fig,'08_selection_to_retention')
 fig,ax=plt.subplots(figsize=(9.5,5.5));ax.step(km.seconds,km.survival*100,where='post',color=TEAL,lw=2);ax.fill_between(km.seconds,km.ci_low*100,km.ci_high*100,step='post',color=TEAL,alpha=.15);ax.set(xlim=(0,180),ylim=(65,101),xlabel='Seconds since AI insertion',ylabel='No original-letter deletion yet (%)');ax.set_title('Time until the first original AI letter is deleted',loc='left',pad=16);ax.grid(alpha=.15)
 for t in [30,60,120,180]:
  row=km.loc[km.seconds==t].iloc[0];ax.text(t,.02,f'n risk\n{int(row.at_risk):,}',transform=ax.get_xaxis_transform(),ha='center',va='bottom',fontsize=9,color=GRAY)
 fig.text(.1,.005,'Right-censored Kaplan-Meier; writer-bootstrap 95% intervals. Observation ends when the recorded session ends.',fontsize=9,color=GRAY);finish(fig,'09_retention_survival')
 d=stage[stage.horizon_seconds==60];fig,axes=plt.subplots(1,2,figsize=(11.5,4.8),sharey=True)
 for ax,metric,title in zip(axes,['letter_loss','user_edit'],['Any original-letter loss by 60 s','Tracked user edit by 60 s']):
  x=d[d.metric==metric].set_index('stage').loc[['Early','Middle','Late']].reset_index();ys=np.arange(3);ax.errorbar(ys,x.estimate*100,yerr=np.array([x.estimate-x.ci_low,x.ci_high-x.estimate])*100,fmt='o-',capsize=4,color=TEAL);ax.set(xticks=ys,xticklabels=x.stage,title=title,xlim=(-.3,2.6),ylim=(0,max(60,float(d.ci_high.max()*100+8))));ax.grid(axis='y',alpha=.15)
  for i,row in x.iterrows():ax.text(i+.08,row.estimate*100+1,f'{row.estimate:.1%}\nn={row.records:,}',fontsize=9)
 axes[0].set_ylabel('Insertion events (%)');fig.suptitle('Equal 60-second observation windows',x=.02,ha='left',fontsize=16,weight='bold');fig.tight_layout(rect=(0,.07,1,.94));fig.text(.13,.005,'Only insertions with >=60 s follow-up. Tracked edit = source-letter deletion or an internal user insertion.',fontsize=9,color=GRAY);finish(fig,'10_fixed_window_edits')
 fig,axes=plt.subplots(1,2,figsize=(11.5,4.6));axes[0].bar(pos.position,pos.share_of_chosen*100,color=TEAL);axes[0].set(title='Share of selected candidates',xlabel='Displayed candidate position',ylabel='Share (%)',xticks=[1,2,3,4,5],ylim=(0,40));axes[1].bar(pos.position,pos.selection_rate_per_exposure*100,color=BLUE);axes[1].set(title='Selection rate when position is available',xlabel='Displayed candidate position',ylabel='Selected / exposed (%)',xticks=[1,2,3,4,5],ylim=(0,40))
 for ax,col in zip(axes,['share_of_chosen','selection_rate_per_exposure']):
  for row in pos.itertuples():ax.text(row.position,getattr(row,col)*100+1,f'{getattr(row,col):.1%}',ha='center',fontsize=9)
 fig.suptitle('Displayed position is associated with candidate choice',x=.02,ha='left',fontsize=16,weight='bold');fig.tight_layout(rect=(0,.06,1,.94));fig.text(.13,.005,'4,350 single-choice sets, 18,300 displayed candidates. Position is observational, not randomized.',fontsize=9,color=GRAY);finish(fig,'11_candidate_position')
 names={'log_word_count':'Candidate length (log; 1 SD)','jaccard':'Context lexical overlap (1 SD)','hedge_present':'Hedge marker present','connector_present':'Connector marker present','position_2_vs_1':'Position 2 vs 1','position_3_vs_1':'Position 3 vs 1','position_4_vs_1':'Position 4 vs 1','position_5_vs_1':'Position 5 vs 1'}
 d=coef[coef.model=='Position_adjusted'].iloc[::-1];fig,ax=plt.subplots(figsize=(11.5,5.8))
 for y,row in enumerate(d.itertuples()):
  color=TEAL if row.feature in ['hedge_present','connector_present'] else BLUE
  ax.errorbar(row.odds_ratio,y,xerr=[[row.odds_ratio-row.robust_ci_low],[row.robust_ci_high-row.odds_ratio]],fmt='o',color=color,capsize=4);ax.text(1.9,y,f'{row.odds_ratio:.2f} [{row.robust_ci_low:.2f}, {row.robust_ci_high:.2f}]',va='center',fontsize=9)
 ax.set(xscale='log',xlim=(.45,3.2),yticks=range(len(d)),yticklabels=[names[x] for x in d.feature],xlabel='Conditional odds ratio (writer-cluster robust 95% CI)');ax.axvline(1,color=GRAY,ls='--');ax.grid(axis='x',alpha=.15);ax.set_title('Choice among candidates in the same displayed set',loc='left',pad=15);fig.text(.22,.005,'Reference for position indicators: displayed position 1. Binary marker effects: present versus absent.',fontsize=9,color=GRAY);finish(fig,'12_within_set_choice')
 order=['Uniform_expected','Shortest_candidate','First_position','Text_only','Position_adjusted'];d=perf.set_index('model').loc[order].reset_index();labels=['Uniform expected','Shortest candidate','First displayed','Text model','Text + position'];fig,ax=plt.subplots(figsize=(9.5,4.8));y=np.arange(len(d));ax.errorbar(d.estimate*100,y,xerr=np.array([d.estimate-d.ci_low,d.ci_high-d.estimate])*100,fmt='o',capsize=4,color=TEAL)
 for j,row in d.iterrows():ax.text(row.ci_high*100+.7,j,f'{row.estimate:.1%}',va='center',fontsize=10)
 ax.set(yticks=y,yticklabels=labels,xlim=(15,42),xlabel='Within-set top-1 accuracy (%)');ax.invert_yaxis();ax.set_title('Predicting which candidate is selected',loc='left',pad=16);ax.grid(axis='x',alpha=.15);fig.text(.18,.005,'Five-fold writer-held-out evaluation; writer-bootstrap intervals on fixed OOF predictions. Different target from any-selection AUROC.',fontsize=9,color=GRAY);finish(fig,'13_choice_prediction')
 order=['original_pooled','paired_writer','paired_session_then_writer'];d=paired.set_index('analysis').loc[order].reset_index();labels=['Original pooled rounds','Paired within writer','Paired within session,\nthen equal writer weight'];fig,ax=plt.subplots(figsize=(10,4.6));y=np.arange(3);ax.errorbar(d.estimate*100,y,xerr=np.array([d.estimate-d.ci_low,d.ci_high-d.estimate])*100,fmt='o',capsize=5,color=TEAL);ax.axvline(0,color=GRAY,ls='--');ax.set(yticks=y,yticklabels=labels,xlabel='Late minus Early selection rate (percentage points)',xlim=(-23,3));ax.invert_yaxis();ax.set_title('Stage decline persists in paired comparisons',loc='left',pad=16);ax.grid(axis='x',alpha=.15);fig.text(.22,.005,'Paired analyses: 42 writer IDs; the session-paired comparison includes 466 sessions. Targets and weights differ.',fontsize=9,color=GRAY);finish(fig,'14_paired_stage_robustness')
 fig,ax=plt.subplots(figsize=(9,4.7));loc=np.arange(2);colors={'60':TEAL,'final':BLUE}
 for j,endpoint in enumerate(['60','final']):
  d=markers[markers.endpoint.astype(str)==endpoint].set_index('family').loc[['hedge','connector']].reset_index();x=loc+(-.12 if j==0 else .12);ax.errorbar(x,d.estimate*100,yerr=np.array([d.estimate-d.ci_low,d.ci_high-d.estimate])*100,fmt='o',capsize=5,color=colors[endpoint],label='At 60 seconds' if j==0 else 'At recorded session end')
 ax.set(xticks=loc,xticklabels=['Hedge markers (n=185)','Connector markers (n=364)'],ylim=(70,100),ylabel='Original marker span intact (%)');ax.legend(loc='lower left',frameon=False);ax.set_title('Original language-marker spans often remain intact',loc='left',pad=16);ax.grid(axis='y',alpha=.15);fig.text(.1,.005,'Same >=60-second cohort at both endpoints; exact source spans and word boundaries. These are lexical proxies.',fontsize=9,color=GRAY);finish(fig,'15_language_marker_retention')
 captions={
 '08_selection_to_retention':'Display-set flow into final original-letter retention categories. Four selected sets contribute two insertions each; fates are aggregated within each set so flow counts conserve sets.',
 '09_retention_survival':'Right-censored Kaplan-Meier probability of no original Latin-letter deletion since insertion; 1,000 writer-cluster bootstrap intervals. Not semantic retention.',
 '10_fixed_window_edits':'Outcomes after 60 seconds among insertions with sufficient follow-up. Tracked edit captures original-letter deletion or a user insertion inside the original span, not every punctuation edit.',
 '11_candidate_position':'Selection shares and selection per exposed position in 4,350 eligible sets. Later positions are not available in every set; order was not randomized.',
 '12_within_set_choice':'Conditional-logistic odds ratios with writer-cluster robust intervals, controlling displayed position. Continuous predictors per 1 SD, binary predictors present vs absent; bootstrap percentile intervals are in the table.',
 '13_choice_prediction':'Top-1 accuracy on held-out writers within already-chosen sets. Uniform baseline is mean(1/K). Values cannot be compared directly with any-selection AUROC.',
 '14_paired_stage_robustness':'Pooled, paired-writer and paired-session contrasts use different denominators/weights. All estimate Late minus Early, with writer-cluster bootstrap intervals; no causal claim.',
 '15_language_marker_retention':'Exact source-identity span and word-boundary retention in the same 60-second eligible cohort. Marker observations cluster within writer; no independent human rhetorical annotation.'}
 (F/'captions.md').write_text('\n\n'.join('**'+k+'**\n\n'+v for k,v in captions.items()))
 # Templated fact sheet: no manuscript or slide deck is authored.
 report=(R/'sources/extension_report_template.md').read_text()
 d=fate.copy();d['Outcome']=d.fate.map({'all':'All original letters retained','some':'Some retained','none':'None retained'});df=pd.DataFrame({'Outcome':d.Outcome,'Events':d['count'],'Rate':d.estimate.map(rate),'95% CI':[ci(a,b) for a,b in zip(d.ci_low,d.ci_high)]})
 w=win[win.horizon_seconds==60];wf=pd.DataFrame({'Metric':w.metric,'N':w.records,'Estimate':w.estimate.map(rate),'95% CI':[ci(a,b) for a,b in zip(w.ci_low,w.ci_high)]})
 primary=coef[coef.model=='Position_adjusted'];cf=pd.DataFrame({'Feature':primary.feature,'OR':primary.odds_ratio.map(lambda x:f'{x:.3f}'),'Robust 95% CI':[ci(a,b,False) for a,b in zip(primary.robust_ci_low,primary.robust_ci_high)],'Bootstrap 95% CI':[ci(a,b,False) for a,b in zip(primary.bootstrap_ci_low,primary.bootstrap_ci_high)]})
 pf=pd.DataFrame({'Model':perf.model,'Top-1 accuracy':perf.estimate.map(rate),'95% CI':[ci(a,b) for a,b in zip(perf.ci_low,perf.ci_high)]})
 sf=pd.DataFrame({'Analysis':paired.analysis,'Difference (pp)':paired.estimate.map(lambda x:f'{100*x:+.2f}'),'95% CI (pp)':[f'[{100*a:+.2f}, {100*b:+.2f}]' for a,b in zip(paired.ci_low,paired.ci_high)],'Writers':paired.writers})
 mf=pd.DataFrame({'Marker':markers.family,'Endpoint':markers.endpoint,'N':markers.records,'Intact':markers.estimate.map(rate),'95% CI':[ci(a,b) for a,b in zip(markers.ci_low,markers.ci_high)]})
 gf=gee[gee.feature.isin(['hedge_present','connector_present','z_log_words'])];gt=pd.DataFrame({'Feature':gf.feature,'OR for letter loss by 60s':gf.odds_ratio.map(lambda x:f'{x:.3f}'),'95% CI':[ci(a,b,False) for a,b in zip(gf.ci_low,gf.ci_high)],'Holm p (language)':gf.p_holm_language.map(lambda x:'' if pd.isna(x) else f'{x:.3f}')})
 for key,table in [('FATES',df),('WINDOW60',wf),('CHOICE',cf),('PREDICTION',pf),('PAIRED',sf),('MARKERS',mf),('RETENTION_GEE',gt)]:report=report.replace('__'+key+'_TABLE__',mdtable(table))
 (E/'reports'/('\u52a0\u5f3a\u5b9e\u9a8c\u7ed3\u679c\u8bf4\u660e.md')).write_text(report,encoding='utf-8')
 # Add extension section to baseline offline report without adding new Plotly graph containers.
 payload={'windows':win.to_dict('records'),'fates':fate.to_dict('records'),'choice':primary.astype(object).where(primary.notna(),None).to_dict('records'),'prediction':perf.to_dict('records'),'paired':paired.astype(object).where(paired.notna(),None).to_dict('records')}
 section=(R/'sources/extension_section.html').read_text()
 for name in captions:section=section.replace('__IMAGE_'+name+'__','data:image/svg+xml;base64,'+base64.b64encode((F/(name+'.svg')).read_bytes()).decode())
 section=section.replace('__EXTENSION_DATA__',json.dumps(payload,ensure_ascii=False).replace('<','\\u003c'))
 htmlpath=next((R/'reports').glob('*.html'));html=htmlpath.read_text();html=re.sub(r'<!-- EXTENSIONS START -->.*?<!-- EXTENSIONS END -->','',html,flags=re.S);html=html.replace('<a href="#extensions">加强实验</a>','')
 html=html.replace('<a href="#method">','<a href="#extensions">加强实验</a><a href="#method">');html=html.replace('<section id="method">',section+'\n<section id="method">');htmlpath.write_text(html)
 (E/'reports/summary.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2));(E/'checkpoints/figures_complete.json').write_text(json.dumps(dict(figures=len(captions),html=str(htmlpath.relative_to(R)),report='extensions/reports/\u52a0\u5f3a\u5b9e\u9a8c\u7ed3\u679c\u8bf4\u660e.md'),ensure_ascii=False,indent=2));print('EXTENSION_FIGURES',len(captions),flush=True)
if __name__=='__main__':run()
