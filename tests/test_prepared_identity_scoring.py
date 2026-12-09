import unittest,sqlite3,json,random,os,threading,math
from unittest.mock import patch
import identity_candidates as ranks
from identity_analysis import match_identity,normalized
MODEL='dinov2-small-cls-v1:test'
class PreparedScoringTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:');self.c.row_factory=sqlite3.Row;self.c.executescript('''CREATE TABLE identities(identity_id INTEGER PRIMARY KEY,name TEXT,subject_type TEXT,active INT);CREATE TABLE clip_detections(detection_id INTEGER PRIMARY KEY,catalog_id INT,confirmed INT,identity_id INT,subject_type TEXT);CREATE TABLE identity_samples(sample_id INTEGER PRIMARY KEY,identity_id INT,detection_id INT,embedding TEXT,model_version TEXT,quality_score REAL);CREATE TABLE evaluation_excluded_clips(catalog_id INT);''');rnd=random.Random(719)
  for iid in [1,2,3]:
   self.c.execute('INSERT INTO identities VALUES(?,?,?,1)',(iid,'n'+str(iid),'Cat'))
   for j in range(4):
    did=iid*10+j;v=[rnd.uniform(-1,1)for _ in range(384)];self.c.execute('INSERT INTO clip_detections VALUES(?,?,1,?,?)',(did,did,iid,'Cat'));self.c.execute('INSERT INTO identity_samples VALUES(?,?,?,?,?,1)',(did,iid,did,json.dumps(v),MODEL))
  self.v=[rnd.uniform(-1,1)for _ in range(384)];self.log=[];self.c.set_trace_callback(self.log.append);ranks._CACHE.clear()
 def tearDown(self):self.c.close();self.assertIsNone(ranks._SCORE_SCOPE.get())
 def run_scoped(self,fn):
  @ranks.scoped_scoring
  def call(c,cid):return fn(c,cid)
  with patch.dict(os.environ,BLINK_PREPARED_IDENTITY_SCORING='1'):return call(self.c,99)
 def test_rank_and_match_results_are_bit_exact_and_head_reads_are_reused(self):
  expected=ranks._rank_candidates(self.c,'Cat',MODEL,self.v,99);match=match_identity(self.c,'Cat',MODEL,self.v,.9,.05);self.log.clear()
  def body(c,cid):
   for _ in range(4):self.assertEqual(ranks.rank_candidates(c,'Cat',MODEL,self.v,cid),expected);self.assertEqual(match_identity(c,'Cat',MODEL,self.v,.9,.05),match)
   scope=ranks._SCORE_SCOPE.get();self.assertEqual(scope.stats['head_misses'],1);self.assertEqual(scope.stats['head_hits'],3);self.assertGreater(scope.stats['sample_hits'],0);self.assertLessEqual(scope.bytes,scope.limit)
  self.run_scoped(body);self.assertEqual(sum('SELECT s.sample_id' in s for s in self.log),1)
 def test_populated_dog_heads_keep_exact_scores(self):
  rng=random.Random(808)
  for iid in [10,11]:
   self.c.execute('INSERT INTO identities VALUES(?,?,?,1)',(iid,'dog'+str(iid),'Dog'))
   for j in range(4):
    did=iid*10+j;v=[rng.uniform(-1,1)for _ in range(384)];self.c.execute('INSERT INTO clip_detections VALUES(?,?,1,?,?)',(did,did,iid,'Dog'));self.c.execute('INSERT INTO identity_samples VALUES(?,?,?,?,?,1)',(did,iid,did,json.dumps(v),MODEL))
  expected=ranks._rank_candidates(self.c,'Dog',MODEL,self.v,99)
  def body(c,cid):
   for _ in range(3):self.assertEqual(ranks.rank_candidates(c,'Dog',MODEL,self.v,cid),expected)
  self.run_scoped(body)
 def test_person_model_match_keeps_exact_512_dimension_scores(self):
  rng=random.Random(51);query=[rng.uniform(-1,1)for _ in range(512)]
  for iid in [10,11]:
   self.c.execute('INSERT INTO identities VALUES(?,?,?,1)',(iid,'person'+str(iid),'Person'));self.c.execute('INSERT INTO identity_samples VALUES(?,?,NULL,?,?,1)',(iid+1000,iid,json.dumps([rng.uniform(-1,1)for _ in range(512)]),'person-model'))
  expected=match_identity(self.c,'Person','person-model',query,.5,.05)
  def body(c,cid):
   for _ in range(3):self.assertEqual(match_identity(c,'Person','person-model',query,.5,.05),expected)
  self.run_scoped(body)
 def test_new_attempt_observes_reference_edit(self):
  before=self.run_scoped(lambda c,cid:ranks.rank_candidates(c,'Cat',MODEL,self.v,cid));self.c.execute("UPDATE identities SET name='renamed' WHERE identity_id=1");after=self.run_scoped(lambda c,cid:ranks.rank_candidates(c,'Cat',MODEL,self.v,cid));self.assertNotEqual(before,after);self.assertIn('renamed',[r['name']for r in after])
 def test_connection_cid_model_and_kind_are_separate(self):
  def body(c,cid):
   for kind,model,othercid in [('Cat',MODEL,99),('Cat',MODEL,10),('Dog',MODEL,99),('Cat','wrong',99)]:self.assertEqual(ranks.rank_candidates(c,kind,model,self.v,othercid),ranks._rank_candidates(c,kind,model,self.v,othercid))
   other=sqlite3.connect(':memory:');self.assertFalse(ranks._SCORE_SCOPE.get().accepts(other));other.close()
  self.run_scoped(body)
 def test_invalid_query_is_still_checked_when_head_is_cached(self):
  def body(c,cid):
   ranks.rank_candidates(c,'Cat',MODEL,self.v,cid)
   for v in [[float('nan')]*384,[0.]*384]:
    with self.assertRaises(ValueError):ranks.rank_candidates(c,'Cat',MODEL,v,cid,prepared_head=True)
  self.run_scoped(body)
 def test_normalization_uses_immutable_exact_floats_with_bounded_storage(self):
  def body(c,cid):
   scope=ranks._SCORE_SCOPE.get();scope.limit=1200;raw=json.dumps([.3,-.7,1.2]);a=ranks.normalized_reference(c,raw);b=ranks.normalized_reference(c,raw);self.assertEqual(tuple(normalized(json.loads(raw))),a);self.assertIs(a,b);self.assertIsInstance(a,tuple)
   for n in range(100):ranks.normalized_reference(c,json.dumps([float(n+1),.17]))
   self.assertLessEqual(scope.bytes,scope.limit)
  self.run_scoped(body)
 def test_scope_clears_on_success_and_failure(self):
  captured=[];original=ranks.ScoringPreparation
  def make(*a,**k):v=original(*a,**k);captured.append(v);return v
  with patch.object(ranks,'ScoringPreparation',side_effect=make):
   self.run_scoped(lambda c,cid:ranks.rank_candidates(c,'Cat',MODEL,self.v,cid))
   with self.assertRaisesRegex(RuntimeError,'native'):
    self.run_scoped(lambda c,cid:(_ for _ in ()).throw(RuntimeError('native')))
  self.assertTrue(all(s.stats['cleared']and not s.samples and not s.heads for s in captured))
 def test_nested_scope_and_other_thread_do_not_share_cache(self):
  def body(c,cid):
   outer=ranks._SCORE_SCOPE.get();result=[]
   @ranks.scoped_scoring
   def inner(c,cid):self.assertIsNone(ranks._SCORE_SCOPE.get())
   inner(c,cid);self.assertIs(ranks._SCORE_SCOPE.get(),outer)
   t=threading.Thread(target=lambda:result.append(outer.accepts(c)));t.start();t.join();self.assertEqual(result,[False])
  self.run_scoped(body)
 def test_allocation_pressure_returns_the_exact_native_reference(self):
  def body(c,cid):
   scope=ranks._SCORE_SCOPE.get()
   class Pressure(dict):
    def __setitem__(self,k,v):raise MemoryError('cache admission')
   scope.samples=Pressure();raw=json.dumps([.3,-.7]);self.assertEqual(ranks.normalized_reference(c,raw),normalized(json.loads(raw)));self.assertTrue(scope.disabled);self.assertEqual(scope.bytes,0)
  self.run_scoped(body)
 def test_head_lookup_pressure_uses_native_result(self):
  expected=ranks._rank_candidates(self.c,'Cat',MODEL,self.v,99)
  def body(c,cid):
   scope=ranks._SCORE_SCOPE.get()
   class Pressure(dict):
    def get(self,*args):raise MemoryError('head lookup')
   scope.heads=Pressure();self.assertEqual(ranks.rank_candidates(c,'Cat',MODEL,self.v,cid),expected);self.assertTrue(scope.disabled)
  self.run_scoped(body)
 def test_copied_context_cannot_reuse_finished_preparation(self):
  import contextvars
  contexts=[];raw=json.dumps([.3,-.7]);scopes=[]
  def body(c,cid):
   scope=ranks._SCORE_SCOPE.get();scopes.append(scope);ranks.normalized_reference(c,raw);contexts.append(contextvars.copy_context())
  self.run_scoped(body);self.assertTrue(scopes[0].closed);self.assertFalse(scopes[0].accepts(self.c));answer=contexts[0].run(lambda:ranks.normalized_reference(self.c,raw));self.assertEqual(answer,normalized(json.loads(raw)));self.assertFalse(scopes[0].samples)
 def test_setup_pressure_falls_back_without_discarding_work(self):
  with patch.object(ranks,'ScoringPreparation',side_effect=MemoryError('setup')):self.assertEqual(self.run_scoped(lambda c,cid:27),27)
 def test_explicit_disabled_setting_uses_original_path(self):
  @ranks.scoped_scoring
  def call(c,cid):self.assertIsNone(ranks._SCORE_SCOPE.get());return ranks.rank_candidates(c,'Cat',MODEL,self.v,cid)
  with patch.dict(os.environ,BLINK_PREPARED_IDENTITY_SCORING='0'):self.assertEqual(call(self.c,99),ranks._rank_candidates(self.c,'Cat',MODEL,self.v,99))
 def test_invalid_setting_fails_before_work(self):
  @ranks.scoped_scoring
  def call(c,cid):self.fail('must not run')
  with patch.dict(os.environ,BLINK_PREPARED_IDENTITY_SCORING='128'),self.assertRaisesRegex(ValueError,'prepared scoring setting'):call(self.c,99)
class TrustedPreparedScoringTests(unittest.TestCase):
 def paths(self,bridge):
  from pathlib import Path
  original=Path.resolve
  def resolve(path,*a,**k):
   if os.name=='nt'and str(path).replace('\\','/')in('/home/dan/BlinkDVR/blink_catalog.db','/home/dan/BlinkDVR'):return path
   return original(path,*a,**k)
  return patch.object(bridge.Path,'resolve',resolve)
 def dispatch(self,value,packet_value):
  import tempfile
  from pathlib import Path
  import pc_helper_bridge as bridge
  config=dict(enabled=True,production=True,db='/home/dan/BlinkDVR/blink_catalog.db',archive='/home/dan/BlinkDVR',contract='animal-route-replay-v5',source_sha256={},prepared_identity_scoring=value)
  with tempfile.TemporaryDirectory()as d:
   root=Path(d);(root/'config.json').write_text(json.dumps(config))
   with self.paths(bridge),patch.object(bridge,'Coordinator')as queue:bridge.dispatch(root,dict(action='heartbeat',token='a'*32,prepared_identity_scoring=packet_value))
 def test_operator_switch_overrides_packet_and_process_environment(self):
  with patch.dict(os.environ,BLINK_PREPARED_IDENTITY_SCORING='0'):
   self.dispatch(True,False);self.assertEqual(os.environ['BLINK_PREPARED_IDENTITY_SCORING'],'1')
  with patch.dict(os.environ,BLINK_PREPARED_IDENTITY_SCORING='1'):
   self.dispatch(False,True);self.assertEqual(os.environ['BLINK_PREPARED_IDENTITY_SCORING'],'0')
 def test_invalid_operator_values_are_rejected(self):
  with patch.dict(os.environ):
   for value in [1,0,'true',None]:
    with self.assertRaisesRegex(ValueError,'server prepared scoring setting'):self.dispatch(value,True)

if __name__=='__main__':unittest.main()
