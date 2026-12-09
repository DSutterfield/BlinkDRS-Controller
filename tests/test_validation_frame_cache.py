import os,sys,tempfile,unittest,types,hashlib
from pathlib import Path
from unittest.mock import patch
import numpy as np
import portable_video as v
class ValidationFrameCacheTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.video=self.root/'source.mp4';self.video.write_bytes(b'original-source');self.renderer=self.root/'renderer';self.renderer.write_bytes(b'original-renderer');self.sha=hashlib.sha256(self.video.read_bytes()).hexdigest();self.image=np.arange(6,dtype=np.uint8).reshape(1,2,3)
 def reader(self,path=None):
  r=v.Reader.__new__(v.Reader);r.path=str(path or self.video);r.executable=str(self.renderer);r.health=types.SimpleNamespace(source_sha256=self.sha,source_frames=12,usable_frames=12);r.width=2;r.height=1;r.cv2=types.SimpleNamespace(CAP_PROP_FPS=5);r.capture=types.SimpleNamespace(get=lambda p:30,release=lambda:None);r._plan=None;r._plan_set=None;r._reading_started=False;r.checkpoint=None;r._closed=False;r.process=None;r.errors=None;r.last_frame=None;return r
 def cache(self,indices=range(12),limit=18):return v.ValidationFrameCache(self.video,indices,self.sha,limit)
 def test_keeps_highest_indices_and_immutable_exact_bytes(self):
  c=self.cache();r=self.reader()
  for i in range(9):c.remember(i,self.image,r)
  self.assertEqual(set(c.frames),{6,7,8});self.assertEqual(c.bytes,18);self.assertLessEqual(c.stats['peak_bytes'],18);a=c.get(8,r);self.assertFalse(a.flags.writeable);np.testing.assert_array_equal(a,self.image)
 def test_backward_reads_do_not_evict_suffix(self):
  c=self.cache();r=self.reader()
  for i in [6,7,8,0,1,2]:c.remember(i,self.image,r)
  self.assertEqual(set(c.frames),{6,7,8})
 def test_oversize_unwanted_duplicate_and_noncontiguous_pixels(self):
  r=self.reader();small=self.cache(limit=5);small.remember(1,self.image,r);self.assertEqual(small.bytes,0)
  c=self.cache(indices=[1]);a=self.image[:,:,::-1];self.assertFalse(a.flags.c_contiguous);c.remember(0,a,r);c.remember(1,a,r);c.remember(1,self.image,r);self.assertEqual(c.bytes,6);np.testing.assert_array_equal(c.get(1,r),a)
 def test_invalid_limits_indices_and_source_digest_fail_closed(self):
  for size in [0,-1,True,129*1024**2]:
   with self.assertRaises(ValueError):self.cache(limit=size)
  for indices in [[-1],[True],[.5],[5400],range(5401)]:
   with self.assertRaises(ValueError):self.cache(indices=indices)
  with self.assertRaises(ValueError):v.ValidationFrameCache(self.video,[],self.sha.upper())
  with self.assertRaises(ValueError):v.ValidationFrameCache(self.video,[],'0'*64)
 def test_wrong_pixel_shape_and_dtype_fail(self):
  c=self.cache();r=self.reader()
  for image in [np.zeros((2,2,3),dtype=np.uint8),self.image.astype(float)]:
   with self.assertRaises(ValueError):c.remember(1,image,r)
 def test_source_replaced_before_hit_is_rejected(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r);replacement=self.root/'replacement';replacement.write_bytes(b'replaced-source');os.replace(replacement,self.video)
  with self.assertRaisesRegex(ValueError,'source changed'):c.get(1,r)
 def test_final_source_hash_rejects_restored_timestamp(self):
  c=self.cache();stamp=self.video.stat();self.video.write_bytes(b'changed!-source');os.utime(self.video,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
  with self.assertRaises(ValueError):c.finish()
 def test_renderer_replacement_before_hit_is_rejected(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r);replacement=self.root/'replacement-renderer';replacement.write_bytes(b'replaced-renderer');os.replace(replacement,self.renderer)
  with self.assertRaisesRegex(ValueError,'renderer'):c.get(1,r)
 def test_final_renderer_hash_rejects_restored_timestamp(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r);stamp=self.renderer.stat();self.renderer.write_bytes(b'changed!-renderer');os.utime(self.renderer,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
  with self.assertRaisesRegex(ValueError,'renderer'):c.finish()
 def test_geometry_prefix_fps_and_renderer_identity_changes_reject(self):
  for field,value in [('width',3),('height',2),('fps',29),('prefix',11),('digest','0'*64)]:
   c=self.cache();r=self.reader();c.remember(1,self.image,r)
   if field=='fps':r.capture.get=lambda p:value
   elif field=='prefix':r.health.usable_frames=value
   elif field=='digest':r.health.source_sha256=value
   else:setattr(r,field,value)
   with self.assertRaises(ValueError):c.get(1,r)
 def test_plan_cannot_extend_verified_prefix(self):
  c=self.cache(indices=[11]);r=self.reader();r.health.usable_frames=11
  with self.assertRaisesRegex(ValueError,'prefix'):c.get(1,r)
 def test_other_source_reader_never_receives_cached_pixels(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r);other=self.root/'other';other.write_bytes(b'other');self.assertIsNone(c.get(1,self.reader(other)))
 def test_scoped_success_cleanup_and_restoration(self):
  with v.validation_frames(self.video,[1],self.sha)as c:c.remember(1,self.image,self.reader());self.assertEqual(c.bytes,6)
  self.assertTrue(c.stats['completed']);self.assertTrue(c.closed);self.assertTrue(c.stats['frames_cleared']);self.assertFalse(c.frames);self.assertIsNone(v._validation_cache.get())
 def test_exception_cleanup_preserves_original_error(self):
  with self.assertRaisesRegex(RuntimeError,'original failure'):
   with v.validation_frames(self.video,[1],self.sha)as c:c.remember(1,self.image,self.reader());raise RuntimeError('original failure')
  self.assertFalse(c.stats['completed']);self.assertFalse(c.frames);self.assertIsNone(v._validation_cache.get())
 def test_final_mutation_failure_cleans_scope(self):
  with self.assertRaises(ValueError):
   with v.validation_frames(self.video,[1],self.sha)as c:c.remember(1,self.image,self.reader());self.video.write_bytes(b'mutated')
  self.assertFalse(c.frames);self.assertIsNone(v._validation_cache.get())
 def test_nested_validation_cannot_share_or_allocate_second_cache(self):
  with v.validation_frames(self.video,[1],self.sha)as outer:
   outer.remember(1,self.image,self.reader())
   with v.validation_frames(self.video,[1],self.sha)as inner:self.assertIsNone(inner);self.assertIsNone(v._validation_cache.get())
   self.assertIs(v._validation_cache.get(),outer);self.assertEqual(outer.bytes,6)
 def test_existing_helper_cache_disables_validation_cache(self):
  helper={};token=v._endpoints.set(helper)
  try:
   with v.validation_frames(self.video,[1],self.sha)as c:self.assertIsNone(c);self.assertIs(v._endpoints.get(),helper)
  finally:v._endpoints.reset(token)
 def test_cached_reads_still_honor_cancellation_and_native_bounds(self):
  r=self.reader();stop=[False]
  def checkpoint():
   if stop[0]:raise RuntimeError('cancelled')
  r.checkpoint=checkpoint
  with patch.object(v.Reader,'_read_source',return_value=self.image)as decode:
   with v.validation_frames(self.video,[1],self.sha):
    r.read(1);r.read(1);self.assertEqual(decode.call_count,1)
    for index in [-1,12,True,.5]:
     with self.assertRaises(ValueError):r.read(index)
    stop[0]=True
    with self.assertRaisesRegex(RuntimeError,'cancelled'):r.read(1)
 def test_closed_reader_cannot_read_cached_frame(self):
  r=self.reader()
  with patch.object(v.Reader,'_read_source',return_value=self.image):
   with v.validation_frames(self.video,[1],self.sha):
    r.read(1);r.close()
    with self.assertRaisesRegex(ValueError,'closed'):r.read(1)
 def test_cache_off_keeps_original_reader_path(self):
  r=self.reader()
  with patch.object(v.Reader,'_read_source',return_value=self.image)as decode:r.read(1);r.read(1);self.assertEqual(decode.call_count,2)
 def test_copy_allocation_pressure_clears_cache_and_uses_decoder_fallback(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r)
  class Pressure:
   shape=(1,2,3);dtype=types.SimpleNamespace(name='uint8');nbytes=6
   def tobytes(self,**kwargs):raise MemoryError('pressure')
  c.remember(2,Pressure(),r);self.assertTrue(c.disabled);self.assertFalse(c.frames);self.assertEqual(c.bytes,0);self.assertIsNone(c.get(1,r));c.finish();self.assertTrue(c.stats['completed'])
 def test_cache_index_allocation_pressure_falls_back(self):
  c=self.cache();r=self.reader()
  class Pressure(dict):
   def __setitem__(self,key,value):raise MemoryError('pressure')
  c.frames=Pressure();c.remember(1,self.image,r);self.assertTrue(c.disabled);self.assertFalse(c.frames);self.assertEqual(c.bytes,0);c.finish();self.assertTrue(c.stats['completed'])
 def test_hit_allocation_pressure_reverts_to_native_decoder(self):
  c=self.cache();r=self.reader();c.remember(1,self.image,r)
  with patch('numpy.frombuffer',side_effect=MemoryError('pressure')):self.assertIsNone(c.get(1,r))
  self.assertTrue(c.disabled);self.assertFalse(c.frames)
 def test_setup_allocation_pressure_disables_only_cache(self):
  with patch.object(v,'ValidationFrameCache',side_effect=MemoryError('pressure')):
   with v.validation_frames(self.video,[1],self.sha)as c:self.assertIsNone(c);self.assertIsNone(v._validation_cache.get())
 def test_planned_sparse_reader_keeps_exact_pixels_after_hits_and_backward_misses(self):
  import io
  r=self.reader();r._plan=(0,1,5,9,11);r._plan_set=frozenset(r._plan);r._selector='test';r._plan_pos=0;r._last_requested=None
  def pixels(i):return np.full((1,2,3),i,dtype=np.uint8)
  def start():
   seq=r._plan if r._plan is not None else range(12);r.process=types.SimpleNamespace(stdout=io.BytesIO(b''.join(pixels(i).tobytes()for i in seq)));r.next_index=0;r.last_frame=None;r._plan_pos=0;r._last_requested=None
  def stop():
   if r.process:r.process.stdout.close()
   r.process=None;r.last_frame=None
  r._start=start;r._stop=stop
  with v.validation_frames(self.video,[9],self.sha)as c:
   c.remember(9,pixels(9),r)
   for i in [9,1,9,5,0,3,9,2]:np.testing.assert_array_equal(r.read(i),pixels(i))
   r.close()
 def test_another_thread_cannot_share_or_mutate_attempt_cache(self):
  import threading
  c=self.cache();r=self.reader();c.remember(1,self.image,r);result=[]
  def worker():result.append(c.get(1,r));c.remember(2,self.image,r)
  thread=threading.Thread(target=worker);thread.start();thread.join();self.assertEqual(result,[None]);self.assertEqual(set(c.frames),{1});self.assertEqual(c.bytes,6)
class TrustedSwitchTests(unittest.TestCase):
 def production_paths(self,bridge):
  # The production bridge deliberately recognizes Linux absolute paths only.
  # Keep that guard intact while isolating the switch test on Windows.
  original=Path.resolve
  def resolve(path,*a,**k):
   if os.name=='nt' and str(path).replace('\\','/')in('/home/dan/BlinkDVR/blink_catalog.db','/home/dan/BlinkDVR'):return path
   return original(path,*a,**k)
  return patch.object(bridge.Path,'resolve',resolve)
 def config(self,value=128):return dict(enabled=True,production=True,db='/home/dan/BlinkDVR/blink_catalog.db',archive='/home/dan/BlinkDVR',contract='animal-route-replay-v5',max_slots=3,source_sha256={},validation_frame_cache_mb=value)
 def test_operator_config_wins_over_packet_and_process_environment(self):
  import json,pc_helper_bridge as bridge
  with tempfile.TemporaryDirectory()as d,patch.dict(os.environ,BLINK_ROUTE_VALIDATION_CACHE_MB='0'):
   root=Path(d);(root/'config.json').write_text(json.dumps(self.config()));queue=unittest.mock.Mock();queue.heartbeat.return_value={'status':'leased'}
   with self.production_paths(bridge),patch.object(bridge,'Coordinator',return_value=queue):bridge.dispatch(root,dict(action='heartbeat',token='1'*32,validation_frame_cache_mb=0))
   self.assertEqual(os.environ['BLINK_ROUTE_VALIDATION_CACHE_MB'],'128')
 def test_invalid_operator_values_fail_closed(self):
  import json,pc_helper_bridge as bridge
  for value in [True,64,'128',-1]:
   with tempfile.TemporaryDirectory()as d:
    root=Path(d);(root/'config.json').write_text(json.dumps(self.config(value)))
    with self.production_paths(bridge),self.assertRaisesRegex(ValueError,'cache setting'):bridge.dispatch(root,dict(action='heartbeat',token='1'*32))
class ReplaySwitchTests(unittest.TestCase):
 def test_disabled_cache_never_plans_or_allocates(self):
  import pc_helper_route_transfer as transfer
  with patch.dict(os.environ,BLINK_ROUTE_VALIDATION_CACHE_MB='0'),patch.object(transfer,'_replay',return_value=['native'])as native,patch.object(transfer,'validation_cache_indices',side_effect=AssertionError('must not plan')):
   self.assertEqual(transfer.replay({},[],{},'video','refs'),['native']);native.assert_called_once()
 def test_invalid_cache_flag_rejects_before_replay(self):
  import pc_helper_route_transfer as transfer
  with patch.dict(os.environ,BLINK_ROUTE_VALIDATION_CACHE_MB='64'),patch.object(transfer,'_replay')as native:
   with self.assertRaisesRegex(ValueError,'cache setting'):transfer.replay({},[],{},'video','refs')
   native.assert_not_called()
 def test_malformed_route_evidence_rejects_before_planning(self):
  import pc_helper_route_transfer as transfer
  with patch.dict(os.environ,BLINK_ROUTE_VALIDATION_CACHE_MB='128'),patch.object(transfer,'_cache_audit'):
   with self.assertRaisesRegex(ValueError,'route evidence'):transfer.replay({'route_evidence':[]},[],{},'video','refs')
 def test_optional_audit_error_never_masks_native_error(self):
  import pc_helper_route_transfer as transfer
  with patch.dict(os.environ,BLINK_ROUTE_VALIDATION_CACHE_MB='128',BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR='/home/dan/BlinkDVR/.deployment-checks/unit-test'),patch.object(transfer,'_replay',side_effect=RuntimeError('original native failure')),patch.object(Path,'mkdir',side_effect=PermissionError('audit unavailable')):
   with self.assertRaisesRegex(RuntimeError,'original native failure'):transfer.replay({'token':'1'*32,'route_evidence':None},[],{'catalog_id':1},'video','refs')
if __name__=='__main__':unittest.main()

