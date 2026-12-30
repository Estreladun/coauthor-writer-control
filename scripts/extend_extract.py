"""Trace original AI character identities; no semantic retention claims."""
from pathlib import Path
from array import array
from collections import Counter
import csv,json,re,heapq,math,argparse
from preprocess import u16,WORD,HEDGEP,CONNP,writecsv
R=Path(__file__).resolve().parents[1];E=R/'extensions';VERSION='retention-v1'
HORIZONS=[30,60,120]
def latin_unit(x):return 65<=x<=90 or 97<=x<=122
def word_unit(x):return chr(x).isalnum() or x==95
def units(b):a=array('H');a.frombytes(b);return a
def marker_specs(text):
 out=[]
 for family,pattern in [('hedge',HEDGEP),('connector',CONNP)]:
  for m in pattern.finditer(text):
   if family=='connector' and m.group().lower()=='thus' and re.match(r'\s+far\b',text[m.end():],re.I):continue
   out.append(dict(family=family,expression=m.group(),begin=len(u16(text[:m.start()]))//2,end=len(u16(text[:m.end()]))//2))
 return out
def intact_marker(marker,origins,docunits,positions):
 expected=marker['_uids']
 if not expected:return 0
 start=positions.get(expected[0],-1);end=start+len(expected)
 if start<0 or list(origins[start:end])!=expected:return 0
 if start and word_unit(docunits[start-1]):return 0
 if end<len(docunits) and word_unit(docunits[end]):return 0
 return 1
def track_session(meta,base,requests,candidates,events=None):
 sid=meta['session_id'];ev=events if events is not None else [json.loads(x) for x in (R/'data/raw/sessions'/f'{sid}.jsonl').read_text().splitlines() if x.strip()]
 first=next(x for x in ev if x['eventName']=='system-initialize')
 doc=u16(first['currentDoc']);origins=array('I',[0])*(len(doc)//2)
 start=ev[0]['eventTimestamp']/1000;end=max(x['eventTimestamp'] for x in ev)/1000-start
 qmap={int(x['event_index']):x for x in requests};cs={}
 for c in candidates:cs.setdefault(c['query_id'],[]).append(c)
 uid_owner=array('I',[0]);uid_latin=bytearray([0]);insertions=[];heap=[];active=None;pending=None;clock=0.;clock_adjustments=0;unattributed_api=0;raw_selects=0
 def snapshots(deadline_limit,inclusive=False):
  nonlocal heap
  while heap and (heap[0][0]<deadline_limit or (inclusive and heap[0][0]<=deadline_limit+1e-8)):
   deadline,idx,h=heapq.heappop(heap);row=insertions[idx];row[f'letters_remaining_{h}']=row['remaining_letters']
   row[f'loss_{h}']=int(row['remaining_letters']<row['original_letters']) if row['original_letters'] else None
   row[f'user_edit_{h}']=int(row['first_user_edit_seconds'] is not None and row['first_user_edit_seconds']<=h+1e-8)
   if row['_markers']:
    pos={int(v):j for j,v in enumerate(origins) if v};du=units(doc)
    for marker in row['_markers']:marker[f'intact_{h}']=intact_marker(marker,origins,du,pos)
 for i,event in enumerate(ev):
  rawt=event['eventTimestamp']/1000-start;t=max(clock,rawt)
  clock_adjustments+=int(rawt<clock-1e-8);clock=t;snapshots(t)
  name=event['eventName'];source=event['eventSource']
  if name=='suggestion-open':active=qmap.get(i)
  if name=='suggestion-select':pending=(active,i,t);raw_selects+=1
  if name not in ['text-insert','text-delete']:continue
  ops=event['textDelta']['ops'];owner=0;row=None;newuids=[]
  if name=='text-insert' and source=='api' and any('insert' in op for op in ops):
   if pending is None:unattributed_api+=1
   else:
    query,select_index,select_t=pending;assert query is not None
    text=''.join(op['insert'] if isinstance(op['insert'],str) else chr(65532) for op in ops if 'insert' in op)
    nletters=sum(ch.isascii() and ch.isalpha() for ch in text);matches=[int(c['candidate_position']) for c in cs.get(query['query_id'],[]) if text==c['original_text'] or text.strip()==c['text'].strip()]
    row=dict(insertion_id=f'{sid}_I{len(insertions)+1:03d}',session_id=sid,writer_id=meta['worker_id'].strip(),query_id=query['query_id'],prompt_code=meta['prompt_code'],generation_condition=query['generation_condition'],stage=query['stage'],event_index=i,selection_event_index=select_index,elapsed_seconds=t,followup_seconds=max(end-t,0),inserted_text=text,word_count=len(WORD.findall(text)),original_letters=nletters,remaining_letters=nletters,first_letter_loss_seconds=None,first_letter_loss_source='',first_user_edit_seconds=None,user_delete_events=0,user_interior_insert_events=0,selected_candidate_position=matches[0] if len(matches)==1 else -1,matching_candidates=len(matches),context_words=query['context_words'],hedge_present=int(bool(HEDGEP.search(text))),connector_present=int(any(m['family']=='connector' for m in marker_specs(text))),_markers=[])
    for h in HORIZONS:row[f'letters_remaining_{h}']=None;row[f'loss_{h}']=None;row[f'user_edit_{h}']=None
    insertions.append(row);owner=len(insertions);pending=None
  parts=[];neworig=array('I');pos=0;touched_delete=set();touched_insert=set()
  for op in ops:
   if 'retain'in op:
    stop=pos+int(op['retain']);assert stop<=len(origins)
    parts.append(doc[2*pos:2*stop]);neworig.extend(origins[pos:stop]);pos=stop
   if 'delete'in op:
    stop=pos+int(op['delete']);assert stop<=len(origins)
    removed=Counter(uid_owner[v] for v in origins[pos:stop] if v and uid_latin[v])
    for who,count in removed.items():
     prev=insertions[who-1];prev['remaining_letters']-=count
     if prev['first_letter_loss_seconds'] is None:prev['first_letter_loss_seconds']=max(t-prev['elapsed_seconds'],0);prev['first_letter_loss_source']=source
     if source=='user':touched_delete.add(who)
    pos=stop
   if 'insert'in op:
    text=op['insert'] if isinstance(op['insert'],str) else chr(65532);b=u16(text);us=units(b)
    if source=='user' and text:
     left=int(neworig[-1]) if neworig else 0;right=int(origins[pos]) if pos<len(origins) else 0
     if left and right and uid_owner[left]==uid_owner[right]:touched_insert.add(int(uid_owner[left]))
    parts.append(b)
    if owner:
     lo=len(uid_owner);vals=array('I',range(lo,lo+len(us)));neworig.extend(vals);newuids.extend(vals)
     uid_owner.extend(array('I',[owner])*len(us));uid_latin.extend(int(latin_unit(x)) for x in us)
    else:neworig.extend(array('I',[0])*len(us))
  parts.append(doc[2*pos:]);neworig.extend(origins[pos:]);doc=b''.join(parts);origins=neworig
  assert len(doc)==2*len(origins)
  for who in touched_delete|touched_insert:
   prev=insertions[who-1]
   if who in touched_delete:prev['user_delete_events']+=1
   if who in touched_insert:prev['user_interior_insert_events']+=1
   if prev['first_user_edit_seconds'] is None:prev['first_user_edit_seconds']=max(t-prev['elapsed_seconds'],0)
  if row is not None:
   for j,spec in enumerate(marker_specs(row['inserted_text'])):
    spec.update(marker_id=row['insertion_id']+f'_M{j+1:02d}',_uids=newuids[spec['begin']:spec['end']])
    for h in HORIZONS:spec[f'intact_{h}']=None
    row['_markers'].append(spec)
   for h in HORIZONS:
    if row['followup_seconds']>=h-1e-8:heapq.heappush(heap,(t+h,len(insertions)-1,h))
 snapshots(end,inclusive=True)
 assert doc.decode('utf-16-le',errors='replace')==base['final_text']
 final_counts=Counter(uid_owner[v] for v in origins if v and uid_latin[v])
 positions={int(v):j for j,v in enumerate(origins) if v};du=units(doc);markers=[]
 for j,row in enumerate(insertions):
  assert row['remaining_letters']==final_counts[j+1] and 0<=row['remaining_letters']<=row['original_letters']
  row['retention_fraction_final']=row['remaining_letters']/row['original_letters'] if row['original_letters'] else None
  row['fate_final']='no_letters' if not row['original_letters'] else ('all' if row['remaining_letters']==row['original_letters'] else ('none' if row['remaining_letters']==0 else 'some'))
  row['user_edited_final']=int(row['first_user_edit_seconds'] is not None)
  row['survival_time']=row['first_letter_loss_seconds'] if row['first_letter_loss_seconds'] is not None else row['followup_seconds'];row['survival_event']=int(row['first_letter_loss_seconds'] is not None)
  for h in HORIZONS:
   row[f'eligible_{h}']=int(row['followup_seconds']>=h-1e-8 and row['original_letters']>0)
   row[f'retention_fraction_{h}']=row[f'letters_remaining_{h}']/row['original_letters'] if row[f'letters_remaining_{h}'] is not None and row['original_letters'] else None
  for m in row.pop('_markers'):
   m['intact_final']=intact_marker(m,origins,du,positions);m.pop('_uids')
   markers.append(dict(insertion_id=row['insertion_id'],query_id=row['query_id'],session_id=sid,writer_id=row['writer_id'],stage=row['stage'],followup_seconds=row['followup_seconds'],**m))
 qa=dict(session_id=sid,insertions=len(insertions),selection_events=raw_selects,unattributed_api_insertions=unattributed_api,final_text_match=True,clock_adjustments=clock_adjustments,original_letters=sum(x['original_letters'] for x in insertions),remaining_letters=sum(x['remaining_letters'] for x in insertions))
 assert qa['insertions']==qa['selection_events'] and unattributed_api==0
 return insertions,markers,qa
def main():
 meta=list(csv.DictReader(open(R/'data/raw/metadata_argumentative.csv')))
 base={x['session_id']:x for x in csv.DictReader(open(R/'data/processed/sessions.csv',encoding='utf-8-sig'))}
 queries={};candidates={}
 for x in csv.DictReader(open(R/'data/processed/requests.csv',encoding='utf-8-sig')):
  for k in ['event_index','context_words']:x[k]=int(x[k])
  queries.setdefault(x['session_id'],[]).append(x)
 for x in csv.DictReader(open(R/'data/processed/candidates.csv',encoding='utf-8-sig')):candidates.setdefault(x['session_id'],[]).append(x)
 ins=[];markers=[];audit=[];cache=E/'checkpoints/retention_sessions';cache.mkdir(exist_ok=True)
 for j,m in enumerate(meta):
  p=cache/(m['session_id']+'.json')
  if p.exists() and (v:=json.loads(p.read_text())).get('version')==VERSION:a,b,c=v['tables']
  else:
   a,b,c=track_session(m,base[m['session_id']],queries.get(m['session_id'],[]),candidates.get(m['session_id'],[]))
   tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(dict(version=VERSION,tables=[a,b,c]),ensure_ascii=False));tmp.replace(p)
  ins.extend(a);markers.extend(b);audit.append(c)
  if (j+1)%50==0:print('TRACKED',j+1,'insertions',len(ins),flush=True)
 writecsv(E/'data/insertions.csv',ins);writecsv(E/'data/markers.csv',markers);writecsv(E/'results/audit/retention_reconciliation.csv',audit)
 summary=dict(sessions=len(audit),insertions=len(ins),markers=len(markers),final_text_matches=sum(x['final_text_match'] for x in audit),unattributed_api=sum(x['unattributed_api_insertions'] for x in audit),clock_adjustments=sum(x['clock_adjustments'] for x in audit),fates=dict(Counter(x['fate_final'] for x in ins)),horizon_eligible={h:sum(x[f'eligible_{h}'] for x in ins) for h in HORIZONS})
 assert len(ins)==4649 and summary['final_text_matches']==615
 (E/'checkpoints/extraction_complete.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
