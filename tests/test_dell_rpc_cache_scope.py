import ast,json,tempfile,unittest
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'tools/dell-analyzer'
class RPCBudgetTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'data/requests').mkdir(parents=True);tree=ast.parse((D/'analyzer_wrapper.py').read_text());fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='prepare_rpc_script');self.ns=dict(Path=Path,ROOT=self.root,json=json);exec(compile(ast.Module(body=[fn],type_ignores=[]),'analyzer_wrapper.py','exec'),self.ns)
 def tearDown(self):self.tmp.cleanup()
 def prepare(self,action):
  p=self.root/'data/requests/a.sh';p.write_text('run -p CPUQuota=150% OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python\n'+json.dumps(dict(action=action,token='a'*32))+'\nREQUEST\n');r=self.ns['prepare_rpc_script']([str(p)]);return r,p.read_text()
 def test_commit_only_enables_bounded_exact_motion_cache(self):
  r,s=self.prepare('commit');self.assertIn('CPUQuota=100%',s);self.assertIn('BLINK_ROUTE_FRAME_CACHE_MB=64',s);self.assertIn('BLINK_ROUTE_MOTION_CACHE_MB=512 BLINK_ROUTE_LAZY_MOTION_SPILL=1',s);self.assertIn('BLINK_ROUTE_SOURCE_IO_SECONDS=120',s);self.assertEqual(r['action'],'commit')
 def test_other_actions_keep_original_memory_behavior(self):
  for action in('claim','heartbeat','release','cancel'):
   with self.subTest(action=action):r,s=self.prepare(action);self.assertNotIn('BLINK_ROUTE_MOTION_CACHE_MB',s);self.assertNotIn('BLINK_ROUTE_SOURCE_IO_SECONDS',s);self.assertIn('CPUQuota=100%',s)
 def test_invalid_action_and_unowned_path_fail_closed(self):
  with self.assertRaises(AssertionError):self.prepare('unknown')
  with self.assertRaises(ValueError):self.ns['prepare_rpc_script']([str(self.root/'elsewhere.sh')])
if __name__=='__main__':unittest.main(verbosity=2)
