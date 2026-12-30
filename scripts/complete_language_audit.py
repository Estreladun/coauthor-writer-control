from pathlib import Path
import pandas as pd,json
R=Path(__file__).resolve().parents[1];a=pd.read_csv(R/'results/audit/language_audit_blinded.csv').fillna('')
classes={
'argument_probability_or_tendency':[1,2,3,4,6,7,8,12,14,15,17,21,22,23,24,27,28,29,32,33,36,37,38,39,40,42,43,44,45,47,48,49],
'personal_or_narrative_probability':[5,10,11,19,20,26,35,41],
'hypothetical_or_attributed':[9,18,25,34,46,50],
'incomplete_probability_expression':[16],
'concessive_may_ambiguous':[30],
'possibility_or_ability_ambiguous':[31],
'rhetorical_question_tendency':[13]}
lookup={i:k for k,v in classes.items() for i in v};assert set(lookup)==set(range(1,51))
a['reviewer']='Codex AI-assisted contextual review; not an independent human coder';a['reviewed']=True;a['functional_note']='';a['frozen_lexicon_match_verified']=True
for i in range(1,51):a.loc[a.audit_id==i,'functional_note']=lookup[i]
for i in range(51,101):a.loc[a.audit_id==i,'functional_note']='causal_contrast_addition_or_example_marker; quality not assessed'
a.loc[a.audit_id==94,'functional_note']='false discourse-connector match: thus far is temporal; exclude thus in this expression'
a.loc[a.audit_id==94,'frozen_lexicon_match_verified']=False
for i in range(101,151):a.loc[a.audit_id==i,'functional_note']='no marker from the frozen lexicon; not evidence of no rhetorical function'
notes={103:'conditional if outside lexicon',107:'I feel and hypothetical would outside lexicon',108:'not only/but also outside lexicon',110:'but outside lexicon',111:'I believe outside lexicon',115:'contrastive while outside lexicon',116:'causal as outside lexicon',118:'can/but outside lexicon',124:'rather than outside lexicon',126:'I do not think/but outside lexicon',130:'hypothetical would outside lexicon',131:'I think outside lexicon',132:'also outside lexicon',133:'potential can outside lexicon',138:'I think/if/then outside lexicon',142:'I think outside lexicon',143:'even if outside lexicon',144:'I think outside lexicon',145:'even though outside lexicon',146:'as well outside lexicon',148:'and so outside lexicon'}
for i,note in notes.items():a.loc[a.audit_id==i,'functional_note']+='; '+note
a.to_csv(R/'results/audit/language_audit_reviewed.csv',index=False,encoding='utf-8-sig')
(R/'results/audit/language_audit_summary.json').write_text(json.dumps({'reviewed_candidates':150,'stratified_samples':{'hedge':50,'connector_only':50,'neither':50},'reviewer':'Codex; AI-assisted, no independent human validation','hedge_function_notes':{k:len(v) for k,v in classes.items()},'connector_lexical_false_positive_identified':1,'repair':'exclude thus followed by far','outside_lexicon_examples_in_neither_sample':len(notes),'scope':'Qualitative audit of lexical proxies, not a validated rhetorical annotation or recall/quality evaluation'},indent=2))
print('REVIEW_COMPLETED',len(a))
p=R/'scripts/preprocess.py';s=p.read_text();s=s.replace("hc=HEDGEP.findall(text);cc=CONNP.findall(text)","hc=HEDGEP.findall(text);cc=[match.group() for match in CONNP.finditer(text) if not (match.group().lower()=='thus' and re.match(r'\\s+far\\b',text[match.end():],re.I))]")
s=s.replace("version='v2-display-round-u16-origin-20261117'","version='v3-display-round-u16-origin-thusfar-20261117'");p.write_text(s)
