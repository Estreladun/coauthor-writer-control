"""Create a paper/PPT handoff and a separate reproducibility supplement."""
from pathlib import Path
import csv,json,hashlib,shutil,zipfile,subprocess,sys
import pandas as pd
R=Path(__file__).resolve().parents[1];E=R/'extensions';H=R/'handoff/paper_ppt_handoff'
FIGS=[
('01','Data selection and exclusions','results/figures','01_data_flow',['results/summary.json'],'sessions and displayed sets','Core','Do not use GET keypress count as the analysis denominator.'),
('02','Selection over writing time','results/figures','02_stage_acceptance',['results/tables/stage_acceptance.csv','results/tables/stage_contrast.csv'],'6345 resolved sets','Core','Time thirds are retrospective; no trust or learning effect measured.'),
('03','Writer variation','results/figures','03_writer_variation',['results/tables/writer_acceptance.csv'],'47 writer IDs','Appendix','Unequal writer contributions make weighted and equal-writer rates different.'),
('04','Baseline adjusted feature associations','results/figures','04_feature_associations',['results/tables/gee_primary_coefficients.csv'],'displayed sets','Report','All numeric baseline predictors are standardized; language terms are proxies.'),
('05','Any-selection predictive performance','results/figures','05_prediction_comparison',['results/tables/model_performance.csv'],'6345 OOF set outcomes','Report/Appendix','AUROC and Macro-F1 here target any selection, not which candidate.'),
('06','Increment from language-marker features','results/figures','06_language_increment',['results/tables/language_increment.csv'],'paired fixed OOF predictions','Report/Appendix','Intervals do not include model retraining uncertainty.'),
('07','Example session event timeline','results/figures','07_session_timeline',['results/tables/figure07_example_events.csv'],'one seeded pilot session','Optional','Illustration only; it is not a population average.'),
('08','Selection to final provenance retention','extensions/results/figures','08_selection_to_retention',['extensions/results/tables/retention_set_fates.csv'],'4645 selected sets; 4649 insertion events','Core','Final fates aggregate events within each set; not untouched text or semantic retention.'),
('09','Time until first source-letter loss','extensions/results/figures','09_retention_survival',['extensions/results/tables/retention_km.csv'],'4649 insertions, right censored','Optional/Core','Recorded session end is censoring; do not extrapolate causal survival.'),
('10','Editing in equal 60-second windows','extensions/results/figures','10_fixed_window_edits',['extensions/results/tables/retention_by_stage.csv','extensions/results/tables/retention_fixed_windows.csv'],'4317 insertion events','Report/Appendix','Tracked edit means source-letter deletion or an internal user insertion.'),
('11','Displayed position and choice','extensions/results/figures','11_candidate_position',['extensions/results/tables/choice_position_distribution.csv'],'4350 sets; 18300 candidates','Report','Position-specific exposure counts differ; position was not randomized.'),
('12','Choice among same-set candidates','extensions/results/figures','12_within_set_choice',['extensions/results/tables/choice_coefficients.csv'],'4350 single-winner sets','Core','Uses Position_adjusted rows; continuous OR per 1 SD, binary OR present vs absent.'),
('13','Which-candidate prediction','extensions/results/figures','13_choice_prediction',['extensions/results/tables/choice_prediction_performance.csv','extensions/results/tables/choice_prediction_contrasts.csv'],'4350 writer-held-out sets','Optional/Core','Uniform baseline mean(1/K); accuracy cannot be compared directly to any-selection AUROC.'),
('14','Paired stage robustness','extensions/results/figures','14_paired_stage_robustness',['extensions/results/tables/paired_stage_contrasts.csv'],'42 paired writer IDs, 466 paired sessions','Core','Three estimands use different samples and weights; differences are not causal.'),
('15','Original marker-span retention','extensions/results/figures','15_language_marker_retention',['extensions/results/tables/marker_retention_same_cohort.csv'],'549 marker observations in one >=60s cohort','EAP-focused/Core','185 hedge and 364 connector observations; lexical proxies, not independent rhetorical coding.')
]
DEFS={
'writer_id':'Opaque identifier from the source metadata; 47 distinct IDs. Not 6345 independent participants.',
'writer_alias':'Display alias for the source ID.',
'session_id':'Source writing-session identifier.',
'query_id':'Identifier of the first successful candidate display; reopen belongs to the same set.',
'insertion_id':'Identifier of one selected API insertion event; 4 sets have two such events.',
'marker_id':'Identifier of one original lexical-marker span in an insertion.',
'candidate_position':'Zero-based displayed position, NOT the original generator index.',
'candidate_logged_index':'Index stored in the original source log, distinct from enumerated displayed position.',
'position':'One-based displayed position used on charts.',
'selected_candidate_position':'Zero-based unique matching position; -1 means position cannot be uniquely determined.',
'selected_exact':'1 if a candidate is uniquely matched to a selected insertion; never an independent quality label.',
'round_accepted':'Whether any candidate in its displayed set was selected.',
'label':'Set-level any-selection outcome; unknown observations are excluded from main analyses.',
'analysis_eligible':'Baseline eligibility flag; unresolved final displays are not negative outcomes.',
'stage':'Early/Middle/Late thirds of total elapsed session time; retrospective, not paragraph function.',
'elapsed_seconds':'Elapsed seconds since recorded session start.',
'followup_seconds':'Seconds from insertion to recorded session end.',
'word_count':'Count of English regex word tokens, not academic vocabulary coverage.',
'context_words':'Word count after removing inherited initial-prompt characters.',
'jaccard':'Set-based lexical overlap with the last 100 pre-cursor context words, range 0-1; not semantic quality.',
'hedge_count':'Frozen-lexicon hedge matches; pragmatic function is not independently coded.',
'connector_count':'Frozen-lexicon connector matches; thus far excluded.',
'hedge_present':'Binary frozen-lexicon hedge occurrence in inserted/candidate text.',
'connector_present':'Binary frozen-lexicon connector occurrence in inserted/candidate text.',
'hedge_fraction':'Fraction of candidates in the displayed set with a hedge marker.',
'connector_fraction':'Fraction of candidates in the displayed set with a connector marker.',
'original_letters':'Number of original A-Z/a-z characters in one API insertion.',
'remaining_letters':'Number of those original source-identity letters still present at recorded end.',
'retention_fraction_final':'Remaining/original letters at recorded end; deleted/retyped content receives a new identity.',
'fate_final':'all/some/none of original Latin letters remain; all does not mean untouched.',
'first_letter_loss_seconds':'Seconds until first original-letter deletion; missing if not observed.',
'first_letter_loss_source':'Event source of first original-letter loss.',
'first_user_edit_seconds':'First source-letter deletion by user or internal user insertion; not every punctuation edit.',
'user_edited_final':'At least one tracked user edit; definition is narrower than every possible text edit.',
'user_delete_events':'User delta events deleting at least one original Latin letter.',
'user_interior_insert_events':'User insertions with original source characters from the same insertion on both sides.',
'survival_time':'Time to first source-letter loss or censoring at recorded end.',
'survival_event':'1 if source-letter loss observed, 0 if right censored.',
'begin':'Zero-based UTF-16 code-unit begin offset within original inserted text.',
'end':'Exclusive UTF-16 code-unit end offset within original inserted text.',
'family':'hedge or connector frozen-lexicon family.',
'expression':'Original matched lexical expression.',
'intact_final':'Original span is contiguous with word boundaries at recorded end.',
'odds_ratio':'Exponentiated coefficient; not a probability or percentage increase in probability.',
'coefficient':'Log odds / conditional log-utility coefficient.',
'p_value':'Unadjusted approximate p value; consult model and cluster definition.',
'p_holm_language':'Holm-adjusted p for the two planned language-marker terms in this model.',
'robust_ci_low':'Lower OR endpoint from writer-cluster sandwich covariance.',
'robust_ci_high':'Upper OR endpoint from writer-cluster sandwich covariance.',
'bootstrap_ci_low':'Lower OR percentile endpoint from 500 writer resamples.',
'bootstrap_ci_high':'Upper OR percentile endpoint from 500 writer resamples.',
'bootstrap_success':'Converged coefficient resamples; 500 for each conditional model.',
'bootstrap_valid':'Finite descriptive/prediction resamples, normally 1000.',
'fold':'Test-fold assignment; all observations of a writer remain in the same test fold.',
'test_fold':'One test fold per writer ID, reused in the conditional experiment.',
'probability':'OOF probability for the target specified by this table; any-selection and within-set targets differ.',
'candidate_count':'Number of actually displayed candidates; usually 1-5, conditional experiment requires >=2.',
'paired_sessions':'Number of sessions with both Early and Late observed sets.',
'records':'Analysis-specific record count; paired-stage rows count writers while pooled rows count sets.',
'writers':'Number of contributing source IDs in that analysis row, not necessarily the 47-ID resampling pool.',
'at_risk':'Insertions still observed and free of source-letter loss immediately before that KM time.',
'cumulative_events':'Observed first source-letter losses by the indicated time.',
'share_of_chosen':'Fraction of all selected candidates appearing at this displayed position.',
'selection_rate_per_exposure':'Selected candidates at this position divided by sets where the position exists.',
'scale':'1 SD for standardized continuous terms, indicator 1 vs 0 otherwise.',
'metric':'Target-specific statistic; consult methods before comparing numbers.',
'feature_group':'A=context/process; B=A+length/count/overlap; C=B+language-marker fractions.',
'Uniform_expected':'Analytic per-set random-choice expected accuracy 1/K, not argmax of uniform tied scores.'
}
def main():
 assert json.loads((E/'results/audit/extension_verification.json').read_text())['status']=='passed'
 H.mkdir(parents=True,exist_ok=True);included=set()
 def copy_file(source,relative=None):
  source=Path(source);relative=Path(relative) if relative is not None else source.relative_to(R);dest=H/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest);included.add(str(relative))
 def generated(relative,text):
  p=H/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8');included.add(str(relative))
 for p in (R/'sources').glob('handoff_*'):copy_file(p,p.name.removeprefix('handoff_'))
 for folder in [R/'results/figures',E/'results/figures']:
  for p in folder.iterdir():
   if p.suffix in ['.png','.svg','.md']:copy_file(p)
 for folder in [R/'reports',E/'reports']:
  for p in folder.iterdir():
   if p.suffix in ['.html','.md']:copy_file(p)
 baseline_exclude={'oof_predictions.csv','model_bootstrap_metrics.csv','candidate_choice_descriptive.csv','writer_folds.csv'}
 extension_exclude={'choice_oof_predictions.csv','choice_oof_group_metrics.csv','choice_bootstrap_coefficients.csv','retention_per_selected_set.csv','paired_stage_sessions.csv','paired_stage_writers.csv'}
 for folder,exclude in [(R/'results/tables',baseline_exclude),(E/'results/tables',extension_exclude)]:
  for p in folder.glob('*.csv'):
   if p.name not in exclude:copy_file(p)
 extra=[R/'results/summary.json',R/'sources/source_manifest.json',R/'sources/source_manifest_additional.json',R/'runtime/versions.json',R/'requirements.txt',R/'results/audit/final_verification.json',R/'results/audit/language_audit_reviewed.csv',R/'results/audit/language_audit_summary.json',E/'results/audit/extension_verification.json',E/'results/audit/choice_reference_validation.json',E/'results/audit/km_reference_check.json',E/'results/audit/retention_gee_status.json',E/'results/audit/browser_qa.json']
 for p in extra:copy_file(p)
 example=json.loads((R/'checkpoints/visualization_complete.json').read_text())['timeline_example'];events=pd.read_csv(R/'data/processed/timeline_events.csv');p=H/'results/tables/figure07_example_events.csv';events[events.session_id==example].to_csv(p,index=False,encoding='utf-8-sig');included.add(str(p.relative_to(H)))
 rows=[];md=['# 图表索引','','PNG 可直接插入 PPT，SVG 用于矢量排版。各图下方的英文注释及完整 captions.md 需一并保留。','','| 图号 | 内容 | 单位与限制 | 文件与数据 | 建议用途 |','|---|---|---|---|---|']
 for number,title,folder,stem,tables,unit,use,limit in FIGS:
  png=f'{folder}/{stem}.png';svg=f'{folder}/{stem}.svg';row=dict(figure_id=number,title=title,png_file=png,svg_file=svg,data_tables='; '.join(tables),unit=unit,suggested_use=use,interpretation_limit=limit);rows.append(row)
  links=f'[PNG]({png}) · [SVG]({svg}) · '+' · '.join(f'[数据{i+1}]({x})' for i,x in enumerate(tables));md.append(f'| {number} | {title} | {unit}. {limit} | {links} | {use} |')
 pd.DataFrame(rows).to_csv(H/'03_图表索引.csv',index=False,encoding='utf-8-sig');included.add('03_图表索引.csv');generated('03_图表索引.md','\n'.join(md)+'\n')
 # Data dictionary covers exported summaries and the optional per-observation inputs.
 dictionary=[];tables=sorted(p for p in included if p.endswith('.csv') and '/tables/' in p)
 raw_extra=[R/'data/processed/requests.csv',R/'data/processed/candidates.csv',E/'data/insertions.csv',E/'data/markers.csv',E/'data/choice_candidates.csv']
 specs=[(p,H/p) for p in tables]+[(str(p.relative_to(R))+' (repro supplement)',p) for p in raw_extra]
 for name,p in specs:
  frame=pd.read_csv(p)
  for field in frame.columns:
   meaning=DEFS.get(field,'')
   if field.startswith('eligible_'):meaning='1 if sufficient recorded follow-up at this second horizon and original Latin letters >0.'
   elif field.startswith('letters_remaining_'):meaning='Source-identity Latin letters remaining at fixed horizon; missing when follow-up is insufficient.'
   elif field.startswith('retention_fraction_') and field!='retention_fraction_final':meaning='Per-insertion source-letter retention fraction at fixed horizon, not semantic retention.'
   elif field.startswith('loss_'):meaning='Any original-letter loss by fixed horizon; missing when insufficient follow-up.'
   elif field.startswith('user_edit_'):meaning='Tracked user source-letter deletion or interior insertion by fixed horizon.'
   elif field.startswith('intact_') and field!='intact_final':meaning='Original lexical span contiguous with word boundaries at fixed horizon; missing if censored.'
   elif field.startswith('log_'):meaning='Natural log(1+x) of the named input; any standardization is model-specific.'
   elif field in ['ci_low','ci_high']:
    meaning='Confidence endpoint on OR scale.' if 'gee_' in name else ('Confidence endpoint for signed rate/metric difference; multiply by 100 for percentage points when applicable.' if 'contrast' in name or 'increment' in name else 'Confidence endpoint on the same scale as estimate (usually 0-1).')
   elif field=='estimate':meaning='Signed Late-Early rate difference for paired-stage tables; otherwise the statistic named by metric/analysis.' if 'paired_stage' in name else 'Point estimate of the named outcome, usually fraction 0-1.'
   elif field=='difference':meaning='Signed difference of the two stated conditions; stage differences are rate differences, model increments are metric differences.'
   elif field.startswith('macro_f1') or field.startswith('balanced_accuracy') or field.startswith('auroc'):meaning='Within the named any-selection predictive metric, fraction scale; suffix gives writer-bootstrap interval endpoint.'
   if not meaning:meaning='Model/table-specific source or summary field; consult methods, table labels and row-level metric/unit.'
   dictionary.append(dict(table=name,field=field,observed_dtype=str(frame[field].dtype),definition=meaning))
 pd.DataFrame(dictionary).to_csv(H/'04_数据字典.csv',index=False,encoding='utf-8-sig');included.add('04_数据字典.csv')
 # Manifest omits only itself to avoid a circular hash.
 manifest=[dict(path=rel,bytes=(H/rel).stat().st_size,sha256=hashlib.sha256((H/rel).read_bytes()).hexdigest()) for rel in sorted(included)]
 generated('checksums.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 output=R/'handoff'/('论文报告与PPT交接包.zip')
 temp_output=output.with_suffix('.zip.part')
 with zipfile.ZipFile(temp_output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for rel in sorted(included):z.write(H/rel,'paper_ppt_handoff/'+rel)
 with zipfile.ZipFile(temp_output) as z:
  assert z.testzip() is None
  for item in manifest:assert hashlib.sha256(z.read('paper_ppt_handoff/'+item['path'])).hexdigest()==item['sha256']
  for row in rows:
   for rel in [row['png_file'],row['svg_file'],*row['data_tables'].split('; ')]:assert 'paper_ppt_handoff/'+rel in z.namelist(),rel
 temp_output.replace(output)
 # Repro supplement intentionally excludes installed runtime, caches and raw 1.2GB logs.
 supplement=R/'handoff/reproducibility_supplement.zip';suppfiles=set()
 for pattern in ['*.py','*.mjs','*.sh']:
  suppfiles.update((R/'scripts').glob(pattern))
 for folder in [R/'data/processed',E/'data',R/'results/tables',E/'results/tables']:
  suppfiles.update(folder.glob('*.csv'));suppfiles.update(folder.glob('*.json'))
 for pattern in ['*.json','*.js','*.html','*.md','*.bib']:
  suppfiles.update((R/'sources').glob(pattern))
 suppfiles.update((R/'data/raw').glob('metadata*.csv'));suppfiles.add(R/'data/raw/official_session_index.csv');suppfiles.update([R/'requirements.txt',R/'runtime/versions.json',E/'reports/analysis_plan.md'])
 for folder in [R/'results/audit',E/'results/audit']:
  suppfiles.update(folder.glob('*.json'));suppfiles.update(folder.glob('*.txt'))
 temp_supplement=supplement.with_suffix('.zip.part')
 with zipfile.ZipFile(temp_supplement,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for p in sorted(suppfiles):z.write(p,'reproducibility_supplement/'+str(p.relative_to(R)))
  z.write(next((R/'sources').glob('handoff_06_*')),'reproducibility_supplement/README_reproduction.md')
 with zipfile.ZipFile(temp_supplement) as z:assert z.testzip() is None
 temp_supplement.replace(supplement)
 checks=[dict(file=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),zip_crc='passed') for p in [output,supplement]]
 (R/'handoff/package_checksums.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
 (R/'sources/status_complete_template.md').write_text((R/'sources/strengthened_status_template.md').read_text())
 with (E/'logs/base_verification_after_packaging.log').open('w') as log:
  subprocess.run([sys.executable,str(R/'scripts/verify_outputs.py')],cwd=R,stdout=log,stderr=subprocess.STDOUT,check=True)
 completion=dict(status='complete',base_checks=16,extension_checks=15,algorithm_tests=10,total_figures=15,main_package=str(output.relative_to(R)),repro_package=str(supplement.relative_to(R)),main_package_files=len(included),packages=checks)
 (E/'checkpoints/completed.json').write_text(json.dumps(completion,ensure_ascii=False,indent=2));(E/'checkpoints/status.json').write_text(json.dumps(completion,ensure_ascii=False,indent=2))
 for number,title,folder,stem,tables,unit,use,limit in FIGS:
  assert (H/folder/(stem+'.png')).exists() and (H/folder/(stem+'.svg')).exists()
 print(json.dumps(completion,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
