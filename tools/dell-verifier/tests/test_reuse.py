from pathlib import Path
import sys,unittest,tempfile,sqlite3,json,time
from contextlib import closing
from unittest.mock import patch,Mock
T=Path(__file__).resolve().parents[1];R=T.parents[1];sys.path[:0]=[str(T),str(R),str(R/'tests')]
from verifier_wire import canonical,sha,atomic
from verifier_client import reuse_local
from gallery_cache import GalleryCache,project
from verifier_inputs import fresh,query_fingerprints
from pc_helper_queue import VerificationPending
import test_pc_helper_queue as fixture

class GalleryReuseTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 def test_shared_gallery_preserves_each_native_query_and_reuses_immutable_bytes(self):
  from identity_analysis import queue_clip
  queue_clip(self.db,2);queue_clip(self.db,3);cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);b=cache.get(c,2)
   self.assertEqual(query_fingerprints(c,[1,2,3]),query_fingerprints(c,[1,2,3],reuse_queries=False))
   self.assertFalse(a['reused']);self.assertTrue(b['reused']);self.assertEqual(a['sha256'],b['sha256']);self.assertEqual(set(b['binding']['scope']),{'2'})
   with closing(sqlite3.connect(Path(b['path'])))as exported:
    exported.row_factory=sqlite3.Row;self.assertEqual(query_fingerprints(c,[2]),query_fingerprints(exported,[2]))
 def test_next_batch_does_not_waste_scope_on_already_issued_packets(self):
  from identity_analysis import queue_clip
  for cid in [2,3,4]:queue_clip(self.db,cid)
  self.q.max_slots=3
  for i in range(3):self.q.claim('slot-'+str(i),'contract')
  for cid in [2,3]:
   f=self.root/('packet-'+str(cid));f.mkdir();atomic(f/'job.json',dict(binding=dict(catalog_id=cid)))
  cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);b=cache.get(c,4);self.assertTrue(b['reused']);self.assertEqual(a['sha256'],b['sha256'])
 def test_confirmed_teaching_clip_cannot_share_another_clips_query_digest(self):
  from identity_analysis import publish_detections
  from identity_store import create_identity,assign_identity
  obs=fixture.HelperQueueTests.observation(self);publish_detections(self.db,1,'source',[obs]);identity=create_identity(self.db,'test cat','Cat');assign_identity(self.db,1,identity['identity_id'],'Cat')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;c.execute("INSERT INTO identity_samples(identity_id,detection_id,embedding,model_version,quality_score)VALUES(?,(SELECT detection_id FROM clip_detections WHERE catalog_id=1 AND confirmed=1 LIMIT 1),?,'fixture',.8)",(identity['identity_id'],b'fixture-vector'));c.commit();a=query_fingerprints(c,[1,2,3]);b=query_fingerprints(c,[1,2,3],reuse_queries=False);self.assertEqual(a,b)
   support=[k for k in a if k.startswith('1:native-support:Cat:')];self.assertTrue(support);self.assertTrue(any(a[k]!=a['2:'+k.split(':',1)[1]]for k in support))
 def test_own_human_review_requires_fresh_gallery_without_removing_old_copy(self):
  from identity_store import mark_unknown_motion
  cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);mark_unknown_motion(self.db,1);b=cache.get(c,1)
   self.assertFalse(b['reused']);self.assertNotEqual(a['path'],b['path']);self.assertTrue(Path(a['path']).exists())
 def test_identity_edit_cannot_reuse_prior_path_decisions(self):
  from identity_store import create_identity
  cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);create_identity(self.db,'test','Cat');b=cache.get(c,1);self.assertFalse(b['reused'])
 def test_unrelated_scope_review_does_not_invalidate_unchanged_consumer(self):
  from identity_analysis import queue_clip
  from identity_store import mark_unknown_motion
  queue_clip(self.db,2);cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);mark_unknown_motion(self.db,1);b=cache.get(c,2);self.assertTrue(b['reused']);self.assertEqual(a['sha256'],b['sha256'])
 def test_corrupt_cache_never_published_as_reuse(self):
  cache=GalleryCache(self.db,self.root/'cache')
  with closing(sqlite3.connect(self.db))as c:
   c.row_factory=sqlite3.Row;a=cache.get(c,1);Path(a['path']).write_bytes(b'corrupt');self.assertRaises(ValueError,cache.get,c,1)

class LocalBytesTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.p=Path(self.t.name);self.root=self.p/'protected';(self.root/'data/blobs').mkdir(parents=True);self.analyzer=self.p/'analyzer';self.token='a'*32
  self.body=b'original bytes';self.meta=dict(sha256=sha(self.body),bytes=len(self.body));self.job=dict(files={n:self.meta for n in ['video','references','packet']})
  self.folder=self.analyzer/'data/slot-2'/self.token;self.folder.mkdir(parents=True)
 def test_only_hash_matched_leased_bytes_are_reused(self):
  for n in ['video.mp4','references.sqlite','pending-result.json']:(self.folder/n).write_bytes(self.body)
  reused=reuse_local(self.root,self.analyzer,self.job,dict(token=self.token));self.assertTrue(reused);self.assertEqual((self.root/'data/blobs'/self.meta['sha256']).read_bytes(),self.body)
 def test_same_size_tampered_bytes_are_not_reused(self):
  (self.folder/'video.mp4').write_bytes(b'X'*len(self.body));self.assertEqual(reuse_local(self.root,self.analyzer,self.job,dict(token=self.token)),[]);self.assertFalse((self.root/'data/blobs'/self.meta['sha256']).exists())
 def test_unsafe_attempt_path_refused(self):
  self.assertRaises(ValueError,reuse_local,self.root,self.analyzer,self.job,dict(token='../keys'))

class DeferredTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 lease=fixture.HelperQueueTests.lease
 observation=fixture.HelperQueueTests.observation
 def test_async_owner_compatibility_keeps_legacy_helpers_on_native_path(self):
  from live_provider import Provider
  m=self.lease();p=Provider.__new__(Provider);p.cfg={'async_wait':True}
  with closing(sqlite3.connect(self.db))as c:
   self.assertFalse(p.supported(c,{'token':m['token']}));c.execute("update pc_helper_leases set owner='DRS01_SVR-slot-1'");self.assertTrue(p.supported(c,{'token':m['token']}))
 def test_bad_pending_metadata_falls_through_to_full_authoritative_checks(self):
  from live_provider import Provider
  p=Provider.__new__(Provider);p.cfg=dict(async_wait=True,until='invalid')
  self.assertIsNone(p.pending(None,{},b'original',{}))
 def test_pending_keeps_lease_and_does_not_repeat_expensive_source_guards(self):
  from pc_helper_wire import encode
  from pc_helper_route_transfer import CONTRACT
  self.q.contract=CONTRACT;m=self.q.claim('slot',CONTRACT);m=self.q.export(m['token'],self.root/m['token']);self.q.transfer_root=self.root
  v=Mock();v.pending.side_effect=VerificationPending();self.q.verifier=v;data=encode(m,[self.observation()])
  with patch.object(self.q,'_verify_inputs',side_effect=AssertionError('Expensive guard during wait')):self.assertRaises(VerificationPending,self.q.commit,data)
  with closing(sqlite3.connect(self.db))as c:self.assertEqual(c.execute('select status from pc_helper_leases').fetchone()[0],'leased');self.assertEqual(c.execute('select count(*)from clip_detections').fetchone()[0],0)
 def test_identity_race_across_provider_return_rechecks_proof(self):
  from pc_helper_wire import encode,decode
  from pc_helper_route_transfer import CONTRACT
  from identity_store import create_identity
  self.q.contract=CONTRACT;m=self.q.claim('slot',CONTRACT);m=self.q.export(m['token'],self.root/m['token']);self.q.transfer_root=self.root;data=encode(m,[self.observation()]);calls=[]
  def verified(*a):
   calls.append(1)
   if len(calls)==1:create_identity(self.db,'new profile','Cat')
   return decode(data)[1]
  self.q.verifier=verified
  with patch('pc_helper_route_transfer.replay',side_effect=AssertionError('Repeated inference')):self.assertEqual(self.q.commit(data)['status'],'accepted')
  self.assertEqual(len(calls),2)
class FairQueueTests(unittest.TestCase):
 def test_oldest_issued_job_wins_over_lexical_filename_order(self):
  from verifier_wire import new_job
  from verifier_gateway import Gateway
  with tempfile.TemporaryDirectory()as folder:
   root=Path(folder)
   for n in('inputs/jobs','inputs/blobs','state','results'):(root/n).mkdir(parents=True)
   files={n:dict(sha256='a'*64,bytes=1)for n in('video','references','gallery','packet','manifest')};now=int(time.time())
   first=new_job(dict(runtime={}),files,now=now-2);first['job_id']='f'*32;first['expires']=now+300
   second=new_job(dict(runtime={}),files,now=now-1);second['job_id']='a'*32;second['expires']=now+300
   for j in [first,second]:atomic(root/'inputs/jobs'/(j['job_id']+'.json'),j)
   self.assertEqual(Gateway(root,'dell-verifier-v1').dispatch(dict(op='claim',seq=1))['job']['job_id'],first['job_id'])

class TransferAccountingTests(unittest.TestCase):
 def test_gateway_measures_only_served_bytes_and_retains_them_with_receipt(self):
  from verifier_wire import new_job
  from verifier_gateway import Gateway
  with tempfile.TemporaryDirectory()as folder:
   root=Path(folder)
   for n in('inputs/jobs','inputs/blobs','state','results'):(root/n).mkdir(parents=True)
   data=b'original';digest=sha(data);(root/'inputs/blobs'/digest).write_bytes(data)
   j=new_job(dict(runtime={}),{n:dict(sha256=digest,bytes=len(data))for n in('video','references','gallery','packet','manifest')});atomic(root/'inputs/jobs'/(j['job_id']+'.json'),j);g=Gateway(root,'dell-verifier-v1');claim=g.dispatch(dict(op='claim',seq=1));args=dict(job_id=j['job_id'],lease=claim['lease'])
   g.dispatch(dict(op='blob',seq=2,**args,sha256=digest,offset=0,length=3))
   result=dict(schema=1,job_id=j['job_id'],nonce=j['nonce'],binding=j['binding'],rows=[],capabilities={},runtime={});g.dispatch(dict(op='submit',seq=3,**args,result=result))
   r=json.loads((root/'results'/(j['job_id']+'.json')).read_text());self.assertEqual(r['transfer'],dict(bytes=3,requests=1,by_sha={digest:3}))

if __name__=='__main__':unittest.main()
