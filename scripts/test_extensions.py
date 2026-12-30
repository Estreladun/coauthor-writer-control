import unittest,copy
from preprocess import parse_session
from extend_extract import track_session
M=dict(session_id='fixture',worker_id='writer',prompt_code='topic',temperature='0.2',num_query='1',num_selected='1')
def event(name,t,source='user',delta='',suggestions=None):
 return dict(eventName=name,eventSource=source,eventTimestamp=int(t*1000),currentDoc='',currentCursor=2,currentTemperature='0.2',currentSuggestions=suggestions or [],textDelta=delta)
def trial(edits=(),end=100,text='may help'):
 init=event('system-initialize',0,'api');init['currentDoc']='P \n'
 ev=[init,event('suggestion-get',1),event('suggestion-open',2,'api',suggestions=[dict(index=0,original=text,trimmed=text)]),event('suggestion-select',3),event('suggestion-close',3,'api'),event('text-insert',4,'api',{'ops':[{'retain':2},{'insert':text}]})]
 ev.extend(edits);ev.append(event('cursor-forward',end));s,q,c,_=parse_session(M,events=ev);return track_session(M,s,q,c,events=ev)
class RetentionTests(unittest.TestCase):
 def test_unchanged_source_letters_and_marker(self):
  rows,markers,qa=trial();r=rows[0];self.assertEqual(r['original_letters'],7);self.assertEqual(r['letters_remaining_60'],7);self.assertEqual(r['fate_final'],'all');self.assertEqual(markers[0]['intact_60'],1);self.assertEqual(markers[0]['intact_final'],1)
 def test_deleted_then_retyped_is_new_provenance(self):
  edits=[event('text-delete',20,delta={'ops':[{'retain':2},{'delete':3}]}),event('text-insert',21,delta={'ops':[{'retain':2},{'insert':'may'}]})]
  rows,markers,_=trial(edits);r=rows[0];self.assertEqual(r['remaining_letters'],4);self.assertEqual(r['letters_remaining_60'],4);self.assertEqual(r['fate_final'],'some');self.assertEqual(markers[0]['intact_final'],0);self.assertEqual(r['first_letter_loss_seconds'],16)
 def test_internal_insertion_can_break_marker_without_letter_loss(self):
  edits=[event('text-insert',20,delta={'ops':[{'retain':3},{'insert':'X'}]})];rows,markers,_=trial(edits);r=rows[0];self.assertEqual(r['fate_final'],'all');self.assertEqual(r['user_edit_60'],1);self.assertEqual(markers[0]['intact_60'],0)
 def test_insufficient_followup_is_not_a_retained_60s_outcome(self):
  rows,markers,_=trial(end=30);r=rows[0];self.assertEqual(r['eligible_60'],0);self.assertIsNone(r['letters_remaining_60']);self.assertIsNone(markers[0]['intact_60'])
 def test_snapshot_includes_event_at_exact_deadline(self):
  rows,_,_=trial([event('text-delete',64,delta={'ops':[{'retain':2},{'delete':3}]})]);self.assertEqual(rows[0]['letters_remaining_60'],4)
 def test_utf16_non_bmp_deletion_does_not_delete_latin_letters(self):
  text='may '+chr(0x1F600)+' help';edits=[event('text-delete',20,delta={'ops':[{'retain':6},{'delete':2}]})];rows,markers,_=trial(edits,text=text);self.assertEqual(rows[0]['original_letters'],7);self.assertEqual(rows[0]['fate_final'],'all');self.assertEqual(markers[0]['intact_final'],1)

class ChoiceLikelihoodTests(unittest.TestCase):
 def setUp(self):
  import numpy as np
  self.np=np;self.X=np.array([[1.,0.],[0.,1.],[.2,.4],[.8,.1]]);self.y=np.array([1.,0.,0.,1.]);self.codes=np.array([0,0,1,1]);self.starts=np.array([0,2]);self.beta=np.array([.3,-.2])
 def test_probabilities_normalize_within_each_set(self):
  from choice_model import choice_parts
  p=choice_parts(self.beta,self.X,self.codes,self.starts)[2];self.np.testing.assert_allclose(self.np.add.reduceat(p,self.starts),1,atol=1e-12)
 def test_analytic_gradient_matches_finite_difference(self):
  from choice_model import objective
  loss,g=objective(self.beta,self.X,self.y,self.codes,self.starts);fd=[]
  for j in range(2):
   step=self.np.zeros(2);step[j]=1e-6;fd.append((objective(self.beta+step,self.X,self.y,self.codes,self.starts)[0]-objective(self.beta-step,self.X,self.y,self.codes,self.starts)[0])/2e-6)
  self.np.testing.assert_allclose(g,fd,atol=1e-8)
 def test_writer_resampling_weights_equal_duplicated_sets(self):
  from choice_model import objective
  a,ga=objective(self.beta,self.X,self.y,self.codes,self.starts,self.np.array([2.,1.]))
  take=self.np.array([0,1,0,1,2,3]);b,gb=objective(self.beta,self.X[take],self.y[take],self.np.array([0,0,1,1,2,2]),self.np.array([0,2,4]));self.assertAlmostEqual(a,b,places=12);self.np.testing.assert_allclose(ga,gb,atol=1e-12)
 def test_candidate_permutation_preserves_likelihood(self):
  from choice_model import objective
  a,ga=objective(self.beta,self.X,self.y,self.codes,self.starts);take=self.np.array([1,0,3,2]);b,gb=objective(self.beta,self.X[take],self.y[take],self.codes,self.starts);self.assertAlmostEqual(a,b,places=12);self.np.testing.assert_allclose(ga,gb,atol=1e-12)

if __name__=='__main__':unittest.main(verbosity=2)
