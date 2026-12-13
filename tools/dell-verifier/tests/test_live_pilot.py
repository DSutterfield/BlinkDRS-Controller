from pathlib import Path
import sys,unittest,tempfile,time,copy,json,sqlite3
from contextlib import closing
from unittest.mock import patch,Mock
T=Path(__file__).resolve().parents[1];R=T.parents[1];sys.path[:0]=[str(T),str(R),str(R/'tests')]
from verifier_wire import *
from verifier_gateway import Gateway
from live_provider import Provider
import test_pc_helper_queue as fixture

class LiveWireTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
  for n in('inputs/jobs','inputs/blobs','results','state'):(self.root/n).mkdir(parents=True)
  h=sha(b'a');files={n:dict(sha256=h,bytes=1)for n in NAMES}
  self.binding=dict(runtime={},packet_sha256=h,manifest_sha256=h,pilot_id='a'*32,retrospective_reference_rebind=False)
  self.job=new_job(self.binding,files,kind='live-pilot');atomic(self.root/'inputs/jobs'/(self.job['job_id']+'.json'),self.job)
  self.g=Gateway(self.root,'dell-verifier-v1')
 def test_live_requires_exact_original_bindings(self):
  for k,v in [('retrospective_reference_rebind',True),('pilot_id','bad'),('packet_sha256','f'*64),('manifest_sha256','f'*64)]:
   j=copy.deepcopy(self.job);j['binding'][k]=v;self.assertRaises(Rejected,valid_job,j)
 def test_old_wire_cannot_grant_live(self):
  j=copy.deepcopy(self.job);j['version']='1.0.0';self.assertRaises(Rejected,valid_job,j)
 def test_gateway_refuses_ungranted_or_expired_pilot(self):
  self.assertIsNone(self.g.dispatch(dict(op='claim',seq=1))['job'])
  atomic(self.root/'gateway.json',dict(pilot_id='b'*32,pilot_until=time.time()+60));self.assertIsNone(self.g.dispatch(dict(op='claim',seq=1))['job'])
  atomic(self.root/'gateway.json',dict(pilot_id='a'*32,pilot_until=time.time()-1));self.assertIsNone(self.g.dispatch(dict(op='claim',seq=1))['job'])
 def test_gateway_claims_only_exact_active_grant(self):
  atomic(self.root/'gateway.json',dict(pilot_id='a'*32,pilot_until=time.time()+60));self.assertEqual(self.g.dispatch(dict(op='claim',seq=1))['job'],self.job)
 def test_qualification_backward_compatible(self):
  j=copy.deepcopy(self.job);j.update(kind='qualification',version='1.0.0');self.assertEqual(valid_job(j),j)

class ProviderFaultTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Provider.__new__(Provider);self.p.state=Path(self.t.name);self.p.cfg=dict(until=time.time()+600);self.p.run=Mock()
 def call(self):return self.p(None,{},b'original',[],dict(catalog_id=1),Path('video'),Path('refs'))
 def test_all_unavailable_or_invalid_outputs_fall_back_without_rewriting_packet(self):
  for e in [TimeoutError(),OSError(),Rejected(),ValueError(),KeyError()]:
   self.p.run.side_effect=e;self.assertIsNone(self.call())
  self.assertEqual(len((self.p.state/'events-private.jsonl').read_text().splitlines()),5)
 def test_priority_defers_and_retains_instead_of_native_replay(self):
  from pc_helper_queue import Paused
  self.p.run.side_effect=Paused();self.assertRaises(Paused,self.call)
 def test_timebox_expires_to_native_without_request(self):
  self.p.cfg['until']=time.time()-1;self.assertIsNone(self.call());self.p.run.assert_not_called()

 def test_quality_disagreement_stops_further_offload(self):
  atomic(self.p.state/'quality-stop.json',dict(source_exact=False));self.assertIsNone(self.call());self.p.run.assert_not_called()

 def test_malformed_operator_deadline_falls_back_instead_of_releasing_analysis(self):
  self.p.cfg['until']='invalid';self.assertIsNone(self.call());self.p.run.assert_not_called()
  self.assertEqual(json.loads((self.p.state/'events-private.jsonl').read_text().splitlines()[-1])['state'],'native_fallback')

class QueuePilotTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 row=fixture.HelperQueueTests.row
 observation=fixture.HelperQueueTests.observation
 lease=fixture.HelperQueueTests.lease
 def route(self):
  from pc_helper_wire import encode
  from pc_helper_route_transfer import CONTRACT
  self.q.contract=CONTRACT
  lease=self.q.claim('test-slot',CONTRACT);m=self.q.export(lease['token'],self.root/lease['token']);self.q.transfer_root=self.root
  return m,encode(m,[self.observation()])
 def test_native_fallback_accepts_and_duplicate_does_not_repeat(self):
  from pc_helper_wire import decode
  m,data=self.route();native=Mock(return_value=decode(data)[1]);provider=Mock(return_value=None);self.q.verifier=provider
  with patch('pc_helper_route_transfer.replay',native):
   self.assertEqual(self.q.commit(data)['status'],'accepted');self.assertTrue(self.q.commit(data)['duplicate'])
  self.assertEqual(native.call_count,1);self.assertEqual(provider.call_count,1);self.assertEqual(self.row('select state from identity_analysis_jobs')[0],'done')
 def test_protected_result_still_uses_pi_final_transaction(self):
  from pc_helper_wire import decode
  m,data=self.route();self.q.verifier=Mock(return_value=decode(data)[1])
  with patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Native repeated')):
   self.assertEqual(self.q.commit(data)['status'],'accepted')
  self.assertEqual(self.row('select count(*) from clip_detections')[0],1)
 def test_priority_retains_running_lease_and_packet_for_retry(self):
  from pc_helper_queue import Paused
  m,data=self.route();self.q.verifier=Mock(side_effect=Paused())
  self.assertRaises(Paused,self.q.commit,data);self.assertEqual(self.row('select state from identity_analysis_jobs')[0],'running');self.assertEqual(self.row('select count(*) from clip_detections')[0],0)
class RealProviderFallbackTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 lease=fixture.HelperQueueTests.lease
 row=fixture.HelperQueueTests.row
 def provider(self):
  p=Provider.__new__(Provider);p.db=self.db;p.root=self.root/'gateway';p.state=self.root/'pilot';p.ready=lambda:True
  for n in('inputs/jobs','inputs/blobs','results','state'):(p.root/n).mkdir(parents=True)
  p.state.mkdir();atomic(p.state/'runtime-pins.json',{})
  p.cfg=dict(until=time.time()+600,maximum_clips=4,wait_seconds=0,pilot_id='a'*32,receipt_uid=999,compare_clips=0)
  return p
 def test_real_missing_archive_falls_back_without_issuing(self):
  m=self.lease();p=self.provider()
  with closing(sqlite3.connect(self.db))as c,patch('live_provider.os.path.ismount',return_value=False):
   self.assertIsNone(p(c,{},b'original',[],m,self.archive/'1.mp4',self.root/m['token']/'references.sqlite'))
  self.assertEqual(list((p.root/'inputs/jobs').iterdir()),[])
 def test_real_disconnect_deadline_retains_original_job_and_gallery(self):
  from pc_helper_wire import encode,decode
  m=self.lease();p=self.provider();raw=encode(m,[]);packet,obs=decode(raw)
  with closing(sqlite3.connect(self.db))as c,patch('live_provider.os.path.ismount',return_value=True):
   c.row_factory=sqlite3.Row
   self.assertIsNone(p(c,packet,raw,obs,m,self.archive/'1.mp4',self.root/m['token']/'references.sqlite'))
  jobs=list((p.root/'inputs/jobs').glob('*.json'));self.assertEqual(len(jobs),1)
  folder=p.state/sha(raw);self.assertEqual((folder/'original-packet.json').read_bytes(),raw);self.assertTrue((folder/'gallery.sqlite').is_file())
  self.assertEqual(json.loads((p.state/'events-private.jsonl').read_text().splitlines()[-1])['error_kind'],'TimeoutError')

if __name__=='__main__':unittest.main()
