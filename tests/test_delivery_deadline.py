from pathlib import Path
import tempfile,unittest,subprocess,time,hashlib
from unittest.mock import patch
from pc_helper_background import Transport
class DeadlineTests(unittest.TestCase):
 def test_commit_only_gets_extended_route_deadline(self):
  with tempfile.TemporaryDirectory() as d:
   config=dict(transport='fake',data=d,remote_source='/source',remote_python='/python',remote_root='/helper',route_review_pilot=True,contract='animal-route-replay-v3')
   response=type('Result',(),dict(returncode=0,stdout='{"ok":true,"result":{"status":"accepted"}}',stderr=''))()
   with patch('subprocess.run',return_value=response) as run:
    t=Transport(config);t.rpc(dict(action='commit',token='a'*32));self.assertEqual(run.call_args.kwargs['timeout'],900)
    t.rpc(dict(action='heartbeat',token='a'*32));self.assertEqual(run.call_args.kwargs['timeout'],360)
    t=Transport(dict(config,route_review_pilot=False));t.rpc(dict(action='commit',token='a'*32));self.assertEqual(run.call_args.kwargs['timeout'],180)
   self.assertEqual(list((Path(d)/'requests').glob('*')),[])
 def test_transport_timeout_is_retryable_timeout_error(self):
  with patch('subprocess.run',side_effect=subprocess.TimeoutExpired('fake',900)):
   with self.assertRaises(TimeoutError):Transport(dict(transport='fake')).command('request',timeout=900)
 def test_completed_packet_is_retried_without_reanalysis_and_heartbeat_continues(self):
  from pc_helper_client import run_one
  with tempfile.TemporaryDirectory() as d:
   video=b'video';refs=b'refs';packet=b'completed evidence';commits=[];uploads=[];heartbeats=[];actions=[]
   manifest=dict(catalog_id=1,token='a'*32,contract='test',video_sha256=hashlib.sha256(video).hexdigest(),references_sha256=hashlib.sha256(refs).hexdigest())
   class Fake:
    def rpc(self,request):
     actions.append(request['action'])
     if request['action']=='claim':return manifest
     if request['action']=='heartbeat':heartbeats.append(True);return dict(status='leased')
     if request['action']=='commit':
      commits.append(request.copy());time.sleep(.04)
      if len(commits)==1:
       with patch('subprocess.run',side_effect=subprocess.TimeoutExpired('fake',900)):Transport(dict(transport='fake')).command('request',timeout=900)
      return dict(status='accepted',duplicate=True)
     raise AssertionError(request)
    def download(self,name,path):Path(path).write_bytes(video if name.endswith('video.mp4') else refs)
    def upload(self,path,name):uploads.append(Path(path).read_bytes())
   with patch('pc_helper_client.analyze',return_value=packet) as analyze:
    result=run_one(Fake(),None,Path(d),'test','slot',heartbeat_interval=.01)
   self.assertEqual(analyze.call_count,1);self.assertEqual(commits[0],commits[1]);self.assertEqual(uploads,[packet,packet]);self.assertTrue(heartbeats);self.assertNotIn('release',actions);self.assertTrue(result['receipt']['duplicate'])
