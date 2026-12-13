from pathlib import Path
import json,sys,tempfile,unittest,time,types,threading,importlib.util,hashlib,os
from contextlib import contextmanager
from unittest.mock import patch
P=Path(__file__).parent;RUNTIME=Path(__import__('os').environ.get('BLINK_TEST_RUNTIME',str(Path.home()/'AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')));sys.path.insert(0,str(P.parent));sys.path.insert(0,str(RUNTIME/'source'))
from controller_wait import completed_command,handoff_remaining,controller_idle
import pc_helper_client as client
class Result:
 def __init__(self,value):self.stdout=json.dumps(value)
PAUSED=dict(ok=False,error='Paused',message='Controller busy')
ACCEPTED=dict(ok=True,result=dict(status='accepted',duplicate=False))
class Tests(unittest.TestCase):
 def test_pause_retains_original_client_packet_and_heartbeats(self):
  with tempfile.TemporaryDirectory(dir=P)as folder:
   token='a'*32;video=b'original video';refs=b'original refs';data=b'exact completed packet'
   manifest=dict(token=token,contract='test',catalog_id=17,video_sha256=client.sha(video),references_sha256=client.sha(refs))
   class Transport:
    def __init__(self):self.actions=[];self.uploads=[];self.invocations=[];self.polls=0;self.heartbeats=0
    def download(self,name,path):Path(path).write_bytes(video if name.endswith('video.mp4')else refs)
    def upload(self,path,name):self.uploads.append((name,Path(path).read_bytes()))
    def rpc(self,request):
     self.actions.append(request.copy())
     if request['action']=='claim':return manifest
     if request['action']=='heartbeat':self.heartbeats+=1;return dict(status='leased')
     if request['action']=='release':return{}
     def invoke():
      self.invocations.append(json.dumps(request,sort_keys=True));return Result(PAUSED if len(self.invocations)==1 else dict(ok=True,result=dict(status='retry_scoring'))if len(self.invocations)==2 else ACCEPTED)
     def idle():self.polls+=1;return self.polls>=3
     result,_,_=completed_command(request,invoke,idle,lambda:None,sleep=lambda _:time.sleep(.01),can_retry_scoring=lambda:True)
     return json.loads(result.stdout)['result']
   transport=Transport()
   with patch.object(client,'analyze',return_value=data)as analyze:
    result=client.run_one(transport,object(),Path(folder),'test','test-slot',heartbeat_interval=.005)
   self.assertEqual(analyze.call_count,1);self.assertGreater(transport.heartbeats,0)
   self.assertEqual(len(transport.uploads),1);self.assertEqual(transport.uploads[0][1],data)
   self.assertEqual(len(transport.invocations),3);self.assertEqual(len(set(transport.invocations)),1);self.assertEqual(result['token'],token)
   self.assertNotIn('release',[r['action']for r in transport.actions]);self.assertTrue((Path(folder)/token/'receipt.json').exists())
 def test_fences_and_scoring_results_pass_through(self):
  for response in [dict(ok=False,error=e)for e in('ReferenceChanged','ReviewChanged','Conflict','ValueError')]+[dict(ok=True,result=dict(status='retry_scoring',retry_after=1)),dict(ok=True,result=dict(status='accepted',duplicate=True))]:
   calls=[]
   result,n,seconds=completed_command(dict(action='commit'),lambda:(calls.append(1)or Result(response)),lambda:False,lambda:None)
   self.assertEqual(json.loads(result.stdout),response);self.assertEqual(len(calls),1);self.assertEqual(n,0)
 def test_claim_pause_is_not_hidden(self):
  r,_,_=completed_command(dict(action='claim'),lambda:Result(PAUSED),lambda:False,lambda:None)
  self.assertEqual(json.loads(r.stdout),PAUSED)
 def test_cancel_or_lost_lease_stops_wait_without_committing(self):
  for message in('stop requested','heartbeat rejected'):
   calls=[];checks=[]
   def check():
    checks.append(1)
    if len(checks)>3:raise client.LostLease(message)
   with self.assertRaises(client.LostLease):completed_command(dict(action='commit'),lambda:(calls.append(1)or Result(PAUSED)),lambda:False,check,sleep=lambda _:None)
   self.assertEqual(len(calls),1)
 def test_view_restarting_before_commit_keeps_waiting(self):
  seq=iter([PAUSED,PAUSED,ACCEPTED]);calls=[]
  r,n,_=completed_command(dict(action='commit'),lambda:(calls.append(1)or Result(next(seq))),lambda:True,lambda:None)
  self.assertEqual(n,2);self.assertEqual(len(calls),3);self.assertEqual(json.loads(r.stdout),ACCEPTED)
 def test_advisory_handoff_is_bounded(self):
  for value in ({},None,dict(until_utc='bad'),dict(until_utc=0),dict(until_utc=100)):
   self.assertEqual(handoff_remaining(value,10),0)
  self.assertEqual(handoff_remaining(dict(until_utc=12),10),2)
 def test_controller_poll_fails_closed_and_manual_save_is_busy(self):
  class Reply:
   def __init__(self,v):self.v=v
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self):return json.dumps(self.v).encode()
  for active,state,expected in [(True,'idle',False),(False,'recording',False),(False,'saving',False),(False,'idle',True),(False,'saved',True)]:
   with patch('controller_wait.urlopen',side_effect=[Reply(dict(active=active)),Reply(dict(state=state))]):self.assertIs(controller_idle('192.0.2.1'),expected)
  with patch('controller_wait.urlopen',side_effect=OSError('offline')):self.assertFalse(controller_idle('192.0.2.1'))
 def test_actual_transport_reuses_identical_rpc_and_releases_gate_while_waiting(self):
  with tempfile.TemporaryDirectory(dir=P)as folder:
   root=Path(folder);(root/'data/requests').mkdir(parents=True);(root/'transport').mkdir()
   (root/'config.json').write_text('{"enabled":true}');(root/'transport/connection.json').write_text('{"host":"192.0.2.1","username":"test"}')
   (root/'pilot-install.json').write_text(json.dumps(dict(runtime=str(RUNTIME))))
   (root/'analyzer_wrapper.py').write_bytes((P.parent/'analyzer_wrapper.py').read_bytes())
   sys.path.insert(0,str(P.parent));spec=importlib.util.spec_from_file_location('protocol_test',root/'analyzer_wrapper.py');m=importlib.util.module_from_spec(spec)
   import pc_helper_background as helper
   old=(helper.Transport,helper.route_environment,helper.atomic_json)
   try:
    spec.loader.exec_module(m);held=[];scripts=[];seq=iter([PAUSED,dict(ok=True,result=dict(status='retry_verification',retry_after=1)),dict(ok=True,result=dict(status='retry_scoring')),ACCEPTED])
    @contextmanager
    def gate(request):
     held.append(True)
     try:yield 0.
     finally:held.pop()
    def idle(host):self.assertFalse(held);return True
    def invoke(args,**kwargs):
     self.assertTrue(held);scripts.append(Path(args[-1]).read_bytes());return types.SimpleNamespace(returncode=0,stderr='',stdout=json.dumps(next(seq)))
    cfg=json.loads(Path(os.environ.get('BLINK_TEST_EXPECTED_CONFIG',str(Path(__file__).resolve().parents[1]/'expected-config.json'))).read_text());cfg['data']=str(root/'data');cfg['enabled']=True
    (root/'config.json').write_text(json.dumps(cfg))
    transport=m.PilotTransport(cfg)
    with patch.object(m,'validation_gate',gate),patch.object(m,'controller_idle',idle),patch.object(m.subprocess,'run',invoke):
     result=transport.rpc(dict(action='commit',token='a'*32,sha256='b'*64))
    self.assertEqual(result,ACCEPTED['result']);self.assertEqual(len(scripts),4);self.assertEqual(len(set(scripts)),1)
    text=scripts[0].decode();self.assertIn('CPUQuota=100%',text);self.assertIn('BLINK_AI_THREADS=1',text);self.assertIn('MemoryMax=1536M',text)
    self.assertEqual(json.loads(text.rsplit('\nREQUEST',1)[0].rsplit('\n',1)[1]),dict(action='commit',token='a'*32,sha256='b'*64))
   finally:helper.Transport,helper.route_environment,helper.atomic_json=old
 @unittest.skipUnless(os.name=='nt','Windows named-mutex scheduling')
 def test_claim_gets_handoff_without_parallel_pi_actions(self):
  with tempfile.TemporaryDirectory(dir=P)as folder:
   root=Path(folder);(root/'data').mkdir();(root/'transport').mkdir();(root/'config.json').write_text('{"enabled":true}')
   (root/'transport/connection.json').write_text(json.dumps(dict(host='test-'+root.name,username='test')))
   (root/'pilot-install.json').write_text(json.dumps(dict(runtime=str(RUNTIME))))
   (root/'analyzer_wrapper.py').write_bytes((P.parent/'analyzer_wrapper.py').read_bytes())
   sys.path.insert(0,str(P.parent));spec=importlib.util.spec_from_file_location('dispatch_test',root/'analyzer_wrapper.py');module=importlib.util.module_from_spec(spec)
   import pc_helper_background as helper
   old=(helper.Transport,helper.route_environment,helper.atomic_json)
   try:
    spec.loader.exec_module(module);order=[];active=[]
    def worker(action):
     with module.validation_gate(dict(action=action)):
      active.append(action);self.assertEqual(len(active),1);order.append(action);time.sleep(.03);active.pop()
    with module.validation_gate(dict(action='commit')):
     commit=threading.Thread(target=worker,args=('commit',));commit.start();time.sleep(.03)
     (root/'data/claim-handoff.json').write_text(json.dumps(dict(until_utc=time.time()+.4)))
     claim=threading.Thread(target=worker,args=('claim',));claim.start();time.sleep(.03)
    commit.join(3);claim.join(3);self.assertFalse(commit.is_alive()or claim.is_alive());self.assertEqual(order,['claim','commit'])
   finally:helper.Transport,helper.route_environment,helper.atomic_json=old
if __name__=='__main__':unittest.main()

class DeferredVerificationTests(unittest.TestCase):
 def test_wait_releases_invocation_scope_and_retains_exact_request(self):
  calls=[];phases=[];sleeps=[]
  def invoke():
   calls.append('same RPC');return Result(dict(ok=True,result=dict(status='retry_verification',retry_after=2)))if len(calls)==1 else Result(ACCEPTED)
  result,pauses,seconds=completed_command(dict(action='commit'),invoke,lambda:True,lambda:None,phases.append,sleep=sleeps.append,can_retry_scoring=lambda:True)
  self.assertEqual(json.loads(result.stdout),ACCEPTED);self.assertEqual(calls,['same RPC','same RPC']);self.assertEqual(sleeps,[1,1]);self.assertEqual(phases,['waiting_for_verifier','retrying_saved_verification']);self.assertEqual(pauses,0)
 def test_legacy_caller_does_not_silently_wait_on_new_status(self):
  r=Result(dict(ok=True,result=dict(status='retry_verification')));out,_,_=completed_command(dict(action='commit'),lambda:r,lambda:True,lambda:None);self.assertIs(out,r)
