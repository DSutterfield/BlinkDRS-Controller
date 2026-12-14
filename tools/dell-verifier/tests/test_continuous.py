from pathlib import Path
import sys,unittest,tempfile,sqlite3,json,time,os,gzip,shutil
from unittest.mock import Mock,patch
P=Path(__file__).resolve().parent;T=P.parent if P.name=='tests'else P;R=Path(r'C:/Users/DanSu/source/repos/BlinkDRS-Controller')if os.name=='nt'else Path('/home/dan/BlinkDRS-Controller');sys.path[:0]=[str(T),str(R/'tools/dell-verifier'),str(R)]
from verifier_wire import canonical,sha,new_job,atomic,Rejected
from verifier_client import cleanup_accepted,publish_public
from continuous_mode import enabled,event_file
from continuous_store import Store
from verifier_gateway import Gateway

class Fixture:
 def setup(self):
  self.tmp=tempfile.TemporaryDirectory(dir=T);self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name);self.root=self.p/'root';self.state=self.p/'working';self.archive=self.p/'archive';self.db=self.p/'catalog.sqlite';self.uid=getattr(os,'getuid',lambda:0)();self.generation='a'*32;self.now=time.time();self.state.mkdir()
  for name in('inputs/jobs','inputs/blobs','state','results'):(self.root/name).mkdir(parents=True)
  atomic(self.root/'gateway.json',dict(uid=self.uid,archive_uid=self.uid,archive_index=str(self.archive/'index.sqlite')))
  c=sqlite3.connect(self.db);c.execute('CREATE TABLE pc_helper_leases(token TEXT PRIMARY KEY,status TEXT,result_sha256 TEXT,accepted_at REAL,catalog_id INTEGER,manifest TEXT)');c.commit();c.close()
 def make(self,cid=1):
  raw=('original-'+str(cid)).encode();manifest=dict(token=format(cid,'032x'),catalog_id=cid,video_sha256=sha(b'video'),references_sha256=sha(b'references'));data=dict(video=b'video',references=b'references',gallery=b'gallery',packet=raw,manifest=canonical(manifest));files={k:dict(sha256=sha(v),bytes=len(v))for k,v in data.items()};binding=dict(runtime={},catalog_id=cid,packet_sha256=sha(raw),manifest_sha256=files['manifest']['sha256'],pilot_id=self.generation,retrospective_reference_rebind=False);j=new_job(binding,files,kind='live-pilot');folder=self.state/sha(raw);folder.mkdir();atomic(folder/'manifest.json',manifest);(folder/'original-packet.json').write_bytes(raw);atomic(folder/'job.json',j);atomic(folder/'gallery-private.json',dict(sha256=sha(b'gallery'),bytes=7,binding={}))
  for k,v in data.items():
   f=self.root/'inputs/blobs'/files[k]['sha256']
   if not f.exists():f.write_bytes(v)
  atomic(self.root/'inputs/jobs'/(j['job_id']+'.json'),j);result=dict(schema=1,job_id=j['job_id'],nonce=j['nonce'],binding=j['binding'],rows=[],capabilities={},runtime={});atomic(self.root/'results'/(j['job_id']+'.json'),dict(role='dell-verifier-v1',nonce=j['nonce'],binding=j['binding'],result=result,result_sha256=sha(canonical(result))));atomic(self.root/'state'/(j['job_id']+'.json'),dict(state='result',attempts=1));c=sqlite3.connect(self.db);c.execute('INSERT INTO pc_helper_leases VALUES(?,?,?,?,?,?)',(manifest['token'],'leased',None,None,cid,canonical(manifest).decode()));c.commit();c.close();return folder,j,result
 def accept(self,j):
  c=sqlite3.connect(self.db);c.execute("UPDATE pc_helper_leases SET status='accepted',result_sha256=?,accepted_at=?WHERE catalog_id=?",(j['binding']['packet_sha256'],self.now-120,j['binding']['catalog_id']));c.commit();c.close()
 def store(self,**kw):return Store(self.root,self.state,self.archive,self.db,self.generation,uid=self.uid,gid=getattr(os,'getgid',lambda:0)(),**kw)

@unittest.skipIf(os.name=='nt','POSIX root custodian filesystem')
class CustodyTests(Fixture,unittest.TestCase):
 setUp=Fixture.setup
 def test_unaccepted_never_archived_or_reclaimed(self):
  f,j,r=self.make();s=self.store();self.assertIsNone(s.archive_folder(f));self.assertTrue(f.exists());self.assertTrue((self.root/'results'/(j['job_id']+'.json')).exists())
 def test_accepted_exact_bytes_durable_before_reclamation(self):
  f,j,r=self.make();self.accept(j);s=self.store();done=s.archive_folder(f);self.assertTrue(f.exists());g=Gateway(self.root,'dell-verifier-v1');ack=g.dispatch(dict(op='retention',seq=1,job_ids=[j['job_id']]))['jobs'][0];self.assertTrue(ack['archived']);record=json.loads((self.archive/'jobs'/(j['job_id']+'.json')).read_text());h=record['objects']['original-packet.json'];self.assertEqual(gzip.open(self.archive/'objects'/(h+'.gz'),'rb').read(),b'original-1');self.assertTrue(s.reclaim([done]));self.assertFalse(f.exists());self.assertTrue((self.archive/'jobs'/(j['job_id']+'.json')).exists());self.assertFalse((self.root/'inputs/jobs'/(j['job_id']+'.json')).exists())
 def test_more_than_eight_acceptances_roll_without_deleting_completed_evidence(self):
  s=self.store()
  for cid in range(1,13):
   f,j,r=self.make(cid);self.accept(j);s.reclaim([s.archive_folder(f)])
  self.assertEqual(len(list((self.archive/'jobs').glob('*.json'))),12);self.assertEqual(len(list(self.state.glob('*/job.json'))),0)
 def test_changed_accepted_packet_preserved_and_rejected(self):
  f,j,r=self.make();self.accept(j);(f/'original-packet.json').write_bytes(b'changed');s=self.store();self.assertRaises(Rejected,s.archive_folder,f);self.assertTrue(f.exists())
 def test_archive_budget_stops_cleanup_and_keeps_work(self):
  f,j,r=self.make();self.accept(j);s=self.store(budget=1);self.assertRaises(Rejected,s.archive_folder,f);self.assertTrue(f.exists());self.assertTrue((self.root/'results'/(j['job_id']+'.json')).exists())
 def test_missing_receipt_keeps_unsubmitted_completed_work(self):
  f,j,r=self.make();self.accept(j);(self.root/'results'/(j['job_id']+'.json')).unlink();s=self.store();self.assertIsNone(s.archive_folder(f));self.assertTrue(f.exists());ack=Gateway(self.root,'dell-verifier-v1').dispatch(dict(op='retention',seq=1,job_ids=[j['job_id']]))['jobs'][0];self.assertTrue(ack['accepted']);self.assertFalse(ack['archived'])
 def test_late_completed_result_retained_after_native_acceptance(self):
  f,j,r=self.make();self.accept(j);(self.root/'results'/(j['job_id']+'.json')).unlink();s=self.store();self.assertIsNone(s.archive_folder(f));g=Gateway(self.root,'dell-verifier-v1');answer=g.dispatch(dict(op='retain_completed',seq=1,job_id=j['job_id'],result=r));self.assertEqual(answer['state'],'retained');self.assertIsNotNone(s.archive_folder(f))
 def test_confirmed_absent_private_output_can_archive_native_accepted_inputs(self):
  f,j,r=self.make();self.accept(j);(self.root/'results'/(j['job_id']+'.json')).unlink();s=self.store();s.archive_folder(f);g=Gateway(self.root,'dell-verifier-v1');g.dispatch(dict(op='retain_completed',seq=1,job_id=j['job_id'],result=None));self.assertIsNotNone(s.archive_folder(f))
 def test_unknown_job_cannot_claim_accepted_cleanup(self):
  f,j,r=self.make();self.store();g=Gateway(self.root,'dell-verifier-v1');self.assertRaises(Rejected,g.dispatch,dict(op='retain_completed',seq=1,job_id=j['job_id'],result=r));self.assertTrue(f.exists())
 def test_shared_live_and_legacy_blobs_are_pinned(self):
  f,j,r=self.make(1);f2,j2,r2=self.make(2);self.accept(j);s=self.store();s.reclaim([s.archive_folder(f)]);self.assertTrue((self.root/'inputs/blobs'/j2['files']['gallery']['sha256']).exists());self.assertTrue(f2.exists())
 def test_archive_then_recovery_is_idempotent(self):
  f,j,r=self.make();self.accept(j);s=self.store();a=s.archive_folder(f);b=s.archive_folder(f);self.assertEqual(a['record'],b['record']);self.assertTrue(s.reclaim([b]))
 def test_confirmed_absent_output_is_not_reclaimed_as_new_analysis(self):
  f,j,r=self.make();p=self.root/'gateway.json';v=json.loads(p.read_text());v.update(pilot_id=self.generation,pilot_until=time.time()+100);atomic(p,v);atomic(self.root/'state'/(j['job_id']+'.json'),dict(state='no_completed_output',role='dell-verifier-v1'));self.assertIsNone(Gateway(self.root,'dell-verifier-v1').dispatch(dict(op='claim',seq=1))['job']);self.assertTrue(f.exists())
 def test_wrong_receipt_binding_is_not_discarded(self):
  f,j,r=self.make();self.accept(j);rp=self.root/'results'/(j['job_id']+'.json');v=json.loads(rp.read_text());v['nonce']='f'*64;atomic(rp,v);s=self.store();self.assertRaises(Rejected,s.archive_folder,f);self.assertTrue(rp.exists());self.assertTrue(f.exists())

 def test_recovery_finishes_an_accepted_cleanup_interrupted_after_rename(self):
  f,j,r=self.make();self.accept(j);s=self.store();s.archive_folder(f)
  for category in('inputs/jobs','state','results'):(self.root/category/(j['job_id']+'.json')).unlink()
  os.rename(f,f.with_name('.accepted-'+f.name));s.cycle();self.assertFalse(f.with_name('.accepted-'+f.name).exists());self.assertTrue((self.archive/'jobs'/(j['job_id']+'.json')).exists());self.assertFalse((self.root/'inputs/blobs'/j['files']['video']['sha256']).exists())
 def test_recovery_retains_duplicates_if_archive_proof_is_damaged(self):
  f,j,r=self.make();self.accept(j);s=self.store();s.archive_folder(f);(self.archive/'jobs'/(j['job_id']+'.json')).write_bytes(b'{}');self.assertRaises(Rejected,s.recover_archived);self.assertTrue(f.exists())
 def test_claim_snapshot_cannot_reclaim_an_accepted_job_during_gc(self):
  f,j,r=self.make();self.accept(j);s=self.store();done=s.archive_folder(f);p=self.root/'gateway.json';cfg=json.loads(p.read_text());cfg.update(pilot_id=self.generation,pilot_until=time.time()+100);atomic(p,cfg);g=Gateway(self.root,'dell-verifier-v1');load=g.load_job
  def racing(jid,fresh=True):
   result=load(jid,fresh);s.reclaim([done]);return result
  with patch.object(g,'load_job',side_effect=racing):self.assertIsNone(g.dispatch(dict(op='claim',seq=1))['job'])
  self.assertFalse((self.root/'inputs/jobs'/(j['job_id']+'.json')).exists());self.assertEqual(json.loads((self.root/'state'/(j['job_id']+'.json')).read_text())['state'],'result')
 def test_damaged_archive_record_cannot_authorize_cleanup(self):
  f,j,r=self.make();self.accept(j);s=self.store();s.archive_folder(f);rp=self.archive/'jobs'/(j['job_id']+'.json');rp.write_bytes(b'{}');g=Gateway(self.root,'dell-verifier-v1');self.assertRaises(Rejected,g.accepted,j['job_id']);self.assertTrue(f.exists())
 def test_missing_archived_object_cannot_authorize_cleanup(self):
  f,j,r=self.make();self.accept(j);s=self.store();s.archive_folder(f);record=json.loads((self.archive/'jobs'/(j['job_id']+'.json')).read_text());(self.archive/'objects'/(record['objects']['original-packet.json']+'.gz')).unlink();g=Gateway(self.root,'dell-verifier-v1');self.assertRaises(FileNotFoundError,g.accepted,j['job_id']);self.assertTrue(f.exists())
 def test_new_input_preparation_lock_defers_reclaim(self):
  import fcntl
  f,j,r=self.make();self.accept(j);s=self.store();done=s.archive_folder(f)
  with (self.root/'inputs/producer.lock').open('r+')as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);self.assertFalse(s.reclaim([done]));self.assertTrue(f.exists())
  self.assertTrue(s.reclaim([done]));self.assertFalse(f.exists())
 def test_crash_after_object_publication_adopts_exact_orphan(self):
  f,j,r=self.make();self.accept(j);s=self.store();source=f/'original-packet.json';h=s.object(source)
  with s.connect()as c:c.execute('DELETE FROM objects WHERE sha=?',(h,))
  self.assertEqual(s.object(source),h);self.assertTrue(source.exists())

@unittest.skipIf(os.name=='nt','POSIX custodian health')
class CustodianHealthTests(Fixture,unittest.TestCase):
 def setUp(self):
  Fixture.setup(self);from contextlib import ExitStack
  self.stack=ExitStack();self.addCleanup(self.stack.close);self.helper=self.p/'helper';self.helper.mkdir();atomic(self.helper/'config.json',dict(max_slots=3,source_sha256={},verifier_app_sha256={}))
  atomic(self.root/'continuous-policy.json',dict(enabled=True,generation=self.generation,state_directory=str(self.state),catalog=str(self.db),archive=str(self.archive),archive_gid=getattr(os,'getgid',lambda:0)()))
  atomic(self.root/'state/role-pulse.json',dict(utc=time.time(),last_claim_utc=time.time()-200))
  from continuous_store import protected
  self.stack.enter_context(patch('continuous_guard.protected',side_effect=lambda p,uid=0:protected(p,self.uid)))
  self.stack.enter_context(patch('continuous_guard.os.path.ismount',return_value=True));self.stack.enter_context(patch('continuous_guard.shutil.disk_usage',return_value=Mock(free=30*1024**3)))
  self.response=Mock();self.response.__enter__=Mock(return_value=self.response);self.response.__exit__=Mock(return_value=False);self.response.read.return_value=b'{"status":"ok"}'
  self.api=self.stack.enter_context(patch('continuous_guard.urlopen',return_value=self.response));self.storemock=self.stack.enter_context(patch('continuous_guard.Store'));self.storemock.return_value.cycle.return_value=dict(archived=0,archive_bytes=0)
 def cycle(self):
  from continuous_guard import cycle
  return cycle(self.root,self.helper,self.p/'repo')
 def test_disabled_admission_does_not_read_catalog_or_probe(self):
  p=self.root/'continuous-policy.json';v=json.loads(p.read_text());v['enabled']=False;atomic(p,v);self.assertFalse(self.cycle()['ready']);self.storemock.assert_not_called();self.api.assert_not_called()
 def test_healthy_busy_verifier_need_not_claim_while_working(self):
  f,j,r=self.make();atomic(self.root/'state'/(j['job_id']+'.json'),dict(state='leased',last_activity=time.time()));self.assertTrue(self.cycle()['ready'])
 def test_abandoned_verifier_lease_disables_admission(self):
  f,j,r=self.make();atomic(self.root/'state'/(j['job_id']+'.json'),dict(state='leased',last_activity=time.time()-121));self.assertRaisesRegex(RuntimeError,'heartbeat',self.cycle)
 def test_stale_role_pulse_disables_admission(self):
  atomic(self.root/'state/role-pulse.json',dict(utc=time.time()-91,last_claim_utc=time.time()));self.assertFalse(self.cycle()['ready'])
 def test_source_pin_or_recognition_stop_disables_admission(self):
  atomic(self.helper/'config.json',dict(max_slots=2,source_sha256={},verifier_app_sha256={}));self.assertRaisesRegex(RuntimeError,'Source pin',self.cycle)
  atomic(self.helper/'config.json',dict(max_slots=3,source_sha256={},verifier_app_sha256={}));atomic(self.state/'quality-stop.json',{});self.assertRaisesRegex(RuntimeError,'Recognition',self.cycle)
 def test_controller_latency_disables_admission(self):
  with patch('continuous_guard.time.monotonic',side_effect=[0,2]):self.assertRaisesRegex(RuntimeError,'responsiveness',self.cycle)
 def test_archive_reserve_or_failure_disables_admission(self):
  with patch('continuous_guard.shutil.disk_usage',return_value=Mock(free=1024)):self.assertRaisesRegex(RuntimeError,'reserve',self.cycle)
  self.storemock.return_value.cycle.side_effect=OSError('disk unavailable');self.assertRaises(OSError,self.cycle)

 def test_live_health_does_not_wait_for_archival_compression(self):
  from continuous_guard import cycle
  result=cycle(self.root,self.helper,self.p/'repo',archive_status=dict(state='running',heartbeat=time.time(),result=dict(archive_bytes=123)))
  self.assertTrue(result['ready']);self.assertEqual(result['archive_bytes'],123);self.storemock.assert_not_called()
 def test_stalled_or_failed_archiver_disables_admission(self):
  from continuous_guard import cycle
  for status in [dict(state='running',heartbeat=time.time()-91),dict(state='failed',heartbeat=time.time(),error='OSError')]:self.assertRaisesRegex(RuntimeError,'archiver',cycle,self.root,self.helper,self.p/'repo',status)
 def test_archiver_progress_and_completion_are_observed(self):
  from continuous_guard import ArchiveWorker
  w=ArchiveWorker(self.root);w.step();self.assertEqual(w.sample()['state'],'ready');callback=self.storemock.call_args.kwargs['progress']
  with patch('continuous_guard.time.time',return_value=123456):callback()
  self.assertEqual(w.sample()['heartbeat'],123456)
 def test_archiver_errors_are_retained_as_failed_health(self):
  from continuous_guard import ArchiveWorker
  self.storemock.return_value.cycle.side_effect=OSError('private fixture');w=ArchiveWorker(self.root);w.step();self.assertEqual(w.sample()['state'],'failed');self.assertEqual(w.sample()['error'],'OSError')

 def test_accepted_reclamation_race_does_not_disable_healthy_admission(self):
  from continuous_guard import cycle
  f,j,r=self.make();path=self.root/'inputs/jobs'/(j['job_id']+'.json');real=Path.read_bytes
  def reading(p):
   if p==path:raise FileNotFoundError('accepted job reclaimed')
   return real(p)
  with patch.object(Path,'read_bytes',reading):result=cycle(self.root,self.helper,self.p/'repo',archive_status=dict(state='running',heartbeat=time.time(),result={}))
  self.assertTrue(result['ready'])

class ClientCleanupTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=T);self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);(self.root/'data/jobs').mkdir(parents=True);(self.root/'data/blobs').mkdir();self.conn=Mock();h=sha(b'data');files={k:dict(sha256=h,bytes=4)for k in('video','references','gallery','packet','manifest')};self.j=new_job(dict(runtime={},packet_sha256=h,manifest_sha256=h,pilot_id='a'*32,retrospective_reference_rebind=False),files,kind='live-pilot');self.f=self.root/'data/jobs'/self.j['job_id'];self.f.mkdir();atomic(self.f/'job.json',self.j);self.result=dict(schema=1,job_id=self.j['job_id'],nonce=self.j['nonce'],binding=self.j['binding'],rows=[],capabilities={},runtime={});atomic(self.f/'result.json',self.result);(self.root/'data/blobs'/h).write_bytes(b'data');self.ack=dict(job_id=self.j['job_id'],accepted=True,archived=True,packet_sha256=self.j['binding'].get('packet_sha256'),nonce=self.j['nonce'],archive_sha256='c'*64,result_sha256=sha(canonical(self.result)))
 def test_unknown_and_unaccepted_work_is_not_removed(self):
  self.conn.rpc.return_value=dict(jobs=[dict(job_id=self.j['job_id'],accepted=False)]);cleanup_accepted(self.root,self.conn);self.assertTrue(self.f.exists())
 def test_archived_matching_result_reclaims_only_duplicates(self):
  self.conn.rpc.return_value=dict(jobs=[self.ack]);r=cleanup_accepted(self.root,self.conn);self.assertFalse(self.f.exists());self.assertEqual(r['archived_jobs'],1);self.assertTrue((self.root/'data/retained'/(self.j['job_id']+'.json')).exists())
 def test_wrong_nonce_or_archive_digest_keeps_finished_result(self):
  for change in(dict(nonce='f'*64),dict(archive_sha256='bad'),dict(result_sha256='f'*64)):
   self.conn.rpc.return_value=dict(jobs=[dict(self.ack,**change)]);self.assertRaises(Rejected,cleanup_accepted,self.root,self.conn);self.assertTrue((self.f/'result.json').exists())
 def test_completed_unsubmitted_output_is_sent_for_retention_first(self):
  self.conn.rpc.side_effect=[dict(jobs=[dict(self.ack,archived=False)]),dict(state='retained',sha256=sha(canonical(self.result)))];r=cleanup_accepted(self.root,self.conn);self.assertEqual(r['retained_outputs'],1);self.assertTrue(self.f.exists());self.assertTrue((self.f/'receipt.json').exists())
 def test_absent_private_output_is_acknowledged_without_deleting_inputs_yet(self):
  (self.f/'result.json').unlink();self.conn.rpc.side_effect=[dict(jobs=[dict(self.ack,archived=False)]),dict(state='retained',sha256=None,no_result=True)];cleanup_accepted(self.root,self.conn);self.assertIsNone(self.conn.rpc.call_args.kwargs['result']);self.assertTrue(self.f.exists())
 def test_shared_unaccepted_input_is_not_reclaimed(self):
  second=new_job(self.j['binding'],self.j['files'],kind='live-pilot');folder=self.root/'data/jobs'/second['job_id'];folder.mkdir();atomic(folder/'job.json',second);self.conn.rpc.return_value=dict(jobs=[self.ack,dict(job_id=second['job_id'],accepted=False)]);cleanup_accepted(self.root,self.conn);self.assertTrue(folder.exists());self.assertTrue((self.root/'data/blobs'/self.j['files']['gallery']['sha256']).exists())
 def test_readonly_private_scratch_is_removed_only_after_archive_proof(self):
  frames=self.f/'frames';frames.mkdir();p=frames/'frame.bin';p.write_bytes(b'private temporary pixels');p.chmod(0o444);self.conn.rpc.return_value=dict(jobs=[self.ack]);cleanup_accepted(self.root,self.conn);self.assertFalse(self.f.exists())
 def test_server_unavailable_keeps_everything(self):
  self.conn.rpc.side_effect=OSError();r=cleanup_accepted(self.root,self.conn);self.assertTrue(r['unavailable']);self.assertTrue(self.f.exists())
 def test_public_status_lock_does_not_abort_analysis(self):
  with patch('verifier_client.atomic',side_effect=PermissionError()),patch('verifier_client.time.sleep'):self.assertFalse(publish_public(self.root,'status.json',{}))
 def test_public_writer_retries_then_succeeds(self):
  with patch('verifier_client.atomic',side_effect=[PermissionError(),None])as write,patch('verifier_client.time.sleep'):self.assertTrue(publish_public(self.root,'cache-status.json',{}));self.assertEqual(write.call_count,2)

class ContinuousHealthTests(unittest.TestCase):
 def test_missing_stale_wrong_generation_and_locked_authority_fail_closed(self):
  with tempfile.TemporaryDirectory(dir=T)as folder:
   root=Path(folder);cfg=dict(mode='continuous',pilot_id='a'*32);self.assertFalse(enabled(root,cfg));p=root/'continuous-health.json';atomic(p,dict(generation='a'*32,ready=True,utc=time.time(),valid_until=time.time()+90));p.chmod(0o444);self.assertTrue(enabled(root,cfg,expected_uid=getattr(os,'getuid',lambda:0)()));self.assertFalse(enabled(root,dict(cfg,pilot_id='b'*32),expected_uid=getattr(os,'getuid',lambda:0)()));self.assertFalse(enabled(root,cfg,expected_uid=getattr(os,'getuid',lambda:0)()+1))
   with patch('continuous_mode.time.time',return_value=time.time()+91):self.assertFalse(enabled(root,cfg,expected_uid=getattr(os,'getuid',lambda:0)()))
 def test_legacy_mode_does_not_require_continuous_guard(self):self.assertTrue(enabled(Path('/missing'),{}))
 def test_continuous_logs_are_hour_segmented_legacy_unchanged(self):
  with tempfile.TemporaryDirectory(dir=T)as f:self.assertEqual(event_file(f,{}).name,'events-private.jsonl');self.assertEqual(event_file(f,dict(mode='continuous')).parent.name,'events')

if __name__=='__main__':unittest.main()
