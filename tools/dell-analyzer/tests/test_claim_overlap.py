from pathlib import Path
import sys,os,json,tempfile,threading,time,unittest,importlib.util,shutil
from contextlib import contextmanager
P=Path(__file__).resolve().parent;R=Path(__file__).resolve().parents[3];RUNTIME=Path(os.environ.get('BLINK_TEST_RUNTIME',str(Path.home()/'AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')));sys.path[:0]=[str(R),str(P.parent)]
class OverlapGateTests(unittest.TestCase):
 @contextmanager
 def wrapper(self,mode=None):
  import pc_helper_background as h
  saved=h.Transport,h.route_environment,h.atomic_json
  with tempfile.TemporaryDirectory(dir=P)as d:
   root=Path(d);(root/'transport').mkdir();(root/'data/requests').mkdir(parents=True);(root/'pilot-install.json').write_text(json.dumps(dict(runtime=str(RUNTIME))));cfg=dict(enabled=True)
   if mode is not None:cfg['overlap_claim_preparation']=mode
   (root/'config.json').write_text(json.dumps(cfg));(root/'transport/connection.json').write_text(json.dumps(dict(host=root.name,username='test')));shutil.copyfile(P.parent/'analyzer_wrapper.py',root/'analyzer_wrapper.py');spec=importlib.util.spec_from_file_location('test_overlap_wrapper',root/'analyzer_wrapper.py');m=importlib.util.module_from_spec(spec)
   try:spec.loader.exec_module(m);yield m,root
   finally:h.Transport,h.route_environment,h.atomic_json=saved
 def wait_inside(self,m,action,entered,release,errors):
  try:
   with m.validation_gate(dict(action=action)):entered.set();release.wait(3)
  except BaseException as e:errors.append(repr(e))
 def test_claim_can_overlap_commit_but_not_another_claim(self):
  with self.wrapper(True)as(m,root):
   e1,e2,r=threading.Event(),threading.Event(),threading.Event();errors=[]
   with m.validation_gate(dict(action='commit')):
    c1=threading.Thread(target=self.wait_inside,args=(m,'claim',e1,r,errors));c1.start();self.assertTrue(e1.wait(2))
    c2=threading.Thread(target=self.wait_inside,args=(m,'claim',e2,r,errors));c2.start();self.assertFalse(e2.wait(.2));r.set();c1.join(3);self.assertTrue(e2.wait(2));c2.join(3)
   self.assertFalse(errors,errors)
 def test_two_commits_remain_serialized(self):
  with self.wrapper(True)as(m,root):
   e,r=threading.Event(),threading.Event();r.set();errors=[]
   with m.validation_gate(dict(action='commit')):
    t=threading.Thread(target=self.wait_inside,args=(m,'commit',e,r,errors));t.start();self.assertFalse(e.wait(.2))
   self.assertTrue(e.wait(2));t.join(3);self.assertFalse(errors,errors)
 def test_default_preserves_old_single_gate(self):
  with self.wrapper()as(m,root):
   e,r=threading.Event(),threading.Event();r.set();errors=[]
   with m.validation_gate(dict(action='commit')):
    t=threading.Thread(target=self.wait_inside,args=(m,'claim',e,r,errors));t.start();self.assertFalse(e.wait(.2))
   self.assertTrue(e.wait(2));t.join(3);self.assertFalse(errors,errors)
 def test_disable_stops_only_waiter_without_entering(self):
  with self.wrapper(True)as(m,root):
   e,r=threading.Event(),threading.Event();errors=[]
   with m.validation_gate(dict(action='commit')):
    t=threading.Thread(target=self.wait_inside,args=(m,'commit',e,r,errors));t.start();time.sleep(.1);(root/'config.json').write_text('{"enabled":false,"overlap_claim_preparation":true}');t.join(2)
   self.assertFalse(e.is_set());self.assertFalse(t.is_alive());self.assertTrue(any('LostLease'in s for s in errors))
 def test_invalid_operator_values_are_rejected(self):
  for bad in(1,'true',[],{}):
   with self.wrapper(bad)as(m,root):
    with self.assertRaises(ValueError):m.claim_preparation_overlap(json.loads((root/'config.json').read_text()))
 def test_resources_and_mode_come_from_operator_not_request(self):
  for mode in(False,True):
   for action in('claim','commit'):
    with self.wrapper(mode)as(m,root):
     p=root/'data/requests/one.sh';body=json.dumps(dict(action=action,_operator_claim_overlap=not mode));p.write_text("systemd-run --user --scope -p MemoryMax=1536M -p MemorySwapMax=0 -p CPUQuota=150% /usr/bin/env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 BLINK_PROPOSAL_THREADS=1 python pc_helper_bridge.py <<'REQUEST'\n"+body+'\nREQUEST\n');request=m.prepare_rpc_script((p,));text=p.read_text();self.assertEqual(request['_operator_claim_overlap'],mode);claim=mode and action=='claim';self.assertIn('-p CPUQuota='+('50%'if claim else'100%')+' ',text);self.assertIn('-p MemoryMax='+('512M'if claim else'1536M')+' ',text);self.assertIn(body,text)
if __name__=='__main__':unittest.main()
