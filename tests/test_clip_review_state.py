import sqlite3,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from catalog_store import list_clips,open_catalog_notifications
from clip_review_state import ensure,mark
from clip_sync import sync_clips
class ReviewStateTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/'catalog.sqlite';self.c=sqlite3.connect(self.db);self.c.executescript(Path('sql/catalog_schema_v1.sql').read_text())
  from identity_store import ensure_identities
  ensure_identities(self.c);self.c.commit()
 def tearDown(self):self.c.close();self.temp.cleanup()
 def add(self,cid,watched=1):
  self.c.execute('INSERT INTO clips(id,filename,video_path,local_present,watched,captured_at)VALUES(?,?,?,1,?,?)',(cid,f'{cid}.mp4',f'{cid}.mp4',watched,'2026-11-13'));self.c.commit()
 def test_cloud_viewed_does_not_complete_review(self):
  self.add(36169);self.add(36149)
  data=list_clips(self.db);self.assertEqual(data['unreviewed_total'],2)
  self.assertTrue(all(r['watched']and r['review_pending']and not r['reviewed']for r in data['clips']))
 def test_explicit_review_survives_cloud_refresh_and_is_idempotent(self):
  self.add(1,0);open_catalog_notifications(self.db).close();baseline=sync_clips(self.db)
  self.assertFalse(mark(self.db,1));self.assertTrue(mark(self.db,1))
  delta=sync_clips(self.db,baseline['sync_token']);self.assertTrue(delta['clips'][0]['reviewed']);self.assertFalse(delta['clips'][0]['watched']);self.assertEqual(delta['unreviewed_total'],0)
  self.c.execute('UPDATE clips SET watched=1 WHERE id=1');self.c.commit();self.c.execute('UPDATE clips SET watched=0 WHERE id=1');self.c.commit()
  self.assertTrue(list_clips(self.db)['clips'][0]['reviewed'])
 def test_migration_preserves_complete_human_reviews_only_once(self):
  for cid in (1,2,3):self.add(cid)
  self.c.executemany("INSERT INTO clip_detections(catalog_id,subject_type,confirmed)VALUES(?,'Dog',?)",[(1,1),(2,1),(2,0)])
  self.c.commit();data={r['catalog_id']:r for r in list_clips(self.db)['clips']};self.assertTrue(data[1]['reviewed']);self.assertFalse(data[2]['reviewed']);self.assertFalse(data[3]['reviewed'])
  self.c.execute("INSERT INTO clip_detections(catalog_id,subject_type,confirmed)VALUES(3,'Cat',1)");self.c.commit();self.assertFalse(next(r for r in list_clips(self.db)['clips']if r['catalog_id']==3)['reviewed'])
 def test_explicit_review_does_not_call_cloud_or_change_identity(self):
  from controller_api import create_app
  import asyncio
  from fault_log import FaultLog
  self.add(1);open_catalog_notifications(self.db).close();blink=SimpleNamespace(auth=SimpleNamespace(query=AsyncMock(side_effect=AssertionError('cloud called'))))
  root=Path(self.temp.name);app=create_app(SimpleNamespace(catalog_db_path=self.db,archive_root=root,archive_dir=root,archive_lock=asyncio.Lock(),playback_lock=asyncio.Lock(),faults=FaultLog(root/'logs',root/'settings.ini'),blink=blink))
  endpoint=next(r.endpoint for r in app.routes if getattr(r,'path','')=='/api/v1/clips/catalog/{catalog_id}/review')
  result=asyncio.run(endpoint(1));self.assertTrue(result['reviewed']);blink.auth.query.assert_not_called()
  self.assertEqual(self.c.execute('SELECT COUNT(*) FROM clip_detections').fetchone()[0],0)
 def test_deleted_clip_does_not_leave_review_for_reused_id(self):
  self.add(1);open_catalog_notifications(self.db).close();mark(self.db,1);self.c.execute('DELETE FROM clips WHERE id=1');self.c.commit();self.add(1)
  self.assertTrue(list_clips(self.db)['clips'][0]['review_pending'])


 def test_last_human_confirmation_completes_clip_but_partial_and_working_ids_do_not(self):
  from identity_store import assign_identity
  self.add(9);open_catalog_notifications(self.db).close()
  self.c.executemany("INSERT INTO clip_detections(detection_id,catalog_id,subject_type,confirmed)VALUES(?,9,'Dog',0)",[(91,),(92,)]);self.c.commit()
  assign_identity(self.db,9,None,'Dog',91);self.assertTrue(list_clips(self.db)['clips'][0]['review_pending'])
  assign_identity(self.db,9,None,'Dog',92);self.assertTrue(list_clips(self.db)['clips'][0]['reviewed'])

 def test_upgrade_forces_new_baseline_instead_of_losing_pre_hook_reviews(self):
  self.add(7);open_catalog_notifications(self.db).close();old=sync_clips(self.db)
  for suffix in ('insert','update','delete'):self.c.execute('DROP TRIGGER sync_clip_reviews_'+suffix)
  self.c.commit();mark(self.db,7);new=sync_clips(self.db,old['sync_token'])
  self.assertTrue(new['is_full']);self.assertTrue(new['clips'][0]['reviewed'])

 def test_completed_excluded_crop_preserves_human_review(self):
  self.add(8);self.c.execute("INSERT INTO clip_detections(detection_id,catalog_id,subject_type,confirmed)VALUES(81,8,'Unknown',1)");self.c.execute("INSERT INTO subject_analysis_exclusions(detection_id,crop_sha256)VALUES(81,'test')");self.c.commit()
  self.assertTrue(list_clips(self.db)['clips'][0]['reviewed'])
