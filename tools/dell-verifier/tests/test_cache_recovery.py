from pathlib import Path
import sys,tempfile,unittest,json,os,shutil,time
from unittest.mock import Mock
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P));from verifier_client import cleanup_retained_inputs,cache_usage
from verifier_wire import atomic,new_job,sha,canonical,Rejected
from verifier_gateway import Gateway
class PartialCleanupTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=P);self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.blobs=self.root/'data/blobs';self.blobs.mkdir(parents=True);(self.root/'data/jobs').mkdir();(self.root/'data/retained').mkdir();self.h=sha(b'data');files={k:dict(sha256=self.h,bytes=4)for k in('video','references','gallery','packet','manifest')};self.j=new_job(dict(runtime={},packet_sha256=self.h,manifest_sha256=self.h,pilot_id='a'*32,retrospective_reference_rebind=False),files,kind='live-pilot');self.pointer=self.root/'data/retained'/(self.j['job_id']+'.json');self.proof=dict(job_id=self.j['job_id'],packet_sha256=self.h,result_sha256='b'*64,archive_sha256='c'*64);atomic(self.pointer,self.proof);self.partial=self.blobs/(self.h+'.'+'d'*16+'.partial');self.partial.write_bytes(b'bad input copy');(self.blobs/self.h).write_bytes(b'data');self.ack=dict(self.proof,accepted=True,archived=True,nonce=self.j['nonce'],input_files=files);self.conn=Mock();self.conn.rpc.return_value=dict(jobs=[self.ack])
 def test_exact_archive_ack_reclaims_only_input_duplicates(self):
  result=self.root/'data/result.json';result.write_bytes(b'completed work');v=cleanup_retained_inputs(self.root,self.conn);self.assertEqual(v['reclaimed_partial_files'],1);self.assertFalse(self.partial.exists());self.assertFalse((self.blobs/self.h).exists());self.assertTrue(result.exists());self.assertTrue(self.pointer.exists())
 def test_unknown_or_unarchived_keeps_every_copy(self):
  for change in [dict(accepted=False),dict(archived=False)]:self.conn.rpc.return_value=dict(jobs=[dict(self.ack,**change)]);cleanup_retained_inputs(self.root,self.conn);self.assertTrue(self.partial.exists())
 def test_changed_archive_proof_keeps_partial_and_result(self):
  self.conn.rpc.return_value=dict(jobs=[dict(self.ack,archive_sha256='e'*64)]);self.assertRaises(Rejected,cleanup_retained_inputs,self.root,self.conn);self.assertTrue(self.partial.exists())
 def test_shared_unfinished_job_pins_input_and_partial(self):
  f=self.root/'data/jobs'/self.j['job_id'];f.mkdir();atomic(f/'job.json',self.j);cleanup_retained_inputs(self.root,self.conn);self.assertTrue(self.partial.exists());self.assertTrue((self.blobs/self.h).exists())
 def test_unrelated_partial_is_not_removed(self):
  p=self.blobs/('e'*64+'.'+'f'*16+'.partial');p.write_bytes(b'unknown');cleanup_retained_inputs(self.root,self.conn);self.assertTrue(p.exists())
 def test_unrecognized_partial_name_is_not_removed(self):
  p=self.blobs/(self.h+'.diagnostic.partial');p.write_bytes(b'unknown');cleanup_retained_inputs(self.root,self.conn);self.assertTrue(p.exists())
 def test_no_input_manifest_from_older_gateway_fails_closed(self):
  v=dict(self.ack);v.pop('input_files');self.conn.rpc.return_value=dict(jobs=[v]);cleanup_retained_inputs(self.root,self.conn);self.assertTrue(self.partial.exists())
 def test_unavailable_server_keeps_everything(self):
  self.conn.rpc.side_effect=ConnectionError();v=cleanup_retained_inputs(self.root,self.conn);self.assertTrue(v['orphan_cleanup_unavailable']);self.assertTrue(self.partial.exists())
 def test_invalid_input_names_or_hashes_cannot_authorize_removal(self):
  for files in [dict(video=self.j['files']['video']),{k:dict(v,sha256='invalid')for k,v in self.j['files'].items()}]:
   self.conn.rpc.return_value=dict(jobs=[dict(self.ack,input_files=files)]);self.assertRaises(Rejected,cleanup_retained_inputs,self.root,self.conn);self.assertTrue(self.partial.exists())
 def test_malformed_unfinished_job_keeps_everything(self):
  f=self.root/'data/jobs'/('a'*32);f.mkdir();(f/'job.json').write_bytes(b'{}');self.assertRaises(Rejected,cleanup_retained_inputs,self.root,self.conn);self.assertTrue(self.partial.exists())
 def test_readonly_partial_removed_only_after_exact_archive_ack(self):
  self.partial.chmod(0o444);cleanup_retained_inputs(self.root,self.conn);self.assertFalse(self.partial.exists())
 def test_cache_usage_reports_partial_bytes_and_same_budget(self):
  v=cache_usage(self.root);self.assertEqual(v['partial_bytes'],len(b'bad input copy'));self.assertEqual(v['blob_cache_limit_bytes'],2*1024**3)
 def test_successful_pointer_sweep_rotates_for_bounded_followup(self):
  os.utime(self.pointer,(1,1));cleanup_retained_inputs(self.root,self.conn);self.assertGreater(self.pointer.stat().st_mtime,1)
# Reuse the exact existing POSIX custody fixture for real ledger proof metadata.
sys.path.insert(0,str(P/'tests'));from test_continuous import Fixture;from verifier_gateway import Gateway
@unittest.skipIf(os.name=='nt','POSIX protected ledger')
class ArchiveManifestTests(Fixture,unittest.TestCase):
 setUp=Fixture.setup
 def test_input_manifest_is_returned_only_with_durable_archive_proof(self):
  f,j,r=self.make();self.accept(j);s=self.store();s.archive_folder(f);ack=Gateway(self.root,'dell-verifier-v1').dispatch(dict(op='retention',seq=1,job_ids=[j['job_id']]))['jobs'][0];self.assertEqual(ack['input_files'],j['files']);self.assertTrue(ack['archived'])
if __name__=='__main__':unittest.main()
