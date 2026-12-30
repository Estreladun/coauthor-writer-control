import unittest
from preprocess import parse_session,u16,apply_delta,apply_origin,remove_prompt,CONNP
M=dict(session_id='fixture',worker_id='test_writer',prompt_code='test',temperature='0.2',num_query='1',num_selected='0')
def events(names):
 out=[]
 for i,name in enumerate(names):
  e=dict(eventName=name,eventSource='api' if name in ['system-initialize','suggestion-open','text-insert','suggestion-close-api'] else 'user',eventTimestamp=1000*i,currentDoc='Prompt\n' if i==0 else '',currentCursor=6,currentTemperature='0.2',currentSuggestions=[],textDelta='')
  if name=='suggestion-close-api':e['eventName']='suggestion-close'
  if name=='suggestion-open':e['currentSuggestions']=[dict(index=0,original=' result',trimmed='result')]
  if name=='text-insert':e['textDelta']={'ops':[{'retain':6},{'insert':' result'}]}
  out.append(e)
 return out
class ParserTests(unittest.TestCase):
 def run_events(self,names):return parse_session(M,events(names))
 def test_repeated_get_is_one_display(self):
  s,q,_,_=self.run_events(['system-initialize','suggestion-get','suggestion-get','suggestion-open','suggestion-close'])
  self.assertEqual(s['raw_get_events'],2);self.assertEqual(len(q),1);self.assertEqual(q[0]['label'],0)
 def test_reopen_can_change_closed_round_to_accepted(self):
  s,q,c,_=self.run_events(['system-initialize','suggestion-get','suggestion-open','suggestion-close','suggestion-reopen','suggestion-select','suggestion-close-api','text-insert'])
  self.assertEqual(len(q),1);self.assertEqual(q[0]['label'],1);self.assertEqual(q[0]['reopen_count'],1);self.assertEqual(q[0]['selected_match'],'unique_exact');self.assertEqual(c[0]['selected_exact'],1)
 def test_reopened_set_can_be_selected_twice(self):
  s,q,c,_=self.run_events(['system-initialize','suggestion-get','suggestion-open','suggestion-select','suggestion-close-api','text-insert','suggestion-reopen','suggestion-select','suggestion-close-api','text-insert'])
  self.assertEqual(len(q),1);self.assertEqual(q[0]['label'],1);self.assertEqual(q[0]['select_count'],2);self.assertEqual(q[0]['unique_match_events'],2);self.assertEqual(s['selected_events'],2);self.assertEqual(s['api_insert_confirmations'],2);self.assertEqual(c[0]['selected_exact'],1)
 def test_unresolved_display_is_not_negative(self):
  _,q,_,_=self.run_events(['system-initialize','suggestion-get','suggestion-open'])
  self.assertIsNone(q[0]['label']);self.assertEqual(q[0]['analysis_eligible'],0)
 def test_api_close_alone_is_unknown(self):
  _,q,_,_=self.run_events(['system-initialize','suggestion-get','suggestion-open','suggestion-close-api'])
  self.assertIsNone(q[0]['label']);self.assertEqual(q[0]['analysis_eligible'],0)
 def test_next_get_resolves_nonselection(self):
  _,q,_,_=self.run_events(['system-initialize','suggestion-get','suggestion-open','suggestion-get','suggestion-close-api'])
  self.assertEqual(q[0]['label'],0);self.assertEqual(q[0]['analysis_eligible'],1)
 def test_utf16_emoji_and_prompt_provenance(self):
  initial='A'+chr(0x1F600)+'B\n';delta={'ops':[{'retain':1},{'delete':2},{'insert':'x'}]};doc,errors=apply_delta(u16(initial),delta);origin=apply_origin('p'*5,delta,'user')
  self.assertEqual(doc.decode('utf-16-le'),'AxB\n');self.assertEqual(errors,0);self.assertEqual(remove_prompt(doc,origin).decode('utf-16-le'),'x')
if __name__=='__main__':unittest.main(verbosity=2)
