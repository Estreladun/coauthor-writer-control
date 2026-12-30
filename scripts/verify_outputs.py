from pathlib import Path
import json,hashlib,datetime
import pandas as pd,numpy as np
from sklearn.metrics import f1_score,balanced_accuracy_score,roc_auc_score
R=Path(__file__).resolve().parents[1];A=R/'results/audit';T=R/'results/tables';tests=[]
s=pd.read_csv(R/'data/processed/sessions.csv');allq=pd.read_csv(R/'data/processed/requests.csv');q=allq[allq.analysis_eligible==1];c=pd.read_csv(R/'data/processed/candidates.csv');meta=pd.read_csv(R/'data/raw/metadata_argumentative.csv');index=pd.read_csv(R/'data/raw/official_session_index.csv')
assert set(s.session_id)==set(meta.session_id)==set(index.loc[index.writing_type=='Argumentative','session_id']);tests.append('615_session_ids_match_official_index_and_metadata')
assert len(s)==615 and s.query_count_match.eq(1).all() and s.selection_count_match.eq(1).all();tests.append('615_display_and_selection_counts_reconcile')
assert len(q)==6345 and q.label.sum()==4645 and len(allq)-len(q)==3;tests.append('display_outcomes_and_unknowns_reconcile')
assert int(s.selected_events.sum())==4649 and int(s.api_insert_confirmations.sum())==4649 and int(allq.select_count.sum())==4649;tests.append('4649_selection_events_and_insertions_reconcile')
assert allq.loc[allq.select_count>1,'select_count'].sum()==8 and (allq.select_count>1).sum()==4;tests.append('four_reopened_sets_preserve_multiple_selections')
for qid in allq.loc[allq.select_count>1,'query_id']:
 assert c.loc[c.query_id==qid,'selected_exact'].sum()==2
tests.append('all_four_multiselect_sets_have_both_candidates_marked')
assert s.replay_errors.sum()==0 and s.orphan_select.sum()==0;tests.append('no_delta_bounds_or_orphan_selection_errors')
f=pd.read_csv(T/'writer_folds.csv');assert len(f)==47 and f.writer_id.nunique()==47;tests.append('47_writers_assigned_to_exactly_one_test_fold')
oof=pd.read_csv(T/'oof_predictions.csv');models=pd.read_csv(T/'model_performance.csv');reference=q.set_index('query_id');maximum_error=0
for (model,group),p in oof.groupby(['model','feature_group']):
 assert len(p)==len(q) and p.query_id.nunique()==len(q);assert np.array_equal(p.label.to_numpy(),reference.loc[p.query_id,'label'].to_numpy());assert np.array_equal(p.fold.to_numpy(),f.set_index('writer_id').loc[p.writer_id,'test_fold'].to_numpy())
 row=models[(models.model==model)&(models.feature_group==group)].iloc[0];y=p.label.to_numpy();prob=p.probability.to_numpy();pred=(prob>=.5).astype(int)
 actual=[f1_score(y,pred,average='macro'),balanced_accuracy_score(y,pred),roc_auc_score(y,prob)];maximum_error=max(maximum_error,max(abs(row[k]-v) for k,v in zip(['macro_f1','balanced_accuracy','auroc'],actual)))
assert maximum_error<1e-10;tests.append('all_7_model_OOF_metrics_and_fold_membership_recomputed')
for name in ['gee_primary','gee_density','gee_five_candidates','gee_unedited_prompt']:
 g=pd.read_csv(T/(name+'_coefficients.csv'));assert g.converged.eq(True).all();assert np.isfinite(g[['coefficient','odds_ratio','ci_low','ci_high','p_value']]).all().all()
tests.append('four_GEE_models_converged_with_finite_intervals')
assert len(pd.read_csv(A/'language_audit_reviewed.csv'))==150;tests.append('150_frozen_AI_assisted_review_records_present')
js=json.loads((A/'independent_replay_qa.json').read_text());browser=json.loads((A/'browser_qa.json').read_text());assert js['status']=='passed' and js['sessions_compared']==615 and not js['mismatches'];assert browser['status']=='passed' and not browser['javascript_errors'] and not browser['external_requests'];tests.extend(['independent_JS_replay_matches_615_final_texts','offline_browser_functionality_and_layout_passed'])
assert len(list((R/'results/figures').glob('*.png')))==7 and len(list((R/'results/figures').glob('*.svg')))==7;tests.append('7_PNG_and_7_SVG_figures_present')
html=next((R/'reports').glob('*.html'));text=html.read_text();assert all(token not in text for token in ['__PLOTLY_JS__','__EXPERIMENT_DATA__','__IMAGE_01_data_flow__','__IMAGE_04_feature_associations__']);tests.append('self_contained_HTML_template_fully_populated')
report=R/'reports'/('\u5b9e\u9a8c\u7ed3\u679c\u8bf4\u660e.md');assert report.exists() and '__STAGE_TABLE__' not in report.read_text();tests.append('result_report_tables_populated')
result=dict(status='passed',checks=tests,metric_recompute_max_absolute_error=maximum_error,selection_events=4649,accepted_sets=4645,timestamp_note='One original event timestamp moves backwards by 1 ms; original ordering retained.',independent_replay=js,browser_checks=browser['tests']);(A/'final_verification.json').write_text(json.dumps(result,indent=2))
(R/'PROJECT_STATUS.md').write_text((R/'sources/status_complete_template.md').read_text())
paths=[R/'PROJECT_STATUS.md',R/'README.md',R/'requirements.txt',R/'results/summary.json',R/'runtime/versions.json',*sorted((R/'scripts').glob('*.py')),*sorted((R/'scripts').glob('*.mjs')),*sorted((R/'scripts').glob('*.sh')),*sorted((R/'reports').glob('*.md')),html,*sorted((R/'results/figures').glob('*')),*sorted(T.glob('*.csv')),A/'final_verification.json',A/'language_audit_reviewed.csv']
manifest=[dict(path=str(p.relative_to(R)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths if p.is_file()];(R/'results/output_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2));(R/'checkpoints/completed.json').write_text(json.dumps(dict(status='complete',checks=len(tests),html=str(html.relative_to(R)),report=str(report.relative_to(R)),output_files=len(manifest)),ensure_ascii=False,indent=2));print(json.dumps(result,indent=2));print('OUTPUT_FILES',len(manifest))
