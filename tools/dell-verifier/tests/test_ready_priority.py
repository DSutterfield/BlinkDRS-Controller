from pathlib import Path
from contextlib import closing
import sys,unittest,json,time,os,sqlite3
from unittest.mock import patch,Mock
T=Path(__file__).resolve().parents[1];R=T.parents[1];sys.path[:0]=[str(T),str(R),str(R/'tests')]
from verifier_wire import canonical,sha,new_job,atomic
from ready_priority import defer_to_ready,ready_peer,YIELD_SECONDS
from live_provider import Provider
from pc_helper_queue import VerificationPending,Paused
import test_pc_helper_queue as fixture

class ReadyPriorityTests(unittest.TestCase):
 setUpBase=fixture.HelperQueueTests.setUp
 def setUp(self):
  self.setUpBase();self.q.max_slots=3
  self.current=self.q.claim('DRS01_SVR-slot-1','contract');self.current=self.q.export(self.current['token'],self.root/self.current['token'])
  from identity_analysis import queue_clip
  queue_clip(self.db,2);self.peer=self.q.claim('DRS01_SVR-slot-2','contract');self.peer=self.q.export(self.peer['token'],self.root/self.peer['token'])
  self.data=b'current original packet';peerdata=b'peer original packet';self.digest=sha(peerdata);self.p=Provider.__new__(Provider);self.p.cfg=dict(async_wait=True,until=self.now+600,pilot_id='a'*32,receipt_uid=getattr(os,'getuid',lambda:0)());self.p.state=self.root/'pilot';self.p.state.mkdir();self.p.root=self.root/'protected';(self.p.root/'results').mkdir(parents=True);self.p.ready=lambda:True;self.p.event=Mock()
  self.folder=self.p.state/self.digest;self.folder.mkdir();atomic(self.folder/'manifest.json',self.peer)
  files={n:dict(sha256='b'*64,bytes=1)for n in('video','references','gallery','packet','manifest')};files['packet']['sha256']=self.digest;files['manifest']['sha256']=sha(canonical(self.peer));binding=dict(runtime={},catalog_id=2,packet_sha256=self.digest,manifest_sha256=files['manifest']['sha256'],pilot_id='a'*32,retrospective_reference_rebind=False);self.job=new_job(binding,files,now=int(self.now),kind='live-pilot');atomic(self.folder/'job.json',self.job)
  self.receipt=self.p.root/'results'/(self.job['job_id']+'.json');self.receipt.write_text('{}');self.receipt.chmod(0o444)
 def invoke(self,now=None,allow_pending=False):
  with closing(sqlite3.connect(self.db))as c,patch('ready_priority.time.time',return_value=self.now if now is None else now):return defer_to_ready(c,dict(token=self.current['token']),self.data,self.current,self.p,allow_pending=allow_pending)
 def test_ready_peer_yields_before_native_without_modifying_packet_or_lease(self):
  self.assertRaises(VerificationPending,self.invoke);self.p.event.assert_called_once_with('ready_peer_yield',catalog_id=1,ready_catalog_id=2)
  with closing(sqlite3.connect(self.db))as c:self.assertEqual(c.execute("select count(*)from pc_helper_leases where status='leased'").fetchone()[0],2);self.assertEqual(c.execute('select count(*)from clip_detections').fetchone()[0],0)
  self.assertEqual(self.data,b'current original packet');self.assertTrue(self.receipt.exists())
 def test_same_packet_budget_cannot_be_reset_by_repeated_polls(self):
  self.assertRaises(VerificationPending,self.invoke);self.assertRaises(VerificationPending,self.invoke,self.now+YIELD_SECONDS-1);self.assertIsNone(self.invoke(self.now+YIELD_SECONDS));self.assertIsNone(self.invoke(self.now+YIELD_SECONDS+30))
 def test_accepted_peer_no_longer_blocks_even_with_retained_receipt(self):
  with closing(sqlite3.connect(self.db))as c,c:c.execute("update pc_helper_leases set status='accepted'where catalog_id=2")
  self.assertIsNone(self.invoke());self.assertTrue(self.receipt.exists())
 def test_missing_receipt_and_expired_or_wrong_owner_lease_do_not_block(self):
  self.receipt.chmod(0o600);self.receipt.unlink();self.assertIsNone(self.invoke());self.receipt.write_text('{}');self.receipt.chmod(0o444)
  for sql in("update pc_helper_leases set expires=0 where catalog_id=2","update pc_helper_leases set expires=9999999999,owner='legacy'where catalog_id=2"):
   with closing(sqlite3.connect(self.db))as c,c:c.execute(sql)
   self.assertIsNone(self.invoke())
 def test_expired_job_or_other_pilot_does_not_block(self):
  self.job['expires']=self.job['issued']+1;atomic(self.folder/'job.json',self.job);self.assertIsNone(self.invoke(self.now+2))
  self.job['expires']=self.job['issued']+600;self.job['binding']['pilot_id']='c'*32;atomic(self.folder/'job.json',self.job);self.assertIsNone(self.invoke())
 def test_changed_manifest_or_lease_does_not_block(self):
  changed=dict(self.peer,video_sha256='f'*64);atomic(self.folder/'manifest.json',changed);self.assertIsNone(self.invoke());atomic(self.folder/'manifest.json',self.peer)
  with closing(sqlite3.connect(self.db))as c,c:c.execute("update pc_helper_leases set manifest='{}'where catalog_id=2")
  self.assertIsNone(self.invoke())
 def test_unprotected_or_wrong_owner_receipt_does_not_block(self):
  self.p.cfg['receipt_uid']+=1;self.assertIsNone(self.invoke())
  if os.name!='nt':
   self.p.cfg['receipt_uid']-=1;self.receipt.chmod(0o666);self.assertIsNone(self.invoke())
 def test_controller_priority_still_defers_without_native_replay(self):
  self.p.ready=lambda:False;self.assertRaises(Paused,self.invoke)
 def test_quality_stop_expiry_and_legacy_mode_do_not_create_starvation(self):
  atomic(self.p.state/'quality-stop.json',{});self.assertIsNone(self.invoke());(self.p.state/'quality-stop.json').unlink();self.p.cfg['until']=self.now+59;self.assertIsNone(self.invoke());self.p.cfg.update(until=self.now+600,async_wait=False);self.assertIsNone(self.invoke())
 def test_bad_budget_metadata_is_advisory_only(self):
  f=self.p.state/'ready-priority';f.mkdir();(f/(sha(self.data)+'.json')).write_text('{broken');self.assertIsNone(self.invoke())
 def missing(self):
  self.receipt.chmod(0o600);self.receipt.unlink()
 def test_pending_peer_gets_only_one_ten_second_native_grace(self):
  self.missing();self.assertRaises(VerificationPending,self.invoke,self.now,True);self.assertIsNone(self.invoke(self.now+10,True));self.assertIsNone(self.invoke(self.now+20,True));self.p.event.assert_called_once_with('native_peer_grace',catalog_id=1,ready_catalog_id=2)
 def test_receipt_four_seconds_after_native_admission_uses_ready_priority(self):
  self.missing();self.assertRaises(VerificationPending,self.invoke,self.now,True)
  self.receipt.write_text('{}');self.receipt.chmod(0o444);self.assertRaises(VerificationPending,self.invoke,self.now+4,True);self.assertIsNone(self.invoke(self.now+YIELD_SECONDS,True));self.assertEqual(self.p.event.call_args.args[0],'ready_peer_yield')
 def test_pending_peer_does_not_delay_new_protected_input_preparation(self):
  self.missing();self.assertIsNone(self.invoke());self.assertFalse((self.p.state/'ready-priority').exists())
 def test_timed_out_peer_cannot_request_native_grace(self):
  self.missing();self.job.update(issued=int(self.now)-901,expires=int(self.now)+100);atomic(self.folder/'job.json',self.job);self.assertIsNone(self.invoke(self.now,True))
 def test_own_ready_receipt_is_not_deferred_to_avoid_circular_yield(self):
  # Even with another ready peer, own receipt admission proceeds to full checks.
  f=self.p.state/sha(self.data);f.mkdir();j=dict(self.job);j['binding']=dict(self.job['binding'],packet_sha256=sha(self.data));atomic(f/'job.json',j);atomic(f/'manifest.json',self.current)
  with closing(sqlite3.connect(self.db))as c: self.assertIsNone(self.p.pending(c,dict(token=self.current['token']),self.data,self.current))

class FinalAdmissionTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 observation=fixture.HelperQueueTests.observation
 def test_receipt_arriving_during_preparation_yields_at_last_native_gate(self):
  from pc_helper_route_transfer import CONTRACT
  from pc_helper_wire import encode,decode
  self.q.contract=CONTRACT;m=self.q.claim('DRS01_SVR-slot-1',CONTRACT);m=self.q.export(m['token'],self.root/m['token']);self.q.transfer_root=self.root;data=encode(m,[self.observation()])
  v=Mock(return_value=None);v.pending.return_value=None;v.before_native.side_effect=VerificationPending();self.q.verifier=v
  with patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Native replay started ahead of ready peer')):self.assertRaises(VerificationPending,self.q.commit,data)
  v.before_native.side_effect=None
  with patch('pc_helper_route_transfer.replay',return_value=decode(data)[1])as replay:self.assertEqual(self.q.commit(data)['status'],'accepted');self.assertEqual(replay.call_count,1)
  self.assertEqual(self.q.commit(data),dict(status='accepted',duplicate=True))
 def test_verified_result_never_runs_native_admission_or_replay(self):
  from pc_helper_route_transfer import CONTRACT
  from pc_helper_wire import encode,decode
  self.q.contract=CONTRACT;m=self.q.claim('DRS01_SVR-slot-1',CONTRACT);m=self.q.export(m['token'],self.root/m['token']);self.q.transfer_root=self.root;data=encode(m,[self.observation()]);v=Mock(return_value=decode(data)[1]);v.pending.return_value=None;v.before_native.side_effect=AssertionError('Ready proof was made to yield');self.q.verifier=v
  with patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Repeated native inference')):self.assertEqual(self.q.commit(data)['status'],'accepted')

class LateReceiptOrderTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 observation=fixture.HelperQueueTests.observation
 def test_four_second_arrival_keeps_same_packets_and_accepts_peer_before_native(self):
  from pc_helper_route_transfer import CONTRACT
  from pc_helper_wire import encode,decode
  from identity_analysis import queue_clip
  self.q.contract=CONTRACT;self.q.max_slots=3;self.q.transfer_root=self.root
  current=self.q.claim('DRS01_SVR-slot-1',CONTRACT);current=self.q.export(current['token'],self.root/current['token']);queue_clip(self.db,2);peer=self.q.claim('DRS01_SVR-slot-2',CONTRACT);peer=self.q.export(peer['token'],self.root/peer['token'])
  original=encode(current,[self.observation()]);other=encode(peer,[self.observation()]);p=Provider.__new__(Provider);p.state=self.root/'pilot';p.state.mkdir();p.root=self.root/'protected';(p.root/'results').mkdir(parents=True);p.cfg=dict(async_wait=True,until=self.now+600,pilot_id='a'*32,receipt_uid=getattr(os,'getuid',lambda:0)(),wait_seconds=900);p.ready=lambda:True;p.event=Mock()
  folder=p.state/sha(other);folder.mkdir();atomic(folder/'manifest.json',peer);files={n:dict(sha256='b'*64,bytes=1)for n in('video','references','gallery','packet','manifest')};files['packet']['sha256']=sha(other);files['manifest']['sha256']=sha(canonical(peer));job=new_job(dict(runtime={},catalog_id=2,packet_sha256=sha(other),manifest_sha256=files['manifest']['sha256'],pilot_id='a'*32,retrospective_reference_rebind=False),files,now=int(self.now),kind='live-pilot');atomic(folder/'job.json',job)
  # Verification output is mocked only in this synthetic ordering test; the
  # separate real-role/full-clip run checks the actual authenticated seam.
  p.run=lambda *args:decode(other)[1]if args[3]['catalog_id']==2 else None;self.q.verifier=p
  with patch('ready_priority.time.time',return_value=self.now),patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Native started in the four-second receipt window')):self.assertRaises(VerificationPending,self.q.commit,original)
  receipt=p.root/'results'/(job['job_id']+'.json');receipt.write_text('{}');receipt.chmod(0o444)
  with patch('ready_priority.time.time',return_value=self.now+4),patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Native passed a ready peer')):
   self.assertRaises(VerificationPending,self.q.commit,original);self.assertEqual(self.q.commit(other)['status'],'accepted')
  with patch('ready_priority.time.time',return_value=self.now+4),patch('pc_helper_route_transfer.replay',return_value=decode(original)[1])as replay:self.assertEqual(self.q.commit(original)['status'],'accepted');self.assertEqual(replay.call_count,1)
  with closing(sqlite3.connect(self.db))as c:
   self.assertEqual(c.execute("select result_sha256 from pc_helper_leases where token=?and status='accepted'",(current['token'],)).fetchone()[0],sha(original));self.assertEqual(c.execute("select result_sha256 from pc_helper_leases where token=?and status='accepted'",(peer['token'],)).fetchone()[0],sha(other))

if __name__=='__main__':unittest.main()
