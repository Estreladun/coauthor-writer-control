"""Replay CoAuthor Quill deltas and construct one row per successful candidate display.
Raw events remain immutable. Reopens are attached to the previous displayed set.
"""
from pathlib import Path
import csv,json,re,math,collections,hashlib,random,argparse,datetime
R=Path(__file__).resolve().parents[1]
WORD=re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
HEDGES=['may','might','perhaps','possibly','probably','apparently','arguably','presumably','likely','unlikely','seem','seems','seemed','appear to','appears to','appeared to','tend to','tends to','tended to']
CONNECTORS=['however','therefore','moreover','furthermore','nevertheless','nonetheless','consequently','thus','hence','although','whereas','because','for example','for instance','in addition','as a result','in contrast','on the other hand']
HEDGEP=re.compile(r'\b(?:'+ '|'.join(re.escape(x).replace(r'\ ',r'\s+') for x in sorted(HEDGES,key=len,reverse=True))+r')\b',re.I)
CONNP=re.compile(r'\b(?:'+ '|'.join(re.escape(x).replace(r'\ ',r'\s+') for x in sorted(CONNECTORS,key=len,reverse=True))+r')\b',re.I)
def words(s):return WORD.findall(s.lower())
def writecsv(path,rows):
 path.parent.mkdir(parents=True,exist_ok=True)
 if not rows:return
 with path.open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def u16(s):return s.encode('utf-16-le',errors='surrogatepass')
def apply_delta(doc,delta):
 if not isinstance(delta,dict):raise ValueError('Invalid textDelta')
 pieces=[];pos=0;errors=0
 for op in delta.get('ops',[]):
  if 'retain' in op:
   end=pos+int(op['retain'])*2;errors+=end>len(doc);pieces.append(doc[pos:end]);pos=end
  if 'delete' in op:
   pos+=int(op['delete'])*2;errors+=pos>len(doc)
  if 'insert' in op:
   # Quill embeds occupy one UTF-16 unit.
   pieces.append(u16(op['insert'] if isinstance(op['insert'],str) else '\ufffc'))
 return b''.join(pieces)+doc[pos:],errors


def apply_origin(origin,delta,source):
 pieces=[];pos=0
 for op in delta.get('ops',[]):
  if 'retain' in op:
   end=pos+int(op['retain']);pieces.append(origin[pos:end]);pos=end
  if 'delete' in op:pos+=int(op['delete'])
  if 'insert' in op:
   text=op['insert'] if isinstance(op['insert'],str) else chr(65532)
   pieces.append(('a' if source=='api' else 'h')*(len(u16(text))//2))
 return ''.join(pieces)+origin[pos:]
def remove_prompt(doc,origin,cursor=None):
 n=len(origin) if cursor is None else min(max(cursor,0),len(origin))
 return b''.join(doc[2*k:2*k+2] for k in range(n) if origin[k]!='p')

def parse_session(m,events=None):
 sid=m['session_id'];ev=events if events is not None else [json.loads(x) for x in (R/'data/raw/sessions'/f'{sid}.jsonl').read_text().splitlines() if x.strip()]
 init=next(e for e in ev if e['eventName']=='system-initialize');doc=u16(init['currentDoc']);prefix=doc[:-2] if doc.endswith(b'\n\x00') else doc
 origin='p'*(len(doc)//2)
 start=int(ev[0]['eventTimestamp']);end=int(ev[-1]['eventTimestamp']);duration=max((end-start)/1000,0.001)
 rounds=[];active=None;last_get=None;replay_errors=0;snapshot_comparisons=0;snapshot_mismatches=0;orphan_select=0;api_after_select=0;select_pending=None;events_out=[]
 for i,e in enumerate(ev):
  name=e['eventName'];t=(int(e['eventTimestamp'])-start)/1000
  if name=='suggestion-get':
   last_get=i
   if active is not None and active['label']!=1:
    active['label']=0;active['resolution']='next_request'
  if name=='suggestion-open':
   if active is not None and active['label'] is None:active['label']=0;active['resolution']='next_display'
   candidates=[s for s in e.get('currentSuggestions',[]) if str(s.get('trimmed','')).strip()]
   before=doc[:max(int(e.get('currentCursor',len(doc)//2)),0)*2]
   removed=before.startswith(prefix);body=before[len(prefix):] if removed else before
   body=remove_prompt(doc,origin,int(e.get('currentCursor',len(doc)//2)))
   txt=body.decode('utf-16-le',errors='replace');context=' '.join(words(txt)[-100:])
   bodydoc=remove_prompt(doc,origin)
   q=dict(session_id=sid,writer_id=m['worker_id'].strip(),prompt_code=m['prompt_code'],generation_condition=('High' if float(e['currentTemperature'])>0.5 else 'Low'),query_id=f'{sid}_{len(rounds)+1:03d}',query_index=len(rounds)+1,event_index=i,request_event_index=last_get if last_get is not None else -1,elapsed_seconds=t,relative_time=min(max(t/duration,0),1),stage=['Early','Middle','Late'][min(int(3*t/duration),2)],context_words=len(words(bodydoc.decode('utf-16-le',errors='replace'))),context_window=context,context_text=txt[-2200:],prompt_prefix_removed=int(removed),candidate_count=len(candidates),label=None,resolution='unresolved',close_user=0,reopen_count=0,select_count=0,selected_event_index=-1,selected_candidate_index=-1,selected_candidate_indices=[],unique_match_events=0,ambiguous_match_events=0,selected_match='not_selected',api_insert_confirmed=0,latency_seconds=(t-(int(ev[last_get]['eventTimestamp'])-start)/1000) if last_get is not None else -1,_candidates=candidates)
   rounds.append(q);active=q;last_get=None
  elif name=='suggestion-reopen':
   if active is not None:active['reopen_count']+=1
  elif name=='suggestion-select':
   if active is None:orphan_select+=1
   else:
    active['label']=1;active['resolution']='selected';active['select_count']+=1;active['selected_event_index']=i;select_pending=active
  elif name=='suggestion-close' and active is not None:
   if e['eventSource']=='user':
    active['close_user']+=1
    if active['label']!=1:active['label']=0;active['resolution']='user_close'
   elif active['label'] is None:active['resolution']='api_close_without_select'
  if name in ['text-insert','text-delete']:
   if select_pending is not None and name=='text-insert' and e['eventSource']=='api':
    inserted=''.join(str(o['insert']) for o in e['textDelta']['ops'] if 'insert' in o)
    matches=[j for j,s in enumerate(select_pending['_candidates']) if inserted==s.get('original') or inserted.strip()==s.get('trimmed','').strip()]
    
    if len(matches)==1:
     select_pending['selected_candidate_indices'].append(matches[0]);select_pending['unique_match_events']+=1
    elif len(matches)>1:select_pending['ambiguous_match_events']+=1
    select_pending['selected_candidate_index']=matches[0] if len(matches)==1 else -1;select_pending['selected_match']='unique_exact' if len(matches)==1 else ('multiple_exact' if matches else 'unmatched_insert');select_pending['api_insert_confirmed']=1;api_after_select+=1;select_pending=None
   doc,err=apply_delta(doc,e['textDelta']);replay_errors+=err
   origin=apply_origin(origin,e['textDelta'],e['eventSource'])
   replay_errors+=len(origin)*2!=len(doc)
  if i>0 and e.get('currentDoc'):
   snapshot_comparisons+=1;snapshot_mismatches+=u16(e['currentDoc'])!=doc
  if name.startswith('suggestion-') or (name in ['text-insert','text-delete'] and e['eventSource']=='api'):
   events_out.append(dict(session_id=sid,event_index=i,elapsed_seconds=t,event_name=name,event_source=e['eventSource']))
 candidate_rows=[]
 for q in rounds:
  cs=q.pop('_candidates');feature_rows=[];ct=set(words(q['context_window']))
  for j,s in enumerate(cs):
   text=s['trimmed'];ws=words(text);ss=set(ws);hc=HEDGEP.findall(text);cc=[match.group() for match in CONNP.finditer(text) if not (match.group().lower()=='thus' and re.match(r'\s+far\b',text[match.end():],re.I))]
   row=dict(query_id=q['query_id'],session_id=sid,writer_id=q['writer_id'],candidate_position=j,candidate_logged_index=s.get('index',j),text=text,original_text=s.get('original',''),word_count=len(ws),hedge_count=len(hc),connector_count=len(cc),hedge_matches=';'.join(hc),connector_matches=';'.join(cc),hedge_density=100*len(hc)/max(len(ws),1),connector_density=100*len(cc)/max(len(ws),1),jaccard=len(ct&ss)/max(len(ct|ss),1),selected_exact=int(j in q['selected_candidate_indices']),round_accepted=q['label'])
   candidate_rows.append(row);feature_rows.append(row)
  for output,key in [('suggestion_words','word_count'),('hedge_density','hedge_density'),('connector_density','connector_density'),('jaccard','jaccard')]:q[output]=sum(x[key] for x in feature_rows)/max(len(feature_rows),1)
  for output,key in [('hedge_fraction','hedge_count'),('connector_fraction','connector_count')]:q[output]=sum(x[key]>0 for x in feature_rows)/max(len(feature_rows),1)
  q['analysis_eligible']=int(q['candidate_count']>0 and q['label'] is not None and q['resolution']!='api_close_without_select' and replay_errors==0)
  q['log_context_words']=math.log1p(q['context_words']);q['log_suggestion_words']=math.log1p(q['suggestion_words']);q['log_elapsed_seconds']=math.log1p(q['elapsed_seconds']);q['log_query_index']=math.log1p(q['query_index'])
 counts=collections.Counter(e['eventName'] for e in ev)
 session=dict(session_id=sid,writer_id=m['worker_id'].strip(),prompt_code=m['prompt_code'],generation_condition='High' if float(m['temperature'])>0.5 else 'Low',events=len(ev),duration_seconds=duration,raw_get_events=counts['suggestion-get'],displayed_rounds=len(rounds),selected_events=counts['suggestion-select'],accepted_rounds=sum(q['label']==1 for q in rounds),eligible_rounds=sum(q['analysis_eligible'] for q in rounds),reopened_rounds=sum(q['reopen_count']>0 for q in rounds),replay_errors=replay_errors,snapshot_comparisons=snapshot_comparisons,snapshot_mismatches=snapshot_mismatches,orphan_select=orphan_select,api_insert_confirmations=api_after_select,metadata_num_query=int(m['num_query']),metadata_num_selected=int(m['num_selected']),query_count_match=int(len(rounds)==int(m['num_query'])),selection_count_match=int(counts['suggestion-select']==int(m['num_selected'])),final_text=doc.decode('utf-16-le',errors='replace'),initial_prompt=init['currentDoc'])
 return session,rounds,candidate_rows,events_out

def main():
 p=argparse.ArgumentParser();p.add_argument('--pilot',action='store_true');args=p.parse_args()
 meta=list(csv.DictReader(open(R/'data/raw/metadata_argumentative.csv')))
 if args.pilot:
  rng=random.Random(20261117);chosen=[]
  for topic in sorted({m['prompt_code'] for m in meta}):
   for condition in ['0.2','0.9']:
    pool=sorted([m for m in meta if m['prompt_code']==topic and m['temperature']==condition],key=lambda m:m['session_id']);chosen.append(rng.choice(pool))
  meta=chosen
  (R/'checkpoints/pilot_sessions.json').write_text(json.dumps([m['session_id'] for m in meta],indent=2))
 out=R/('data/processed/pilot' if args.pilot else 'data/processed');out.mkdir(exist_ok=True)
 sessions=[];queries=[];candidates=[];events=[]
 cache=R/'checkpoints/session_parse';cache.mkdir(exist_ok=True)
 # Change the parser version whenever extraction definitions change.
 version='v4-display-round-all-selections-20261117'
 for k,m in enumerate(meta):
  path=cache/(m['session_id']+'.json')
  if path.exists() and (obj:=json.loads(path.read_text())).get('version')==version: s,q,c,e=obj['tables']
  else:
   s,q,c,e=parse_session(m);temp=path.with_suffix('.tmp');temp.write_text(json.dumps({'version':version,'tables':[s,q,c,e]},ensure_ascii=False));temp.replace(path)
  sessions.append(s);queries.extend(q);candidates.extend(c);events.extend(e)
  if (k+1)%20==0:print('PARSED',k+1,'/',len(meta),'ROUNDS',len(queries),flush=True)
 for n,rows in [('sessions',sessions),('requests',queries),('candidates',candidates),('timeline_events',events)]:writecsv(out/(n+'.csv'),rows)
 summary=dict(sessions=len(sessions),writers=len({s['writer_id'] for s in sessions}),displayed_rounds=len(queries),eligible_rounds=sum(q['analysis_eligible'] for q in queries),accepted_rounds=sum(q['label']==1 and q['analysis_eligible'] for q in queries),selection_events=sum(s['selected_events'] for s in sessions),multi_selected_rounds=sum(q['select_count']>1 for q in queries),unique_match_events=sum(q['unique_match_events'] for q in queries),ambiguous_match_events=sum(q['ambiguous_match_events'] for q in queries),candidates=len(candidates),query_count_matches=sum(s['query_count_match'] for s in sessions),selection_count_matches=sum(s['selection_count_match'] for s in sessions),replay_errors=sum(s['replay_errors'] for s in sessions),snapshot_mismatches=sum(s['snapshot_mismatches'] for s in sessions),orphan_select=sum(s['orphan_select'] for s in sessions),unknown=sum(q['label'] is None for q in queries),resolution_counts=dict(collections.Counter(q['resolution'] for q in queries)),selected_match_counts=dict(collections.Counter(q['selected_match'] for q in queries if q['label']==1)))
 (out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
 (R/'checkpoints'/('pilot_complete.json' if args.pilot else 'preprocessing_complete.json')).write_text(json.dumps(summary,indent=2))
if __name__=='__main__':main()
