"""Fault-injection checks for nonintrusive capture1.1.0,2026-12-06."""
from pathlib import Path
import unittest,tempfile,sys,types,importlib.util,json
from unittest.mock import patch
P=Path(__file__).resolve().parent
(P/'test-temp').mkdir(exist_ok=True);tempfile.tempdir=str(P/'test-temp')
spec=importlib.util.spec_from_file_location('capture_under_test',P/'pilot_capture.py');capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();capture.P=Path(self.tmp.name);capture.context.clear()
 def tearDown(self):self.tmp.cleanup()
 def install(self,replay=None,prepare=None,commit=None):
  class Queue:
   db=str(capture.P/'missing.sqlite');archive=capture.P/'missing-archive';transfer_root=capture.P/'missing-transfer'
  Queue.commit=commit or(lambda self,data:dict(status='accepted'))
  route=types.SimpleNamespace(replay=replay or(lambda *a,**k:[]));ia=types.SimpleNamespace(prepare_detections=prepare or(lambda *a,**k:[]))
  modules={'pc_helper_queue':types.SimpleNamespace(Coordinator=Queue,path_in=lambda root,p:Path(root)/p),'pc_helper_route_transfer':route,'identity_analysis':ia,'pc_helper_wire':types.SimpleNamespace(decode=lambda data:({'token':'0'*32},[]),canonical=lambda value:json.dumps(value).encode(),encode_rows=lambda result,include:[{k:v for k,v in row.items()if not k.startswith('_')}for row in result]),'pilot_review':types.SimpleNamespace(review=lambda *a:[])}
  with patch.dict(sys.modules,modules):capture.install(dict(phase='unit',arm='baseline'))
  return Queue,route,ia
 def test_capture_begin_failure_cannot_change_acceptance(self):
  q,r,ia=self.install();self.assertEqual(q().commit(b'packet'),{'status':'accepted'})
 def test_capture_finish_failure_cannot_change_acceptance(self):
  def original(self,data):capture.context.update(sample=capture.P,cid=1);return dict(status='accepted')
  q,r,ia=self.install(commit=original);self.assertEqual(q().commit(b'packet'),{'status':'accepted'});self.assertTrue((capture.P/'capture-failure.json').exists())
 def test_unknown_certificate_is_never_serialized_from_preparation(self):
  class Certificate:pass
  value=[({'_animal_route_certificate':Certificate()},None,None,[])]
  q,r,ia=self.install(prepare=lambda *a,**k:value);capture.context['sample']=capture.P
  self.assertIs(ia.prepare_detections(None,1,[]),value)
 def test_replay_returns_same_objects_when_recording_raises(self):
  value=[{'subject_type':'Cat','_certificate':object()}];q,r,ia=self.install(replay=lambda *a,**k:value);capture.context['sample']=capture.P
  self.assertIs(r.replay(),value)
 def test_real_replay_failure_still_propagates(self):
  def fail(*a,**k):raise ValueError('source validation failed')
  q,r,ia=self.install(replay=fail)
  with self.assertRaisesRegex(ValueError,'source validation'):r.replay()
 def test_real_scoring_failure_still_propagates(self):
  def fail(*a,**k):raise ValueError('real scoring error')
  q,r,ia=self.install(prepare=fail)
  with self.assertRaisesRegex(ValueError,'real scoring'):ia.prepare_detections(None,1,[])
 def test_real_commit_failure_still_propagates(self):
  def fail(*a,**k):raise ValueError('real publication error')
  q,r,ia=self.install(commit=fail)
  with self.assertRaisesRegex(ValueError,'real publication'):q().commit(b'packet')
 def test_observational_error_disqualifies_sample_only(self):
  capture.context['sample']=capture.P
  self.assertIsNone(capture.safely(lambda:capture.freeze(object())))
  self.assertNotIn('sample',capture.context);self.assertTrue((capture.P/'capture-failure.json').exists())
 def test_scalar_and_crop_recording_preserves_values(self):
  self.assertEqual(capture.freeze({'confidence':.123456789,'crop':b'abc'})['confidence'],.123456789)
  self.assertEqual(capture.freeze(b'abc')['length'],3)
if __name__=='__main__':unittest.main()
