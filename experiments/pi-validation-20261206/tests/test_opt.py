import unittest,tempfile,io,json,sqlite3,importlib.util,sys,os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import replay_frame_cache as cache
from portable_video import Reader

class FrameTests(unittest.TestCase):
 def test_lazy_gray_spill_keeps_exact_pixels_and_writes_only_evictions(self):
  from route_frame_store import ExactFrameMap
  with tempfile.TemporaryDirectory()as directory:
   m=ExactFrameMap(200,directory,lazy=True);a=np.arange(100,dtype=np.uint8).reshape(10,10)
   m[0]=a;m[1]=a+1;self.assertEqual(m.writes,0);self.assertEqual(list(m.root.glob('*.gray')),[])
   a[:]=0;self.assertEqual(int(m[0][0,1]),1);self.assertFalse(m[0].flags.writeable)
   m[2]=np.full((10,10),2,dtype=np.uint8);self.assertEqual(m.writes,1);self.assertTrue((m.root/'1.gray').exists())
   np.testing.assert_array_equal(m[1],np.arange(100,dtype=np.uint8).reshape(10,10)+1);self.assertLessEqual(m.cache_bytes,200)
   m[1]=np.full((10,10),7,dtype=np.uint8);m[3]=np.full((10,10),3,dtype=np.uint8);m[4]=np.full((10,10),4,dtype=np.uint8)
   np.testing.assert_array_equal(m[1],np.full((10,10),7,dtype=np.uint8))
   del m[1];self.assertNotIn(1,m);root=m.root;m.close();self.assertFalse(root.exists())
 def test_lazy_gray_corrupt_spill_is_rejected(self):
  from route_frame_store import ExactFrameMap
  m=ExactFrameMap(100,lazy=True);m[0]=np.zeros((10,10),dtype=np.uint8);m[1]=np.ones((10,10),dtype=np.uint8)
  (m.root/'0.gray').write_bytes(bytes([8])*100)
  with self.assertRaisesRegex(ValueError,'bytes changed'):m[0]
  m.close()
 def test_default_gray_storage_remains_eager(self):
  from route_frame_store import ExactFrameMap,FrameStores
  m=ExactFrameMap(200);m[0]=np.zeros((10,10),dtype=np.uint8);self.assertTrue((m.root/'0.gray').exists());m.close()
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='512',BLINK_ROUTE_LAZY_MOTION_SPILL='1'):
   with FrameStores()as stores:self.assertFalse(stores.bank().lazy);self.assertTrue(stores.bank('motion').lazy)
 def test_motion_budget_is_distinct_and_original_default_is_retained(self):
  from route_frame_store import FrameStores
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64',BLINK_ROUTE_MOTION_CACHE_MB='512'):
   with FrameStores()as stores:
    self.assertEqual(stores.bank().limit_bytes,64*1024**2);self.assertEqual(stores.bank('motion').limit_bytes,512*1024**2)
  with patch.dict(os.environ,BLINK_ROUTE_FRAME_CACHE_MB='64'):
   os.environ.pop('BLINK_ROUTE_MOTION_CACHE_MB',None)
   with FrameStores()as stores:self.assertEqual(stores.bank('motion').limit_bytes,64*1024**2)
 def test_bounds_disk_corruption_and_cleanup(self):
  c=cache.FrameCache('video',{0,1,2,3},ram=6,disk=12);root=c.root
  c.put(0,b'abcdef');c.put(1,b'ghijkl');c.put(2,b'mnopqr')
  c.put(3,b'stuvwx');self.assertEqual(c.disk_bytes,12);self.assertLessEqual(c.hot_bytes,6);self.assertIsNone(c.get(3));self.assertEqual(c.get(2),b'mnopqr');self.assertEqual(c.get(0),b'abcdef')
  self.assertEqual(list(c.hot),[2]);(root/'1.bgr').write_bytes(b'xxxxxx')
  with self.assertRaisesRegex(ValueError,'bytes changed'):c.get(1)
  c.close();self.assertFalse(root.exists())
 def test_exact_cross_reader_reuse_and_source_renderer_binding(self):
  with tempfile.TemporaryDirectory()as name:
   p=Path(name);video=p/'v';video.write_bytes(b'original');exe=p/'ffmpeg';exe.write_bytes(b'renderer')
   shared=cache.FrameCache(video,{0,16,30});token=cache._scope.set(shared);starts=[]
   def reader(digest='source',path=video):
    r=Reader.__new__(Reader);r.path=str(path);r.width=2;r.height=1;r.cv2=SimpleNamespace(CAP_PROP_FPS=5);r.capture=SimpleNamespace(get=lambda prop:30)
    r.health=SimpleNamespace(source_sha256=digest,source_frames=60,usable_frames=60);r.executable=str(exe);r.checkpoint=lambda:None;r._reading_started=False;r._plan=None;r.next_index=0;r.process=None;r.last_frame=None
    def start():starts.append(1);r.process=SimpleNamespace(stdout=io.BytesIO(b''.join(bytes([i])*6 for i in range(60))));r.next_index=0;r.last_frame=None
    r._start=start;r._stop=lambda:None;return r
   try:
    a=reader();expected={i:a.read(i)for i in(0,16,30)};self.assertEqual(len(starts),1)
    b=reader()
    for i in(30,0,16):np.testing.assert_array_equal(b.read(i),expected[i]);self.assertFalse(b.read_view(i).flags.writeable)
    self.assertEqual(len(starts),1);changed=b.read(0);changed[:]=255;np.testing.assert_array_equal(b.read(0),expected[0])
    reader('different-source').read(0);self.assertEqual(len(starts),2)
    os.utime(exe,ns=(1,1));reader().read(0);self.assertEqual(len(starts),3)
   finally:shared.close();cache._scope.reset(token)
 def test_attempt_scope_cleans_on_exception(self):
  @cache.replay_frames
  def run(*args):
   self.assertIsNotNone(cache._scope.get());self.root=cache._scope.get().root;raise RuntimeError('abandon')
  with patch.dict(os.environ,BLINK_PI_REPLAY_FRAME_CACHE='1'):
   with self.assertRaisesRegex(RuntimeError,'abandon'):run({'route_evidence':{'details':[{'crop_seconds':0}], 'data':{'count':60,'fps':30}}},[],{},'video')
  self.assertIsNone(cache._scope.get());self.assertFalse(self.root.exists())
 def test_no_detail_replay_does_not_allocate_unused_rgb_cache(self):
  @cache.replay_frames
  def run(*args):return cache._scope.get()
  with patch.dict(os.environ,BLINK_PI_REPLAY_FRAME_CACHE='1'):
   self.assertIsNone(run({'route_evidence':{'details':[],'data':{'count':60,'fps':30}}},[],{},'video'))
 def test_later_bridge_frame_superset_includes_sparse_carrier_endpoints(self):
  @cache.replay_frames
  def run(*args):return cache._scope.get().wanted
  packet={'route_evidence':{'details':[{'crop_seconds':8,'first_seen_seconds':8,'embedding':None}],'data':{'count':300,'fps':30,'proposals':[{'frame':173}]}}}
  with patch.dict(os.environ,BLINK_PI_REPLAY_FRAME_CACHE='1'):
   wanted=run(packet,[],{},'video')
  self.assertTrue(set(range(150,241,2)).issubset(wanted));self.assertIn(173,wanted)

class ScoringTests(unittest.TestCase):
 def test_fresh_rows_invalidate_preparation_and_results_stay_exact(self):
  import identity_candidates as candidate
  original_path=Path(__file__).parents[1]/'reference-source/identity_candidates.py'
  spec=importlib.util.spec_from_file_location('original_candidates',original_path);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.executescript('CREATE TABLE identities(identity_id,active,subject_type,name);CREATE TABLE identity_samples(sample_id,identity_id,embedding,detection_id,quality_score,model_version);CREATE TABLE clip_detections(detection_id,catalog_id,confirmed);CREATE TABLE evaluation_excluded_clips(catalog_id);')
  model='dinov2-small-cls-v1:test';query=[1.]+[0.]*383
  for iid in(1,2):c.execute('INSERT INTO identities VALUES(?,1,?,?)',(iid,'Cat',str(iid)))
  for i in range(8):
   v=[float((j+i*3)%11)for j in range(384)];c.execute('INSERT INTO identity_samples VALUES(?,?,?,NULL,.8,?)',(i,1+i%2,json.dumps(v),model))
  candidate._CACHE.clear()
  def compare(exclude=None):self.assertEqual(candidate.rank_candidates(c,'Cat',model,query,exclude),old.rank_candidates(c,'Cat',model,query,exclude))
  compare();cached=next(iter(candidate._CACHE.values()));compare();self.assertIs(cached,next(iter(candidate._CACHE.values())))
  c.execute("UPDATE identities SET name='new name'WHERE identity_id=2");compare()
  c.execute("UPDATE identity_samples SET embedding=?WHERE sample_id=0",(json.dumps(query),));compare()
  c.execute('INSERT INTO clip_detections VALUES(9,42,1)');c.execute('UPDATE identity_samples SET detection_id=9 WHERE sample_id=1');compare(42);compare()
  c.execute('INSERT INTO evaluation_excluded_clips VALUES(42)');compare()
  c.execute('UPDATE identities SET active=0 WHERE identity_id=1');compare();self.assertEqual(candidate.rank_candidates(c,'Cat',model,query),[])
  c.close()
if __name__=='__main__':unittest.main()

