import os, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

from identity_analysis import publish_detections
from identity_store import assign_identity, connect, get_clip_identities
from sightings import sightings
from dog_review_cache import request_review, store

class WorkingIdentityTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            'BLINK_DOG_REVIEW_PILOT':'1','BLINK_SAVED_VIEW_REVIEW_PILOT':'1',
            'BLINK_NAME_FIRST_PILOT':'0'})
        self.env.start()
        self.addCleanup(self.env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name)/'catalog.db'
        conn = sqlite3.connect(self.db)
        conn.executescript((Path(__file__).resolve().parents[1]/'sql/catalog_schema_v1.sql').read_text())
        conn.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present) VALUES(1,'test.mp4','test.mp4','2026-11-06T15:00:00Z',1)")
        conn.commit()
        conn.close()
        with connect(self.db) as conn:
            conn.executemany("INSERT INTO identities(identity_id,name,subject_type) VALUES(?,?,'Dog')",[(1,'Duke'),(2,'Stubby')])

    def track(self,key,seconds):
        jpeg=key.encode()
        item=dict(key=key,subject_type='Dog',confidence=.9,first_seen_seconds=seconds,last_seen_seconds=seconds,
                  detector_model='test',crop_jpeg=jpeg,embedding=[1.]+[0.]*383,
                  embedding_model='dinov2-small-cls-v1:test',quality_score=1.)
        return item

    def test_possible_then_working_stops_retry_without_teaching(self):
        item=self.track('a',0)
        proposal=dict(suggested_identity_id=1,suggested_name='Duke',suggestion_tier='possible')
        with patch('dog_review_evidence.recommend',return_value=proposal):
            publish_detections(self.db,1,'test',[item])
        row=get_clip_identities(self.db,1)[0]
        did=row['detection_id']
        self.assertTrue(row['review_required'])
        self.assertIsNone(row['identity_id'])
        self.assertEqual(row['suggested_name'],'Duke')
        with connect(self.db) as conn:
            self.assertTrue(store(conn,did,dict(proposal,suggestion_tier='probable')))
        with patch('dog_review_evidence.recommend',side_effect=AssertionError('working ID must skip scoring')):
            publish_detections(self.db,1,'test',[item])
        with connect(self.db) as conn:
            request_review(conn,1)
            self.assertEqual(conn.execute('SELECT count(*) FROM dog_review_requests').fetchone()[0],0)
            self.assertEqual(conn.execute('SELECT count(*) FROM identity_samples').fetchone()[0],0)
            self.assertFalse(store(conn,did,dict(proposal,suggestion_tier='probable',suggested_identity_id=2)))
        row=get_clip_identities(self.db,1)[0]
        self.assertEqual((row['detection_id'],row['name'],row['confirmed'],row['review_required']),(did,'Duke',False,False))
        self.assertEqual(sightings(self.db,'2026-11-06','2026-11-06',status='review')['total'],0)
        row=assign_identity(self.db,1,2,'Dog',did)[0]
        self.assertEqual((row['name'],row['confirmed']),('Stubby',True))
