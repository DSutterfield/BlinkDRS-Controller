import os, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

from identity_analysis import publish_detections
from identity_store import assign_identity, connect, get_clip_identities
from sightings import sightings
from dog_review_cache import request_review, store

class WorkingIdentityTests(unittest.TestCase):
    def test_background_omission_preserves_accepted_and_human_decisions(self):
        item=self.track('animal',0)
        proposal=dict(suggested_identity_id=1,suggested_name='Duke',suggestion_tier='probable')
        with patch('dog_review_evidence.recommend',return_value=proposal):
            publish_detections(self.db,1,'test',[item])
        before=get_clip_identities(self.db,1)[0]
        publish_detections(self.db,1,'test',[])
        after=get_clip_identities(self.db,1)[0]
        self.assertEqual((after['detection_id'],after['identity_id'],after['name']),(before['detection_id'],1,'Duke'))
        assign_identity(self.db,1,None,'Cat',before['detection_id'])
        publish_detections(self.db,1,'test',[])
        after=get_clip_identities(self.db,1)[0]
        self.assertTrue(after['confirmed']);self.assertEqual(after['subject_type'],'Cat');self.assertIsNone(after['identity_id'])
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

    def track(self,key,seconds,linked=False):
        jpeg=key.encode()
        item=dict(key=key,subject_type='Dog',confidence=.9,first_seen_seconds=seconds,last_seen_seconds=seconds,
                  detector_model='test',crop_jpeg=jpeg,embedding=[1.]+[0.]*383,
                  embedding_model='dinov2-small-cls-v1:test',quality_score=1.)
        if linked:
            item['_review_link_keys']=['a','b']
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

    def test_path_confirmation_is_atomic_and_scoped(self):
        observations=[self.track('a',0,True),self.track('b',1,True),self.track('other',.5)]
        with patch('dog_review_evidence.recommend',return_value=None):
            publish_detections(self.db,1,'test',observations)
        a,b,other=get_clip_identities(self.db,1)
        self.assertEqual(a['path_key'],b['path_key'])
        self.assertNotIn('path_key',other)
        with self.assertRaises(ValueError):
            assign_identity(self.db,1,1,'Dog',other['detection_id'],a['path_key'])
        self.assertTrue(all(not r['confirmed'] for r in get_clip_identities(self.db,1)))
        labels=assign_identity(self.db,1,1,'Dog',a['detection_id'],a['path_key'])
        self.assertEqual([(r['name'],r['confirmed']) for r in labels],[('Duke',True),('Duke',True),(None,False)])

    def test_zoom_is_the_last_score_for_an_accepted_path_and_retry(self):
        from unittest.mock import Mock
        observations=[self.track('a',0,True),self.track('b',1,True)]
        possible=dict(suggested_identity_id=1,suggested_name='Duke',suggestion_tier='possible')
        zoom=Mock(side_effect=lambda item:dict(item,embedding=[0.,1.]+[0.]*382))
        with patch('dog_review_evidence.recommend',side_effect=[possible,dict(possible,suggestion_tier='probable')]) as rank:
            publish_detections(self.db,1,'test',observations,zoom=zoom)
            self.assertEqual(rank.call_count,2)
            zoom.assert_called_once()
        labels=get_clip_identities(self.db,1)
        self.assertEqual([(r['name'],r['review_required'],r['confirmed']) for r in labels],
                         [('Duke',False,False),('Duke',False,False)])
        self.assertEqual(labels[0]['path_key'],labels[1]['path_key'])
        with patch('dog_review_evidence.recommend',side_effect=AssertionError('unexpected re-score')):
            publish_detections(self.db,1,'test',observations,zoom=zoom)
        zoom.assert_called_once()
        self.assertEqual(get_clip_identities(self.db,1),labels)

if __name__=='__main__':
    unittest.main()
