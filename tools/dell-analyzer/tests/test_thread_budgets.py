from pathlib import Path
import json,unittest
from unittest.mock import patch
import test_claim_overlap as base
from worker_budgets import dell_proposal_threads,check_worker_budgets

class BudgetPolicyTests(unittest.TestCase):
 def test_default_and_qualified_ort_budgets(self):
  self.assertEqual(dell_proposal_threads({}),1)
  for n in(1,2):self.assertEqual(check_worker_budgets(dict(max_slots=3,route_ai_threads=1,proposal_ai_threads=n,cat_proposal_backend='ort')),dict(torch=1,opencv=1,proposal=n,pi_proposal=1))
 def test_rejects_unqualified_and_wrong_type_budgets(self):
  for n in(True,False,0,3,'2',None,[],{}):
   with self.assertRaises(ValueError):dell_proposal_threads(dict(proposal_ai_threads=n,cat_proposal_backend='ort'))
  with self.assertRaises(ValueError):dell_proposal_threads(dict(proposal_ai_threads=2,cat_proposal_backend='opencv'))
 def test_monitor_requires_three_workers_and_one_torch_thread(self):
  for field,values in(('max_slots',(True,1,2,4,'3')),('route_ai_threads',(True,0,2,3,'1'))):
   for value in values:
    cfg=dict(max_slots=3,route_ai_threads=1,proposal_ai_threads=1);cfg[field]=value
    with self.assertRaises(ValueError):check_worker_budgets(cfg)

class ThreadSeparationTests(unittest.TestCase):
 wrapper=base.OverlapGateTests.wrapper
 def config(self,root,n):
  from pc_helper_route_transfer import CONTRACT
  c=json.loads((root/'config.json').read_text());c.update(data=str(root/'data'),remote_source='/qualified/source',remote_root='/qualified/helper',remote_python='/qualified/python',route_review_pilot=True,contract=CONTRACT,cat_proposal_backend='ort',max_slots=3,route_ai_threads=1,proposal_ai_threads=n,pet_feature_cache_mb=8)
  (root/'config.json').write_text(json.dumps(c));return c
 def test_local_proposal_budget_changes_no_other_recognition_environment(self):
  for n in(1,2):
   with self.wrapper(True)as(m,root):
    c=self.config(root,n);actual=m.worker_environment(c);original=m.original_environment(c)
    self.assertEqual({k:actual[k]for k in('BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS')},dict(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS=str(n)))
    excluded={'BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS'};self.assertEqual({k:v for k,v in actual.items()if k not in excluded},{k:v for k,v in original.items()if k not in excluded})
 def test_real_core_rpc_generator_forces_every_pi_action_to_one(self):
  for n in(1,2):
   for action in('claim','heartbeat','commit','release','cancel'):
    with self.wrapper(True)as(m,root):
     c=self.config(root,n);captured=[]
     def command(transport,*args,**kw):
      request=m.prepare_rpc_script(args);text=Path(args[0]).read_text();captured.append((request,text));return json.dumps(dict(ok=True,result=None))
     with patch.object(m.PilotTransport,'command',command):m.PilotTransport(c).rpc(dict(action=action,proposal_ai_threads=3))
     request,text=captured[0];header=text.split(" <<'REQUEST'\n")[0]
     self.assertIn('BLINK_PROPOSAL_THREADS=1 ',header);self.assertNotIn('BLINK_PROPOSAL_THREADS=2 ',header);self.assertIn('BLINK_AI_THREADS=1 ',header);self.assertIn('BLINK_AI_CV_THREADS=1 ',header)
     self.assertEqual(request['proposal_ai_threads'],3);self.assertEqual(json.loads((root/'config.json').read_text())['proposal_ai_threads'],n)
 def test_spawn_selftest_reports_local_budget_and_pi_one(self):
  for n in(1,2):
   with self.wrapper(True)as(m,root):
    c=self.config(root,n);values=[]
    class Queue:
     def put(self,value):values.append(value)
    m.probe(Queue(),c);self.assertTrue(values[0]['passed']);self.assertEqual(values[0]['threads']['BLINK_PROPOSAL_THREADS'],str(n));self.assertEqual(values[0]['pi_proposal_threads'],1)

if __name__=='__main__':unittest.main()
