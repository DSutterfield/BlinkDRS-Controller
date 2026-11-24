import json,sqlite3,unittest,os
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import test_pc_helper_queue as queue_fixture
from animal_route_runtime import IncompleteAnimalAnalysis
from identity_analysis import publish_detections,queue_clip,claim_job,record_job_error
from identity_store import create_identity,assign_identity
class CompletionTests(unittest.TestCase):
 def setUp(self):
  self.f=queue_fixture.HelperQueueTests(methodName='runTest');self.f.setUp();self.addCleanup(self.f.doCleanups)
 def test_incomplete_job_retries_bounded_and_keeps_saved_evidence(self):
  f=self.f;publish_detections(f.db,1,'old',[f.observation()]);identity=create_identity(f.db,'Kept human label','Cat');assign_identity(f.db,1,identity['identity_id'],'Cat')
  with closing(sqlite3.connect(f.db))as c:before=c.execute('SELECT * FROM clip_detections').fetchall();images=c.execute('SELECT * FROM identity_evidence').fetchall();samples=c.execute('SELECT * FROM identity_samples').fetchall()
  queue_clip(f.db,1)
  for attempt in range(1,5):
   if attempt>1:
    with closing(sqlite3.connect(f.db))as c,c:c.execute("UPDATE identity_analysis_jobs SET state='queued' WHERE catalog_id=1")
   with patch.dict(os.environ,BLINK_PC_ROUTE_HELPER_ONLY='0'):self.assertEqual(claim_job(f.db)['catalog_id'],1)
   record_job_error(f.db,1,IncompleteAnimalAnalysis('search budget'))
   state,message=f.row('SELECT state,message FROM identity_analysis_jobs WHERE catalog_id=1');self.assertEqual(state,'queued'if attempt<=3 else'failed');self.assertIn('incomplete',message)
   with closing(sqlite3.connect(f.db))as c:self.assertEqual(c.execute('SELECT * FROM clip_detections').fetchall(),before);self.assertEqual(c.execute('SELECT * FROM identity_evidence').fetchall(),images);self.assertEqual(c.execute('SELECT * FROM identity_samples').fetchall(),samples)
 def test_pc_timeout_releases_without_packet_or_publication(self):
  from pc_helper_client import run_one
  f=self.f;actions=[]
  class Transport:
   def rpc(self,r):
    actions.append(r['action'])
    if r['action']=='claim':return f.lease()
    if r['action']=='release':return f.q.release(r['token'],reason=r['reason'])
    raise AssertionError(r)
   def download(self,name,target):
    import shutil
    shutil.copyfile(f.root/Path(name).parts[1]/Path(name).name,target)
   def upload(self,*a):raise AssertionError('incomplete evidence uploaded')
  with patch('pc_helper_client.analyze',side_effect=IncompleteAnimalAnalysis('budget')):
   with self.assertRaises(IncompleteAnimalAnalysis):run_one(Transport(),None,f.root/'pc','contract','slot')
  self.assertEqual(actions,['claim','release']);self.assertEqual(f.row('SELECT state FROM identity_analysis_jobs WHERE catalog_id=1')[0],'queued');self.assertEqual(f.row('SELECT COUNT(*) FROM clip_detections')[0],0)
 def test_claim_pause_preserves_active_heartbeat_and_commit(self):
  from pc_helper_bridge import dispatch
  from pc_helper_wire import sha
  f=self.f;m=f.lease();(f.root/'zones.json').write_text(json.dumps({'1':f.zones}));(f.root/'ready.json').write_text('{"ready":true}');(f.root/'.pc-helper-sandbox.json').write_text(json.dumps(dict(test_only=True,db='catalog.sqlite',archive='archive',contract='contract',zones='zones.json')));(f.root/'claims-paused').touch()
  self.assertIsNone(dispatch(f.root,dict(action='claim',owner='other',contract='contract')))
  self.assertEqual(dispatch(f.root,dict(action='heartbeat',token=m['token']))['status'],'leased')
  (f.root/'incoming').mkdir();data=f.packet(m);(f.root/'incoming'/f"{m['token']}.partial").write_bytes(data)
  self.assertEqual(dispatch(f.root,dict(action='commit',token=m['token'],sha256=sha(data)))['status'],'accepted')
 def test_person_correction_timeout_is_not_published_as_abstention(self):
  import person_animal_correction as correction
  from test_person_route_correction import person
  from types import SimpleNamespace
  f=self.f;video=f.archive/'1.mp4';target=person(crop_jpeg=b'p');rows=[target]
  with patch('animal_review_routes.group_for',return_value=['a','b']),patch.object(correction,'route_parent',return_value=dict(kind='Dog',keys=['a','b'])),patch.object(correction,'route_source_candidate',return_value={}),patch('animal_review_routes.recover',side_effect=TimeoutError('association budget')):
   with self.assertRaisesRegex(TimeoutError,'association budget'):correction.correct_routes(video,rows,{'proposals':[]},lambda _:dict(person_veto=False),SimpleNamespace(cv2=None),lambda:None,[{}],{})
  self.assertEqual(target['subject_type'],'Person')
 def test_native_bridge_deadline_cannot_return_partial_success(self):
  from animal_route_runtime import collect_native_bridge
  from test_motion_search_bridge import source
  from types import SimpleNamespace
  from unittest.mock import Mock
  reader=SimpleNamespace(close=Mock());models=SimpleNamespace(cv2=object(),detect=Mock(return_value=[]));rows=[source('a',0,.5,0,[0,0,100,100]),source('b',1,1,1,[30,0,130,100])]
  with patch('identity_video_decode.ExactFrameReader',return_value=reader),patch('animal_route_runtime.time.monotonic',side_effect=[0.,121.]):
   with self.assertRaisesRegex(TimeoutError,'native animal bridge'):collect_native_bridge('unused',rows,models,lambda _:dict(person_veto=False),dict(fps=10,proposals=[]))
  reader.close.assert_called_once();models.detect.assert_not_called()
 def test_moving_gap_deadline_cannot_return_partial_success(self):
  from animal_route_runtime import collect_moving_gap
  from types import SimpleNamespace
  from unittest.mock import Mock
  reader=SimpleNamespace(close=Mock());detector=SimpleNamespace(detect=Mock());models=SimpleNamespace(cv2=object(),cat_proposal_detector=detector)
  with patch('identity_video_decode.ExactFrameReader',return_value=reader),patch('animal_route_runtime.time.monotonic',side_effect=[0.,31.]):
   with self.assertRaisesRegex(TimeoutError,'moving animal gap'):collect_moving_gap('unused',models,dict(fps=4,proposals=[]),[dict(end=0,start=4,left_box=[0,0,20,20],right_box=[0,0,20,20])])
  reader.close.assert_called_once();detector.detect.assert_not_called()
 def test_legacy_claim_drain_is_atomic_and_keeps_commits_alive(self):
  f=self.f;m=f.lease();queue_clip(f.db,2)
  with closing(sqlite3.connect(f.db))as c,c:c.execute("CREATE TRIGGER blink_release_drain BEFORE INSERT ON pc_helper_leases BEGIN SELECT RAISE(ABORT,'PC claims draining for update'); END")
  try:
   with self.assertRaises(sqlite3.IntegrityError):f.q.claim('other','contract')
   self.assertEqual(f.row('SELECT state FROM identity_analysis_jobs WHERE catalog_id=2')[0],'queued');self.assertEqual(f.row("SELECT COUNT(*)FROM pc_helper_leases WHERE status='leased'")[0],1)
   self.assertEqual(f.q.heartbeat(m['token'])['status'],'leased');self.assertEqual(f.q.commit(f.packet(m))['status'],'accepted')
  finally:
   with closing(sqlite3.connect(f.db))as c,c:c.execute('DROP TRIGGER blink_release_drain')
  self.assertEqual(f.q.claim('other','contract')['catalog_id'],2)
if __name__=='__main__':unittest.main()
