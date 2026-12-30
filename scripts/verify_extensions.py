from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[1];E=R/'extensions';T=E/'results/tables';A=E/'results/audit';checks=[]
ins=pd.read_csv(E/'data/insertions.csv');marks=pd.read_csv(E/'data/markers.csv');qa=pd.read_csv(A/'retention_reconciliation.csv')
assert len(ins)==4649 and ins.insertion_id.nunique()==4649 and len(qa)==615;assert qa.final_text_match.eq(True).all() and qa.unattributed_api_insertions.sum()==0;assert qa.insertions.sum()==qa.selection_events.sum()==4649;checks.append('4649_insertions_and_615_final_texts_reconciled')
assert ins.original_letters.gt(0).all();assert ins.remaining_letters.between(0,ins.original_letters).all();assert np.allclose(ins.retention_fraction_final,ins.remaining_letters/ins.original_letters);checks.append('original_letter_counts_and_ratios_are_consistent')
for h,n in [(30,4486),(60,4317),(120,3935)]:
 eligible=(ins.followup_seconds>=h-1e-8)&(ins.original_letters>0);assert np.array_equal(eligible,ins[f'eligible_{h}'].astype(bool));assert eligible.sum()==n
 assert ins.loc[~eligible,f'letters_remaining_{h}'].isna().all();assert ins.loc[eligible,f'letters_remaining_{h}'].notna().all()
 assert (ins.loc[eligible,f'letters_remaining_{h}']>=ins.loc[eligible,'remaining_letters']).all()
 assert np.array_equal(ins.loc[eligible,f'loss_{h}'].to_numpy(),(ins.loc[eligible,f'letters_remaining_{h}']<ins.loc[eligible,'original_letters']).astype(int).to_numpy())
checks.append('fixed_windows_have_correct_denominators_and_censoring')
assert len(marks)==571 and marks.marker_id.nunique()==571;assert marks.intact_60.notna().sum()==549
joined=marks.merge(ins[['insertion_id','remaining_letters']],on='insertion_id',validate='many_to_one');assert joined.loc[joined.remaining_letters==0,'intact_final'].eq(0).all();checks.append('marker_source_spans_and_60s_cohort_reconciled')
sets=pd.read_csv(T/'retention_per_selected_set.csv');assert sets.query_id.nunique()==4645 and sets.original_letters.sum()==ins.original_letters.sum() and sets.remaining_letters.sum()==ins.remaining_letters.sum();checks.append('set_level_retention_flow_conserves_4645_selected_sets')
km=json.loads((A/'km_reference_check.json').read_text());assert km['status']=='passed';curve=pd.read_csv(T/'retention_km.csv');assert curve.survival.between(0,1).all() and (curve.survival.diff().dropna()<=1e-12).all();checks.append('KM_is_monotone_and_matches_statsmodels_reference')
cf=pd.read_csv(E/'data/choice_candidates.csv');assert len(cf)==18300 and cf.query_id.nunique()==4350 and cf.groupby('query_id').selected_exact.sum().eq(1).all();assert cf.groupby('query_id').size().between(2,5).all();checks.append('choice_data_has_4350_single_winner_sets')
coefs=pd.read_csv(T/'choice_coefficients.csv');assert coefs.bootstrap_success.eq(500).all();assert np.isfinite(coefs[['coefficient','odds_ratio','robust_ci_low','robust_ci_high','bootstrap_ci_low','bootstrap_ci_high']]).all().all();checks.append('both_choice_models_have_500_converged_writer_bootstraps')
native=json.loads((A/'choice_reference_validation.json').read_text());assert all(x['status']=='passed' and x['reference_parameter_max_difference']<1e-6 for x in native);checks.append('choice_likelihood_score_and_parameters_match_independent_library')
oof=pd.read_csv(T/'choice_oof_predictions.csv');folds=pd.read_csv(R/'results/tables/writer_folds.csv').set_index('writer_id').test_fold.to_dict();assert oof.groupby('writer_id').fold.nunique().eq(1).all();assert np.array_equal(oof.fold.to_numpy(),oof.writer_id.map(folds).to_numpy())
group=pd.read_csv(T/'choice_oof_group_metrics.csv');perf=pd.read_csv(T/'choice_prediction_performance.csv').set_index('model');assert len(group)==4350
for name,p in oof.groupby('model'):
 assert len(p)==18300 and not p.duplicated(['query_id','candidate_position']).any()
 assert np.allclose(p.groupby('query_id').probability.sum(),1)
 correct=[]
 for qid,g in p.groupby('query_id'):
  g=g.sort_values('candidate_position');correct.append(int(g.iloc[int(np.argmax(g.probability))].selected_exact))
 assert abs(np.mean(correct)-perf.loc[name,'estimate'])<1e-12
 assert abs(group[name].mean()-perf.loc[name,'estimate'])<1e-12
assert abs((1/group.candidate_count).mean()-perf.loc['Uniform_expected','estimate'])<1e-12
checks.append('conditional_OOF_probabilities_accuracy_and_writer_folds_recomputed')
paired=pd.read_csv(T/'paired_stage_writers.csv');ses=pd.read_csv(T/'paired_stage_sessions.csv');pc=pd.read_csv(T/'paired_stage_contrasts.csv').set_index('analysis')
assert len(paired)==42 and len(ses)==466 and ses.writer_id.nunique()==42;assert abs(paired.difference.mean()-pc.loc['paired_writer','estimate'])<1e-12;assert abs(ses.groupby('writer_id').difference.mean().mean()-pc.loc['paired_session_then_writer','estimate'])<1e-12;checks.append('paired_stage_denominators_and_weighting_recomputed')
unit=(E/'logs/unit_tests.log').read_text();assert 'Ran 10 tests' in unit and '\nOK' in unit;checks.append('10_algorithm_and_edit_tracking_fixture_tests_passed')
b=json.loads((A/'browser_qa.json').read_text());assert b['status']=='passed' and not b['javascript_errors'] and not b['external_requests'];checks.append('extension_offline_controls_images_and_layout_passed')
assert len(list((E/'results/figures').glob('*.png')))==8 and len(list((E/'results/figures').glob('*.svg')))==8;checks.append('8_new_PNG_and_8_new_SVG_figures_present')
report=next((E/'reports').glob('*\u7ed3\u679c\u8bf4\u660e.md'));assert '__FATES_TABLE__' not in report.read_text() and '__CHOICE_TABLE__' not in report.read_text();checks.append('strengthened_result_report_populated')
result=dict(status='passed',checks=checks,base_sessions=615,insertion_events=4649,window60_events=4317,choice_sets=4350,choice_candidates=18300,paired_writers=42,paired_sessions=466,new_figures=8,unit_tests=10)
(A/'extension_verification.json').write_text(json.dumps(result,indent=2))
paths=[*sorted((E/'results/figures').glob('*')),*sorted(T.glob('*.csv')),*sorted((E/'reports').glob('*')),*sorted((E/'data').glob('*.csv')),*sorted(A.glob('*.json')),*[R/'scripts'/n for n in ['extend_extract.py','extension_stats.py','choice_model.py','extend_choice.py','extend_render.py','test_extensions.py','qa_extensions.py','verify_extensions.py']]]
manifest=[dict(path=str(p.relative_to(R)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths if p.is_file()];(E/'results/output_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
(E/'checkpoints/verified.json').write_text(json.dumps(dict(status='verified',checks=len(checks),files=len(manifest)),indent=2));print(json.dumps(result,indent=2))
