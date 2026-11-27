import os, sqlite3, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from identity_analysis import publish_detections
from identity_store import connect, get_clip_identities

class QualifiedPublication(unittest.TestCase):
 def test_qualified_dog_survives_publication_and_retry_without_rescoring(self):
  with tempfile.TemporaryDirectory() as tmp:
   db=Path(tmp)/'catalog.sqlite'
   import identity_analysis
   with closing(sqlite3.connect(db)) as c, c:
    c.executescript((Path(__file__).parent/'test-sql/catalog_schema_v1.sql').read_text())
    c.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present)VALUES(1,'test.mp4','test.mp4','2026-11-26T12:00:00Z',1)")
   with connect(db) as c:c.execute("INSERT INTO identities(identity_id,name,subject_type)VALUES(1,'Duke','Dog')")
   items=[dict(key=k,subject_type='Dog',confidence=.9,first_seen_seconds=n,last_seen_seconds=n,detector_model='test',crop_jpeg=k.encode(),embedding=[1.]+[0.]*383,embedding_model='dinov2-small-cls-v1:test',quality_score=1.,_review_link_keys=['a','b']) for n,k in enumerate(('a','b'))]
   env=dict(BLINK_CAT_PRESENCE_PATHS='1',BLINK_DOG_REVIEW_PILOT='1',BLINK_SAVED_VIEW_REVIEW_PILOT='1',BLINK_NAME_FIRST_PILOT='0')
   with patch.dict(os.environ,env),patch('cat_path_runtime.qualified',return_value=1) as qualified,patch('dog_review_evidence.recommend',side_effect=AssertionError('accepted ID rescored')):
    publish_detections(db,1,'test',items)
    rows=get_clip_identities(db,1)
    self.assertEqual([(r['name'],r['review_required'],r['confirmed'])for r in rows],[('Duke',False,False)]*2)
    self.assertEqual(rows[0]['path_key'],rows[1]['path_key'])
    self.assertEqual(qualified.call_count,1)
    qualified.side_effect=AssertionError('accepted path rescored on retry')
    publish_detections(db,1,'test',items)
    self.assertEqual(get_clip_identities(db,1),rows)

if __name__=='__main__':unittest.main()
