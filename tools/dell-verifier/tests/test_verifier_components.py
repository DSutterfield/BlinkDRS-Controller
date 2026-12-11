from pathlib import Path
import sys
COMPONENT=Path(__file__).resolve().parents[1]
REPO=COMPONENT.parents[1]
sys.path[:0]=[str(COMPONENT),str(REPO),str(REPO/'tests')]
import unittest,tempfile,json,time,base64,copy,sys,sqlite3
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from verifier_wire import *
from verifier_gateway import Gateway
from verifier_inputs import export_gallery,fresh
import test_pc_helper_queue as fixture

class WireGatewayTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
  for n in('inputs/jobs','inputs/blobs','state','results'):(self.root/n).mkdir(parents=True)
  self.data=b'trusted private fixture';h=sha(self.data);(self.root/'inputs/blobs'/h).write_bytes(self.data)
  self.files={n:dict(sha256=h,bytes=len(self.data))for n in NAMES};self.binding=dict(runtime={'source':'pinned'},revision=7)
  self.job=new_job(self.binding,self.files);atomic(self.root/'inputs/jobs'/(self.job['job_id']+'.json'),self.job);self.g=Gateway(self.root,'dell-verifier-v1')
 def claim(self):return self.g.dispatch(dict(op='claim',seq=1))
 def result(self):return dict(schema=1,job_id=self.job['job_id'],nonce=self.job['nonce'],binding=self.job['binding'],rows=[],capabilities=dict(schema=1,groups=[],decisions=[]),runtime=self.job['binding']['runtime'])
 def request(self,op,claim,**kw):return dict(op=op,seq=2,job_id=self.job['job_id'],lease=claim['lease'],**kw)
 def test_job_freezes_caller_bindings_and_files(self):
  self.binding['runtime']['source']='changed';next(iter(self.files.values()))['bytes']=100
  self.assertEqual(self.job['binding']['runtime']['source'],'pinned');self.assertNotEqual(next(iter(self.job['files'].values()))['bytes'],100)
 def test_no_live_jobs(self):
  j=copy.deepcopy(self.job);j['kind']='live';self.assertRaises(Rejected,valid_job,j)
 def test_bounds_and_strict_types(self):
  for changes in ({'schema':True},{'job_id':'../bad'},{'expires':self.job['issued']+3601}):
   j=dict(self.job,**changes);self.assertRaises(Rejected,valid_job,j)
  for n in (True,-1,CHUNK+1):self.assertRaises(Rejected,integer,n,0,CHUNK)
 def test_oversized_package_fails_instead_of_dropping_candidates(self):
  j=copy.deepcopy(self.job)
  for v in j['files'].values():v['bytes']=64*1024*1024
  self.assertRaises(Rejected,valid_job,j)
 def test_malformed_duplicate_and_nonfinite_frames(self):
  for b in (b'{"a":1,"a":2}',b'NaN',b'{',b'['*2000):self.assertRaises(Rejected,decode,b)
 def test_offline_archive_store_refuses_even_health(self):
  atomic(self.root/'gateway.json',dict(mount_required=True))
  self.assertRaises(Rejected,self.g.dispatch,dict(op='health',seq=1))
 def test_only_leased_blob_and_correct_chunks(self):
  c=self.claim();r=self.g.dispatch(self.request('blob',c,sha256=sha(self.data),offset=0,length=5));self.assertEqual(base64.b64decode(r['data']),self.data[:5])
  self.assertRaises(Rejected,self.g.dispatch,self.request('blob',c,sha256='a'*64,offset=0,length=5))
 def test_no_arbitrary_paths_or_operations(self):
  c=self.claim();self.assertRaises(Rejected,self.g.dispatch,dict(op='blob',seq=2,job_id='../outside',lease=c['lease']))
  self.assertRaises(Rejected,self.g.dispatch,self.request('exec',c,command='hostname'))
 def test_claim_ownership_and_expiration(self):
  c=self.claim();self.assertIsNone(self.claim()['job'])
  wrong=dict(c,lease='wrong');self.assertRaises(Rejected,self.g.dispatch,self.request('heartbeat',wrong))
  with patch('verifier_gateway.time.time',return_value=self.job['issued']+901):self.assertRaises(Rejected,self.g.dispatch,self.request('heartbeat',c))
 def test_submit_is_retained_and_duplicate_ack_survives_expiry(self):
  c=self.claim();r=self.result();ack=self.g.dispatch(self.request('submit',c,result=r));self.assertEqual(ack['state'],'retained')
  with patch('verifier_gateway.time.time',return_value=self.job['expires']+100):self.assertTrue(self.g.dispatch(self.request('submit',c,result=r))['duplicate'])
  self.assertEqual(decode((self.root/'results'/(self.job['job_id']+'.json')).read_bytes())['result'],r)
 def test_changed_result_cannot_replace_completed_work(self):
  c=self.claim();r=self.result();self.g.dispatch(self.request('submit',c,result=r));r['rows']=[{}]
  self.assertRaises(Rejected,self.g.dispatch,self.request('submit',c,result=r));self.assertEqual(decode((self.root/'results'/(self.job['job_id']+'.json')).read_bytes())['result']['rows'],[])
 def test_wrong_nonce_runtime_or_revision_rejected(self):
  c=self.claim()
  for key,value in [('nonce','f'*64),('runtime',{}),('binding',{})]:
   r=self.result();r[key]=value;self.assertRaises(Rejected,self.g.dispatch,self.request('submit',c,result=r))
  self.assertEqual(list((self.root/'results').iterdir()),[])
 def test_stale_lease_cannot_submit_after_reclaim(self):
  c=self.claim()
  with patch('verifier_gateway.time.time',return_value=time.time()+902):new=self.claim()
  self.assertNotEqual(c['lease'],new['lease']);self.assertRaises(Rejected,self.g.dispatch,self.request('submit',c,result=self.result()))

class GalleryTests(unittest.TestCase):
 setUp=fixture.HelperQueueTests.setUp
 def build(self):return export_gallery(self.db,self.root/'verifier.sqlite',[1])
 def test_empty_exact_query_snapshot_and_no_history(self):
  v=self.build();self.assertEqual(v['scope'],'verifier-only-no-reference-pixels')
  with closing(sqlite3.connect(self.root/'verifier.sqlite'))as c:
   self.assertEqual(c.execute('SELECT COUNT(*)FROM clips').fetchone()[0],4)
   self.assertEqual(c.execute('SELECT COUNT(*)FROM identity_analysis_jobs').fetchone()[0],0)
   self.assertEqual(c.execute("SELECT COUNT(*)FROM sqlite_master WHERE type='trigger'").fetchone()[0],0)
  with closing(sqlite3.connect(self.db))as c:self.assertTrue(fresh(c,v['binding']))
 def test_identity_edit_invalidates_even_if_values_change_back(self):
  from identity_store import create_identity
  v=self.build();create_identity(self.db,'private identity','Cat')
  with closing(sqlite3.connect(self.db))as c:self.assertFalse(fresh(c,v['binding']))
 def test_unrelated_arrival_reuses_exact_gallery(self):
  v=self.build()
  with closing(sqlite3.connect(self.db))as c:
   c.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present,blink_media_id)VALUES(9,'9.mp4','9.mp4','2026-10-01',1,'9')");c.commit();self.assertTrue(fresh(c,v['binding']))
 def test_reviewed_asset_change_invalidates_without_db_counter(self):
  v=self.build()
  with closing(sqlite3.connect(self.db))as c,patch('pc_helper_inputs._review_asset',return_value=('changed',[])):self.assertFalse(fresh(c,v['binding']))
 def test_own_human_review_invalidates(self):
  from identity_store import mark_unknown_motion
  v=self.build();mark_unknown_motion(self.db,1)
  with closing(sqlite3.connect(self.db))as c:self.assertFalse(fresh(c,v['binding']))
 def test_too_small_budget_leaves_source_untouched(self):
  before=self.db.read_bytes()
  self.assertRaises(sqlite3.OperationalError,export_gallery,self.db,self.root/'small.sqlite',[1],maximum=4096)
  self.assertEqual(self.db.read_bytes(),before);self.assertFalse((self.root/'small.sqlite').exists())
 def test_does_not_replace_existing_gallery(self):
  v=self.build();self.assertRaises(FileExistsError,self.build)
if __name__=='__main__':unittest.main()
