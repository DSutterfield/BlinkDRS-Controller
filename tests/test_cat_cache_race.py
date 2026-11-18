import json,os,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from identity_store import connect,assign_identity,get_clip_identities
from identity_analysis import publish_detections
from cat_review_cache import store
import identity_store

class CatCacheRaceTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,BLINK_DOG_REVIEW_PILOT='1',BLINK_NAME_FIRST_PILOT='0');env.start();self.addCleanup(env.stop)
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.db=Path(temp.name)/'catalog.db'
        with sqlite3.connect(self.db)as c:
            c.executescript((Path(identity_store.__file__).resolve().parent/'sql/catalog_schema_v1.sql').read_text())
            c.execute("INSERT INTO clips(id,filename,video_path,captured_at,local_present) VALUES(1,'a.mp4','a.mp4','2026-11-16',1)")
        c.close()
        with connect(self.db)as c:c.execute("INSERT INTO identities(identity_id,name,subject_type) VALUES(1,'Lola','Cat')")
        item=dict(key='cat',subject_type='Cat',confidence=.9,first_seen_seconds=0,last_seen_seconds=0,detector_model='test',crop_jpeg=b'cat',embedding=None,embedding_model=None,quality_score=0)
        with patch('cat_review_evidence.recommend',return_value=None):publish_detections(self.db,1,'test',[item])
        self.did=get_clip_identities(self.db,1)[0]['detection_id']
        with connect(self.db)as c:c.execute('DELETE FROM cat_review_cache')
        self.proposal=dict(suggested_identity_id=1,suggested_name='Lola',suggestion_tier='possible')

    def test_deleted_parent_is_skipped_with_foreign_keys_enabled(self):
        with connect(self.db)as c:
            self.assertEqual(c.execute('PRAGMA foreign_keys').fetchone()[0],1)
            c.execute('DELETE FROM clip_detections WHERE detection_id=?',(self.did,));c.commit()
            self.assertFalse(store(c,self.did,self.proposal))
            self.assertEqual(c.execute('SELECT count(*) FROM cat_review_cache').fetchone()[0],0)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_delete_between_eligibility_read_and_insert_is_atomic(self):
        # A second real connection deletes after the preliminary read. The final
        # INSERT SELECT must see no parent rather than throw or create an orphan.
        from working_identity import resolved as original
        def delete_then_resolve(conn,did):
            with connect(self.db)as other:other.execute('DELETE FROM clip_detections WHERE detection_id=?',(did,))
            return original(conn,did)
        with connect(self.db)as c,patch('working_identity.resolved',side_effect=delete_then_resolve):
            self.assertFalse(store(c,self.did,self.proposal))
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_human_confirmation_wins_during_matching(self):
        assign_identity(self.db,1,None,'Cat',self.did)
        with connect(self.db)as c:
            self.assertFalse(store(c,self.did,dict(self.proposal,suggestion_tier='probable')))
            self.assertEqual(c.execute('SELECT count(*) FROM cat_review_cache').fetchone()[0],0)
        row=get_clip_identities(self.db,1)[0];self.assertTrue(row['confirmed']);self.assertIsNone(row['identity_id'])

    def test_changed_species_does_not_receive_cat_hint(self):
        with connect(self.db)as c:
            c.execute("UPDATE clip_detections SET subject_type='Dog' WHERE detection_id=?",(self.did,));c.commit()
            self.assertFalse(store(c,self.did,self.proposal))
            self.assertEqual(c.execute('SELECT count(*) FROM cat_review_cache').fetchone()[0],0)

    def test_valid_possible_hint_and_probable_acceptance_still_work(self):
        with connect(self.db)as c:
            self.assertTrue(store(c,self.did,self.proposal))
            self.assertEqual(json.loads(c.execute('SELECT proposal FROM cat_review_cache').fetchone()[0]),self.proposal)
            store(c,self.did,dict(self.proposal,suggestion_tier='probable'))
        row=get_clip_identities(self.db,1)[0];self.assertEqual(row['identity_id'],1);self.assertFalse(row['review_required'])

    def test_unrelated_integrity_error_is_not_swallowed(self):
        with connect(self.db)as c:
            c.execute("CREATE TRIGGER broken_cache BEFORE INSERT ON cat_review_cache BEGIN SELECT RAISE(ABORT,'unrelated corruption'); END")
            with self.assertRaisesRegex(sqlite3.IntegrityError,'unrelated corruption'):store(c,self.did,self.proposal)

    def test_real_background_backfill_survives_deletion_during_scoring(self):
        from cat_identity_review import backfill_pending
        with connect(self.db)as c:
            c.execute("UPDATE identity_evidence SET embedding=?,embedding_model='dinov2-small-cls-v1:test',quality_score=1 WHERE detection_id=?",(json.dumps([1.]+[0.]*383),self.did))
        def removed(conn,item,cid):
            with connect(self.db)as other:other.execute('DELETE FROM clip_detections WHERE detection_id=?',(item['detection_id'],))
            return self.proposal
        with patch('cat_identity_review.backfill_requested',return_value=[]),patch('cat_identity_review.suggest',side_effect=removed):
            backfill_pending(self.db)
            backfill_pending(self.db)
        with connect(self.db)as c:
            self.assertEqual(c.execute('SELECT count(*) FROM cat_review_cache').fetchone()[0],0)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def refresh_with(self,mutation):
        from cat_identity_review import _cat_refresh
        def changed(conn,item,cid):
            mutation()
            return dict(self.proposal,suggestion_tier='probable')
        with connect(self.db)as c,patch('cat_identity_review.suggest',side_effect=changed):
            self.assertIsNone(_cat_refresh(c,dict(detection_id=self.did),1))
        with connect(self.db)as c:self.assertEqual(c.execute('SELECT count(*) FROM cat_review_cache').fetchone()[0],0)

    def test_replaced_source_pixels_cannot_accept_old_match(self):
        def mutation():
            with connect(self.db)as c:c.execute("UPDATE identity_evidence SET crop_jpeg=? WHERE detection_id=?",(b'other animal',self.did))
        self.refresh_with(mutation)
        self.assertIsNone(get_clip_identities(self.db,1)[0]['identity_id'])

    def test_gallery_change_invalidates_inflight_match(self):
        def mutation():
            with connect(self.db)as c:c.execute("UPDATE identities SET active=0 WHERE identity_id=1")
        self.refresh_with(mutation)
        self.assertIsNone(get_clip_identities(self.db,1)[0]['identity_id'])

    def test_confirmation_during_scoring_is_preserved(self):
        self.refresh_with(lambda:assign_identity(self.db,1,None,'Cat',self.did))
        row=get_clip_identities(self.db,1)[0];self.assertTrue(row['confirmed']);self.assertIsNone(row['identity_id'])
